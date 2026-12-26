"""``model build``: rasters on the grid, the domain, roughness, infiltration, outlet."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray

pytest.importorskip("rasterio")
pytest.importorskip("geopandas")

from shapely.geometry import LineString, Point, box  # noqa: E402

from hydraulik import build_model, run_command  # noqa: E402
from hydraulik.attribution import PMAXTP  # noqa: E402
from hydraulik.cli import main  # noqa: E402
from hydraulik.data.tables import render_rain_table  # noqa: E402
from hydraulik.documents import ModelDocument, PlanDocument  # noqa: E402
from hydraulik.engines.sfincs.inp import precip_depth_mm, read_inp  # noqa: E402
from hydraulik.exceptions import (  # noqa: E402
    ConflictError,
    HydraulikError,
    InputDataError,
    InvalidInputError,
    MissingDependencyError,
    NotFoundError,
    UnsupportedError,
)

from ..synthetic import (  # noqa: E402
    read_model_array,
    write_raster,
    write_vector,
)

Float = NDArray[np.float64]
X0, Y0 = 362000.0, 504000.0  # south-west corner of the test terrain [m], EPSG:2180


def plane(
    rows: int = 20, columns: int = 40, *, west: float = X0, cell: float = 1.0
) -> Float:
    """Terrain z = 0.1 (x - X0) + 0.2 (y - Y0) at the source cell centres, north-up."""
    north = Y0 + rows * cell
    xs = west + (np.arange(columns) + 0.5) * cell
    ys = north - (np.arange(rows) + 0.5) * cell
    x, y = np.meshgrid(xs, ys)
    result: Float = 0.1 * (x - X0) + 0.2 * (y - Y0)
    return result


@pytest.fixture
def rain(tmp_path: Path) -> Path:
    """Twelve 5 min steps of 2.5 mm: 30 mm in an hour."""
    path = tmp_path / "rain.csv"
    path.write_text(render_rain_table(5.0, [2.5] * 12), encoding="utf-8")
    return path


@pytest.fixture
def dem(tmp_path: Path) -> Path:
    """A 40 m x 20 m terrain of 1 m cells that rises to the east and the north."""
    return write_raster(tmp_path / "dem.tif", plane(), west=X0, north=Y0 + 20.0)


def build(tmp_path: Path, dem: Path, rain: Path, **options: Any) -> ModelDocument:
    options.setdefault("dx_m", 5.0)
    options.setdefault("output_dir", tmp_path / "model")
    document = build_model(dem_file=[dem], rain_file=rain, **options)
    assert isinstance(document, ModelDocument)
    return document


def reason_of(call: Any) -> str:
    with pytest.raises(HydraulikError) as caught:
        call()
    return str(caught.value.details["reason"])


def test_a_fine_terrain_is_averaged_onto_a_grid_aligned_to_the_cell_size(
    tmp_path: Path, rain: Path
) -> None:
    # the terrain starts 1 m inside the first cell: the corner snaps to a multiple of 5
    shifted = write_raster(
        tmp_path / "shifted.tif",
        plane(20, 39, west=X0 + 1.0),
        west=X0 + 1.0,
        north=Y0 + 20.0,
    )

    document = build(tmp_path, shifted, rain)

    grid = document.grid
    assert (grid["x0_m"], grid["y0_m"], grid["columns"], grid["rows"]) == (
        X0,
        Y0,
        8,
        4,
    )
    z = read_model_array(tmp_path / "model", "sfincs.dep", "float32")
    rows, columns = np.indices((4, 8))
    expected = 0.1 * (2.5 + 5 * columns) + 0.2 * (2.5 + 5 * rows)
    # row 0 is the south edge, the lowest; the first column is only partly covered
    assert z[:, 1:] == pytest.approx(expected[:, 1:], abs=1e-4)
    assert z[0, 1] < z[3, 1] and z[0, 1] < z[0, 6]
    assert document.elevation["sources"][0]["resampling"] == "average"
    assert document.elevation["sources"][0]["cell_size_m"] == 1.0


def test_a_rain_with_provider_data_gives_the_model_its_attribution_file(
    tmp_path: Path, dem: Path
) -> None:
    attributed = tmp_path / "pmaxtp_rain.csv"
    attributed.write_text(render_rain_table(5.0, [2.5] * 12, PMAXTP), encoding="utf-8")

    document = build(tmp_path, dem, attributed)

    lines = (tmp_path / "model" / "ATTRIBUTION.txt").read_text(encoding="utf-8")
    assert lines.splitlines() == [*PMAXTP.lines, *PMAXTP.notice]
    assert document.attribution == list(PMAXTP.lines)
    assert document.terms_notice == list(PMAXTP.notice)
    assert document.rain is not None and document.rain["total_mm"] == pytest.approx(
        30.0
    )


def test_an_attribution_file_already_there_is_merged_into_without_force(
    tmp_path: Path, dem: Path
) -> None:
    station = (
        "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – "
        "Państwowy Instytut Badawczy\n"
        "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations\n"
    )
    model = tmp_path / "model"
    model.mkdir()
    (model / "ATTRIBUTION.txt").write_text(station, encoding="utf-8")
    attributed = tmp_path / "pmaxtp_rain.csv"
    attributed.write_text(render_rain_table(5.0, [2.5] * 12, PMAXTP), encoding="utf-8")

    document = build(tmp_path, dem, attributed)

    lines = (model / "ATTRIBUTION.txt").read_text(encoding="utf-8").splitlines()
    s, rd = station.splitlines()
    assert lines == [s, *PMAXTP.lines, rd, *PMAXTP.notice]
    assert [Path(f["path"]).name for f in document.files][-1] == "ATTRIBUTION.txt"
    assert document.files[-1]["status"] == "replaced"
    # a second build adds nothing, so the file is not written again
    again = build(tmp_path, dem, attributed, force=True)
    assert "ATTRIBUTION.txt" not in [Path(f["path"]).name for f in again.files]


def test_a_file_from_before_eco_065_is_rewritten_without_the_retired_lines(
    tmp_path: Path, dem: Path
) -> None:
    # the same PMAXTP lines as the rain brings, with N and the old form of RK
    stored = "".join(f"{line}\n" for line in PMAXTP.lines) + (
        "Dane IMGW-PIB można wykorzystywać nieodpłatnie do celów prywatnych "
        "(niezarobkowych). Wykorzystanie w działalności gospodarczej, na stronach z "
        "reklamami lub do celów wymienionych w regulaminie (m.in. planowanie w "
        "gospodarowaniu wodami, art. 317 Prawa wodnego) wymaga umowy z IMGW-PIB.\n"
        "Regulamin: https://klimat.imgw.pl/opady-maksymalne\n"
    )
    model = tmp_path / "model"
    model.mkdir()
    (model / "ATTRIBUTION.txt").write_text(stored, encoding="utf-8")
    attributed = tmp_path / "pmaxtp_rain.csv"
    attributed.write_text(render_rain_table(5.0, [2.5] * 12, PMAXTP), encoding="utf-8")

    document = build(tmp_path, dem, attributed)

    lines = (model / "ATTRIBUTION.txt").read_text(encoding="utf-8").splitlines()
    assert lines == [
        *PMAXTP.lines,
        "Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne",
    ]
    assert document.files[-1]["status"] == "replaced"
    assert document.terms_notice == list(PMAXTP.notice)


def test_a_rain_without_provider_data_writes_no_attribution(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    document = build(tmp_path, dem, rain)

    assert not (tmp_path / "model" / "ATTRIBUTION.txt").exists()
    assert document.attribution == [] and document.terms_notice == []


def test_a_coarser_terrain_is_interpolated_not_averaged(
    tmp_path: Path, rain: Path
) -> None:
    coarse = write_raster(
        tmp_path / "coarse.tif",
        plane(2, 4, cell=10.0),
        west=X0,
        north=Y0 + 20.0,
        cell=10.0,
    )

    document = build(tmp_path, coarse, rain)

    source = document.elevation["sources"][0]
    assert (source["resampling"], source["cell_size_m"]) == ("bilinear", 10.0)
    assert document.grid["active_cells"] == 32


def test_the_domain_is_where_the_terrain_has_data(tmp_path: Path, rain: Path) -> None:
    values = plane()
    values[:, 10:20] = np.nan  # two grid columns (x from 10 to 20 m) have no data
    dem = write_raster(tmp_path / "dem.tif", values, north=Y0 + 20.0)

    document = build(tmp_path, dem, rain)

    assert document.grid["active_cells"] == 24
    mask = read_model_array(tmp_path / "model", "sfincs.msk", "int8")
    assert np.isnan(mask[:, 2:4]).all() and (mask[:, [0, 1, 4]] == 1).all()
    assert document.domain == {"source": "dem"}


def test_a_rectangle_or_polygon_over_a_hole_of_the_terrain_is_an_error(
    tmp_path: Path, rain: Path
) -> None:
    values = plane()
    values[:, 10:20] = np.nan
    dem = write_raster(tmp_path / "dem.tif", values, north=Y0 + 20.0)

    with pytest.raises(InputDataError) as caught:
        build(tmp_path, dem, rain, bbox=[X0, Y0, X0 + 40, Y0 + 20], crs="EPSG:2180")

    assert caught.value.details["reason"] == "dem_gaps"
    assert caught.value.details["cells"] == 8
    assert not (tmp_path / "model").exists()


def test_a_polygon_keeps_the_cells_whose_centre_is_inside_it(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    polygon = write_vector(
        tmp_path / "domain.gpkg",
        box(X0 + 7, Y0 + 3, X0 + 33, Y0 + 17),
        layer="catchment",
    )

    document = build(tmp_path, dem, rain, geometry=polygon, layer="catchment")

    grid = document.grid
    assert (grid["x0_m"], grid["y0_m"], grid["columns"], grid["rows"]) == (
        X0 + 5,
        Y0,
        6,
        4,
    )
    assert grid["active_cells"] == 12  # centres at x 7.5 .. 32.5, y 7.5 and 12.5
    mask = read_model_array(tmp_path / "model", "sfincs.msk", "int8")
    assert np.isnan(mask[[0, 3]]).all() and (mask[1:3] == 1).all()
    assert document.domain["source"] == "geometry"


def test_a_rectangle_in_another_crs_is_reprojected_to_the_crs_of_the_model(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    pyproj = pytest.importorskip("pyproj")
    lon_min, lat_min, lon_max, lat_max = pyproj.Transformer.from_crs(
        "EPSG:2180", "EPSG:4326", always_xy=True
    ).transform_bounds(X0 + 10, Y0 + 5, X0 + 30, Y0 + 15)

    document = build(
        tmp_path, dem, rain, bbox=[lon_min, lat_min, lon_max, lat_max], crs="EPSG:4326"
    )

    grid = document.grid
    assert grid["epsg"] == 2180
    assert grid["x0_m"] <= X0 + 10 and grid["x0_m"] + grid["columns"] * 5 >= X0 + 30
    assert grid["active_cells"] >= 8  # the 20 m x 10 m rectangle is 8 cells of 5 m
    assert document.domain["crs"] == "EPSG:4326"


def test_the_first_terrain_wins_and_the_next_ones_fill_what_it_leaves(
    tmp_path: Path, rain: Path
) -> None:
    first = write_raster(
        tmp_path / "a.tif", np.full((20, 20), 10.0), west=X0, north=Y0 + 20.0
    )
    second = write_raster(
        tmp_path / "b.tif", np.full((20, 40), 20.0), west=X0, north=Y0 + 20.0
    )

    document = build_model(
        dem_file=[first, second],
        dx_m=5.0,
        rain_file=rain,
        output_dir=tmp_path / "model",
    )

    assert isinstance(document, ModelDocument)
    z = read_model_array(tmp_path / "model", "sfincs.dep", "float32")
    assert (z[:, :4] == 10.0).all() and (z[:, 4:] == 20.0).all()
    assert [s["cells"] for s in document.elevation["sources"]] == [16, 16]


def test_a_terrain_without_a_crs_or_in_degrees_is_refused(
    tmp_path: Path, rain: Path
) -> None:
    bare = write_raster(tmp_path / "bare.tif", plane(), epsg=None, north=Y0 + 20.0)
    degrees = write_raster(
        tmp_path / "deg.tif", plane(), epsg=4326, west=17.0, north=52.0, cell=0.0001
    )

    def attempt(path: Path) -> str:
        return reason_of(lambda: build(tmp_path, path, rain))

    assert attempt(bare) == "crs_missing"
    assert attempt(degrees) == "crs_not_supported"
    with pytest.raises(UnsupportedError):
        build(tmp_path, degrees, rain)


def test_manning_is_uniform_by_default_a_number_or_a_raster(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    default = build(tmp_path, dem, rain)
    assert read_inp(tmp_path / "model")["manning"] == "0.04"
    assert not (tmp_path / "model" / "sfincs.man").exists()
    assert [n["code"] for n in default.notices if n["code"] == "manning_default"]

    number = build(tmp_path, dem, rain, manning_n=0.06, output_dir=tmp_path / "m2")
    assert read_inp(tmp_path / "m2")["manning"] == "0.06"
    assert number.roughness == {"source": "uniform", "value_s_m13": 0.06}
    assert "manning_default" not in [n["code"] for n in number.notices]

    values = np.where(np.arange(40) < 20, 0.03, 0.09) * np.ones((20, 1))
    raster = write_raster(tmp_path / "n.tif", values, north=Y0 + 20.0)
    mapped = build(tmp_path, dem, rain, manning_file=raster, output_dir=tmp_path / "m3")
    n = read_model_array(tmp_path / "m3", "sfincs.man", "float32")
    assert (n[:, :4] == pytest.approx(0.03)) and (n[:, 4:] == pytest.approx(0.09))
    assert "manningfile" in read_inp(tmp_path / "m3")
    assert mapped.roughness["source"] == "raster"
    assert mapped.roughness["max_s_m13"] == pytest.approx(0.09)


def test_a_manning_raster_that_misses_part_of_the_domain_is_an_error(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    half = write_raster(tmp_path / "n.tif", np.full((20, 20), 0.03), north=Y0 + 20.0)

    with pytest.raises(InputDataError) as caught:
        build(tmp_path, dem, rain, manning_file=half)

    assert caught.value.details["reason"] == "manning_gaps"
    assert caught.value.details["cells"] == 16


def test_a_curve_number_or_a_retention_raster_gives_the_scs_storage(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    cn = write_raster(tmp_path / "cn.tif", np.full((20, 40), 80.0), north=Y0 + 20.0)
    retention = write_raster(
        tmp_path / "s.tif", np.full((20, 40), 50.8), north=Y0 + 20.0
    )

    by_cn = build(tmp_path, dem, rain, curve_number_file=cn)
    s = read_model_array(tmp_path / "model", "sfincs.scs", "float32")
    assert s == pytest.approx(2.5)  # S = 1000 / 80 - 10 inches
    assert by_cn.infiltration is not None
    assert by_cn.infiltration["curve_number"]["mean"] == pytest.approx(80.0)

    by_s = build(
        tmp_path, dem, rain, retention_file=retention, output_dir=tmp_path / "m2"
    )
    s = read_model_array(tmp_path / "m2", "sfincs.scs", "float32")
    assert s == pytest.approx(2.0, abs=1e-5)  # 50.8 mm is 2 inches
    assert by_s.infiltration is not None
    assert by_s.infiltration["curve_number"]["mean"] == pytest.approx(
        25400.0 / 304.8, rel=1e-4
    )
    assert "scsfile" in read_inp(tmp_path / "m2")
    # no class table, cell value or threshold of the land cover in these results
    for document in (by_cn, by_s):
        assert "unreferenced_formula" not in [n["code"] for n in document.notices]


def test_cells_without_a_curve_number_are_a_warning_and_get_no_infiltration(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    half = write_raster(tmp_path / "cn.tif", np.full((20, 20), 80.0), north=Y0 + 20.0)

    document = build(tmp_path, dem, rain, curve_number_file=half)

    s = read_model_array(tmp_path / "model", "sfincs.scs", "float32")
    assert s[:, :4] == pytest.approx(2.5)
    assert np.all(s[:, 4:] == 0.0)
    assert document.infiltration is not None
    assert document.infiltration["gap_cells"] == 16
    warning = next(n for n in document.notices if n["code"] == "cn_gaps")
    assert warning["level"] == "warning" and "16 cells" in warning["message"]


def test_a_model_without_infiltration_says_so(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    document = build(tmp_path, dem, rain)

    assert document.infiltration is None
    assert not (tmp_path / "model" / "sfincs.scs").exists()
    assert "no_infiltration" in [n["code"] for n in document.notices]


def test_a_negative_retention_or_a_raster_beside_the_domain_is_an_error(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    negative = write_raster(
        tmp_path / "s.tif", np.full((20, 40), -1.0), north=Y0 + 20.0
    )
    elsewhere = write_raster(
        tmp_path / "cn.tif", np.full((5, 5), 80.0), west=X0 + 1000.0, north=Y0 + 1005.0
    )

    assert (
        reason_of(lambda: build(tmp_path, dem, rain, retention_file=negative))
        == "outside_physical_range"
    )
    assert (
        reason_of(lambda: build(tmp_path, dem, rain, curve_number_file=elsewhere))
        == "cn_gaps"
    )


def test_the_run_lasts_the_rain_plus_the_recession(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    document = build(tmp_path, dem, rain, recession_min=30.0)

    inp = read_inp(tmp_path / "model")
    assert inp["tstop"] == "20000101 013000" and inp["dtout"] == "5400.0"
    assert document.rain is not None and document.rain["tstop_s"] == 5400.0
    assert document.rain["total_mm"] == 30.0
    assert precip_depth_mm(tmp_path / "model" / "sfincs.precip") == pytest.approx(
        30.0, abs=0.01
    )
    default = build(tmp_path, dem, rain, output_dir=tmp_path / "m2")
    assert default.rain is not None and default.rain["recession_min"] == 60.0
    assert default.rain["tstop_s"] == 7200.0


def test_an_outlet_on_the_edge_makes_outflow_cells_and_none_closes_the_boundary(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    south = write_vector(
        tmp_path / "outlet.gpkg", LineString([(X0, Y0 + 0.5), (X0 + 40, Y0 + 0.5)])
    )

    closed = build(tmp_path, dem, rain)
    open_ = build(tmp_path, dem, rain, outlet_file=south, output_dir=tmp_path / "m2")

    assert closed.outlet is None and closed.grid["outflow_cells"] == 0
    assert "closed_boundary" in [n["code"] for n in closed.notices]
    assert open_.outlet is not None and open_.grid["outflow_cells"] == 8
    mask = read_model_array(tmp_path / "m2", "sfincs.msk", "int8")
    assert (mask[0] == 3).all() and (mask[1:] == 1).all()
    assert "closed_boundary" not in [n["code"] for n in open_.notices]


def test_an_outlet_inside_or_outside_the_domain_is_refused(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    inside = write_vector(tmp_path / "in.gpkg", Point(X0 + 22.5, Y0 + 10.5))
    outside = write_vector(tmp_path / "out.gpkg", Point(X0 + 5000.0, Y0 + 5000.0))

    assert (
        reason_of(lambda: build(tmp_path, dem, rain, outlet_file=inside))
        == "outlet_not_on_edge"
    )
    assert (
        reason_of(lambda: build(tmp_path, dem, rain, outlet_file=outside))
        == "outlet_outside_domain"
    )


def test_stations_are_written_with_their_names_and_must_lie_in_the_domain(
    tmp_path: Path, rain: Path
) -> None:
    values = plane()
    values[:, 10:20] = np.nan
    dem = write_raster(tmp_path / "dem.tif", values, north=Y0 + 20.0)
    good = tmp_path / "good.csv"
    good.write_text(
        f"name,x_m,y_m\nlow,{X0 + 2.5},{Y0 + 2.5}\nhigh,{X0 + 37.5},{Y0 + 17.5}\n"
    )
    bad = tmp_path / "bad.csv"
    bad.write_text(f"name,x_m,y_m\nhole,{X0 + 12.5},{Y0 + 2.5}\n")

    document = build(tmp_path, dem, rain, observation_points_file=good)

    text = (tmp_path / "model" / "sfincs.obs").read_text()
    assert text.splitlines()[0] == f'{X0 + 2.5:.3f} {Y0 + 2.5:.3f} "low"'
    assert [p["name"] for p in document.observation_points] == ["low", "high"]
    assert "obsfile" in read_inp(tmp_path / "model")
    assert (
        reason_of(
            lambda: build(
                tmp_path,
                dem,
                rain,
                observation_points_file=bad,
                output_dir=tmp_path / "m2",
            )
        )
        == "station_outside_domain"
    )


def test_the_files_of_the_result_are_exactly_the_files_that_were_planned(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    cn = write_raster(tmp_path / "cn.tif", np.full((20, 40), 80.0), north=Y0 + 20.0)
    n = write_raster(tmp_path / "n.tif", np.full((20, 40), 0.03), north=Y0 + 20.0)
    stations = tmp_path / "s.csv"
    stations.write_text(f"name,x_m,y_m\nlow,{X0 + 2.5},{Y0 + 2.5}\n")

    plan = build_model(
        dem_file=[dem],
        dx_m=5.0,
        rain_file=rain,
        manning_file=n,
        curve_number_file=cn,
        observation_points_file=stations,
        output_dir=tmp_path / "model",
        check=True,
    )
    document = build(
        tmp_path,
        dem,
        rain,
        manning_file=n,
        curve_number_file=cn,
        observation_points_file=stations,
    )

    assert isinstance(plan, PlanDocument)
    planned = [t["name"] for t in plan.targets]
    written = [Path(f["path"]).name for f in document.files]
    assert (
        sorted(planned)
        == sorted(written)
        == sorted(p.name for p in (tmp_path / "model").iterdir())
    )
    assert len(planned) == 8


def test_check_plans_the_grid_and_writes_nothing(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    plan = build_model(
        dem_file=[dem],
        dx_m=5.0,
        rain_file=rain,
        output_dir=tmp_path / "model",
        check=True,
    )

    assert isinstance(plan, PlanDocument)
    assert "a grid of 8 x 4 cells of 5 m in EPSG:2180" in plan.steps[0]
    assert [t["action"] for t in plan.targets] == ["write"] * 5
    assert plan.blockers == [] and plan.conflicts == []
    assert not (tmp_path / "model").exists()


def test_check_names_the_missing_extra_and_a_real_run_refuses(
    tmp_path: Path, dem: Path, rain: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "hydraulik.operations._support.extra_found", lambda module: module != "rasterio"
    )

    plan = build_model(
        dem_file=[dem],
        dx_m=5.0,
        rain_file=rain,
        output_dir=tmp_path / "model",
        check=True,
    )

    assert isinstance(plan, PlanDocument)
    assert [b["reason"] for b in plan.blockers] == ["extra_missing"]
    assert not any("in EPSG:" in step for step in plan.steps)  # no grid was read
    with pytest.raises(MissingDependencyError) as caught:
        build(tmp_path, dem, rain)
    assert caught.value.details["extras"] == ["model"]


def test_existing_files_are_a_conflict_until_force_replaces_them(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    build(tmp_path, dem, rain)

    with pytest.raises(ConflictError) as caught:
        build(tmp_path, dem, rain)
    replaced = build(tmp_path, dem, rain, force=True)

    assert caught.value.details["reason"] == "output_exists"
    assert len(caught.value.details["paths"]) == 5
    assert {f["status"] for f in replaced.files} == {"replaced"}


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        (
            {"bbox": [0, 0, 1, 1], "crs": "EPSG:2180", "geometry": "a.gpkg"},
            "exclusive_options",
        ),
        ({"bbox": [0, 0, 1, 1]}, "missing_option"),
        ({"crs": "EPSG:2180"}, "option_not_applicable"),
        ({"layer": "x"}, "option_not_applicable"),
        ({"outlet_layer": "x"}, "option_not_applicable"),
        ({"manning_n": 0.03, "manning_file": "n.tif"}, "exclusive_options"),
        (
            {"curve_number_file": "cn.tif", "retention_file": "s.tif"},
            "exclusive_options",
        ),
        ({"bbox": [0, 0, 1], "crs": "EPSG:2180"}, "invalid_bbox"),
        ({"recession_min": -1.0}, "out_of_range"),
        ({"hsg_file": "s.tif"}, "option_not_applicable"),
        ({"default_hsg": "C"}, "option_not_applicable"),
        ({"classes_file": "c.csv"}, "option_not_applicable"),
        ({"building_raise_m": 2.0}, "option_not_applicable"),
        ({"landcover_file": "b.gpkg", "manning_n": 0.03}, "exclusive_options"),
        ({"landcover_file": "b.gpkg", "manning_file": "n.tif"}, "exclusive_options"),
        (
            {
                "landcover_file": "b.gpkg",
                "hsg_file": "s.tif",
                "curve_number_file": "cn.tif",
            },
            "exclusive_options",
        ),
        (
            {
                "landcover_file": "b.gpkg",
                "default_hsg": "C",
                "retention_file": "s.tif",
            },
            "exclusive_options",
        ),
        ({"landcover_file": "b.gpkg", "default_hsg": "E"}, "not_allowed"),
        ({"landcover_file": "b.gpkg", "building_raise_m": -1.0}, "out_of_range"),
    ],
)
def test_options_that_do_not_go_together_are_refused_before_a_file_is_read(
    tmp_path: Path, options: dict[str, Any], reason: str
) -> None:
    def call() -> object:
        return build_model(
            dem_file=["missing.tif"],
            dx_m=5.0,
            rain_file="rain.csv",
            output_dir=tmp_path / "model",
            **options,
        )

    with pytest.raises(InvalidInputError) as caught:
        call()

    assert caught.value.details["reason"] == reason


def test_a_rectangle_with_inverted_corners_and_a_grid_too_large_are_refused(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    inverted = reason_of(
        lambda: build(
            tmp_path, dem, rain, bbox=[X0 + 10, Y0, X0, Y0 + 5], crs="EPSG:2180"
        )
    )
    huge = reason_of(
        lambda: build(
            tmp_path, dem, rain, dx_m=1.0, bbox=[0.0, 0.0, 1e6, 1e6], crs="EPSG:2180"
        )
    )
    bad_crs = reason_of(
        lambda: build(tmp_path, dem, rain, bbox=[0.0, 0.0, 1.0, 1.0], crs="not a crs")
    )

    assert (inverted, huge, bad_crs) == (
        "invalid_bbox",
        "grid_too_large",
        "invalid_crs",
    )


def test_a_bbox_and_a_polygon_exclude_each_other_in_the_catalog_too(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        run_command(
            "model build",
            dem_file=[str(dem)],
            dx_m=5.0,
            rain_file=str(rain),
            output_dir=str(tmp_path / "m"),
            bbox=[X0, Y0, X0 + 5, Y0 + 5],
            crs="EPSG:2180",
            geometry="a.gpkg",
        )

    assert caught.value.details["reason"] == "exclusive_options"


def test_the_command_line_builds_a_model_and_names_a_missing_file(
    tmp_path: Path, dem: Path, rain: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "model"

    code = main(
        [
            "model",
            "build",
            "--dem-file",
            str(dem),
            "--dx-m",
            "5",
            "--rain-file",
            str(rain),
            "--output-dir",
            str(out),
            "--json",
        ]
    )

    envelope = json.loads(capsys.readouterr().out)
    assert code == 0 and envelope["status"] == "ok"
    assert envelope["result"]["schema"] == "hydraulik-model/1"
    assert envelope["result"]["grid"]["rows"] == 4
    assert {n["code"] for n in envelope["notices"]} == {
        "manning_default",
        "no_infiltration",
        "closed_boundary",
    }

    code = main(
        [
            "model",
            "build",
            "--dem-file",
            str(tmp_path / "gone.tif"),
            "--dx-m",
            "5",
            "--rain-file",
            str(rain),
            "--output-dir",
            str(tmp_path / "other"),
            "--json",
        ]
    )

    captured = capsys.readouterr()
    assert code == 3 and captured.out == ""
    error = json.loads(captured.err.strip().splitlines()[-1])
    assert error["code"] == "not_found" and error["details"]["reason"] == "path_missing"
    with pytest.raises(NotFoundError):
        build(tmp_path, tmp_path / "gone.tif", rain)


def test_a_raster_with_a_system_of_heights_gives_the_same_model(
    tmp_path: Path, rain: Path
) -> None:
    # Nogat DAT-5.2: the horizontal part makes the grid, the vertical one is compared.
    plain = write_raster(tmp_path / "plain.tif", plane(20, 40))
    both = write_raster(tmp_path / "both.tif", plane(20, 40), epsg="2180+9651")

    expected = build(tmp_path, plain, rain)
    document = build(
        tmp_path,
        both,
        rain,
        output_dir=tmp_path / "other",
        datum_name="PL-EVRF2007-NH",
        datum_epoch="2000.0",
    )

    assert document.grid == expected.grid
    assert (tmp_path / "other" / "sfincs.dep").read_bytes() == (
        tmp_path / "model" / "sfincs.dep"
    ).read_bytes()


def test_rasters_of_two_systems_of_heights_are_never_joined(
    tmp_path: Path, rain: Path
) -> None:
    present = write_raster(tmp_path / "new.tif", plane(20, 40), epsg="2180+9651")
    former = write_raster(tmp_path / "old.tif", plane(20, 40), epsg="2180+9650")

    assert (
        reason_of(
            lambda: build_model(
                dem_file=[present, former],
                dx_m=5.0,
                rain_file=rain,
                output_dir=tmp_path / "model",
                check=True,
            )
        )
        == "datum_mismatch"
    )
    assert (
        reason_of(
            lambda: build(
                tmp_path, former, rain, datum_name="EPSG:9651", datum_epoch="2000.0"
            )
        )
        == "datum_mismatch"
    )


@pytest.mark.parametrize(
    ("factor", "declared"),
    [
        (100.0, {"scale": 0.01}),
        (100.0, {"unit": "cm"}),
        (1 / 0.3048, {"unit": "foot"}),
    ],
)
def test_the_scale_and_the_unit_of_a_terrain_are_applied(
    tmp_path: Path, dem: Path, rain: Path, factor: float, declared: dict[str, Any]
) -> None:
    other = write_raster(tmp_path / "o.tif", plane() * factor, west=X0, **declared)
    build(tmp_path, dem, rain)

    document = build(tmp_path, other, rain, output_dir=tmp_path / "other")

    metres = read_model_array(tmp_path / "model", "sfincs.dep", "float32")
    z = read_model_array(tmp_path / "other", "sfincs.dep", "float32")
    assert z == pytest.approx(metres, rel=1e-5)
    codes = [n["code"] for n in document.notices]
    assert ("unit_converted" in codes) == ("unit" in declared)


def test_a_unit_that_is_not_known_is_a_warning_and_another_quantity_an_error(
    tmp_path: Path, rain: Path
) -> None:
    height = write_raster(tmp_path / "h.tif", plane(), west=X0, unit="m n.p.m.")
    speed = write_raster(tmp_path / "v.tif", plane(), west=X0, unit="m/s")

    document = build(tmp_path, height, rain)

    assert "unit_not_read" in [n["code"] for n in document.notices]
    other = tmp_path / "other"
    assert reason_of(lambda: build(tmp_path, speed, rain, output_dir=other)) == (
        "unit_mismatch"
    )


@pytest.mark.parametrize("nodata", [None, float("nan"), 0.0])
def test_the_code_of_a_gap_that_a_terrain_does_not_declare_is_refused(
    tmp_path: Path, rain: Path, nodata: float | None
) -> None:
    z = plane()
    z[3, 5] = -9999.0  # one cell: the mean of a model cell would be -400 m
    broken = write_raster(tmp_path / "g.tif", z, west=X0, nodata=nodata)

    if nodata != 0.0:
        assert reason_of(lambda: build(tmp_path, broken, rain)) == "nodata_undeclared"
    fine = reason_of(lambda: build(tmp_path, broken, rain, dx_m=1.0))
    assert fine == "nodata_undeclared"


def test_a_raster_of_strickler_coefficients_is_no_manning_raster(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    raster = write_raster(tmp_path / "k.tif", np.full((20, 40), 25.0))

    assert reason_of(lambda: build(tmp_path, dem, rain, manning_file=raster)) == (
        "out_of_range"
    )


def test_a_terrain_below_zero_starts_dry(tmp_path: Path, dem: Path, rain: Path) -> None:
    polder = write_raster(tmp_path / "p.tif", plane() - 5.6, west=X0)

    build(tmp_path, dem, rain)
    build(tmp_path, polder, rain, output_dir=tmp_path / "polder")

    assert "zsini" not in read_inp(tmp_path / "model")  # every bed is above 0 m
    # SFINCS starts a cell at the higher of its bed and zsini, 0 m when not given
    lowest = read_model_array(tmp_path / "polder", "sfincs.dep", "float32").min()
    assert float(read_inp(tmp_path / "polder")["zsini"]) <= lowest < 0.0


def write_sections(path: Path, **lines: list[tuple[float, float]]) -> Path:
    import geopandas
    from shapely.geometry import LineString

    frame = geopandas.GeoDataFrame(
        {"name": list(lines)},
        geometry=[LineString(line) for line in lines.values()],
        crs="EPSG:2180",
    )
    frame.to_file(path)
    return path


def test_cross_sections_and_output_intervals_reach_the_model(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    sections = write_sections(
        tmp_path / "s.gpkg", upper=[(X0 + 12.5, Y0 + 20), (X0 + 12.5, Y0)]
    )

    document = build(
        tmp_path,
        dem,
        rain,
        cross_sections_file=sections,
        map_interval_min=30.0,
        maxima_interval_min=60.0,
        series_interval_s=5.0,
    )

    # along the centres of a column: moved off them by 0.13 and 0.07 of a cell
    assert (tmp_path / "model" / "sfincs.crs").read_text().splitlines() == [
        '"upper"',
        "2 2",
        f"{X0 + 12.5 + 0.65:.3f} {Y0 + 20.35:.3f}",
        f"{X0 + 12.5 + 0.65:.3f} {Y0 + 0.35:.3f}",
    ]
    inp = read_inp(tmp_path / "model")
    assert inp["crsfile"] == "sfincs.crs"
    assert (float(inp["dtout"]), float(inp["dtmaxout"])) == (1800.0, 3600.0)
    assert document.cross_sections == ["upper"]
    assert float(inp["dthisout"]) == 5.0
    assert document.output == {
        "map_interval_s": 1800.0,
        "maxima_interval_s": 3600.0,
        "series_interval_s": 5.0,
    }


def test_a_cross_section_stays_off_the_centres_in_large_coordinates(
    tmp_path: Path, rain: Path
) -> None:
    import geopandas
    from shapely.geometry import LineString

    # PL-2000: SFINCS reads 5 600 000 m to 0.5 m, which would undo 0.07 of a cell of 2 m
    x0, y0 = 5_500_000.0, 5_600_000.0
    dem = write_raster(tmp_path / "z.tif", plane(), west=x0, north=y0 + 20, epsg=2176)
    path = tmp_path / "s.gpkg"
    centres = LineString([(x0, y0 + 11.0), (x0 + 20.0, y0 + 11.0)])
    geopandas.GeoDataFrame(
        {"name": ["K1"]}, geometry=[centres], crs="EPSG:2176"
    ).to_file(path)

    build(tmp_path, dem, rain, dx_m=2.0, cross_sections_file=path)

    lines = (tmp_path / "model" / "sfincs.crs").read_text().splitlines()[2:]
    read = np.array([np.float32(line.split()[1]) for line in lines])
    assert np.all(np.abs((read - y0) % 2.0 - 1.0) >= 0.5)
    # 0.5 m tells no line from a centre among cells of 0.5 m
    assert (
        reason_of(
            lambda: build(tmp_path, dem, rain, dx_m=0.5, cross_sections_file=path)
        )
        == "invalid_cross_sections"
    )


def test_a_short_output_interval_shortens_the_time_step(
    tmp_path: Path, dem: Path, rain: Path
) -> None:
    build(tmp_path, dem, rain, series_interval_s=1.0)
    build(tmp_path, dem, rain, output_dir=tmp_path / "default")

    # a step is at most alpha (0.5) times dtmax, and SFINCS writes once a step
    assert float(read_inp(tmp_path / "model")["dtmax"]) == 2.0
    assert float(read_inp(tmp_path / "default")["dtmax"]) == 60.0


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ({"map_interval_min": 50.0}, "out_of_range"),  # the run lasts 120 min
        ({"maxima_interval_min": 240.0}, "out_of_range"),
        ({"map_interval_min": 0.0}, "out_of_range"),
        ({"series_interval_s": 7201.0}, "out_of_range"),
        ({"cross_sections_layer": "a"}, "option_not_applicable"),
    ],
)
def test_an_interval_that_the_run_is_no_multiple_of_is_refused(
    tmp_path: Path, dem: Path, rain: Path, options: dict[str, Any], reason: str
) -> None:
    assert reason_of(lambda: build(tmp_path, dem, rain, **options)) == reason


def test_a_cross_section_that_sfincs_could_not_use_is_refused(
    tmp_path: Path, dem: Path, rain: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    across = [(X0 + 10.0, Y0), (X0 + 10.0, Y0 + 20)]
    away = write_sections(tmp_path / "a.gpkg", K1=[(X0 - 90, Y0), (X0 - 90, Y0 + 20)])
    quoted = write_sections(tmp_path / "q.gpkg", **{'K"1': across})
    fine = write_sections(tmp_path / "f.gpkg", K1=across)

    def attempt(path: Path) -> str:
        return reason_of(lambda: build(tmp_path, dem, rain, cross_sections_file=path))

    assert attempt(away) == "cross_section_outside_domain"
    assert attempt(quoted) == "invalid_cross_sections"
    # SFINCS writes past its array beyond 1000 faces: here 4 rows, 4 faces
    monkeypatch.setattr("hydraulik.model.build.SECTION_FACES", 3)
    assert attempt(fine) == "cross_section_too_long"
