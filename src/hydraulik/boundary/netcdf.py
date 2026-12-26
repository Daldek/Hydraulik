"""The NetCDF file of ``hydraulik-boundary/1``: write, read and describe (ADR-0013).

The file is NetCDF-4 with the CF conventions 1.11 (``docs/BOUNDARY.md``). The global
attributes ``hydraulik_schema`` and ``hydraulik_kind`` say what it is; ``station`` is
the dimension of the places (``station_name``, ``boundary_name``, ``x``, ``y`` and the
grid mapping ``crs``), ``time`` the UTC instants of a time series, ``constituent`` the
constituents of a harmonic water level. A reader that does not handle a kind refuses
it with ``missing_dependency`` and never averages a profile into a level.
Reading and writing need numpy, netCDF4 and pyproj (the extras ``sfincs`` and
``model``).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

import numpy as np

from hydraulik import __version__
from hydraulik._optional import require
from hydraulik.attribution import Attribution
from hydraulik.boundary.model import (
    KINDS,
    QUANTITIES,
    READABLE_KINDS,
    SCHEMA,
    BoundarySet,
    Datum,
    Float,
    Harmonics,
    Place,
    utc_text,
)
from hydraulik.data.names import decimal_year, height_system, read_field
from hydraulik.exceptions import (
    InputDataError,
    InvalidInputError,
    MissingDependencyError,
    NotFoundError,
)
from hydraulik.nogat_formulas import convert

__all__ = [
    "TIME_UNITS",
    "describe_boundary",
    "read_boundary_file",
    "write_boundary_file",
]

TIME_UNITS: Final = "seconds since 1970-01-01 00:00:00"
"""The units of ``time`` that Hydraulik writes; CF takes a reference without a time
zone as UTC."""

_TIME_UNITS: Final = re.compile(
    r"\s*(?P<unit>seconds?|minutes?|hours?|days?)\s+since\s+"
    r"(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})"
    r"(?:[T ](?P<hour>\d{1,2}):(?P<minute>\d{2})(?::(?P<second>\d{2}(?:\.\d+)?))?)?"
    r"\s*(?P<zone>Z|UTC|GMT|[+-]00:?00)?\s*",
    re.IGNORECASE,
)
_SECONDS: Final = {
    name: convert(1.0, unit, "s")
    for name, unit in (("second", "s"), ("minute", "min"), ("hour", "h"), ("day", "d"))
}
"""Seconds per CF time unit, by the units table (Tier B ``cf_time_units`` of
:mod:`hydraulik.engines.dflowfm.layout`)."""


def _modules() -> tuple[Any, Any]:
    netcdf4 = require("netCDF4", "sfincs")
    pyproj = require("pyproj", "model")
    return netcdf4, pyproj


def _crs_attributes(pyproj: Any, crs: str) -> tuple[dict[str, Any], bool]:
    """Return the grid mapping attributes of a CRS and whether it is geographic."""
    try:
        parsed = pyproj.CRS.from_user_input(crs)
    except pyproj.exceptions.CRSError as exc:
        raise InvalidInputError(
            f"{crs} is not a CRS that PROJ knows",
            details={"option": "crs", "value": crs},
            reason="invalid_crs",
        ) from exc
    attributes: dict[str, Any] = {
        key: value
        for key, value in parsed.to_cf().items()
        if isinstance(value, str | int | float)
    }
    attributes["epsg_code"] = crs
    return attributes, bool(parsed.is_geographic)


def write_boundary_file(path: str | os.PathLike[str], boundary: BoundarySet) -> None:
    """Write a boundary as a ``hydraulik-boundary/1`` NetCDF file.

    Parameters
    ----------
    path : path-like
        The file to write (replaced when it exists; the caller stages it).
    boundary : BoundarySet
        The boundary; it is validated first.

    Raises
    ------
    InvalidInputError
        If the boundary breaks a rule of the contract (:meth:`BoundarySet.validate`).
    MissingDependencyError
        If netCDF4 or pyproj is not installed.
    """
    boundary.validate()
    netcdf4, pyproj = _modules()
    crs_attributes, geographic = _crs_attributes(pyproj, boundary.crs)
    with netcdf4.Dataset(Path(path), "w", format="NETCDF4") as dataset:
        dataset.setncatts(
            {
                "Conventions": "CF-1.11",
                "hydraulik_schema": SCHEMA,
                "hydraulik_kind": boundary.kind,
                "title": boundary.title,
                "source": boundary.source,
                "history": "\n".join(boundary.history),
                "date_created": utc_text(datetime.now(UTC).timestamp() // 1),
                "attribution": "\n".join(boundary.attribution.lines),
                "terms_notice": "\n".join(boundary.attribution.notice),
                "provenance": json.dumps(dict(boundary.provenance), sort_keys=True),
                "hydraulik_version": __version__,
            }
        )
        if boundary.kind == "timeSeries":
            dataset.setncattr("featureType", "timeSeries")
        dataset.createDimension("station", len(boundary.places))
        crs = dataset.createVariable("crs", "i4")
        crs.setncatts(crs_attributes)
        _strings(dataset, "station_name", [p.name for p in boundary.places]).setncatts(
            {"long_name": "name of the place", "cf_role": "timeseries_id"}
        )
        _strings(
            dataset, "boundary_name", [p.boundary for p in boundary.places]
        ).setncatts(
            {
                "long_name": "the boundary of the place: the places of one boundary, "
                "in file order, are the points of one line"
            }
        )
        for axis, values in (
            ("x", [p.x for p in boundary.places]),
            ("y", [p.y for p in boundary.places]),
        ):
            variable = dataset.createVariable(axis, "f8", ("station",))
            variable[:] = np.asarray(values, dtype=np.float64)
            if geographic:
                name = "longitude" if axis == "x" else "latitude"
                units = "degrees_east" if axis == "x" else "degrees_north"
            else:
                name, units = f"projection_{axis}_coordinate", "m"
            variable.setncatts(
                {"standard_name": name, "units": units, "axis": axis.upper()}
            )
        if boundary.harmonics is None:
            _write_series(dataset, boundary)
        else:
            _write_harmonics(dataset, boundary, boundary.harmonics)


_SPELLINGS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "metre": "m",
        "metres": "m",
        "meter": "m",
        "meters": "m",
        "m3/s": "m3 s-1",
        "m^3/s": "m3 s-1",
        "m^3 s^-1": "m3 s-1",
        "m**3 s**-1": "m3 s-1",
        "m/s": "m s-1",
        "m s^-1": "m s-1",
        "m s**-1": "m s-1",
        "deg": "degree",
        "degrees": "degree",
        "psu": "1e-3",
        "0.001": "1e-3",
        "degc": "degree_celsius",
        "celsius": "degree_celsius",
        "degrees_celsius": "degree_celsius",
        "degree_e": "degrees_east",
        "degree_east": "degrees_east",
        "degrees_e": "degrees_east",
        "degree_n": "degrees_north",
        "degree_north": "degrees_north",
        "degrees_n": "degrees_north",
    }
)
"""Other UDUNITS spellings of the units of the contract, in lower case."""


def _check_units(path: Path, variable: Any, expected: tuple[str, ...]) -> None:
    """Refuse a variable whose ``units`` are not those of the contract.

    The contract has one unit per variable, so a file with another breaks it; a file
    that names none is taken in the unit of the contract.
    """
    units = _attribute(variable, "units")
    if units is None:
        return
    text = " ".join(units.split()).lower()
    if _SPELLINGS.get(text, text) in {unit.lower() for unit in expected}:
        return
    raise _bad(
        path,
        f"{variable.name} has the units {units!r}, the contract has "
        f"{' or '.join(repr(unit) for unit in expected)}",
        "invalid_boundary",
        unit=units,
        expected=list(expected),
    )


def _strings(dataset: Any, name: str, values: list[str]) -> Any:
    variable = dataset.createVariable(name, str, ("station",))
    variable[:] = np.asarray(values, dtype=object)
    return variable


def _datum_attributes(datum: Datum | None) -> dict[str, str | float]:
    """Return the system of heights and its epoch, named as Nogat DAT-5.2 does."""
    if datum is None:
        return {}
    return {
        "vertical_crs": height_system(datum.name),
        "vertical_epoch": decimal_year(datum.epoch),
    }


def _write_series(dataset: Any, boundary: BoundarySet) -> None:
    dataset.createDimension("time", int(np.asarray(boundary.times_s).size))
    time = dataset.createVariable("time", "f8", ("time",))
    time[:] = np.asarray(boundary.times_s, dtype=np.float64)
    time.setncatts(
        {
            "standard_name": "time",
            "units": TIME_UNITS,
            "calendar": "standard",
            "axis": "T",
        }
    )
    for name in boundary.quantities:
        quantity = QUANTITIES[name]
        variable = dataset.createVariable(
            name, "f8", ("time", "station"), fill_value=np.nan
        )
        variable[:] = np.asarray(boundary.series[name], dtype=np.float64)
        variable.setncatts(
            {
                "standard_name": quantity.standard_name,
                "long_name": quantity.long_name,
                "units": quantity.units,
                "coordinates": "time station_name x y",
                "grid_mapping": "crs",
                **(_datum_attributes(boundary.datum) if name == "water_level" else {}),
            }
        )


def _write_harmonics(dataset: Any, boundary: BoundarySet, harmonics: Harmonics) -> None:
    dataset.createDimension("constituent", len(harmonics.constituents))
    names = dataset.createVariable("constituent_name", str, ("constituent",))
    names[:] = np.asarray(harmonics.constituents, dtype=object)
    names.setncattr("long_name", "name of the tidal constituent")
    for name, values, attributes in (
        (
            "amplitude",
            harmonics.amplitude_m,
            {"long_name": "amplitude of the water level", "units": "m"},
        ),
        (
            "phase",
            harmonics.phase_deg,
            {
                "long_name": "Greenwich phase lag of the water level, in UTC",
                "units": "degree",
            },
        ),
    ):
        variable = dataset.createVariable(name, "f8", ("station", "constituent"))
        variable[:] = np.asarray(values, dtype=np.float64)
        variable.setncatts(
            {**attributes, "coordinates": "station_name x y", "grid_mapping": "crs"}
        )
    mean = dataset.createVariable("mean_level", "f8", ("station",))
    mean[:] = np.asarray(harmonics.mean_level_m, dtype=np.float64)
    mean.setncatts(
        {
            "standard_name": QUANTITIES["water_level"].standard_name,
            "long_name": "mean water level (Z0) above the datum",
            "units": "m",
            "coordinates": "station_name x y",
            "grid_mapping": "crs",
            **_datum_attributes(boundary.datum),
        }
    )


def _bad(path: Path, message: str, reason: str, **details: Any) -> InputDataError:
    return InputDataError(
        f"{path.name}: {message}",
        details={"path": str(path), **details},
        hint="Give a file of hydraulik-boundary/1 (docs/BOUNDARY.md), for example "
        "the output of `hydraulik boundary build`.",
        reason=reason,
    )


def _attribute(holder: Any, name: str) -> str | None:
    return str(holder.getncattr(name)) if name in holder.ncattrs() else None


def _present(provenance: Mapping[str, Any]) -> dict[str, Any]:
    """Return a provenance in the form of Nogat DAT-7.1.

    A file from before Hydraulik 0.3.0 has the name of the tool as ``producer`` and
    its ``version`` beside it.
    """
    tool = provenance.get("producer")
    if not isinstance(tool, str):
        return dict(provenance)
    rest = {k: v for k, v in provenance.items() if k not in ("producer", "version")}
    version = str(provenance.get("version") or "unknown")
    return {"producer": {"tool": tool, "version": version}, **rest}


def _text_list(value: Any) -> list[str]:
    return [str(item) for item in np.asarray(value, dtype=object).ravel()]


def _numbers(variable: Any) -> Float:
    """Return the values of a variable, NaN where the file has its fill value."""
    return np.asarray(
        np.ma.filled(np.ma.asarray(variable[:], dtype=np.float64), np.nan),
        dtype=np.float64,
    )


def _check_dimensions(path: Path, variable: Any, wanted: tuple[str, ...]) -> None:
    """Refuse a variable in another order of its dimensions than the contract's."""
    if tuple(variable.dimensions) != wanted:
        raise _bad(
            path,
            f"{variable.name} has the dimensions {tuple(variable.dimensions)}, not "
            f"({', '.join(wanted)})",
            "invalid_boundary",
        )


