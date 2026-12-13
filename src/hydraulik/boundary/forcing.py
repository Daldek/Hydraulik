"""The rules every engine writer applies to the boundaries of a model (ADR-0013).

An engine writer (SFINCS: :mod:`hydraulik.engines.sfincs.boundary`) takes one or more
``hydraulik-boundary/1`` files and the datum of the model's terrain. What does not
depend on the engine is here:

* a quantity the engine does not drive is refused, never ignored
  (:func:`refuse_quantities`);
* the water levels are of one kind, all time series or all harmonic
  (:func:`water_level_kind`), and on one datum, the datum of the terrain or the
  bathymetry (:func:`check_datums`);
* the default period of a model is the common span of its time series: from the latest
  first finite value to the earliest last finite value, over every place and quantity
  used (:func:`common_span`); a period given explicitly lies inside it
  (:func:`check_period`);
* inside the period a gap (NaN) is bridged by linear interpolation in time, and the
  values filled are counted (:func:`series_on`).

Times are UTC seconds since 1970-01-01T00:00:00Z, as in the contract. The module needs
numpy, netCDF4 and pyproj (the extras ``sfincs`` and ``model``).
"""

from __future__ import annotations

import os
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np

from hydraulik.boundary.model import BoundarySet, Datum, Float, same_datum, utc_text
from hydraulik.exceptions import InvalidInputError, UnsupportedError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = [
    "TIER_B",
    "BoundaryFile",
    "check_datums",
    "check_period",
    "common_span",
    "read_boundary_files",
    "refuse_quantities",
    "series_on",
    "time_axis",
    "used_series",
    "water_level_kind",
]


@dataclass(frozen=True, eq=False)
class BoundaryFile:
    """A boundary and the file it came from.

    Attributes
    ----------
    path : str
        The file as the caller named it, for messages and documents.
    boundary : BoundarySet
        What the file holds.
    """

    path: str
    boundary: BoundarySet


def read_boundary_files(
    paths: Sequence[str | os.PathLike[str]],
) -> tuple[BoundaryFile, ...]:
    """Read ``hydraulik-boundary/1`` files in the order given.

    Parameters
    ----------
    paths : sequence of path-like
        The NetCDF files.

    Returns
    -------
    tuple of BoundaryFile
        One per file, validated against the contract.

    Raises
    ------
    NotFoundError, InputDataError, MissingDependencyError
        As :func:`hydraulik.boundary.netcdf.read_boundary_file`.
    """
    from hydraulik.boundary.netcdf import read_boundary_file

    return tuple(BoundaryFile(str(path), read_boundary_file(path)) for path in paths)


def refuse_quantities(
    files: Sequence[BoundaryFile], drives: Collection[str], *, engine: str
) -> None:
    """Refuse a quantity the engine does not drive.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.
    drives : collection of str
        The quantities of the contract the engine's writer takes.
    engine : str
        The engine, for the message.

    Raises
    ------
    UnsupportedError
        If a file holds another quantity (reason ``boundary_quantity_unsupported``).
    """
    for item in files:
        extra = [name for name in item.boundary.quantities if name not in drives]
        if extra:
            raise UnsupportedError(
                f"{item.path}: the {engine} writer does not drive "
                f"{', '.join(extra)}; it takes {', '.join(drives)}",
                details={"path": item.path, "quantities": extra},
                hint="Leave the quantity out of the boundary file; a quantity is "
                "never dropped on the way into a model.",
                reason="boundary_quantity_unsupported",
            )


def water_level_kind(files: Sequence[BoundaryFile]) -> str | None:
    """Return the kind of the water levels: ``timeSeries``, ``harmonic`` or ``None``.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.

    Returns
    -------
    str or None
        The kind of every file with a water level; ``None`` when none has one.

    Raises
    ------
    InvalidInputError
        If some water levels are time series and others harmonic (reason
        ``mixed_water_level_kinds``).
    """
    kinds = {
        item.path: item.boundary.kind
        for item in files
        if "water_level" in item.boundary.quantities
    }
    if len(set(kinds.values())) > 1:
        raise InvalidInputError(
            "the water levels of a model are all time series or all harmonic, "
            "these are both",
            details={"kinds": kinds},
            hint="Give the tide as a time series (`boundary build` from a predicted "
            "series), or drop the time series of the level.",
            reason="mixed_water_level_kinds",
        )
    return next(iter(kinds.values()), None)


