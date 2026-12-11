"""The D-Flow FM mesh of a domain with holes and refinement zones, and its readers."""

from pathlib import Path
from typing import Any

import geopandas
import numpy as np
import pyproj
import pytest
import shapely

from hydraulik.engines.dflowfm import (
    RefinementZone,
    read_domain,
    read_refinement_zones,
)
from hydraulik.engines.dflowfm.mesh import BuiltMesh, MeshGeometry, build_mesh
from hydraulik.exceptions import InputDataError
from hydraulik.testing import TOY_CRS

CELL_M = 400.0
LAKE = shapely.box(500000.0, 600000.0, 506000.0, 604000.0)
ISLAND = shapely.Point(502000.0, 602000.0).buffer(700.0, quad_segs=8)
LAGOON = shapely.Point(504500.0, 602000.0).buffer(1500.0, quad_segs=16)
CHANNEL = shapely.LineString([(503000.0, 600000.0), (506000.0, 603000.0)]).buffer(300.0)


def _ring(shape: Any) -> tuple[tuple[float, float], ...]:
    return tuple((float(x), float(y)) for x, y in shape.exterior.coords[:-1])


def _build(water: Any = LAKE, **options: Any) -> BuiltMesh:
    west, south, east, north = water.bounds
    x, y = np.meshgrid(
        np.arange(west - 200.0, east + 201.0, 100.0),
        np.arange(south - 200.0, north + 201.0, 100.0),
    )
    return build_mesh(
        np.asarray(_ring(water)),
        CELL_M,
        (x.ravel(), y.ravel(), -5.0 + 1e-4 * (x.ravel() - west)),
        courant_time_s=None,
        levels=0,
        **options,
    )


def _faces(geometry: MeshGeometry) -> Any:
    first = geometry.faces[:, :1]
    ring = np.concatenate(
        [np.where(geometry.faces >= 0, geometry.faces, first), first], 1
    )
    return shapely.polygons(
        np.stack([geometry.node_x[ring], geometry.node_y[ring]], axis=-1)
    )


def _longest_edge(geometry: MeshGeometry) -> Any:
    faces = geometry.faces
    valid = faces >= 0
    following = np.roll(faces, -1, axis=1)
    following[np.arange(faces.shape[0]), valid.sum(axis=1) - 1] = faces[:, 0]
    first, second = np.where(valid, faces, 0), np.where(valid, following, 0)
    lengths = np.hypot(
        geometry.node_x[first] - geometry.node_x[second],
        geometry.node_y[first] - geometry.node_y[second],
    )
    return np.where(valid, lengths, 0.0).max(axis=1)


def test_no_face_has_its_centre_on_an_island_and_the_island_is_left_out() -> None:
    open_water = _build()
    with_island = _build(holes=[np.asarray(_ring(ISLAND))])

    centres = shapely.centroid(_faces(with_island.geometry))
    on_island = shapely.contains(ISLAND, shapely.centroid(_faces(open_water.geometry)))

    assert not shapely.contains(ISLAND, centres).any()
    assert on_island.sum() == 12
    assert with_island.summary.faces == open_water.summary.faces - 12
    assert with_island.summary.closed_loops == 0


def test_zone_faces_are_no_larger_than_its_size_and_the_smaller_size_wins() -> None:
    built = _build(
        zones=[
            RefinementZone(_ring(LAGOON), 200.0),
            RefinementZone(_ring(CHANNEL), 50.0),
        ]
    )

    centres = shapely.centroid(_faces(built.geometry))
    longest = _longest_edge(built.geometry)
    in_channel = shapely.contains(CHANNEL, centres)
    in_lagoon = shapely.contains(LAGOON, centres) & ~in_channel

    assert in_channel.sum() >= 0.9 * shapely.intersection(CHANNEL, LAKE).area / 50.0**2
    assert longest[in_channel].max() <= 1.5 * 50.0
    assert longest[in_lagoon].max() <= 1.5 * 200.0
    assert longest.max() <= CELL_M * np.sqrt(2.0)
    assert (built.summary.refinement, built.summary.levels) == ("zones", 3)
    assert built.summary.min_cell_size_m == 50.0


