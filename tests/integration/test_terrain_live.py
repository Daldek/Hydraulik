"""``terrain download`` on the real Kartograf and the real sources (network).

It skips itself until the installed Kartograf writes plain files: its schema must
declare ``output_dir`` with ``path_role: output`` (the data-output convention, DEV
section 19), which Kartograf 0.8.0 and later do. Set ``HYDRAULIK_KARTOGRAF_EXE`` (or
have ``kartograf`` on ``PATH``) and run ``pytest -m live``. The area is one square
kilometre in Poznan (EPSG:2180). The first test leaves out the BDOT10k county package,
100 MB and more; the second fetches it too and builds a model of the three products,
whose ``ATTRIBUTION.txt`` must hold one G naming „NMT, BDOT10k” and SG (Nogat DEV-20.9,
DEV-20.10).
"""

import json
import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from hydraulik.attribution import line_code
from hydraulik.cli import main
from hydraulik.data.tables import render_rain_table
from hydraulik.engines.detect import find_kartograf
from hydraulik.settings import load_settings

KARTOGRAF = os.environ.get("HYDRAULIK_KARTOGRAF_EXE") or shutil.which("kartograf")

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not KARTOGRAF,
        reason="set HYDRAULIK_KARTOGRAF_EXE or put kartograf on PATH to run this test",
    ),
]

AREA = ["--bbox", "362000,504000,363000,505000", "--crs", "EPSG:2180"]


def _call(
    capsys: pytest.CaptureFixture[str], *args: str, code: int = 0
) -> dict[str, Any]:
    exit_code = main([*args, "--json"])
    captured = capsys.readouterr()
    assert exit_code == code, captured.err
    document = captured.out if code == 0 else captured.err.strip().splitlines()[-1]
    envelope: dict[str, Any] = json.loads(document)
    return envelope


def _kartograf(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use the Kartograf of the environment; skip when it cannot write plain files."""
    monkeypatch.setenv("HYDRAULIK_KARTOGRAF_EXE", str(KARTOGRAF))
    status, words = find_kartograf(load_settings())
    if words is None:
        pytest.skip(status.detail)


def _data(files: list[dict[str, Any]], product: str, suffix: str) -> Path:
    """The data file of a product (not its ``ATTRIBUTION.txt``)."""
    (path,) = [
        Path(f["path"])
        for f in files
        if Path(f["path"]).parent.name == product and Path(f["path"]).suffix == suffix
    ]
    return path


def _codes(lines: list[str]) -> list[str | None]:
    return [line_code(line) for line in lines]


def test_the_terrain_and_the_soil_groups_of_a_square_kilometre_become_plain_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    rasterio = pytest.importorskip("rasterio")
    _kartograf(monkeypatch)
    out = tmp_path / "data"
    arguments = ["terrain", "download", *AREA, "--products", "elevation,soil"]
    arguments += ["--output-dir", str(out)]

    planned = _call(capsys, *arguments, "--check")
    fetched = _call(capsys, *arguments)
    again = _call(capsys, *arguments, "--check")
    refused = _call(capsys, *arguments, code=4)

    assert planned["result"]["conflicts"] == []
    assert fetched["status"] == "ok"
    result = fetched["result"]
    files = result["files"]
    assert sorted({Path(f["path"]).parent.name for f in files}) == ["elevation", "soil"]
    assert all(Path(f["path"]).is_file() for f in files)
    assert sorted(p.name for p in out.iterdir()) == ["elevation", "soil"]
    assert again["result"]["conflicts"] == ["output_exists"]
    assert refused["details"]["reason"] == "output_exists"
    with rasterio.open(_data(files, "elevation", ".tif")) as dem:
        assert dem.crs.to_epsg() == 2180 and dem.count == 1
    with rasterio.open(_data(files, "soil", ".tif")) as groups:
        assert groups.dtypes[0] == "uint8"
        assert set(groups.read(1).ravel().tolist()) <= {0, 1, 2, 3, 4}
    # Kartograf writes G beside the NMT and SG beside the soil groups (DEV §20)
    for product in ("elevation", "soil"):
        assert (out / product / "ATTRIBUTION.txt").is_file()
    assert _codes(result["attribution"]) == ["G", "SG"]
    assert [_codes([s["attribution"]]) for s in result["sources"]] == [["G"], ["SG"]]


def test_a_model_of_the_three_products_carries_one_g_and_sg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("rasterio")
    pytest.importorskip("geopandas")
    _kartograf(monkeypatch)
    out, model = tmp_path / "data", tmp_path / "model"
    rain = tmp_path / "rain.csv"
    rain.write_text(render_rain_table(10.0, [5.0, 5.0]), encoding="utf-8")

    fetched = _call(capsys, "terrain", "download", *AREA, "--output-dir", str(out))
    files = fetched["result"]["files"]
    built = _call(
        capsys,
        "model",
        "build",
        *("--dem-file", str(_data(files, "elevation", ".tif"))),
        *("--landcover-file", str(_data(files, "landcover", ".gpkg"))),
        *("--hsg-file", str(_data(files, "soil", ".tif")), "--default-hsg", "C"),
        *("--dx-m", "10", "--rain-file", str(rain), "--output-dir", str(model)),
    )

    lines = (model / "ATTRIBUTION.txt").read_text(encoding="utf-8").splitlines()
    assert _codes(lines) == ["G", "SG"]
    assert "GUGiK, NMT, BDOT10k (wytworzono " in lines[0]
    assert built["result"]["attribution"] == lines
