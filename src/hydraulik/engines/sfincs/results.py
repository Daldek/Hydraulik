"""Reading the results of a SFINCS run: maps, stations, water balance (ADR-0004).

SFINCS writes ``sfincs_map.nc`` (one value per cell, rows counted from the **south**
edge: dimension ``n`` is the row, ``m`` the column) and ``sfincs_his.nc`` (series at
the observation points). Checked on SFINCS v2.4.1 and ``main``:

* ``zs``, ``zsmax`` and ``hmax`` are masked wherever the water is shallower than
  ``huthresh``, so a maximum depth below that threshold is not in the file;
* ``h`` (the water depth at each output time) is **not** masked, so the water that
  stays on the surface at the end is exact; ``cumprcp`` and ``cuminf`` are the rain
  and the infiltration accumulated to ``tstop`` (``storecumprcp = 1``);
* ``hmax`` and ``vmax`` are the maxima **since the last frame** of ``timemax``: SFINCS
  resets them every ``dtmaxout``, so the maximum of a run is that over all frames;
  ``cumprcp`` and ``cuminf`` go on, so their last frame is the total;
* the file carries the grid (``corner_x``, ``corner_y``), the CRS and every input key
  (variable ``inp``), so a result needs nothing else to be read or exported;
* ``average_dt`` holds the **sum** of the time steps up to v2.4.1, which writes it
  before dividing by their number (fixed in v2.5.0); ``sfincs.log`` beside the map
  has the right mean, so the mean time step is read from the log.

The balance is ``rain - infiltration - stored = residual``. With a closed boundary the
residual is the error of the run; with outflow cells (``msk = 3``) it is the water
that left, and only a negative residual (water gained) is an error. A run forced at
its boundary, with water-level cells (``msk = 2``) or discharge points (``srcfile``),
exchanges water whose volume the map does not hold, so its residual is no check and
raises no flag. A model without rain has no ``cumprcp`` (SFINCS keeps it only with
rain): its rain is booked as zero. Output needs the ``sfincs`` extra (numpy and
netCDF4), a GeoTIFF export also the ``model`` extra.
"""

from __future__ import annotations

import csv
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.attribution import Attribution
from hydraulik.engines.sfincs.inp import LOG_NAME
from hydraulik.engines.sfincs.model import RegularGrid
from hydraulik.exceptions import (
    InputDataError,
    InvalidInputError,
    NotFoundError,
    UnsupportedError,
)
from hydraulik.flags import Flag, RainCheck, balance_flag, rain_flag, time_flag
from hydraulik.nogat_formulas import Constant, Source, TierBSpec, convert
from hydraulik.terrain.grid import write_grid_raster

__all__ = [
    "EXPORT_VARIABLES",
    "TIER_B",
    "CrossSection",
    "DepthStatistics",
    "MapRun",
    "Station",
    "SurfaceBalance",
    "depth_statistics",
    "export_geotiff",
    "read_cross_sections",
    "read_map",
    "read_stations",
    "surface_balance",
    "write_cross_sections_csv",
    "write_stations_csv",
]

_RAIN_KEYS: Final = ("precipfile", "amprfile", "netamprfile", "spwfile")
"""The keys of the ``inp`` variable that name a source of rain."""

_LOGGED_AVERAGE_DT: Final = re.compile(r"^\s*Average time step \(s\)\s*:\s*(\S+)", re.M)
"""The line of ``sfincs.log`` with the mean time step of the run."""

_RELEASE: Final = re.compile(r"\bv(\d+)\.(\d+)\.(\d+)\b")
"""The release number in the ``Build-Revision`` of a map."""

_MEAN_AVERAGE_DT: Final = (2, 5, 0)
"""First SFINCS release whose ``average_dt`` is the mean, not the sum, of the steps."""


Float = NDArray[np.float64]
Bool = NDArray[np.bool_]

EXPORT_VARIABLES: Final[dict[str, str]] = {
    "max_depth": "Maximum water depth [m]; cells under huthresh are no data",
    "max_water_level": "Highest water level [m above the datum of the terrain]; cells "
    "under huthresh are no data",
    "max_velocity": "Maximum flow velocity [m/s]",
    "final_depth": "Water depth at the last output time [m]",
    "infiltration": "Infiltration accumulated to the end of the run [m]",
}
"""Maps that :func:`export_geotiff` writes, with their meaning."""


