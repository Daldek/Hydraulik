"""Measuring the unit of ``qext`` in a SFINCS library (ADR-0005, erratum 1).

``qext``, the water that a coupled program gives a cell, is a rate of depth [m/s] up to
v2.4.1 and a flow [m3/s] since pull request 355, and the library does not say which.
The probe gives one cell of a small closed model a known ``qext`` and compares the water
that appears. SFINCS holds one model per process, so it runs in a process of its own
(``python -m hydraulik.coupling.probe LIBRARY`` in a temporary directory), as the
coupling does.
"""

from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Literal

import numpy as np

from hydraulik.engines.sfincs.bmi import SfincsBmi
from hydraulik.engines.sfincs.model import ModelInputs, RegularGrid, write_model
from hydraulik.exceptions import EngineError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = ["TIER_B", "measure_qext_unit", "unit_of_gain"]

QextUnit = Literal["m3s", "ms"]

_RESULT: Final = "probe.json"
_CELL_M: Final = 10.0
_CELLS: Final = 3
_QEXT: Final = 0.001
_LASTS_S: Final = 60.0


def unit_of_gain(gained_m3: float, lasted_s: float) -> QextUnit | None:
    """Return the unit in which a library took the probe's ``qext``.

    Parameters
    ----------
    gained_m3 : float
        The water that the model gained [m3].
    lasted_s : float
        The time it took [s].

    Returns
    -------
    {"m3s", "ms"} or None
        ``None`` when the water is that of neither unit within 10 %.
    """
    as_flow = _QEXT * lasted_s
    candidates: tuple[tuple[QextUnit, float], ...] = (
        ("m3s", as_flow),
        ("ms", as_flow * _CELL_M * _CELL_M),
    )
    for unit, expected in candidates:
        if abs(gained_m3 - expected) <= 0.1 * expected:
            return unit
    return None


def measure_qext_unit(library: str | Path, *, timeout_s: float = 60.0) -> QextUnit:
    """Return the unit of ``qext`` in a SFINCS library, measured.

    Parameters
    ----------
    library : str or Path
        ``libsfincs``.
    timeout_s : float, optional
        Seconds the probe may take; it needs about one.

    Returns
    -------
    {"m3s", "ms"}
        m3/s per cell, or m/s of depth.

    Raises
    ------
    EngineError
        If the library cannot be used (reason ``qext_probe_failed``) or takes ``qext``
        in neither unit (``qext_unit_unknown``).
    """
    shape = (_CELLS, _CELLS)
    with tempfile.TemporaryDirectory(prefix="hydraulik-probe-") as name:
        folder = Path(name)
        write_model(
            folder,
            ModelInputs(
                grid=RegularGrid(0.0, 0.0, _CELL_M, _CELLS, _CELLS, 2180),
                elevation_m=np.zeros(shape),
                active=np.ones(shape, dtype=bool),
                tref=datetime(2000, 1, 1, tzinfo=UTC),
                tstop_s=2.0 * _LASTS_S,
                dtmax_s=5.0,
                dtout_s=2.0 * _LASTS_S,
            ),
        )
        command = [sys.executable, "-m", "hydraulik.coupling.probe", str(library)]
        try:
            done = subprocess.run(  # noqa: S603 - our own module
                command,
                cwd=folder,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout_s,
                check=False,
            )
            body = json.loads((folder / _RESULT).read_text(encoding="utf-8"))
        except subprocess.TimeoutExpired:
            raise _failed(library, f"no answer in {timeout_s:g} s", "") from None
        except (OSError, ValueError):
            log = done.stdout.decode("utf-8", errors="replace")[-2000:]
            raise _failed(library, f"it ended with code {done.returncode}", log) from (
                None
            )
    unit = unit_of_gain(float(body["gained_m3"]), float(body["lasted_s"]))
    if unit is None:
        raise EngineError(
            f"the SFINCS library {library} takes qext neither in m/s nor in m3/s: "
            f"{_QEXT:g} gave {body['gained_m3']:g} m3 in {body['lasted_s']:g} s",
            details={"library": str(library), **body},
            hint="Build SFINCS v2.4.1 or newer with the recipe of `engines list`.",
            reason="qext_unit_unknown",
        )
    return unit


def _failed(library: str | Path, why: str, log: str) -> EngineError:
    return EngineError(
        f"the SFINCS library {library} could not be tried: {why}",
        details={"library": str(library), "log_tail": log},
        hint="Read details.log_tail; build the library with --enable-shared on this "
        "machine.",
        reason="qext_probe_failed",
    )


def main(library: str) -> None:
    """Run the probe in the working directory and leave its two numbers in a file."""
    bmi = SfincsBmi(library)
    bmi.initialize()
    zs = bmi.array("zs", ctypes.c_double)
    bmi.set_logical("qext", True)
    qext = bmi.array("qext", ctypes.c_float)
    qext[:] = 0.0
    qext[zs.size // 2] = _QEXT
    started, before = bmi.current_time(), float(zs.sum())
    bmi.update_until(_LASTS_S)
    body = {
        "gained_m3": (float(zs.sum()) - before) * _CELL_M * _CELL_M,
        "lasted_s": bmi.current_time() - started,
    }
    bmi.finalize()
    Path(_RESULT).write_text(json.dumps(body), encoding="utf-8")


TIER_B: Final = (
    TierBSpec(
        name="qext_unit_probe",
        function="hydraulik.coupling.probe.unit_of_gain",
        definition="The unit of qext in a SFINCS library: a closed level model of 9 "
        "cells of 100 m2 gets qext = 0.001 in one cell for 60 s; a gain of 0.001 m3/s "
        "times the time is m3s, 100 times as much is ms.",
        convention="Within 10 percent, for the float32 of qext and the time step; any "
        "other gain is refused.",
        source=Source(
            citation="Hydraulik ADR-0005: the coupler",
            locator="docs/decisions/0005-coupler.md, erratum 1",
        ),
    ),
)
"""How the unit of the external source is found (CMP-2.2)."""


if __name__ == "__main__":
    main(sys.argv[1])
