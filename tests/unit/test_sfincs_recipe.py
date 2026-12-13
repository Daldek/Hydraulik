"""The recipe that builds SFINCS from its source runs nothing until the user asks."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hydraulik.engines.detect import sfincs_recipe_dir

BASH = shutil.which("bash")
needs_bash = pytest.mark.skipif(
    BASH is None or sys.platform == "win32", reason="the recipe is a bash script"
)
_TOOLS = (
    "git",
    "curl",
    "tar",
    "make",
    "gcc",
    "gfortran",
    "autoreconf",
    "pkg-config",
    "nc-config",
)
"""Programs a build runs; in these tests each one records its call and fails."""
_COMMIT = "850d3535123ef46a10bd48c8021b58b91e0b3daa"
"""The commit of the tag v2.4.1 of github.com/Deltares/SFINCS."""


def _recorders(folder: Path) -> Path:
    """Write the ``_TOOLS`` that record each call and fail; return their log."""
    folder.mkdir()
    calls = folder / "calls.txt"
    for name in _TOOLS:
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
        [str(BASH), str(sfincs_recipe_dir() / "build-sfincs.sh"), *args],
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
        [str(BASH), "-n", str(sfincs_recipe_dir() / "build-sfincs.sh")],
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 0, done.stderr


@needs_bash
def test_check_prints_the_plan_and_executes_nothing(tmp_path: Path) -> None:
    recipe = sorted(sfincs_recipe_dir().iterdir())

    done, calls = _run(tmp_path, "--prefix", "opt/sfincs", "--check")

    assert done.returncode == 0, done.stderr
    prefix = tmp_path / "opt" / "sfincs"
    for line in (
        "SFINCS source  : https://github.com/Deltares/SFINCS.git, tag v2.4.1",
        f"Commit         : {_COMMIT}",
        f"Install prefix : {prefix}",
        f"Build log      : {tmp_path}/sfincs-build-v2.4.1.log",
        f"./configure --prefix={prefix} --disable-openacc --enable-shared",
        f"export HYDRAULIK_SFINCS_EXE={prefix}/bin/sfincs",
        "export HYDRAULIK_SFINCS_QEXT_UNIT=ms",
    ):
        assert line in done.stdout
    assert not calls.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fakes"]
    assert sorted(sfincs_recipe_dir().iterdir()) == recipe


@needs_bash
def test_a_tag_the_recipe_does_not_know_is_resolved_when_it_builds(
    tmp_path: Path,
) -> None:
    done, calls = _run(tmp_path, "--prefix", "/opt/sfincs", "--tag", "v9.9", "--check")

    assert done.returncode == 0, done.stderr
    assert "Commit         : <to be resolved>" in done.stdout
    assert "git ls-remote --tags https://github.com/Deltares/SFINCS.git" in done.stdout
    assert _COMMIT not in done.stdout
    assert not calls.exists()


@needs_bash
def test_help_describes_the_options(tmp_path: Path) -> None:
    done, calls = _run(tmp_path, "--help")

    assert done.returncode == 0, done.stderr
    for option in ("--prefix", "--tag", "--jobs", "--check"):
        assert option in done.stdout
    assert not calls.exists()


@needs_bash
def test_a_build_without_a_prefix_is_refused(tmp_path: Path) -> None:
    done, calls = _run(tmp_path)

    assert done.returncode == 1
    assert "--prefix is required" in done.stderr
    assert not calls.exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fakes"]


@needs_bash
def test_a_build_started_in_the_recipe_directory_is_refused(tmp_path: Path) -> None:
    recipe = sorted(sfincs_recipe_dir().iterdir())

    done, calls = _run(
        tmp_path, "--prefix", str(tmp_path / "opt"), cwd=sfincs_recipe_dir()
    )

    assert done.returncode == 1
    assert "run this script from another directory" in done.stderr
    assert not calls.exists()
    assert sorted(sfincs_recipe_dir().iterdir()) == recipe
    assert not (tmp_path / "opt").exists()
