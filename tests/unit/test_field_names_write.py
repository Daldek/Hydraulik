"""What Hydraulik writes has the present names of the data model (Nogat DAT §10)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from importlib import resources
from pathlib import Path
from typing import Any

import netCDF4
import pytest

from hydraulik.catalog.dispatch import find_command, run_command
from hydraulik.data.names import _vocabulary
from hydraulik.data.tables import read_rain_table
from hydraulik.schemas import __name__ as SCHEMAS

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
OLD = frozenset(
    {
        "datum",
        "datum_name",
        "datum_epoch",
        *(
            old
            for entry in _vocabulary()["renamed_fields"]
            if entry["project"] == "Hydraulik"
            for old in entry["fields"]
        ),
    }
)


def names(document: Any) -> Iterator[str]:
    """Every key of a document and of the objects inside it."""
    if isinstance(document, dict):
        yield from document
        for item in document.values():
            yield from names(item)
    elif isinstance(document, list):
        for item in document:
            yield from names(item)


def test_no_schema_has_an_old_name() -> None:
    paths = [p for p in resources.files(SCHEMAS).iterdir() if p.name.endswith(".json")]

    assert paths
    for path in paths:
        used = set(names(json.loads(path.read_text(encoding="utf-8"))))
        assert OLD.isdisjoint(used), path.name


def test_a_boundary_file_says_which_command_made_it(tmp_path: Path) -> None:
    target = tmp_path / "river.nc"
    table = tmp_path / "q.csv"
    table.write_text("time_min,discharge_m3_per_s\n0,1\n10,2\n", encoding="utf-8")

    body = run_command(
        "boundary build",
        hydrograph_file=str(table),
        name="river",
        x=501000.0,
        y=600050.0,
        crs="EPSG:2180",
        start="2026-01-01T00:00:00Z",
        output=str(target),
    ).to_dict()

    provenance = body["provenance"]
    assert provenance["producer"]["tool"] == "hydraulik"
    assert provenance["computation"]["command"] == "boundary build"
    assert (
        provenance["computation"]["computation_version"]
        == find_command("boundary build").computation_version
    )
    with netCDF4.Dataset(target) as dataset:
        assert json.loads(dataset.getncattr("provenance")) == provenance
    again = run_command("boundary read", boundary_file=str(target)).to_dict()
    assert again["provenance"] == provenance


def test_a_rain_table_ends_its_lines_with_crlf(tmp_path: Path) -> None:
    pytest.importorskip("hydrolog")
    target = tmp_path / "rain.csv"

    run_command(
        "rainfall build",
        hyetograph_type="block",
        duration_min=60.0,
        total_mm=40.0,
        output=str(target),
    )

    lines = target.read_bytes().split(b"\r\n")
    assert lines[0].startswith(b"time_min,depth_mm") and lines[-1] == b""
    assert not any(b"\n" in line for line in lines)
    assert read_rain_table(target).total_mm == pytest.approx(40.0, abs=1e-3)
