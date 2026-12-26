"""Domain documents validate against the schemas shipped in the package (AGI-4.1)."""

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from hydraulik import (
    build_boundary,
    build_model,
    build_rainfall,
    download_terrain,
    read_boundary,
    render_guide,
    run_network,
    show_config,
)
from hydraulik.catalog.commands import COMMANDS
from hydraulik.documents import PlanDocument, to_jsonable
from hydraulik.output import plan_directory

SCHEMAS = resources.files("hydraulik").joinpath("schemas")


def _schema(name: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(
        SCHEMAS.joinpath(f"{name}.schema.json").read_text(encoding="utf-8")
    )
    return document


def _names() -> list[str]:
    return sorted(
        item.name.removesuffix(".schema.json")
        for item in SCHEMAS.iterdir()
        if item.name.endswith(".schema.json")
    )


@pytest.mark.parametrize("name", _names())
def test_schema_is_a_valid_json_schema_whose_title_matches_its_file(name: str) -> None:
    schema = _schema(name)

    Draft202012Validator.check_schema(schema)
    assert schema["title"].replace("/", "-") == name


def test_every_result_schema_of_the_catalog_has_a_file_or_is_vendored() -> None:
    # commands-1 and command-list-1 of Nogat, AGI-4.1
    vendored = {"hydraulik-commands/1", "hydraulik-command-list/1"}

    for command in COMMANDS:
        schema = command.result_schema
        assert schema in vendored or schema.replace("/", "-") in _names(), schema


@pytest.mark.parametrize("exists", [False, True])
def test_config_document_validates(
    exists: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "models"
    if exists:
        (root / "kamiennik").mkdir(parents=True)
        (root / "kamiennik" / "sfincs.inp").write_text("tref = 0\n", encoding="utf-8")
    monkeypatch.setenv("HYDRAULIK_ROOT", str(root))

    document = show_config().to_dict()

    Draft202012Validator(_schema("hydraulik-config-1")).validate(document)
    assert document["store"]["exists"] is exists


@pytest.mark.parametrize("fmt", ["agents", "llms", "agents-md-block"])
def test_guide_document_validates(fmt: str) -> None:
    document = render_guide(format=fmt).to_dict()  # type: ignore[arg-type]

    Draft202012Validator(_schema("hydraulik-guide-1")).validate(document)


def test_plan_document_validates_with_and_without_conflicts(tmp_path: Any) -> None:
    (tmp_path / "a.json").write_text("x", encoding="utf-8")
    for names in (["b.json"], ["a.json"]):
        plan = PlanDocument.from_write_plan(plan_directory(tmp_path, names))

        Draft202012Validator(_schema("hydraulik-plan-1")).validate(plan.to_dict())


def test_rain_document_validates_for_a_given_and_a_pmaxtp_depth(tmp_path: Any) -> None:
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "rain"
    validator = Draft202012Validator(_schema("hydraulik-rain-1"))
    given = build_rainfall(
        hyetograph_type="beta",
        total_mm=30.0,
        duration_min=60.0,
        output=tmp_path / "a.csv",
    )
    pmaxtp = build_rainfall(
        hyetograph_type="block",
        pmaxtp_file=fixture / "pmaxtp_fetch.json",
        probability_percent=10,
        duration_min=60.0,
        output=tmp_path / "b.csv",
    )
    converted = build_rainfall(
        hyetograph_file=fixture / "hyetograph_beta.json", output=tmp_path / "c.csv"
    )
    euler = build_rainfall(
        hyetograph_type="euler_ii",
        pmaxtp_file=fixture / "pmaxtp_fetch.json",
        probability_percent=10,
        duration_min=60.0,
        timestep_min=15.0,
        output=tmp_path / "d.csv",
    )

    for document in (given, pmaxtp, converted, euler):
        validator.validate(document.to_dict())


def test_boundary_documents_of_build_and_read_validate(tmp_path: Any) -> None:
    from hydraulik.testing import write_boundary

    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "boundary"
    validator = Draft202012Validator(_schema("hydraulik-boundary-1"))
    place: dict[str, Any] = {"name": "sea", "x": 501000.0, "y": 601000.0}
    series = build_boundary(
        hydrograph_file=fixture / "hydrolog_node-hydrograph_J2.csv",
        start="2026-01-01T00:00:00Z",
        crs="EPSG:2180",
        output=tmp_path / "river.nc",
        **place,
    )
    harmonic = build_boundary(
        harmonics_file=fixture / "oceanolog_tide_harmonics_envelope.json",
        datum_epoch="2000.0",
        datum_shift_file=fixture / "oceanolog_sealevel_datum.json",
        crs="EPSG:4326",
        output=tmp_path / "tide.nc",
        **{**place, "x": 12.103, "y": 54.18},
    )
    read = read_boundary(boundary_file=tmp_path / "tide.nc")
    bay = read_boundary(boundary_file=write_boundary(tmp_path / "bay.nc"))

    for document in (series, harmonic, read, bay):
        validator.validate(document.to_dict())


def test_swmm_document_validates(tmp_path: Any) -> None:
    pytest.importorskip("pyswmm")
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "swmm"
    (tmp_path / "q.csv").write_text(
        "time_min,discharge_m3s\n0,0.02\n3,0.02\n", encoding="utf-8"
    )

    document = run_network(
        network_file=fixture / "network_chain.csv",
        inflow_file=tmp_path / "q.csv",
        inflow_node="J1",
        output_dir=tmp_path / "swmm",
    )

    Draft202012Validator(_schema("hydraulik-swmm-1")).validate(document.to_dict())


def test_model_document_validates_with_every_optional_input(tmp_path: Any) -> None:
    pytest.importorskip("rasterio")
    pytest.importorskip("geopandas")
    import numpy as np
    from shapely.geometry import LineString, box

    from ..synthetic import add_layer, write_codes, write_raster, write_vector

    ground = write_raster(
        tmp_path / "dem.tif", np.full((20, 40), 5.0), west=362000.0, north=504020.0
    )
    cn = write_raster(
        tmp_path / "cn.tif", np.full((20, 20), 80.0), west=362000.0, north=504020.0
    )
    outlet = write_vector(
        tmp_path / "outlet.gpkg",
        LineString([(362000.0, 504000.5), (362040.0, 504000.5)]),
    )
    stations = tmp_path / "stations.csv"
    stations.write_text("name,x_m,y_m\nlow,362002.5,504002.5\n", encoding="utf-8")
    rain = tmp_path / "rain.csv"
    rain.write_text("time_min,depth_mm\n5,1.0\n10,2.0\n", encoding="utf-8")
    validator = Draft202012Validator(_schema("hydraulik-model-1"))

    minimal = build_model(
        dem_file=[ground], dx_m=5.0, rain_file=rain, output_dir=tmp_path / "minimal"
    )
    full = build_model(
        dem_file=[ground],
        dx_m=5.0,
        rain_file=rain,
        curve_number_file=cn,
        outlet_file=outlet,
        observation_points_file=stations,
        bbox=[362000.0, 504000.0, 362040.0, 504020.0],
        crs="EPSG:2180",
        output_dir=tmp_path / "full",
    )
    bdot = tmp_path / "bdot10k.gpkg"
    add_layer(bdot, "OT_PTLZ_A", [box(362000.0, 504000.0, 362020.0, 504020.0)])
    add_layer(
        bdot,
        "OT_PTTR_A",
        [box(362020.0, 504000.0, 362040.0, 504020.0)],
        RODZAJ=["inne"],  # a value the mapping lacks: an entry of `unmapped`
    )
    add_layer(bdot, "OT_BUBD_A", [box(362000.0, 504000.0, 362010.0, 504010.0)])
    # no column of the kind: an entry of `unmapped` with the value null
    add_layer(bdot, "OT_PTNZ_A", [box(362030.0, 504000.0, 362040.0, 504010.0)])
    soil = write_codes(
        tmp_path / "hsg.tif",
        np.array([[2]], dtype=np.uint8),
        west=362000.0,
        north=504020.0,
        cell=20.0,
    )
    painted = build_model(
        dem_file=[ground],
        dx_m=5.0,
        rain_file=rain,
        landcover_file=bdot,
        hsg_file=soil,
        default_hsg="C",
        building_raise_m=3.0,
        output_dir=tmp_path / "painted",
    )
    without_soil = build_model(
        dem_file=[ground],
        dx_m=5.0,
        rain_file=rain,
        landcover_file=bdot,
        output_dir=tmp_path / "bare",
    )

    for document in (minimal, full, painted, without_soil):
        validator.validate(document.to_dict())


def test_terrain_document_and_its_plans_validate(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ..fake_kartograf import install, use

    box = [361500.0, 504000.0, 363000.0, 505500.0]
    error = {"code": "source_unavailable", "message": "the source is down"}
    terrain = Draft202012Validator(_schema("hydraulik-terrain-1"))
    plan = Draft202012Validator(_schema("hydraulik-plan-1"))

    program = install(tmp_path, monkeypatch, errors={"soil hsg": error})
    use(monkeypatch, program)
    whole = download_terrain(bbox=box, crs="EPSG:2180", output_dir=tmp_path / "whole")
    planned = download_terrain(
        bbox=box, crs="EPSG:2180", output_dir=tmp_path / "plan", check=True
    )
    program = install(tmp_path, monkeypatch, plain=False)
    use(monkeypatch, program)
    blocked = download_terrain(
        bbox=box, crs="EPSG:2180", output_dir=tmp_path / "blocked", check=True
    )

    terrain.validate(whole.to_dict())  # partial: one product failed
    plan.validate(planned.to_dict())
    plan.validate(blocked.to_dict())  # a blocker with reason engine_incompatible


def test_a_missing_number_is_null_and_never_nan() -> None:
    # Nogat DAT-6.3: JSON has neither NaN nor an infinity.
    values = {"a": float("nan"), "b": [float("inf"), 1.0]}

    assert to_jsonable(values) == {"a": None, "b": [None, 1.0]}
