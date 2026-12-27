"""``model build`` with the BDOT10k land cover: Manning n, the curve number, the roofs.

The land is a 40 m x 20 m terrain of 5 m cells (8 columns, 4 rows; row 0 is the south):
grass in the west half, forest in the three southern rows of the east half and a pond
in the northern row of the east half. Three buildings lie along the south edge: the
first covers the whole cell (row 0, column 0), the second 60 % of the next cell and the
third 40 % of the one after. The soil is group B in the west and D in the east. Every
expected value is computed by hand from the class table of ``docs/LAND_COVER.md``.
"""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray

pytest.importorskip("rasterio")
pytest.importorskip("geopandas")

import rasterio  # noqa: E402
from shapely.geometry import box  # noqa: E402

from hydraulik import build_model  # noqa: E402
from hydraulik.cli import main  # noqa: E402
from hydraulik.data.tables import render_rain_table  # noqa: E402
from hydraulik.documents import ModelDocument, PlanDocument  # noqa: E402
from hydraulik.exceptions import (  # noqa: E402
    HydraulikError,
    InputDataError,
    NotFoundError,
)
from hydraulik.model.classes import COVER_VERSION  # noqa: E402
from hydraulik.model.scs import RETENTION  # noqa: E402

from ..synthetic import (  # noqa: E402
    add_layer,
    read_model_array,
    write_codes,
    write_raster,
)

Float = NDArray[np.float64]
X0, Y0 = 362000.0, 504000.0
GRASS_N, FOREST_N, POND_N, ROOF_N = 0.15, 0.40, 0.035, 0.011
ALL_FILES = [
    "sfincs.inp",
    "sfincs.ind",
    "sfincs.msk",
    "sfincs.dep",
    "sfincs.precip",
    "sfincs.man",
    "sfincs.scs",
    "hydraulik_manning.tif",
    "hydraulik_curve-number.tif",
]
LANDCOVER_FORMULAS = [
    "bdot10k_land_class",
    "painting_subdivision",
    "land_class_values",
    "landcover_manning_n",
    "landcover_curve_number",
    "unclassified_land",
    "building_raise",
]
"""The formulas of the land cover whose notice unreferenced_formula a build with the
fixture's land cover and soil carries, in order (the fixture has no road)."""
LANDCOVER_VERSIONS = {
    **dict.fromkeys(LANDCOVER_FORMULAS, 1),
    "bdot10k_land_class": 2,
    "land_class_values": 2,
}


def ground() -> Float:
    """The terrain z = 0.1 (x - X0) + 0.2 (y - Y0) averaged onto the 5 m cells."""
    rows, columns = np.indices((4, 8))
    result: Float = 0.1 * (5.0 * columns + 2.5) + 0.2 * (5.0 * rows + 2.5)
    return result


def storage(curve_number: Any) -> Any:
    """The SCS storage S [inches] that sfincs.scs holds for a curve number."""
    return 1000.0 / np.asarray(curve_number) - 10.0


def expected_n(*, raised: bool) -> Float:
    """Manning n of every cell; a roof counts only where the buildings are raised."""
    n = np.full((4, 8), GRASS_N)
    n[:3, 4:] = FOREST_N
    n[3, 4:] = POND_N
    if raised:
        n[0, 0] = ROOF_N
        n[0, 1] = 0.4 * GRASS_N + 0.6 * ROOF_N
        n[0, 2] = 0.6 * GRASS_N + 0.4 * ROOF_N
    return n


def expected_cn() -> Float:
    """The composite curve number of every cell: grass B, forest D, a pond, roofs 98."""
    cn = np.full((4, 8), 58.0)
    cn[:, 4:] = 77.0
    cn[3, 4:] = 98.0
    cn[0, 0] = 98.0
    cn[0, 1] = 0.4 * 58.0 + 0.6 * 98.0
    cn[0, 2] = 0.6 * 58.0 + 0.4 * 98.0
    return cn


@pytest.fixture
def rain(tmp_path: Path) -> Path:
    path = tmp_path / "rain.csv"
    path.write_text(render_rain_table(5.0, [2.5] * 12), encoding="utf-8")
    return path


@pytest.fixture
def dem(tmp_path: Path) -> Path:
    xs = X0 + np.arange(40) + 0.5
    ys = Y0 + 20.0 - (np.arange(20) + 0.5)
    x, y = np.meshgrid(xs, ys)
    values = 0.1 * (x - X0) + 0.2 * (y - Y0)
    return write_raster(tmp_path / "dem.tif", values, west=X0, north=Y0 + 20.0)


