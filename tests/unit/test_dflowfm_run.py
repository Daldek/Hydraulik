"""Running D-Flow FM: the run directory, the three checks of success, Docker."""

import dataclasses
import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from hydraulik.engines.detect import DflowfmInstall
from hydraulik.engines.dflowfm import run_model
from hydraulik.exceptions import ConflictError, EngineError

from ..dflowfm_fakes import (
    fake_dflowfm,
    fake_docker,
    write_dflowfm_his,
    write_dflowfm_map,
)

MDU = "[time]\nrefDate = 20260101\ntUnit = S\ntStart = 0.0\ntStop = 86400.0\n"


def _results(folder: Path, end_s: float) -> tuple[Path, Path]:
    """Write a map and a history whose last time is ``end_s``."""
    map_times = np.arange(0.0, end_s + 1.0, 3600.0)
    his_times = np.arange(0.0, end_s + 1.0, 600.0)
    faces = np.array([501000.0, 501100.0])
    level = np.zeros((map_times.size, 2))
    map_path = write_dflowfm_map(
        folder / f"map_{end_s:g}.nc",
        times_s=map_times,
        face_x=faces,
        face_y=faces,
        water_level=level,
        depth=level + 1.0,
        speed=level,
    )
    his_path = write_dflowfm_his(
        folder / f"his_{end_s:g}.nc",
        times_s=his_times,
        names=("mouth",),
        water_level=np.zeros((his_times.size, 1)),
    )
    return map_path, his_path