def check_datums(
    files: Sequence[BoundaryFile], terrain: Datum | None, *, option: str = "datum_name"
) -> None:
    """Refuse water levels that are not on the datum of the terrain or bathymetry.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.
    terrain : Datum or None
        The datum of the bed of the model (terrain or bathymetry); ``None`` when it
        was not stated.
    option : str, optional
        The option that states it, for ``details.option`` of ``datum_missing``.

    Raises
    ------
    InvalidInputError
        If the water levels of two files are on different datums or one is not on the
        datum of the bed (reason ``datum_mismatch``), or a file has a water level and
        the datum of the bed was not stated (``datum_missing``).
    """
    levels = [item for item in files if "water_level" in item.boundary.quantities]
    if not levels:
        return
    first = levels[0]
    for item in levels[1:]:
        same_datum(
            first.boundary.datum,
            item.boundary.datum,
            what=f"the water levels of {first.path} and {item.path}",
        )
    if terrain is None:
        raise InvalidInputError(
            f"{first.path} holds a water level on {_label(first.boundary.datum)}, and "
            "the datum of the terrain or bathymetry is not stated",
            details={"option": option, "path": first.path},
            hint="Name the datum of the terrain or bathymetry and its epoch, for "
            "example PL-EVRF2007-NH and 2000.0; a level is never compared with a bed "
            "of an unknown datum.",
            reason="datum_missing",
        )
    same_datum(
        terrain,
        first.boundary.datum,
        what=f"the terrain or bathymetry and the water level of {first.path}",
    )


def _label(datum: Datum | None) -> str:
    return "no datum" if datum is None else datum.label


def used_series(
    files: Sequence[BoundaryFile],
) -> Iterator[tuple[BoundaryFile, int, str]]:
    """Yield every series a model takes: ``(file, place index, quantity)``.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.

    Yields
    ------
    tuple
        The file, the position of the place in it and the quantity, for every place
        of a ``timeSeries`` file and every quantity it has a value of.
    """
    for item in files:
        if item.boundary.kind != "timeSeries":
            continue
        for index in range(len(item.boundary.places)):
            for name in item.boundary.quantities_at(index):
                yield item, index, name


def _finite_times(item: BoundaryFile, index: int, quantity: str) -> Float:
    values = item.boundary.series[quantity][:, index]
    times: Float = np.asarray(item.boundary.times_s, dtype=np.float64)
    return times[np.isfinite(values)]


def common_span(files: Sequence[BoundaryFile]) -> tuple[float, float] | None:
    """Return the span that every time series of the model covers.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.

    Returns
    -------
    tuple of (float, float) or None
        The latest first finite value and the earliest last finite value over every
        place and quantity used [UTC s]; ``None`` when no file is a time series.

    Raises
    ------
    InvalidInputError
        If the series do not overlap (reason ``no_common_period``).
    """
    firsts: list[float] = []
    lasts: list[float] = []
    for item, index, quantity in used_series(files):
        times = _finite_times(item, index, quantity)
        firsts.append(float(times[0]))
        lasts.append(float(times[-1]))
    if not firsts:
        return None
    start, stop = max(firsts), min(lasts)
    if start >= stop:
        raise InvalidInputError(
            f"the time series of the boundaries have no common span: the latest one "
            f"starts at {utc_text(start)}, the earliest one ends at {utc_text(stop)}",
            details={"start": utc_text(start), "stop": utc_text(stop)},
            hint="Give boundaries that cover one period together.",
            reason="no_common_period",
        )
    return start, stop


def check_period(
    span: tuple[float, float] | None, start_s: float, stop_s: float
) -> None:
    """Refuse a period that is empty or reaches outside the span of the series.

    Parameters
    ----------
    span : tuple of (float, float) or None
        The result of :func:`common_span`.
    start_s, stop_s : float
        The period of the model [UTC s].

    Raises
    ------
    InvalidInputError
        If the stop is not after the start, or either lies outside the span (reason
        ``out_of_range``, ``details.option`` ``start`` or ``stop``).
    """
    if stop_s <= start_s:
        raise InvalidInputError(
            f"the model stops at {utc_text(stop_s)}, not after its start at "
            f"{utc_text(start_s)}",
            details={"option": "stop", "value": utc_text(stop_s)},
            reason="out_of_range",
        )
    if span is None:
        return
    first, last = span
    for option, value in (("start", start_s), ("stop", stop_s)):
        if not first <= value <= last:
            raise InvalidInputError(
                f"the {option} {utc_text(value)} lies outside the span of the "
                f"boundaries, {utc_text(first)} to {utc_text(last)}",
                details={
                    "option": option,
                    "value": utc_text(value),
                    "span": [utc_text(first), utc_text(last)],
                },
                hint="Choose a period that every time series of the boundaries covers, "
                "or leave the option out to take the whole common span.",
                reason="out_of_range",
            )