@dataclass(frozen=True)
class MapRun:
    """The map of a finished run, every array shaped ``(rows, columns)``, row 0 south.

    Attributes
    ----------
    path : Path
        The ``sfincs_map.nc`` that was read.
    grid : RegularGrid
        Position, cell size and CRS of the grid.
    active, outflow, water_level : ndarray of bool
        Active cells (``msk > 0``), outflow cells (``msk == 3``) and water-level cells
        (``msk == 2``).
    bed_m : ndarray
        Bed level [m], NaN outside the domain.
    depth_m : ndarray
        Water depth at the last output time [m], NaN outside the domain.
    depth_time_s : float
        Time of that output [s from the start].
    max_depth_m : ndarray
        Maximum depth [m]; NaN where it stayed under ``huthresh_m`` or outside the
        domain.
    max_velocity_m_per_s : ndarray
        Maximum velocity [m/s], NaN outside the domain.
    rain_m, infiltration_m : ndarray
        Rain and infiltration accumulated to ``end_time_s`` [m], NaN outside.
    end_time_s : float
        Time the accumulated maps refer to (``tstop``) [s from the start].
    huthresh_m : float or None
        The wet/dry threshold of the run [m], from the inputs stored in the file.
    sources : bool
        True when the inputs name discharge points (``srcfile``).
    rain_input : bool
        False when the inputs name no rain file, so the run had no rain; True when
        they name one or do not say.
    status : int or None
        SFINCS' own status of the run (0 is no error).
    runtime_s : float or None
        Wall time of the run [s].
    average_dt_s : float or None
        Mean time step of the run [s]: from ``sfincs.log`` beside the map, else from
        the map when SFINCS v2.5.0 or later wrote it; ``None`` when neither says.
    build_revision : str or None
        The SFINCS version that wrote the file.
    """

    path: Path
    grid: RegularGrid
    active: Bool
    outflow: Bool
    water_level: Bool
    bed_m: Float
    depth_m: Float
    depth_time_s: float
    max_depth_m: Float
    max_velocity_m_per_s: Float
    rain_m: Float
    infiltration_m: Float
    end_time_s: float
    huthresh_m: float | None
    sources: bool
    rain_input: bool
    status: int | None
    runtime_s: float | None
    average_dt_s: float | None
    build_revision: str | None

    @property
    def cell_area_m2(self) -> float:
        """float: area of one cell [m2]."""
        return self.grid.dx_m * self.grid.dx_m

    @property
    def max_water_level_m(self) -> Float:
        """ndarray: highest water level [m], NaN where ``max_depth_m`` is."""
        return self.bed_m + self.max_depth_m


def _filled(variable: Any, index: int | None = None) -> Float:
    """Return a NetCDF variable (the frame ``index`` of it) with gaps as NaN."""
    data = variable[:] if index is None else variable[index]
    return np.asarray(np.ma.filled(np.ma.asarray(data, dtype=float), np.nan))


def _scalar(dataset: Any, name: str) -> float | None:
    if name not in dataset.variables:
        return None
    value = np.ma.filled(np.ma.asarray(dataset[name][:], dtype=float), np.nan)
    flat = np.asarray(value).ravel()
    return float(flat[0]) if flat.size and np.isfinite(flat[0]) else None


def _average_dt(dataset: Any, log: Path) -> float | None:
    """Return the mean time step of a run [s], or ``None`` when it is not known.

    SFINCS up to v2.4.1 writes ``average_dt`` into the map before it divides the sum
    of the steps by their number, so the map holds about the simulated span; the
    ``Average time step`` line of ``sfincs.log`` is right in every release.
    """
    if log.is_file():
        found = _LOGGED_AVERAGE_DT.findall(
            log.read_text(encoding="utf-8", errors="replace")
        )
        if found:
            try:
                value = float(found[-1])
            except ValueError:  # Fortran prints asterisks for a value too wide
                return None
            return value if math.isfinite(value) else None
    release = _RELEASE.search(str(getattr(dataset, "Build-Revision", "")))
    if release and tuple(int(part) for part in release.groups()) >= _MEAN_AVERAGE_DT:
        return _scalar(dataset, "average_dt")
    return None


def _open(path: Path) -> Any:
    netcdf4 = require("netCDF4", "sfincs")
    if not path.is_file():
        raise NotFoundError(
            f"SFINCS result not found: {path}",
            details={"path": str(path)},
            hint="Name the directory that `hydraulik model run` wrote.",
            reason="path_missing",
        )
    try:
        return netcdf4.Dataset(path)
    except OSError as exc:
        raise InputDataError(
            f"{path.name} is not a readable NetCDF file: {exc}",
            details={"path": str(path)},
            reason="invalid_netcdf",
        ) from exc