@pytest.fixture
def model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A model directory with the leftovers of an earlier run, and full results."""
    directory = tmp_path / "model"
    directory.mkdir()
    (directory / "toy.mdu").write_text(MDU, encoding="utf-8")
    (directory / "toy_net.nc").write_bytes(b"net")
    (directory / "DFM_OUTPUT_toy").mkdir()
    (directory / "DFM_OUTPUT_toy" / "old.txt").write_text("old", encoding="utf-8")
    (directory / "dflowfm.dia").write_text("** ERROR  : an old run\n", encoding="utf-8")
    map_path, his_path = _results(tmp_path, 86400.0)
    monkeypatch.setenv("FAKE_DFLOWFM_MAP", str(map_path))
    monkeypatch.setenv("FAKE_DFLOWFM_HIS", str(his_path))
    return directory


def _mode(run: Path, mode: str) -> Path:
    run.mkdir()
    (run / "mode.txt").write_text(mode, encoding="utf-8")
    return run


def test_a_run_elsewhere_copies_the_model_without_old_results_and_succeeds(
    tmp_path: Path, model: Path
) -> None:
    run = tmp_path / "run"

    info = run_model(fake_dflowfm(tmp_path), model, run, timeout_s=60, threads=2)

    threads, working, arguments = (run / "seen.txt").read_text().split("|")
    assert (threads, Path(working), arguments) == ("2", run, "--autostartstop toy.mdu")
    assert (info.kind, info.returncode, info.warnings) == ("exe", 0, 1)
    assert info.map_file == run / "DFM_OUTPUT_toy" / "toy_map.nc"
    assert info.his_file.is_file()
    assert (run / "toy_net.nc").read_bytes() == b"net"
    assert not (run / "DFM_OUTPUT_toy" / "old.txt").exists()


def test_a_non_zero_exit_fails_with_the_error_lines_of_the_diagnostics(
    tmp_path: Path, model: Path
) -> None:
    run = _mode(tmp_path / "run", "fail")

    with pytest.raises(EngineError) as caught:
        run_model(fake_dflowfm(tmp_path), model, run, timeout_s=60)

    error = caught.value
    assert error.details["reason"] == "engine_failed"
    assert error.details["returncode"] == 3
    assert error.details["dia_errors"] == [
        "** ERROR  : flow_modelinit: the net file has no 2D cells"
    ]
    assert "the net file has no 2D cells" in str(error)


def test_an_error_in_the_diagnostics_fails_the_run_although_it_exited_with_0(
    tmp_path: Path, model: Path
) -> None:
    run = _mode(tmp_path / "run", "dia_error")

    with pytest.raises(EngineError) as caught:
        run_model(fake_dflowfm(tmp_path), model, run, timeout_s=60)

    assert caught.value.details["reason"] == "engine_failed"
    assert caught.value.details["returncode"] == 0
    assert len(caught.value.details["dia_errors"]) == 1


def test_a_run_without_its_history_fails(tmp_path: Path, model: Path) -> None:
    run = _mode(tmp_path / "run", "no_his")

    with pytest.raises(EngineError) as caught:
        run_model(fake_dflowfm(tmp_path), model, run, timeout_s=60)

    assert caught.value.details["reason"] == "output_missing"
    assert caught.value.details["missing"] == ["toy_his.nc"]


def test_a_run_that_stopped_before_tstop_fails(
    tmp_path: Path, model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    map_path, his_path = _results(tmp_path, 43200.0)
    monkeypatch.setenv("FAKE_DFLOWFM_MAP", str(map_path))
    monkeypatch.setenv("FAKE_DFLOWFM_HIS", str(his_path))

    with pytest.raises(EngineError) as caught:
        run_model(fake_dflowfm(tmp_path), model, tmp_path / "run", timeout_s=60)

    assert caught.value.details["reason"] == "run_incomplete"
    assert caught.value.details["tstop_s"] == 86400.0
    assert caught.value.details["last_time_s"] == {
        "toy_map.nc": 43200.0,
        "toy_his.nc": 43200.0,
    }


def test_results_of_an_earlier_run_in_the_run_directory_are_refused(
    tmp_path: Path, model: Path
) -> None:
    with pytest.raises(ConflictError) as caught:
        run_model(fake_dflowfm(tmp_path), model, timeout_s=60)

    assert caught.value.details["reason"] == "previous_run"
    assert not (model / "seen.txt").exists()


def test_docker_runs_dflowfm_in_the_mounted_directory_as_the_caller(
    tmp_path: Path, model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = tmp_path / "docker.log"
    monkeypatch.setenv("FAKE_DOCKER_LOG", str(log))
    run = tmp_path / "run"

    with pytest.raises(EngineError) as caught:
        run_model(fake_docker(tmp_path), model, run, timeout_s=60, threads=2)

    words = log.read_text().split()
    assert words[:3] == ["run", "--rm", "--name"]
    assert words[3].startswith("hydraulik-dflowfm-")
    rest = words[4:]
    if sys.platform != "win32":
        assert rest[:2] == ["--user", f"{os.getuid()}:{os.getgid()}"]
        rest = rest[2:]
    assert rest == [
        "-v",
        f"{run}:/data",
        "-w",
        "/data",
        "-e",
        "OMP_NUM_THREADS=2",
        "hydraulik/dflowfm:dimrset_2027.01",
        "dflowfm",
        "--autostartstop",
        "toy.mdu",
    ]
    assert caught.value.details["reason"] == "output_missing"  # the fake ran nothing


def test_a_rootless_docker_keeps_the_root_of_the_container(
    tmp_path: Path, model: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = tmp_path / "docker.log"
    monkeypatch.setenv("FAKE_DOCKER_LOG", str(log))
    install = dataclasses.replace(fake_docker(tmp_path), rootless=True)

    with pytest.raises(EngineError):
        run_model(install, model, tmp_path / "run", timeout_s=60)

    words = log.read_text().split()
    assert "--user" not in words
    assert words[4:8] == ["-v", f"{tmp_path / 'run'}:/data", "-w", "/data"]


@pytest.mark.skipif(sys.platform == "win32", reason="the fake program sleeps")
def test_a_run_over_the_timeout_is_stopped(tmp_path: Path, model: Path) -> None:
    run = _mode(tmp_path / "run", "hang")
    started = time.monotonic()

    with pytest.raises(EngineError) as caught:
        run_model(fake_dflowfm(tmp_path), model, run, timeout_s=0.5)

    assert caught.value.details["reason"] == "engine_timeout"
    assert time.monotonic() - started < 30


def test_a_program_that_cannot_start_is_an_engine_error(
    tmp_path: Path, model: Path
) -> None:
    install = DflowfmInstall("exe", (str(tmp_path / "no-such-dflowfm"),))

    with pytest.raises(EngineError) as caught:
        run_model(install, model, tmp_path / "run", timeout_s=5)

    assert caught.value.details["reason"] == "engine_unavailable"