def _seconds(path: Path, variable: Any) -> Float:
    """Return the values of ``time`` as UTC seconds since 1970-01-01."""
    units = _attribute(variable, "units") or ""
    calendar = (_attribute(variable, "calendar") or "standard").lower()
    found = _TIME_UNITS.fullmatch(units)
    if found is None or calendar not in {
        "standard",
        "gregorian",
        "proleptic_gregorian",
    }:
        raise _bad(
            path,
            f"time has units {units!r} and calendar {calendar!r}, not '<unit> since "
            "<UTC date>' of the standard calendar",
            "invalid_boundary",
        )
    second = float(found["second"] or 0.0)
    reference = datetime(
        int(found["year"]),
        int(found["month"]),
        int(found["day"]),
        int(found["hour"] or 0),
        int(found["minute"] or 0),
        int(second),
        tzinfo=UTC,
    )
    origin = reference.timestamp() + (second - int(second))
    factor = _SECONDS[found["unit"].lower().rstrip("s")]
    return np.asarray(origin + factor * _numbers(variable), dtype=np.float64)


def _datum(path: Path, variable: Any) -> Datum:
    """Return the datum of a level, named as Nogat DAT-5.2 does or as before."""
    attributes = {name: _attribute(variable, name) for name in variable.ncattrs()}
    name, epoch = (
        read_field(attributes, field, "Hydraulik")
        for field in ("vertical_crs", "vertical_epoch")
    )
    if not name or not epoch:
        raise _bad(
            path,
            "the water level names no datum and epoch (vertical_crs and "
            "vertical_epoch)",
            "datum_missing",
        )
    return Datum(name, epoch)


