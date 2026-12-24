"""Reading a D-Flow FM run: maxima per face, station series, time span."""

from pathlib import Path

import numpy as np
import pytest

from hydraulik.boundary.model import utc_seconds
from hydraulik.engines.dflowfm import read_results
from hydraulik.exceptions import NotFoundError

from ..dflowfm_fakes import write_dflowfm_his, write_dflowfm_map

START = utc_seconds("2026-01-01T00:00:00Z")
MDU = "[time]\nrefDate = 20260101\ntUnit = S\ntStart = 0.0\ntStop = 7200.0\n"
NAN = np.nan


def _run(tmp_path: Path) -> Path:
    directory = tmp_path / "run"
    (directory / "DFM_OUTPUT_toy").mkdir(parents=True)
    (directory / "toy.mdu").write_text(MDU, encoding="utf-8")
    return directory


SPEED = np.array([[0.0, 0.3, NAN], [0.2, 0.1, NAN], [0.1, 0.0, 0.5]])


def _map(
    directory: Path,
    *,
    speed: np.ndarray | None = SPEED,
    velocity: tuple[np.ndarray, np.ndarray] | None = None,
) -> None:
    levels = np.array([[0.1, 1.0, NAN], [0.4, 0.5, NAN], [0.2, 0.7, 2.0]])
    write_dflowfm_map(
        directory / "DFM_OUTPUT_toy" / "toy_map.nc",
        times_s=np.array([0.0, 3600.0, 7200.0]),
        face_x=np.array([10.0, 20.0, 30.0]),
        face_y=np.array([1.0, 2.0, 3.0]),
        water_level=levels,
        depth=levels + 1.0,
        speed=speed,
        velocity=velocity,
    )


def _his(directory: Path, dimension: str = "station") -> None:
    write_dflowfm_his(
        directory / "DFM_OUTPUT_toy" / "toy_his.nc",
        times_s=np.array([0.0, 600.0, 1200.0]),
        names=("mouth", "open bay"),
        water_level=np.array([[0.1, 0.3], [0.6, NAN], [0.2, 0.4]]),
        x=np.array([501000.0, 500500.0]),
        y=np.array([600500.0, 600800.0]),
        station_dimension=dimension,
    )


def test_the_maxima_per_face_take_every_output_time_and_skip_missing_values(
    tmp_path: Path,
) -> None:
    directory = _run(tmp_path)
    _map(directory)
    _his(directory)

    results = read_results(directory)

    np.testing.assert_allclose(results.max_water_level_m, [0.4, 1.0, 2.0])
    np.testing.assert_allclose(results.max_depth_m, [1.4, 2.0, 3.0])
    np.testing.assert_allclose(results.max_velocity_m_per_s, [0.2, 0.3, 0.5])
    np.testing.assert_allclose(results.face_x_m, [10.0, 20.0, 30.0])
    np.testing.assert_allclose(results.map_times_s, START + np.array([0, 3600, 7200]))
    assert results.epsg == 2180


def test_the_speed_comes_from_the_velocity_when_the_map_has_no_magnitude(
    tmp_path: Path,
) -> None:
    directory = _run(tmp_path)
    east = np.array([[3.0, 0.0, 1.0], [0.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    north = np.array([[4.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    _map(directory, speed=None, velocity=(east, north))
    _his(directory)

    results = read_results(directory)

    np.testing.assert_allclose(results.max_velocity_m_per_s, [5.0, 1.0, 1.0])


@pytest.mark.parametrize("dimension", ["station", "stations"])
def test_the_stations_are_named_by_station_name_whatever_its_dimension(
    tmp_path: Path, dimension: str
) -> None:
    directory = _run(tmp_path)
    _map(directory)
    _his(directory, dimension)

    results = read_results(directory)

    assert [s.name for s in results.stations] == ["mouth", "open bay"]
    mouth, bay = results.stations
    assert (mouth.x_m, mouth.y_m) == (501000.0, 600500.0)
    np.testing.assert_allclose(mouth.water_level_m, [0.1, 0.6, 0.2])
    assert (mouth.max_water_level_m, bay.max_water_level_m) == (0.6, 0.4)
    assert (results.start_s, results.end_s) == (START, START + 7200.0)


def test_a_run_without_its_results_is_not_found(tmp_path: Path) -> None:
    directory = _run(tmp_path)

    with pytest.raises(NotFoundError) as caught:
        read_results(directory)

    assert caught.value.details["reason"] == "path_missing"