def read_map(path: str | Path) -> MapRun:
    """Read ``sfincs_map.nc`` of a regular-grid run.

    Parameters
    ----------
    path : str or Path
        The map file.

    Returns
    -------
    MapRun
        The grid, the masks and the maps, with gaps and masked cells as NaN; the
        mean time step comes from the ``sfincs.log`` beside the map when it is there.

    Raises
    ------
    MissingDependencyError
        If netCDF4 is not installed (extra ``sfincs``).
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file is not NetCDF or lacks the variables of a SFINCS map.
    UnsupportedError
        If the map is not a regular grid without rotation (a quadtree or subgrid
        model) or the CRS is missing.
    """
    source = Path(path)
    dataset = _open(source)
    with dataset:
        needed = ("corner_x", "corner_y", "msk", "zb", "h", "time")
        missing = [n for n in needed if n not in dataset.variables]
        if missing or not {"n", "m"} <= set(dataset.dimensions):
            raise UnsupportedError(
                f"{source.name} is not the map of a regular SFINCS grid",
                details={"path": str(source), "missing": missing},
                hint="Hydraulik reads regular-grid models written by `model build`.",
                reason="map_layout",
            )
        corner_x, corner_y = _filled(dataset["corner_x"]), _filled(dataset["corner_y"])
        dx = float(corner_x[0, 1] - corner_x[0, 0])
        dy = float(corner_y[1, 0] - corner_y[0, 0])
        rotated = abs(float(corner_x[1, 0] - corner_x[0, 0])) > 1e-6 * max(dx, 1.0)
        if rotated or not math.isclose(dx, dy, rel_tol=1e-6) or dx <= 0:
            raise UnsupportedError(
                f"{source.name} has a rotated or non-square grid",
                details={"dx_m": dx, "dy_m": dy},
                reason="map_layout",
            )
        epsg = _scalar_attribute(dataset, "crs", "epsg")
        if epsg is None:
            raise UnsupportedError(
                f"{source.name} has no CRS",
                details={"path": str(source)},
                hint="Write the model with an EPSG code (`epsg` in sfincs.inp).",
                reason="crs_missing",
            )
        rows, columns = (
            int(dataset.dimensions["n"].size),
            int(dataset.dimensions["m"].size),
        )
        grid = RegularGrid(
            float(corner_x[0, 0]), float(corner_y[0, 0]), dx, columns, rows, int(epsg)
        )
        mask = np.ma.filled(np.ma.asarray(dataset["msk"][:]), 0).astype(int)
        active = mask > 0
        outside = ~active

        def masked(array: Float) -> Float:
            return np.where(outside, np.nan, array)

        depth_times = _filled(dataset["time"])
        depth = masked(_filled(dataset["h"], -1))
        # SFINCS makes the timemax frames before the run and leaves those empty that it
        # did not come to, with time steps longer than dtmaxout
        times_max = (
            _filled(dataset["timemax"])
            if "timemax" in dataset.variables
            else np.empty(0)
        )
        written = np.flatnonzero(np.isfinite(times_max))
        last_frame = int(written[-1]) if written.size else -1
        end_time = float(times_max[last_frame]) if written.size else float("nan")

        def last(name: str) -> Float:
            if name not in dataset.variables:
                return np.full(grid.shape, np.nan)
            return masked(_filled(dataset[name], last_frame))

        def highest(name: str) -> Float:
            found = np.full(grid.shape, np.nan)
            if name in dataset.variables:
                for frame in range(dataset[name].shape[0]):
                    np.fmax(found, _filled(dataset[name], frame), out=found)
            return masked(found)

        huthresh = (
            _scalar_attribute(dataset, "inp", "huthresh")
            if "inp" in dataset.variables
            else None
        )
        sources = _text_attribute(dataset, "inp", "srcfile")
        rain_files = {key: _text_attribute(dataset, "inp", key) for key in _RAIN_KEYS}
        status = _scalar(dataset, "status")
        return MapRun(
            path=source,
            grid=grid,
            active=active,
            outflow=mask == 3,
            water_level=mask == 2,
            bed_m=masked(_filled(dataset["zb"])),
            depth_m=depth,
            depth_time_s=float(depth_times[-1]),
            max_depth_m=highest("hmax"),
            max_velocity_m_per_s=highest("vmax"),
            rain_m=last("cumprcp"),
            infiltration_m=last("cuminf"),
            end_time_s=end_time,
            huthresh_m=None if huthresh is None else round(float(huthresh), 6),
            sources=_names_a_file(sources),
            rain_input=rain_files["precipfile"] is None
            or any(_names_a_file(value) for value in rain_files.values()),
            status=None if status is None else int(status),
            runtime_s=_scalar(dataset, "total_runtime"),
            average_dt_s=_average_dt(dataset, source.parent / LOG_NAME),
            build_revision=getattr(dataset, "Build-Revision", None),
        )


