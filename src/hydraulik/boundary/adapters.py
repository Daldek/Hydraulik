"""The producers' files as boundaries: Hydrolog, Obserwator and Oceanolog (ADR-0013).

The producers keep their own formats; each function here reads one of them with the
standard library and numpy and returns a validated
:class:`~hydraulik.boundary.model.BoundarySet` with one place. The set records what
was read: ``source`` and ``history`` in words, ``provenance`` with the format, the
name and the SHA-256 of every file, and the ``attribution`` the file carries.

========================  ================================  ==========================
Function                  Format                            Made by
========================  ================================  ==========================
:func:`from_hydrograph`   ``hydrolog-hydrograph-csv``       ``hydrolog route network``
:func:`from_series`       ``obserwator-series-csv``,        ``obserwator series
                          ``obserwator-series-export/1``    export``
:func:`from_harmonics`    ``oceanolog-tide-harmonics/1``    ``oceanolog tide
                                                            harmonics``
:func:`shift_to_datum`    ``oceanolog-sealevel-datum/1``    ``oceanolog sealevel
                                                            datum``
========================  ================================  ==========================
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np

from hydraulik import __version__
from hydraulik.attribution import Attribution, read_csv_attribution
from hydraulik.boundary.model import (
    DAILY_HOUR,
    BoundarySet,
    Datum,
    Float,
    Harmonics,
    Place,
    shift_datum,
    utc_seconds,
    utc_text,
)
from hydraulik.data.names import height_system, present_name, read_field
from hydraulik.data.tables import read_hydrograph
from hydraulik.documents import notice
from hydraulik.exceptions import InputDataError, InvalidInputError, NotFoundError
from hydraulik.nogat_formulas import convert

__all__ = [
    "SERIES_VARIABLES",
    "from_harmonics",
    "from_hydrograph",
    "from_series",
    "shift_to_datum",
]


@dataclass(frozen=True)
class _Format:
    """A producer's file format: its id, the reason of a malformed file, the hint."""

    name: str
    reason: str
    hint: str


_HYDROGRAPH: Final = _Format(
    "hydrolog-hydrograph-csv",
    "invalid_hydrograph",
    "Give a node hydrograph that `hydrolog route network --output-dir` writes "
    "(hydrolog_node-hydrograph_<id>.csv: time_min and discharge_m3s or "
    "discharge_m3_per_s).",
)
_SERIES_HINT: Final = (
    "Give one variable of one station as `obserwator series export --format csv` "
    "or `--format json` writes it (--variables sea_level or --variables Q)."
)
_SERIES_CSV: Final = _Format("obserwator-series-csv", "invalid_series", _SERIES_HINT)
_SERIES_JSON: Final = _Format(
    "obserwator-series-export/1", "invalid_series", _SERIES_HINT
)
_HARMONICS: Final = _Format(
    "oceanolog-tide-harmonics/1",
    "invalid_harmonics",
    "Give the result of `oceanolog tide harmonics --json` "
    "(oceanolog-tide-harmonics/1).",
)
_DATUM_SHIFT: Final = _Format(
    "oceanolog-sealevel-datum/1",
    "invalid_datum_shift",
    "Give the result of `oceanolog sealevel datum --json` "
    "(oceanolog-sealevel-datum/1).",
)

SERIES_VARIABLES: Final[Mapping[tuple[str, str], str]] = MappingProxyType(
    {("sea_level", "m"): "water_level", ("Q", "m3/s"): "discharge"}
)
"""Obserwator's variables (name, unit) that :func:`from_series` reads, and their
quantity of the contract; any other is refused."""

_SERIES_FLAGS: Final = ("value", "missing", "no_phenomenon", "accumulated")
_LENGTH: Final = re.compile(r"P(?=.)(?:(?P<days>\d+)D)?(?:T(?P<hours>\d+)H)?")
_VALUE_HEADER: Final = re.compile(r"(?P<name>.+?) \[(?P<unit>[^\]]+)\]")


def _bad(path: Path, form: _Format, message: str, **details: Any) -> InputDataError:
    return InputDataError(
        f"{path.name}: {message}",
        details={"path": str(path), **details},
        hint=form.hint,
        reason=form.reason,
    )


def _existing(path: str | os.PathLike[str]) -> Path:
    source = Path(path)
    if not source.is_file():
        raise NotFoundError(
            f"file not found: {source}",
            details={"path": str(source)},
            reason="path_missing",
        )
    return source


def _text(path: Path, form: _Format) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise _bad(path, form, "not UTF-8 text") from exc