def time_axis(
    files: Sequence[BoundaryFile], quantity: str, start_s: float, stop_s: float
) -> Float:
    """Return the instants a quantity of several files is written at.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.
    quantity : str
        ``water_level`` or ``discharge``.
    start_s, stop_s : float
        The period [UTC s].

    Returns
    -------
    ndarray
        The start, every instant of a file with that quantity strictly inside the
        period, and the stop, sorted and each once [UTC s]. Linear interpolation onto
        it gives every series exactly as linear interpolation of its own records does.
    """
    instants: list[Float] = [np.asarray([start_s, stop_s], dtype=np.float64)]
    for item in files:
        if item.boundary.kind == "timeSeries" and quantity in item.boundary.series:
            times = np.asarray(item.boundary.times_s, dtype=np.float64)
            instants.append(times[(times > start_s) & (times < stop_s)])
    axis: Float = np.unique(np.concatenate(instants))
    return axis


def series_on(
    item: BoundaryFile, quantity: str, index: int, times_s: Float
) -> tuple[Float, int]:
    """Return a series of one place on other instants, with its gaps bridged.

    Parameters
    ----------
    item : BoundaryFile
        A ``timeSeries`` file.
    quantity : str
        The quantity.
    index : int
        The position of the place.
    times_s : ndarray
        Increasing instants [UTC s] within the finite values of the series.

    Returns
    -------
    tuple of (ndarray, int)
        The values, interpolated linearly in time between the finite values, and the
        number of the file's own values that were missing (NaN) from the first to the
        last of ``times_s``.

    Raises
    ------
    InvalidInputError
        If an instant lies outside the finite values of the series (reason
        ``out_of_range``): a gap is bridged, the series is never extended.
    """
    values = np.asarray(item.boundary.series[quantity][:, index], dtype=np.float64)
    own = np.asarray(item.boundary.times_s, dtype=np.float64)
    finite = np.isfinite(values)
    first, last = float(own[finite][0]), float(own[finite][-1])
    if times_s[0] < first or times_s[-1] > last:
        place = item.boundary.places[index].name
        raise InvalidInputError(
            f"{item.path}: the {quantity} of {place} has values from {utc_text(first)} "
            f"to {utc_text(last)}, the model needs {utc_text(times_s[0])} to "
            f"{utc_text(times_s[-1])}",
            details={"path": item.path, "place": place, "quantity": quantity},
            reason="out_of_range",
        )
    inside = (own >= times_s[0]) & (own <= times_s[-1])
    filled = int(np.count_nonzero(inside & ~finite))
    result: Float = np.interp(times_s, own[finite], values[finite])
    return result, filled


_ADR_0014: Final = Source(
    citation="Hydraulik, ADR-0014: SFINCS takes its water level and discharges from "
    "hydraulik-boundary/1, written by Hydraulik",
    locator="Decision: Time and Period, shared by D-Flow FM (ADR-0016)",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0014-sfincs-boundaries.md",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="boundary_common_span",
        function="hydraulik.boundary.forcing.common_span",
        definition="The span every time series of a model covers: from the latest "
        "first finite value to the earliest last finite value, over every place and "
        "quantity the model uses.",
        convention="UTC seconds since 1970-01-01T00:00:00Z; a value is finite or a "
        "gap (NaN); a harmonic boundary has no span; series that do not overlap are "
        "refused (no_common_period).",
        source=_ADR_0014,
    ),
    TierBSpec(
        name="boundary_time_axis",
        function="hydraulik.boundary.forcing.time_axis",
        definition="The instants a quantity of several files is written at: the "
        "start, every instant of a file with that quantity strictly inside the "
        "period, and the stop, sorted and each once.",
        convention="Linear interpolation onto the axis gives every series as linear "
        "interpolation of its own records does, which is how both engines "
        "interpolate in time.",
        source=_ADR_0014,
    ),
    TierBSpec(
        name="boundary_gaps_bridged",
        function="hydraulik.boundary.forcing.series_on",
        definition="A series of one place on other instants, interpolated linearly in "
        "time between its finite values, and the count of its own values missing "
        "(NaN) from the first to the last instant asked.",
        convention="A gap inside the period is bridged and counted; a series is never "
        "extended beyond its first or last finite value (out_of_range).",
        source=_ADR_0014,
    ),
)
"""The Tier B formulas of the module: the time axis of the boundaries (CMP-2.2)."""