@pytest.fixture
def bdot(tmp_path: Path) -> Path:
    path = tmp_path / "bdot10k.gpkg"
    add_layer(
        path,
        "OT_PTTR_A",
        [box(X0, Y0, X0 + 20, Y0 + 20)],
        RODZAJ=["roślinność trawiasta"],
    )
    add_layer(path, "OT_PTLZ_A", [box(X0 + 20, Y0, X0 + 40, Y0 + 15)])
    add_layer(path, "OT_PTWP_A", [box(X0 + 20, Y0 + 15, X0 + 40, Y0 + 20)])
    add_layer(
        path,
        "OT_BUBD_A",
        [
            box(X0, Y0, X0 + 5, Y0 + 5),
            box(X0 + 5, Y0, X0 + 8, Y0 + 5),
            box(X0 + 10, Y0, X0 + 12, Y0 + 5),
        ],
        KODKST=["110", "110", "110"],
    )
    return path


@pytest.fixture
def hsg(tmp_path: Path) -> Path:
    """Group B (2) in the west half and D (4) in the east half, 20 m cells."""
    codes = np.array([[2, 4]], dtype=np.uint8)
    return write_codes(tmp_path / "hsg.tif", codes, west=X0, north=Y0 + 20.0, cell=20.0)


def build(tmp_path: Path, dem: Path, rain: Path, **options: Any) -> ModelDocument:
    options.setdefault("output_dir", tmp_path / "model")
    document = build_model(dem_file=[dem], dx_m=5.0, rain_file=rain, **options)
    assert isinstance(document, ModelDocument)
    return document


def reason_of(call: Any) -> str:
    with pytest.raises(HydraulikError) as caught:
        call()
    return str(caught.value.details["reason"])


def codes_of(document: ModelDocument) -> dict[str, str]:
    return {item["code"]: item["level"] for item in document.notices}


def test_the_classes_under_each_cell_give_its_manning_n_and_curve_number(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    document = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg)

    model = tmp_path / "model"
    n = read_model_array(model, "sfincs.man", "float32")
    s = read_model_array(model, "sfincs.scs", "float32")
    assert n == pytest.approx(expected_n(raised=False), abs=1e-6)
    assert s == pytest.approx(storage(expected_cn()), abs=1e-4)
    # the pond is the north row of the east half: row 3, columns 4 to 7
    assert n[3, 4:] == pytest.approx(POND_N) and n[2, 4:] == pytest.approx(FOREST_N)
    infiltration = document.infiltration
    assert infiltration is not None
    assert (document.roughness["source"], infiltration["source"]) == (
        "landcover",
        "landcover",
    )
    assert document.roughness["min_s_m13"] == pytest.approx(POND_N)
    assert document.roughness["max_s_m13"] == pytest.approx(FOREST_N)
    assert infiltration["resampling"] == "nearest" and infiltration["gap_cells"] == 0
    assert "path" not in infiltration
    assert infiltration["hsg"] == {
        "path": str(hsg),
        "default": None,
        "default_cells": 0,
        "wetland_cells": None,
        "cells": {"A": 0, "B": 16, "C": 0, "D": 16},
    }
    assert read_model_array(model, "sfincs.dep", "float32") == pytest.approx(
        ground(), abs=1e-4
    )  # not raised: the roofs are ground


def test_the_result_reports_the_areas_the_roads_and_the_buildings(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    document = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg)

    report = document.landcover
    assert report is not None
    areas = {item["class"]: item["area_m2"] for item in report["classes"]}
    assert areas == pytest.approx(
        {"grass": 350.0, "forest": 300.0, "water": 100.0, "building": 50.0}
    )
    assert report["path"] == str(bdot)
    assert report["table"] == {
        "source": "shipped",
        "overridden": [],
        "cover_cn_version": COVER_VERSION,
    }
    assert report["unclassified_percent"] == 0.0
    assert report["buildings"] == {"cells": 2, "share": 0.5, "raise_m": 0.0}
    codes = codes_of(document)
    assert codes["landcover_buildings"] == "info"
    assert "landcover_unclassified" not in codes and "cn_gaps" not in codes
    assert "no_infiltration" not in codes and "manning_default" not in codes