def _document(
    path: Path, form: _Format, text: str | None = None
) -> tuple[object, Mapping[str, Any]]:
    """Return the parsed file and its domain part (an envelope's ``result``)."""
    try:
        raw = json.loads(_text(path, form) if text is None else text)
    except json.JSONDecodeError as exc:
        raise _bad(path, form, f"not a JSON document ({exc})") from exc
    if not isinstance(raw, Mapping):
        raise _bad(path, form, "not a JSON object")
    schema, result = raw.get("schema"), raw.get("result")
    body: Mapping[str, Any] = raw
    if (
        isinstance(schema, str)
        and schema.endswith("-result/1")
        and isinstance(result, Mapping)
    ):
        body = result
    if body.get("schema") != form.name:
        raise _bad(path, form, f"schema is {body.get('schema')!r}, not {form.name!r}")
    return raw, body


def _input(path: Path, form: _Format) -> dict[str, str]:
    """Return the provenance entry of a file: format, name and SHA-256."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"format": form.name, "name": path.name, "sha256": digest}


def _provenance(*inputs: dict[str, str]) -> dict[str, Any]:
    return {
        "producer": {"tool": "hydraulik", "version": __version__},
        "inputs": list(inputs),
    }


def _source(path: Path, form: _Format) -> str:
    return f"hydraulik {__version__} from {form.name} {path.name}"


def _number(value: object) -> float | None:
    """Return a JSON number as a float; ``None`` for anything else (bool too)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def from_hydrograph(
    path: str | os.PathLike[str], *, place: Place, crs: str, start_s: float
) -> BoundarySet:
    """Read a node hydrograph of Hydrolog as a discharge boundary.

    The table is the one ``hydrolog route network --output-dir`` writes for every
    node (``hydrolog_node-hydrograph_<id>.csv``): ``time_min`` (elapsed minutes from
    0), ``discharge_m3s`` or ``discharge_m3_per_s`` and optionally ``attribution`` and
    ``terms_notice``.

    Parameters
    ----------
    path : path-like
        The CSV table (format ``hydrolog-hydrograph-csv``).
    place : Place
        Where the discharge enters the model.
    crs : str
        ``EPSG:<code>`` of the place.
    start_s : float
        The UTC instant of minute 0 [s since 1970-01-01T00:00:00Z].

    Returns
    -------
    BoundarySet
        One place, the quantity ``discharge`` at ``start_s`` plus the elapsed times.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it is not such a table or has fewer than two rows (``invalid_hydrograph``).
    InvalidInputError
        If the place, the CRS or ``start_s`` break a rule of the contract.
    """
    source = _existing(path)
    if not math.isfinite(start_s):
        raise InvalidInputError(
            f"the start of the hydrograph is {start_s}, not a UTC instant",
            details={"option": "start_s", "value": str(start_s)},
            reason="invalid_times",
        )
    try:
        hydrograph = read_hydrograph(source)
    except InputDataError as exc:
        raise InputDataError(
            str(exc),
            details=exc.details,
            hint=_HYDROGRAPH.hint,
            reason=_HYDROGRAPH.reason,
        ) from exc
    if len(hydrograph.times_s) < 2:
        raise _bad(source, _HYDROGRAPH, "a boundary needs at least two rows")
    times_s = start_s + np.asarray(hydrograph.times_s, dtype=np.float64)
    discharge = np.asarray(hydrograph.discharge_m3s, dtype=np.float64)
    boundary = BoundarySet(
        crs=crs,
        places=(place,),
        times_s=times_s,
        series={"discharge": discharge.reshape(-1, 1)},
        title=f"discharge at {place.name} from the Hydrolog hydrograph {source.name}",
        source=_source(source, _HYDROGRAPH),
        history=(
            (
                f"read discharge_m3s of {source.name} ({_HYDROGRAPH.name}): "
                f"{len(times_s)} instants, minute 0 at {utc_text(start_s)}"
            ),
        ),
        attribution=read_csv_attribution(source),
        provenance=_provenance(_input(source, _HYDROGRAPH)),
    )
    boundary.validate()
    return boundary


@dataclass(frozen=True)
class _Interval:
    """The day of a daily value (Nogat DAT-3.3)."""

    zone: tzinfo
    start: time
    length: timedelta
    ends: bool
    """Whether the date is the one the interval ends on, not the one it begins on."""
    words: str

    def middle_s(self, day: date) -> float:
        """Return the middle of the interval of ``day`` as UTC seconds."""
        begin = datetime.combine(day, self.start)
        if self.ends:
            while (begin + self.length).date() > day:
                begin -= timedelta(days=1)
        first, last = (
            moment.replace(tzinfo=self.zone).timestamp()
            for moment in (begin, begin + self.length)
        )
        return (first + last) / 2.0