def _text_attribute(dataset: Any, variable: str, name: str) -> str | None:
    """Return a text attribute of a variable, stripped, or ``None`` when absent.

    SFINCS writes the file names of its inputs as 256 characters padded with blanks,
    and ``none`` for a file that is not given.
    """
    if variable not in dataset.variables:
        return None
    holder = dataset[variable]
    if name not in holder.ncattrs():
        return None
    value = holder.getncattr(name)
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return str(value).strip()


def _names_a_file(value: str | None) -> bool:
    return value is not None and value not in ("", "none")


def _scalar_attribute(dataset: Any, variable: str, name: str) -> float | None:
    """Return the numeric attribute ``name`` of a NetCDF variable, or ``None``."""
    if variable not in dataset.variables:
        return None
    holder = dataset[variable]
    if name not in holder.ncattrs():
        return None
    try:
        return float(holder.getncattr(name))
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class DepthStatistics:
    """The extremes and the flooded areas of a run.

    Attributes
    ----------
    max_depth_m : float
        Largest water depth anywhere [m]; 0 when no cell reached ``huthresh``.
    max_depth_x_m, max_depth_y_m : float or None
        Centre of the cell with that depth.
    max_depth_water_level_m : float or None
        Highest water level of that cell [m above the datum of the terrain].
    max_velocity_m_per_s : float
        Largest flow velocity [m/s].
    flooded_area_m2 : dict of float to float
        Area where the maximum depth reached each threshold [m2], by threshold [m].
    active_area_m2 : float
        Area of the domain [m2].
    """

    max_depth_m: float
    max_depth_x_m: float | None
    max_depth_y_m: float | None
    max_depth_water_level_m: float | None
    max_velocity_m_per_s: float
    flooded_area_m2: dict[float, float]
    active_area_m2: float


def depth_statistics(
    run: MapRun, thresholds_m: Sequence[float] = (0.1, 0.3)
) -> DepthStatistics:
    """Return the maximum depth and velocity and the area flooded deeper than limits.

    Parameters
    ----------
    run : MapRun
        The map.
    thresholds_m : sequence of float, optional
        Depths [m] for which the flooded area is reported (maximum depth at least
        the threshold).

    Returns
    -------
    DepthStatistics
        The numbers; cells where the depth stayed under ``huthresh`` count as dry.

    Raises
    ------
    InvalidInputError
        If a threshold is not positive or is below ``huthresh`` (the file does not
        hold depths under it).
    """
    huthresh = run.huthresh_m or 0.0
    for limit in thresholds_m:
        if limit <= 0 or limit < huthresh - 1e-9:
            raise InvalidInputError(
                f"depth threshold {limit:g} m is below the wet/dry threshold "
                f"{huthresh:g} m of the run",
                details={"option": "thresholds_m", "value": limit},
                hint="Depths under huthresh are masked in the SFINCS map.",
                reason="below_huthresh",
            )
    depth = np.where(np.isfinite(run.max_depth_m), run.max_depth_m, 0.0)
    peak = float(depth.max()) if depth.size else 0.0
    x_m: float | None = None
    y_m: float | None = None
    level: float | None = None
    if peak > 0.0:
        row, column = np.unravel_index(int(np.argmax(depth)), depth.shape)
        x_m, y_m = run.grid.centre_of(int(row), int(column))
        level = float(run.max_water_level_m[row, column])
    velocity = run.max_velocity_m_per_s[np.isfinite(run.max_velocity_m_per_s)]
    return DepthStatistics(
        max_depth_m=peak,
        max_depth_x_m=x_m,
        max_depth_y_m=y_m,
        max_depth_water_level_m=level,
        max_velocity_m_per_s=float(velocity.max()) if velocity.size else 0.0,
        flooded_area_m2={
            float(limit): float((depth >= limit).sum()) * run.cell_area_m2
            for limit in thresholds_m
        },
        active_area_m2=float(run.active.sum()) * run.cell_area_m2,
    )


