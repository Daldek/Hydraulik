"""Shared fixtures: an environment that does not depend on the machine."""

import contextlib
import os
import sys
from pathlib import Path

import pytest

from hydraulik.nogat_formulas import register_profiles

if sys.platform == "darwin":
    # meshkernel (extra dflowfm) loads Homebrew's libomp; swmm-toolkit (extra swmm)
    # ships an older libomp of its own. When swmm-toolkit's is loaded first, the
    # first MeshKernel of the process ends in a segmentation fault; the other way
    # round both work. Test modules import pyswmm at collection, so meshkernel goes
    # first here (docs/USAGE.md, "Installation and engines").
    with contextlib.suppress(ImportError, OSError):
        from meshkernel import MeshKernel

        MeshKernel()

# The Hypothesis profiles of Nogat CMP-6.9: `gate` (50 derandomized examples) unless
# HYPOTHESIS_PROFILE names `ci` (1,000) or `nightly` (20,000).
register_profiles()


@pytest.fixture(autouse=True)
def clean_environment(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Remove every Hydraulik and Nogat variable and use an empty settings file.

    Tests then see the defaults whatever the developer has exported, and the
    settings file of the user is never read (DEV-18.1).
    """
    for name in list(os.environ):
        if name.startswith(("HYDRAULIK_", "NOGAT_")):
            monkeypatch.delenv(name)
    empty = Path(tmp_path_factory.mktemp("settings")) / "nogat.toml"
    empty.write_text("", encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(empty))