def read_boundary_file(path: str | os.PathLike[str]) -> BoundarySet:
    """Read a ``hydraulik-boundary/1`` file.

    Parameters
    ----------
    path : path-like
        The NetCDF file.

    Returns
    -------
    BoundarySet
        The places, the series or the harmonics, the datum, the attribution and the
        provenance; validated.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If it is not a readable file of the contract (reasons ``invalid_netcdf``,
        ``not_a_boundary_file``, ``invalid_boundary``, ``datum_missing``) or breaks a
        rule of the contract.
    MissingDependencyError
        If its kind is specified but not read by this version (``timeSeriesProfile``,
        ``qh``; reason ``boundary_kind_unsupported``), or netCDF4 or pyproj is not
        installed.
    """
    source = Path(path)
    if not source.is_file():
        raise NotFoundError(
            f"boundary file not found: {source}",
            details={"path": str(source)},
            reason="path_missing",
        )
    netcdf4, _ = _modules()
    try:
        dataset = netcdf4.Dataset(source)
    except OSError as exc:
        raise _bad(
            source, f"not a readable NetCDF file ({exc})", "invalid_netcdf"
        ) from exc
    with dataset:
        try:
            boundary = _read(source, dataset)
            boundary.validate()
        except InvalidInputError as exc:
            raise _bad(
                source, str(exc), "invalid_boundary", rule=exc.details.get("reason")
            ) from exc
        except (TypeError, ValueError) as exc:
            # A variable of another shape or type, a date that does not exist
            raise _bad(source, str(exc), "invalid_boundary") from exc
    return boundary


