"""The small tables that Hydraulik reads and writes: rain, hydrograph, stations.

All are CSV with a header and the units in the column names (DEV-8.2):

* a **rain table** has ``time_min`` (the end of each step, strictly regular, the first
  step starts at 0) and ``depth_mm`` (the depth that fell in the step). It is what
  ``hydraulik rainfall build`` writes and ``hydraulik model build`` reads, and it has
  the shape of a Hydrolog hyetograph (``HyetographResult``);
* a **hydrograph table** has ``time_min`` (elapsed) and ``discharge_m3s`` or
  ``discharge_m3_per_s`` (its name in Nogat DAT-4.1), the form in
  which Hydrolog hands a hydrograph to Hydraulik (``hydrolog route network
  --output-dir`` writes one ``hydrolog_node-hydrograph_<id>.csv`` for each node of a
  river network).
  ``hydraulik swmm run`` and ``hydraulik model couple`` read it as the inflow of a
  node;
* a **station table** has ``name``, ``x_m`` and ``y_m``: the points where
  ``hydraulik model build`` asks SFINCS for the water level.

Only the standard library is needed to read them; a rain table gives the arrays that
the SFINCS writer takes. The trailing columns ``attribution`` and ``terms_notice`` of a
rain or hydrograph table carry what the data providers' terms require
(:mod:`hydraulik.attribution`); the readers take the value columns by name, and the
commands read the attribution with :func:`hydraulik.attribution.read_csv_attribution`.
:mod:`hydraulik.data.formulas` declares their conventions (Nogat CMP-2.2), and the
conversions read the constants of those rows from :mod:`hydraulik._formula_constants`,
since ``import hydraulik`` loads this module and must not load NumPy.
"""

from __future__ import annotations

import csv
import io
import math
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from hydraulik._formula_constants import CONSTANTS
from hydraulik.attribution import Attribution
from hydraulik.data.names import present_name
from hydraulik.exceptions import InputDataError, NotFoundError

__all__ = [
    "HYDROGRAPH_COLUMNS",
    "RAIN_COLUMNS",
    "STATION_COLUMNS",
    "Hydrograph",
    "RainTable",
    "rain_table_from_series",
    "read_hydrograph",
    "read_rain_table",
    "read_station_table",
    "render_rain_table",
]

RAIN_COLUMNS: Final = ("time_min", "depth_mm")
HYDROGRAPH_COLUMNS: Final = ("time_min", "discharge_m3_per_s")
STATION_COLUMNS: Final = ("name", "x_m", "y_m")


def _overfull(row: Sequence[str], header: Sequence[str]) -> bool:
    """Tell whether a row has more values than the header has columns.

    A decimal comma splits a number in two, and the columns after it would be read one
    place off.
    """
    return any(cell.strip() for cell in row[len(header) :])


_OVERFULL: Final = (
    "has more values than the header; write decimals with a point (1.5, not 1,5)"
)