@dataclass(frozen=True)
class SurfaceBalance:
    """Water volumes of the surface model and what is left over [m3].

    Attributes
    ----------
    rain_m3, infiltration_m3, stored_m3 : float
        Rain that fell, water that infiltrated and water left on the surface.
    residual_m3 : float
        ``rain - infiltration - stored``: the outflow over an open boundary, or the
        error of a closed model.
    residual_percent : float
        ``residual`` as a percentage of the rain.
    open_boundary : bool
        True when the model has outflow cells (``msk = 3``).
    forcing : tuple of str
        What forces the run at its boundary, whose volume the map does not hold:
        ``water_level`` (cells with ``msk = 2``) and ``discharge`` (``srcfile``); empty
        for a run driven by rain alone.
    expected_rain_m3 : float or None
        The rain of the precipitation file over the domain, when it is known.
    flags : tuple of str
        What is wrong: ``balance_residual`` (closed model, residual above the
        threshold), ``balance_gain`` (open model that gained water), neither for a
        forced run; ``rain_mismatch`` (rain differs from the file by more than the
        threshold), ``time_mismatch`` (the last depth map is not at the end of the
        run), ``no_rain_output`` (a run with rain whose map has no accumulated rain).
        The thresholds are the specs ``balance_residual``, ``rain_check`` and
        ``time_check`` (:mod:`hydraulik.flags`).
    notices : tuple of dict
        ``unreferenced_formula`` of each threshold that was applied.
    """

    rain_m3: float
    infiltration_m3: float
    stored_m3: float
    residual_m3: float
    residual_percent: float
    open_boundary: bool
    forcing: tuple[str, ...]
    expected_rain_m3: float | None
    flags: tuple[str, ...]
    notices: tuple[dict[str, Any], ...] = ()

    @property
    def flagged(self) -> bool:
        """bool: True when a flag is set."""
        return bool(self.flags)


def surface_balance(
    run: MapRun, *, expected_rain_mm: float | None = None
) -> SurfaceBalance:
    """Book the water of a run: rain, infiltration, storage, residual.

    Parameters
    ----------
    run : MapRun
        The map.
    expected_rain_mm : float or None, optional
        The depth of the precipitation file [mm], to check the rain SFINCS applied.

    Returns
    -------
    SurfaceBalance
        The volumes, the residual, the flags and the notices of their thresholds (see
        :class:`SurfaceBalance`). A run without rain books none.
    """
    area = run.cell_area_m2
    inside = run.active

    def total(array: Float) -> float:
        return float(np.nansum(np.where(inside, array, 0.0))) * area

    rain = total(run.rain_m) if run.rain_input else 0.0
    infiltration = total(run.infiltration_m)
    stored = total(run.depth_m)
    residual = math.fsum((rain, -infiltration, -stored))
    percent = float(_PERCENT.value) * residual / rain if rain > 0.0 else 0.0
    open_boundary = bool(run.outflow.any())
    forcing = tuple(
        name
        for name, present in (
            ("water_level", bool(run.water_level.any())),
            ("discharge", run.sources),
        )
        if present
    )
    expected = (
        None
        if expected_rain_mm is None
        else convert(expected_rain_mm, "mm", "m") * float(inside.sum()) * area
    )
    flags: list[str] = []
    notices: list[dict[str, Any]] = []
    rain_output = bool(np.isfinite(run.rain_m[inside]).any())
    if run.rain_input and not rain_output:
        flags.append("no_rain_output")  # storecumprcp was off: nothing to book
    elif run.rain_input:
        checks: list[Flag | RainCheck] = []
        if rain > 0.0 and not forcing:
            checks.append(balance_flag(percent, "yes" if open_boundary else "no"))
        if expected:
            checks.append(rain_flag(rain, expected))
        for check in checks:
            notices.extend(check.notices)
            flags.extend(() if check.flag == "none" else (check.flag,))
    if math.isfinite(run.end_time_s) and math.isfinite(run.depth_time_s):
        offset = time_flag(run.depth_time_s, run.end_time_s)
        notices.extend(offset.notices)
        flags.extend(() if offset.flag == "none" else (offset.flag,))
    return SurfaceBalance(
        rain_m3=rain,
        infiltration_m3=infiltration,
        stored_m3=stored,
        residual_m3=residual,
        residual_percent=percent,
        open_boundary=open_boundary,
        forcing=forcing,
        expected_rain_m3=expected,
        flags=tuple(flags),
        notices=tuple(notices),
    )