@dataclass(frozen=True)
class _Period:
    """The days from ``first`` to ``last`` and their interval, None when not known."""

    first: date
    last: date
    interval: _Interval | None

    def words(self) -> str:
        """Return where the values of these days stand, for the history."""
        limits = [
            f"{word} {day}"
            for word, day in (("from", self.first), ("to", self.last))
            if day not in (date.min, date.max)
        ]
        place = (
            "at 12:00 UTC"
            if self.interval is None
            else f"in the middle of their interval ({self.interval.words})"
        )
        return " ".join([*limits, place])


def _read_periods(path: Path, form: _Format, value: object) -> tuple[_Period, ...]:
    """Return the ``interval`` of a variable by the days it holds for (DAT-3.3).

    One period of every day, unless its meaning changed (``periods``); a day in none of
    them has no known interval.
    """
    periods = value.get("periods") if isinstance(value, Mapping) else None
    if periods is None:
        return (_Period(date.min, date.max, _read_interval(path, form, value)),)
    found: list[_Period] = []
    try:
        if not isinstance(periods, list) or not periods:
            raise ValueError
        for item in periods:
            if not isinstance(item, Mapping):
                raise ValueError
            first, last = (
                open_end if item.get(key) is None else date.fromisoformat(item[key])
                for key, open_end in (("from", date.min), ("to", date.max))
            )
            if last < first:
                raise ValueError
            found.append(_Period(first, last, _read_interval(path, form, item)))
        found.sort(key=lambda period: period.first)
        if any(after.first <= before.last for before, after in pairwise(found)):
            raise ValueError
    except (TypeError, ValueError):
        raise _bad(
            path,
            form,
            "interval.periods are not intervals with from and to that do not overlap",
        ) from None
    return tuple(found)


def _read_interval(path: Path, form: _Format, value: object) -> _Interval | None:
    """Return one interval; ``None`` when it is not known."""
    if value is None or (isinstance(value, Mapping) and value.get("known") is False):
        return None
    fields = value if isinstance(value, Mapping) else {}
    zone, start, length, label = (
        str(fields.get(key)) for key in ("zone", "start", "length", "label")
    )
    found = _LENGTH.fullmatch(length)
    try:
        if found is None or label not in ("start", "end"):
            raise ValueError
        clock = time.fromisoformat(start)
        lasts = timedelta(days=int(found["days"] or 0), hours=int(found["hours"] or 0))
        if clock.tzinfo is not None or not lasts:
            raise ValueError
        return _Interval(
            UTC if zone == "UTC" else ZoneInfo(zone),
            clock,
            lasts,
            label == "end",
            f"{start} {zone}, {length}, the date of its {label}",
        )
    except (ValueError, ZoneInfoNotFoundError):
        raise _bad(
            path,
            form,
            "interval is not {zone, start, length, label} or {known: false}",
        ) from None


@dataclass(frozen=True)
class _Series:
    """A series as read, before it becomes a boundary."""

    variable: str
    unit: str
    times: list[str]
    values: list[float | None]
    flags: list[str | None]
    vertical_crs: str | None
    vertical_epoch: str | None
    attribution: Attribution
    form: _Format
    daily: bool | None = None
    """Whether the file says its times are days (JSON ``time_unit``); None in CSV."""
    periods: tuple[_Period, ...] = (_Period(date.min, date.max, None),)
    """The day of a daily value by its date, as far as the file declares it."""

    def interval(self, day: date) -> _Interval | None:
        """Return the interval of the value of ``day``; None when it is not known."""
        return next(
            (item.interval for item in self.periods if item.first <= day <= item.last),
            None,
        )


def _quantity(path: Path, variables: Sequence[tuple[str, str]], form: _Format) -> str:
    """Return the one variable of the file, refusing any Hydraulik does not read."""
    accepted = ", ".join(f"{name} [{unit}]" for name, unit in SERIES_VARIABLES)
    if not variables:
        raise _bad(path, form, "holds no variable")
    unknown = [pair for pair in variables if pair not in SERIES_VARIABLES]
    if unknown:
        raise InvalidInputError(
            f"{path.name}: {', '.join(f'{n} [{u}]' for n, u in unknown)} is not a "
            f"variable of a boundary; accepted: {accepted}",
            details={
                "path": str(path),
                "value": [f"{name} [{unit}]" for name, unit in unknown],
                "allowed": [f"{name} [{unit}]" for name, unit in SERIES_VARIABLES],
            },
            hint=form.hint,
            reason="unsupported_variable",
        )
    if len(variables) > 1:
        raise _bad(
            path,
            form,
            f"holds {len(variables)} variables; a boundary is read from one",
        )
    return variables[0][0]


