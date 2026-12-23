"""The command that installs an extra of Hydraulik, exact to a tag or a commit."""

from __future__ import annotations

import json
import re
from importlib.metadata import distribution
from typing import Final

from hydraulik import __version__

__all__ = ["install_command"]

_REPOSITORY: Final = "https://github.com/Daldek/Hydraulik"
_RELEASE: Final = re.compile(r"\d+\.\d+\.\d+")


def _reference() -> str | None:
    """Return the tag of a release, else the commit installed; None in a checkout.

    The commit is the one the installer recorded for the package (PEP 610).
    """
    if _RELEASE.fullmatch(__version__):
        return f"v{__version__}"
    origin = json.loads(distribution("hydraulik").read_text("direct_url.json") or "{}")
    commit: str | None = origin.get("vcs_info", {}).get("commit_id")
    return commit


def install_command(*extras: str) -> str:
    """Return the command that adds ``extras`` to the version that runs (REL-5.1)."""
    reference = _reference()
    if reference is None:
        return "uv sync --all-extras"
    return f"uv add 'hydraulik[{','.join(extras)}] @ git+{_REPOSITORY}@{reference}'"
