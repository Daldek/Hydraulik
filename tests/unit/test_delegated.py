"""The smoke cases of the libraries Hydraulik delegates to (Nogat CMP-1.2).

Each test is the smoke reference case of one entry of
``hydraulik._formulas.DELEGATED``: a known exact answer of the library, computed the way
Hydraulik calls it. The engines' smoke cases are live tests elsewhere (SFINCS, D-Flow
FM) or a run of the real SWMM of pyswmm (``tests/integration/test_swmm_run.py``).
"""

import math
from pathlib import Path

import pytest


def test_gdal_averages_a_two_by_two_block_into_its_mean() -> None:
    np = pytest.importorskip("numpy")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.enums import Resampling
    from rasterio.transform import from_origin
    from rasterio.warp import reproject

    source = np.array([[1.0, 2.0], [3.0, 6.0]], dtype=np.float32)
    target = np.full((1, 1), np.nan, dtype=np.float32)
    crs = rasterio.crs.CRS.from_epsg(2180)

    reproject(  # as terrain.grid.resample_raster brings a finer raster onto the grid
        source,
        target,
        src_transform=from_origin(500000.0, 500002.0, 1.0, 1.0),
        src_crs=crs,
        dst_transform=from_origin(500000.0, 500002.0, 2.0, 2.0),
        dst_crs=crs,
        resampling=Resampling.average,
    )

    assert float(target[0, 0]) == 3.0  # (1 + 2 + 3 + 6) / 4, exact in binary


def test_pyproj_gives_the_closed_form_of_web_mercator_and_the_false_easting() -> None:
    pyproj = pytest.importorskip("pyproj")
    longitude, latitude = 19.0, 52.0
    radius = 6378137.0  # EPSG:3857, the semi-major axis of WGS 84

    x, y = pyproj.Transformer.from_crs(4326, 3857, always_xy=True).transform(
        longitude, latitude
    )
    easting, _ = pyproj.Transformer.from_crs(4326, 2180, always_xy=True).transform(
        longitude, latitude
    )

    # IOGP Guidance Note 7-2, Popular Visualisation Pseudo Mercator: x = R lambda,
    # y = R ln tan(pi / 4 + phi / 2).
    assert x == pytest.approx(radius * math.radians(longitude), abs=1e-6)
    assert y == pytest.approx(
        radius * math.log(math.tan(math.pi / 4.0 + math.radians(latitude) / 2.0)),
        abs=1e-6,
    )
    # EPSG:2180 (PUWG 1992): on the central meridian 19 E the easting is the false
    # easting 500 000 m.
    assert easting == pytest.approx(500000.0, abs=1e-6)


def test_shapely_and_geopandas_give_exact_areas_of_squares_in_epsg_2180() -> None:
    shapely = pytest.importorskip("shapely")
    geopandas = pytest.importorskip("geopandas")
    first = shapely.box(500000.0, 500000.0, 500002.0, 500002.0)
    second = shapely.box(500001.0, 500001.0, 500003.0, 500003.0)

    squares = geopandas.GeoSeries([first, second], crs=2180)

    assert first.intersection(second).area == 1.0
    assert first.union(second).area == 7.0
    assert list(squares.area) == [4.0, 4.0]
    assert squares.union_all().area == 7.0


def test_meshkernel_makes_the_faces_of_a_rectangle_of_three_by_two_cells() -> None:
    mk = pytest.importorskip("meshkernel")
    kernel = mk.MeshKernel()

    kernel.mesh2d_make_rectangular_mesh(  # as engines.dflowfm.mesh.build_mesh does
        mk.MakeGridParameters(
            num_columns=3,
            num_rows=2,
            origin_x=500000.0,
            origin_y=600000.0,
            block_size_x=10.0,
            block_size_y=10.0,
        )
    )
    mesh = kernel.mesh2d_get()

    # 3 x 2 faces on 4 x 3 nodes, with 3 x 3 + 4 x 2 edges.
    assert (mesh.face_x.size, mesh.node_x.size, mesh.edge_x.size) == (6, 12, 17)
    assert (min(mesh.node_x), max(mesh.node_x)) == (500000.0, 500030.0)
    assert (min(mesh.node_y), max(mesh.node_y)) == (600000.0, 600020.0)


def test_hydrolib_core_reads_back_the_values_of_an_mdu_it_wrote(tmp_path: Path) -> None:
    mdu_models = pytest.importorskip("hydrolib.core.dflowfm.mdu.models")
    model = mdu_models.FMModel()
    model.serializer_config.skip_empty_properties = True
    model.time.refdate = 20261213
    model.time.tstop = 21600.0
    model.physics.uniffrictcoef = 0.023
    model.filepath = tmp_path / "toy.mdu"

    model.save()
    read = mdu_models.FMModel(filepath=tmp_path / "toy.mdu")

    assert read.time.refdate == 20261213
    assert read.time.tstop == 21600.0
    assert read.physics.uniffrictcoef == 0.023


def test_netcdf4_reads_back_the_values_and_the_fill_it_wrote(tmp_path: Path) -> None:
    np = pytest.importorskip("numpy")
    netCDF4 = pytest.importorskip("netCDF4")
    path = tmp_path / "values.nc"
    values = np.array([0.1, -2.5, 1e-300, 6.02214076e23], dtype=np.float64)

    with netCDF4.Dataset(path, "w") as dataset:
        dataset.createDimension("time", None)
        level = dataset.createVariable("level", "f8", ("time",), fill_value=-999.0)
        level[0 : values.size] = values
        level[values.size] = np.ma.masked
    with netCDF4.Dataset(path) as dataset:
        read = dataset["level"][:]

    assert read[: values.size].tolist() == values.tolist()  # bit for bit
    assert bool(read.mask[values.size]) and read.size == values.size + 1