def _read(source: Path, dataset: Any) -> BoundarySet:
    schema = _attribute(dataset, "hydraulik_schema")
    if schema != SCHEMA:
        raise _bad(
            source,
            f"hydraulik_schema is {schema!r}, not {SCHEMA!r}",
            "not_a_boundary_file",
        )
    kind = _attribute(dataset, "hydraulik_kind")
    if kind not in KINDS:
        raise _bad(
            source,
            f"hydraulik_kind is {kind!r}, not one of {', '.join(KINDS)}",
            "invalid_boundary",
        )
    if kind not in READABLE_KINDS:
        raise MissingDependencyError(
            f"{source.name}: the kind {kind} of {SCHEMA} is specified, but this "
            "Hydraulik does not read it",
            details={
                "path": str(source),
                "kind": kind,
                "readable": list(READABLE_KINDS),
            },
            hint="A later Hydraulik reads it; a profile is never averaged into a "
            "depth-averaged value on the way.",
            reason="boundary_kind_unsupported",
        )
    variables = dataset.variables
    needed = ("crs", "station_name", "boundary_name", "x", "y")
    missing = [name for name in needed if name not in variables]
    if missing:
        raise _bad(
            source, f"lacks {', '.join(missing)}", "invalid_boundary", missing=missing
        )
    crs = _attribute(variables["crs"], "epsg_code")
    if crs is None:
        raise _bad(source, "the variable crs has no epsg_code", "invalid_boundary")
    _, geographic = _crs_attributes(_modules()[1], crs)
    _check_units(source, variables["x"], ("degrees_east" if geographic else "m",))
    _check_units(source, variables["y"], ("degrees_north" if geographic else "m",))
    places = tuple(
        Place(name, float(x), float(y), boundary)
        for name, boundary, x, y in zip(
            _text_list(variables["station_name"][:]),
            _text_list(variables["boundary_name"][:]),
            _numbers(variables["x"]),
            _numbers(variables["y"]),
            strict=True,
        )
    )
    lines = _attribute(dataset, "attribution") or ""
    notice = _attribute(dataset, "terms_notice") or ""
    try:
        provenance = json.loads(_attribute(dataset, "provenance") or "{}")
    except json.JSONDecodeError as exc:
        raise _bad(source, "provenance is not JSON", "invalid_boundary") from exc
    common: dict[str, Any] = {
        "crs": crs,
        "places": places,
        "title": _attribute(dataset, "title") or "",
        "source": _attribute(dataset, "source") or "",
        "history": tuple(
            line for line in (_attribute(dataset, "history") or "").splitlines() if line
        ),
        "attribution": Attribution(
            tuple(line for line in lines.splitlines() if line),
            tuple(line for line in notice.splitlines() if line),
        ),
        "provenance": _present(provenance) if isinstance(provenance, Mapping) else {},
    }
    if kind == "harmonic":
        return _read_harmonics(source, dataset, common)
    return _read_series(source, dataset, common)


