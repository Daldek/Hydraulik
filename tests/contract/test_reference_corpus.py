"""The reference corpus guards each command's computation_version (Nogat CMP-2.9).

``tests/reference/<group>/<verb>.json`` holds, for each command, the options of its
cases and the canonical result or error each gave when it was recorded; the files a
case reads are in ``tests/reference/<group>/<verb>/``, which a temporary copy makes
the working directory of its run (``$CASE`` in the results). The cases reach the
branches of each command: its sources and shapes, its inputs, its plan (``--check``)
and its refusals. :func:`test_reference_corpus` runs them all with
``szkarpawa.testing.corpus`` (ECO-107) through :data:`tests.reference_tool.TOOL`, the
adapter of Hydraulik's catalog, and fails, naming the command, when a result changed
while the command's ``computation_version`` stayed: a value that is not a float
differs, or a float differs by more than 1e-12 times ``max(1, |a|, |b|)``. The
canonical form and the conditions every case runs under (the fake engines, the
recorded PMAXTP answer, the fixed clock and version) are described in
:mod:`tests.reference_tool`.

No corpus (:data:`EXCLUDED`): the framework's commands of Szkarpawa's default list,
which describe the catalog and the settings, and ``engines check``, which reports what
this machine has and computes nothing. The engine-bound runs of ``model run`` and
``model couple`` are in the live corpus, ``tests/reference_live/``
(``tests/integration/test_reference_corpus_live.py``).

The check runs on Linux only (:data:`RECORDING_PLATFORM`), where the corpus is recorded
(the priority platform, Nogat ECO-097): elsewhere the separators of the paths and the
bytes of written files, which other builds of GDAL, HDF5 and zlib change, differ
without any change of a computation.

The rule: a change of a canonical result raises the command's ``computation_version``
(``catalog/commands.py``) and records the command again in the same commit; only a
dependency update whose differences are all floats within 1e-12 (the failure prints
the largest) records again without a raise, in a commit that names the dependency and
the largest difference. Record with::

    uv run python -m tests.contract.test_reference_corpus ["<group> <verb>" ...]

(every command when none is named), which runs under the same conditions and keeps the
names, options and ``iterative`` flags of the recorded cases; a new command starts from
its catalog examples. Record never to make a failing check pass silently. To add a
case, put the files it reads under ``tests/reference/<group>/<verb>/``, append
``{"name": ..., "options": {...}, "canonical": {}, "sha256": ""}`` to the command's
file (paths relative to that directory, conditions of its own under ``$conditions``)
and record the command; check the recorded result before the commit.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

import pytest
from szkarpawa.testing import corpus

from tests.reference_tool import TOOL, internal_errors

if TYPE_CHECKING:
    from szkarpawa.tool import Tool

REFERENCE: Final = Path(__file__).resolve().parents[1] / "reference"
"""The corpus: ``tests/reference``."""
EXCLUDED: Final = (*corpus.DEFAULT_EXCLUDED, "engines check")
"""The commands without a corpus: Szkarpawa's default list and ``engines check``."""
RECORDING_PLATFORM: Final = "linux"
"""The ``sys.platform`` the corpus is recorded and checked on."""


def _tool() -> Tool:
    """The adapter as the ``Tool`` the corpus calls: it has the four members it uses."""
    return cast("Tool", TOOL)


@pytest.mark.skipif(
    sys.platform != RECORDING_PLATFORM,
    reason=(
        "the corpus is recorded and checked on Linux (Nogat ECO-097): elsewhere path "
        "separators and the bytes of written files (other GDAL, HDF5 and zlib builds) "
        "differ, which are no change of a computation"
    ),
)
def test_reference_corpus() -> None:
    with TOOL.recorded_conditions():
        corpus.assert_corpus(_tool(), REFERENCE, exclude=EXCLUDED, include_network=True)


def test_no_file_of_the_corpus_is_ignored_by_git() -> None:
    # A case input that git ignores (a `build/` directory, an engine's `.log`) is
    # never committed: the corpus passes in the checkout that recorded it and fails
    # everywhere else.
    root = REFERENCE.parents[1]
    if shutil.which("git") is None or not (root / ".git").exists():
        pytest.skip("not a git checkout")
    ignored = subprocess.run(
        ["git", "ls-files", "--others", "--ignored", "--exclude-standard", "--"]
        + ["tests/reference", "tests/reference_live"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()

    assert ignored == []


def record(commands: Sequence[str] = ()) -> list[Path]:
    """Record the cases of ``commands`` (every command when empty) as the test runs.

    Parameters
    ----------
    commands : sequence of str, optional
        Catalog names, e.g. ``"model build"``.

    Returns
    -------
    list of pathlib.Path
        The corpus files written.

    Raises
    ------
    RuntimeError
        Outside Linux, where the corpus is checked, or when a case ended in
        ``internal_error`` (a defect, never a result to keep).
    """
    if sys.platform != RECORDING_PLATFORM:
        raise RuntimeError("Record the corpus on Linux, where the gate checks it")
    with TOOL.recorded_conditions():
        written = corpus.record(
            _tool(),
            REFERENCE,
            commands=list(commands) or None,
            exclude=EXCLUDED,
            include_network=True,
        )
    crashed = internal_errors(written)
    if crashed:
        raise RuntimeError(f"internal_error recorded: {'; '.join(crashed)}")
    return written


if __name__ == "__main__":
    for written in record(sys.argv[1:]):
        print(written)
