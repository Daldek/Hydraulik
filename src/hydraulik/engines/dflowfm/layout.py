"""The files of a D-Flow FM model directory and of its run (DIMRset_2027.01).

D-Flow FM names everything after the MDU file: the model ``<name>.mdu`` writes its
results into ``DFM_OUTPUT_<name>/`` (``[output] OutputDir`` when set), as
``<name>_map.nc`` and ``<name>_his.nc``, and its diagnostics into ``<name>.dia`` in that
folder. Times in the MDU are counted from ``[time] RefDate`` in ``[time] Tunit``; the
result files count seconds from the same date (``seconds since <RefDate> 00:00:00
+00:00``). This module reads those facts from an MDU without HYDROLIB-core, so running
and reading a model stays light.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

from hydraulik.exceptions import InputDataError, InvalidInputError, NotFoundError
from hydraulik.nogat_formulas import UNITS, Constant, Source, TierBSpec, convert

__all__ = [
    "DIA_ERROR_PREFIXES",
    "OUTPUT_PREFIX",
    "TIER_B",
    "ModelLayout",
    "find_mdu",
    "read_layout",
    "seconds_since",
]

OUTPUT_PREFIX: Final = "DFM_OUTPUT_"
"""The default results folder of a model is this prefix and the name of its MDU."""

DIA_ERROR_PREFIXES: Final = ("** ERROR", "** FATAL")
"""How D-Flow FM starts the lines of an error in its diagnostics (``.dia``) file."""

_UNIT_S: Final = {
    "S": convert(1.0, "s", "s"),
    "M": convert(1.0, "min", "s"),
    "H": convert(1.0, "h", "s"),
    "D": convert(1.0, "d", "s"),
}
"""Seconds per ``[time] Tunit`` of an MDU, by the units table (CMP-4.3)."""
_SECONDS: Final = {
    "second": _UNIT_S["S"],
    "minute": _UNIT_S["M"],
    "hour": _UNIT_S["H"],
    "day": _UNIT_S["D"],
}
"""Seconds per CF time unit, by the units table (CMP-4.3)."""
_SINCE: Final = re.compile(
    r"\s*(?P<unit>second|minute|hour|day)s?\s+since\s+"
    r"(?P<date>\d{4}-\d{1,2}-\d{1,2})"
    r"(?:[T ](?P<clock>\d{1,2}:\d{2}(?::\d{2}(?:\.\d*)?)?))?"
    r"\s*(?P<zone>Z|UTC|GMT|[+-]\d{1,2}(?::?\d{2})?)?\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ModelLayout:
    """Where a D-Flow FM model is and where its run writes.

    Attributes
    ----------
    directory : Path
        The model (or run) directory, which holds the MDU.
    name : str
        The name of the model: the MDU file without ``.mdu``.
    mdu : Path
        The MDU file.
    refdate_s : float
        ``[time] RefDate`` at 00:00 as UTC seconds since 1970-01-01T00:00:00Z.
    tstart_s, tstop_s : float
        Start and end of the simulation [s after ``RefDate``].
    output_dir : Path
        The folder the results go to.
    map_file, his_file, dia_file : Path
        The map, the history and the diagnostics of the run.
    """

    directory: Path
    name: str
    mdu: Path
    refdate_s: float
    tstart_s: float
    tstop_s: float
    output_dir: Path
    map_file: Path
    his_file: Path
    dia_file: Path


def find_mdu(directory: Path, name: str | None = None) -> Path:
    """Return the MDU file of a model directory.

    Parameters
    ----------
    directory : Path
        The model directory.
    name : str or None, optional
        The model name; ``None`` takes the only ``*.mdu`` of the directory.

    Returns
    -------
    Path
        The MDU file.

    Raises
    ------
    NotFoundError
        If the directory or the MDU does not exist (reason ``mdu_missing``).
    InvalidInputError
        If ``name`` is ``None`` and the directory has several MDU files (reason
        ``ambiguous_model``).
    """
    if name is not None:
        path = directory / f"{name}.mdu"
        if path.is_file():
            return path
        candidates: list[Path] = []
    else:
        candidates = sorted(directory.glob("*.mdu")) if directory.is_dir() else []
        if len(candidates) == 1:
            return candidates[0]
    if len(candidates) > 1:
        raise InvalidInputError(
            f"{directory} holds several D-Flow FM models; name the one to use",
            details={"path": str(directory), "models": [p.stem for p in candidates]},
            reason="ambiguous_model",
        )
    raise NotFoundError(
        f"no D-Flow FM model (.mdu) in {directory}",
        details={"path": str(directory), "name": name},
        hint="Name a directory written by the D-Flow FM model writer.",
        reason="mdu_missing",
    )


def _mdu_values(path: Path) -> dict[tuple[str, str], str]:
    """Return the ``(section, key)`` to value pairs of an MDU, lower-case keys."""
    values: dict[tuple[str, str], str] = {}
    section = ""
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
        elif "=" in line:
            key, value = line.split("=", 1)
            values[(section, key.strip().lower())] = value.strip()
    return values


def _number(values: dict[tuple[str, str], str], key: str, default: float) -> float:
    text = values.get(("time", key), "")
    if not text:
        return default
    try:
        return float(text)
    except ValueError as exc:
        raise InputDataError(
            f"[time] {key} = {text!r} is not a number",
            details={"key": key, "value": text},
            reason="invalid_mdu",
        ) from exc


def read_layout(directory: str | Path, name: str | None = None) -> ModelLayout:
    """Read where a model is and where its run writes, from its MDU.

    Parameters
    ----------
    directory : str or Path
        The model (or run) directory.
    name : str or None, optional
        The model name; ``None`` takes the only ``*.mdu`` of the directory.

    Returns
    -------
    ModelLayout
        The MDU, its times and the files of its run.

    Raises
    ------
    NotFoundError, InvalidInputError
        See :func:`find_mdu`.
    InputDataError
        If ``[time] RefDate``, ``Tunit``, ``TStart`` or ``TStop`` cannot be read
        (reason ``invalid_mdu``).
    """
    folder = Path(directory)
    mdu = find_mdu(folder, name)
    values = _mdu_values(mdu)
    refdate = values.get(("time", "refdate"), "")
    unit = values.get(("time", "tunit"), "S").upper() or "S"
    try:
        day = datetime.strptime(refdate, "%Y%m%d").replace(tzinfo=UTC)
    except ValueError as exc:
        raise InputDataError(
            f"[time] RefDate = {refdate!r} is not a date YYYYMMDD",
            details={"path": str(mdu), "key": "RefDate", "value": refdate},
            reason="invalid_mdu",
        ) from exc
    if unit not in _UNIT_S:
        raise InputDataError(
            f"[time] Tunit = {unit!r} is none of S, M, H, D",
            details={"path": str(mdu), "key": "Tunit", "value": unit},
            reason="invalid_mdu",
        )
    zone_h = _number(values, "tzone", 0.0)
    refdate_s = (day - timedelta(hours=zone_h)).timestamp()
    factor = _UNIT_S[unit]
    tstart_s = _number(values, "tstart", 0.0) * factor
    tstop_s = _number(values, "tstop", 0.0) * factor
    stem = mdu.stem
    output = values.get(("output", "outputdir"), "")
    output_dir = folder / output if output else folder / f"{OUTPUT_PREFIX}{stem}"
    map_name = values.get(("output", "mapfile"), "") or f"{stem}_map.nc"
    his_name = values.get(("output", "hisfile"), "") or f"{stem}_his.nc"
    return ModelLayout(
        directory=folder,
        name=stem,
        mdu=mdu,
        refdate_s=refdate_s,
        tstart_s=tstart_s,
        tstop_s=tstop_s,
        output_dir=output_dir,
        map_file=output_dir / map_name,
        his_file=output_dir / his_name,
        dia_file=output_dir / f"{stem}.dia",
    )


def seconds_since(units: str) -> tuple[float, float]:
    """Read CF time units ``<unit> since <date>[ <time>][ <zone>]``.

    Parameters
    ----------
    units : str
        For example ``seconds since 2026-01-01 00:00:00 +00:00``, as D-Flow FM writes.

    Returns
    -------
    tuple of float
        Seconds per unit and the reference instant as UTC seconds since
        1970-01-01T00:00:00Z; a value ``v`` is the instant ``reference + v * factor``.

    Raises
    ------
    InputDataError
        If the units are not of that form (reason ``invalid_time_units``).

    Examples
    --------
    >>> seconds_since("minutes since 1970-01-01 01:00:00 +01:00")
    (60.0, 0.0)
    """
    found = _SINCE.match(units)
    if found is None:
        raise InputDataError(
            f"time units {units!r} are not '<unit> since <date>'",
            details={"units": units},
            reason="invalid_time_units",
        )
    moment = datetime.fromisoformat(
        f"{_iso_date(found['date'])}T{_iso_clock(found['clock'] or '00:00')}"
    ).replace(tzinfo=UTC)
    zone = (found["zone"] or "").upper()
    if zone and zone not in ("Z", "UTC", "GMT"):
        sign = -1.0 if zone.startswith("-") else 1.0
        digits = zone[1:].replace(":", "")
        hours = float(digits[:2] if len(digits) > 2 else digits)
        minutes = float(digits[2:]) if len(digits) > 2 else 0.0
        moment -= timedelta(hours=sign * hours, minutes=sign * minutes)
    return _SECONDS[found["unit"].lower()], moment.timestamp()


def _iso_date(text: str) -> str:
    year, month, day = text.split("-")
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def _iso_clock(text: str) -> str:
    parts = text.split(":")
    hour, minute = int(parts[0]), int(parts[1])
    second = parts[2] if len(parts) > 2 else "00"
    whole, _, fraction = second.partition(".")
    clock = f"{hour:02d}:{minute:02d}:{int(whole):02d}"
    return f"{clock}.{fraction}" if fraction else clock


_TIME_CONSTANTS: Final = tuple(
    Constant(
        name=f"seconds_per_{name}",
        value=UNITS[unit].factor,
        unit=f"s/{unit}",
        source=UNITS[unit].source,
    )
    for name, unit in (("minute", "min"), ("hour", "h"), ("day", "d"))
)
_CF = Source(
    citation="CF Conventions 1.11, section 4.4 Time Coordinate",
    locator="units of the form <unit> since <reference date and time>, the "
    "reference in UTC when it names no time zone; the standard (gregorian) calendar",
    url="https://cfconventions.org/Data/cf-conventions/cf-conventions-1.11/"
    "cf-conventions.html#time-coordinate",
)


TIER_B: Final = (
    TierBSpec(
        name="cf_time_units",
        function="hydraulik.engines.dflowfm.layout.seconds_since",
        definition="CF time units <unit> since <date>[ <time>][ <zone>] as the "
        "seconds of a unit and the reference instant in UTC seconds since "
        "1970-01-01: a value v is the instant reference + v times the factor",
        convention="seconds, minutes, hours or days; a zone of +hh:mm is "
        "subtracted from the reference, none (or Z, UTC, GMT) is UTC; seconds per "
        "unit by the units table (CMP-4.3)",
        source=_CF,
        constants=_TIME_CONSTANTS,
    ),
    TierBSpec(
        name="boundary_time_units",
        function="hydraulik.boundary.netcdf._seconds",
        definition="the time of a hydraulik-boundary/1 file as UTC seconds since "
        "1970-01-01: the reference of its CF units plus each value times the "
        "seconds of the unit",
        convention="the reference without a time zone or in UTC and the standard, "
        "gregorian or proleptic_gregorian calendar, others refused; a masked value "
        "is a gap (NaN); seconds per unit by the units table (CMP-4.3)",
        source=Source(
            citation="Hydraulik, the boundary contract hydraulik-boundary/1",
            locator="docs/BOUNDARY.md, the time coordinate; CF Conventions 1.11, "
            "section 4.4",
        ),
        constants=_TIME_CONSTANTS,
    ),
    TierBSpec(
        name="mdu_times",
        function="hydraulik.engines.dflowfm.layout.read_layout",
        definition="the times of an MDU as UTC seconds: RefDate (yyyymmdd) at "
        "midnight of the zone Tzone hours east of UTC; TStart and TStop as seconds "
        "from it, their values times the seconds of Tunit (S, M, H or D)",
        convention="Tunit S and Tzone 0 when absent, as D-Flow FM takes them; the "
        "result files count seconds from the same RefDate; seconds per unit by the "
        "units table (CMP-4.3)",
        source=Source(
            citation="Deltares, D-Flow Flexible Mesh User Manual (DIMRset_2027.01), "
            "the MDU file",
            locator="[time] RefDate, Tzone, Tunit, TStart, TStop; Hydraulik "
            "ADR-0016 (RefDate the UTC day of the start, Tzone = 0)",
        ),
        constants=_TIME_CONSTANTS,
    ),
)
"""The conventions of the times of D-Flow FM and of the CF files (CMP-2.2)."""
