"""One ``hydraulik-boundary/1`` file drives a SFINCS and a D-Flow FM model alike.

The files of the two engines are not interchangeable, their inputs are (Nogat plan
``2026-12-09-koga``, Decision 5). The toy bay of ``hydraulik.testing`` is written once
and built into both models without an engine; both must take the same places, the same
UTC instants and the same water levels and discharges from it.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("rasterio")
pytest.importorskip("geopandas")
pytest.importorskip("hydrolib.core")
pytest.importorskip("meshkernel")

from numpy.typing import NDArray  # noqa: E402
from shapely.geometry import LineString  # noqa: E402

from hydraulik import build_model  # noqa: E402
from hydraulik.boundary.netcdf import read_boundary_file  # noqa: E402
from hydraulik.engines.dflowfm import DflowfmInputs, write_model  # noqa: E402
from hydraulik.engines.sfincs.inp import read_inp  # noqa: E402
from hydraulik.testing import (  # noqa: E402
    TOY_CRS,
    TOY_DATUM,
    TOY_EXTENT_M,
    write_boundary,
)

from ..synthetic import toy_bay_bed_m, write_raster, write_vector  # noqa: E402

Float = NDArray[np.float64]
WEST, SOUTH, EAST, NORTH = TOY_EXTENT_M


def _bc_blocks(path: Path) -> dict[str, tuple[Float, Float]]:
    """Return the time series blocks of a ``.bc`` file as UTC seconds and values."""
    blocks: dict[str, tuple[list[float], list[float]]] = {}
    name, origin = "", 0.0
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = (part.strip() for part in line.partition("="))
        if key == "name":
            name = value
            blocks[name] = ([], [])
        elif key == "unit" and value.startswith("seconds since "):
            stamp = value.removeprefix("seconds since ").replace(" +00:00", "")
            moment = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            origin = moment.timestamp()
        elif name and line[:1].isdigit():
            time_s, number = (float(word) for word in line.split())
            blocks[name][0].append(origin + time_s)
            blocks[name][1].append(number)
    return {key: (np.array(t), np.array(v)) for key, (t, v) in blocks.items()}


def _sfincs_series(model: Path, name: str) -> tuple[Float, Float]:
    """Return the times [UTC s] and the columns of ``sfincs.bzs`` or ``sfincs.dis``."""
    tref = datetime.strptime(read_inp(model)["tref"], "%Y%m%d %H%M%S")
    origin = tref.replace(tzinfo=UTC).timestamp()
    table = np.loadtxt(model / name, ndmin=2)
    return origin + table[:, 0], table[:, 1:]


def test_one_boundary_file_gives_both_engines_the_same_places_times_and_values(
    tmp_path: Path,
) -> None:
    source = write_boundary(tmp_path / "bay.nc")
    boundary = read_boundary_file(source)

    xs = WEST + 25.0 + 50.0 * np.arange(40)
    ys = NORTH - 25.0 - 50.0 * np.arange(20)  # row 0 of the raster is the north
    x, y = np.meshgrid(xs, ys)
    sfincs = tmp_path / "sfincs"
    build_model(
        dem=[
            write_raster(
                tmp_path / "bay.tif",
                toy_bay_bed_m(x, y),
                west=WEST,
                north=NORTH,
                cell=50.0,
            )
        ],
        dx_m=50.0,
        boundary=[source],
        water_level_edge=write_vector(
            tmp_path / "sea_edge.gpkg",
            LineString([(WEST - 10.0, NORTH - 10.0), (EAST + 10.0, NORTH - 10.0)]),
        ),
        datum_name=TOY_DATUM.name,
        datum_epoch=TOY_DATUM.epoch,
        output_dir=sfincs,
    )
    lattice_x, lattice_y = np.meshgrid(
        np.arange(WEST - 100.0, EAST + 101.0, 20.0),
        np.arange(SOUTH - 100.0, NORTH + 101.0, 20.0),
    )
    dflowfm = tmp_path / "dflowfm"
    written = write_model(
        dflowfm,
        DflowfmInputs(
            crs=TOY_CRS,
            domain=((WEST, SOUTH), (EAST, SOUTH), (EAST, NORTH), (WEST, NORTH)),
            cell_size_m=100.0,
            bathymetry_x_m=lattice_x.ravel(),
            bathymetry_y_m=lattice_y.ravel(),
            bathymetry_z_m=toy_bay_bed_m(lattice_x.ravel(), lattice_y.ravel()),
            bathymetry_datum=TOY_DATUM,
            boundaries=(boundary,),
            name="bay",
        ),
    )

    sea = [p for p in boundary.places if p.boundary == "sea"]
    river = next(p for p in boundary.places if p.boundary == "river")
    np.testing.assert_allclose(
        np.loadtxt(sfincs / "sfincs.bnd", ndmin=2), [[p.x, p.y] for p in sea]
    )
    np.testing.assert_allclose(np.loadtxt(sfincs / "sfincs.src"), [river.x, river.y])
    pli = (dflowfm / written.files["pli:sea"]).read_text(encoding="utf-8").split("\n")
    np.testing.assert_allclose(
        [[float(v) for v in row.split()] for row in pli[2:5]], [[p.x, p.y] for p in sea]
    )

    times, levels = _sfincs_series(sfincs, "sfincs.bzs")
    blocks = _bc_blocks(dflowfm / written.files["bc:sea"])
    assert times[0] == boundary.times_s[0] and times[-1] == boundary.times_s[-1]
    for column, block in enumerate(("sea_0001", "sea_0002", "sea_0003")):
        np.testing.assert_array_equal(blocks[block][0], times)
        np.testing.assert_allclose(blocks[block][1], levels[:, column], atol=6e-5)
        np.testing.assert_allclose(
            levels[:, column], boundary.series["water_level"][:, column], atol=6e-5
        )
    times, flows = _sfincs_series(sfincs, "sfincs.dis")
    lateral = _bc_blocks(dflowfm / written.files["laterals"])["river"]
    np.testing.assert_array_equal(lateral[0], times)
    np.testing.assert_allclose(lateral[1], flows[:, 0], atol=6e-5)
    assert timedelta(seconds=times[-1] - times[0]) == timedelta(hours=24)