def _read_series(source: Path, dataset: Any, common: dict[str, Any]) -> BoundarySet:
    variables = dataset.variables
    if "time" not in variables:
        raise _bad(
            source, "a time series without the variable time", "invalid_boundary"
        )
    times = _seconds(source, variables["time"])
    series: dict[str, Float] = {}
    for name in QUANTITIES:
        if name not in variables:
            continue
        variable = variables[name]
        _check_dimensions(source, variable, ("time", "station"))
        _check_units(source, variable, (QUANTITIES[name].units,))
        series[name] = _numbers(variable)
    datum = (
        _datum(source, variables["water_level"]) if "water_level" in series else None
    )
    return BoundarySet(times_s=times, series=series, datum=datum, **common)


def _read_harmonics(source: Path, dataset: Any, common: dict[str, Any]) -> BoundarySet:
    variables = dataset.variables
    needed = ("constituent_name", "amplitude", "phase", "mean_level")
    missing = [name for name in needed if name not in variables]
    if missing:
        raise _bad(
            source, f"lacks {', '.join(missing)}", "invalid_boundary", missing=missing
        )

    each = ("station", "constituent")
    for name, units, dimensions in (
        ("amplitude", "m", each),
        ("phase", "degree", each),
        ("mean_level", "m", ("station",)),
    ):
        _check_units(source, variables[name], (units,))
        _check_dimensions(source, variables[name], dimensions)
    harmonics = Harmonics(
        tuple(_text_list(variables["constituent_name"][:])),
        _numbers(variables["amplitude"]),
        _numbers(variables["phase"]),
        _numbers(variables["mean_level"]),
    )
    return BoundarySet(
        times_s=np.empty(0, dtype=np.float64),
        series={},
        datum=_datum(source, variables["mean_level"]),
        harmonics=harmonics,
        **common,
    )