def _read_series_csv(path: Path, text: str) -> _Series:
    form = _SERIES_CSV
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        raise _bad(path, form, "is empty")
    header = [cell.strip() for cell in rows[0]]
    columns = [found for cell in header if (found := _VALUE_HEADER.fullmatch(cell))]
    variable = _quantity(
        path, [(found["name"], found["unit"]) for found in columns], form
    )
    unit = next(found["unit"] for found in columns)
    time_column = next((name for name in ("time", "date") if name in header), None)
    if time_column is None:
        raise _bad(path, form, "lacks the column time or date")
    when, value = header.index(time_column), header.index(f"{variable} [{unit}]")
    flag = header.index(f"{variable}_flag") if f"{variable}_flag" in header else None
    named: str | None = "sea_level_datum"
    if named not in header:
        named = present_name(header, "vertical_crs", "Obserwator")
    columns_of_system = [
        None if name is None or name not in header else header.index(name)
        for name in (named, present_name(header, "vertical_epoch", "Obserwator"))
    ]
    times: list[str] = []
    values: list[float | None] = []
    flags: list[str | None] = []
    names: tuple[set[str], set[str]] = (set(), set())
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        if any(cell.strip() for cell in row[len(header) :]):
            raise _bad(
                path,
                form,
                "a row has more values than the header; write decimals with a point",
                row=number,
            )
        try:
            cell = row[value].strip()
            times.append(row[when].strip())
            flags.append(None if flag is None else row[flag].strip() or None)
            for column, seen in zip(columns_of_system, names, strict=True):
                if column is not None and row[column].strip():
                    seen.add(row[column].strip())
            reading = float(cell) if cell else None
        except (IndexError, ValueError):
            raise _bad(
                path, form, "a cell is missing or not a number", row=number
            ) from None
        if reading is not None and not math.isfinite(reading):
            raise _bad(path, form, "a value is not finite", row=number)
        values.append(reading)
    for seen in names:
        if len(seen) > 1:
            raise _bad(path, form, f"names several datums: {', '.join(sorted(seen))}")
    return _Series(
        variable,
        unit,
        times,
        values,
        flags,
        next(iter(names[0]), None),
        next(iter(names[1]), None),
        read_csv_attribution(path),
        form,
    )


def _read_series_json(path: Path, text: str) -> _Series:
    form = _SERIES_JSON
    raw, body = _document(path, form, text)
    if body.get("time_unit") not in ("hour", "day"):
        raise _bad(
            path, form, f"time_unit is {body.get('time_unit')!r}, not hour or day"
        )
    variables, columns = body.get("variables"), body.get("columns")
    if not isinstance(variables, Mapping) or not isinstance(columns, Mapping):
        raise _bad(path, form, "lacks variables or columns")
    units = {
        str(name): str(spec.get("unit"))
        for name, spec in variables.items()
        if isinstance(spec, Mapping)
    }
    if len(units) != len(variables):
        raise _bad(path, form, "a variable has no unit")
    variable = _quantity(path, list(units.items()), form)
    time_key = next((key for key in ("time", "date") if key in columns), None)
    times, readings = columns.get(time_key or "time"), columns.get(variable)
    flags = columns.get(f"{variable}_flag")
    if (
        not isinstance(times, list)
        or not isinstance(readings, list)
        or len(readings) != len(times)
        or not all(isinstance(item, str) for item in times)
        or (
            flags is not None
            and (not isinstance(flags, list) or len(flags) != len(times))
        )
    ):
        raise _bad(
            path,
            form,
            f"columns lacks time (or date) and {variable} of one length",
        )
    values: list[float | None] = []
    for index, item in enumerate(readings):
        reading = _number(item)
        if item is not None and (reading is None or not math.isfinite(reading)):
            raise _bad(
                path, form, f"{variable} has a value that is not a number", index=index
            )
        values.append(reading)
    spec = variables[variable]

    def stated(name: str) -> str | None:
        value = read_field(spec, name, "Obserwator") or read_field(
            body, name, "Obserwator"
        )
        if name == "vertical_epoch" and type(value) in (int, float):
            return str(value)
        if value is not None and not isinstance(value, str):
            raise _bad(path, form, f"{name} is not a text")
        return value or None

    datum = body.get("sea_level_datum")
    if datum is not None and not isinstance(datum, str):
        raise _bad(path, form, "the datum is not a name")
    return _Series(
        variable,
        units[variable],
        [str(item) for item in times],
        values,
        [
            None if item is None else str(item)
            for item in (flags or [None] * len(times))
        ],
        datum or stated("vertical_crs"),
        stated("vertical_epoch"),
        Attribution.from_document(raw),
        form,
        body["time_unit"] == "day",
        _read_periods(path, form, spec.get("interval", body.get("interval"))),
    )


