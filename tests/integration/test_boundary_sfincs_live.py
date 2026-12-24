"""The toy bay of ``hydraulik.testing`` built, run and read through the CLI (``live``).

Set ``HYDRAULIK_SFINCS_EXE`` to a SFINCS executable and run ``pytest -m live``. The
sea level of the toy boundary drives the northern row of the bay (``msk = 2``) and the
river enters as a point source: the water near the sea follows the tide, and the
balance of the forced run raises no residual flag.
"""

import json
import os
from pathlib import Path

import numpy as np
import pytest

from hydraulik.cli import main
from hydraulik.testing import TOY_EXTENT_M, write_boundary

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
