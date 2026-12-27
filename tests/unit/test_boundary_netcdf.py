"""``hydraulik-boundary/1``: the rules of a boundary and its NetCDF file (ADR-0013)."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from hydraulik.attribution import Attribution
from hydraulik.boundary.model import (
    BoundarySet,
    Datum,
    Harmonics,
    Place,
    same_datum,
    shift_datum,
    utc_seconds,
    utc_text,
)
from hydraulik.boundary.netcdf import (
    describe_boundary,
    read_boundary_file,
    write_boundary_file,
)
from hydraulik.exceptions import (
    InputDataError,
    InvalidInputError,
    MissingDependencyError,
    NotFoundError,
)

netCDF4 = pytest.importorskip("netCDF4")

START = utc_seconds("2026-01-01T00:00:00Z")
DATUM = Datum("EPSG:9651", "2000.0")
PROVENANCE = {"producer": {"tool": "tests", "version": "1"}, "inputs": []}


def _sea_and_river() -> BoundarySet:
    times = np.asarray(START + np.arange(4) * 3600.0, dtype=np.float64)
    level = np.array([[0.1, np.nan], [0.4, np.nan], [0.2, np.nan], [-0.1, np.nan]])
    flow = np.array([[np.nan, 5.0], [np.nan, 7.5], [np.nan, np.nan], [np.nan, 6.0]])
    return BoundarySet(
        crs="EPSG:2180",
        places=(Place("sea", 1000.0, 2000.0, "sea"), Place("odra", 50.0, 60.0, "odra")),
        times_s=times,
        series={"water_level": level, "discharge": flow},
        datum=DATUM,
        title="toy",
        source="tests",
        history=("made by hand",),
        attribution=Attribution(("line A",), ("Regulamin danych X: https://x.pl",)),
        provenance=PROVENANCE,
    )


def _tide() -> BoundarySet:
    return BoundarySet(
        crs="EPSG:4326",
        places=(Place("gauge", 14.25, 53.91, "sea"),),
        times_s=np.empty(0),
        series={},
        datum=Datum("BSCD2000(DHHN2016)", "2023"),
        harmonics=Harmonics(
            ("M2", "K1"),
            np.array([[0.0475, 0.0116]]),
            np.array([[165.28, 213.59]]),
            np.array([0.2645]),
        ),
    )


def test_a_time_series_comes_back_from_its_file_as_it_was_written(
    tmp_path: Path,
) -> None:
    path = tmp_path / "b.nc"
    written = _sea_and_river()

    write_boundary_file(path, written)
    read = read_boundary_file(path)

    assert read.kind == "timeSeries" and read.crs == "EPSG:2180"
    assert [p.name for p in read.places] == ["sea", "odra"]
    np.testing.assert_array_equal(read.times_s, written.times_s)
    for name in ("water_level", "discharge"):  # gaps stay gaps
        np.testing.assert_array_equal(read.series[name], written.series[name])
    assert read.datum == DATUM
    assert read.attribution == written.attribution
    assert read.history == ("made by hand",)
    assert dict(read.provenance) == PROVENANCE
    assert read.quantities_at(0) == ("water_level",)
    assert read.quantities_at(1) == ("discharge",)


def test_the_file_follows_cf_and_names_its_contract(tmp_path: Path) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())

    with netCDF4.Dataset(path) as dataset:
        assert dataset.getncattr("hydraulik_schema") == "hydraulik-boundary/1"
        assert dataset.featureType == "timeSeries"
        assert dataset["time"].units == "seconds since 1970-01-01 00:00:00"
        assert dataset["station_name"].cf_role == "timeseries_id"
        assert dataset["x"].standard_name == "projection_x_coordinate"
        assert dataset["water_level"].vertical_crs == "EPSG:9651"
        assert dataset["water_level"].vertical_epoch == 2000.0
        assert dataset["crs"].epsg_code == "EPSG:2180"
        assert dataset["crs"].grid_mapping_name == "transverse_mercator"


def test_a_harmonic_water_level_comes_back_with_its_constituents(
    tmp_path: Path,
) -> None:
    path = tmp_path / "h.nc"
    write_boundary_file(path, _tide())

    read = read_boundary_file(path)

    assert read.kind == "harmonic" and read.quantities == ("water_level",)
    assert read.harmonics is not None
    assert read.harmonics.constituents == ("M2", "K1")
    np.testing.assert_allclose(read.harmonics.phase_deg, [[165.28, 213.59]])
    assert read.datum is not None and read.datum.agrees(Datum("BSCD2000", "2023"))
    with netCDF4.Dataset(path) as dataset:
        assert dataset["x"].standard_name == "longitude"
    assert describe_boundary(read)["mean_level_m"] == [0.2645]


def test_a_file_is_described_by_its_path_as_the_set_read_from_it(
    tmp_path: Path,
) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())

    by_path = describe_boundary(path)

    assert by_path == describe_boundary(read_boundary_file(path))
    assert describe_boundary(str(path))["places"][1]["quantities"] == ["discharge"]
    assert by_path["series"]["discharge"]["missing"] == 5  # 4 at the sea, 1 gap
    with pytest.raises(NotFoundError):
        describe_boundary(tmp_path / "none.nc")


@pytest.mark.parametrize("kind", ["timeSeriesProfile", "qh"])
def test_a_kind_this_version_does_not_read_is_a_missing_dependency(
    tmp_path: Path, kind: str
) -> None:
    path = tmp_path / "later.nc"
    with netCDF4.Dataset(path, "w") as dataset:
        dataset.hydraulik_schema = "hydraulik-boundary/1"
        dataset.hydraulik_kind = kind

    with pytest.raises(MissingDependencyError) as caught:
        read_boundary_file(path)

    assert caught.value.details["reason"] == "boundary_kind_unsupported"
    assert caught.value.details["kind"] == kind


def test_another_netcdf_or_no_file_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "other.nc"
    with netCDF4.Dataset(other, "w") as dataset:
        dataset.title = "a map"

    with pytest.raises(InputDataError) as caught:
        read_boundary_file(other)
    with pytest.raises(NotFoundError):
        read_boundary_file(tmp_path / "none.nc")

    assert caught.value.details["reason"] == "not_a_boundary_file"


def test_a_place_without_a_coordinate_is_refused(tmp_path: Path) -> None:
    """The fill value of NetCDF, 9.97e36, was taken for the coordinate."""
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())
    with netCDF4.Dataset(path, "a") as dataset:
        dataset["x"][0] = np.ma.masked

    with pytest.raises(InputDataError) as caught:
        read_boundary_file(path)

    assert caught.value.details["rule"] == "invalid_coordinates"


def test_constituents_by_station_are_not_read_as_stations_by_constituent(
    tmp_path: Path,
) -> None:
    """With as many of the one as of the other the amplitudes changed places."""
    tide = replace(
        _tide(),
        places=(Place("a", 14.0, 53.0, "sea"), Place("b", 15.0, 54.0, "sea")),
        harmonics=Harmonics(
            ("M2", "K1"),
            np.array([[0.1, 0.2], [0.3, 0.4]]),
            np.zeros((2, 2)),
            np.zeros(2),
        ),
    )
    path = tmp_path / "b.nc"
    write_boundary_file(path, tide)
    with netCDF4.Dataset(path, "a") as dataset:
        units = dataset["amplitude"].units
        dataset.renameVariable("amplitude", "as_written")
        turned = dataset.createVariable("amplitude", "f8", ("constituent", "station"))
        turned.units = units
        turned[:] = dataset["as_written"][:].T

    with pytest.raises(InputDataError, match="dimensions") as caught:
        read_boundary_file(path)

    assert caught.value.details["reason"] == "invalid_boundary"


@pytest.mark.parametrize(
    ("variable", "attribute", "value"),
    [
        ("time", "units", "seconds since 2026-02-30 00:00:00"),
        ("water_level", "vertical_crs", "   "),
    ],
)
def test_a_file_that_cannot_be_read_is_named_in_the_refusal(
    tmp_path: Path, variable: str, attribute: str, value: str
) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())
    with netCDF4.Dataset(path, "a") as dataset:
        dataset[variable].setncattr(attribute, value)

    with pytest.raises(InputDataError, match=r"b\.nc") as caught:
        read_boundary_file(path)

    assert caught.value.details["path"] == str(path)


def test_times_in_other_units_of_the_cf_calendar_are_read_as_utc(
    tmp_path: Path,
) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())
    with netCDF4.Dataset(path, "a") as dataset:
        dataset["time"].units = "minutes since 2026-01-01T00:00:00Z"
        dataset["time"][:] = np.array([0.0, 60.0, 120.0, 180.0])

    read = read_boundary_file(path)

    assert [utc_text(t) for t in read.times_s[:2]] == [
        "2026-01-01T00:00:00Z",
        "2026-01-01T01:00:00Z",
    ]


@pytest.mark.parametrize(
    ("name", "units"),
    [
        ("water_level", "cm"),
        ("discharge", "l s-1"),
        ("x", "km"),
        ("y", "degrees_east"),
        ("x", "degrees_east"),  # of a geographic CRS, and the file is in EPSG:2180
        ("y", "degrees_north"),
    ],
)
def test_a_file_in_other_units_than_the_contract_is_refused(
    tmp_path: Path, name: str, units: str
) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())
    with netCDF4.Dataset(path, "a") as dataset:
        dataset[name].units = units

    with pytest.raises(InputDataError) as caught:
        read_boundary_file(path)

    assert caught.value.details["reason"] == "invalid_boundary"
    assert caught.value.details["unit"] == units


def test_another_spelling_of_the_units_of_the_contract_is_the_same_unit(
    tmp_path: Path,
) -> None:
    path = tmp_path / "b.nc"
    write_boundary_file(path, _sea_and_river())
    before = read_boundary_file(path)
    with netCDF4.Dataset(path, "a") as dataset:
        dataset["water_level"].units = "meters"
        dataset["discharge"].units = "m3/s"
        dataset["x"].delncattr("units")

    read = read_boundary_file(path)

    for name in ("water_level", "discharge"):
        np.testing.assert_array_equal(read.series[name], before.series[name])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"datum": None}, "datum_missing"),
        ({"crs": "2180"}, "invalid_crs"),
        (
            {"times_s": START + np.array([0.0, 7200.0, 3600.0, 10800.0])},
            "invalid_times",
        ),
        (
            {"places": (Place("sea", 0.0, 0.0, "sea"), Place("sea", 1.0, 1.0, "sea"))},
            "duplicate_place",
        ),
        ({"series": {"pressure": np.zeros((4, 2))}}, "unknown_quantity"),
        ({"series": {"water_level": np.zeros((3, 2))}}, "shape_mismatch"),
    ],
)
def test_a_boundary_that_breaks_a_rule_of_the_contract_is_refused(
    change: dict[str, object], reason: str
) -> None:
    fields = dict(_sea_and_river().__dict__)
    fields.update(change)

    with pytest.raises(InvalidInputError) as caught:
        BoundarySet(**fields).validate()

    assert caught.value.details["reason"] == reason


def test_a_datum_without_a_water_level_and_a_place_without_values_are_refused() -> None:
    flow_only = BoundarySet(
        crs="EPSG:2180",
        places=(Place("odra", 0.0, 0.0, "odra"),),
        times_s=START + np.array([0.0, 60.0]),
        series={"discharge": np.array([[1.0], [2.0]])},
        datum=DATUM,
    )
    empty_place = BoundarySet(
        crs="EPSG:2180",
        places=(Place("odra", 0.0, 0.0, "odra"),),
        times_s=START + np.array([0.0, 60.0]),
        series={"discharge": np.array([[np.nan], [np.nan]])},
    )

    with pytest.raises(InvalidInputError) as datum:
        flow_only.validate()
    with pytest.raises(InvalidInputError) as place:
        empty_place.validate()

    assert datum.value.details["reason"] == "datum_without_water_level"
    assert place.value.details["reason"] == "place_without_values"


def test_levels_on_two_datums_are_never_mixed_and_a_shift_is_recorded() -> None:
    other = Datum("mean sea level 2023", "2023")
    shifted = shift_datum(_sea_and_river(), to=other, shift_m=-0.15, why="datum.json")

    with pytest.raises(InvalidInputError) as caught:
        same_datum(DATUM, other, what="the model")
    same_datum(DATUM, None, what="a discharge")  # no water level agrees with anything

    assert caught.value.details["reason"] == "datum_mismatch"
    assert shifted.datum == other
    np.testing.assert_allclose(
        shifted.series["water_level"][:, 0], [-0.05, 0.25, 0.05, -0.25]
    )
    np.testing.assert_array_equal(  # a discharge is not a level
        shifted.series["discharge"], _sea_and_river().series["discharge"]
    )
    assert "-0.150000 m" in shifted.history[-1] and "datum.json" in shifted.history[-1]
    tide = shift_datum(_tide(), to=other, shift_m=0.1, why="x")
    assert tide.harmonics is not None
    np.testing.assert_allclose(tide.harmonics.mean_level_m, [0.3645])


def test_instants_are_utc_and_one_without_a_time_zone_is_refused() -> None:
    with pytest.raises(InvalidInputError) as caught:
        utc_seconds("2026-01-01T00:00:00", option="start")

    assert utc_seconds("2026-01-01T01:00:00+01:00") == START
    assert utc_seconds("2026-01-01") == START
    assert caught.value.details["reason"] == "time_without_zone"
    assert caught.value.details["option"] == "start"
