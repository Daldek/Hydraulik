"""The toy bay as a D-Flow FM model, synthetic results and a fake ``dflowfm``.

The result files follow the names of DIMRset_2027.01 (``unstruc_netcdf.f90``,
``unc_write_his.F90``): the map has ``mesh2d_s1``, ``mesh2d_waterdepth`` and
``mesh2d_ucmag`` (or ``mesh2d_ucx`` and ``mesh2d_ucy``) per face, the history
``waterlevel(time, station)`` with the names in ``station_name(station, name_len)``;
both count ``time`` in ``seconds since <RefDate> 00:00:00 +00:00``.
"""

from __future__ import annotations

import sys
import textwrap
from dataclasses import replace
from pathlib import Path
from typing import Any

import netCDF4
import numpy as np
from numpy.typing import NDArray

from hydraulik.boundary.model import utc_seconds
from hydraulik.engines.detect import DflowfmInstall
from hydraulik.engines.dflowfm import DflowfmInputs, MeteoField
from hydraulik.testing import (
    TOY_CRS,
    TOY_DATUM,
    TOY_EXTENT_M,
    TOY_START,
    boundary_set,
)

from .synthetic import toy_bay_bed_m

Float = NDArray[np.float64]

TOY_STATIONS = ((501000.0, 600500.0, "mouth"), (500500.0, 600800.0, "bay"))
"""Two observation points of the toy bay: the river mouth and the open bay."""

SLANTED_BAY = (
    (500000.0, 600000.0),
    (502000.0, 600000.0),
    (502000.0, 601400.0),
    (500000.0, 600800.0),
)
"""The toy bay with a sea coast that rises 0.3 m per metre to the east."""
ISLET = (
    (501250.0, 600400.0),
    (501500.0, 600150.0),
    (501750.0, 600400.0),
    (501500.0, 600650.0),
)
"""An island in the slanted bay; twelve 100 m cells have their centre on it."""
RIVER_CHANNEL = (
    (500900.0, 599900.0),
    (501100.0, 599900.0),
    (501100.0, 601500.0),
    (500900.0, 601500.0),
)
"""A strip of 200 m along the river channel of the toy bay, for a refinement zone."""
RIVER_EDGE = ((500950.0, 600000.0), (501050.0, 600000.0))
"""Across the river where it enters the toy bay: two 100 m edges of the south coast."""


def toy_domain() -> tuple[tuple[float, float], ...]:
    """Return the outline of the toy bay, the rectangle of ``TOY_EXTENT_M``."""
    west, south, east, north = TOY_EXTENT_M
    return ((west, south), (east, south), (east, north), (west, north))


def toy_samples(step_m: float = 20.0) -> tuple[Float, Float, Float]:
    """Return bed-level samples of the toy bay on a lattice 100 m beyond its edges."""
    west, south, east, north = TOY_EXTENT_M
    xs = np.arange(west - 100.0, east + 100.0 + step_m / 2, step_m)
    ys = np.arange(south - 100.0, north + 100.0 + step_m / 2, step_m)
    xx, yy = np.meshgrid(xs, ys)
    return xx.ravel(), yy.ravel(), toy_bay_bed_m(xx.ravel(), yy.ravel())


def toy_meteo(hours: int = 24) -> MeteoField:
    """Return hourly wind and pressure on a 1 km grid around the toy bay."""
    west, south, east, north = TOY_EXTENT_M
    x = np.arange(west - 1000.0, east + 1001.0, 1000.0)
    y = np.arange(south - 1000.0, north + 1001.0, 1000.0)
    start = utc_seconds(TOY_START)
    times = np.asarray(start + 3600.0 * np.arange(hours + 1), dtype=np.float64)
    hour, yy, xx = np.meshgrid(times - start, y, x, indexing="ij")
    hour = hour / 3600.0
    return MeteoField(
        x_m=x,
        y_m=y,
        times_s=times,
        wind_east_ms=6.0 + 2.0 * np.sin(np.pi * hour / 12.0) + 0.0 * xx,
        wind_north_ms=-2.0 + 1e-4 * (xx - west),
        air_pressure_pa=101325.0 - 300.0 * np.exp(-(((yy - north) / 2000.0) ** 2)),
    )


