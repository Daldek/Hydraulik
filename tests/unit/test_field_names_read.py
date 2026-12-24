"""The readers take the old and the present field names (Nogat DAT-1.1, DAT-1.2)."""

import csv
import json
from importlib import resources
from pathlib import Path
from typing import Any

import netCDF4
import numpy as np
import pytest
from jsonschema import Draft202012Validator

from hydraulik.boundary.adapters import from_series, shift_to_datum
from hydraulik.boundary.model import Datum, Place, same_datum
from hydraulik.boundary.netcdf import read_boundary_file, write_boundary_file
from hydraulik.data.names import height_system
from hydraulik.data.rainfall import read_pmaxtp_document
from hydraulik.data.tables import read_hydrograph
from hydraulik.exceptions import InvalidInputError
from hydraulik.testing import boundary_set

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
BOUNDARY = FIXTURES / "boundary"
PLACE = Place("gauge", 12.103, 54.18, "sea")
CRS = "EPSG:4326"


def _sea_level(tmp_path: Path, **fields: Any) -> Path:
    document = json.loads((BOUNDARY / "obserwator_sea_level_hourly.json").read_text())
    path = tmp_path / "series.json"
    path.write_text(json.dumps({**document, **fields}), encoding="utf-8")
    return path


def test_a_hydrograph_has_its_discharge_under_either_name(tmp_path: Path) -> None:
    old = BOUNDARY / "hydrolog_node-hydrograph_J2.csv"
    new = tmp_path / "new.csv"
    text = old.read_text(encoding="utf-8-sig")
    new.write_text(text.replace("discharge_m3s", "discharge_m3_per_s"), "utf-8")

    assert read_hydrograph(new) == read_hydrograph(old)


def test_the_present_name_counts_where_both_stand(tmp_path: Path) -> None:
    path = tmp_path / "both.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        rows = [
            ("time_min", "discharge_m3s", "discharge_m3_per_s"),
            (0, 9, 1),
            (1, 9, 2),
        ]
        csv.writer(handle).writerows(rows)

    assert read_hydrograph(path).discharge_m3s == (1.0, 2.0)


def test_a_pmaxtp_point_is_read_under_its_older_names(tmp_path: Path) -> None:
    document = json.loads(
        (FIXTURES / "rain" / "pmaxtp_fetch.json").read_text(encoding="utf-8")
    )
    body = document.get("result", document)
    point = (body["latitude"], body["longitude"])
    body["latitude_deg"], body["lon"] = body.pop("latitude"), body.pop("longitude")
    path = tmp_path / "pmaxtp.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    read = read_pmaxtp_document(path)

    assert (read.latitude, read.longitude) == point


@pytest.mark.parametrize(
    "fields",
    [
        {"vertical_crs": "BSCD2000", "vertical_epoch": "2000.0"},
        {"datum": "BSCD2000(DHHN2016)", "datum_epoch": "2000.0"},
        {
            "variables": {
                "sea_level": {
                    "unit": "m",
                    "vertical_crs": "BSCD2000",
                    "vertical_epoch": "2000.0",
                }
            }
        },
    ],
)
def test_a_series_that_states_its_system_needs_none_from_the_caller(
    tmp_path: Path, fields: dict[str, Any]
) -> None:
    boundary = from_series(_sea_level(tmp_path, **fields), place=PLACE, crs=CRS)

    assert boundary.datum is not None
    assert boundary.datum.agrees(Datum("BSCD2000(PL-EVRF2007-NH)", "2000.0"))


def test_a_series_on_another_system_or_epoch_than_the_callers_is_refused(
    tmp_path: Path,
) -> None:
    path = _sea_level(tmp_path, vertical_crs="EPSG:9651", vertical_epoch="2000.0")

    for datum in (Datum("BSCD2000", "2000.0"), Datum("PL-EVRF2007-NH", "2010.0")):
        with pytest.raises(InvalidInputError) as caught:
            from_series(path, place=PLACE, crs=CRS, datum=datum)
        assert caught.value.details["reason"] == "datum_mismatch"

    given = Datum("PL-EVRF2007-NH", "2000.0")
    assert from_series(path, place=PLACE, crs=CRS, datum=given).datum == given


def test_a_shift_names_the_system_it_moves_to_in_either_form(tmp_path: Path) -> None:
    document = json.loads((BOUNDARY / "oceanolog_sealevel_datum.json").read_text())
    body = document.get("result", document)
    old = tmp_path / "old.json"
    old.write_text(json.dumps(document), encoding="utf-8")
    body["vertical_crs"] = body.pop("datum")
    new = tmp_path / "new.json"
    new.write_text(json.dumps(document), encoding="utf-8")
    level = from_series(
        _sea_level(tmp_path),
        place=PLACE,
        crs=CRS,
        datum=Datum(body["series_datum"], "2000.0"),
    )

    assert shift_to_datum(level, new).datum == shift_to_datum(level, old).datum


def test_a_boundary_file_names_its_system_in_either_form(tmp_path: Path) -> None:
    path = tmp_path / "sea.nc"
    toy = boundary_set()
    write_boundary_file(path, toy)
    with netCDF4.Dataset(path, "a") as dataset:
        level = dataset.variables["water_level"]
        level.delncattr("datum_name")
        level.delncattr("datum_epoch")
        level.setncatts({"vertical_crs": "EPSG:9651", "vertical_epoch": "2000.0"})

    read = read_boundary_file(path)

    assert read.datum == Datum("EPSG:9651", "2000.0")
    same_datum(read.datum, toy.datum, what="the two files")
    np.testing.assert_array_equal(read.series["water_level"], toy.series["water_level"])


def test_a_name_outside_the_table_of_heights_stays_as_it_is() -> None:
    assert height_system("MSL 1986-2005") == "MSL 1986-2005"


@pytest.mark.parametrize("document", ["swmm", "couple", "rain", "results", "boundary"])
def test_a_published_schema_takes_the_present_names(document: str) -> None:
    schema = json.loads(
        resources.files("hydraulik")
        .joinpath("schemas", f"hydraulik-{document}-1.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)

    def objects(node: Any) -> Any:
        if isinstance(node, dict):
            yield node
            for value in node.values():
                yield from objects(value)
        elif isinstance(node, list):
            for value in node:
                yield from objects(value)

    deprecated = 0
    for node in objects(schema):
        for name, form in (node.get("properties") or {}).items():
            if isinstance(form, dict) and form.get("deprecated"):
                deprecated += 1
                assert name not in node.get("required", [])
    assert deprecated
