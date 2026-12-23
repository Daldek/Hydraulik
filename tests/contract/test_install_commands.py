"""Install commands are exact: the Git address with a release tag or a commit.

No project of the ecosystem is on PyPI under its own name (Nogat REL-5.1), so a command
or a requirement with a bare name does not install it, and one without a tag or a commit
installs a different program from day to day. These tests read every install command of
the messages, the catalog, the agent guides, the metadata and the documents; the
CHANGELOG and the decision records keep what they said when they were written.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest

from hydraulik import _install

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = (
    "archiwista|goniec|hydraulik|hydrograf|hydrolog|kartograf|koga|latarnik|meteorolog"
    "|nogat|obserwator|oceanolog|retman|statystyk|szkarpawa|tuga"
)
HISTORY = ("docs/decisions/", "docs/DECISIONS.md", "docs/CHANGELOG.md")
SUFFIXES = {".html", ".js", ".json", ".md", ".mjs", ".py", ".sh", ".toml", ".txt"}

# A command, its options (`--python 3.12`), then a project without ` @ <address>`.
_BARE = re.compile(
    r"(?:pip3? install|uv add|uv tool install|uvx|pipx (?:install|run)|--from|--with)"
    r"(?:\s+--?[a-z][\w-]*(?:[ =]\d[\d.]*)?)*"
    rf"[\s\"'`,\\]+(?:{PROJECTS})(?:\[[^\]]*\])?(?![\w.\[-])(?!\s*@)"
)
# The repository of a project without a tag, a commit or a placeholder for one.
_LOOSE = re.compile(
    r"git\+https://github\.com/Daldek/\w+(?:\.git)?(?![\w.])"
    r"(?!@(?:v\d+\.\d+\.\d+|[0-9a-f]{40}|v?[<{]))"
)
# Two literals of Python that make one text.
_JOINED = re.compile(r"[\"']\s*\n\s*f?[\"']")


def problems(text: str) -> list[str]:
    """Return the install commands of ``text`` that do not name one exact version."""
    text = _JOINED.sub("", text)
    return [
        text[match.start() : match.end() + 40].split("\n")[0]
        for pattern in (_BARE, _LOOSE)
        for match in pattern.finditer(text)
    ]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _files() -> list[Path]:
    found = [path for path in ROOT.iterdir() if path.suffix in {".md", ".txt"}]
    for folder in ("src", "docs", "interface"):
        found += (ROOT / folder).rglob("*")
    return sorted(
        path
        for path in found
        if path.suffix in SUFFIXES
        and path.is_file()
        and not path.relative_to(ROOT).as_posix().startswith(HISTORY)
    )


@pytest.mark.parametrize(
    "text",
    [
        'pip install "hydraulik[all]"',
        "uv add 'hydraulik'",
        "uv tool install --python 3.12 hydraulik",
        '["--from", "hydraulik[mcp]", "hydraulik"]',
        'hint = (\n    "uv add "\n    "hydraulik"\n)',
        "uv tool install git+https://github.com/Daldek/Hydraulik",
        'pip install "hydraulik @ git+https://github.com/Daldek/Hydraulik.git@develop"',
    ],
)
def test_the_check_finds_an_inexact_command(text: str) -> None:
    assert problems(text) != []


def test_every_install_command_is_exact() -> None:
    files = _files()
    found = {path.relative_to(ROOT).as_posix(): problems(_text(path)) for path in files}

    assert {"README.md", "AGENTS.md", "llms.txt"} <= found.keys()
    assert {name: commands for name, commands in found.items() if commands} == {}


def test_the_metadata_names_other_projects_by_address() -> None:
    project = tomllib.loads(_text(ROOT / "pyproject.toml"))["project"]
    extras = project.get("optional-dependencies", {}).values()
    named = [
        requirement
        for requirement in [*project["dependencies"], *(r for e in extras for r in e)]
        if re.match(rf"(?!hydraulik\b)(?:{PROJECTS})\b", requirement)
    ]

    assert [r for r in named if " @ git+" not in r or problems(r)] == []


COMMAND = "uv add 'hydraulik[model,swmm] @ git+https://github.com/Daldek/Hydraulik"
END = "'"
CHECKOUT = "uv sync --all-extras"
COMMIT = "0123456789abcdef0123456789abcdef01234567"


class _Distribution:
    """An installed distribution with the record of its origin (PEP 610)."""

    def __init__(self, record: str | None) -> None:
        self.record = record

    def read_text(self, name: str) -> str | None:
        assert name == "direct_url.json"
        return self.record


@pytest.mark.parametrize(
    ("version", "record", "command"),
    [
        ("0.3.0", None, f"{COMMAND}@v0.3.0{END}"),
        (
            "0.3.0.dev0",
            json.dumps({"vcs_info": {"vcs": "git", "commit_id": COMMIT}}),
            f"{COMMAND}@{COMMIT}{END}",
        ),
        ("0.3.0.dev0", json.dumps({"dir_info": {"editable": True}}), CHECKOUT),
        ("0.3.0.dev0", None, CHECKOUT),
    ],
    ids=["release", "commit", "checkout", "no record"],
)
def test_the_command_names_what_is_installed(
    monkeypatch: pytest.MonkeyPatch, version: str, record: str | None, command: str
) -> None:
    monkeypatch.setattr(_install, "__version__", version)
    monkeypatch.setattr(_install, "distribution", lambda name: _Distribution(record))

    assert _install.install_command("model", "swmm") == command
    assert problems(command) == []
