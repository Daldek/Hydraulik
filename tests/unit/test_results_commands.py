"""``results read`` and ``results export`` on synthetic results, library and CLI."""

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from hydraulik import check_command, export_results, read_results
from hydraulik.attribution import PMAXTP
from hydraulik.cli import main
from hydraulik.exceptions import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
)

from ..synthetic import V241_LOG_END, write_his, write_map


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """A run directory: 4 x 5 cells of 10 m, 40 cm of water at one cell."""
    folder = tmp_path / "run"
    folder.mkdir()
    depth = np.zeros((4, 5))
    depth[0, 1] = 0.40
    depth[2, 3] = 0.12
    write_map(folder / "sfincs_map.nc", depth=depth, rain_m=0.03, infiltration_m=0.03)
    write_his(folder / "sfincs_his.nc", names=("outlet",), x=(1015.0,), y=(2005.0,))
    return folder


def test_reading_a_run_gives_the_grid_the_maxima_the_balance_and_the_stations(
    run: Path,
) -> None:
    body = read_results(run_dir=run, thresholds_m=[0.1, 0.3]).to_dict()

    assert body["schema"] == "hydraulik-results/1"
    assert body["grid"]["epsg"] == 2180 and body["grid"]["active_cells"] == 20
    assert body["depth"]["max_depth_m"] == pytest.approx(0.40)
    assert body["depth"]["max_depth_water_level_m"] == pytest.approx(0.40)
    assert (body["depth"]["max_depth_x_m"], body["depth"]["max_depth_y_m"]) == (
        1015.0,
        2005.0,
    )
    assert body["depth"]["flooded_area_m2"] == [
        {"threshold_m": 0.1, "area_m2": 200.0},
        {"threshold_m": 0.3, "area_m2": 100.0},
    ]
    assert body["balance"]["flags"] == ["balance_residual"]  # 0.4 m + 0.12 m stored
    assert [s["name"] for s in body["stations"]] == ["outlet"]


@pytest.mark.parametrize(("water_m", "level"), [(0.02, "warning"), (0.0, "info")])
def test_a_rain_held_under_the_wet_dry_threshold_is_a_warning(
    tmp_path: Path, water_m: float, level: str
) -> None:
    # 20 mm on 2,000 m2 stay where they fell: a map without a flood, not a flood of none
    write_map(
        tmp_path / "sfincs_map.nc", depth=np.full((4, 5), water_m), rain_m=water_m
    )

    notices = read_results(run_dir=tmp_path).notices

    (told,) = [entry for entry in notices if entry["code"] == "no_flooding"]
    assert told["level"] == level
    assert ("0.05 m" in told["message"] and "40 m3" in told["message"]) == (water_m > 0)


def test_the_map_file_itself_names_a_run_too_and_the_station_file_is_optional(
    run: Path,
) -> None:
    (run / "sfincs_his.nc").unlink()

    body = read_results(run_dir=run / "sfincs_map.nc").to_dict()

    assert body["stations"] == []
    assert body["depth"]["flooded_area_m2"][0]["threshold_m"] == 0.1  # the default


def test_the_mean_time_step_of_a_v2_4_1_run_comes_from_its_log_not_its_map(
    tmp_path: Path,
) -> None:
    write_map(tmp_path / "sfincs_map.nc", average_dt=863629.44)  # the sum of steps
    (tmp_path / "sfincs.log").write_text(V241_LOG_END, encoding="utf-8")

    logged = read_results(run_dir=tmp_path).to_dict()["engine"]["average_dt_s"]
    (tmp_path / "sfincs.log").unlink()
    unlogged = read_results(run_dir=tmp_path).to_dict()["engine"]["average_dt_s"]

    assert logged == pytest.approx(4.07)
    assert unlogged is None  # the map of v2.4.1 has no mean to fall back on


def test_the_mean_time_step_of_a_v2_5_0_map_is_read_when_there_is_no_log(
    tmp_path: Path,
) -> None:
    write_map(
        tmp_path / "sfincs_map.nc",
        revision="$Rev: v2.5.0 Hautacam Release 2026.02",
        average_dt=4.07,
    )

    body = read_results(run_dir=tmp_path).to_dict()

    assert body["engine"]["average_dt_s"] == pytest.approx(4.07)