def toy_inputs(**changes: Any) -> DflowfmInputs:
    """Return the toy bay as a D-Flow FM model; ``changes`` replace its fields."""
    x, y, z = toy_samples()
    inputs = DflowfmInputs(
        crs=TOY_CRS,
        domain=toy_domain(),
        cell_size_m=100.0,
        bathymetry_x_m=x,
        bathymetry_y_m=y,
        bathymetry_z_m=z,
        bathymetry_datum=TOY_DATUM,
        boundaries=(boundary_set(),),
        meteo=toy_meteo(),
        observation_points=TOY_STATIONS,
        name="toy",
    )
    return replace(inputs, **changes)


def slanted_bay_inputs(**changes: Any) -> DflowfmInputs:
    """Return the toy bay with a slanted sea coast and an island as a D-Flow FM model.

    The sea places of the toy boundary lie on the slanted coast, the samples cover the
    bay and the mesh keeps its 100 m cells (no wave-Courant refinement); ``changes``
    replace fields.
    """
    full = boundary_set()
    sea = tuple(
        replace(p, y=600800.0 + 0.3 * (p.x - 500000.0)) for p in full.places[:3]
    )
    xx, yy = np.meshgrid(
        np.arange(499900.0, 502101.0, 50.0), np.arange(599900.0, 601501.0, 50.0)
    )
    inputs = toy_inputs(
        domain=SLANTED_BAY,
        holes=(ISLET,),
        bathymetry_x_m=xx.ravel(),
        bathymetry_y_m=yy.ravel(),
        bathymetry_z_m=toy_bay_bed_m(xx.ravel(), yy.ravel()),
        boundaries=(replace(full, places=(*sea, full.places[3])),),
    )
    return replace(inputs, **changes)


def _time(dataset: Any, times_s: Float, refdate: str) -> None:
    dataset.createDimension("time", None)
    variable = dataset.createVariable("time", "f8", ("time",))
    variable.standard_name = "time"
    variable.units = f"seconds since {refdate} 00:00:00 +00:00"
    variable[:] = times_s


def write_dflowfm_map(
    path: Path,
    *,
    times_s: Float,
    face_x: Float,
    face_y: Float,
    water_level: Float,
    depth: Float,
    speed: Float | None = None,
    velocity: tuple[Float, Float] | None = None,
    refdate: str = "2026-01-01",
    epsg: int = 2180,
) -> Path:
    """Write a map with the face values of shape ``(times, faces)``; NaN as -999.

    As in a map of DIMRset_2027.01, ``projected_coordinate_system`` carries the code
    as its attribute ``epsg`` and has no value.
    """
    with netCDF4.Dataset(path, "w", format="NETCDF4") as dataset:
        dataset.createDimension("mesh2d_nFaces", face_x.size)
        _time(dataset, times_s, refdate)
        crs = dataset.createVariable("projected_coordinate_system", "i4", ())
        crs.grid_mapping_name = "transverse_mercator"
        crs.epsg = np.int32(epsg)
        for name, values in (("mesh2d_face_x", face_x), ("mesh2d_face_y", face_y)):
            dataset.createVariable(name, "f8", ("mesh2d_nFaces",))[:] = values
        fields = {"mesh2d_s1": water_level, "mesh2d_waterdepth": depth}
        if speed is not None:
            fields["mesh2d_ucmag"] = speed
        if velocity is not None:
            fields["mesh2d_ucx"], fields["mesh2d_ucy"] = velocity
        for name, values in fields.items():
            variable = dataset.createVariable(
                name, "f8", ("time", "mesh2d_nFaces"), fill_value=-999.0
            )
            variable[:] = np.where(np.isfinite(values), values, -999.0)
    return path


