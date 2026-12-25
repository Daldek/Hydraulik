"""The program keeps the convention of the command line (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``scripts/nogat_cli.py`` (a byte-for-byte
copy, DEV-15.6), which runs the program as a user does.
"""

import importlib.util
import json
import sys
from types import ModuleType
from typing import Any

import pytest

from hydraulik.catalog.commands import COMMANDS
from hydraulik.catalog.dispatch import run_command, validate_command
from hydraulik.catalog.spec import flag_of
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
    old_names=(
        CLI.OldName(("engines", "check"), "engines check", "engines list"),
        CLI.OldName(
            ("swmm", "run", "--inp", "net.inp", "--output-dir", "out", "--check"),
            "--inp",
            "--inp-file",
        ),
    ),
    files={
        "net.inp": "[OPTIONS]\nFLOW_UNITS CMS\n",
    },
)


@pytest.mark.parametrize("check", CLI.CHECKS)
def test_the_program_keeps_the_convention(check: str) -> None:
    assert CLI.problems(PROGRAM, check) == []


OLD_OPTIONS = [
    (command, option, old)
    for command in COMMANDS
    for option in command.options
    for old in option.old_names
]


@pytest.mark.parametrize(
    ("command", "option", "old"),
    OLD_OPTIONS,
    ids=[f"{c.name} {flag_of(old)}" for c, _, old in OLD_OPTIONS],
)
def test_an_old_name_stands_beside_no_option_and_is_taken_as_the_new_one(
    command: Any, option: Any, old: str
) -> None:
    assert command.option(old) is None
    value = {"array": ["a"], "number": 1.0}.get(option.type, "a")

    with pytest.raises(InvalidInputError) as twice:
        validate_command(command.name, **{old: value, option.name: value})

    assert twice.value.details == {"option": option.name, "reason": "repeated_option"}


def test_a_document_of_a_call_with_old_names_says_so() -> None:
    document = run_command("engines check")

    (notice,) = document.notices
    assert notice == {
        "level": "warning",
        "code": "deprecated",
        "message": (
            "'engines check' is deprecated: use 'engines list'; version 0.3.0 "
            "removes it."
        ),
    }
    assert json.loads(document.to_json())["schema"] == "hydraulik-engines/1"
