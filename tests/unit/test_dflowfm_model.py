"""The D-Flow FM model writer: the files of the toy bay and the inputs it refuses."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import netCDF4
import numpy as np
import pytest
import shapely
from hydrolib.core.dflowfm.bc.models import ForcingModel
from hydrolib.core.dflowfm.mdu.models import FMModel
from hydrolib.core.dflowfm.polyfile.models import PolyFile

from hydraulik.attribution import Attribution
from hydraulik.boundary.model import BoundarySet, utc_seconds
from hydraulik.engines.dflowfm import (
    DflowfmInputs,
    RefinementZone,
    WrittenModel,
    write_model,
)
from hydraulik.engines.dflowfm.model import _initial_level
from hydraulik.exceptions import HydraulikError, InvalidInputError, UnsupportedError
from hydraulik.testing import TOY_START, boundary_set

from ..dflowfm_fakes import (
    ISLET,
    RIVER_CHANNEL,
    RIVER_EDGE,
    slanted_bay_inputs,
    toy_inputs,
    toy_meteo,
)
from ..synthetic import toy_bay_bed_m

START = utc_seconds(TOY_START)
UNIT = "seconds since 2026-01-01 00:00:00 +00:00"
EDGE = ((500000.0, 601000.0), (501000.0, 601000.0), (502000.0, 601000.0))
# The keys of a [Lateral] block that DIMRset_2027.01 reads (fm_external_forcings_
# init.f90, init_lateral_forcings and read_lateral_discharge_definition); it warns of
# any other.
LATERAL_KEYS = frozenset(
    {
        "id", "locationtype", "type", "applytransport", "nodeid", "branchid",
        "chainage", "numcoordinates", "xcoordinates", "ycoordinates", "locationfile",
        "discharge", "flow",
    }
)  # fmt: skip

# The MDU keywords that DIMRset_2027.01 refuses as obsolete
# (fm_deprecated_keywords.f90, default_fm_deprecated_keywords).
_OBSOLETE: dict[str, tuple[str, ...]] = {
    "geometry": (
        "bathymetryfile", "bedlevelfile", "botlevuni", "botlevtype",
        "ithindykescheme", "manholefile", "nooptimizedpolygon", "circumcenter",
        "thindykefile", "1dnetworkfile", "roughnessfiles", "nodefile",
    ),
    "numerics": (
        "hkad", "ithindykescheme", "thindykecontraction", "transportmethod",
        "transporttimestepping", "baroczlaybed", "orgbarockeywords", "barocterm",
        "baroctimeint", "jadrhodz", "faclaxturb", "faclaxturbhor", "faclaxturbver",
        "epstke", "epseps", "jaorgsethu", "cflwavefrac", "jaembed1d", "sobekdfm_umin",
        "sobekdfm_umin_method", "sobekdfm_minimal_1d2d_embankment", "sobekdfm_relax",
        "relax", "wridia_viscosity_diffusivity_limit", "qhrelax",
    ),
    "physics": (
        "allowcoolingbelowzero", "rhoairrhowater", "effectspiral", "stericcorrection",
    ),
    "output": (
        "writebalancefile", "s1incinterval", "waqfilebase", "snapshotdir",
        "heatfluxesonoutput", "wrimap_input_dt", "wrihis_heatflux", "wrishp_enc",
    ),
    "processes": ("wriwaqbot3doutput", "processfluxintegration"),
    "wind": ("gapres",),
    "waves": ("wavenikuradse",),
    "time": ("autotimestepdiff",),
    "trachytopes": ("trtdt",),
    "sediment": ("masbalmindep",),
}  # fmt: skip
OBSOLETE_MDU_KEYS = frozenset(
    (section, key) for section, keys in _OBSOLETE.items() for key in keys
)


@pytest.fixture(scope="module")
def toy(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, WrittenModel]:
    """The toy bay written once: three sea gauges, the river, wind and pressure."""
    folder = tmp_path_factory.mktemp("toy")
    return folder, write_model(folder, toy_inputs())


def _blocks(path: Path) -> list[Any]:
    return list(ForcingModel(filepath=path).forcing)


def _sea_only(boundary: BoundarySet, keep: list[int]) -> BoundarySet:
    return replace(
        boundary,
        places=tuple(boundary.places[i] for i in keep),
        series={name: values[:, keep] for name, values in boundary.series.items()},
    )


def test_every_file_is_in_the_role_map_and_the_model_reloads_through_hydrolib(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, written = toy

    model = FMModel(filepath=folder / "toy.mdu")

    assert set(written.files.values()) == {p.name for p in folder.iterdir()}
    forcing = model.external_forcing.extforcefilenew
    assert [b.quantity for b in forcing.boundary] == ["waterlevelbnd"]
    assert [lateral.id for lateral in forcing.lateral] == ["river"]
    assert [s.quantity for s in forcing.spatial] == ["windx", "windy", "airpressure"]
    assert [p.n for p in model.output.obsfile[0].points] == ["mouth", "bay"]
    assert (model.time.refdate, model.time.tstart, model.time.tstop) == (
        20260101,
        0.0,
        86400.0,
    )
    assert model.geometry.netfile._mesh2d.mesh2d_face_x.size == written.mesh.faces


def test_the_sea_is_one_line_of_its_places_with_a_series_at_each_point(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, _ = toy
    boundary = boundary_set()

    line = PolyFile(filepath=folder / "sea.pli").objects[0]
    blocks = _blocks(folder / "sea.bc")

    assert line.metadata.name == "sea"
    assert [(p.x, p.y) for p in line.points] == [
        (p.x, p.y) for p in boundary.places[:3]
    ]
    assert [b.name for b in blocks] == ["sea_0001", "sea_0002", "sea_0003"]
    for index, block in enumerate(blocks):
        pairs = [(q.quantity, q.unit) for q in block.quantityunitpair]
        assert pairs == [("time", UNIT), ("waterlevelbnd", "m")]
        table = np.array(block.datablock, dtype=np.float64)
        np.testing.assert_allclose(table[:, 0], boundary.times_s - START)
        np.testing.assert_allclose(
            table[:, 1], boundary.series["water_level"][:, index]
        )


def test_the_river_is_a_2d_lateral_at_its_place_with_its_discharge(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, _ = toy
    boundary = boundary_set()

    model = FMModel(filepath=folder / "toy.mdu")
    lateral = model.external_forcing.extforcefilenew.lateral[0]
    (block,) = _blocks(folder / "laterals.bc")

    assert (lateral.locationtype, lateral.numcoordinates) == ("2d", 1)
    assert (lateral.xcoordinates, lateral.ycoordinates) == ([501000.0], [600050.0])
    assert block.name == "river"
    assert [q.quantity for q in block.quantityunitpair] == ["time", "lateral_discharge"]
    table = np.array(block.datablock, dtype=np.float64)
    np.testing.assert_allclose(table[:, 1], boundary.series["discharge"][:, 3])


def test_a_lateral_holds_only_the_keys_that_dimrset_2027_01_reads(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, _ = toy
    blocks: list[set[str]] = []
    section = ""
    for raw in (folder / "toy.ext").read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("["):
            section = line.strip("[]").lower()
            if section == "lateral":
                blocks.append(set())
        elif "=" in line and section == "lateral":
            blocks[-1].add(line.split("=", 1)[0].strip().lower())

    assert blocks and all(block <= LATERAL_KEYS for block in blocks)


def test_a_river_given_an_edge_enters_across_it_as_a_discharge_boundary(
    tmp_path: Path,
) -> None:
    boundary = boundary_set()

    written = write_model(tmp_path, toy_inputs(discharge_edges={"river": RIVER_EDGE}))

    forcing = FMModel(filepath=tmp_path / "toy.mdu").external_forcing.extforcefilenew
    line = PolyFile(filepath=tmp_path / "river.pli").objects[0]
    blocks = _blocks(tmp_path / "river.bc")
    assert [b.quantity for b in forcing.boundary] == ["waterlevelbnd", "dischargebnd"]
    assert forcing.lateral == []
    assert "laterals" not in written.files
    assert [(p.x, p.y) for p in line.points] == list(RIVER_EDGE)
    assert [b.name for b in blocks] == ["river_0001", "river_0002"]
    for block in blocks:
        assert [(q.quantity, q.unit) for q in block.quantityunitpair][1] == (
            "dischargebnd",
            "m3/s",
        )
        table = np.array(block.datablock, dtype=np.float64)
        np.testing.assert_allclose(table[:, 1], boundary.series["discharge"][:, 3])
    assert written.boundary_edges["river"] == 2


def test_the_water_starts_at_the_initial_level(tmp_path: Path) -> None:
    write_model(tmp_path, toy_inputs(initial_water_level_m=0.21))

    assert FMModel(filepath=tmp_path / "toy.mdu").geometry.waterlevini == 0.21


def test_without_a_level_the_water_starts_at_the_mean_of_the_gauges_at_the_start(
    tmp_path: Path,
) -> None:
    boundary = boundary_set()
    start_s = START + 300.0  # between the first two records of the series
    write_model(tmp_path, toy_inputs(start_s=start_s, stop_s=start_s + 3 * 3600.0))

    levels = boundary.series["water_level"]
    gauges = [i for i in range(len(boundary.places)) if np.isfinite(levels[0, i])]
    expected = np.mean(
        [np.interp(start_s, boundary.times_s, levels[:, i]) for i in gauges]
    )
    assert len(gauges) >= 2
    waterlevini = FMModel(filepath=tmp_path / "toy.mdu").geometry.waterlevini
    assert waterlevini == pytest.approx(expected)
    assert waterlevini != pytest.approx(np.mean(levels[0, gauges]))


def test_without_a_level_a_harmonic_tide_starts_the_water_at_its_mean_level(
    tmp_path: Path,
) -> None:
    tide = boundary_set("harmonic")
    assert tide.harmonics is not None
    write_model(
        tmp_path,
        toy_inputs(boundaries=(tide,), start_s=START, stop_s=START + 6 * 3600.0),
    )

    assert FMModel(filepath=tmp_path / "toy.mdu").geometry.waterlevini == (
        pytest.approx(float(np.mean(tide.harmonics.mean_level_m)))
    )


def test_without_a_level_or_a_water_level_boundary_the_water_starts_at_zero(
    tmp_path: Path,
) -> None:
    boundary = boundary_set()
    rivers = [
        i
        for i in range(len(boundary.places))
        if np.all(np.isnan(boundary.series["water_level"][:, i]))
    ]
    river_only = replace(
        boundary,
        places=tuple(boundary.places[i] for i in rivers),
        series={"discharge": boundary.series["discharge"][:, rivers]},
        datum=None,
    )
    write_model(tmp_path, toy_inputs(boundaries=(river_only,)))

    assert FMModel(filepath=tmp_path / "toy.mdu").geometry.waterlevini == 0.0


def test_the_wave_courant_refinement_runs_only_with_a_courant_time(
    tmp_path: Path,
) -> None:
    plain = write_model(tmp_path / "plain", toy_inputs(refinement_levels=3))
    refined = write_model(tmp_path / "refined", toy_inputs(courant_time_s=120.0))

    assert plain.mesh.refinement == "none"
    assert refined.mesh.faces > plain.mesh.faces
    assert refined.mesh.refinement == "wave_courant"
    assert refined.mesh.courant_time_s == 120.0


def test_the_net_file_names_its_epsg_code_and_holds_the_bed_at_the_nodes(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, written = toy

    with netCDF4.Dataset(folder / "toy_net.nc") as net:
        crs = net["projected_coordinate_system"]
        epsg = int(crs[...])
        mapping = crs.grid_mapping_name
        grid_mapping = net["mesh2d_node_z"].grid_mapping
        x, y = net["mesh2d_node_x"][:], net["mesh2d_node_y"][:]
        z = np.ma.filled(net["mesh2d_node_z"][:], np.nan)

    assert (epsg, mapping, grid_mapping) == (
        2180,
        "transverse_mercator",
        "projected_coordinate_system",
    )
    assert z.size == written.mesh.nodes
    plane = np.abs(x - 501000.0) >= 80.0  # away from the river channel
    np.testing.assert_allclose(z[plane], toy_bay_bed_m(x[plane], y[plane]), atol=1e-9)
    assert np.all(z[x == 501000.0] <= -1.5 + 1e-9)


def test_meteo_holds_wind_and_pressure_by_their_standard_names_on_the_grid(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, _ = toy
    meteo = toy_meteo()

    with netCDF4.Dataset(folder / "meteo.nc") as dataset:
        by_name = {
            getattr(v, "standard_name", ""): v[:]
            for v in dataset.variables.values()
            if v.dimensions == ("time", "y", "x")
        }
        time_units = dataset["time"].units
        times = dataset["time"][:]
        axes = (dataset["x"].axis, dataset["x"].units, dataset["y"].axis)

    assert time_units == UNIT
    np.testing.assert_allclose(times, meteo.times_s - START)
    assert axes == ("X", "m", "Y")
    np.testing.assert_allclose(by_name["eastward_wind"], meteo.wind_east_ms, rtol=1e-6)
    np.testing.assert_allclose(
        by_name["northward_wind"], meteo.wind_north_ms, rtol=1e-6
    )
    np.testing.assert_allclose(
        by_name["air_pressure"], meteo.air_pressure_pa, rtol=1e-6
    )


def test_the_mdu_has_no_keyword_that_dimrset_2027_01_refuses_as_obsolete(
    toy: tuple[Path, WrittenModel],
) -> None:
    folder, _ = toy
    keys = set()
    section = ""
    for raw in (folder / "toy.mdu").read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("["):
            section = line.strip("[]").lower()
        elif "=" in line:
            keys.add((section, line.split("=", 1)[0].strip().lower()))

    assert ("external forcing", "extforcefilenew") in keys
    assert not keys & OBSOLETE_MDU_KEYS


def test_a_harmonic_tide_is_astronomic_with_delft3d_names_and_the_mean_as_a0(
    tmp_path: Path,
) -> None:
    harmonic = boundary_set("harmonic")
    assert harmonic.harmonics is not None
    harmonics = replace(harmonic.harmonics, constituents=("M2", "SIG1", "LDA2", "K1"))
    tide = replace(harmonic, harmonics=harmonics)

    write_model(
        tmp_path,
        toy_inputs(boundaries=(tide,), start_s=START, stop_s=START + 6 * 3600.0),
    )

    blocks = _blocks(tmp_path / "sea.bc")
    assert [b.function for b in blocks] == ["astronomic"] * 3
    for index, block in enumerate(blocks):
        assert [q.quantity for q in block.quantityunitpair] == [
            "astronomic component",
            "waterlevelbnd amplitude",
            "waterlevelbnd phase",
        ]
        names = [row[0] for row in block.datablock]
        values = np.array([row[1:] for row in block.datablock], dtype=np.float64)
        assert names == ["A0", "M2", "SIGMA1", "LABDA2", "K1"]
        assert values[0].tolist() == [harmonics.mean_level_m[index], 0.0]
        np.testing.assert_allclose(values[1:, 0], harmonics.amplitude_m[index])
        np.testing.assert_allclose(values[1:, 1], harmonics.phase_deg[index])


def test_a_lone_gauge_gives_its_level_to_every_point_of_its_edge(
    tmp_path: Path,
) -> None:
    lone = _sea_only(boundary_set(), [1, 3])  # sea_2 and the river

    written = write_model(
        tmp_path, toy_inputs(boundaries=(lone,), water_level_edges={"sea": EDGE})
    )

    line = PolyFile(filepath=tmp_path / "sea.pli").objects[0]
    blocks = _blocks(tmp_path / "sea.bc")
    assert [(p.x, p.y) for p in line.points] == list(EDGE)
    assert len(blocks) == len(EDGE)
    for block in blocks:
        table = np.array(block.datablock, dtype=np.float64)
        np.testing.assert_allclose(table[:, 1], lone.series["water_level"][:, 0])
    assert written.boundary_edges["sea"] > 0


def test_a_sea_line_on_a_slanted_outline_meets_the_faces_that_straddle_it(
    tmp_path: Path,
) -> None:
    # Cells wholly inside the outline would follow 48 % of the line within half a cell,
    # under the half that a water-level line must follow (boundary_off_edge).
    written = write_model(tmp_path, slanted_bay_inputs())

    with netCDF4.Dataset(tmp_path / "toy_net.nc") as net:
        x, y = net["mesh2d_node_x"][:], net["mesh2d_node_y"][:]
        nodes = net["mesh2d_face_nodes"]
        faces = nodes[:]
        index = np.ma.filled(faces, nodes.start_index) - nodes.start_index
    used = ~np.ma.getmaskarray(faces)
    count = used.sum(axis=1)
    centres = (
        (x[index] * used).sum(axis=1) / count,
        (y[index] * used).sum(axis=1) / count,
    )
    assert not shapely.contains_xy(shapely.Polygon(ISLET), *centres).any()
    assert written.boundary_edges["sea"] >= np.hypot(2000.0, 600.0) / 100.0


def test_the_period_is_the_common_span_and_a_gap_inside_it_is_bridged(
    tmp_path: Path,
) -> None:
    full = boundary_set()
    sea = _sea_only(full, [0, 1, 2])
    sea = replace(sea, series={"water_level": sea.series["water_level"]})
    flow = full.series["discharge"][:, [3]].copy()
    flow[13] = np.nan
    river = replace(
        full,
        places=(full.places[3],),
        times_s=full.times_s + 7200.0,
        series={"discharge": flow},
        datum=None,
    )
    inputs = toy_inputs(boundaries=(sea, river))

    written = write_model(tmp_path, inputs)

    assert (written.start_s, written.stop_s) == (START + 7200.0, START + 86400.0)
    assert written.filled_values["river:discharge"] == 1
    model = FMModel(filepath=tmp_path / "toy.mdu")
    assert (model.time.tstart, model.time.tstop) == (7200.0, 86400.0)
    (block,) = _blocks(tmp_path / "laterals.bc")
    table = np.array(block.datablock, dtype=np.float64)
    assert table[0, 0] == 7200.0 and table[-1, 0] == 86400.0
    assert table[13, 1] == pytest.approx(0.5 * (flow[12, 0] + flow[14, 0]))
    with pytest.raises(InvalidInputError) as caught:
        write_model(tmp_path / "early", replace(inputs, start_s=START))
    assert caught.value.details["reason"] == "out_of_range"


def test_the_attribution_of_the_boundaries_goes_to_attribution_txt(
    tmp_path: Path,
) -> None:
    lines = Attribution(
        ("Źródło danych: IMGW-PIB",),
        ("Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations",),
    )
    boundary = replace(boundary_set(), attribution=lines)

    written = write_model(tmp_path, toy_inputs(boundaries=(boundary,)))

    assert written.files["attribution"] == "ATTRIBUTION.txt"
    assert (tmp_path / "ATTRIBUTION.txt").read_text(encoding="utf-8") == lines.to_file()
    assert written.to_dict()["terms_notice"] == list(lines.notice)


def test_the_attribution_of_the_inputs_goes_to_attribution_txt_with_the_boundaries(
    tmp_path: Path,
) -> None:
    bathymetry = Attribution(
        ("EMODnet Bathymetry Consortium (2024): EMODnet DTM 2024",)
    )
    sea = Attribution(
        ("Źródło danych: IMGW-PIB",),
        ("Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations",),
    )
    boundary = replace(boundary_set(), attribution=sea)

    alone = write_model(tmp_path / "a", toy_inputs(attribution=bathymetry))
    both = write_model(
        tmp_path / "b", toy_inputs(boundaries=(boundary,), attribution=bathymetry)
    )

    assert alone.files["attribution"] == "ATTRIBUTION.txt"
    assert alone.attribution == bathymetry
    assert both.attribution == Attribution.of(bathymetry, sea)
    assert (tmp_path / "b" / "ATTRIBUTION.txt").read_text(encoding="utf-8") == (
        Attribution.of(bathymetry, sea).to_file()
    )


def _moved_river(x: float) -> BoundarySet:
    full = boundary_set()
    river = replace(full.places[3], x=x)
    return replace(full, places=(*full.places[:3], river))


def _sea_inside() -> BoundarySet:
    full = boundary_set()
    sea = tuple(replace(p, y=600500.0) for p in full.places[:3])
    return replace(full, places=(*sea, full.places[3]))


def _river_of_two_places() -> BoundarySet:
    full = boundary_set()
    river = full.places[3]
    flow = full.series["discharge"][:, [3, 3]]
    return replace(
        full,
        places=(replace(river, name="left"), replace(river, name="right", x=501060.0)),
        series={"discharge": flow},
        datum=None,
    )


REFUSALS: list[tuple[str, Callable[[], DflowfmInputs], type[HydraulikError], str]] = [
    (
        "geographic CRS",
        lambda: toy_inputs(crs="EPSG:4326"),
        UnsupportedError,
        "geographic_crs_unsupported",
    ),
    (
        "lone gauge without an edge",
        lambda: toy_inputs(boundaries=(_sea_only(boundary_set(), [1, 3]),)),
        InvalidInputError,
        "edge_missing",
    ),
    (
        "edge for a line of gauges",
        lambda: toy_inputs(water_level_edges={"sea": EDGE}),
        InvalidInputError,
        "option_not_applicable",
    ),
    (
        "point source outside the mesh",
        lambda: toy_inputs(boundaries=(_moved_river(503000.0),)),
        InvalidInputError,
        "place_outside_domain",
    ),
    (
        "station outside the mesh",
        lambda: toy_inputs(observation_points=((499000.0, 600500.0, "out"),)),
        InvalidInputError,
        "station_outside_domain",
    ),
    (
        "sea line off the edge",
        lambda: toy_inputs(boundaries=(_sea_inside(),)),
        InvalidInputError,
        "boundary_off_edge",
    ),
    (
        "discharge edge for the sea",
        lambda: toy_inputs(discharge_edges={"sea": RIVER_EDGE}),
        InvalidInputError,
        "option_not_applicable",
    ),
    (
        "discharge edge for a boundary of two places",
        lambda: toy_inputs(
            boundaries=(_river_of_two_places(),),
            discharge_edges={"river": RIVER_EDGE},
        ),
        InvalidInputError,
        "option_not_applicable",
    ),
    (
        "discharge edge inside the bay",
        lambda: toy_inputs(
            discharge_edges={"river": ((500950.0, 600500.0), (501050.0, 600500.0))}
        ),
        InvalidInputError,
        "boundary_off_edge",
    ),
    (
        "initial water level not a number",
        lambda: toy_inputs(initial_water_level_m=float("nan")),
        InvalidInputError,
        "out_of_range",
    ),
    (
        "refinement zones with the wave-Courant refinement",
        lambda: toy_inputs(
            refinement_zones=(RefinementZone(RIVER_CHANNEL, 50.0),),
            courant_time_s=120.0,
        ),
        InvalidInputError,
        "option_not_applicable",
    ),
    (
        "zone with faces larger than the base cells",
        lambda: slanted_bay_inputs(
            refinement_zones=(RefinementZone(RIVER_CHANNEL, 150.0),)
        ),
        InvalidInputError,
        "out_of_range",
    ),
    (
        "zone halving the base cells more than ten times",
        lambda: slanted_bay_inputs(
            refinement_zones=(RefinementZone(RIVER_CHANNEL, 0.05),)
        ),
        InvalidInputError,
        "out_of_range",
    ),
    (
        "zone crossing itself",
        lambda: slanted_bay_inputs(
            refinement_zones=(
                RefinementZone(RIVER_CHANNEL[::2] + RIVER_CHANNEL[1::2], 50.0),
            )
        ),
        InvalidInputError,
        "invalid_zone",
    ),
    (
        "hole of two points",
        lambda: slanted_bay_inputs(holes=(ISLET[:2],)),
        InvalidInputError,
        "invalid_domain",
    ),
    (
        "hole crossing the outline",
        lambda: slanted_bay_inputs(
            holes=(((501500.0, 600500.0), (503000.0, 600500.0), (501500.0, 600700.0)),)
        ),
        InvalidInputError,
        "invalid_domain",
    ),
    (
        "station on an island",
        lambda: slanted_bay_inputs(observation_points=((501500.0, 600400.0, "islet"),)),
        InvalidInputError,
        "station_outside_domain",
    ),
]


@pytest.mark.parametrize(
    ("inputs", "error", "reason"),
    [case[1:] for case in REFUSALS],
    ids=[case[0] for case in REFUSALS],
)
def test_inputs_that_break_a_rule_are_refused_before_a_file_is_written(
    tmp_path: Path,
    inputs: Callable[[], DflowfmInputs],
    error: type[HydraulikError],
    reason: str,
) -> None:
    folder = tmp_path / "model"

    with pytest.raises(error) as caught:
        write_model(folder, inputs())

    assert caught.value.details["reason"] == reason
    assert not folder.exists()


def test_a_water_level_without_the_datum_of_the_bathymetry_names_its_option(
    tmp_path: Path,
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        write_model(tmp_path / "model", toy_inputs(bathymetry_datum=None))

    assert caught.value.details["reason"] == "datum_missing"
    assert caught.value.details["option"] == "bathymetry_datum"


def test_the_initial_level_is_the_exact_mean_of_the_places() -> None:
    # 2^53 + 3 + 3 + 0.1 rounds to 2^53 + 6; Python's compensated sum gives 2^53 + 8
    tide = SimpleNamespace(mean_level_m=np.array([2.0**53, 3.0, 3.0, 0.1]))
    line = SimpleNamespace(
        quantity="water_level",
        source=SimpleNamespace(boundary=SimpleNamespace(harmonics=tide)),
        places=(0, 1, 2, 3),
    )
    plan = SimpleNamespace(lines=[line])
    inputs = SimpleNamespace(initial_water_level_m=None)

    level = _initial_level(inputs, plan, 0.0)  # type: ignore[arg-type]

    assert level == (2.0**53 + 6.0) / 4
