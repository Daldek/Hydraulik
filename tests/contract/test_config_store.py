"""``config show --json`` gives the models root as ``nogat doctor`` reads it (DEV-18.6).

Nogat's ``scripts/doctor.py`` (std-1.9) runs ``hydraulik config show --json``, takes
``result`` of a ``*-result/1`` envelope, and reads the member ``store`` for its row
``models``: ``root`` must be a string, ``source`` and ``name`` give the layer. This test
reads the document the same way (ADR-0020).
"""

import json
from pathlib import Path
from typing import Any

import pytest

from hydraulik.cli import main


def _store_as_the_doctor_reads_it(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    assert main(["config", "show", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    if str(document.get("schema", "")).endswith("-result/1"):
        document = document.get("result") or {}
    entry = document.get("store")
    assert isinstance(entry, dict)
    assert isinstance(entry.get("root"), str)
    return entry


@pytest.mark.parametrize(
    ("variable", "table", "source", "name"),
    [
        (False, False, "default", None),
        (True, True, "env", "HYDRAULIK_ROOT"),
        (False, True, "file", "[hydraulik]"),
    ],
)
def test_the_doctor_reads_root_source_and_name_of_the_models_root(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    variable: bool,
    table: bool,
    source: str,
    name: str | None,
) -> None:
    monkeypatch.setenv("NOGAT_DATA_DIR", str(tmp_path / "data"))
    config = tmp_path / "nogat.toml"
    config.write_text(
        f"[hydraulik]\nroot = {json.dumps(str(tmp_path / 'file'))}\n" if table else "",
        encoding="utf-8",
    )
    monkeypatch.setenv("NOGAT_CONFIG", str(config))
    if variable:
        monkeypatch.setenv("HYDRAULIK_ROOT", str(tmp_path / "env"))

    entry = _store_as_the_doctor_reads_it(capsys)

    expected = {"default": "data/models", "env": "env", "file": "file"}[source]
    assert (entry["root"], entry["source"], entry["name"]) == (
        str(tmp_path / expected),
        source,
        name,
    )
