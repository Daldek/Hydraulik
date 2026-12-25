"""The toy bay of ``hydraulik.testing`` built, run and read through the CLI (``live``).

Set ``HYDRAULIK_SFINCS_EXE`` to a SFINCS executable and run ``pytest -m live``. The
sea level of the toy boundary drives the northern row of the bay (``msk = 2``) and the
river enters as a point source: the water near the sea follows the tide, and the
balance of the forced run raises no residual flag.
"""

import json
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from hydraulik import build_model, run_model
from hydraulik.boundary.netcdf import write_boundary_file
from hydraulik.cli import main
from hydraulik.testing import TOY_EXTENT_M, boundary_set, write_boundary

from ..synthetic import toy_bay_bed_m, write_raster, write_vector

EXE = os.environ.get("HYDRAULIK_SFINCS_EXE")

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not EXE, reason="set HYDRAULIK_SFINCS_EXE to run this test"),
]


def _call(capsys: pytest.CaptureFixture[str], *args: str) -> dict[str, object]:
    code = main([*args, "--json"])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    envelope: dict[str, object] = json.loads(captured.out)
    return envelope


def test_the_toy_bay_runs_on_sfincs_forced_by_its_sea_and_its_river(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("rasterio")
    pytest.importorskip("netCDF4")
    from shapely.geometry import LineString

    monkeypatch.setenv("HYDRAULIK_SFINCS_EXE", str(EXE))
    west, _, east, north = TOY_EXTENT_M
    x, y = np.meshgrid(
        west + 25.0 + 50.0 * np.arange(40), north - 25.0 - 50.0 * np.arange(20)
    )
    dem = write_raster(
        tmp_path / "bay.tif", toy_bay_bed_m(x, y), west=west, north=north, cell=50.0
    )
    edge = write_vector(
        tmp_path / "sea_edge.gpkg",
        LineString([(west - 10.0, north - 10.0), (east + 10.0, north - 10.0)]),
    )
    boundary = write_boundary(tmp_path / "toy.nc")
    stations = tmp_path / "stations.csv"
    stations.write_text(f"name,x_m,y_m\nsea,{west + 1025.0},{north - 75.0}\n")
    model, run = tmp_path / "model", tmp_path / "run"

    built = _call(
        capsys,
        "model",
        "build",
        "--dem-file",
        str(dem),
        "--dx-m",
        "50",
        "--boundary-file",
        str(boundary),
        "--water-level-edge-file",
        str(edge),
        "--datum-name",
        "PL-EVRF2007-NH",
        "--datum-epoch",
        "2000.0",
        "--observation-points-file",
        str(stations),
        "--output-dir",
        str(model),
    )
    ran = _call(
        capsys, "model", "run", "--model-dir", str(model), "--output-dir", str(run)
    )
    read = _call(capsys, "results", "read", "--run-dir", str(run))

    assert built["result"]["boundary"]["tstop"] == "2026-01-02T00:00:00Z"  # type: ignore[index]
    results = ran["result"]["results"]  # type: ignore[index]
    assert results["engine"]["status"] == 0
    balance = read["result"]["balance"]  # type: ignore[index]
    assert balance["forcing"] == ["water_level", "discharge"]
    assert balance["flags"] == []
    assert "boundary_forcing" in [n["code"] for n in read["notices"]]  # type: ignore[attr-defined]
    # the bed is -3.55 m there; the tide of sea_2 and sea_3 peaks at 0.75 to 0.80 m
    (station,) = read["result"]["stations"]  # type: ignore[index]
    assert 3.9 < station["max_depth_m"] < 4.6


def test_a_polder_behind_a_dike_starts_dry_and_stays_dry_beside_a_full_bay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("rasterio")
    monkeypatch.setenv("HYDRAULIK_SFINCS_EXE", str(EXE))
    netcdf = pytest.importorskip("netCDF4")
    from shapely.geometry import LineString

    west, _, east, north = TOY_EXTENT_M
    x, y = np.meshgrid(
        west + 25.0 + 50.0 * np.arange(40), north - 25.0 - 50.0 * np.arange(20)
    )
    bed = toy_bay_bed_m(x, y)
    bed[14] = 3.0  # a dike of one row, and south of it a polder
    bed[15:] = -2.0
    toy = boundary_set(hours=3.0)
    write_boundary_file(
        tmp_path / "sea.nc",
        replace(
            toy,
            places=toy.places[:3],
            series={"water_level": toy.series["water_level"][:, :3]},
        ),
    )
    build_model(
        dem_file=[
            write_raster(tmp_path / "b.tif", bed, west=west, north=north, cell=50.0)
        ],
        dx_m=50.0,
        boundary_file=[tmp_path / "sea.nc"],
        water_level_edge_file=write_vector(
            tmp_path / "sea_edge.gpkg",
            LineString([(west - 10.0, north - 10.0), (east + 10.0, north - 10.0)]),
        ),
        datum_name="PL-EVRF2007-NH",
        datum_epoch="2000.0",
        output_dir=tmp_path / "model",
    )

    run_model(model_dir=tmp_path / "model", output_dir=tmp_path / "run")

    with netcdf.Dataset(tmp_path / "run" / "sfincs_map.nc") as result:
        depth = np.ma.filled(result["h"][:], 0.0)
    assert depth[:, :6].max() == 0.0  # the polder and the dike, at both times
    assert depth[0, 19].min() > 3.9  # the sea, 0.2 to 0.3 m over a bed at -3.85 m
