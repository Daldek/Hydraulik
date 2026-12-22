"""The committed interface snapshot is fresh (Nogat AGI-4.5).

``interface/`` is generated from Hydraulik itself by ``scripts/generate_interface.py``
with Nogat's reference module ``scripts/nogat_interface.py``; it fails here while it
differs, naming the files: write it again with ``uv run scripts/generate_interface.py``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]


def _generator() -> ModuleType:
    """Load ``scripts/generate_interface.py``, which is not a package."""
    spec = importlib.util.spec_from_file_location(
        "generate_interface", ROOT / "scripts" / "generate_interface.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_interface_snapshot_is_fresh() -> None:
    stale = _generator().stale(ROOT / "interface")
    assert stale == [], (
        f"interface/ is stale: {', '.join(stale)}; "
        "run `uv run scripts/generate_interface.py`"
    )
