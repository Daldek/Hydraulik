"""``boundary build`` and ``boundary read``: the boundary file of a model (ADR-0013).

``boundary build`` reads one producer's file (Hydrolog, Obserwator or Oceanolog) with
the adapters of :mod:`hydraulik.boundary.adapters` and writes it as a
``hydraulik-boundary/1`` NetCDF file; ``boundary read`` describes such a file. The
boundary package needs numpy, so it is imported inside the functions (AGI-7.3).
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from hydraulik._formula_versions import current
from hydraulik.catalog.dispatch import find_command
from hydraulik.documents import BoundaryDocument, PlanDocument
from hydraulik.exceptions import InvalidInputError
from hydraulik.operations._support import (
    extra_blocker,
    file_dicts,
    missing_extras,
    refuse_option,
    require_extras,
)
from hydraulik.output import Writer, plan_file

if TYPE_CHECKING:
    from hydraulik.boundary.model import BoundarySet

__all__ = ["build_boundary", "read_boundary"]

_INPUTS: Final = ("hydrograph", "series", "harmonics")
"""The inputs; the option of each is its name with ``_file``, and one is given."""

_PACKAGES: Final = ("numpy", "netCDF4", "pyproj")
"""What reading and writing a boundary file needs (the extras ``model``, ``sfincs``)."""

_NOT_FOR: Final[dict[str, tuple[str, ...]]] = {
    "hydrograph": ("datum_name", "datum_epoch", "datum_shift_file", "constituents"),
    "series": ("start", "constituents"),
    "harmonics": ("start", "datum_name"),
}
"""The options that do not apply to each input."""

_WHY_NOT: Final[dict[str, str]] = {
    "hydrograph": "does not apply to a discharge from a Hydrolog hydrograph",
    "series": "does not apply to an Obserwator series",
    "harmonics": "does not apply to Oceanolog harmonics",
}

_HINT_NOT: Final[dict[str, str]] = {
    "hydrograph": "A discharge has no datum; --start is the UTC instant of minute 0.",
    "series": "The series carries its own UTC instants; --constituents is for "
    "--harmonics-file.",
    "harmonics": "The document names its datum (series_datum) and has no time; give "
    "only its epoch with --datum-epoch.",
}


def _input(hydrograph: object, series: object, harmonics: object) -> str:
    """Return the one input given, or refuse the combination."""
    given = [
        name
        for name, value in zip(_INPUTS, (hydrograph, series, harmonics), strict=True)
        if value is not None
    ]
    if not given:
        raise refuse_option(
            "hydrograph_file",
            "is required here, or --series-file or --harmonics-file",
            "missing_option",
            "Give one producer's file: a Hydrolog hydrograph (--hydrograph-file), an "
            "Obserwator series (--series-file) or Oceanolog harmonics "
            "(--harmonics-file).",
        )
    if len(given) > 1:
        options = [f"{name}_file" for name in given]
        raise InvalidInputError(
            f"Options {', '.join(options)} exclude each other (group input)",
            details={"option": options[0], "options": options, "group": "input"},
            hint="Give one producer's file per boundary file.",
            reason="exclusive_options",
        )
    return given[0]


def _check_options(source: str, given: dict[str, object]) -> None:
    """Refuse the options that do not apply to ``source`` and ask for the missing."""
    for option in _NOT_FOR[source]:
        if given[option] is not None:
            raise refuse_option(
                option, _WHY_NOT[source], "option_not_applicable", _HINT_NOT[source]
            )
    if source == "hydrograph" and given["start"] is None:
        raise refuse_option(
            "start",
            "is required with --hydrograph-file",
            "missing_option",
            "Give the UTC instant of minute 0 of the hydrograph, for example "
            "2026-01-01T00:00:00Z.",
        )
    if source == "harmonics" and given["datum_epoch"] is None:
        raise refuse_option(
            "datum_epoch",
            (
                "is required with --harmonics-file: the epoch of the document's "
                "series_datum"
            ),
            "datum_missing",
            "Give the epoch of the gauge's datum, for example 2000.0.",
        )


def _read_input(
    source: str,
    path: str | os.PathLike[str],
    *,
    name: str,
    x: float,
    y: float,
    crs: str,
    start: str | None,
    datum_name: str | None,
    datum_epoch: str | None,
    datum_shift: str | os.PathLike[str] | None,
    constituents: Sequence[str] | None,
) -> BoundarySet:
    """Read the producer's file as a boundary set, shifted when asked."""
    from hydraulik.boundary.adapters import (
        from_harmonics,
        from_hydrograph,
        from_series,
        shift_to_datum,
    )
    from hydraulik.boundary.model import Datum, Place, utc_seconds

    place = Place(name, float(x), float(y), name)
    if source == "hydrograph":
        assert start is not None
        boundary = from_hydrograph(
            path, place=place, crs=crs, start_s=utc_seconds(start, option="start")
        )
    elif source == "series":
        datum = (
            None
            if datum_name is None and datum_epoch is None
            else Datum(datum_name or "", datum_epoch or "")
        )
        boundary = from_series(path, place=place, crs=crs, datum=datum)
    else:
        assert datum_epoch is not None
        boundary = from_harmonics(
            path,
            place=place,
            crs=crs,
            datum_epoch=datum_epoch,
            constituents=None if constituents is None else list(constituents),
        )
    if datum_shift is not None:
        boundary = shift_to_datum(boundary, datum_shift)
    return boundary


