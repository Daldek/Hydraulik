"""Generate ``interface/``, the snapshot of Hydraulik's public interfaces (AGI-4.5).

Nogat's conformance checker reads the committed snapshot at a candidate's commits
(AGI-4.7). This script reads every member from Hydraulik itself, in this process,
with Nogat's reference module ``scripts/nogat_interface.py`` (a byte-for-byte copy,
DEV-15.6):

* ``catalog.json``: every command of ``hydraulik commands schema --command``,
  unchanged;
* ``cli.json``: the tree of ``hydraulik`` (``hydraulik.cli.parser.build_parser``);
* ``library.json``: the signatures of ``hydraulik.__all__``;
* ``config.json``: ``hydraulik config show --json`` at its defaults, the default
  ``data_dir`` written ``<data_dir>``;
* ``errors.json``: the codes of the error registry with their exit and HTTP codes;
* ``calls.json``: the calls of Kartograf's and Hydrolog's programs that Hydraulik
  makes or reads the results of (:func:`calls`).

``mcp.json``, ``openapi.json`` and ``routes.json`` are absent: Hydraulik has no MCP
server and no HTTP server. While the members are read no ``HYDRAULIK_*`` or
``NOGAT_*`` variable is set and ``NOGAT_CONFIG`` names an empty file, so the snapshot
is the same on every machine; the environment is restored afterwards.

Usage::

    uv run scripts/generate_interface.py            # write interface/
    uv run scripts/generate_interface.py --check    # fail when interface/ is stale
"""

import argparse
import contextlib
import filecmp
import importlib.util
import io
import os
import sys
import tempfile
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DIRECTORY = ROOT / "interface"
COMMAND = "uv run scripts/generate_interface.py"
ABSENT = {
    "mcp.json": "Hydraulik has no MCP server",
    "openapi.json": "Hydraulik has no HTTP server",
    "routes.json": "Hydraulik has no HTTP server",
}
# The commands of Hydrolog whose results Hydraulik reads (``rainfall build
# --hyetograph-file``, ``boundary build --hydrograph-file``, ``model couple``), with the
# options that make the file it reads.
HYDROLOG_CALLS = (
    "hydrolog precip hyetograph --json",
    "hydrolog route network --output-dir",
)


