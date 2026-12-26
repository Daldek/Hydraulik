"""The producers' files as boundaries: Hydrolog, Obserwator and Oceanolog.

Fixtures (``tests/fixtures/boundary``), made by hand in the producers' layouts:
``obserwator_sea_level_hourly.csv`` and ``obserwator_q_daily.csv`` follow the CSV of
``obserwator series export`` (Obserwator v3.9.4, ``store/export.py``: CRLF rows, a
sub-daily series with ``time`` and ``<V>_tier``; the daily one is saved with a BOM);
``obserwator_sea_level_hourly.json`` is the first 12 hours of Oceanolog v0.2.0's
``tests/fixtures/sealevel_warnemuende_2023-10.json`` with its keys kept;
``obserwator_q_daily_envelope.json`` is a daily discharge export inside an
``obserwator-result/1`` envelope. ``oceanolog_tide_harmonics.json`` is the case
``example-2`` of Oceanolog v0.2.0's ``tests/reference/tide/harmonics.json`` with its
``series_datum`` named, ``oceanolog_tide_harmonics_envelope.json`` the case
``example-1`` (its first six constituents) in an ``oceanolog-result/1`` envelope;
``oceanolog_sealevel_datum.json`` is the case ``example-1`` of
``tests/reference/sealevel/datum.json`` in its envelope and
``oceanolog_sealevel_datum_shift.json`` the case ``example-2`` (rule ``shift``) with
its ``series_datum`` named. ``hydrolog_node-hydrograph_J2.csv`` is a node hydrograph
with the trailing ``attribution`` and ``terms_notice`` columns.
"""

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydraulik import __version__
from hydraulik.boundary.adapters import (
    from_harmonics,
    from_hydrograph,
    from_series,
    shift_to_datum,
)
from hydraulik.boundary.model import BoundarySet, Datum, Place, same_datum
from hydraulik.boundary.netcdf import read_boundary_file, write_boundary_file
from hydraulik.exceptions import InputDataError, InvalidInputError, NotFoundError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
BOUNDARY = FIXTURES / "boundary"
OUT = FIXTURES / "hydrolog" / "out" / "hydrolog_node-hydrograph_OUT.csv"

PLACE = Place("Warnemuende", 12.103, 54.18, "sea")
CRS = "EPSG:4326"
BSCD = Datum("BSCD2000(DHHN2016)", "2000.0")
START_2026_S = 1_767_225_600.0  # 2026-01-01T00:00:00Z
OCT_2023_S = 1_696_118_400.0  # 2023-10-01T00:00:00Z
NOON_2023_06_01_S = 1_685_620_800.0  # 2023-06-01T12:00:00Z

COPERNICUS = (
    "Generated using E.U. Copernicus Marine Service Information; "
    "https://doi.org/10.48670/moi-00032"
)
IMGW_SOURCE = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – "
    "Państwowy Instytut Badawczy"
)
IMGW_PROCESSED = (
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu "
    "Badawczego zostały przetworzone"
)
IMGW_TERMS = "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(name: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads((BOUNDARY / name).read_text("utf-8"))
    return document


def _dump(path: Path, document: object) -> Path:
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


def _series(boundary: BoundarySet, quantity: str) -> list[float]:
    return [float(value) for value in boundary.series[quantity][:, 0]]


def _details(caught: pytest.ExceptionInfo[Any]) -> dict[str, Any]:
    details: dict[str, Any] = caught.value.details
    return details


def _reason(caught: pytest.ExceptionInfo[Any]) -> object:
    return _details(caught).get("reason")


def _sea_level() -> BoundarySet:
    return from_series(
        BOUNDARY / "obserwator_sea_level_hourly.csv", place=PLACE, crs=CRS, datum=BSCD
    )


# --- Hydrolog: the node hydrograph -------------------------------------------------