def _computation() -> dict[str, Any]:
    """Return who computes the file, for its provenance (Nogat DAT-7.1)."""
    command = "boundary build"
    versions = current()
    return {
        "command": command,
        "computation_version": find_command(command).computation_version,
        **({"formula_versions": versions} if versions else {}),
    }


def _document(boundary: BoundarySet, files: list[dict[str, Any]]) -> BoundaryDocument:
    from hydraulik.boundary.netcdf import describe_boundary

    document = BoundaryDocument(**describe_boundary(boundary), files=files)
    document.attribute(boundary.attribution)
    document.notices.extend(boundary.notices)
    return document


def build_boundary(
    *,
    hydrograph_file: str | os.PathLike[str] | None = None,
    series_file: str | os.PathLike[str] | None = None,
    harmonics_file: str | os.PathLike[str] | None = None,
    name: str,
    x: float,
    y: float,
    crs: str,
    start: str | None = None,
    datum_name: str | None = None,
    datum_epoch: str | None = None,
    datum_shift_file: str | os.PathLike[str] | None = None,
    constituents: list[str] | None = None,
    output: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> BoundaryDocument | PlanDocument:
    """Write one producer's file as a ``hydraulik-boundary/1`` NetCDF file.

    The file holds one place, ``name`` at (``x``, ``y``), which is also the name of its
    boundary. Exactly one input is read: a node hydrograph of Hydrolog
    (``hydrolog-hydrograph-csv``, a discharge), a station series that Obserwator
    exported (``obserwator-series-csv`` or ``obserwator-series-export/1``, a water
    level or a discharge) or the tidal constituents of Oceanolog
    (``oceanolog-tide-harmonics/1``, a harmonic water level). Water levels on different
    datums are never mixed; only an explicit ``datum_shift_file`` (the result of
    ``oceanolog sealevel datum``) moves a level to another datum. The contract is
    ``docs/BOUNDARY.md``.

    Parameters
    ----------
    hydrograph_file : path-like or None, optional
        A node hydrograph of ``hydrolog route network`` (``time_min``,
        ``discharge_m3s``). One of ``hydrograph_file``, ``series_file`` and
        ``harmonics_file``.
    series_file : path-like or None, optional
        The CSV or JSON of ``obserwator series export``: ``sea_level`` [m] becomes a
        water level, ``Q`` [m3/s] a discharge.
    harmonics_file : path-like or None, optional
        The result of ``oceanolog tide harmonics`` with one analysis; its mean level
        and constituents are on the document's ``series_datum``.
    name : str
        The place and its boundary, for example ``sea`` or ``river``.
    x, y : float
        The place in ``crs`` [unit of the CRS: m, or degrees for a geographic CRS].
    crs : str
        ``EPSG:<code>`` of ``x`` and ``y``.
    start : str or None, optional
        The UTC instant (ISO 8601) of minute 0 of a hydrograph; required with
        ``hydrograph_file``, refused otherwise.
    datum_name, datum_epoch : str or None, optional
        The datum of an Obserwator ``sea_level`` series and its epoch (Obserwator's
        exports name none). With ``harmonics_file`` only ``datum_epoch`` applies
        (required): the document names its ``series_datum``. A discharge takes neither.
    datum_shift_file : path-like or None, optional
        The result of ``oceanolog sealevel datum`` (``oceanolog-sealevel-datum/1``)
        that moves the water level to its ``datum``.
    constituents : list of str or None, optional
        The constituents to keep, as the harmonics name them (``harmonics_file`` only);
        the significant ones when not given.
    output : path-like
        The ``.nc`` file to write (exactly one file).
    force : bool, optional
        Replace the file when it exists.
    check : bool, optional
        Plan without effects; the input is read when numpy is installed.

    Returns
    -------
    BoundaryDocument or PlanDocument
        ``hydraulik-boundary/1`` with the written file in ``files`` (its
        ``attribution`` and ``terms_notice`` are those of the producers' files, also
        written into the NetCDF file), or the ``hydraulik-plan/1`` of ``check``.

    Raises
    ------
    InvalidInputError
        If the combination of options is wrong (reasons ``missing_option``,
        ``exclusive_options``, ``option_not_applicable``, ``datum_missing``), the
        output is not a ``.nc`` file (``not_allowed``), or the adapters refuse the
        input (among others ``datum_missing``, ``datum_mismatch``,
        ``unsupported_variable``, ``unknown_constituent``, ``invalid_time``,
        ``invalid_crs``).
    NotFoundError
        If an input file does not exist (``path_missing``).
    InputDataError
        If an input file is malformed (``invalid_hydrograph``, ``invalid_series``,
        ``invalid_harmonics``, ``invalid_datum_shift``, ``no_constituents``).
    MissingDependencyError
        If numpy, netCDF4 or pyproj is not installed (extras ``model`` and
        ``sfincs``).
    ConflictError
        If ``output`` exists without ``force`` or lies inside a store.

    Examples
    --------
    >>> build_boundary(
    ...     hydrograph_file="q.csv", name="river", x=501000.0, y=600050.0,
    ...     crs="EPSG:2180", output="q.nc",
    ... )
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.InvalidInputError: --start: is required with --hydrograph-file
    """
    source = _input(hydrograph_file, series_file, harmonics_file)
    _check_options(
        source,
        {
            "start": start,
            "datum_name": datum_name,
            "datum_epoch": datum_epoch,
            "datum_shift_file": datum_shift_file,
            "constituents": constituents,
        },
    )
    if Path(output).suffix != ".nc":
        raise InvalidInputError(
            f"--output: {Path(output).name} is not a NetCDF file (.nc)",
            details={"option": "output", "value": str(output), "allowed": [".nc"]},
            hint="Name the boundary file <name>.nc.",
            reason="not_allowed",
        )
    path = {
        "hydrograph": hydrograph_file,
        "series": series_file,
        "harmonics": harmonics_file,
    }[source]
    assert path is not None
    plan = plan_file(output, force=force)
    file_name = Path(output).name

    def read() -> BoundarySet:
        return _read_input(
            source,
            path,
            name=name,
            x=x,
            y=y,
            crs=crs,
            start=start,
            datum_name=datum_name,
            datum_epoch=datum_epoch,
            datum_shift=datum_shift_file,
            constituents=constituents,
        )

    if check:
        steps = [f"read the {source} {Path(path).name}"]
        notices: tuple[dict[str, str], ...] = ()
        if not missing_extras(["numpy"]):
            planned_set = read()
            steps, notices = list(planned_set.history), planned_set.notices
        steps.append(
            f"write the boundary file {file_name} (hydraulik-boundary/1) to "
            f"{plan.directory}"
        )
        planned = PlanDocument.from_write_plan(
            plan,
            steps=steps,
            blockers=[extra_blocker(item) for item in missing_extras(_PACKAGES)],
        )
        planned.notices.extend(notices)
        return planned
    require_extras(*_PACKAGES)
    boundary = read()
    from hydraulik.boundary.netcdf import write_boundary_file

    boundary = replace(
        boundary, provenance={**boundary.provenance, "computation": _computation()}
    )
    with Writer(plan) as writer:
        write_boundary_file(writer.staged_path(file_name), boundary)
        records = writer.commit()
    return _document(boundary, file_dicts(records))


def read_boundary(*, boundary_file: str | os.PathLike[str]) -> BoundaryDocument:
    """Describe a ``hydraulik-boundary/1`` file: its places, datum, time and series.

    Parameters
    ----------
    boundary_file : path-like
        The NetCDF file, written by ``boundary build`` or by another producer of the
        contract (Koga).

    Returns
    -------
    BoundaryDocument
        ``hydraulik-boundary/1`` with a summary of each series (minimum, maximum,
        missing values) or the constituents, the ``attribution`` and
        ``terms_notice`` of the file and no ``files``.

    Raises
    ------
    NotFoundError
        If the file does not exist (``path_missing``).
    InputDataError
        If it is not a readable file of the contract (``invalid_netcdf``,
        ``not_a_boundary_file``, ``invalid_boundary``, ``datum_missing``).
    MissingDependencyError
        If its kind is not read by this version (``boundary_kind_unsupported``), or
        numpy, netCDF4 or pyproj is not installed.
    """
    require_extras(*_PACKAGES)
    from hydraulik.boundary.netcdf import read_boundary_file

    return _document(read_boundary_file(boundary_file), [])
