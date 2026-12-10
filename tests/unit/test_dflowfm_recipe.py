"""The recipe that builds the D-Flow FM image: it runs nothing until the user asks."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hydraulik.engines.detect import (
    DFLOWFM_COMMIT,
    DFLOWFM_RELEASE,
    dflowfm_recipe_dir,
)
from hydraulik.settings import DEFAULT_DFLOWFM_IMAGE

BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(
    BASH is None or sys.platform == "win32", reason="the recipe is a bash script"
)


def _recorders(folder: Path) -> Path:
    """Write ``docker`` and ``git`` that record each call and fail; return the log."""
    folder.mkdir()
    calls = folder / "calls.txt"
    for name in ("docker", "git"):
        program = folder / name
        program.write_text(
            f'#!/bin/sh\necho "{name} $*" >> "{calls}"\nexit 1\n', encoding="utf-8"
        )
        program.chmod(0o755)
    return calls


def _run(
    tmp_path: Path, *args: str, cwd: Path | None = None
) -> tuple[subprocess.CompletedProcess[str], Path]:
    calls = _recorders(tmp_path / "fakes")
    environ = {
        **os.environ,
        "PATH": f"{tmp_path / 'fakes'}{os.pathsep}{os.environ['PATH']}",
    }
    done = subprocess.run(
        [str(BASH), str(dflowfm_recipe_dir() / "build-dflowfm.sh"), *args],
        cwd=cwd or tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return done, calls


@needs_bash
def test_the_script_is_valid_bash() -> None:
    done = subprocess.run(
        [str(BASH), "-n", str(dflowfm_recipe_dir() / "build-dflowfm.sh")],
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 0, done.stderr


@needs_bash
def test_check_prints_the_plan_and_executes_nothing(tmp_path: Path) -> None:
    recipe = sorted(dflowfm_recipe_dir().iterdir())

    done, calls = _run(tmp_path, "--check")

    assert done.returncode == 0, done.stderr
    for pinned in (DFLOWFM_RELEASE, DFLOWFM_COMMIT, DEFAULT_DFLOWFM_IMAGE):
        assert pinned in done.stdout
    assert f"Build log      : {tmp_path}/dflowfm-build-{DFLOWFM_RELEASE}.log" in (
        done.stdout
    )
    assert not calls.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fakes"]
    assert sorted(dflowfm_recipe_dir().iterdir()) == recipe


@needs_bash
def test_help_describes_the_options(tmp_path: Path) -> None:
    done, calls = _run(tmp_path, "--help")

    assert done.returncode == 0, done.stderr
    for option in ("--tag", "--image", "--jobs", "--check"):
        assert option in done.stdout
    assert not calls.exists()


@needs_bash
def test_a_build_started_in_the_recipe_directory_is_refused(tmp_path: Path) -> None:
    done, calls = _run(tmp_path, cwd=dflowfm_recipe_dir())

    assert done.returncode == 1
    assert "run this script from another directory" in done.stderr
    assert not calls.exists()


def test_the_script_and_the_dockerfile_pin_the_release_of_the_detection() -> None:
    script = (dflowfm_recipe_dir() / "build-dflowfm.sh").read_text(encoding="utf-8")
    dockerfile = (dflowfm_recipe_dir() / "Dockerfile").read_text(encoding="utf-8")

    default = re.search(r'^readonly DEFAULT_TAG="([^"]+)"$', script, re.MULTILINE)
    assert default is not None and default[1] == DFLOWFM_RELEASE
    assert f"{DFLOWFM_RELEASE}) echo {DFLOWFM_COMMIT} ;;" in script
    assert f"ARG DELFT3D_TAG={DFLOWFM_RELEASE}\n" in dockerfile
    assert f"ARG DELFT3D_COMMIT={DFLOWFM_COMMIT}\n" in dockerfile