def _series_values(path: Path, series: _Series) -> Float:
    """Return the values, NaN where the flag or an empty cell says missing."""
    form = series.form
    out = np.full(len(series.values), np.nan)
    for index, (value, flag) in enumerate(
        zip(series.values, series.flags, strict=True)
    ):
        if flag is not None and flag not in _SERIES_FLAGS:
            raise _bad(path, form, f"the flag {flag!r} is unknown", index=index)
        if flag == "accumulated":
            raise _bad(
                path,
                form,
                f"value {index + 1} is accumulated over several periods, not one",
                index=index,
            )
        if (flag == "missing") != (value is None) and flag is not None:
            raise _bad(
                path,
                form,
                f"value {index + 1} disagrees with its flag {flag}",
                index=index,
            )
        if value is not None:
            out[index] = value
    return out


def _instant_s(path: Path, form: _Format, text: str, index: int) -> tuple[float, bool]:
    """Return a time as UTC seconds and whether it had no zone (Nogat DAT-3.2).

    Obserwator writes the zone in its JSON, so there a time without one is malformed; a
    CSV may be a person's, and its time is taken as UTC.
    """
    try:
        return utc_seconds(text, option="time"), False
    except InvalidInputError as exc:
        reason = str(exc.details.get("reason"))
        if reason == "time_without_zone" and "T" not in text and " " not in text:
            # A date of eight digits, which is no instant with a Z either
            raise _bad(
                path, form, f"{text!r} is not a date as 2026-01-01", index=index
            ) from exc
        if reason == "time_without_zone" and form is _SERIES_CSV:
            return utc_seconds(f"{text}Z", option="time"), True
        error = _bad(path, form, str(exc), index=index)
        if reason == "time_without_zone":
            error.details["reason"] = reason
        raise error from exc


def _series_times(path: Path, series: _Series) -> tuple[Float, bool, int]:
    """Return the UTC instants, whether they are dates and how many had no zone.

    A date is placed in the middle of the interval the file declares for it, at noon
    UTC without one.
    """
    form = series.form
    daily = {len(text) == 10 for text in series.times}
    if len(daily) > 1:
        raise _bad(path, form, "mixes dates and instants")
    is_daily = daily == {True}
    if series.daily is not None and series.daily != is_daily:
        raise _bad(path, form, "the times do not have the form time_unit says")
    times = np.empty(len(series.times))
    noon_s = convert(float(DAILY_HOUR.value), "h", "s")
    assumed = 0
    for index, text in enumerate(series.times):
        seconds, without_zone = _instant_s(path, form, text, index)
        assumed += without_zone
        if not is_daily:
            times[index] = seconds
            continue
        day = date.fromisoformat(text.strip())
        interval = series.interval(day)
        times[index] = seconds + noon_s if interval is None else interval.middle_s(day)
    if np.any(np.diff(times) <= 0.0):
        raise _bad(path, form, "the times do not increase")
    return times, is_daily, assumed


def from_series(
    path: str | os.PathLike[str],
    *,
    place: Place,
    crs: str,
    datum: Datum | None = None,
) -> BoundarySet:
    """Read a station series that Obserwator exported as a boundary.

    The layout is chosen by content: a JSON object is ``obserwator-series-export/1``
    (bare or the ``result`` of an ``obserwator-result/1`` envelope), anything else the
    CSV of ``obserwator series export --format csv`` (UTF-8 with or without BOM, CRLF
    or LF; a ``time`` or ``date`` column, ``<V> [<unit>]``, optionally ``<V>_flag``;
    other columns are ignored). The file holds exactly one variable of
    :data:`SERIES_VARIABLES`: ``sea_level`` [m] becomes ``water_level``, ``Q`` [m3/s]
    ``discharge``. An instant is moved to UTC; one without a zone is UTC in a CSV, with
    the notice ``assumed_utc``. A daily date (``YYYY-MM-DD``), the mean of its day, is
    placed in the middle of the ``interval`` that the JSON declares for the variable
    (Nogat DAT-3.3), that of the date's period where its meaning changed
    (``periods``), at 12:00 UTC without one. A missing value (empty, null or
    flagged ``missing``) stays NaN in the series.

    Obserwator's exports name no datum so far, so a water level needs ``datum`` from
    the caller (the gauge's ``sea_level_datum`` in Obserwator's catalog and its epoch).
    A file that names its system of heights (``vertical_crs``, ``sea_level_datum`` or
    ``datum``) must agree with it, by the key of DAT-5.2; one that names its
    ``vertical_epoch`` too needs no ``datum``.

    Parameters
    ----------
    path : path-like
        The CSV or JSON file.
    place : Place
        The gauge's place in the model.
    crs : str
        ``EPSG:<code>`` of the place.
    datum : Datum or None, optional
        The datum of a water level; refused with a discharge.

    Returns
    -------
    BoundarySet
        One place, the quantity ``water_level`` or ``discharge``.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it is not such an export, holds several variables, an unknown or
        ``accumulated`` flag, times that do not increase or fewer than two values
        (``invalid_series``), or its JSON has a time without a zone
        (``time_without_zone``).
    InvalidInputError
        If the variable is not one of :data:`SERIES_VARIABLES`
        (``unsupported_variable``), a water level has no ``datum``
        (``datum_missing``), the file names another datum (``datum_mismatch``), a
        discharge is given a datum (``option_not_applicable``), or the place or the
        CRS break a rule of the contract.
    """
    source = _existing(path)
    text = _text(source, _SERIES_CSV)
    series = (
        _read_series_json(source, text)
        if text.lstrip().startswith("{")
        else _read_series_csv(source, text)
    )
    form = series.form
    quantity = SERIES_VARIABLES[(series.variable, series.unit)]
    values = _series_values(source, series)
    if int(np.isfinite(values).sum()) < 2:
        raise _bad(source, form, "a boundary needs at least two values")
    times_s, is_daily, assumed = _series_times(source, series)
    datum = _series_datum(source, quantity, datum, series)
    missing = int(np.isnan(values).sum())
    placed = ""
    if is_daily:
        placed = "; daily means placed " + ", ".join(
            period.words() for period in series.periods
        )
    boundary = BoundarySet(
        crs=crs,
        places=(place,),
        times_s=times_s,
        series={quantity: values.reshape(-1, 1)},
        datum=datum,
        title=f"{quantity} at {place.name} from the Obserwator series {source.name}",
        source=_source(source, form),
        history=(
            (
                f"read {series.variable} [{series.unit}] of {source.name} "
                f"({form.name}) as {quantity}: {len(values)} instants, {missing} "
                f"missing{placed}"
            ),
        ),
        attribution=series.attribution,
        provenance=_provenance(_input(source, form)),
        notices=()
        if not assumed
        else (
            notice(
                "warning",
                "assumed_utc",
                f"{assumed} times of {source.name} have no time zone and are read as "
                "UTC",
                f"godziny bez strefy czasowej w {source.name}: {assumed}; odczytano je "
                "jako UTC",
            ),
        ),
    )
    boundary.validate()
    return boundary