@dataclass(frozen=True)
class Station:
    """The series of one observation point (``sfincs_his.nc``).

    Attributes
    ----------
    name : str
        Name from ``sfincs.obs``.
    x_m, y_m : float
        Position of the point [m].
    bed_m : float
        Bed level of its cell [m].
    times_s : ndarray
        Output times [s from the start].
    level_m, depth_m : ndarray
        Water level and depth at each time [m].
    """

    name: str
    x_m: float
    y_m: float
    bed_m: float
    times_s: Float
    level_m: Float
    depth_m: Float

    @property
    def max_depth_m(self) -> float:
        """float: largest depth of the series [m]."""
        return float(np.nanmax(self.depth_m)) if self.depth_m.size else 0.0

    @property
    def time_of_max_s(self) -> float:
        """float: first time the largest depth occurs [s from the start]."""
        return (
            float(self.times_s[int(np.nanargmax(self.depth_m))])
            if self.depth_m.size
            else 0.0
        )


def _name(characters: Any) -> str:
    """Return a name that SFINCS writes as single characters padded with blanks."""
    raw = b"".join(c if isinstance(c, bytes) else bytes(c) for c in characters)
    return raw.decode("utf-8", errors="replace").strip("\x00 ")


def read_stations(path: str | Path) -> tuple[Station, ...]:
    """Read ``sfincs_his.nc``.

    Parameters
    ----------
    path : str or Path
        The file.

    Returns
    -------
    tuple of Station
        One per observation point, in file order; none when the file is there for the
        cross-sections alone, for which SFINCS adds a point without a place.

    Raises
    ------
    NotFoundError, InputDataError, MissingDependencyError
        As :func:`read_map`.
    """
    dataset = _open(Path(path))
    with dataset:
        if _text_attribute(dataset, "inp", "obsfile") in ("", "none"):
            return ()
        needed = ("station_name", "point_x", "point_y", "point_zb", "time", "point_zs")
        missing = [n for n in needed if n not in dataset.variables]
        if missing:
            raise InputDataError(
                f"{Path(path).name} lacks the variables {', '.join(missing)}",
                details={"path": str(path), "missing": missing},
                reason="invalid_his",
            )
        names = np.ma.filled(np.ma.asarray(dataset["station_name"][:]), b"")
        times = _filled(dataset["time"])
        level = _filled(dataset["point_zs"]).reshape(times.size, -1)
        bed = _filled(dataset["point_zb"]).reshape(-1)
        x = _filled(dataset["point_x"]).reshape(-1)
        y = _filled(dataset["point_y"]).reshape(-1)
        stations: list[Station] = []
        for index in range(bed.size):
            name = _name(names[index]) or f"{index + 1}"
            series = level[:, index]
            stations.append(
                Station(
                    name=name,
                    x_m=float(x[index]),
                    y_m=float(y[index]),
                    bed_m=float(bed[index]),
                    times_s=times,
                    level_m=series,
                    depth_m=np.maximum(series - bed[index], 0.0),
                )
            )
        return tuple(stations)


@dataclass(frozen=True)
class CrossSection:
    """The series of one cross-section (``sfincs_his.nc``).

    Attributes
    ----------
    name : str
        Name from ``sfincs.crs``.
    times_s : ndarray
        Output times [s from the start].
    discharge_m3s : ndarray
        Discharge at each time [m3/s], positive to the left of the direction the line
        is drawn in.
    """

    name: str
    times_s: Float
    discharge_m3s: Float


def read_cross_sections(path: str | Path) -> tuple[CrossSection, ...]:
    """Read the discharge through the cross-sections of ``sfincs_his.nc``.

    Parameters
    ----------
    path : str or Path
        The file.

    Returns
    -------
    tuple of CrossSection
        One per cross-section, in file order; empty without any.

    Raises
    ------
    NotFoundError, InputDataError, MissingDependencyError
        As :func:`read_map`.
    """
    dataset = _open(Path(path))
    with dataset:
        if "crosssection_discharge" not in dataset.variables:
            return ()
        names = np.ma.filled(np.ma.asarray(dataset["crosssection_name"][:]), b"")
        times = _filled(dataset["time"])
        flows = _filled(dataset["crosssection_discharge"]).reshape(times.size, -1)
        return tuple(
            CrossSection(_name(names[index]) or f"{index + 1}", times, flows[:, index])
            for index in range(flows.shape[1])
        )