def _read_columns(
    path: Path, columns: tuple[str, ...], reason: str
) -> list[list[float]]:
    """Return the numeric columns of a CSV file, one list per column.

    A column is found by its name in ``columns`` or by one that name replaces.
    """
    if not path.is_file():
        raise NotFoundError(
            f"table not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )

    def fail(why: str, row: int | None = None) -> InputDataError:
        return InputDataError(
            f"{path.name}: {why}",
            details={"path": str(path), **({} if row is None else {"row": row})},
            hint=f"Columns: {', '.join(columns)}.",
            reason=reason,
        )

    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise fail("not UTF-8 text") from exc
    reader = csv.reader(io.StringIO(text, newline=""))
    header = [cell.strip() for cell in next(reader, [])]
    found = {name: present_name(header, name, "Hydrolog") for name in columns}
    missing = [name for name, column in found.items() if column is None]
    if missing:
        raise fail(f"lacks the columns {', '.join(missing)}")
    position = [header.index(column) for column in found.values() if column]
    values: list[list[float]] = [[] for _ in columns]
    for number, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        if _overfull(row, header):
            raise fail(_OVERFULL, number)
        try:
            numbers = [float(row[index]) for index in position]
        except (IndexError, ValueError):
            raise fail("a value is missing or not a number", number) from None
        if not all(math.isfinite(n) for n in numbers):
            raise fail("a value is not finite", number)
        for column, value in zip(values, numbers, strict=True):
            column.append(value)
    if not values[0]:
        raise fail("has no rows")
    return values


@dataclass(frozen=True)
class RainTable:
    """Uniform rain as the depth of each step of a regular hyetograph.

    Attributes
    ----------
    step_min : float
        Length of a step [min].
    depth_mm : tuple of float
        Depth that fell in each step [mm], not negative.
    """

    step_min: float
    depth_mm: tuple[float, ...]

    @property
    def step_s(self) -> float:
        """float: length of a step [s]."""
        return self.step_min * CONSTANTS["rain_step_seconds"]["seconds_per_minute"]

    @property
    def duration_min(self) -> float:
        """float: length of the rain [min]."""
        return self.step_min * len(self.depth_mm)

    @property
    def total_mm(self) -> float:
        """float: total depth [mm], the correctly rounded sum of the steps."""
        return math.fsum(self.depth_mm)

    @property
    def peak_intensity_mm_h(self) -> float:
        """float: intensity of the heaviest step [mm/h]."""
        per_hour = CONSTANTS["rain_peak_intensity"]["minutes_per_hour"]
        return max(self.depth_mm) * per_hour / self.step_min


def read_rain_table(path: str | Path) -> RainTable:
    r"""Read a rain table (``time_min``, ``depth_mm``).

    Parameters
    ----------
    path : str or Path
        The CSV file.

    Returns
    -------
    RainTable
        The regular series.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If a column is missing, a value is not a number, a row has more values than
        the header (a decimal comma), a depth is negative, or the times are not strictly
        regular from the first step (``time_min`` is the end of each step, so the first
        value is the step).

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "rain.csv"
    ...     _ = p.write_text("time_min,depth_mm\n5,1.0\n10,3.0\n")
    ...     table = read_rain_table(p)
    >>> table.step_min, table.total_mm
    (5.0, 4.0)
    """
    source = Path(path)
    times, depths = _read_columns(source, RAIN_COLUMNS, "invalid_rain_table")
    return rain_table_from_series(
        times, depths, name=source.name, details={"path": str(source)}
    )


def rain_table_from_series(
    times_min: Sequence[float],
    depth_mm: Sequence[float],
    *,
    name: str,
    details: dict[str, object] | None = None,
    reason: str = "invalid_rain_table",
) -> RainTable:
    """Check the end time and the depth of each step and return them as a table.

    Parameters
    ----------
    times_min : sequence of float
        The end of each step [min]: ``step, 2 * step, ...``.
    depth_mm : sequence of float
        Depth that fell in each step [mm].
    name : str
        Where the series came from, for the message (a file name).
    details : dict or None, optional
        ``details`` of the error that a malformed series raises.
    reason : str, optional
        ``details.reason`` of that error.

    Returns
    -------
    RainTable
        The regular series.

    Raises
    ------
    InputDataError
        If the series is empty, the first time is not positive, the times are not
        regular, the lengths differ or a depth is negative or not finite.

    Examples
    --------
    >>> rain_table_from_series([5, 10], [1.0, 3.0], name="x").total_mm
    4.0
    """

    def fail(why: str) -> InputDataError:
        return InputDataError(
            f"{name}: {why}",
            details=dict(details or {}),
            hint="time_min is the end of each step: 5, 10, 15, ... for a 5 min step.",
            reason=reason,
        )

    if not times_min or len(times_min) != len(depth_mm):
        raise fail("the times and the depths must be lists of the same length")
    step = float(times_min[0])
    if not math.isfinite(step) or step <= 0:
        raise fail(
            "the first time is the length of the first step and must be positive"
        )
    for index, time_min in enumerate(times_min):
        if not math.isclose(time_min, step * (index + 1), rel_tol=1e-9, abs_tol=1e-9):
            raise fail(
                f"the times are not regular from the first step (row {index + 2})"
            )
    if not all(math.isfinite(depth) for depth in depth_mm):
        raise fail("a depth is not a finite number")
    if min(depth_mm) < 0:
        raise fail("a depth is negative")
    return RainTable(step, tuple(float(depth) for depth in depth_mm))


def render_rain_table(
    step_min: float,
    depth_mm: Sequence[float],
    attribution: Attribution | None = None,
) -> str:
    """Return the text of a rain table.

    Parameters
    ----------
    step_min : float
        Length of a step [min].
    depth_mm : sequence of float
        Depth of each step [mm].
    attribution : Attribution or None, optional
        What the data require to be said: the trailing columns ``attribution`` and
        ``terms_notice`` (:meth:`hydraulik.attribution.Attribution.columns`).

    Returns
    -------
    str
        The CSV text, ``time_min`` being the end of each step.

    Examples
    --------
    >>> render_rain_table(5.0, [1.0, 2.5]).splitlines()
    ['time_min,depth_mm', '5,1.000000', '10,2.500000']
    """
    extra = attribution or Attribution()
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow((*RAIN_COLUMNS, *extra.header()))
    for index, (depth, cells) in enumerate(
        zip(depth_mm, extra.columns(len(depth_mm)), strict=True)
    ):
        writer.writerow((f"{step_min * (index + 1):g}", f"{depth:.6f}", *cells))
    return stream.getvalue()


@dataclass(frozen=True)
class Hydrograph:
    """A discharge series, linearly interpolated, zero outside its time range.

    Attributes
    ----------
    times_s : tuple of float
        Elapsed time [s], strictly increasing.
    discharge_m3s : tuple of float
        Discharge [m3/s], not negative.
    """

    times_s: tuple[float, ...]
    discharge_m3s: tuple[float, ...]

    def at(self, time_s: float) -> float:
        """Return the discharge at ``time_s`` [m3/s]; 0 outside the series.

        Examples
        --------
        >>> Hydrograph((0.0, 60.0), (0.0, 2.0)).at(30.0)
        1.0
        """
        times, values = self.times_s, self.discharge_m3s
        if time_s < times[0] or time_s > times[-1]:
            return 0.0
        high = bisect_left(times, time_s)  # the first time at or after time_s
        if high == 0 or times[high] == time_s:
            return values[high]
        low = high - 1
        weight = (time_s - times[low]) / (times[high] - times[low])
        return values[low] + weight * (values[high] - values[low])

    @property
    def volume_m3(self) -> float:
        """float: the volume under the series [m3] (trapezoids, correctly summed)."""
        return math.fsum(
            0.5 * (a + b) * (t1 - t0)
            for (t0, a), (t1, b) in zip(
                zip(self.times_s, self.discharge_m3s, strict=True),
                zip(self.times_s[1:], self.discharge_m3s[1:], strict=True),
                strict=False,
            )
        )


def read_hydrograph(path: str | Path) -> Hydrograph:
    r"""Read a hydrograph table (``time_min``, ``discharge_m3_per_s``).

    The former name of the discharge, ``discharge_m3s``, is read too.

    Parameters
    ----------
    path : str or Path
        The CSV file.

    Returns
    -------
    Hydrograph
        The series with the time in seconds.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If a column is missing, a value is not a number, a row has more values than
        the header (a decimal comma), a discharge is negative or the times do not
        increase.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "q.csv"
    ...     _ = p.write_text("time_min,discharge_m3s\n0,0\n1,2\n")
    ...     series = read_hydrograph(p)
    >>> series.at(30.0), series.volume_m3
    (1.0, 60.0)
    """
    source = Path(path)
    times, flows = _read_columns(source, HYDROGRAPH_COLUMNS, "invalid_hydrograph")
    if any(b <= a for a, b in zip(times, times[1:], strict=False)):
        raise InputDataError(
            f"{source.name}: time_min must increase",
            details={"path": str(source)},
            reason="invalid_hydrograph",
        )
    if min(flows) < 0:
        raise InputDataError(
            f"{source.name}: a discharge is negative",
            details={"path": str(source)},
            reason="invalid_hydrograph",
        )
    per_minute = CONSTANTS["hydrograph_minutes_to_seconds"]["seconds_per_minute"]
    return Hydrograph(tuple(t * per_minute for t in times), tuple(flows))


def read_station_table(path: str | Path) -> tuple[tuple[float, float, str], ...]:
    r"""Read a station table (``name``, ``x_m``, ``y_m``).

    Parameters
    ----------
    path : str or Path
        The CSV file; the coordinates are in the CRS of the model [m].

    Returns
    -------
    tuple of (float, float, str)
        ``(x_m, y_m, name)`` of each station, in file order: the form of
        ``ModelInputs.observation_points``.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If a column is missing, a coordinate is not a finite number, a row has more
        values than the header (a decimal comma), a name is empty or has a quote, or a
        name occurs twice (reason ``invalid_station_table``).

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "stations.csv"
    ...     _ = p.write_text("name,x_m,y_m\nlow,10.5,20\n")
    ...     read_station_table(p)
    ((10.5, 20.0, 'low'),)
    """
    source = Path(path)
    if not source.is_file():
        raise NotFoundError(
            f"table not found: {source}",
            details={"path": str(source)},
            reason="path_missing",
        )

    def fail(why: str, row: int | None = None) -> InputDataError:
        return InputDataError(
            f"{source.name}: {why}",
            details={"path": str(source), **({} if row is None else {"row": row})},
            hint=f"Columns: {', '.join(STATION_COLUMNS)}; the coordinates are metres "
            "in the CRS of the model.",
            reason="invalid_station_table",
        )

    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise fail("not UTF-8 text") from exc
    reader = csv.reader(text.splitlines())
    header = [cell.strip() for cell in next(reader, [])]
    missing = [name for name in STATION_COLUMNS if name not in header]
    if missing:
        raise fail(f"lacks the columns {', '.join(missing)}")
    position = {name: header.index(name) for name in STATION_COLUMNS}
    stations: list[tuple[float, float, str]] = []
    seen: set[str] = set()
    for number, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        if _overfull(row, header):
            raise fail(_OVERFULL, number)
        try:
            name = row[position["name"]].strip()
            x_m = float(row[position["x_m"]])
            y_m = float(row[position["y_m"]])
        except (IndexError, ValueError):
            raise fail("a value is missing or not a number", number) from None
        if not (math.isfinite(x_m) and math.isfinite(y_m)):
            raise fail("a coordinate is not finite", number)
        if not name or '"' in name:
            raise fail("a name is empty or has a quote", number)
        if name in seen:
            raise fail(f"the name {name!r} occurs twice", number)
        seen.add(name)
        stations.append((x_m, y_m, name))
    if not stations:
        raise fail("has no rows")
    return tuple(stations)