def _series_datum(
    path: Path, quantity: str, datum: Datum | None, series: _Series
) -> Datum | None:
    """Return the datum of the series: the caller's, or the one the file states."""
    named, epoch = series.vertical_crs, series.vertical_epoch
    if quantity != "water_level":
        if datum is not None:
            raise InvalidInputError(
                f"{path.name} holds {quantity}; a datum belongs to a water level",
                details={"option": "datum_name", "path": str(path)},
                reason="option_not_applicable",
            )
        return None
    if datum is None and named is not None and epoch is not None:
        return Datum(named, epoch)
    if datum is None:
        raise InvalidInputError(
            f"{path.name} names no datum and epoch of the sea level; give both",
            details={"option": "datum_name", "path": str(path)},
            hint="Give the gauge's sea_level_datum from Obserwator's station "
            "catalog and its epoch.",
            reason="datum_missing",
        )
    stated = Datum(named or datum.name, epoch or datum.epoch)
    if not stated.agrees(datum):
        raise InvalidInputError(
            f"{path.name} is on {stated.label}, not on {datum.label}",
            details={"path": str(path), "datums": [stated.name, datum.name]},
            hint="Give the datum the file names, or shift it with "
            "`oceanolog sealevel datum`.",
            reason="datum_mismatch",
        )
    return datum


