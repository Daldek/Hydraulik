"""``model build`` with the boundaries of ``hydraulik-boundary/1`` on the toy bay."""

import json
from dataclasses import replace
from importlib import resources
from pathlib import Path
from typing import Any

import numpy as np
import pytest

pytest.importorskip("rasterio")
pytest.importorskip("geopandas")
pytest.importorskip("netCDF4")

from jsonschema import Draft202012Validator  # noqa: E402
from shapely.geometry import LineString  # noqa: E402

from hydraulik import build_model, read_results  # noqa: E402
from hydraulik.boundary.netcdf import write_boundary_file  # noqa: E402
from hydraulik.cli import main  # noqa: E402
from hydraulik.data.tables import render_rain_table  # noqa: E402
from hydraulik.documents import ModelDocument, PlanDocument  # noqa: E402
from hydraulik.engines.sfincs.inp import read_inp  # noqa: E402
from hydraulik.exceptions import HydraulikError  # noqa: E402
from hydraulik.testing import TOY_EXTENT_M, boundary_set, write_boundary  # noqa: E402

from ..synthetic import (  # noqa: E402
    read_model_array,
    toy_bay_bed_m,
    write_map,
    write_raster,
    write_vector,
)

DATUM: dict[str, Any] = {"datum_name": "PL-EVRF2007-NH", "datum_epoch": "2000.0"}
WEST, SOUTH, EAST, NORTH = TOY_EXTENT_M


@pytest.fixture
def bay(tmp_path: Path) -> dict[str, Path]:
    """The terrain of the toy bay at 50 m and a line along its northern edge."""
    xs = WEST + 25.0 + 50.0 * np.arange(40)
    ys = NORTH - 25.0 - 50.0 * np.arange(20)  # row 0 of the raster is the north
    x, y = np.meshgrid(xs, ys)
    dem = write_raster(
        tmp_path / "bay.tif", toy_bay_bed_m(x, y), west=WEST, north=NORTH, cell=50.0
    )
    edge = write_vector(
        tmp_path / "sea_edge.gpkg",
        LineString([(WEST - 10.0, NORTH - 10.0), (EAST + 10.0, NORTH - 10.0)]),
    )
    series = write_boundary(tmp_path / "toy.nc")
    tide = write_boundary(tmp_path / "tide.nc", "harmonic")
    return {"dem": dem, "edge": edge, "series": series, "tide": tide}


def build(tmp_path: Path, bay: dict[str, Path], **options: Any) -> ModelDocument:
    options.setdefault("boundary_file", [bay["series"]])
    options.setdefault("water_level_edge_file", bay["edge"])
    options.setdefault("output_dir", tmp_path / "model")
    for key, value in DATUM.items():
        options.setdefault(key, value)
    document = build_model(dem_file=[bay["dem"]], dx_m=50.0, **options)
    assert isinstance(document, ModelDocument)
    return document


def reason_of(call: Any) -> str:
    with pytest.raises(HydraulikError) as caught:
        call()
    return str(caught.value.details["reason"])


def _schema() -> Draft202012Validator:
    text = resources.files("hydraulik").joinpath(
        "schemas/hydraulik-model-1.schema.json"
    )
    return Draft202012Validator(json.loads(text.read_text(encoding="utf-8")))