def test_a_hydrolog_hydrograph_is_a_discharge_from_its_start() -> None:
    boundary = from_hydrograph(OUT, place=PLACE, crs=CRS, start_s=START_2026_S)

    assert boundary.kind == "timeSeries" and boundary.quantities == ("discharge",)
    assert boundary.datum is None
    # 15 rows every 5 minutes from minute 0 at 2026-01-01T00:00:00Z.
    assert boundary.times_s[0] == START_2026_S
    assert boundary.times_s[-1] == START_2026_S + 70 * 60
    assert np.all(np.diff(boundary.times_s) == 300.0)
    assert _series(boundary, "discharge")[:3] == [
        0.0,
        0.0221301775147929,
        0.0773145197997269,
    ]
    assert boundary.source == (
        f"hydraulik {__version__} from hydrolog-hydrograph-csv {OUT.name}"
    )
    assert "2026-01-01T00:00:00Z" in boundary.history[0]
    assert dict(boundary.provenance) == {
        "producer": {"tool": "hydraulik", "version": __version__},
        "inputs": [
            {
                "format": "hydrolog-hydrograph-csv",
                "name": OUT.name,
                "sha256": _sha256(OUT),
            }
        ],
    }


def test_the_hydrograph_passes_on_its_attribution() -> None:
    path = BOUNDARY / "hydrolog_node-hydrograph_J2.csv"
    boundary = from_hydrograph(path, place=PLACE, crs=CRS, start_s=0.0)

    assert _series(boundary, "discharge") == [0.0, 0.5, 1.25, 0.75]
    assert boundary.attribution.lines == (IMGW_SOURCE, IMGW_PROCESSED)
    assert boundary.attribution.notice == (IMGW_TERMS,)


@pytest.mark.parametrize(
    "text",
    [
        "time_min,flow\n0,1\n5,2\n",  # not Hydrolog's columns
        "time_min,discharge_m3s\n0,1\n",  # one row is no series
        "time_min,discharge_m3s\n0,1\n0,2\n",  # time does not increase
    ],
)
def test_a_malformed_hydrograph_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "hydrograph.csv"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(InputDataError) as caught:
        from_hydrograph(path, place=PLACE, crs=CRS, start_s=0.0)

    assert _reason(caught) == "invalid_hydrograph"
    assert caught.value.details["path"] == str(path)
    assert "hydrolog route network" in (caught.value.hint or "")


def test_a_hydrograph_without_a_start_instant_is_refused() -> None:
    with pytest.raises(InvalidInputError) as caught:
        from_hydrograph(OUT, place=PLACE, crs=CRS, start_s=math.nan)

    assert _reason(caught) == "invalid_times"


# --- Obserwator: the series export --------------------------------------------------


def test_an_hourly_sea_level_csv_is_a_water_level_on_the_given_datum() -> None:
    path = BOUNDARY / "obserwator_sea_level_hourly.csv"
    boundary = _sea_level()

    assert boundary.quantities == ("water_level",) and boundary.datum == BSCD
    assert list(boundary.times_s) == [OCT_2023_S + 3600.0 * hour for hour in range(6)]
    values = _series(boundary, "water_level")
    # The missing hour (02:00, flagged missing) stays as NaN.
    assert values[:2] == [0.061, 0.091] and math.isnan(values[2])
    assert values[3:] == [0.131, 0.161, 0.171]
    assert boundary.attribution.lines == (COPERNICUS,)
    assert "1 missing" in boundary.history[0]
    assert boundary.provenance["inputs"] == [
        {
            "format": "obserwator-series-csv",
            "name": path.name,
            "sha256": _sha256(path),
        }
    ]


def test_a_daily_discharge_csv_with_a_bom_places_each_day_at_noon() -> None:
    boundary = from_series(BOUNDARY / "obserwator_q_daily.csv", place=PLACE, crs=CRS)

    assert boundary.quantities == ("discharge",) and boundary.datum is None
    assert list(boundary.times_s) == [
        NOON_2023_06_01_S + 86400.0 * day for day in range(4)
    ]
    values = _series(boundary, "discharge")
    assert values[:2] == [12.4, 13.1] and math.isnan(values[2]) and values[3] == 11.8
    assert boundary.attribution.lines == (IMGW_SOURCE, IMGW_PROCESSED)
    assert boundary.attribution.notice == (IMGW_TERMS,)
    assert "12:00 UTC" in boundary.history[0]


