"""The areas of a projection against the ellipsoid, and the grids refused for them."""

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("pyproj")
pytest.importorskip("rasterio")

import pyproj  # noqa: E402

from hydraulik import build_model  # noqa: E402
from hydraulik.data.tables import render_rain_table  # noqa: E402
from hydraulik.documents import ModelDocument  # noqa: E402
from hydraulik.exceptions import UnsupportedError  # noqa: E402
from hydraulik.terrain.projection import area_scale, require_true_areas  # noqa: E402

from ..synthetic import write_raster  # noqa: E402


def _square(
    epsg: int, longitude: float, latitude: float
) -> tuple[float, float, float, float]:
    to_grid = pyproj.Transformer.from_crs(4326, epsg, always_xy=True)
    x, y = to_grid.transform(longitude, latitude)
    return (x, y, x + 100.0, y + 100.0)


@pytest.mark.parametrize(
    ("epsg", "longitude", "latitude"),
    [
        pytest.param(2180, 16.0, 51.05, id="PL-1992-west"),
        pytest.param(2180, 23.0, 52.5, id="PL-1992-east"),
        pytest.param(32633, 21.0, 52.2, id="UTM-33-beyond-its-zone"),
        pytest.param(3857, 16.0, 51.05, id="web-mercator"),
    ],
)
def test_the_scale_is_the_area_of_a_square_over_its_geodesic_area(
    epsg: int, longitude: float, latitude: float
) -> None:
    x0, y0, x1, y1 = _square(epsg, longitude, latitude)
    back = pyproj.Transformer.from_crs(epsg, 4326, always_xy=True)
    ring = [back.transform(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    true, _ = pyproj.Geod(ellps="WGS84").polygon_area_perimeter(
        [point[0] for point in ring], [point[1] for point in ring]
    )

    scale = area_scale(epsg, (x0, y0, x1, y1))

    # EPSG:3857 is defined on a sphere: PROJ's factors are the sphere's, 1 % off
    tolerance = 2e-2 if epsg == 3857 else 1e-5
    assert scale.min == pytest.approx(10_000.0 / true, rel=tolerance)


def test_a_projection_more_than_one_percent_off_is_refused_with_the_fix() -> None:
    with pytest.raises(UnsupportedError) as caught:
        require_true_areas(3857, (1781000.0, 6636000.0, 1782000.0, 6637000.0))

    assert caught.value.details["reason"] == "area_distorted"
    assert caught.value.details["area_scale_min"] > 2.4
    assert "EPSG:2180" in str(caught.value.hint)


def test_model_build_refuses_a_web_mercator_terrain_and_reports_the_scale(
    tmp_path: Path,
) -> None:
    flat = np.zeros((10, 10))
    mercator = write_raster(
        tmp_path / "m.tif", flat, west=1781000.0, north=6637000.0, epsg=3857
    )
    national = write_raster(tmp_path / "n.tif", flat)
    rain = tmp_path / "rain.csv"
    rain.write_text(render_rain_table(5.0, [2.5] * 12), encoding="utf-8")

    with pytest.raises(UnsupportedError) as caught:
        build_model(
            dem_file=[mercator],
            dx_m=5.0,
            rain_file=rain,
            output_dir=tmp_path / "a",
            check=True,
        )
    document = build_model(
        dem_file=[national], dx_m=5.0, rain_file=rain, output_dir=tmp_path / "b"
    )

    assert caught.value.details["reason"] == "area_distorted"
    assert isinstance(document, ModelDocument)
    grid = document.grid
    assert grid["area_basis"] == "projection"
    assert 0.999 < grid["area_scale_min"] <= grid["area_scale_max"] < 1.0
