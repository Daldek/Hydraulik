"""The probe of the unit of ``qext``, without the real library."""

import ctypes
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydraulik.coupling import probe
from hydraulik.exceptions import EngineError


class Library:
    """SFINCS's bookkeeping of ``qext`` in one of its two units, 100 m2 a cell."""

    per_m2 = 1.0

    def __init__(self, library: str) -> None:
        self.zs = np.zeros(9)
        self.qext = np.ones(9, dtype=np.float32)
        self.time = 0.0
        self.on = False

    def initialize(self) -> None: ...

    def finalize(self) -> None: ...

    def set_logical(self, name: str, value: bool) -> None:
        self.on = value and name == "qext"

    def current_time(self) -> float:
        return self.time

    def update_until(self, time_s: float) -> None:
        lasts = time_s + 3.0 - self.time  # it may overshoot
        self.zs += self.on * self.qext * lasts / self.per_m2
        self.time += lasts

    def array(self, name: str, ctype: Any) -> Any:
        assert ctype in (ctypes.c_double, ctypes.c_float)
        return {"zs": self.zs, "qext": self.qext}[name]


@pytest.mark.parametrize(("per_m2", "unit"), [(1.0, "ms"), (100.0, "m3s"), (7.0, None)])
def test_the_unit_is_told_by_the_water_that_appears(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, per_m2: float, unit: str | None
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(probe, "SfincsBmi", Library)
    monkeypatch.setattr(Library, "per_m2", per_m2)

    probe.main("libsfincs.so")

    body = json.loads((tmp_path / "probe.json").read_text(encoding="utf-8"))
    assert body["lasted_s"] == 63.0
    assert probe.unit_of_gain(**body) == unit


def test_a_library_that_cannot_be_loaded_is_an_engine_error_with_its_log(
    tmp_path: Path,
) -> None:
    with pytest.raises(EngineError) as caught:
        probe.measure_qext_unit(tmp_path / "no-such-libsfincs.so")

    assert caught.value.details["reason"] == "qext_probe_failed"
    assert "cannot be loaded" in caught.value.details["log_tail"]