def from_harmonics(
    path: str | os.PathLike[str],
    *,
    place: Place,
    crs: str,
    datum_epoch: str,
    significant_only: bool = True,
    constituents: Sequence[str] | None = None,
) -> BoundarySet:
    """Read the tidal constituents of Oceanolog as a harmonic water level.

    The document is ``oceanolog-tide-harmonics/1``, bare or the ``result`` of an
    ``oceanolog-result/1`` envelope, with exactly one analysis. Amplitudes and
    Greenwich phase lags (UTC) are taken as given, the mean level Z0 is the
    analysis's ``mean_m`` on the document's ``series_vertical_crs`` (``series_datum`` in
    older ones). A linear trend of the analysis is not
    represented: when it is not zero, ``history`` records it.

    Parameters
    ----------
    path : path-like
        The JSON document.
    place : Place
        The gauge's place in the model.
    crs : str
        ``EPSG:<code>`` of the place.
    datum_epoch : str
        The epoch of that system.
    significant_only : bool, optional
        Keep only the constituents the analysis marks ``significant`` (default);
        ignored with ``constituents``.
    constituents : sequence of str or None, optional
        The constituents to keep, in this order, named as in the document.

    Returns
    -------
    BoundarySet
        One place, kind ``harmonic``, on that system at ``datum_epoch``.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it is not such a document, a constituent is malformed or named twice
        (``invalid_harmonics``), it names no ``series_vertical_crs`` (``datum_missing``)
        or no constituent is significant (``no_constituents``).
    InvalidInputError
        If it holds several analyses (``several_analyses``), ``constituents`` names
        one the analysis lacks (``unknown_constituent``) or one twice
        (``duplicate_constituent``), or the place, the CRS or the epoch break a rule
        of the contract.
    """
    source = _existing(path)
    form = _HARMONICS
    raw, body = _document(source, form)
    analyses = body.get("analyses")
    if not isinstance(analyses, list) or not analyses:
        raise _bad(source, form, "holds no analysis")
    if len(analyses) > 1:
        raise InvalidInputError(
            f"{source.name} holds {len(analyses)} analyses; a boundary takes one",
            details={"path": str(source), "value": len(analyses)},
            hint="Run `oceanolog tide harmonics --periods record`.",
            reason="several_analyses",
        )
    analysis = analyses[0]
    if not isinstance(analysis, Mapping):
        raise _bad(source, form, "the analysis is not an object")
    series_datum = read_field(body, "series_vertical_crs", "Oceanolog")
    if not isinstance(series_datum, str) or not series_datum.strip():
        raise InputDataError(
            f"{source.name}: the analysis names no system of its levels",
            details={"path": str(source)},
            hint="Run `oceanolog tide harmonics --series-datum <the gauge's datum>`.",
            reason="datum_missing",
        )
    mean_m = _number(analysis.get("mean_m"))
    trend = _number(analysis.get("trend_m_per_day"))
    if mean_m is None or trend is None:
        raise _bad(source, form, "the analysis lacks mean_m or trend_m_per_day")
    table = _constituents(source, analysis.get("constituents"))
    chosen = _choose(source, table, significant_only, constituents)
    amplitude_m = np.array([[table[name][0] for name in chosen]])
    phase_deg = np.array([[table[name][1] for name in chosen]])
    code = read_field(body, "station_code", "Oceanolog")
    station = f"station {code}, " if isinstance(code, str) else ""
    history = [
        f"read {len(chosen)} constituents and the mean level of {source.name} "
        f"({form.name}, {station}{analysis.get('first_time')} to "
        f"{analysis.get('last_time')})"
    ]
    if trend != 0.0:
        history.append(
            f"the trend of the analysis, {trend:+.6g} m/day, is not represented "
            "and was not applied"
        )
    boundary = BoundarySet(
        crs=crs,
        places=(place,),
        times_s=np.empty(0),
        series={},
        datum=Datum(series_datum, datum_epoch),
        harmonics=Harmonics(tuple(chosen), amplitude_m, phase_deg, np.array([mean_m])),
        title=f"tide at {place.name} from the Oceanolog harmonics {source.name}",
        source=_source(source, form),
        history=tuple(history),
        attribution=Attribution.from_document(raw),
        provenance=_provenance(_input(source, form)),
    )
    boundary.validate()
    return boundary


def _constituents(path: Path, items: object) -> dict[str, tuple[float, float, bool]]:
    """Return amplitude [m], phase [deg] and significance by constituent name."""
    form = _HARMONICS
    if not isinstance(items, list):
        raise _bad(path, form, "the analysis lacks constituents")
    table: dict[str, tuple[float, float, bool]] = {}
    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            raise _bad(path, form, f"constituent {index + 1} is not an object")
        name, significant = item.get("name"), item.get("significant")
        amplitude, phase = (
            _number(item.get("amplitude_m")),
            _number(item.get("phase_deg")),
        )
        if (
            not isinstance(name, str)
            or not name
            or not isinstance(significant, bool)
            or amplitude is None
            or phase is None
            or not (math.isfinite(amplitude) and math.isfinite(phase))
            or amplitude < 0.0
        ):
            raise _bad(
                path,
                form,
                f"constituent {index + 1} lacks a name, amplitude_m, phase_deg or "
                "significant",
            )
        if name in table:
            raise _bad(path, form, f"the constituent {name} is given twice")
        table[name] = (amplitude, phase, significant)
    return table


def _choose(
    path: Path,
    table: Mapping[str, tuple[float, float, bool]],
    significant_only: bool,
    constituents: Sequence[str] | None,
) -> list[str]:
    """Return the names to keep: those asked for, else all or the significant."""
    if constituents is not None:
        names = list(constituents)
        unknown = [name for name in names if name not in table]
        if unknown:
            raise InvalidInputError(
                f"{path.name}: the analysis has no {', '.join(unknown)}",
                details={
                    "option": "constituents",
                    "value": unknown,
                    "allowed": list(table),
                    "path": str(path),
                },
                reason="unknown_constituent",
            )
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise InvalidInputError(
                f"the constituents {', '.join(repeated)} are asked for twice",
                details={"option": "constituents", "value": repeated},
                reason="duplicate_constituent",
            )
        if not names:
            raise InvalidInputError(
                "no constituent is asked for",
                details={"option": "constituents"},
                reason="no_constituents",
            )
        return names
    names = [
        name
        for name, (_, _, significant) in table.items()
        if significant or not significant_only
    ]
    if not names:
        raise InputDataError(
            f"{path.name}: no constituent is "
            f"{'significant' if significant_only else 'given'}",
            details={"path": str(path)},
            hint="Take every constituent (significant_only=False), name those to "
            "keep (constituents) or run `oceanolog tide harmonics` on a longer "
            "series.",
            reason="no_constituents",
        )
    return names


