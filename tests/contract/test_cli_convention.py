"""The program keeps the convention of the command line (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``scripts/nogat_cli.py`` (a byte-for-byte
copy, DEV-15.6), which runs the program as a user does.
"""

import importlib.util
import sys
from types import ModuleType
from typing import Any

import pytest

from hydraulik.catalog.dispatch import run_command, validate_command
from hydraulik.exceptions import InvalidInputError

from . import _nogat


def _reference() -> ModuleType:
    """Import the copy of Nogat's ``nogat_cli.py``."""
    spec = importlib.util.spec_from_file_location(
        "nogat_cli", _nogat.ROOT / "scripts" / "nogat_cli.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up
    spec.loader.exec_module(module)
    return module


CLI: Any = _reference()
RAIN = ("rainfall", "build", "--hyetograph-type", "block", "--duration-min", "60")
PROGRAM = CLI.Program(
    tool="hydraulik",
    argv=(sys.executable, "-m", "hydraulik"),
    call=("commands", "schema", "--command", "config show"),
    single=("--command", "config show"),
    missing_file=("swmm", "run", "--inp-file", "none.inp", "--output-dir", "out"),
    write=(*RAIN, "--total-mm", "40", "--output", "rain.csv"),
    box=("terrain", "download", "--bbox", "1,2,3,4", "--output-dir", "out"),
)


@pytest.mark.parametrize("check", CLI.CHECKS)
def test_the_program_keeps_the_convention(check: str) -> None:
    assert CLI.problems(PROGRAM, check) == []


GONE = {
    "model build": ("dem", "rain", "manning_raster", "stop"),
    "model run": ("model",),
    "model couple": ("network", "inp", "inflow"),
    "results read": ("run",),
    "boundary read": ("boundary",),
}


@pytest.mark.parametrize("command", GONE)
def test_the_names_before_the_convention_are_gone(command: str) -> None:
    for name in GONE[command]:
        with pytest.raises(InvalidInputError) as caught:
            validate_command(command, **{name: "a"})
        assert caught.value.details["reason"] == "unknown_option", name


def test_the_old_name_of_a_command_is_gone() -> None:
    with pytest.raises(InvalidInputError) as caught:
        run_command("engines check")

    assert caught.value.details["reason"] == "unknown_command"