def write_cross_sections_csv(
    sections: Sequence[CrossSection], path: Path, attribution: Attribution | None = None
) -> None:
    """Write the series as ``time_s,cross_section,discharge_m3_per_s``.

    Parameters
    ----------
    sections : sequence of CrossSection
        The series.
    path : Path
        The file to create.
    attribution : Attribution or None, optional
        What the data of the run require to be said: the trailing columns
        ``attribution`` and ``terms_notice``.
    """
    _write_series(
        path,
        ("time_s", "cross_section", "discharge_m3_per_s"),
        [
            (f"{round(float(time_s), 3):.12g}", section.name, f"{flow:.6g}")
            for section in sections
            for time_s, flow in zip(section.times_s, section.discharge_m3s, strict=True)
        ],
        attribution,
    )


def write_stations_csv(
    stations: Sequence[Station], path: Path, attribution: Attribution | None = None
) -> None:
    """Write the series of the stations as ``time_s,station,level_m,depth_m``.

    Parameters
    ----------
    stations : sequence of Station
        The series.
    path : Path
        The file to create.
    attribution : Attribution or None, optional
        What the data of the run require to be said: the trailing columns
        ``attribution`` and ``terms_notice``.
    """
    _write_series(
        path,
        ("time_s", "station", "level_m", "depth_m"),
        [
            (
                f"{round(float(time_s), 3):.12g}",
                station.name,
                f"{level:.4f}",
                f"{depth:.4f}",
            )
            for station in stations
            for time_s, level, depth in zip(
                station.times_s, station.level_m, station.depth_m, strict=True
            )
        ],
        attribution,
    )


def _write_series(
    path: Path,
    header: tuple[str, ...],
    rows: Sequence[tuple[str, ...]],
    attribution: Attribution | None,
) -> None:
    """Write a table with the columns of the attribution after its own."""
    extra = attribution or Attribution()
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((*header, *extra.header()))
        for row, cells in zip(rows, extra.columns(len(rows)), strict=True):
            writer.writerow((*row, *cells))


def export_geotiff(
    run: MapRun, variable: str, path: Path, attribution: Attribution | None = None
) -> None:
    """Write one map of the run as a GeoTIFF in the CRS of the model.

    Parameters
    ----------
    run : MapRun
        The map.
    variable : {"max_depth", "max_water_level", "max_velocity", "final_depth", \
"infiltration"}
        Which map (see :data:`EXPORT_VARIABLES`).
    path : Path
        The file to create; it is overwritten.
    attribution : Attribution or None, optional
        What the data of the run require to be said: the tags ``attribution`` and
        ``terms_notice``.

    Raises
    ------
    InvalidInputError
        If ``variable`` is not one of :data:`EXPORT_VARIABLES`.
    MissingDependencyError
        If rasterio is not installed (extra ``model``).
    """
    arrays = {
        "max_depth": run.max_depth_m,
        "max_water_level": run.max_water_level_m,
        "max_velocity": run.max_velocity_m_per_s,
        "final_depth": run.depth_m,
        "infiltration": run.infiltration_m,
    }
    if variable not in arrays:
        raise InvalidInputError(
            f"unknown map {variable!r}",
            details={"option": "variable", "allowed": sorted(arrays)},
            reason="not_allowed",
        )
    write_grid_raster(
        path,
        run.grid,
        arrays[variable],
        tags={
            "variable": variable,
            "description": EXPORT_VARIABLES[variable],
            "source": run.path.name,
            **(attribution or Attribution()).to_tags(),
        },
    )