def shift_to_datum(boundary: BoundarySet, path: str | os.PathLike[str]) -> BoundarySet:
    """Move the water level of a boundary to the datum of an Oceanolog result.

    The document is ``oceanolog-sealevel-datum/1``, bare or the ``result`` of an
    ``oceanolog-result/1`` envelope. Its ``shift_m`` is added to every level (or to
    the mean level of harmonics). The new datum is the document's ``vertical_crs`` or
    ``datum``; its
    epoch the reference years (``2023`` or ``2022-2023``) for the rule
    ``reference_years``, the boundary's own epoch for the rule ``shift``.

    Parameters
    ----------
    boundary : BoundarySet
        A set with a water level on the document's ``series_vertical_crs`` (or
        ``series_datum``).
    path : path-like
        The JSON document.

    Returns
    -------
    BoundarySet
        A copy on the new datum; ``history`` says why, ``provenance`` lists the
        document and ``attribution`` adds its lines.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it is not such a document (``invalid_datum_shift``) or names no
        ``series_vertical_crs`` (``datum_missing``).
    InvalidInputError
        If the boundary has no water level (``datum_without_water_level``) or is not
        on the document's ``series_vertical_crs`` (``datum_mismatch``).
    """
    source = _existing(path)
    form = _DATUM_SHIFT
    raw, body = _document(source, form)
    if boundary.datum is None:
        raise InvalidInputError(
            "only a water level is shifted to another datum",
            details={"path": str(source)},
            reason="datum_without_water_level",
        )
    series_datum = read_field(body, "series_vertical_crs", "Oceanolog")
    name = read_field(body, "vertical_crs", "Oceanolog")
    rule, shift_m = body.get("datum_rule"), _number(body.get("shift_m"))
    if not isinstance(name, str) or not name.strip():
        raise _bad(source, form, "names no output datum")
    if shift_m is None or not math.isfinite(shift_m):
        raise _bad(source, form, "shift_m is not a number")
    if not isinstance(series_datum, str) or not series_datum.strip():
        raise InputDataError(
            f"{source.name}: names no system of the levels it shifts, so their datum "
            "is unknown",
            details={"path": str(source)},
            hint="Run `oceanolog sealevel datum --series-datum <the gauge's datum>`.",
            reason="datum_missing",
        )
    if height_system(series_datum) != height_system(boundary.datum.name):
        raise InvalidInputError(
            f"{source.name} shifts levels on {series_datum}; the boundary is on "
            f"{boundary.datum.label}",
            details={
                "path": str(source),
                "datums": [series_datum, boundary.datum.name],
            },
            hint="Give the result of `oceanolog sealevel datum` for the boundary's "
            "datum.",
            reason="datum_mismatch",
        )
    epoch = _epoch(source, body, rule, boundary.datum)
    shifted = shift_datum(
        boundary,
        to=Datum(name, epoch),
        shift_m=shift_m,
        why=f"{source.name} ({form.name}, datum_rule {rule})",
    )
    inputs = list(boundary.provenance.get("inputs", []))
    shifted = replace(
        shifted,
        attribution=Attribution.of(
            boundary.attribution, Attribution.from_document(raw)
        ),
        provenance={
            **_provenance(),
            **boundary.provenance,
            "inputs": [*inputs, _input(source, form)],
        },
    )
    shifted.validate()
    return shifted


def _epoch(path: Path, body: Mapping[str, Any], rule: object, datum: Datum) -> str:
    """Return the epoch of the output datum: the reference years, or the input's."""
    if rule == "shift":
        return datum.epoch
    if rule != "reference_years":
        raise _bad(
            path, _DATUM_SHIFT, f"datum_rule is {rule!r}, not reference_years or shift"
        )
    first, last = body.get("first_year"), body.get("last_year")
    if (
        isinstance(first, bool)
        or isinstance(last, bool)
        or not isinstance(first, int)
        or not isinstance(last, int)
        or last < first
    ):
        raise _bad(path, _DATUM_SHIFT, "the reference years are not two years in order")
    return f"{first}" if first == last else f"{first}-{last}"
