"""Synthetic SFINCS result files and a fake SFINCS program for tests without an engine.

The files follow the layout of the real ones (checked on SFINCS v2.4.1 and ``main``):
``sfincs_map.nc`` has ``n`` (rows from the south) and ``m`` (columns), ``h`` at the
output times unmasked, ``hmax`` masked under ``huthresh``, accumulated ``cumprcp`` and
``cuminf`` on ``timemax``, the grid in ``corner_x`` and ``corner_y``, the CRS in
``crs`` and the input keys in ``inp``; ``sfincs_his.nc`` has ``point_zs`` per station.
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path
from typing import Any

import netCDF4
import numpy as np
from numpy.typing import NDArray

from hydraulik.engines.detect import SfincsInstall
from hydraulik.engines.sfincs.model import (
    ModelInputs,
    RegularGrid,
    precip_breakpoints,
)
from hydraulik.model.options import DEFAULT_START

Float = NDArray[np.float64]

FILL = -99999.0


def write_map(
    path: Path,
    *,
    rows: int = 4,
    columns: int = 5,
    x0: float = 1000.0,
    y0: float = 2000.0,
    dx: float = 10.0,
    epsg: int = 2180,
    active: NDArray[np.bool_] | None = None,
    outflow: NDArray[np.bool_] | None = None,
    water_level: NDArray[np.bool_] | None = None,
    inputs: dict[str, str] | None = None,
    bed: Float | None = None,
    depth: Float | None = None,
    rain_m: Float | float = 0.03,
    infiltration_m: Float | float = 0.01,
    huthresh: float = 0.05,
    end_time_s: float = 7200.0,
    depth_time_s: float = 7200.0,
    status: float | None = 0.0,
    with_accumulated: bool = True,
    with_rain: bool = True,
    earlier_max_m: Float | None = None,
    revision: str = "$Rev: v2.4.1 Galibier+",
    average_dt: float = 2.5,
) -> None:
    """Write a regular-grid ``sfincs_map.nc`` with two output frames.

    ``depth`` is the water depth of the last frame [m] (the first frame is dry);
    ``hmax`` equals it and is masked under ``huthresh``; ``rain_m`` and
    ``infiltration_m`` fill ``cumprcp`` and ``cuminf`` (a scalar or an array), which
    ``with_rain=False`` leaves out, as SFINCS does for a model without rain.
    ``water_level`` marks the cells with ``msk = 2``; ``inputs`` are more text
    attributes of ``inp``, padded with blanks to 256 characters as SFINCS writes them
    (``srcfile``, ``precipfile``). ``earlier_max_m`` adds a frame of the maxima before
    the last one, as a run with a short ``dtmaxout`` has: its ``hmax`` [m], a ``vmax``
    of 2 m/s where it is wet and half of the rain and the infiltration.
    """
    shape = (rows, columns)
    mask = np.ones(shape, dtype=np.int32) if active is None else active.astype(np.int32)
    if water_level is not None:
        mask[water_level] = 2
    if outflow is not None:
        mask[outflow] = 3
    bed_m = np.zeros(shape) if bed is None else bed
    depth_m = np.zeros(shape) if depth is None else depth
    with netCDF4.Dataset(path, "w") as ds:
        ds.setncattr("Build-Revision", revision)
        ds.createDimension("n", rows)
        ds.createDimension("m", columns)
        ds.createDimension("corner_n", rows + 1)
        ds.createDimension("corner_m", columns + 1)
        ds.createDimension("time", 2)
        frames = 1 if earlier_max_m is None else 2
        ds.createDimension("timemax", frames)
        ds.createDimension("runtime", 1)
        cx, cy = np.meshgrid(
            x0 + dx * np.arange(columns + 1), y0 + dx * np.arange(rows + 1)
        )
        for name, values in (("corner_x", cx), ("corner_y", cy)):
            var = ds.createVariable(name, "f4", ("corner_n", "corner_m"))
            var[:] = values
        crs = ds.createVariable("crs", "i4", ())
        crs.setncattr("epsg", np.int32(epsg))
        inp = ds.createVariable("inp", "i4", ())
        inp.setncattr("huthresh", np.float32(huthresh))
        for key, text in (inputs or {}).items():
            inp.setncattr(key, text.ljust(256))
        ds.createVariable("msk", "i4", ("n", "m"), fill_value=-999)[:] = mask
        zb = ds.createVariable("zb", "f4", ("n", "m"), fill_value=FILL)
        zb[:] = np.ma.masked_where(mask == 0, bed_m)
        ds.createVariable("time", "f4", ("time",))[:] = [0.0, depth_time_s]
        h = ds.createVariable("h", "f4", ("time", "n", "m"), fill_value=FILL)
        h[0] = np.ma.masked_where(mask == 0, np.zeros(shape))
        h[1] = np.ma.masked_where(mask == 0, depth_m)
        if with_accumulated:
            ds.createVariable("timemax", "f4", ("timemax",))[:] = [
                end_time_s / frames * (frame + 1) for frame in range(frames)
            ]
            maps: list[tuple[str, Any]] = [("vmax", np.where(depth_m > 0, 0.5, 0.0))]
            if with_rain:
                maps += [
                    ("cumprcp", np.broadcast_to(rain_m, shape)),
                    ("cuminf", np.broadcast_to(infiltration_m, shape)),
                ]
            for name, values in maps:
                var = ds.createVariable(
                    name, "f4", ("timemax", "n", "m"), fill_value=FILL
                )
                var[-1] = np.ma.masked_where(mask == 0, values)
                if earlier_max_m is not None:
                    var[0] = np.ma.masked_where(
                        mask == 0,
                        np.where(earlier_max_m > 0, 2.0, 0.0)
                        if name == "vmax"
                        else 0.5 * np.asarray(values),
                    )
            hmax = ds.createVariable(
                "hmax", "f4", ("timemax", "n", "m"), fill_value=FILL
            )
            hmax[-1] = np.ma.masked_where((mask == 0) | (depth_m < huthresh), depth_m)
            if earlier_max_m is not None:
                hmax[0] = np.ma.masked_where(
                    (mask == 0) | (earlier_max_m < huthresh), earlier_max_m
                )
        if status is not None:
            ds.createVariable("status", "f4", ("runtime",))[:] = [status]
        ds.createVariable("total_runtime", "f4", ("runtime",))[:] = [1.5]
        ds.createVariable("average_dt", "f4", ("runtime",))[:] = [average_dt]


V241_LOG_END = textwrap.dedent(
    """
    ---------- Simulation finished -----------

     Total time             :   2885.061
     Total simulation time  :   2885.018
     Time in input          :      0.043
     Time in boundaries     :     19.735 (  0.7%)
     Time in discharges     :      0.044 (  0.0%)
     Time in momentum       :   2421.651 ( 83.9%)
     Time in continuity     :    440.186 ( 15.3%)
     Time in output         :      6.962 (  0.2%)

     Average time step (s)  :      4.070

    ----------- Closing off SFINCS -----------
    """
)
"""The end of ``sfincs.log`` of a 10-day run on SFINCS v2.4.1, whose map holds
``average_dt = 863629.44``: the sum of the steps, written before the division."""


def write_his(
    path: Path,
    *,
    names: tuple[str, ...] = ("outlet",),
    x: tuple[float, ...] = (1025.0,),
    y: tuple[float, ...] = (2015.0,),
    bed: tuple[float, ...] = (0.0,),
    times: tuple[float, ...] = (0.0, 600.0, 1200.0),
    level: Float | None = None,
    discharge: dict[str, tuple[float, ...]] | None = None,
    points: bool = True,
) -> None:
    """Write ``sfincs_his.nc`` with ``point_zs`` of shape ``(time, stations)``.

    ``discharge`` adds cross-sections, a name with its series; ``points=False`` says in
    ``inp`` that the model had none, as SFINCS does beside its placeholder of a point.
    """
    count = len(names)
    series = (
        np.tile(np.array([0.0, 0.02, 0.1]), (count, 1)).T if level is None else level
    )
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("time", len(times))
        ds.createDimension("stations", count)
        ds.createDimension("pointnamelength", 256)
        name_var = ds.createVariable(
            "station_name", "S1", ("stations", "pointnamelength")
        )
        for index, name in enumerate(names):
            padded = name.encode().ljust(256, b"\x00")
            name_var[index, :] = np.frombuffer(padded, dtype="S1")
        ds.createVariable("point_x", "f4", ("stations",))[:] = x
        ds.createVariable("point_y", "f4", ("stations",))[:] = y
        ds.createVariable("point_zb", "f4", ("stations",), fill_value=FILL)[:] = bed
        ds.createVariable("time", "f4", ("time",))[:] = times
        zs = ds.createVariable("point_zs", "f4", ("time", "stations"), fill_value=FILL)
        zs[:] = series
        inp = ds.createVariable("inp", "i4", ())
        inp.setncattr("obsfile", ("sfincs.obs" if points else "none").ljust(256))
        if discharge:
            ds.createDimension("crosssections", len(discharge))
            crs_name = ds.createVariable(
                "crosssection_name", "S1", ("crosssections", "pointnamelength")
            )
            for index, name in enumerate(discharge):
                crs_name[index, :] = np.frombuffer(
                    name.encode().ljust(256, b" "), dtype="S1"
                )
            flows = ds.createVariable(
                "crosssection_discharge", "f4", ("time", "crosssections")
            )
            flows[:] = np.array(list(discharge.values())).T


FAKE_SFINCS = textwrap.dedent(
    '''
    """A stand-in for the SFINCS program, driven by files of the model directory."""
    import os
    import shutil
    import sys
    import time
    from pathlib import Path

    mode = Path("mode.txt").read_text().strip() if Path("mode.txt").exists() else "ok"
    if not Path("sfincs.inp").exists() and mode != "hang":
        print('Error   : SFINCS input file "sfincs.inp" not found! SFINCS has stopped!')
        sys.exit(2)
    Path("seen.txt").write_text(
        f"{os.environ.get('OMP_NUM_THREADS', '')}|{os.getcwd()}"
    )
    if mode == "hang":
        time.sleep(60)
    if mode == "fail":
        print(" 0% complete,       - s remaining ...", flush=True)
        print('Error   : Precipitation prcp file "sfincs.precip" not found!')
        sys.exit(2)
    for percent in (0, 50, 100):
        print(f"{percent:3d}% complete,       - s remaining ...", flush=True)
    if mode != "silent":
        shutil.copy(os.environ["FAKE_SFINCS_MAP"], "sfincs_map.nc")
        if os.environ.get("FAKE_SFINCS_HIS"):
            shutil.copy(os.environ["FAKE_SFINCS_HIS"], "sfincs_his.nc")
    Path("sfincs.log").write_text("log of the fake run\\n")
    '''
)


def fake_sfincs(folder: Path) -> SfincsInstall:
    """Write the fake SFINCS program and return the install that runs it."""
    script = folder / "fake_sfincs.py"
    script.write_text(FAKE_SFINCS, encoding="utf-8")
    return SfincsInstall((sys.executable, str(script)), "fake")


def closed_basin() -> ModelInputs:
    """A flat 10 x 10 basin of 10 m cells, 30 mm of rain, CN 80, no outflow."""
    grid = RegularGrid(0.0, 0.0, 10.0, 10, 10)
    return ModelInputs(
        grid=grid,
        elevation_m=np.zeros(grid.shape),
        active=np.ones(grid.shape, dtype=bool),
        tref=DEFAULT_START,
        precip=precip_breakpoints([5.0] * 6, 600.0, 7200.0),
        tstop_s=7200.0,
        manning=np.full(grid.shape, 0.03),
        retention_in=np.full(grid.shape, 2.5),  # S of CN 80: 1000 / 80 - 10 inches
        observation_points=((55.0, 55.0, "centre"),),
        dtmax_s=10.0,
        dtout_s=7200.0,
        dthisout_s=600.0,
    )


def slope_with_outflow() -> ModelInputs:
    """A 10 x 10 slope (0.4 %) towards two outflow cells at the south edge, 60 mm."""
    grid = RegularGrid(0.0, 0.0, 10.0, 10, 10)
    rows = np.arange(10)[:, None] * np.ones((1, 10))
    outflow = np.zeros(grid.shape, dtype=bool)
    outflow[0, 4:6] = True
    return ModelInputs(
        grid=grid,
        elevation_m=0.5 + 0.04 * rows,
        active=np.ones(grid.shape, dtype=bool),
        tref=DEFAULT_START,
        precip=precip_breakpoints([30.0, 30.0], 900.0, 7200.0),
        tstop_s=7200.0,
        outflow=outflow,
        manning=0.04,
        dtmax_s=10.0,
        dtout_s=7200.0,
        observation_points=((55.0, 5.0, "low"),),
    )


def write_raster(
    path: Path,
    values: Float,
    *,
    west: float = 362000.0,
    north: float = 504020.0,
    cell: float = 1.0,
    epsg: int | str | None = 2180,
    nodata: float | None = -9999.0,
    scale: float = 1.0,
    unit: str | None = None,
) -> Path:
    """Write a single-band float32 GeoTIFF; ``values`` is north-up, row 0 at ``north``.

    NaN in ``values`` becomes ``nodata``; ``epsg=None`` writes a raster without a CRS;
    ``"2180+9651"`` one that names its system of heights too; ``scale`` and ``unit``
    are what the band declares, the numbers stay as given.
    """
    import rasterio
    from rasterio.transform import from_origin

    data = np.where(np.isfinite(values), values, nodata if nodata is not None else 0.0)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=data.shape[0],
        width=data.shape[1],
        count=1,
        dtype="float32",
        crs=None if epsg is None else f"EPSG:{epsg}",
        transform=from_origin(west, north, cell, cell),
        nodata=nodata,
    ) as target:
        target.write(data.astype("float32"), 1)
        if scale != 1.0:
            target.scales = (scale,)
        if unit is not None:
            target.units = (unit,)
    return path


def write_vector(
    path: Path, shape: object, *, epsg: int | None = 2180, layer: str = "shapes"
) -> Path:
    """Write one geometry (a shapely object) to a GeoPackage layer."""
    import geopandas

    frame = geopandas.GeoDataFrame(
        {"id": [1]},
        geometry=[shape],
        crs=None if epsg is None else f"EPSG:{epsg}",
    )
    frame.to_file(path, layer=layer, driver="GPKG")
    return path


def toy_bay_bed_m(x: Float, y: Float) -> Float:
    """Return the bed level [m above ``TOY_DATUM``] of the toy bay of hydraulik.testing.

    The bed falls from +2 m at the south edge to -4 m at the north edge (the sea line
    of the toy boundary); the coast (0 m) lies a third of the way north. A river
    channel 120 m wide and 1.5 m deep runs north along x = 501000 from the river place
    at the south edge to the sea.
    """
    from hydraulik.testing import TOY_EXTENT_M

    _, south, _, north = TOY_EXTENT_M
    plane = 2.0 - 6.0 * (np.asarray(y, dtype=np.float64) - south) / (north - south)
    channel = np.abs(np.asarray(x, dtype=np.float64) - 501000.0) <= 60.0
    return np.where(channel, np.minimum(plane, -1.5), plane)


def read_model_array(directory: Path, name: str, dtype: str) -> Float:
    """Read a per-cell file of a model into ``(rows, columns)``, row 0 south, NaN where
    the cell is not active (the layout that ``write_model`` documents)."""
    from hydraulik.engines.sfincs.inp import read_inp

    inp = read_inp(directory)
    rows, columns = int(inp["nmax"]), int(inp["mmax"])
    raw = (directory / inp["indexfile"]).read_bytes()
    index = np.frombuffer(raw[4:], dtype=np.int32)
    values = np.frombuffer((directory / name).read_bytes(), dtype=dtype)
    flat = np.full(rows * columns, np.nan)
    flat[index - 1] = values
    result: Float = flat.reshape((columns, rows)).T
    return result


def write_codes(
    path: Path,
    codes: NDArray[np.uint8],
    *,
    west: float = 362000.0,
    north: float = 504020.0,
    cell: float = 1.0,
    epsg: int = 2180,
) -> Path:
    """Write a single-band uint8 GeoTIFF of class codes (0 is no data), north-up.

    This is the form of the hydrologic soil groups of Kartograf: 1 A to 4 D.
    """
    import rasterio
    from rasterio.transform import from_origin

    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=codes.shape[0],
        width=codes.shape[1],
        count=1,
        dtype="uint8",
        crs=f"EPSG:{epsg}",
        transform=from_origin(west, north, cell, cell),
        nodata=0,
    ) as target:
        target.write(codes, 1)
    return path


def add_layer(
    path: Path,
    name: str,
    geometries: list[Any],
    *,
    epsg: int = 2180,
    **attributes: list[Any],
) -> Path:
    """Add a layer of shapely geometries to a GeoPackage (a BDOT10k stand-in).

    ``attributes`` are the columns, one value per geometry (``RODZAJ=["las"]``).
    """
    import geopandas

    frame = geopandas.GeoDataFrame(attributes, geometry=geometries, crs=f"EPSG:{epsg}")
    frame.to_file(path, layer=name, driver="GPKG", mode="a")
    return path


def write_catchment(folder: Path) -> dict[str, Path]:
    """Write the data of a 100 m x 100 m catchment in the form Kartograf delivers it.

    The terrain (1 m cells, EPSG:2180, south-west corner 362000, 504000) falls 2 % to
    the south; grass covers the west half and the asphalt of a car park the east half, a
    BDOT10k GeoPackage with the layers ``OT_PTTR_A`` and ``OT_PTPL_A``; the soil is
    group C (3) everywhere, one raster cell of 100 m. Returns the paths by product:
    ``elevation``, ``landcover`` and ``soil``.
    """
    from shapely.geometry import box

    west, south = 362000.0, 504000.0
    ys = south + 100.0 - (np.arange(100) + 0.5)
    terrain = np.tile((0.02 * (ys - south))[:, None], (1, 100))
    folder.mkdir(parents=True, exist_ok=True)
    elevation = write_raster(
        folder / "elevation.tif", terrain, west=west, north=south + 100.0
    )
    landcover = folder / "bdot10k.gpkg"
    add_layer(
        landcover,
        "OT_PTTR_A",
        [box(west, south, west + 50.0, south + 100.0)],
        RODZAJ=["roślinność trawiasta"],
    )
    add_layer(
        landcover,
        "OT_PTPL_A",
        [box(west + 50.0, south, west + 100.0, south + 100.0)],
        MATERIALNAWIERZCHNI=["masa bitumiczna"],
    )
    soil = write_codes(
        folder / "soil.tif",
        np.array([[3]], dtype=np.uint8),
        west=west,
        north=south + 100.0,
        cell=100.0,
    )
    return {"elevation": elevation, "landcover": landcover, "soil": soil}
