"""The toy bay and its slanted variant with an island on the real D-Flow FM (``live``).

D-Flow FM is found as ``hydraulik engines check`` finds it: ``dflowfm.exe``
(``HYDRAULIK_DFLOWFM_EXE``), ``dflowfm`` on ``PATH`` or the image of ``dflowfm.image``
(``HYDRAULIK_DFLOWFM_IMAGE``) in the local Docker; the test skips itself when there is
none. The environment is read when the module is imported, because the test fixtures
clear it for every test. Run it with ``pytest -m live``.
"""

import os
import re
from pathlib import Path

import numpy as np
import pytest

from hydraulik.boundary.model import utc_seconds
from hydraulik.engines.detect import detect_dflowfm
from hydraulik.engines.dflowfm import (
    RefinementZone,
    read_results,
    run_model,
    write_model,
)
from hydraulik.settings import load_settings
from hydraulik.testing import TOY_START

from ..dflowfm_fakes import (
    RIVER_CHANNEL,
    TOY_STATIONS,
    slanted_bay_inputs,
    toy_inputs,
)

ENVIRONMENT = dict(os.environ)

pytestmark = pytest.mark.live


def test_the_toy_bay_runs_on_d_flow_fm_and_its_tide_reaches_the_bay(
    tmp_path: Path,
) -> None:
    settings = load_settings(environ=ENVIRONMENT)
    status, install = detect_dflowfm(settings)
    if install is None:
        pytest.skip(f"no D-Flow FM: {status.detail}")
    written = write_model(tmp_path / "model", toy_inputs())

    info = run_model(
        install,
        tmp_path / "model",
        tmp_path / "run",
        timeout_s=float(settings.value("dflowfm.timeout_s")),
        threads=settings.value("dflowfm.threads"),
    )
    results = read_results(tmp_path / "run")

    assert info.returncode == 0
    assert results.end_s == pytest.approx(written.stop_s, abs=1.0)
    assert results.epsg == 2180
    assert [s.name for s in results.stations] == [name for *_, name in TOY_STATIONS]
    # The sea gauges give 0.2 +- 0.5 m; without the open boundary the bay would only
    # fill from the river and never fall below its initial level of 0 m.
    bay = results.stations[1].water_level_m
    assert np.nanmin(bay) < -0.1
    assert np.nanmax(bay) > 0.4
    assert np.nanmax(results.max_water_level_m) < 3.0


def test_an_island_and_a_refined_channel_run_and_the_slanted_sea_line_opens(
    tmp_path: Path,
) -> None:
    settings = load_settings(environ=ENVIRONMENT)
    status, install = detect_dflowfm(settings)
    if install is None:
        pytest.skip(f"no D-Flow FM: {status.detail}")
    start = utc_seconds(TOY_START)
    written = write_model(
        tmp_path / "model",
        slanted_bay_inputs(
            refinement_zones=(RefinementZone(RIVER_CHANNEL, 25.0),),
            start_s=start,
            stop_s=start + 6 * 3600.0,
        ),
    )

    info = run_model(
        install,
        tmp_path / "model",
        tmp_path / "run",
        timeout_s=float(settings.value("dflowfm.timeout_s")),
        threads=settings.value("dflowfm.threads"),
    )
    results = read_results(tmp_path / "run")

    dia = (tmp_path / "run" / "DFM_OUTPUT_toy" / "toy.dia").read_text(errors="replace")
    opened = re.search(r"boundary: 'sea\.pli' opened (\d+) cells", dia)
    assert info.returncode == 0
    assert written.mesh.refinement == "zones"
    assert opened is not None
    assert int(opened.group(1)) >= 0.9 * written.boundary_edges["sea"]
    # The tide of 0.2 +- 0.5 m enters through the slanted line and reaches the bay.
    assert np.nanmax(results.stations[1].water_level_m) > 0.4
