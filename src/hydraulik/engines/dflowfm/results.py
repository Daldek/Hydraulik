"""Reading the results of a D-Flow FM run (Koga H0, DIMRset_2027.01).

The map (``<name>_map.nc``, UGRID, ``MapFormat = 4``) holds per face and output time
the water level ``mesh2d_s1`` [m above the datum of the bathymetry], the depth
``mesh2d_waterdepth`` and the speed ``mesh2d_ucmag`` (or its components ``mesh2d_ucx``
and ``mesh2d_ucy``); a dry face has its bed level as its water level and a depth of 0.
The history (``<name>_his.nc``) holds per observation point ``waterlevel(time,
station)``; the station dimension is the first dimension of ``station_name``
(``station`` in DIMRset_2027.01, ``stations`` in older files). Both count ``time`` in
``seconds since <RefDate> 00:00:00 +00:00``. The map is read one output time at a
time, so a large run needs memory for a few fields only.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.engines.dflowfm.layout import read_layout, seconds_since
from hydraulik.exceptions import InputDataError, NotFoundError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = ["TIER_B", "DflowfmResults", "StationSeries", "read_results"]

Float = NDArray[np.float64]


@dataclass(frozen=True, eq=False)
class StationSeries:
    """The water level of one observation point.

    Attributes
    ----------
    name : str
        The name of the point.
    x_m, y_m : float or None
        Its coordinates, when the history gives them as one value per point.
    water_level_m : ndarray
        The water level at each time of the history [m], NaN where missing.
    """

    name: str
    x_m: float | None
    y_m: float | None
    water_level_m: Float

    @property
    def max_water_level_m(self) -> float:
        """float: the highest water level of the run [m]; NaN without a value."""
        finite = self.water_level_m[np.isfinite(self.water_level_m)]
        return float(finite.max()) if finite.size else float("nan")


@dataclass(frozen=True, eq=False)
class DflowfmResults:
    """The maxima of a run per face and the series of its observation points.

    Attributes
    ----------
    map_file, his_file : Path
        The files read.
    face_x_m, face_y_m : ndarray
        The centres of the faces [m].
    max_water_level_m, max_depth_m, max_velocity_m_per_s : ndarray
        Per face, the highest water level [m], depth [m] and speed [m/s] over the
        output times of the map; NaN where the map has no value.
    map_times_s, his_times_s : ndarray
        The output times of the map and of the history [UTC s].
    stations : tuple of StationSeries
        The observation points, in the order of the history.
    epsg : int or None
        The EPSG code of the map: the attribute ``epsg`` of its
        ``projected_coordinate_system`` (D-Flow FM writes the variable without a value).
    """

    map_file: Path
    his_file: Path
    face_x_m: Float
    face_y_m: Float
    max_water_level_m: Float
    max_depth_m: Float
    max_velocity_m_per_s: Float
    map_times_s: Float
    his_times_s: Float
    stations: tuple[StationSeries, ...]
    epsg: int | None

    @property
    def start_s(self) -> float:
        """float: the first output time of the run [UTC s]."""
        return float(min(self.map_times_s[0], self.his_times_s[0]))

    @property
    def end_s(self) -> float:
        """float: the last output time of the run [UTC s]."""
        return float(max(self.map_times_s[-1], self.his_times_s[-1]))


def _open(netcdf4: Any, path: Path) -> Any:
    if not path.is_file():
        raise NotFoundError(
            f"D-Flow FM result not found: {path}",
            details={"path": str(path)},
            hint="Name the run directory that holds DFM_OUTPUT_<name>.",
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


def _require(dataset: Any, path: Path, names: tuple[str, ...], reason: str) -> None:
    missing = [name for name in names if name not in dataset.variables]
    if missing:
        raise InputDataError(
            f"{path.name} has no {', '.join(missing)}",
            details={"path": str(path), "missing": missing},
            reason=reason,
        )


def _times(variable: Any) -> Float:
    factor, epoch = seconds_since(str(getattr(variable, "units", "")))
    values = np.ma.filled(np.ma.asarray(variable[:], dtype=np.float64), np.nan)
    return np.asarray(epoch + values * factor, dtype=np.float64)


def _frame(variable: Any, index: int) -> Float:
    data = np.ma.asarray(variable[index], dtype=np.float64)
    return np.asarray(np.ma.filled(data, np.nan), dtype=np.float64)


def _read_map(netcdf4: Any, path: Path) -> dict[str, Any]:
    with _open(netcdf4, path) as dataset:
        names = (
            "time",
            "mesh2d_face_x",
            "mesh2d_face_y",
            "mesh2d_s1",
            "mesh2d_waterdepth",
        )
        _require(dataset, path, names, "invalid_map")
        has_speed = "mesh2d_ucmag" in dataset.variables
        if not has_speed:
            _require(dataset, path, ("mesh2d_ucx", "mesh2d_ucy"), "invalid_map")
        times = _times(dataset["time"])
        if times.size == 0:
            raise InputDataError(
                f"{path.name} has no output time",
                details={"path": str(path)},
                reason="invalid_map",
            )
        faces = dataset["mesh2d_face_x"].size
        levels = np.full(faces, np.nan)
        depths = np.full(faces, np.nan)
        speeds = np.full(faces, np.nan)
        for index in range(times.size):
            levels = np.fmax(levels, _frame(dataset["mesh2d_s1"], index))
            depths = np.fmax(depths, _frame(dataset["mesh2d_waterdepth"], index))
            if has_speed:
                speed = _frame(dataset["mesh2d_ucmag"], index)
            else:
                speed = np.hypot(
                    _frame(dataset["mesh2d_ucx"], index),
                    _frame(dataset["mesh2d_ucy"], index),
                )
            speeds = np.fmax(speeds, speed)
        epsg = None
        if "projected_coordinate_system" in dataset.variables:
            crs = dataset["projected_coordinate_system"]
            if "epsg" in crs.ncattrs():
                epsg = int(crs.getncattr("epsg")) or None
        return {
            "face_x_m": np.ma.filled(dataset["mesh2d_face_x"][:], np.nan).astype(float),
            "face_y_m": np.ma.filled(dataset["mesh2d_face_y"][:], np.nan).astype(float),
            "max_water_level_m": levels,
            "max_depth_m": depths,
            "max_velocity_m_per_s": speeds,
            "map_times_s": times,
            "epsg": epsg,
        }


def _coordinate(dataset: Any, name: str, count: int) -> list[float | None]:
    if name not in dataset.variables or dataset[name].ndim != 1:
        return [None] * count
    values = np.ma.filled(np.ma.asarray(dataset[name][:], dtype=np.float64), np.nan)
    return [float(v) if np.isfinite(v) else None for v in values]


def _read_his(netcdf4: Any, path: Path) -> tuple[Float, tuple[StationSeries, ...]]:
    with _open(netcdf4, path) as dataset:
        _require(dataset, path, ("time",), "invalid_his")
        times = _times(dataset["time"])
        if "station_name" not in dataset.variables:
            return times, ()
        names_variable = dataset["station_name"]
        dimension = names_variable.dimensions[0]
        names = [
            str(name).strip()
            for name in np.ravel(netcdf4.chartostring(names_variable[:]))
        ]
        if not names:
            return times, ()
        _require(dataset, path, ("waterlevel",), "invalid_his")
        variable = dataset["waterlevel"]
        if set(variable.dimensions) != {"time", dimension}:
            raise InputDataError(
                f"waterlevel of {path.name} is not (time, {dimension})",
                details={"path": str(path), "dimensions": list(variable.dimensions)},
                reason="invalid_his",
            )
        levels = np.ma.filled(np.ma.asarray(variable[:], dtype=np.float64), np.nan)
        if variable.dimensions[0] != "time":
            levels = levels.T
        xs = _coordinate(dataset, "station_x_coordinate", len(names))
        ys = _coordinate(dataset, "station_y_coordinate", len(names))
        stations = tuple(
            StationSeries(name, x, y, np.array(levels[:, column], dtype=np.float64))
            for column, (name, x, y) in enumerate(zip(names, xs, ys, strict=True))
        )
        return times, stations


def read_results(directory: str | Path, *, name: str | None = None) -> DflowfmResults:
    """Read the map and the history of a D-Flow FM run.

    Parameters
    ----------
    directory : str or Path
        The run directory: the model with ``DFM_OUTPUT_<name>``.
    name : str or None, optional
        The model, when the directory holds several MDU files.

    Returns
    -------
    DflowfmResults
        Per face the highest water level, depth and speed; the water level of each
        observation point and the time span of the run.

    Raises
    ------
    NotFoundError
        If the model or a result file is missing (``mdu_missing``, ``path_missing``).
    InputDataError
        If a file is not NetCDF (``invalid_netcdf``) or lacks a variable of D-Flow
        FM (``invalid_map``, ``invalid_his``), or its time units cannot be read
        (``invalid_time_units``).
    MissingDependencyError
        If netCDF4 (the extra ``dflowfm``) is not installed.
    """
    layout = read_layout(directory, name)
    netcdf4 = require("netCDF4", "dflowfm")
    found = _read_map(netcdf4, layout.map_file)
    his_times, stations = _read_his(netcdf4, layout.his_file)
    return DflowfmResults(
        map_file=layout.map_file,
        his_file=layout.his_file,
        his_times_s=his_times,
        stations=stations,
        **found,
    )


_ADR_0016: Final = Source(
    citation="Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core "
    "and MeshKernel from hydraulik-boundary/1, run with three checks and read per face",
    locator="Decision: read_results, one frame at a time, per face the highest water "
    "level, depth and speed",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0016-dflowfm-model-files.md",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="dflowfm_map_maxima",
        function="hydraulik.engines.dflowfm.results.read_results",
        definition="Per face the maxima over the frames of the map of the water level "
        "(mesh2d_s1), the depth (mesh2d_waterdepth) and the speed (mesh2d_ucmag, "
        "else the hypotenuse of mesh2d_ucx and mesh2d_ucy); the times as UTC "
        "seconds from the CF unit of the time variable.",
        convention="NaN-aware maxima (numpy.fmax: a gap never hides a value, a face "
        "without any value stays NaN); fill values read as NaN; every frame, one at "
        "a time.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_station_maximum",
        function="hydraulik.engines.dflowfm.results.StationSeries.max_water_level_m",
        definition="The highest water level of a station over the finite values of "
        "its series.",
        convention="Gaps left out; NaN when the series has no finite value.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_output_span",
        function="hydraulik.engines.dflowfm.results.DflowfmResults.start_s",
        definition="The first and the last output time of a run (start_s, end_s): "
        "the earlier first and the later last time of the map and the history.",
        convention="UTC seconds.",
        source=_ADR_0016,
    ),
)
"""The Tier B formulas of the module: the conventions of the results read
(CMP-2.2)."""