def test_a_channel_narrower_than_the_cells_detaches_a_basin_until_refined() -> None:
    # Two basins joined by a 120 m channel that lies between two rows of cell centres.
    channel = shapely.box(501900.0, 601150.0, 503300.0, 601270.0)
    water = shapely.union_all(
        [
            shapely.box(500000.0, 600000.0, 502000.0, 602400.0),
            channel,
            shapely.box(503200.0, 600800.0, 504400.0, 602000.0),
        ]
    )

    coarse = _build(water)
    refined = _build(water, zones=[RefinementZone(_ring(channel.buffer(100.0)), 25.0)])

    assert coarse.summary.detached_faces == 9  # the east basin, 3 x 3 cells
    assert refined.summary.detached_faces == 0


def test_a_hole_that_leaves_out_one_face_comes_back_as_a_face() -> None:
    islet = shapely.Point(502200.0, 601800.0).buffer(60.0)  # around a cell centre

    open_water = _build()
    with_islet = _build(holes=[np.asarray(_ring(islet))])

    assert with_islet.summary.faces == open_water.summary.faces
    assert with_islet.summary.closed_loops == 1


def _write(path: Path, shapes: list[Any], crs: str, **fields: list[Any]) -> Path:
    geopandas.GeoDataFrame(fields, geometry=shapes, crs=crs).to_file(path)
    return path


def test_the_domain_is_read_as_its_outline_and_holes_in_the_crs_of_the_model(
    tmp_path: Path,
) -> None:
    to_wgs84 = pyproj.Transformer.from_crs(TOY_CRS, "EPSG:4326", always_xy=True)
    water = shapely.Polygon(_ring(LAKE), [_ring(ISLAND)])
    in_wgs84 = shapely.transform(
        water, lambda xy: np.column_stack(to_wgs84.transform(xy[:, 0], xy[:, 1]))
    )
    path = _write(tmp_path / "domain.gpkg", [in_wgs84], "EPSG:4326")

    outline, holes = read_domain(path, TOY_CRS)

    read = shapely.Polygon(outline, holes)
    assert len(holes) == 1
    assert read.normalize().equals_exact(water.normalize(), 1e-3)


def test_a_domain_of_two_separate_polygons_is_refused(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "domain.gpkg",
        [shapely.box(0.0, 0.0, 10.0, 10.0), shapely.box(20.0, 0.0, 30.0, 10.0)],
        TOY_CRS,
    )

    with pytest.raises(InputDataError) as caught:
        read_domain(path, TOY_CRS)

    assert caught.value.details["reason"] == "invalid_domain"
    assert caught.value.details["geometry"] == "MultiPolygon"


def test_each_polygon_of_a_zone_layer_is_a_zone_with_the_size_of_its_feature(
    tmp_path: Path,
) -> None:
    lagoon = shapely.Polygon(_ring(LAGOON))
    pair = shapely.MultiPolygon([shapely.box(0, 0, 10, 10), shapely.box(20, 0, 30, 10)])
    path = _write(tmp_path / "refine.gpkg", [lagoon, pair], TOY_CRS, size_m=[200, 75])

    zones = read_refinement_zones(path, TOY_CRS)

    assert [zone.size_m for zone in zones] == [200.0, 75.0, 75.0]
    assert (
        shapely.Polygon(zones[0].outline)
        .normalize()
        .equals_exact(lagoon.normalize(), 1e-6)
    )


@pytest.mark.parametrize(
    ("fields", "reason"),
    [({"size": [100]}, "field_missing"), ({"size_m": [0]}, "invalid_zone")],
    ids=["no size field", "zero size"],
)
def test_a_zone_layer_without_a_positive_size_is_refused(
    tmp_path: Path, fields: dict[str, list[Any]], reason: str
) -> None:
    path = _write(tmp_path / "refine.gpkg", [LAGOON], TOY_CRS, **fields)

    with pytest.raises(InputDataError) as caught:
        read_refinement_zones(path, TOY_CRS)

    assert caught.value.details["reason"] == reason