def test_the_packages_of_two_counties_cover_a_domain_across_their_border(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    west, east = tmp_path / "2604.gpkg", tmp_path / "2611.gpkg"
    grass = ["roślinność trawiasta"]
    add_layer(west, "OT_PTTR_A", [box(X0, Y0, X0 + 20, Y0 + 20)], RODZAJ=grass)
    add_layer(east, "OT_PTLZ_A", [box(X0 + 20, Y0, X0 + 40, Y0 + 20)])

    both = build(
        tmp_path, dem, rain, landcover_file=[west, east], default_hsg="B"
    ).landcover
    one = build(
        tmp_path, dem, rain, landcover_file=west, default_hsg="B", force=True
    ).landcover

    assert both is not None and one is not None
    assert {item["class"]: item["area_m2"] for item in both["classes"]} == (
        pytest.approx({"grass": 400.0, "forest": 400.0})
    )
    assert both["paths"] == [str(west), str(east)]
    assert one["unclassified_percent"] == pytest.approx(50.0)
    assert "paths" not in one


def test_a_sheet_without_a_crs_is_refused_with_the_way_to_name_it(
    tmp_path: Path, rain: Path
) -> None:
    sheet = tmp_path / "M-34-43-A-c-1-3.asc"
    sheet.write_text(
        "ncols 2\nnrows 2\nxllcorner 640604.5\nyllcorner 336137.5\ncellsize 5\n"
        "nodata_value -9999\n1 2\n3 4\n",
        encoding="utf-8",
    )

    with pytest.raises(HydraulikError) as caught:
        build(tmp_path, sheet, rain)
    assert caught.value.details["reason"] == "crs_missing"
    assert "M-34-43-A-c-1-3.prj" in str(caught.value.hint)
    assert "--prj" in str(caught.value.hint)

    crs = rasterio.crs.CRS.from_epsg(2180).to_wkt(version="WKT1_ESRI")
    sheet.with_suffix(".prj").write_text(crs, encoding="utf-8")
    assert build(tmp_path, sheet, rain).grid["epsg"] == 2180


def test_raised_buildings_are_higher_and_rough_like_a_roof(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    document = build(
        tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg, building_raise_m=3.0
    )

    model = tmp_path / "model"
    z = read_model_array(model, "sfincs.dep", "float32")
    n = read_model_array(model, "sfincs.man", "float32")
    lifted = ground()
    lifted[0, :2] += 3.0  # shares of 1.0 and 0.6; the third building holds 0.4 only
    assert z == pytest.approx(lifted, abs=1e-4)
    assert n == pytest.approx(expected_n(raised=True), abs=1e-6)
    assert read_model_array(model, "sfincs.scs", "float32") == pytest.approx(
        storage(expected_cn()), abs=1e-4
    )  # a roof sheds water the same either way
    assert document.landcover is not None
    assert document.landcover["buildings"] == {"cells": 2, "share": 0.5, "raise_m": 3.0}
    assert document.elevation["max_m"] == pytest.approx(lifted.max(), abs=1e-4)
    message = next(
        item["message"]
        for item in document.notices
        if item["code"] == "landcover_buildings"
    )
    assert "2 cells" in message and "raised by 3 m" in message


def test_the_manning_and_curve_number_rasters_are_written_beside_the_model(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    document = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg)

    assert sorted(Path(f["path"]).name for f in document.files) == sorted(ALL_FILES)
    assert sorted(p.name for p in (tmp_path / "model").iterdir()) == sorted(ALL_FILES)
    with rasterio.open(tmp_path / "model" / "hydraulik_manning.tif") as manning:
        assert manning.crs.to_epsg() == 2180
        assert (manning.bounds.left, manning.bounds.top) == (X0, Y0 + 20.0)
        assert manning.tags()["variable"] == "manning_n"
        assert manning.tags()["source"] == "bdot10k.gpkg"
        # the versions of the formulas of the operation (Nogat CMP-2.8)
        versions = json.loads(manning.tags()["formula_versions"])
        assert versions == {
            RETENTION.name: RETENTION.formula_version,
            **LANDCOVER_VERSIONS,
        }
        # north-up: the first row of the file is the northern row of the model
        np.testing.assert_allclose(
            np.flipud(manning.read(1)), expected_n(raised=False), rtol=1e-5
        )
    with rasterio.open(tmp_path / "model" / "hydraulik_curve-number.tif") as curve:
        np.testing.assert_allclose(np.flipud(curve.read(1)), expected_cn(), rtol=1e-5)


def test_rasters_of_an_earlier_version_stay_and_a_notice_names_each(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    model = tmp_path / "model"
    model.mkdir()
    (model / "manning.tif").write_bytes(b"old")
    (model / "curve_number.tif").write_bytes(b"old")

    document = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg)

    assert (model / "manning.tif").read_bytes() == b"old"
    assert (model / "curve_number.tif").read_bytes() == b"old"
    assert sorted(Path(f["path"]).name for f in document.files) == sorted(ALL_FILES)
    old = [n for n in document.notices if n["code"] == "old_file_name"]
    assert [n["level"] for n in old] == ["info", "info"]
    assert "manning.tif in" in old[0]["message"]
    assert "hydraulik_manning.tif" in old[0]["message"]
    assert "curve_number.tif in" in old[1]["message"]
    assert "hydraulik_curve-number.tif" in old[1]["message"]


def test_an_old_raster_is_named_only_beside_the_raster_that_succeeds_it(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    model = tmp_path / "model"
    model.mkdir()
    (model / "curve_number.tif").write_bytes(b"old")

    document = build(
        tmp_path, dem, rain, landcover_file=bdot
    )  # no soil group, no CN raster

    assert "old_file_name" not in codes_of(document)


def test_a_class_table_replaces_the_values_it_names(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    table = tmp_path / "classes.csv"
    table.write_text("class,manning_n,cn_b\ngrass,0.2,60\n", encoding="utf-8")

    document = build(
        tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg, classes_file=table
    )

    model = tmp_path / "model"
    n = read_model_array(model, "sfincs.man", "float32")
    s = read_model_array(model, "sfincs.scs", "float32")
    assert n[3, 0] == pytest.approx(0.2) and n[3, 4] == pytest.approx(POND_N)
    assert s[3, 0] == pytest.approx(storage(60.0), abs=1e-4)
    assert document.landcover is not None
    assert document.landcover["table"] == {
        "source": str(table),
        "overridden": ["grass"],
        "cover_cn_version": COVER_VERSION,
    }


def test_a_default_group_fills_the_cells_the_soil_raster_does_not_cover(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    west = write_codes(
        tmp_path / "west.tif",
        np.array([[2]], dtype=np.uint8),
        west=X0,
        north=Y0 + 20.0,
        cell=20.0,
    )

    gaps = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=west)
    filled = build(
        tmp_path,
        dem,
        rain,
        landcover_file=bdot,
        hsg_file=west,
        default_hsg="C",
        output_dir=tmp_path / "filled",
    )

    s = read_model_array(tmp_path / "model", "sfincs.scs", "float32")
    assert np.all(s[:, 4:] == 0.0) and np.all(s[:, :4] > 0.0)  # no infiltration east
    assert gaps.infiltration is not None and gaps.infiltration["gap_cells"] == 16
    warning = next(n for n in gaps.notices if n["code"] == "cn_gaps")
    assert warning["level"] == "warning" and "16 cells" in warning["message"]
    assert "--default-hsg" in warning["message"]
    s = read_model_array(tmp_path / "filled", "sfincs.scs", "float32")
    assert s[:3, 4:] == pytest.approx(storage(70.0), abs=1e-4)  # forest, group C
    assert filled.infiltration is not None and filled.infiltration["gap_cells"] == 0
    assert filled.infiltration["hsg"] == {
        "path": str(west),
        "default": "C",
        "default_cells": 16,
        "wetland_cells": None,
        "cells": {"A": 0, "B": 16, "C": 16, "D": 0},
    }
    notice = next(n for n in filled.notices if n["code"] == "hsg_default")
    assert notice["level"] == "warning" and "16 cells" in notice["message"]
    assert "cn_gaps" not in codes_of(filled)


def test_the_soil_under_a_wetland_is_group_d_over_the_raster_and_the_default(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    add_layer(bdot, "OT_OIMK_A", [box(X0, Y0 + 10, X0 + 10, Y0 + 20)])

    raster = build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=hsg)
    alone = build(
        tmp_path,
        dem,
        rain,
        landcover_file=bdot,
        default_hsg="A",
        output_dir=tmp_path / "alone",
    )

    s = read_model_array(tmp_path / "model", "sfincs.scs", "float32")
    assert s[2:, :2] == pytest.approx(storage(78.0), abs=1e-4)  # wet grass, group D
    assert s[2:, 2:4] == pytest.approx(storage(58.0), abs=1e-4)  # dry grass, group B
    assert raster.infiltration is not None and alone.infiltration is not None
    assert raster.infiltration["hsg"]["wetland_cells"] == 4
    assert raster.infiltration["hsg"]["cells"] == {"A": 0, "B": 12, "C": 0, "D": 20}
    assert alone.infiltration["hsg"]["cells"] == {"A": 28, "B": 0, "C": 0, "D": 4}
    assert codes_of(raster)["hsg_wetlands"] == "info"


def test_a_default_group_alone_gives_every_cell_that_group(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    document = build(tmp_path, dem, rain, landcover_file=bdot, default_hsg="D")

    s = read_model_array(tmp_path / "model", "sfincs.scs", "float32")
    assert s[3, 0] == pytest.approx(storage(78.0), abs=1e-4)  # grass, group D
    infiltration = document.infiltration
    assert infiltration is not None and "resampling" not in infiltration
    assert infiltration["hsg"]["path"] is None
    assert infiltration["hsg"]["cells"]["D"] == 32
    notice = next(n for n in document.notices if n["code"] == "hsg_default")
    assert notice["level"] == "info" and "every cell gets group D" in notice["message"]


def test_the_land_cover_without_a_soil_group_leaves_infiltration_off_and_says_how(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    document = build(tmp_path, dem, rain, landcover_file=bdot)

    model = tmp_path / "model"
    assert document.infiltration is None
    assert not (model / "sfincs.scs").exists()
    assert not (model / "hydraulik_curve-number.tif").exists()
    assert (model / "hydraulik_manning.tif").is_file()
    message = next(n for n in document.notices if n["code"] == "no_infiltration")
    assert "--default-hsg" in message["message"]


def test_the_curve_number_may_come_from_a_raster_beside_the_land_cover(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    cn = write_raster(
        tmp_path / "cn.tif", np.full((20, 40), 80.0), west=X0, north=Y0 + 20.0
    )

    document = build(tmp_path, dem, rain, landcover_file=bdot, curve_number_file=cn)

    model = tmp_path / "model"
    infiltration = document.infiltration
    assert document.roughness["source"] == "landcover"
    assert infiltration is not None and "hsg" not in infiltration
    assert infiltration["source"] == "curve_number_raster"
    assert read_model_array(model, "sfincs.scs", "float32") == pytest.approx(2.5)
    assert not (model / "hydraulik_curve-number.tif").exists()


def test_a_soil_raster_that_is_not_one_of_groups_or_misses_the_domain_is_an_error(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    wrong = write_codes(
        tmp_path / "wrong.tif",
        np.array([[2, 7]], dtype=np.uint8),
        west=X0,
        north=Y0 + 20.0,
        cell=20.0,
    )
    elsewhere = write_codes(
        tmp_path / "elsewhere.tif",
        np.array([[2]], dtype=np.uint8),
        west=X0 + 5000.0,
        north=Y0 + 5020.0,
        cell=20.0,
    )

    with pytest.raises(InputDataError) as invalid:
        build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=wrong)
    with pytest.raises(InputDataError) as missing:
        build(tmp_path, dem, rain, landcover_file=bdot, hsg_file=elsewhere)

    assert invalid.value.details["reason"] == "invalid_hsg"
    assert (invalid.value.details["cells"], invalid.value.details["value"]) == (16, 7)
    assert missing.value.details["reason"] == "cn_gaps"
    assert "soil raster" in str(missing.value)
    assert not (tmp_path / "model").exists()  # nothing reached the output directory


def test_a_land_cover_file_and_a_class_table_that_cannot_be_used_are_refused(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    other = tmp_path / "other.gpkg"
    add_layer(other, "OT_BUBD_A", [box(X0, Y0, X0 + 5, Y0 + 5)], KODKST=["110"])
    table = tmp_path / "classes.csv"
    table.write_text("class,manning_n\nlake,0.03\n", encoding="utf-8")
    fine = tmp_path / "fine.gpkg"
    add_layer(fine, "OT_PTLZ_A", [box(X0, Y0, X0 + 40, Y0 + 20)])

    assert (
        reason_of(lambda: build(tmp_path, dem, rain, landcover_file=other))
        == "landcover_layers_missing"
    )
    assert (
        reason_of(
            lambda: build(tmp_path, dem, rain, landcover_file=fine, classes_file=table)
        )
        == "invalid_classes_table"
    )
    with pytest.raises(NotFoundError):
        build(tmp_path, dem, rain, landcover_file=tmp_path / "gone.gpkg")
    assert not (tmp_path / "model").exists()


def test_check_plans_the_land_cover_and_reads_what_a_run_would_read(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    plan = build_model(
        dem_file=[dem],
        dx_m=5.0,
        rain_file=rain,
        landcover_file=bdot,
        hsg_file=hsg,
        default_hsg="C",
        building_raise_m=3.0,
        output_dir=tmp_path / "model",
        check=True,
    )

    assert isinstance(plan, PlanDocument)
    assert sorted(t["name"] for t in plan.targets) == sorted(ALL_FILES)
    step = next(s for s in plan.steps if s.startswith("paint the land cover"))
    assert str(bdot) in step and "the shipped class values" in step
    assert str(hsg) in step and "group C where it has none" in step
    assert "raise the cells under roofs by 3 m" in step
    assert not (tmp_path / "model").exists()


def test_the_plan_names_what_makes_the_curve_number_and_which_values_are_replaced(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path, hsg: Path
) -> None:
    table = tmp_path / "classes.csv"
    table.write_text("class,manning_n\nforest,0.2\nwater,0.03\n", encoding="utf-8")

    def step(**options: Any) -> str:
        plan = build_model(
            dem_file=[dem],
            dx_m=5.0,
            rain_file=rain,
            landcover_file=bdot,
            output_dir=tmp_path / "model",
            check=True,
            **options,
        )
        assert isinstance(plan, PlanDocument)
        return next(s for s in plan.steps if s.startswith("paint the land cover"))

    assert step().endswith("into Manning n")  # no soil group: no curve number
    assert step(hsg_file=hsg).endswith(
        f"with the soil groups of {hsg}, into the curve number"
    )
    assert step(default_hsg="B").endswith(
        "with soil group B everywhere, into the curve number"
    )
    assert f"the class values of {table} (2 replaced)" in step(classes_file=table)


def test_check_fails_on_a_missing_file_and_on_a_class_table_a_run_would_refuse(
    tmp_path: Path, dem: Path, rain: Path, bdot: Path
) -> None:
    table = tmp_path / "classes.csv"
    table.write_text("class,manning_n\nwater,2.5\n", encoding="utf-8")

    def check(**options: Any) -> object:
        return build_model(
            dem_file=[dem],
            dx_m=5.0,
            rain_file=rain,
            output_dir=tmp_path / "model",
            check=True,
            **options,
        )

    with pytest.raises(NotFoundError):
        check(landcover_file=tmp_path / "gone.gpkg")
    with pytest.raises(NotFoundError):
        check(landcover_file=bdot, hsg_file=tmp_path / "gone.tif")
    assert reason_of(lambda: check(landcover_file=bdot, classes_file=table)) == (
        "invalid_classes_table"
    )


def test_the_command_line_takes_the_five_options_and_the_catalog_refuses_a_bad_group(
    tmp_path: Path,
    dem: Path,
    rain: Path,
    bdot: Path,
    hsg: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    base = [
        "model",
        "build",
        "--dem-file",
        str(dem),
        "--dx-m",
        "5",
        "--rain-file",
        str(rain),
    ]
    base += ["--landcover-file", str(bdot), "--output-dir", str(tmp_path / "model")]

    code = main([*base, "--hsg-file", str(hsg), "--building-raise-m", "3", "--json"])

    envelope = json.loads(capsys.readouterr().out)
    assert code == 0 and envelope["status"] == "ok"
    result = envelope["result"]
    assert result["roughness"]["source"] == "landcover"
    assert result["landcover"]["buildings"]["raise_m"] == 3.0
    assert result["infiltration"]["hsg"]["cells"]["B"] == 16
    # the provisional values are unreferenced: one notice per formula (Nogat CMP-5.1)
    unreferenced = [
        n for n in envelope["notices"] if n["code"] == "unreferenced_formula"
    ]
    assert [n["details"]["formula"] for n in unreferenced] == LANDCOVER_FORMULAS
    assert {n["level"] for n in unreferenced} == {"info"}
    assert envelope["formula_versions"] == dict(
        sorted({RETENTION.name: 1, **LANDCOVER_VERSIONS}.items())
    )

    code = main([*base, "--default-hsg", "E", "--json"])

    captured = capsys.readouterr()
    error = json.loads(captured.err.strip().splitlines()[-1])
    assert code == 2 and captured.out == ""
    assert error["details"]["reason"] == "not_allowed"