def describe_boundary(
    boundary: BoundarySet | str | os.PathLike[str],
) -> dict[str, Any]:
    """Return the JSON form of a boundary: its metadata and a summary of each series.

    Parameters
    ----------
    boundary : BoundarySet or path-like
        The boundary, or a ``hydraulik-boundary/1`` file, read with
        :func:`read_boundary_file`.

    Returns
    -------
    dict
        The fields of ``hydraulik-boundary/1`` without ``schema``, ``attribution``,
        ``terms_notice`` and ``files`` (the document adds them): ``kind``,
        ``title``, ``source``, ``crs``, ``vertical_crs``, ``vertical_epoch``,
        ``quantities``, ``places``, ``boundaries``, ``time``, ``series``,
        ``constituents``, ``mean_level_m``, ``history`` and ``provenance``.

    Raises
    ------
    NotFoundError, InputDataError, MissingDependencyError
        As :func:`read_boundary_file`, when ``boundary`` is a file.
    """
    if not isinstance(boundary, BoundarySet):
        boundary = read_boundary_file(boundary)
    places = [
        {
            "name": place.name,
            "boundary": place.boundary,
            "x": place.x,
            "y": place.y,
            "quantities": list(boundary.quantities_at(index)),
        }
        for index, place in enumerate(boundary.places)
    ]
    boundaries = [
        {
            "name": name,
            "places": [p.name for p in boundary.places if p.boundary == name],
        }
        for name in dict.fromkeys(p.boundary for p in boundary.places)
    ]
    time: dict[str, Any] | None = None
    series: dict[str, Any] = {}
    if boundary.harmonics is None:
        times = np.asarray(boundary.times_s, dtype=np.float64)
        steps = np.diff(times)
        regular = bool(np.allclose(steps, steps[0])) if steps.size else False
        time = {
            "start": utc_text(times[0]),
            "end": utc_text(times[-1]),
            "steps": int(times.size),
            "step_s": float(steps[0]) if regular else None,
        }
        for name in boundary.quantities:
            values = boundary.series[name]
            finite = values[np.isfinite(values)]
            series[name] = {
                "units": QUANTITIES[name].units,
                "min": float(finite.min()) if finite.size else None,
                "max": float(finite.max()) if finite.size else None,
                "missing": int(values.size - finite.size),
            }
    constituents: list[dict[str, Any]] | None = None
    if boundary.harmonics is not None:
        harmonics = boundary.harmonics
        constituents = [
            {
                "name": name,
                "amplitude_m": [float(a) for a in harmonics.amplitude_m[:, index]],
                "phase_deg": [float(p) for p in harmonics.phase_deg[:, index]],
            }
            for index, name in enumerate(harmonics.constituents)
        ]
    return {
        "kind": boundary.kind,
        "title": boundary.title,
        "source": boundary.source,
        "crs": boundary.crs,
        "vertical_crs": None
        if boundary.datum is None
        else height_system(boundary.datum.name),
        "vertical_epoch": None
        if boundary.datum is None
        else decimal_year(boundary.datum.epoch),
        "quantities": list(boundary.quantities),
        "places": places,
        "boundaries": boundaries,
        "time": time,
        "series": series,
        "constituents": constituents,
        "mean_level_m": None
        if boundary.harmonics is None
        else [float(z) for z in boundary.harmonics.mean_level_m],
        "history": list(boundary.history),
        "provenance": dict(boundary.provenance),
    }