def test_lf_rows_without_a_bom_read_like_the_crlf_file(tmp_path: Path) -> None:
    source = BOUNDARY / "obserwator_sea_level_hourly.csv"
    text = source.read_bytes().decode("utf-8").replace("\r\n", "\n")
    path = tmp_path / "sea_level.csv"
    path.write_text(text, encoding="utf-8")

    crlf, lf = _sea_level(), from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert np.array_equal(crlf.times_s, lf.times_s)
    assert np.array_equal(
        crlf.series["water_level"], lf.series["water_level"], equal_nan=True
    )


def test_the_json_export_is_read_bare_and_in_its_envelope() -> None:
    bare_path = BOUNDARY / "obserwator_sea_level_hourly.json"
    bare = from_series(bare_path, place=PLACE, crs=CRS, datum=BSCD)
    wrapped = from_series(
        BOUNDARY / "obserwator_q_daily_envelope.json", place=PLACE, crs=CRS
    )
    daily_csv = from_series(BOUNDARY / "obserwator_q_daily.csv", place=PLACE, crs=CRS)

    assert list(bare.times_s) == [OCT_2023_S + 3600.0 * hour for hour in range(12)]
    assert _series(bare, "water_level") == [
        0.061,
        0.091,
        0.121,
        0.131,
        0.161,
        0.171,
        0.191,
        0.201,
        0.201,
        0.201,
        0.171,
        0.161,
    ]
    assert bare.attribution.lines == (COPERNICUS,)
    assert bare.provenance["inputs"][0]["format"] == "obserwator-series-export/1"
    assert bare.provenance["inputs"][0]["sha256"] == _sha256(bare_path)
    # The envelope's daily export holds what the daily CSV holds.
    assert np.array_equal(wrapped.times_s, daily_csv.times_s)
    assert np.array_equal(
        wrapped.series["discharge"], daily_csv.series["discharge"], equal_nan=True
    )
    assert wrapped.attribution == daily_csv.attribution