_SFINCS_OUTPUT: Final = Source(
    citation="Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc",
    locator="zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; "
    "depths under huthresh are not written",
    url="https://sfincs.readthedocs.io/en/latest/output.html",
)
_EXTRACTION: Final = Source(
    citation="Hydraulik, the extraction of SFINCS and SWMM (unpublished notes, "
    "2026-10-24)",
    locator="note 3: the water balance of a run",
    access="author-provided",
)
_PERCENT: Final = Constant(
    name="percent",
    value=100.0,
    unit="% per 1",
    symbol="100",
    source=Source(
        citation="BIPM (2019). The International System of Units (SI), 9th edition, "
        "version 4.01",
        locator="section 5.4.7: the symbol % (percent) is the number 0.01",
        url="https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf",
    ),
)
"""Percent per unit share."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="sfincs_map_read",
        function="hydraulik.engines.sfincs.results.read_map",
        definition="The arrays of a SFINCS map: the masks (msk > 0 active, 2 water "
        "level, 3 outflow), the bed, the depth of the last output frame, hmax and "
        "vmax as the maxima over the timemax frames, and cumprcp and cuminf of the "
        "last one; average_dt from the "
        "Average time step line of sfincs.log, else from the map of SFINCS v2.5.0 "
        "or later.",
        convention="Fill values and cells outside the domain as NaN (_filled); hmax "
        "is NaN where the depth stayed under huthresh; SFINCS resets hmax and vmax "
        "every dtmaxout and lets cumprcp and cuminf go on (numpy.fmax over the "
        "frames, so a dry frame hides no value); up to v2.4.1 the map's "
        "average_dt is the sum of the steps, so the log's mean is taken.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_surface_balance",
        function="hydraulik.engines.sfincs.results.surface_balance",
        definition="Part, the volumes: rain, infiltration and the water stored at the "
        "last frame, each the sum over the active cells of its depth times the cell "
        "area; residual = rain - infiltration - stored; in percent of the rain; the "
        "rain of the precipitation file, mm converted to m by the units table, times "
        "the area of the domain.",
        convention="Gaps count as no water (numpy.nansum, a pairwise sum, CMP-3.6); "
        "the residual by math.fsum; a run without rain books none and its percent is "
        "0.",
        source=_EXTRACTION,
        constants=(_PERCENT,),
    ),
    TierBSpec(
        name="sfincs_depth_statistics",
        function="hydraulik.engines.sfincs.results.depth_statistics",
        definition="The largest maximum depth, the centre of its cell and its highest "
        "water level, the largest maximum velocity, the area where the maximum depth "
        "reached each threshold (0.1 and 0.3 m by default) and the area of the domain, "
        "cells counted times the cell area.",
        convention="A cell under huthresh counts as dry (depth 0); the first cell of "
        "the largest depth in row order; a threshold below huthresh is refused.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_max_water_level",
        function="hydraulik.engines.sfincs.results.MapRun.max_water_level_m",
        definition="The highest water level of a cell: its bed zb plus its maximum "
        "depth hmax.",
        convention="Metres above the datum of the terrain; no data where the depth "
        "stayed under huthresh. SFINCS makes hmax as zsmax - zb, so this is zsmax.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_cell_area",
        function="hydraulik.engines.sfincs.results.MapRun.cell_area_m2",
        definition="The area of a cell, dx squared.",
        convention="Square cells of a regular grid without rotation.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_station_series",
        function="hydraulik.engines.sfincs.results.read_stations",
        definition="The series of each observation point: its level point_zs and its "
        "depth max(zs - zb, 0) with the bed point_zb of its cell.",
        convention="Fill values as NaN; a nameless station takes its 1-based number.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_station_maximum",
        function="hydraulik.engines.sfincs.results.Station.max_depth_m",
        definition="The largest depth of a station's series (max_depth_m) and the "
        "first time it occurs (time_of_max_s).",
        convention="Gaps left out (numpy.nanmax, numpy.nanargmax); 0 for an empty "
        "series.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_cross_section_series",
        function="hydraulik.engines.sfincs.results.read_cross_sections",
        definition="The discharge through each cross-section at every output time, "
        "crosssection_discharge.",
        convention="m3/s, positive to the left of the direction the line is drawn in; "
        "a nameless one takes its 1-based number.",
        source=_SFINCS_OUTPUT,
    ),
    TierBSpec(
        name="sfincs_stored_volume",
        function="hydraulik.engines.sfincs.bmi.SfincsSurface.stored_volume_m3",
        definition="The water on the surface of a coupled run now: the sum over the "
        "cells of max(zs - zb, 0) times the cell area (SfincsSurface.area_m2, one "
        "area for every cell of a regular grid).",
        convention="The levels as the BMI gives them, unmasked; NumPy's pairwise sum "
        "(CMP-3.6).",
        source=_EXTRACTION,
    ),
)
"""The Tier B formulas of the module: the conventions of the data read, the balance
and the depth statistics (CMP-2.2)."""