def test_a_threshold_under_huthresh_is_a_validation_error_naming_the_reason(
    run: Path,
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        read_results(run_dir=run, thresholds_m=[0.01])

    assert caught.value.details["reason"] == "below_huthresh"


def test_the_expected_rain_is_compared_with_the_map(run: Path) -> None:
    document = read_results(run_dir=run, expected_rain_mm=60.0)

    assert "rain_mismatch" in document.to_dict()["balance"]["flags"]
    assert "rain_mismatch" in [n["code"] for n in document.notices]


def test_a_directory_without_a_map_is_not_found(tmp_path: Path) -> None:
    with pytest.raises(NotFoundError) as caught:
        read_results(run_dir=tmp_path)

    assert caught.value.details["reason"] == "results_missing"


def test_a_map_is_exported_as_a_geotiff_and_a_second_export_needs_force(
    run: Path, tmp_path: Path
) -> None:
    rasterio = pytest.importorskip("rasterio")
    target = tmp_path / "out" / "hmax.tif"

    document = export_results(run_dir=run, variable="max_depth", output=target)

    body = document.to_dict()
    assert (body["format"], body["variable"]) == ("geotiff", "max_depth")
    assert [f["status"] for f in body["files"]] == ["written"]
    with rasterio.open(target) as raster:
        assert raster.crs.to_epsg() == 2180
        assert float(raster.read(1, masked=True).max()) == pytest.approx(0.40)
    with pytest.raises(ConflictError):
        export_results(run_dir=run, variable="max_depth", output=target)
    level = export_results(
        run_dir=run, variable="max_water_level", output=tmp_path / "level.tif"
    )
    assert level.to_dict()["files"][0]["status"] == "written"
    again = export_results(run_dir=run, variable="max_depth", output=target, force=True)
    assert again.to_dict()["files"][0]["status"] == "replaced"
    assert sorted(p.name for p in target.parent.iterdir()) == ["hmax.tif"]


def test_the_stations_are_exported_as_a_table(run: Path, tmp_path: Path) -> None:
    target = tmp_path / "stations.csv"

    body = export_results(run_dir=run, variable="stations", output=target).to_dict()

    assert body["format"] == "csv"
    assert target.read_text().splitlines()[0] == "time_s,station,level_m,depth_m"


def test_the_attribution_of_a_run_is_read_and_written_into_every_export(
    run: Path, tmp_path: Path
) -> None:
    rasterio = pytest.importorskip("rasterio")
    (run / "ATTRIBUTION.txt").write_text(PMAXTP.to_file(), encoding="utf-8")
    table, raster_path = tmp_path / "stations.csv", tmp_path / "hmax.tif"

    read = read_results(run_dir=run).to_dict()
    stations = export_results(run_dir=run, variable="stations", output=table).to_dict()
    raster = export_results(run_dir=run, variable="max_depth", output=raster_path)

    for body in (read, stations, raster.to_dict()):
        assert body["attribution"] == list(PMAXTP.lines)
        assert body["terms_notice"] == list(PMAXTP.notice)
    with table.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [r["attribution"] for r in rows[: len(PMAXTP.lines)]] == list(PMAXTP.lines)
    assert [r["terms_notice"] for r in rows[: len(PMAXTP.notice)]] == list(
        PMAXTP.notice
    )
    assert rows[0]["station"] == "outlet"
    with rasterio.open(raster_path) as opened:
        tags = opened.tags()
    assert tags["attribution"].split("\n") == list(PMAXTP.lines)
    assert tags["terms_notice"].split("\n") == list(PMAXTP.notice)


def test_stations_of_a_run_without_a_station_file_are_not_found(
    run: Path, tmp_path: Path
) -> None:
    (run / "sfincs_his.nc").unlink()

    with pytest.raises(NotFoundError):
        export_results(run_dir=run, variable="stations", output=tmp_path / "s.csv")


def test_an_unknown_variable_and_a_directory_as_output_are_refused(
    run: Path, tmp_path: Path
) -> None:
    with pytest.raises(InvalidInputError) as unknown:
        export_results(run_dir=run, variable="elevation", output=tmp_path / "e.tif")
    with pytest.raises(InvalidInputError) as directory:
        export_results(run_dir=run, variable="max_depth", output=tmp_path)

    assert unknown.value.details["allowed"][-1] == "cross_sections"
    assert directory.value.details["reason"] == "not_a_file"


def test_an_output_inside_a_store_of_another_tool_is_a_conflict(
    run: Path, tmp_path: Path
) -> None:
    store = tmp_path / "store"
    store.mkdir()
    (store / "kartograf-store.json").write_text("{}", encoding="utf-8")

    with pytest.raises(ConflictError) as caught:
        export_results(run_dir=run, variable="stations", output=store / "s.csv")

    assert caught.value.details["reason"] == "output_in_store"
    assert not (store / "s.csv").exists()


def test_check_plans_an_export_without_writing(run: Path, tmp_path: Path) -> None:
    target = tmp_path / "plan" / "hmax.tif"

    plan = check_command(
        "results export", run_dir=str(run), variable="max_depth", output=str(target)
    )

    body = plan.to_dict()
    assert [(t["name"], t["action"]) for t in body["targets"]] == [
        ("hmax.tif", "write")
    ]
    assert not target.parent.exists()


def test_the_cli_prints_the_envelope_of_a_read_and_of_an_export_plan(
    run: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        main(
            [
                "results",
                "read",
                "--run-dir",
                str(run),
                "--thresholds-m",
                "0.1",
                "--json",
            ]
        )
        == 0
    )
    read = json.loads(capsys.readouterr().out)
    target = tmp_path / "hmax.tif"
    code = main(
        [
            "results",
            "export",
            "--run-dir",
            str(run),
            "--variable",
            "max_depth",
            "--output",
            str(target),
            "--check",
            "--json",
        ]
    )
    plan = json.loads(capsys.readouterr().out)

    assert (
        read["command"],
        read["result"]["depth"]["flooded_area_m2"][0]["area_m2"],
    ) == (
        "results read",
        200.0,
    )
    assert any(n["code"] == "balance_residual" for n in read["notices"])
    unreferenced = [n for n in read["notices"] if n["code"] == "unreferenced_formula"]
    assert [n["details"]["formula"] for n in unreferenced][:1] == ["balance_residual"]
    assert read["formula_versions"]["balance_residual"] == 1
    assert "formula_versions" not in plan  # an export plan applies no threshold
    assert code == 0 and plan["check"] is True
    assert plan["result"]["schema"] == "hydraulik-plan/1" and not target.exists()


def test_the_discharge_of_a_cross_section_is_read_and_exported_without_a_station(
    run: Path, tmp_path: Path
) -> None:
    write_his(
        run / "sfincs_his.nc",
        discharge={"most Łabędzi": (0.0, 3.5, -1.25), "K1": (0.0, 0.0, 0.5)},
        points=False,
    )
    target = tmp_path / "q.csv"

    body = read_results(run_dir=run).to_dict()
    export_results(run_dir=run, variable="cross_sections", output=target)
    with pytest.raises(NotFoundError) as caught:
        export_results(run_dir=run, variable="stations", output=tmp_path / "s.csv")

    assert body["stations"] == []  # SFINCS writes a point although there is none
    assert body["cross_sections"][0] == {
        "name": "most Łabędzi",
        "max_discharge_m3_per_s": 3.5,
        "min_discharge_m3_per_s": -1.25,
        "time_of_max_s": 600.0,
    }
    with target.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[1] == {
        "time_s": "600",
        "cross_section": "most Łabędzi",
        "discharge_m3_per_s": "3.5",
    }
    assert len(rows) == 6
    assert caught.value.details["reason"] == "results_missing"
    assert not (tmp_path / "s.csv").exists()
