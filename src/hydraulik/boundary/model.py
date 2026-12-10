"""A boundary in memory: places, quantities, time, datum (``hydraulik-boundary/1``).

A :class:`BoundarySet` is what one file of the contract holds (``docs/BOUNDARY.md``,
ADR-0013): places (points, or the points of a line in their order) in one CRS, and
either time series of quantities from a closed vocabulary (kind ``timeSeries``) or the
harmonic constituents of the water level (kind ``harmonic``). Time is UTC, in seconds
since 1970-01-01T00:00:00Z. A water level is always above a named datum with its
epoch; two water levels on different datums are never mixed: :func:`same_datum`
refuses them, and only an explicit shift (:func:`shift_datum`) moves a level to
another datum. The contract also specifies the kinds ``timeSeriesProfile`` (3D) and
``qh`` (a Q(h) relation); this version reads neither (:data:`READABLE_KINDS`).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from types import MappingProxyType
from typing import Any, Final, NoReturn

import numpy as np
from numpy.typing import NDArray

from hydraulik.attribution import Attribution
from hydraulik.exceptions import InvalidInputError

__all__ = [
    "KINDS",
    "QUANTITIES",
    "READABLE_KINDS",
    "SCHEMA",
    "VERTICAL_AXES",
    "BoundarySet",
    "Datum",
    "Harmonics",
    "Place",
    "Quantity",
    "same_datum",
    "shift_datum",
    "utc_seconds",
    "utc_text",
]

SCHEMA: Final = "hydraulik-boundary/1"
"""The contract, the value of the global attribute ``hydraulik_schema``."""

KINDS: Final = ("timeSeries", "timeSeriesProfile", "qh", "harmonic")
"""Every kind of boundary the contract specifies (global ``hydraulik_kind``)."""

READABLE_KINDS: Final = ("timeSeries", "harmonic")
"""The kinds this version reads and writes; the others are ``missing_dependency``."""

VERTICAL_AXES: Final = ("z_above_datum", "depth_below_surface", "sigma")
"""The vertical axes of a ``timeSeriesProfile`` (specified, not read yet)."""

Float = NDArray[np.float64]


@dataclass(frozen=True)
class Quantity:
    """One quantity of the closed vocabulary.

    Attributes
    ----------
    name : str
        The variable name in the file.
    units : str
        UDUNITS units of the values.
    standard_name : str
        The CF standard name.
    long_name : str
        What it is, in words.
    """

    name: str
    units: str
    standard_name: str
    long_name: str


QUANTITIES: Final[Mapping[str, Quantity]] = MappingProxyType(
    {
        "water_level": Quantity(
            "water_level",
            "m",
            "water_surface_height_above_reference_datum",
            "water level above the datum of the file",
        ),
        "discharge": Quantity(
            "discharge",
            "m3 s-1",
            "water_volume_transport_in_river_channel",
            "discharge, positive into the model",
        ),
        "u": Quantity(
            "u",
            "m s-1",
            "barotropic_sea_water_x_velocity",
            "depth-averaged velocity along the x axis of the CRS",
        ),
        "v": Quantity(
            "v",
            "m s-1",
            "barotropic_sea_water_y_velocity",
            "depth-averaged velocity along the y axis of the CRS",
        ),
        "salinity": Quantity(
            "salinity", "1e-3", "sea_water_salinity", "depth-averaged salinity"
        ),
        "temperature": Quantity(
            "temperature",
            "degree_Celsius",
            "sea_water_temperature",
            "depth-averaged water temperature",
        ),
    }
)
"""The closed vocabulary of the contract, by variable name."""

_CRS: Final = re.compile(r"EPSG:[1-9][0-9]*")


@dataclass(frozen=True)
class Datum:
    """The vertical datum of a water level: its name and its epoch.

    Attributes
    ----------
    name : str
        The datum, as its source names it, for example ``PL-EVRF2007-NH`` or
        ``BSCD2000(PL-EVRF2007-NH)`` or ``MSL 1986-2005``.
    epoch : str
        The epoch of the datum, for example ``2000.0``, ``1986-2005`` or ``2023``.

    Examples
    --------
    >>> Datum("PL-EVRF2007-NH", "2000.0").label
    'PL-EVRF2007-NH (epoch 2000.0)'
    """

    name: str
    epoch: str

    def __post_init__(self) -> None:
        """Refuse an empty name or epoch: a datum is always named and dated."""
        for option, value in (("datum_name", self.name), ("datum_epoch", self.epoch)):
            if not value.strip():
                raise InvalidInputError(
                    f"a water level needs its datum's {option.split('_')[1]}",
                    details={"option": option},
                    hint="Name the datum and its epoch, for example PL-EVRF2007-NH "
                    "and 2000.0.",
                    reason="datum_missing",
                )

    @property
    def label(self) -> str:
        """str: the datum in words, for messages."""
        return f"{self.name} (epoch {self.epoch})"


def same_datum(first: Datum | None, second: Datum | None, *, what: str) -> None:
    """Refuse two water levels on different datums.

    Parameters
    ----------
    first, second : Datum or None
        The datums; ``None`` (no water level) agrees with anything.
    what : str
        What is being combined, for the message.

    Raises
    ------
    InvalidInputError
        If both are given and differ in name or epoch (reason ``datum_mismatch``).
    """
    if first is None or second is None or first == second:
        return
    raise InvalidInputError(
        f"{what}: the water levels are on {first.label} and {second.label}",
        details={
            "datums": [
                {"name": first.name, "epoch": first.epoch},
                {"name": second.name, "epoch": second.epoch},
            ]
        },
        hint="Shift one of them explicitly (`boundary build --datum-shift` with the "
        "result of `oceanolog sealevel datum`); levels on different datums are never "
        "mixed.",
        reason="datum_mismatch",
    )


@dataclass(frozen=True)
class Place:
    """A place where the boundary acts.

    Attributes
    ----------
    name : str
        Unique within the file.
    x, y : float
        Coordinates in the CRS of the file (longitude and latitude for a geographic
        CRS).
    boundary : str
        The boundary the place belongs to: the places of one boundary, in the order
        of the file, are the points of one line; a lone point is a boundary of its
        own.
    """

    name: str
    x: float
    y: float
    boundary: str


@dataclass(frozen=True, eq=False)
class Harmonics:
    """The water level as harmonic constituents (kind ``harmonic``).

    Attributes
    ----------
    constituents : tuple of str
        The names of the constituents (``M2``, ``S2``, ``K1``, ...).
    amplitude_m : ndarray
        Amplitude [m], shape ``(places, constituents)``.
    phase_deg : ndarray
        Greenwich phase lag [degrees] in UTC, same shape.
    mean_level_m : ndarray
        The mean level of each place above the datum [m] (Z0), shape ``(places,)``.
    """

    constituents: tuple[str, ...]
    amplitude_m: Float
    phase_deg: Float
    mean_level_m: Float


@dataclass(frozen=True, eq=False)
class BoundarySet:
    """The content of one ``hydraulik-boundary/1`` file.

    Attributes
    ----------
    crs : str
        ``EPSG:<code>`` of the coordinates.
    places : tuple of Place
        The places, in the order of the file.
    times_s : ndarray
        UTC instants [s since 1970-01-01T00:00:00Z], strictly increasing; empty for
        the kind ``harmonic``.
    series : mapping of str to ndarray
        Values of each quantity of :data:`QUANTITIES`, shape ``(times, places)``; NaN
        where a place has no value (a place that does not take the quantity has NaN
        throughout).
    datum : Datum or None
        The datum of the water level; required with a water level, absent without.
    harmonics : Harmonics or None
        The constituents of the water level (kind ``harmonic``).
    title : str
        One line on what the boundary is.
    source : str
        Who made the file and from what (CF ``source``).
    history : tuple of str
        What was done to the data, oldest first (CF ``history``), datum shifts too.
    attribution : Attribution
        The lines the providers of the data require.
    provenance : mapping
        The producer and its inputs (``producer``, ``version``, ``inputs``: each a
        ``format``, ``name`` and ``sha256``), JSON-compatible.
    """

    crs: str
    places: tuple[Place, ...]
    times_s: Float
    series: Mapping[str, Float]
    datum: Datum | None = None
    harmonics: Harmonics | None = None
    title: str = ""
    source: str = ""
    history: tuple[str, ...] = ()
    attribution: Attribution = field(default_factory=Attribution)
    provenance: Mapping[str, Any] = field(default_factory=dict)

    @property
    def kind(self) -> str:
        """str: ``harmonic`` or ``timeSeries``."""
        return "harmonic" if self.harmonics is not None else "timeSeries"

    @property
    def quantities(self) -> tuple[str, ...]:
        """Tuple of str: the quantities of the file, in the order of the vocabulary."""
        given = set(self.series)
        if self.harmonics is not None:
            given.add("water_level")
        return tuple(name for name in QUANTITIES if name in given)

    def quantities_at(self, index: int) -> tuple[str, ...]:
        """Return the quantities that place ``index`` has a value of.

        Parameters
        ----------
        index : int
            Position of the place.

        Returns
        -------
        tuple of str
            The quantities, in the order of the vocabulary.
        """
        if self.harmonics is not None:
            return ("water_level",)
        return tuple(
            name
            for name in QUANTITIES
            if name in self.series
            and bool(np.isfinite(self.series[name][:, index]).any())
        )

    def validate(self) -> None:
        """Check the set against the rules of the contract.

        Raises
        ------
        InvalidInputError
            If a rule is broken; ``details.reason`` says which (``invalid_crs``,
            ``no_places``, ``duplicate_place``, ``invalid_coordinates``,
            ``invalid_times``, ``unknown_quantity``, ``shape_mismatch``,
            ``invalid_values``, ``place_without_values``, ``datum_missing``,
            ``datum_without_water_level``, ``invalid_harmonics``).
        """
        if not _CRS.fullmatch(self.crs):
            _refuse(f"the CRS is {self.crs!r}, not EPSG:<code>", "invalid_crs")
        if not self.places:
            _refuse("a boundary has at least one place", "no_places")
        names = [place.name for place in self.places]
        for place in self.places:
            if not place.name or not place.boundary:
                _refuse("every place has a name and a boundary", "invalid_place")
            if names.count(place.name) > 1:
                _refuse(f"the place {place.name} is given twice", "duplicate_place")
            if not (math.isfinite(place.x) and math.isfinite(place.y)):
                _refuse(
                    f"the place {place.name} has no coordinates", "invalid_coordinates"
                )
        if self.harmonics is None:
            self._validate_series()
        else:
            self._validate_harmonics(self.harmonics)
        has_level = "water_level" in self.quantities
        if has_level and self.datum is None:
            _refuse("a water level needs its datum and epoch", "datum_missing")
        if not has_level and self.datum is not None:
            _refuse(
                "a datum belongs to a water level, and there is none",
                "datum_without_water_level",
            )

    def _validate_series(self) -> None:
        times = np.asarray(self.times_s, dtype=np.float64)
        if times.ndim != 1 or times.size < 2 or not np.all(np.isfinite(times)):
            _refuse("a time series has at least two UTC instants", "invalid_times")
        if np.any(np.diff(times) <= 0.0):
            _refuse("the instants must increase strictly", "invalid_times")
        if not self.series:
            _refuse(
                "a time series boundary holds at least one quantity", "unknown_quantity"
            )
        shape = (times.size, len(self.places))
        for name, values in self.series.items():
            if name not in QUANTITIES:
                _refuse(
                    f"{name!r} is not a quantity of the contract "
                    f"({', '.join(QUANTITIES)})",
                    "unknown_quantity",
                )
            if values.shape != shape:
                _refuse(
                    f"{name} has the shape {values.shape}, the times and places give "
                    f"{shape}",
                    "shape_mismatch",
                )
            if np.any(np.isinf(values)):
                _refuse(f"{name} has an infinite value", "invalid_values")
        for index, place in enumerate(self.places):
            if not self.quantities_at(index):
                _refuse(f"the place {place.name} has no value", "place_without_values")

    def _validate_harmonics(self, harmonics: Harmonics) -> None:
        if self.series or np.asarray(self.times_s).size:
            _refuse("a harmonic boundary holds no time series", "invalid_harmonics")
        count = len(harmonics.constituents)
        if count == 0 or len(set(harmonics.constituents)) != count:
            _refuse("the constituents are named once each", "invalid_harmonics")
        shape = (len(self.places), count)
        arrays = (harmonics.amplitude_m, harmonics.phase_deg)
        if any(array.shape != shape for array in arrays):
            _refuse("amplitude and phase are (places, constituents)", "shape_mismatch")
        if harmonics.mean_level_m.shape != (len(self.places),):
            _refuse("the mean level has one value per place", "shape_mismatch")
        for array in (*arrays, harmonics.mean_level_m):
            if not np.all(np.isfinite(array)):
                _refuse("a harmonic value is missing", "invalid_values")
        if np.any(harmonics.amplitude_m < 0.0):
            _refuse("an amplitude is negative", "invalid_harmonics")


def _refuse(message: str, reason: str) -> NoReturn:
    raise InvalidInputError(message, details={"contract": SCHEMA}, reason=reason)


def shift_datum(
    boundary: BoundarySet, *, to: Datum, shift_m: float, why: str
) -> BoundarySet:
    """Move the water level of a set to another datum by an explicit shift.

    Parameters
    ----------
    boundary : BoundarySet
        A set with a water level.
    to : Datum
        The datum after the shift.
    shift_m : float
        The value added to every level [m] (and to the mean level of harmonics).
    why : str
        Where the shift comes from, recorded in ``history``.

    Returns
    -------
    BoundarySet
        A copy on the new datum.

    Raises
    ------
    InvalidInputError
        If the set has no water level (reason ``datum_without_water_level``) or the
        shift is not finite (``out_of_range``).
    """
    if boundary.datum is None:
        _refuse(
            "only a water level is shifted to another datum",
            "datum_without_water_level",
        )
    if not math.isfinite(shift_m):
        raise InvalidInputError(
            "the datum shift is not a number",
            details={"option": "datum_shift"},
            reason="out_of_range",
        )
    assert boundary.datum is not None
    entry = (
        f"water_level shifted by {shift_m:+.6f} m from {boundary.datum.label} to "
        f"{to.label}: {why}"
    )
    harmonics = boundary.harmonics
    series = dict(boundary.series)
    if harmonics is not None:
        harmonics = replace(harmonics, mean_level_m=harmonics.mean_level_m + shift_m)
    else:
        series["water_level"] = series["water_level"] + shift_m
    return replace(
        boundary,
        series=series,
        harmonics=harmonics,
        datum=to,
        history=(*boundary.history, entry),
    )


_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)


def utc_seconds(text: str, *, option: str = "time") -> float:
    """Read an ISO 8601 instant as UTC seconds since 1970-01-01T00:00:00Z.

    A date alone is that day's midnight UTC; an instant with an offset is moved to
    UTC; an instant without a time zone is refused, since the contract is UTC.

    Parameters
    ----------
    text : str
        For example ``2026-01-01T00:00:00Z``, ``2026-01-01T01:00:00+01:00`` or
        ``2026-01-01``.
    option : str, optional
        The option or column it came from, for the error.

    Returns
    -------
    float
        The seconds.

    Raises
    ------
    InvalidInputError
        If the text is not an ISO 8601 date or instant with a time zone (reason
        ``invalid_time``).

    Examples
    --------
    >>> utc_seconds("1970-01-02T00:00:00Z")
    86400.0
    >>> utc_seconds("1970-01-01T01:00:00+01:00")
    0.0
    """
    value = text.strip()
    try:
        if len(value) == 10:
            day = date.fromisoformat(value)
            moment = datetime(day.year, day.month, day.day, tzinfo=UTC)
        else:
            moment = datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidInputError(
            f"{text!r} is not an ISO 8601 date or instant",
            details={"option": option, "value": text},
            hint="Write it as 2026-01-01T00:00:00Z.",
            reason="invalid_time",
        ) from exc
    if moment.tzinfo is None:
        raise InvalidInputError(
            f"{text!r} has no time zone; the boundaries are in UTC",
            details={"option": option, "value": text},
            hint="End it with Z (UTC) or an offset such as +01:00.",
            reason="invalid_time",
        )
    return (moment - _EPOCH).total_seconds()


def utc_text(seconds: float) -> str:
    """Write UTC seconds since 1970-01-01T00:00:00Z as ISO 8601 with ``Z``.

    Parameters
    ----------
    seconds : float
        The instant; fractions of a second are written only when present.

    Returns
    -------
    str
        For example ``2026-01-01T00:00:00Z``.

    Examples
    --------
    >>> utc_text(86400.0)
    '1970-01-02T00:00:00Z'
    """
    moment = _EPOCH + timedelta(seconds=float(seconds))
    pattern = "%Y-%m-%dT%H:%M:%S.%f" if moment.microsecond else "%Y-%m-%dT%H:%M:%S"
    return moment.strftime(pattern) + "Z"
