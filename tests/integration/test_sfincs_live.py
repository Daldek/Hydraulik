"""A model written by Hydraulik on the real SFINCS engine (marker ``live``).

Build SFINCS from its GPL source (Hydraulik's recipe ``build-sfincs.sh``, ADR-0019), set
``HYDRAULIK_SFINCS_EXE`` to its ``bin/sfincs`` and run ``pytest -m live``. The variable
is read when the module is imported, because the test fixtures clear the environment of
every test.
"""

import os
import subprocess
from pathlib import Path

import numpy as np
import pytest

from hydraulik.engines.detect import (
    SfincsInstall,
    detect_sfincs,
    detect_sfincs_library,
)
from hydraulik.engines.sfincs.model import write_model
from hydraulik.engines.sfincs.results import (
    depth_statistics,
    read_map,
    read_stations,
    surface_balance,
)
from hydraulik.engines.sfincs.run import run_sfincs
from hydraulik.exceptions import EngineError
from hydraulik.settings import load_settings

from ..synthetic import closed_basin, slope_with_outflow

EXE = os.environ.get("HYDRAULIK_SFINCS_EXE")

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not EXE, reason="set HYDRAULIK_SFINCS_EXE to run this test"),
]


def test_your_build_is_found_with_its_version_and_the_library_beside_it(
    tmp_path: Path,
) -> None:
    settings = load_settings(
        {"sfincs.exe": EXE}, environ={}, config_file=tmp_path / "none.toml"
    )

    status, install = detect_sfincs(settings)
    library = detect_sfincs_library(settings)

    assert status.found and install is not None, status.detail
    assert status.version is not None and status.version.startswith("v")
    assert (library.found, library.via) == (True, "executable"), library.detail
    prefix = Path(str(EXE)).resolve().parent.parent
    assert Path(str(library.location)).parent == prefix / "lib"


def test_closed_basin_infiltrates_by_the_scs_equation(tmp_path: Path) -> None:
    netcdf4 = pytest.importorskip("netCDF4")
    write_model(tmp_path, closed_basin())

    done = subprocess.run(
        [str(EXE)], cwd=tmp_path, capture_output=True, text=True, timeout=300
    )

    assert done.returncode == 0, done.stdout[-800:]
    with netcdf4.Dataset(tmp_path / "sfincs_map.nc") as map_file:
        rain_mm = float(np.ma.mean(map_file["cumprcp"][-1])) * 1000.0
        infiltrated_mm = float(np.ma.mean(map_file["cuminf"][-1])) * 1000.0
    with netcdf4.Dataset(tmp_path / "sfincs_his.nc") as his_file:
        stored_mm = float(his_file["point_zs"][-1, 0]) * 1000.0
    storage_mm, abstraction = 1000.0 / 80.0 * 25.4 - 254.0, 0.2  # S in mm
    runoff_mm = (rain_mm - abstraction * storage_mm) ** 2 / (
        rain_mm + (1.0 - abstraction) * storage_mm
    )
    assert rain_mm == pytest.approx(30.0, abs=0.05)
    assert infiltrated_mm == pytest.approx(rain_mm - runoff_mm, abs=0.05)
    assert stored_mm == pytest.approx(runoff_mm, abs=0.05)


def test_the_runner_and_the_reader_close_the_balance_of_a_closed_basin(
    tmp_path: Path,
) -> None:
    pytest.importorskip("netCDF4")
    inputs = closed_basin()
    write_model(tmp_path, inputs)
    seen: list[int] = []

    info = run_sfincs(
        SfincsInstall((str(EXE),)), tmp_path, timeout_s=300, progress=seen.append
    )

    run = read_map(tmp_path / "sfincs_map.nc")
    assert inputs.precip is not None
    balance = surface_balance(run, expected_rain_mm=inputs.precip.depth_mm())
    stations = read_stations(tmp_path / "sfincs_his.nc")
    assert info.returncode == 0 and seen[-1] == 100
    assert run.status == 0 and run.grid.epsg == 2180
    assert run.huthresh_m == pytest.approx(0.05)
    assert balance.flags == ()
    assert abs(balance.residual_percent) < 0.05
    assert balance.rain_m3 == pytest.approx(30.0e-3 * 100 * 100.0, rel=0.002)
    # the basin keeps its runoff everywhere, under huthresh, so no depth is in hmax
    assert depth_statistics(run).max_depth_m == 0.0
    assert balance.stored_m3 == pytest.approx(
        stations[0].depth_m[-1] * 100 * 100.0, rel=0.001
    )


def test_a_model_that_sfincs_rejects_is_an_engine_error_with_its_message(
    tmp_path: Path,
) -> None:
    write_model(tmp_path, closed_basin())
    (tmp_path / "sfincs.precip").unlink()

    with pytest.raises(EngineError) as caught:
        run_sfincs(SfincsInstall((str(EXE),)), tmp_path, timeout_s=300)

    assert "sfincs.precip" in str(caught.value)
    assert caught.value.details["reason"] == "engine_failed"
    assert caught.value.details["returncode"] != 0


def test_a_slope_with_outflow_cells_gives_its_water_away_as_the_residual(
    tmp_path: Path,
) -> None:
    pytest.importorskip("netCDF4")
    inputs = slope_with_outflow()
    write_model(tmp_path, inputs)

    run_sfincs(SfincsInstall((str(EXE),)), tmp_path, timeout_s=300)

    run = read_map(tmp_path / "sfincs_map.nc")
    assert inputs.precip is not None
    balance = surface_balance(run, expected_rain_mm=inputs.precip.depth_mm())
    statistics = depth_statistics(run, (0.05, 0.1))
    assert balance.open_boundary and balance.flags == ()
    assert 0.0 < balance.residual_percent < 50.0  # the water that left
    assert balance.infiltration_m3 == 0.0
    assert statistics.max_depth_m > 0.05  # the water ponds at the low edge
    assert statistics.flooded_area_m2[0.05] >= statistics.flooded_area_m2[0.1] > 0.0