def write_dflowfm_his(
    path: Path,
    *,
    times_s: Float,
    names: tuple[str, ...],
    water_level: Float,
    x: Float | None = None,
    y: Float | None = None,
    station_dimension: str = "station",
    refdate: str = "2026-01-01",
) -> Path:
    """Write a history with ``waterlevel`` of shape ``(times, stations)``."""
    with netCDF4.Dataset(path, "w", format="NETCDF4") as dataset:
        _time(dataset, times_s, refdate)
        dataset.createDimension(station_dimension, len(names))
        dataset.createDimension("name_len", 64)
        variable = dataset.createVariable(
            "station_name", "S1", (station_dimension, "name_len")
        )
        variable.cf_role = "timeseries_id"
        variable[:] = netCDF4.stringtochar(np.array(names, dtype="S64"))
        for name, values in (("station_x_coordinate", x), ("station_y_coordinate", y)):
            if values is not None:
                dataset.createVariable(name, "f8", (station_dimension,))[:] = values
        variable = dataset.createVariable(
            "waterlevel", "f8", ("time", station_dimension), fill_value=-999.0
        )
        variable[:] = np.where(np.isfinite(water_level), water_level, -999.0)
    return path


FAKE_DFLOWFM = textwrap.dedent(
    '''
    """A stand-in for `dflowfm --autostartstop <mdu>`, driven by its directory."""
    import os
    import shutil
    import sys
    import time
    from pathlib import Path

    arguments = sys.argv[1:]
    Path("seen.txt").write_text(
        f"{os.environ.get('OMP_NUM_THREADS', '')}|{os.getcwd()}|{' '.join(arguments)}"
    )
    mode = Path("mode.txt").read_text().strip() if Path("mode.txt").exists() else "ok"
    name = Path(arguments[arguments.index("--autostartstop") + 1]).stem
    Path("dflowfm.dia").write_text("** INFO   : Started\\n")
    if mode == "hang":
        time.sleep(60)
    output = Path(f"DFM_OUTPUT_{name}")
    output.mkdir()
    lines = [
        f"** INFO   : Opened file : {name}.mdu",
        "** WARNING: keyword [geometry] sigmaGrowthFactor is deprecated",
    ]
    if mode in ("fail", "dia_error"):
        lines.append("** ERROR  : flow_modelinit: the net file has no 2D cells")
    (output / f"{name}.dia").write_text("\\n".join(lines) + "\\n")
    print("\\n".join(lines), flush=True)
    if mode == "fail":
        sys.exit(3)
    if mode == "dia_error":
        sys.exit(0)
    shutil.copy(os.environ["FAKE_DFLOWFM_MAP"], output / f"{name}_map.nc")
    if mode != "no_his":
        shutil.copy(os.environ["FAKE_DFLOWFM_HIS"], output / f"{name}_his.nc")
    '''
)


def fake_dflowfm(folder: Path) -> DflowfmInstall:
    """Write the fake ``dflowfm`` and return the install that runs it."""
    script = folder / "fake_dflowfm.py"
    script.write_text(FAKE_DFLOWFM, encoding="utf-8")
    return DflowfmInstall("exe", (sys.executable, str(script)), None, "fake")


FAKE_DOCKER = textwrap.dedent(
    '''
    """A stand-in for the docker command: records its arguments."""
    import os
    import sys
    from pathlib import Path

    with Path(os.environ["FAKE_DOCKER_LOG"]).open("a") as stream:
        stream.write(" ".join(sys.argv[1:]) + "\\n")
    '''
)


def fake_docker(folder: Path) -> DflowfmInstall:
    """Write the fake ``docker`` and return the Docker install of D-Flow FM."""
    script = folder / "fake_docker.py"
    script.write_text(FAKE_DOCKER, encoding="utf-8")
    return DflowfmInstall(
        "docker", (sys.executable, str(script)), "hydraulik/dflowfm:dimrset_2027.01"
    )
