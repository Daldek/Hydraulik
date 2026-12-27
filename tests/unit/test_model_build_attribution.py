"""``model build`` carries on the lines of Nogat DEV §20 that its inputs carry.

The terrain, the land cover and the soil groups lie in ``elevation/``, ``landcover/``
and ``soil/`` as a plain write of Kartograf 0.12 leaves them, each with the
``ATTRIBUTION.txt`` that Kartograf writes beside the files
(``tests.fake_kartograf.lay_out``): G of the NMT cutout, G of the BDOT10k county
package and SG of the soil groups.
"""

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("rasterio")
pytest.importorskip("geopandas")

import rasterio  # noqa: E402

from hydraulik import build_model  # noqa: E402
from hydraulik.attribution import PMAXTP, Attribution  # noqa: E402
from hydraulik.data.tables import render_rain_table  # noqa: E402
from hydraulik.documents import ModelDocument, PlanDocument  # noqa: E402

from ..fake_kartograf import lay_out  # noqa: E402
from ..fake_kartograf_program import LINES  # noqa: E402
from ..synthetic import write_catchment, write_raster  # noqa: E402

X0, Y0 = 362000.0, 504000.0
(G_NMT,) = LINES["elevation download"]
(SG,) = LINES["soil hsg"]
G = (
    "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT, BDOT10k (wytworzono "
    "2025, pozyskano 2026-12-12 – 2026-12-13); dane przetworzone"
)
"""The one G of a model made from the NMT and the BDOT10k of ``LINES``."""
OWN = "Źródło danych: sieć pomiarowa gminy"
"""The line of a provider the table of DEV §20 does not hold."""
S = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – "
    "Państwowy Instytut Badawczy"
)
RD = "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"


@pytest.fixture
def data(tmp_path: Path) -> dict[str, Path]:
    """The files of ``terrain download``, each in its directory with its lines."""
    return lay_out(tmp_path / "data", write_catchment(tmp_path / "source"))


def rain(tmp_path: Path, attribution: Attribution | None = None) -> Path:
    path = tmp_path / "rain.csv"
    path.write_text(
        render_rain_table(5.0, [2.5] * 12, attribution or Attribution()),
        encoding="utf-8",
    )
    return path


def stations(folder: Path, *lines: str) -> Path:
    """A station table in ``folder``, with an ``ATTRIBUTION.txt`` of ``lines``."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "stations.csv"
    path.write_text(f"name,x_m,y_m\nsouth,{X0 + 52.5},{Y0 + 2.5}\n", encoding="utf-8")
    (folder / "ATTRIBUTION.txt").write_text(
        "".join(f"{line}\n" for line in lines), encoding="utf-8"
    )
    return path


def test_the_model_carries_one_g_then_sg_then_other_lines_and_the_terms_last(
    tmp_path: Path, data: dict[str, Path]
) -> None:
    model = tmp_path / "model"

    document = build_model(
        dem_file=[data["elevation"]],
        landcover_file=data["landcover"],
        hsg_file=data["soil"],
        dx_m=5.0,
        rain_file=rain(tmp_path, PMAXTP),
        observation_points_file=stations(tmp_path / "survey", OWN),
        output_dir=model,
    )

    assert isinstance(document, ModelDocument)
    lines = (model / "ATTRIBUTION.txt").read_text(encoding="utf-8").splitlines()
    assert lines == [*PMAXTP.lines, G, SG, OWN, *PMAXTP.notice]
    assert document.attribution == [*PMAXTP.lines, G, SG, OWN]
    assert document.terms_notice == list(PMAXTP.notice)


def test_a_model_of_a_sheet_as_published_is_processed_and_the_sheet_is_not(
    tmp_path: Path, data: dict[str, Path]
) -> None:
    """The model says „dane przetworzone”; beside the sheet it adds its line."""
    beside = data["elevation"].parent
    sheet = G_NMT.replace(
        "dane przetworzone", "pliki w postaci opublikowanej przez GUGiK, bez zmian"
    )
    assert sheet != G_NMT
    (beside / "ATTRIBUTION.txt").write_text(f"{sheet}\n", encoding="utf-8")

    for model, lines in ((tmp_path / "model", [G_NMT]), (beside, [sheet, G_NMT])):
        document = build_model(
            dem_file=[data["elevation"]],
            dx_m=5.0,
            rain_file=rain(tmp_path),
            output_dir=model,
        )

        assert isinstance(document, ModelDocument)
        assert document.attribution == [G_NMT]
        written = (model / "ATTRIBUTION.txt").read_text(encoding="utf-8")
        assert written.splitlines() == lines


def test_the_tags_of_a_raster_join_the_lines_of_the_files_beside_the_inputs(
    tmp_path: Path, data: dict[str, Path]
) -> None:
    # a curve-number raster made from IMGW-PIB data, which carries its lines as tags
    (tmp_path / "derived").mkdir()
    curve = write_raster(
        tmp_path / "derived" / "cn.tif",
        np.full((100, 100), 80.0),
        west=X0,
        north=Y0 + 100.0,
    )
    with rasterio.open(curve, "r+") as target:
        target.update_tags(**Attribution((S,), (RD,)).to_tags())

    document = build_model(
        dem_file=[data["elevation"]],
        curve_number_file=curve,
        dx_m=5.0,
        rain_file=rain(tmp_path),
        output_dir=tmp_path / "model",
    )

    assert isinstance(document, ModelDocument)
    assert document.attribution == [S, G_NMT] and document.terms_notice == [RD]


def test_check_plans_the_attribution_file_when_the_inputs_alone_carry_lines(
    tmp_path: Path, data: dict[str, Path]
) -> None:
    plan = build_model(
        dem_file=[data["elevation"]],
        landcover_file=data["landcover"],
        hsg_file=data["soil"],
        dx_m=5.0,
        rain_file=rain(tmp_path),
        output_dir=tmp_path / "model",
        check=True,
    )

    assert isinstance(plan, PlanDocument)
    assert "ATTRIBUTION.txt" in [target["name"] for target in plan.targets]
    assert not (tmp_path / "model").exists()