def _reference() -> ModuleType:
    """Import the copy of Nogat's ``nogat_interface.py`` beside this script."""
    spec = importlib.util.spec_from_file_location(
        "nogat_interface", Path(__file__).with_name("nogat_interface.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def _isolated() -> Iterator[None]:
    """Hide the settings of the environment and the configuration file."""
    saved = dict(os.environ)
    with tempfile.TemporaryDirectory(prefix="hydraulik-interface-") as empty:
        for name in [n for n in os.environ if n.startswith(("HYDRAULIK_", "NOGAT_"))]:
            del os.environ[name]
        path = Path(empty) / "nogat.toml"
        path.write_text("", encoding="utf-8")
        os.environ["NOGAT_CONFIG"] = str(path)
        try:
            yield
        finally:
            os.environ.clear()
            os.environ.update(saved)


def _run(argv: list[str]) -> str:
    """Run ``hydraulik <argv[1:]>`` in this process; return its stdout."""
    from hydraulik.cli import main

    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        status = main(argv[1:])
    if status != 0:
        raise RuntimeError(f"{' '.join(argv)} ended with {status}: {stderr.getvalue()}")
    return stdout.getvalue()


def _flag(name: str) -> str:
    """Return the command-line flag of an option name (AGI-3.1)."""
    return "--" + name.replace("_", "-")


def calls() -> Mapping[str, Any]:
    """Return the calls of Kartograf's and Hydrolog's programs Hydraulik depends on.

    ``terrain download`` runs ``kartograf <command>`` of each product of
    :data:`hydraulik.data.kartograf.RECIPES` with the options the recipe fixes, the
    area (``--bbox`` with ``--crs``, or ``--bbox-crs`` where the schema of an older
    Kartograf has no ``crs``, or ``--geometry`` with ``--layer``),
    ``--output-dir``, ``--force``, ``--check`` and ``--json``, after reading the
    command's schema with ``kartograf commands schema --command``, and looks for each
    file in Kartograf's store first. Hydrolog is not
    run: Hydraulik reads the results of the commands of :data:`HYDROLOG_CALLS`, which
    its catalog names.
    """
    from hydraulik.data.kartograf import RECIPES

    commands = []
    for recipe in RECIPES.values():
        fixed = [_flag(name) for name in recipe.options]
        run = ["--output-dir", "--force", "--check", "--json"]
        for area in (["--bbox", "--crs"], ["--geometry", "--layer"]):
            line = ["kartograf", recipe.command, *fixed, *area, *run]
            commands.append({"producer": "kartograf", "line": " ".join(line)})
        schema = f"kartograf commands schema --command '{recipe.command}' --json"
        commands.append({"producer": "kartograf", "line": schema})
    # Kartograf's `store list` where it has it; the flags are the same.
    listing = "kartograf store entries --segment --units --limit --json"
    commands.append({"producer": "kartograf", "line": listing})
    commands += [{"producer": "hydrolog", "line": line} for line in HYDROLOG_CALLS]
    return {"commands": commands, "rest": []}


def _cli(reference: ModuleType) -> dict[str, Any]:
    """Read the tree of ``hydraulik``."""
    from hydraulik.catalog.commands import COMMANDS
    from hydraulik.catalog.spec import REMOVED_IN
    from hydraulik.cli.parser import build_parser

    snapshot: dict[str, Any] = reference.read_cli(
        "hydraulik",
        argparse_programs={"hydraulik": build_parser()},
        old_commands={
            "hydraulik": {old: spec.name for spec in COMMANDS for old in spec.old_names}
        },
        removed_in=REMOVED_IN,
    )
    return snapshot


def _config(reference: ModuleType) -> dict[str, Any]:
    """Read ``config show --json`` at its defaults, ``data_dir`` as a placeholder.

    Hydraulik has no credential (``hydraulik.settings``).
    """
    import platformdirs

    snapshot: dict[str, Any] = reference.read_config(
        _run(["hydraulik", "config", "show", "--json"]),
        "hydraulik",
        placeholders={"<data_dir>": str(platformdirs.user_data_path("nogat"))},
    )
    return snapshot


def _errors() -> dict[str, Any]:
    """Return the registry's codes with their exit and HTTP codes."""
    from hydraulik._errors import CODES

    return {
        "schema": "hydraulik-errors/1",
        "errors": [
            {"code": c.code, "exit_code": c.exit_code, "http_status": c.http_status}
            for c in sorted(CODES, key=lambda c: c.code)
        ],
    }


def snapshot() -> tuple[dict[str, Any], dict[str, str]]:
    """Read the members of ``interface/`` and the reasons of the absent ones."""
    import hydraulik

    reference = _reference()
    readers: dict[str, Callable[[], Any]] = {
        "catalog.json": lambda: reference.read_catalog(
            ["hydraulik"], requires_command=True, run=_run
        ),
        "cli.json": lambda: _cli(reference),
        "library.json": lambda: reference.read_library(hydraulik, "hydraulik"),
        "config.json": lambda: _config(reference),
        "errors.json": _errors,
        "calls.json": lambda: reference.read_calls(calls, "hydraulik"),
    }
    with _isolated():
        members = {name: read() for name, read in readers.items()}
    return members, dict(ABSENT)


def write(directory: Path) -> None:
    """Write ``interface/`` into ``directory``."""
    members, absent = snapshot()
    _reference().write_interface(directory, members, absent=absent)


def stale(directory: Path = DIRECTORY) -> list[str]:
    """Return the files of ``directory`` that differ from a fresh snapshot."""
    with tempfile.TemporaryDirectory(prefix="hydraulik-interface-") as fresh:
        write(Path(fresh))
        expected = {p.name for p in Path(fresh).iterdir()}
        found = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
        return sorted(
            name
            for name in expected | found
            if name not in expected
            or name not in found
            or not filecmp.cmp(Path(fresh) / name, directory / name, shallow=False)
        )


def main() -> int:
    """Write or check ``interface/``; 1 when ``--check`` finds a stale file."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="fail when stale")
    args = parser.parse_args()
    if not args.check:
        write(DIRECTORY)
        return 0
    differing = stale()
    if differing:
        print(
            f"interface/ is stale: {', '.join(differing)}; run `{COMMAND}`",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