@pytest.mark.parametrize(
    ("header", "found"),
    [
        ("H [cm]", "H [cm]"),  # a gauge's stage is not a level on a datum
        ("sea_level [cm]", "sea_level [cm]"),  # the right variable, another unit
    ],
)
def test_a_variable_hydraulik_does_not_read_is_refused(
    tmp_path: Path, header: str, found: str
) -> None:
    path = tmp_path / "series.csv"
    path.write_text(
        f"date,year,{header},flag\r\n2023-06-01,2023,1,value\r\n", encoding="utf-8"
    )

    with pytest.raises(InvalidInputError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert _reason(caught) == "unsupported_variable"
    assert caught.value.details["value"] == [found]
    assert caught.value.details["allowed"] == ["sea_level [m]", "Q [m3/s]"]


def test_a_json_export_of_several_variables_is_refused(tmp_path: Path) -> None:
    document = _json("obserwator_sea_level_hourly.json")
    document["variables"]["T"] = {"unit": "degC", "note": None}
    path = _dump(tmp_path / "series.json", document)

    with pytest.raises(InvalidInputError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert _reason(caught) == "unsupported_variable"
    assert caught.value.details["value"] == ["T [degC]"]


def test_a_sea_level_needs_the_datum_from_the_caller() -> None:
    with pytest.raises(InvalidInputError) as caught:
        from_series(BOUNDARY / "obserwator_sea_level_hourly.csv", place=PLACE, crs=CRS)

    assert _reason(caught) == "datum_missing"
    assert caught.value.details["option"] == "datum_name"
    assert "sea_level_datum" in (caught.value.hint or "")


def test_a_datum_the_file_names_must_be_the_callers(tmp_path: Path) -> None:
    document = _json("obserwator_sea_level_hourly.json")
    document["sea_level_datum"] = "BSCD2000(DHHN2016)"
    named = _dump(tmp_path / "named.json", document)
    other = Datum("NAP", "2000.0")
    path = tmp_path / "other.csv"
    path.write_text(
        "time,year,sea_level [m],sea_level_flag,sea_level_datum\r\n"
        "2023-10-01T00:00:00Z,2023,0.061,value,BSCD2000(DHHN2016)\r\n"
        "2023-10-01T01:00:00Z,2023,0.091,value,BSCD2000(DHHN2016)\r\n",
        encoding="utf-8",
    )

    assert from_series(named, place=PLACE, crs=CRS, datum=BSCD).datum == BSCD
    with pytest.raises(InvalidInputError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=other)
    assert _reason(caught) == "datum_mismatch"


def test_a_discharge_takes_no_datum() -> None:
    with pytest.raises(InvalidInputError) as caught:
        from_series(
            BOUNDARY / "obserwator_q_daily.csv", place=PLACE, crs=CRS, datum=BSCD
        )

    assert _reason(caught) == "option_not_applicable"


@pytest.mark.parametrize(
    "rows",
    [
        # one value and one missing hour are not a series
        "2023-10-01T00:00:00Z,2023,0.061,value\r\n2023-10-01T01:00:00Z,2023,,missing",
        # a value accumulated over several periods is not the value of one
        (
            "2023-10-01T00:00:00Z,2023,0.061,value\r\n"
            "2023-10-01T01:00:00Z,2023,0.091,accumulated"
        ),
        # a flag Obserwator does not write
        "2023-10-01T00:00:00Z,2023,0.061,value\r\n2023-10-01T01:00:00Z,2023,0.091,ok",
        # a value flagged missing
        (
            "2023-10-01T00:00:00Z,2023,0.061,value\r\n"
            "2023-10-01T01:00:00Z,2023,0.091,missing"
        ),
        # the hours do not increase
        "2023-10-01T01:00:00Z,2023,0.061,value\r\n2023-10-01T00:00:00Z,2023,0.091,value",
        # not a number
        "2023-10-01T00:00:00Z,2023,high,value\r\n2023-10-01T01:00:00Z,2023,0.1,value",
        # dates in digits alone
        "20231001,2023,0.061,value\r\n20231002,2023,0.1,value",
    ],
)
def test_a_malformed_series_is_refused(tmp_path: Path, rows: str) -> None:
    path = tmp_path / "series.csv"
    path.write_text(
        f"time,year,sea_level [m],sea_level_flag\r\n{rows}\r\n", encoding="utf-8"
    )

    with pytest.raises(InputDataError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert _reason(caught) == "invalid_series"
    assert caught.value.details["path"] == str(path)
    assert "obserwator series export" in (caught.value.hint or "")


def _series_variant(change: str) -> dict[str, Any]:
    document = _json("obserwator_sea_level_hourly.json")
    if change == "schema":
        document = {"schema": "obserwator-stations/1"}
    elif change == "time_unit":
        document["time_unit"] = "day"  # its times are hours
    elif change == "month":
        document["time_unit"] = "month"
    elif change == "length":
        document["columns"]["sea_level"].pop()
    return document


@pytest.mark.parametrize("change", ["schema", "time_unit", "month", "length"])
def test_a_json_document_that_is_not_a_series_is_refused(
    tmp_path: Path, change: str
) -> None:
    path = _dump(tmp_path / "series.json", _series_variant(change))

    with pytest.raises(InputDataError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert _reason(caught) == "invalid_series"


# --- Oceanolog: the tidal constituents ----------------------------------------------


def test_the_significant_constituents_are_a_harmonic_water_level() -> None:
    path = BOUNDARY / "oceanolog_tide_harmonics.json"
    boundary = from_harmonics(path, place=PLACE, crs=CRS, datum_epoch="2000.0")

    harmonics = boundary.harmonics
    assert harmonics is not None and boundary.kind == "harmonic"
    assert boundary.times_s.size == 0 and not boundary.series
    assert boundary.datum == Datum("BSCD2000(DHHN2016)", "2000.0")
    # K1 and 3MK7 are not significant in the analysis.
    assert harmonics.constituents == ("M2", "2MK5")
    assert harmonics.amplitude_m.tolist() == [
        [0.058206909873492786, 0.003525250852088804]
    ]
    assert harmonics.phase_deg.tolist() == [[159.64644908751248, 327.94774001681145]]
    assert harmonics.mean_level_m.tolist() == [0.16275215295304382]
    # The trend of +0.0058 m/day is recorded, not applied.
    assert any("+0.00579923" in line for line in boundary.history)
    assert boundary.provenance["inputs"] == [
        {
            "format": "oceanolog-tide-harmonics/1",
            "name": path.name,
            "sha256": _sha256(path),
        }
    ]


def test_every_constituent_or_those_named_can_be_taken() -> None:
    path = BOUNDARY / "oceanolog_tide_harmonics.json"
    every = from_harmonics(
        path, place=PLACE, crs=CRS, datum_epoch="2000.0", significant_only=False
    )
    named = from_harmonics(
        path, place=PLACE, crs=CRS, datum_epoch="2000.0", constituents=["K1", "M2"]
    )

    assert every.harmonics is not None and named.harmonics is not None
    assert every.harmonics.constituents == ("M2", "K1", "3MK7", "2MK5")
    # Named constituents keep the order asked for and ignore the significance.
    assert named.harmonics.constituents == ("K1", "M2")
    assert named.harmonics.amplitude_m.tolist() == [
        [0.022247678692052606, 0.058206909873492786]
    ]


def test_a_constituent_the_analysis_lacks_or_named_twice_is_refused() -> None:
    path = BOUNDARY / "oceanolog_tide_harmonics.json"

    with pytest.raises(InvalidInputError) as unknown:
        from_harmonics(
            path, place=PLACE, crs=CRS, datum_epoch="2000.0", constituents=["M2", "S2"]
        )
    with pytest.raises(InvalidInputError) as twice:
        from_harmonics(
            path, place=PLACE, crs=CRS, datum_epoch="2000.0", constituents=["M2", "M2"]
        )

    assert _reason(unknown) == "unknown_constituent"
    assert unknown.value.details["value"] == ["S2"]
    assert unknown.value.details["allowed"] == ["M2", "K1", "3MK7", "2MK5"]
    assert _reason(twice) == "duplicate_constituent"


def test_the_harmonics_envelope_is_read_with_its_attribution() -> None:
    boundary = from_harmonics(
        BOUNDARY / "oceanolog_tide_harmonics_envelope.json",
        place=PLACE,
        crs=CRS,
        datum_epoch="2000.0",
    )

    assert boundary.harmonics is not None
    assert boundary.harmonics.constituents == ("MM", "MSF", "M2", "ALP1", "Q1", "O1")
    assert boundary.harmonics.mean_level_m.tolist() == [0.2644641090169036]
    assert boundary.attribution.lines == (COPERNICUS,)


def test_an_analysis_without_trend_records_none(tmp_path: Path) -> None:
    document = _json("oceanolog_tide_harmonics.json")
    document["analyses"][0]["trend_m_per_day"] = 0.0
    path = _dump(tmp_path / "harmonics.json", document)

    boundary = from_harmonics(path, place=PLACE, crs=CRS, datum_epoch="2000.0")

    assert len(boundary.history) == 1 and "trend" not in boundary.history[0]


def _harmonics_variant(tmp_path: Path, change: str) -> Path:
    document = _json("oceanolog_tide_harmonics.json")
    analysis = document["analyses"][0]
    if change == "several_analyses":
        document["analyses"] = [analysis, analysis]
    elif change == "datum_missing":
        document["series_datum"] = None
    elif change == "no_constituents":
        for constituent in analysis["constituents"]:
            constituent["significant"] = False
    elif change == "name_twice":
        analysis["constituents"][1]["name"] = "M2"
    elif change == "negative_amplitude":
        analysis["constituents"][0]["amplitude_m"] = -0.1
    elif change == "schema":
        document["schema"] = "oceanolog-sealevel-datum/1"
    return _dump(tmp_path / "harmonics.json", document)


@pytest.mark.parametrize(
    ("change", "error", "reason"),
    [
        ("several_analyses", InvalidInputError, "several_analyses"),
        ("datum_missing", InputDataError, "datum_missing"),
        ("no_constituents", InputDataError, "no_constituents"),
        ("name_twice", InputDataError, "invalid_harmonics"),
        ("negative_amplitude", InputDataError, "invalid_harmonics"),
        ("schema", InputDataError, "invalid_harmonics"),
    ],
)
def test_harmonics_a_boundary_cannot_take_are_refused(
    tmp_path: Path, change: str, error: type[Exception], reason: str
) -> None:
    path = _harmonics_variant(tmp_path, change)

    with pytest.raises(error) as caught:
        from_harmonics(path, place=PLACE, crs=CRS, datum_epoch="2000.0")

    assert _reason(caught) == reason
    assert "oceanolog tide harmonics" in (getattr(caught.value, "hint", "") or "")


# --- Oceanolog: the datum shift -----------------------------------------------------


def test_the_reference_years_shift_a_level_to_their_mean() -> None:
    path = BOUNDARY / "oceanolog_sealevel_datum.json"
    before = _sea_level()

    after = shift_to_datum(before, path)

    shift_m = -0.14678767123287673
    assert after.datum == Datum("mean sea level 2023", "2023")
    assert np.allclose(
        after.series["water_level"],
        before.series["water_level"] + shift_m,
        equal_nan=True,
        rtol=0.0,
        atol=1e-15,
    )
    assert _series(after, "water_level")[0] == pytest.approx(0.061 + shift_m, abs=1e-15)
    assert "reference_years" in after.history[-1] and path.name in after.history[-1]
    assert after.provenance["inputs"] == [
        *before.provenance["inputs"],
        {
            "format": "oceanolog-sealevel-datum/1",
            "name": path.name,
            "sha256": _sha256(path),
        },
    ]
    assert after.attribution.lines == (COPERNICUS,)


def test_several_reference_years_name_the_epoch(tmp_path: Path) -> None:
    document = _json("oceanolog_sealevel_datum.json")
    document["result"]["first_year"] = 2022
    path = _dump(tmp_path / "datum.json", document)

    after = shift_to_datum(_sea_level(), path)

    assert after.datum == Datum("mean sea level 2023", "2022-2023")


def test_a_plain_shift_keeps_the_epoch_and_moves_the_mean_level() -> None:
    harmonic = from_harmonics(
        BOUNDARY / "oceanolog_tide_harmonics.json",
        place=PLACE,
        crs=CRS,
        datum_epoch="2000.0",
    )

    after = shift_to_datum(harmonic, BOUNDARY / "oceanolog_sealevel_datum_shift.json")

    assert after.datum == Datum("PNP Warnemünde (NHN - 4.979 m)", "2000.0")
    assert after.harmonics is not None
    assert after.harmonics.mean_level_m.tolist() == [0.16275215295304382 + 4.979]


def _datum_variant(tmp_path: Path, **fields: object) -> Path:
    document = _json("oceanolog_sealevel_datum_shift.json")
    document.update(fields)
    return _dump(tmp_path / "datum.json", document)


@pytest.mark.parametrize(
    ("fields", "error", "reason"),
    [
        ({"series_datum": "NAP"}, InvalidInputError, "datum_mismatch"),
        ({"series_datum": None}, InputDataError, "datum_missing"),
        ({"datum_rule": "median"}, InputDataError, "invalid_datum_shift"),
        ({"shift_m": None}, InputDataError, "invalid_datum_shift"),
        (
            {"schema": "oceanolog-tide-harmonics/1"},
            InputDataError,
            "invalid_datum_shift",
        ),
    ],
)
def test_a_shift_that_does_not_fit_the_boundary_is_refused(
    tmp_path: Path, fields: dict[str, object], error: type[Exception], reason: str
) -> None:
    path = _datum_variant(tmp_path, **fields)

    with pytest.raises(error) as caught:
        shift_to_datum(_sea_level(), path)

    assert _reason(caught) == reason
    assert _details(caught)["path"] == str(path)


def test_a_discharge_is_not_shifted() -> None:
    discharge = from_series(BOUNDARY / "obserwator_q_daily.csv", place=PLACE, crs=CRS)

    with pytest.raises(InvalidInputError) as caught:
        shift_to_datum(discharge, BOUNDARY / "oceanolog_sealevel_datum.json")

    assert _reason(caught) == "datum_without_water_level"


# --- every adapter ------------------------------------------------------------------


@pytest.mark.parametrize(
    "read",
    [
        lambda path: from_hydrograph(path, place=PLACE, crs=CRS, start_s=0.0),
        lambda path: from_series(path, place=PLACE, crs=CRS, datum=BSCD),
        lambda path: from_harmonics(path, place=PLACE, crs=CRS, datum_epoch="2000"),
        lambda path: shift_to_datum(_sea_level(), path),
    ],
    ids=["hydrograph", "series", "harmonics", "datum"],
)
def test_a_missing_file_is_not_found(tmp_path: Path, read: Any) -> None:
    with pytest.raises(NotFoundError) as caught:
        read(tmp_path / "absent.json")

    assert _reason(caught) == "path_missing"


def test_an_adapted_boundary_survives_the_netcdf_file(tmp_path: Path) -> None:
    boundary = shift_to_datum(_sea_level(), BOUNDARY / "oceanolog_sealevel_datum.json")
    path = tmp_path / "sea.nc"

    write_boundary_file(path, boundary)
    back = read_boundary_file(path)

    assert back.places == boundary.places
    same_datum(back.datum, boundary.datum, what="the file and its source")
    assert np.array_equal(back.times_s, boundary.times_s)
    assert np.allclose(
        back.series["water_level"],
        boundary.series["water_level"],
        equal_nan=True,
        rtol=0.0,
        atol=1e-12,
    )
    assert back.attribution == boundary.attribution
    assert back.history == boundary.history
    assert dict(back.provenance) == dict(boundary.provenance)


def test_a_column_without_a_name_and_an_empty_flag_say_nothing(tmp_path: Path) -> None:
    """The remarks under an empty header were read as the height system."""
    path = tmp_path / "level.csv"
    path.write_text(
        "time,sea_level [m],sea_level_flag,\n"
        "2026-01-01T00:00:00Z,0.5,,calm\n"
        "2026-01-01T01:00:00Z,0.6,value,wind\n",
        encoding="utf-8",
    )

    boundary = from_series(path, place=PLACE, crs=CRS, datum=BSCD)

    assert _series(boundary, "water_level") == [0.5, 0.6]


def _daily(tmp_path: Path, interval: object) -> Path:
    document = _json("obserwator_q_daily_envelope.json")
    document["result"]["variables"]["Q"]["interval"] = interval
    path = tmp_path / "daily.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("interval", "hours_after_noon"),
    [
        ({"zone": "UTC", "start": "06:00", "length": "P1D", "label": "start"}, 6.0),
        ({"zone": "UTC", "start": "06:00", "length": "P1D", "label": "end"}, -18.0),
        ({"zone": "UTC", "start": "18:00", "length": "P1D", "label": "end"}, -6.0),
        ({"zone": "UTC", "start": "00:00", "length": "P1D", "label": "start"}, 0.0),
        (
            {
                "zone": "Europe/Warsaw",
                "start": "00:00",
                "length": "P1D",
                "label": "start",
            },
            -2.0,
        ),
        ({"known": False}, 0.0),
        (None, 0.0),
    ],
)
def test_a_daily_value_stands_in_the_middle_of_its_interval(
    tmp_path: Path, interval: object, hours_after_noon: float
) -> None:
    # Nogat DAT-3.3.
    boundary = from_series(_daily(tmp_path, interval), place=PLACE, crs=CRS)

    assert boundary.times_s[0] == NOON_2023_06_01_S + hours_after_noon * 3600.0
    np.testing.assert_allclose(np.diff(boundary.times_s), 86400.0)


def test_a_day_has_the_interval_of_its_own_period(tmp_path: Path) -> None:
    # Nogat DAT-3.3: as Obserwator writes a meaning that changed (its ADR-070).
    morning = {"zone": "UTC", "start": "06:00", "length": "P1D", "label": "start"}
    periods = [
        {"from": "2023-06-03", "to": "2023-06-03", **morning},
        {"to": "2023-06-01", "known": False},
    ]

    boundary = from_series(
        _daily(tmp_path, {"known": False, "periods": periods}), place=PLACE, crs=CRS
    )

    # 1 June: not known; 2 June: in no period; 3 June: 18:00; after it none again.
    hours = (boundary.times_s - NOON_2023_06_01_S) / 3600.0
    assert list(hours[:3]) == [0.0, 24.0, 54.0]
    assert (
        "to 2023-06-01 at 12:00 UTC, from 2023-06-03 to 2023-06-03 in the middle"
        in (boundary.history[0])
    )


@pytest.mark.parametrize(
    "interval",
    [
        {"zone": "UTC", "start": "06:00", "length": "P1D"},
        {"zone": "Nowhere/Here", "start": "06:00", "length": "P1D", "label": "end"},
        {"zone": "UTC", "start": "6 rano", "length": "P1D", "label": "end"},
        {"zone": "UTC", "start": "06:00", "length": "one day", "label": "end"},
        {"zone": "UTC", "start": "06:00", "length": "P0D", "label": "end"},
        {"zone": "Europe/Warsaw", "start": "06:00Z", "length": "P1D", "label": "end"},
        "06:00",
        {"known": False, "periods": []},
        {"known": False, "periods": [{"from": "2023-06-02", "to": "2023-06-01"}]},
        {"known": False, "periods": [{"from": "June"}]},
        {"known": False, "periods": [{"to": "2023-06-02"}, {"from": "2023-06-02"}]},
        {"known": False, "periods": [{"from": "2023-06-01", "zone": "UTC"}]},
    ],
)
def test_an_interval_that_cannot_be_read_is_refused(
    tmp_path: Path, interval: object
) -> None:
    with pytest.raises(InputDataError) as caught:
        from_series(_daily(tmp_path, interval), place=PLACE, crs=CRS)

    assert caught.value.details["reason"] == "invalid_series"


def test_a_time_without_a_zone_is_utc_in_a_csv_and_malformed_in_json(
    tmp_path: Path,
) -> None:
    # Nogat DAT-3.2.
    text = (BOUNDARY / "obserwator_sea_level_hourly.csv").read_text("utf-8-sig")
    table = tmp_path / "level.csv"
    table.write_text(text.replace("Z,", ","), encoding="utf-8")
    whole = from_series(
        BOUNDARY / "obserwator_sea_level_hourly.csv", place=PLACE, crs=CRS, datum=BSCD
    )

    boundary = from_series(table, place=PLACE, crs=CRS, datum=BSCD)

    np.testing.assert_array_equal(boundary.times_s, whole.times_s)
    assert [n["code"] for n in boundary.notices] == ["assumed_utc"]
    assert whole.notices == ()

    document = _json("obserwator_sea_level_hourly.json")
    times = document["columns"]["time"]
    document["columns"]["time"] = [text.removesuffix("Z") for text in times]
    path = tmp_path / "level.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(InputDataError) as caught:
        from_series(path, place=PLACE, crs=CRS, datum=BSCD)
    assert caught.value.details["reason"] == "time_without_zone"