def test_a_time_series_boundary_drives_the_sea_edge_and_the_river_for_its_span(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    document = build(tmp_path, bay)

    boundary = document.boundary
    assert boundary is not None and document.rain is None
    assert (boundary["tref"], boundary["tstart"], boundary["tstop"]) == (
        "2026-01-01T00:00:00Z",
        "2026-01-01T00:00:00Z",
        "2026-01-02T00:00:00Z",
    )
    assert boundary["water_level_edge"]["cells"] == 40  # the northern row
    assert [p["place"] for p in boundary["water_level_points"]] == [
        "sea_1",
        "sea_2",
        "sea_3",
    ]
    assert [p["place"] for p in boundary["discharge_points"]] == ["river"]
    assert boundary["constituents"] == [] and boundary["filled_values"] == 0
    assert boundary["files"][0]["datum"] == {
        "name": "PL-EVRF2007-NH",
        "epoch": "2000.0",
    }
    assert document.elevation["datum"] == boundary["files"][0]["datum"]
    model = tmp_path / "model"
    inp = read_inp(model)
    assert (inp["tref"], inp["tstart"], inp["tstop"]) == (
        "20260101 000000",
        "20260101 000000",
        "20260102 000000",
    )
    assert [inp[k] for k in ("bndfile", "bzsfile", "srcfile", "disfile")] == [
        "sfincs.bnd",
        "sfincs.bzs",
        "sfincs.src",
        "sfincs.dis",
    ]
    assert "precipfile" not in inp and "bcafile" not in inp
    bzs = (model / "sfincs.bzs").read_text().splitlines()
    assert len(bzs) == 145 and bzs[0].split()[:2] == ["0.0", "0.2000"]
    mask = read_model_array(model, "sfincs.msk", "int8")
    assert int(np.count_nonzero(mask == 2)) == 40 and np.all(mask[-1] == 2)
    assert not any(n["code"] == "closed_boundary" for n in document.notices)
    _schema().validate(document.to_dict())


def test_a_tide_writes_bca_and_its_mean_level_and_starts_at_the_default_date(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    document = build(
        tmp_path, bay, boundary_file=[bay["tide"]], end="2000-01-01T12:00:00Z"
    )

    boundary = document.boundary
    assert boundary is not None
    assert boundary["constituents"] == ["M2", "S2", "K1", "O1"]
    assert boundary["tref"] == "2000-01-01T00:00:00Z"
    assert "default_start" in [n["code"] for n in document.notices]
    model = tmp_path / "model"
    assert (model / "sfincs.bca").read_text().count("[forcing]") == 3
    assert (model / "sfincs.bzs").read_text().splitlines() == [
        "       0.0     0.2000     0.2500     0.3000",
        "   43200.0     0.2000     0.2500     0.3000",
    ]
    assert not (model / "sfincs.src").exists()
    _schema().validate(document.to_dict())
    assert (
        reason_of(
            lambda: build(
                tmp_path, bay, boundary_file=[bay["tide"]], output_dir=tmp_path / "x"
            )
        )
        == "missing_option"
    )  # a tide alone has no end


def test_an_explicit_period_must_lie_inside_the_span_of_the_series(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    document = build(
        tmp_path, bay, start="2026-01-01T06:00:00Z", end="2026-01-01T18:00:00Z"
    )

    assert document.boundary is not None
    assert document.boundary["tref"] == "2026-01-01T06:00:00Z"
    assert read_inp(tmp_path / "model")["tstop"] == "20260101 180000"
    assert (tmp_path / "model" / "sfincs.dis").read_text().split()[0] == "0.0"
    assert (
        reason_of(
            lambda: build(
                tmp_path, bay, start="2025-12-31T00:00:00Z", output_dir=tmp_path / "x"
            )
        )
        == "out_of_range"
    )


def test_rain_and_a_boundary_start_together_and_the_rain_has_its_attribution(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    rain = tmp_path / "rain.csv"
    rain.write_text(render_rain_table(10.0, [2.0] * 6), encoding="utf-8")

    document = build(tmp_path, bay, rain_file=rain)

    assert document.rain is not None
    assert document.rain["start"] == "2026-01-01T00:00:00Z"
    assert document.rain["tstop_s"] == 86400.0
    assert document.rain["recession_min"] == 1380.0
    assert read_inp(tmp_path / "model")["precipfile"] == "sfincs.precip"
    assert (
        reason_of(
            lambda: build(
                tmp_path,
                bay,
                rain_file=rain,
                recession_min=30.0,
                output_dir=tmp_path / "x",
            )
        )
        == "option_not_applicable"
    )  # the series set the end


@pytest.mark.parametrize(
    ("datum", "reason"),
    [
        ({"datum_name": None, "datum_epoch": None}, "datum_missing"),
        ({"datum_name": "PL-KRON86-NH", "datum_epoch": "1986"}, "datum_mismatch"),
        ({"datum_name": "PL-EVRF2007-NH", "datum_epoch": None}, "missing_option"),
    ],
)
def test_the_water_level_must_be_on_the_datum_of_the_terrain(
    tmp_path: Path, bay: dict[str, Path], datum: dict[str, Any], reason: str
) -> None:
    assert reason_of(lambda: build(tmp_path, bay, **datum)) == reason


def test_boundaries_that_sfincs_cannot_take_are_refused(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    toy, tide = boundary_set(), boundary_set("harmonic")
    unknown = tmp_path / "unknown.nc"
    assert tide.harmonics is not None
    write_boundary_file(
        unknown,
        replace(
            tide,
            harmonics=replace(tide.harmonics, constituents=("M2", "S2", "K1", "2MK5")),
        ),
    )
    with_u = tmp_path / "u.nc"
    write_boundary_file(
        with_u,
        replace(
            toy, series={**toy.series, "u": np.zeros_like(toy.series["water_level"])}
        ),
    )
    outside = tmp_path / "outside.nc"
    river = replace(toy.places[3], x=EAST + 500.0)
    write_boundary_file(outside, replace(toy, places=(*toy.places[:3], river)))

    assert (
        reason_of(
            lambda: build(tmp_path, bay, boundary_file=[bay["series"], bay["tide"]])
        )
        == "mixed_water_level_kinds"
    )
    assert (
        reason_of(
            lambda: build(
                tmp_path, bay, boundary_file=[unknown], end="2000-01-02T00:00:00Z"
            )
        )
        == "constituent_unsupported"
    )
    assert reason_of(lambda: build(tmp_path, bay, boundary_file=[with_u])) == (
        "boundary_quantity_unsupported"
    )
    assert reason_of(lambda: build(tmp_path, bay, boundary_file=[outside])) == (
        "source_outside_domain"
    )
    assert not (tmp_path / "model").exists()


def test_the_options_of_the_rain_and_the_boundaries_go_together(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    toy = boundary_set()
    river_only = tmp_path / "river.nc"
    write_boundary_file(
        river_only,
        replace(
            toy,
            places=toy.places[3:],
            series={"discharge": toy.series["discharge"][:, 3:]},
            datum=None,
        ),
    )

    assert (
        reason_of(
            lambda: build_model(
                dem_file=[bay["dem"]], dx_m=50.0, output_dir=tmp_path / "m"
            )
        )
        == "missing_option"
    )  # neither rain nor a boundary
    assert reason_of(lambda: build(tmp_path, bay, water_level_edge_file=None)) == (
        "missing_option"
    )
    assert reason_of(lambda: build(tmp_path, bay, boundary_file=[river_only])) == (
        "option_not_applicable"
    )
    assert (
        reason_of(
            lambda: build(tmp_path, bay, boundary_file=[bay["series"], bay["series"]])
        )
        == "duplicate_boundary"
    )
    river = build(tmp_path, bay, boundary_file=[river_only], water_level_edge_file=None)
    assert river.boundary is not None and river.boundary["water_level_edge"] is None
    assert "closed_boundary" in [n["code"] for n in river.notices]


def test_check_plans_the_boundary_files_and_the_period_without_writing(
    tmp_path: Path, bay: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "model",
            "build",
            "--dem-file",
            str(bay["dem"]),
            "--dx-m",
            "50",
            "--boundary-file",
            str(bay["series"]),
            "--water-level-edge-file",
            str(bay["edge"]),
            "--datum-name",
            "PL-EVRF2007-NH",
            "--datum-epoch",
            "2000.0",
            "--output-dir",
            str(tmp_path / "model"),
            "--check",
            "--json",
        ]
    )

    plan = json.loads(capsys.readouterr().out)["result"]
    assert code == 0 and plan["schema"] == "hydraulik-plan/1"
    assert [t["name"] for t in plan["targets"]] == [
        "sfincs.inp",
        "sfincs.ind",
        "sfincs.msk",
        "sfincs.dep",
        "sfincs.rst",
        "sfincs.bnd",
        "sfincs.bzs",
        "sfincs.src",
        "sfincs.dis",
    ]
    assert any(
        "run from 2026-01-01T00:00:00Z" in step and "2026-01-02T00:00:00Z" in step
        for step in plan["steps"]
    )
    assert not (tmp_path / "model").exists()
    planned = build_model(
        dem_file=[bay["dem"]],
        dx_m=50.0,
        boundary_file=[bay["tide"]],
        water_level_edge_file=bay["edge"],
        end="2000-01-01T12:00:00Z",
        output_dir=tmp_path / "tide",
        check=True,
        **DATUM,
    )
    assert isinstance(planned, PlanDocument)
    assert "sfincs.bca" in [t["name"] for t in planned.targets]


def _forced_run(tmp_path: Path, **options: Any) -> Path:
    folder = tmp_path / "run"
    folder.mkdir()
    edge = np.zeros((4, 5), dtype=bool)
    edge[-1] = True
    depth = np.full((4, 5), 0.5)
    write_map(folder / "sfincs_map.nc", water_level=edge, depth=depth, **options)
    return folder


def test_a_run_forced_at_its_boundary_raises_no_residual_flag_and_says_why(
    tmp_path: Path,
) -> None:
    run = _forced_run(
        tmp_path,
        inputs={"srcfile": "sfincs.src", "precipfile": "none"},
        with_rain=False,
    )

    document = read_results(run_dir=run)
    body = document.to_dict()

    assert body["balance"]["forcing"] == ["water_level", "discharge"]
    assert body["balance"]["flags"] == [] and body["balance"]["rain_m3"] == 0.0
    assert "boundary_forcing" in [n["code"] for n in document.notices]


def test_rain_on_a_forced_run_is_still_checked_against_the_file(
    tmp_path: Path,
) -> None:
    run = _forced_run(tmp_path, inputs={"precipfile": "sfincs.precip"})

    body = read_results(run_dir=run, expected_rain_mm=60.0).to_dict()

    assert body["balance"]["forcing"] == ["water_level"]
    assert body["balance"]["flags"] == ["rain_mismatch"]  # no balance_residual


def test_the_sea_starts_at_its_first_level_and_a_polder_behind_a_dike_dry(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    x, y = np.meshgrid(
        WEST + 25.0 + 50.0 * np.arange(40), NORTH - 25.0 - 50.0 * np.arange(20)
    )
    bed = toy_bay_bed_m(x, y)
    bed[14] = 3.0  # a dike across the bay, and south of it a polder
    bed[15:] = -2.0
    write_raster(bay["dem"], bed, west=WEST, north=NORTH, cell=50.0)
    toy = boundary_set()
    sea_only = replace(
        toy,
        places=toy.places[:3],
        series={"water_level": toy.series["water_level"][:, :3]},
    )
    write_boundary_file(tmp_path / "sea.nc", sea_only)

    document = build(tmp_path, bay, boundary_file=[tmp_path / "sea.nc"])

    model = tmp_path / "model"
    assert read_inp(model)["rstfile"] == "sfincs.rst"
    # as read_binary_restart_file of SFINCS v2.4.1 reads it: marker, 3, marker,
    # marker, the levels, marker
    data = (model / "sfincs.rst").read_bytes()
    assert np.frombuffer(data[:16], dtype=np.int32).tolist() == [4, 3, 4, 40 * 20 * 4]
    level = np.frombuffer(data[16:-4], dtype=np.float32).reshape(40, 20).T
    z = read_model_array(model, "sfincs.dep", "float32")
    # 0.20, 0.25 and 0.30 m at the points in the west, the middle and the east
    first = np.repeat([0.20, 0.25, 0.30], [10, 20, 10]).astype(np.float32)
    sea = z < first
    sea[:6] = False  # the polder and the dike
    assert np.all(level[sea] == np.broadcast_to(first, z.shape)[sea])
    assert np.all(level[~sea] == z[~sea])  # dry, the polder too
    assert document.boundary is not None
    assert document.boundary["initial_level"] == {
        "level_min_m": pytest.approx(0.20),
        "level_max_m": pytest.approx(0.30),
        "wet_cells": int(sea.sum()),
        "dry_cells_below": 200,
    }
    _schema().validate(document.to_dict())


def test_a_water_level_point_far_from_the_model_is_a_warning(
    tmp_path: Path, bay: dict[str, Path]
) -> None:
    near = build(tmp_path, bay)
    boundary = boundary_set()
    swapped = replace(
        boundary,
        places=tuple(
            replace(p, x=p.y, y=p.x) if p.name == "sea_2" else p
            for p in boundary.places
        ),
    )
    write_boundary_file(tmp_path / "swapped.nc", swapped)

    far = build(
        tmp_path,
        bay,
        boundary_file=[tmp_path / "swapped.nc"],
        output_dir=tmp_path / "far",
    )

    assert "boundary_points_far" not in [n["code"] for n in near.notices]
    warning = next(n for n in far.notices if n["code"] == "boundary_points_far")
    assert warning["level"] == "warning" and "1 of 3" in warning["message"]
    assert "sea_2" in warning["message"]
