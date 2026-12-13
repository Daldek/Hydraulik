"""The live corpus: the runs on SFINCS v2.4.1 (Nogat CMP-2.9, marker ``live``).

The runs that the gate's corpus (:mod:`tests.contract.test_reference_corpus`) cannot
make: the coupled runs of ``model couple`` as ``tests/integration/test_couple_live.py``
sets them up (the bowl whose manhole floods, in both modes; the hydrograph of Hydrolog
that fills the pipe, in both modes; your own SWMM input) and one ``model run`` of the
bowl, on your own build of SFINCS v2.4.1 with Hydraulik's recipe (ADR-0019) and the SWMM
of pyswmm. The cases are in ``tests/reference_live/<group>/<verb>.json``, their inputs
beside them, checked by ``szkarpawa.testing.corpus`` through the same adapter
(:mod:`tests.reference_tool`). Each case records the engine's banner: the result names
the SFINCS version and the build revision of its map, so a case run on another build
fails and names them.

It runs by hand before each release (the author's answer to question 5 of the plan of
0.2.0), until the live workflow builds SFINCS (PROGRESS Next 6)::

    HYDRAULIK_SFINCS_EXE=DIR/bin/sfincs uv run pytest -m live \\
        tests/integration/test_reference_corpus_live.py

and records (a raised version, a new case) with the same variable::

    HYDRAULIK_SFINCS_EXE=DIR/bin/sfincs \\
        uv run python -m tests.integration.test_reference_corpus_live ["model run"]

``HYDRAULIK_SFINCS_LIBRARY`` names the library when it is not beside the build. The
variables are read when the module is imported, because the test fixtures clear the
environment of every test. Besides the conditions of the gate's corpus, SFINCS runs on
one thread with ``qext`` in m/s (the unit of v2.4.1), and the results leave out what
the machine decides: the place of the build (written ``$SFINCS``), the run time that
SFINCS reports (``runtime_s``) and the digests of the files the engines write
(``sfincs_map.nc``, ``sfincs_his.nc``, ``sfincs.log`` and ``network.rpt`` hold the date,
the time and the timings of the run). The check runs on Linux only, like the gate's.
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from szkarpawa.testing import corpus

from tests.reference_tool import TOOL, CorpusCommand, Outcome, internal_errors

if TYPE_CHECKING:
    from szkarpawa.tool import Tool

EXE: Final = os.environ.get("HYDRAULIK_SFINCS_EXE")
LIBRARY: Final = os.environ.get("HYDRAULIK_SFINCS_LIBRARY")
REFERENCE_LIVE: Final = Path(__file__).resolve().parents[1] / "reference_live"
"""The live corpus: ``tests/reference_live``."""
COMMANDS: Final = ("model couple", "model run")
"""The commands of the live corpus."""
ENGINE_FILES: Final = frozenset(
    {"sfincs_map.nc", "sfincs_his.nc", "sfincs.log", "network.rpt"}
)
"""The files the engines write, whose bytes hold the date and timings of the run."""
DIGESTS: Final = ("sha256", "size_bytes", "content_sha256")
SFINCS: Final = "$SFINCS"
"""How results write the directory of the SFINCS build (``DIR`` of ``DIR/bin``)."""

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        EXE is None, reason="set HYDRAULIK_SFINCS_EXE to your build of SFINCS v2.4.1"
    ),
    pytest.mark.skipif(
        sys.platform != "linux",
        reason="the corpus is recorded and checked on Linux (Nogat ECO-097)",
    ),
]


def _builds() -> list[str]:
    """The directory of the SFINCS build, as configured and resolved, longest first."""
    assert EXE is not None
    places = {str(Path(EXE).parent.parent), str(Path(EXE).resolve().parent.parent)}
    return sorted(places, key=len, reverse=True)


def _live(value: Any, builds: Sequence[str]) -> Any:
    """Return a canonical document without what the machine of the run decides."""
    if isinstance(value, str):
        for build in builds:
            value = value.replace(build, SFINCS)
        return value
    if isinstance(value, list):
        return [_live(item, builds) for item in value]
    if not isinstance(value, dict):
        return value
    form: dict[str, Any] = {}
    for key, item in value.items():
        if key == "runtime_s":
            continue
        if key == "files" and isinstance(item, list):
            item = [
                {k: v for k, v in entry.items() if k not in DIGESTS}
                if isinstance(entry, dict)
                and Path(str(entry.get("path"))).name in ENGINE_FILES
                else entry
                for entry in item
            ]
        form[key] = _live(item, builds)
    return form


class LiveTool:
    """:data:`tests.reference_tool.TOOL` with the canonical form of the live corpus."""

    name: Final = TOOL.name

    def commands(self) -> tuple[CorpusCommand, ...]:
        """Return every command of the catalog."""
        return TOOL.commands()

    def get_command(self, name: str) -> CorpusCommand:
        """Return the command called ``name``."""
        return TOOL.get_command(name)

    def run_command(
        self, name: str, options: Mapping[str, Any] | None = None
    ) -> Outcome:
        """Run a command on the real engines (see the module)."""
        return Outcome(_live(TOOL.run_command(name, options).to_dict(), _builds()))


LIVE_TOOL: Final = LiveTool()


@contextlib.contextmanager
def live_conditions() -> Iterator[None]:
    """The conditions of the gate's corpus with the real SFINCS (see the module)."""
    assert EXE is not None
    with TOOL.recorded_conditions(), pytest.MonkeyPatch.context() as patch:
        patch.setenv("HYDRAULIK_SFINCS_EXE", EXE)
        if LIBRARY:
            patch.setenv("HYDRAULIK_SFINCS_LIBRARY", LIBRARY)
        patch.setenv("HYDRAULIK_SFINCS_QEXT_UNIT", "ms")
        patch.setenv("HYDRAULIK_SFINCS_THREADS", "1")
        yield


def _tool() -> Tool:
    """The adapter as the ``Tool`` the corpus calls: it has the four members it uses."""
    return cast("Tool", LIVE_TOOL)


def test_live_reference_corpus() -> None:
    with live_conditions():
        corpus.assert_corpus(_tool(), REFERENCE_LIVE, commands=COMMANDS)


def record(commands: Sequence[str] = ()) -> list[Path]:
    """Record the live cases of ``commands`` (both commands when empty).

    Parameters
    ----------
    commands : sequence of str, optional
        ``"model couple"``, ``"model run"`` or both.

    Returns
    -------
    list of pathlib.Path
        The corpus files written.

    Raises
    ------
    RuntimeError
        Without ``HYDRAULIK_SFINCS_EXE``, outside Linux, or when a case ended in
        ``internal_error`` (a defect, never a result to keep).
    """
    if EXE is None or sys.platform != "linux":
        raise RuntimeError("Record on Linux with HYDRAULIK_SFINCS_EXE set")
    with live_conditions():
        written = corpus.record(
            _tool(), REFERENCE_LIVE, commands=list(commands) or list(COMMANDS)
        )
    crashed = internal_errors(written)
    if crashed:
        raise RuntimeError(f"internal_error recorded: {'; '.join(crashed)}")
    return written


if __name__ == "__main__":
    for written in record(sys.argv[1:]):
        print(written)
