"""``boundary build`` and ``boundary read``: a producer's file as a boundary file.

The inputs are the fixtures of ``tests/fixtures/boundary`` (described in
``test_boundary_adapters.py``); a file of several places is the toy bay of
:mod:`hydraulik.testing`.
"""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydraulik import build_boundary, check_command, read_boundary, run_command
from hydraulik.boundary.netcdf import read_boundary_file
from hydraulik.cli import main
from hydraulik.documents import BoundaryDocument, PlanDocument
from hydraulik.exceptions import (
    ConflictError,
    HydraulikError,
    InputDataError,
    InvalidInputError,
    MissingDependencyError,
    NotFoundError,
)
from hydraulik.testing import TOY_CRS, TOY_DATUM, write_boundary

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "boundary"
HYDROGRAPH = FIXTURES / "hydrolog_node-hydrograph_J2.csv"
SEA_LEVEL = FIXTURES / "obserwator_sea_level_hourly.csv"
DISCHARGE = FIXTURES / "obserwator_q_daily_envelope.json"
HARMONICS = FIXTURES / "oceanolog_tide_harmonics.json"
HARMONICS_ENVELOPE = FIXTURES / "oceanolog_tide_harmonics_envelope.json"
DATUM_YEARS = FIXTURES / "oceanolog_sealevel_datum.json"
DATUM_SHIFT = FIXTURES / "oceanolog_sealevel_datum_shift.json"

BSCD = {"name": "BSCD2000(DHHN2016)", "epoch": "2000.0"}
"""The datum of the gauge, by the name its producers use; its key is ``BSCD2000``."""
PLACE: dict[str, Any] = {"name": "sea", "x": 501000.0, "y": 601000.0, "crs": TOY_CRS}
RIVER: dict[str, Any] = {
    "name": "river",
    "x": 501000.0,
    "y": 600050.0,
    "crs": TOY_CRS,
}
IMGW_TERMS = "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"


def _heights(body: dict[str, Any]) -> tuple[str | None, str | None]:
    return body["vertical_crs"], body["vertical_epoch"]


def _built(document: BoundaryDocument | PlanDocument) -> dict[str, Any]:
    assert isinstance(document, BoundaryDocument)
    return document.to_dict()


def test_a_hydrograph_is_a_discharge_from_its_start_with_its_terms(
    tmp_path: Path,
) -> None:
    target = tmp_path / "river.nc"

    body = _built(
        build_boundary(
            hydrograph_file=HYDROGRAPH,
            start="2026-01-01T00:00:00Z",
            output=target,
            **RIVER,
        )
    )

    assert body["kind"] == "timeSeries" and _heights(body) == (None, None)
    assert body["quantities"] == ["discharge"]
    assert body["boundaries"] == [{"name": "river", "places": ["river"]}]
    assert body["time"] == {
        "start": "2026-01-01T00:00:00Z",
        "end": "2026-01-01T00:15:00Z",
        "steps": 4,
        "step_s": 300.0,
    }
    assert body["series"]["discharge"] == {
        "units": "m3 s-1",
        "min": 0.0,
        "max": 1.25,
        "missing": 0,
    }
    assert body["terms_notice"] == [IMGW_TERMS] and len(body["attribution"]) == 2
    [written] = body["files"]
    assert written["path"] == str(target) and written["status"] == "written"
    back = read_boundary_file(target)
    assert back.attribution.notice == (IMGW_TERMS,)
    assert back.places[0].x == 501000.0 and back.crs == TOY_CRS


def test_an_obserwator_sea_level_is_a_water_level_on_the_named_datum(
    tmp_path: Path,
) -> None:
    body = _built(
        build_boundary(
            series_file=SEA_LEVEL,
            datum_name=BSCD["name"],
            datum_epoch=BSCD["epoch"],
            output=tmp_path / "sea.nc",
            **PLACE,
        )
    )

    assert _heights(body) == ("BSCD2000", "2000.0") and body["quantities"] == [
        "water_level"
    ]
    assert body["series"]["water_level"]["missing"] == 1
    assert body["series"]["water_level"]["min"] == pytest.approx(0.061)
    assert body["time"]["steps"] == 6


def test_an_obserwator_discharge_in_its_envelope_takes_no_datum(tmp_path: Path) -> None:
    body = _built(
        build_boundary(series_file=DISCHARGE, output=tmp_path / "q.nc", **RIVER)
    )

    assert body["quantities"] == ["discharge"] and _heights(body) == (None, None)
    assert body["time"]["start"] == "2023-06-01T12:00:00Z"  # a daily mean at noon
    assert body["terms_notice"] == [IMGW_TERMS]


def test_oceanolog_harmonics_keep_the_significant_constituents_on_their_datum(
    tmp_path: Path,
) -> None:
    body = _built(
        build_boundary(
            harmonics_file=HARMONICS,
            datum_epoch="2000.0",
            output=tmp_path / "tide.nc",
            **PLACE,
        )
    )

    assert body["kind"] == "harmonic" and body["time"] is None
    assert _heights(body) == ("BSCD2000", "2000.0")
    assert [c["name"] for c in body["constituents"]] == ["M2", "2MK5"]
    assert body["mean_level_m"] == [pytest.approx(0.16275215295304382)]


def test_a_constituent_selection_and_a_datum_shift_reach_the_file(
    tmp_path: Path,
) -> None:
    target = tmp_path / "tide.nc"

    body = _built(
        build_boundary(
            harmonics_file=HARMONICS_ENVELOPE,
            datum_epoch="2000.0",
            datum_shift_file=DATUM_YEARS,
            constituents=["O1", "M2"],
            output=target,
            **PLACE,
        )
    )

    assert [c["name"] for c in body["constituents"]] == ["O1", "M2"]
    assert _heights(body) == ("mean sea level 2023", "2023")
    assert body["mean_level_m"] == [
        pytest.approx(0.2644641090169036 - 0.14678767123287673)
    ]
    assert "shifted" in body["history"][-1]
    assert [i["format"] for i in body["provenance"]["inputs"]] == [
        "oceanolog-tide-harmonics/1",
        "oceanolog-sealevel-datum/1",
    ]
    back = read_boundary_file(target)
    assert back.harmonics is not None and back.harmonics.constituents == ("O1", "M2")


def test_a_sea_level_shifted_by_a_plain_shift_keeps_its_epoch(tmp_path: Path) -> None:
    body = _built(
        build_boundary(
            series_file=SEA_LEVEL,
            datum_name=BSCD["name"],
            datum_epoch=BSCD["epoch"],
            datum_shift_file=DATUM_SHIFT,
            output=tmp_path / "sea.nc",
            **PLACE,
        )
    )

    assert _heights(body) == ("PNP Warnemünde (NHN - 4.979 m)", "2000.0")
    assert body["series"]["water_level"]["min"] == pytest.approx(0.061 + 4.979)


def test_check_reads_the_input_plans_the_file_and_writes_nothing(
    tmp_path: Path,
) -> None:
    plan = check_command(
        "boundary build",
        series_file=str(SEA_LEVEL),
        datum_name=BSCD["name"],
        datum_epoch=BSCD["epoch"],
        datum_shift_file=str(DATUM_SHIFT),
        output=str(tmp_path / "sea.nc"),
        **PLACE,
    )

    body = plan.to_dict()
    assert body["schema"] == "hydraulik-plan/1"
    assert [(t["name"], t["action"]) for t in body["targets"]] == [("sea.nc", "write")]
    assert body["blockers"] == [] and body["conflicts"] == []
    assert body["steps"][0].startswith("read sea_level [m]")
    assert "shifted by +4.979000 m" in body["steps"][1]
    assert "sea.nc" in body["steps"][-1]
    assert list(tmp_path.iterdir()) == []


def test_check_of_a_wrong_input_is_an_error_not_a_plan(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError) as caught:
        build_boundary(
            series_file=SEA_LEVEL, output=tmp_path / "sea.nc", check=True, **PLACE
        )

    assert caught.value.details["reason"] == "datum_missing"


def test_missing_packages_are_blockers_of_the_plan_and_refusals_of_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "hydraulik.operations._support.extra_found", lambda module: False
    )
    options: dict[str, Any] = {
        "hydrograph_file": HYDROGRAPH,
        "start": "2026-01-01T00:00:00Z",
        "output": tmp_path / "river.nc",
        **RIVER,
    }

    plan = build_boundary(check=True, **options)
    with pytest.raises(MissingDependencyError) as caught:
        build_boundary(**options)
    with pytest.raises(MissingDependencyError):
        read_boundary(boundary_file=tmp_path / "river.nc")

    body = plan.to_dict()
    assert [b["message"].split()[0] for b in body["blockers"]] == [
        "numpy",
        "netCDF4",
        "pyproj",
    ]
    assert body["steps"][0] == f"read the hydrograph {HYDROGRAPH.name}"
    assert caught.value.details["extras"] == ["model", "sfincs"]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("options", "option", "reason"),
    [
        ({}, "hydrograph_file", "missing_option"),
        (
            {"series_file": SEA_LEVEL, "harmonics_file": HARMONICS},
            "series_file",
            "exclusive_options",
        ),
        ({"hydrograph_file": HYDROGRAPH}, "start", "missing_option"),
        (
            {
                "hydrograph_file": HYDROGRAPH,
                "start": "2026-01-01T00:00:00Z",
                "datum_epoch": "2000.0",
            },
            "datum_epoch",
            "option_not_applicable",
        ),
        (
            {
                "hydrograph_file": HYDROGRAPH,
                "start": "2026-01-01T00:00:00Z",
                "datum_shift_file": DATUM_SHIFT,
            },
            "datum_shift_file",
            "option_not_applicable",
        ),
        (
            {"series_file": DISCHARGE, "start": "2026-01-01T00:00:00Z"},
            "start",
            "option_not_applicable",
        ),
        (
            {"series_file": DISCHARGE, "constituents": ["M2"]},
            "constituents",
            "option_not_applicable",
        ),
        ({"harmonics_file": HARMONICS}, "datum_epoch", "datum_missing"),
        (
            {"harmonics_file": HARMONICS, "datum_epoch": "2000.0", "datum_name": "NAP"},
            "datum_name",
            "option_not_applicable",
        ),
    ],
)
def test_a_combination_of_options_that_cannot_work_is_refused_before_reading(
    tmp_path: Path, options: dict[str, Any], option: str, reason: str
) -> None:
    with pytest.raises(InvalidInputError) as caught:
        build_boundary(output=tmp_path / "b.nc", **PLACE, **options)

    assert caught.value.details["reason"] == reason
    assert caught.value.details["option"] == option
    assert list(tmp_path.iterdir()) == []


def test_the_output_is_a_netcdf_file(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError) as caught:
        build_boundary(series_file=DISCHARGE, output=tmp_path / "q.csv", **RIVER)

    assert caught.value.details["reason"] == "not_allowed"
    assert caught.value.details["allowed"] == [".nc"]


@pytest.mark.parametrize(
    ("options", "error", "reason"),
    [
        ({"series_file": SEA_LEVEL}, InvalidInputError, "datum_missing"),
        (
            {"series_file": SEA_LEVEL, "datum_name": BSCD["name"]},
            InvalidInputError,
            "datum_missing",
        ),
        (
            {"series_file": DISCHARGE, "datum_name": "NAP", "datum_epoch": "2000.0"},
            InvalidInputError,
            "option_not_applicable",
        ),
        (
            {"series_file": DISCHARGE, "datum_shift_file": DATUM_SHIFT},
            InvalidInputError,
            "datum_without_water_level",
        ),
        (
            {
                "series_file": SEA_LEVEL,
                "datum_name": "NAP",
                "datum_epoch": "2000.0",
                "datum_shift_file": DATUM_SHIFT,
            },
            InvalidInputError,
            "datum_mismatch",
        ),
        (
            {
                "harmonics_file": HARMONICS,
                "datum_epoch": "2000.0",
                "constituents": ["S2"],
            },
            InvalidInputError,
            "unknown_constituent",
        ),
        (
            {"hydrograph_file": HYDROGRAPH, "start": "2026-01-01T00:00:00"},
            InvalidInputError,
            "time_without_zone",
        ),
        (
            {"hydrograph_file": SEA_LEVEL, "start": "2026-01-01T00:00:00Z"},
            InputDataError,
            "invalid_hydrograph",
        ),
        (
            {"harmonics_file": DATUM_SHIFT, "datum_epoch": "2000.0"},
            InputDataError,
            "invalid_harmonics",
        ),
        ({"series_file": FIXTURES / "absent.csv"}, NotFoundError, "path_missing"),
    ],
)
def test_the_adapters_refusals_pass_on_unchanged(
    tmp_path: Path,
    options: dict[str, Any],
    error: type[HydraulikError],
    reason: str,
) -> None:
    with pytest.raises(error) as caught:
        build_boundary(output=tmp_path / "b.nc", **PLACE, **options)

    assert caught.value.details["reason"] == reason
    assert list(tmp_path.iterdir()) == []


def test_the_catalog_refuses_two_inputs_and_a_crs_that_is_not_an_epsg_code(
    tmp_path: Path,
) -> None:
    common: dict[str, Any] = {**PLACE, "output": str(tmp_path / "b.nc")}

    with pytest.raises(InvalidInputError) as two:
        run_command(
            "boundary build",
            series_file=str(SEA_LEVEL),
            harmonics_file=str(HARMONICS),
            **common,
        )
    with pytest.raises(InvalidInputError) as crs:
        run_command(
            "boundary build", series_file=str(DISCHARGE), **{**common, "crs": "2180"}
        )

    assert two.value.details["group"] == "input"
    assert crs.value.details["option"] == "crs"


def test_an_existing_file_is_a_conflict_until_force_replaces_it(tmp_path: Path) -> None:
    options: dict[str, Any] = {
        "series_file": DISCHARGE,
        "output": tmp_path / "q.nc",
        **RIVER,
    }
    build_boundary(**options)

    with pytest.raises(ConflictError) as caught:
        build_boundary(**options)
    plan = build_boundary(check=True, **options)
    again = _built(build_boundary(force=True, **options))

    assert caught.value.details["reason"] == "output_exists"
    assert plan.to_dict()["conflicts"] == ["output_exists"]
    assert [f["status"] for f in again["files"]] == ["replaced"]


def test_the_cli_builds_a_file_that_boundary_read_describes_alike(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "sea.nc"
    built = main(
        [
            "boundary",
            "build",
            "--harmonics-file",
            str(HARMONICS_ENVELOPE),
            "--name",
            "sea",
            "--x",
            "501000",
            "--y",
            "601000",
            "--crs",
            "EPSG:2180",
            "--datum-epoch",
            "2000.0",
            "--constituents",
            "M2,O1",
            "--output",
            str(target),
            "--json",
        ]
    )
    written = json.loads(capsys.readouterr().out)
    read = main(["boundary", "read", "--boundary-file", str(target), "--json"])
    described = json.loads(capsys.readouterr().out)

    assert built == 0 and read == 0
    assert written["command"] == "boundary build"
    assert described["command"] == "boundary read"
    assert [c["name"] for c in written["result"]["constituents"]] == ["M2", "O1"]
    assert described["result"]["files"] == []
    assert {**written["result"], "files": []} == described["result"]


def test_the_cli_names_a_refused_option_in_its_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "boundary",
            "build",
            "--series-file",
            str(SEA_LEVEL),
            "--name",
            "sea",
            "--x",
            "501000",
            "--y",
            "601000",
            "--crs",
            "EPSG:2180",
            "--output",
            str(tmp_path / "sea.nc"),
        ]
    )

    stderr = capsys.readouterr().err.strip().splitlines()
    error = json.loads(stderr[-1])
    assert code == 2 and error["details"]["reason"] == "datum_missing"
    assert "układu wysokościowego" in stderr[0]  # the human line is Polish by default


def test_boundary_read_describes_every_place_of_the_toy_bay(tmp_path: Path) -> None:
    body = read_boundary(boundary_file=write_boundary(tmp_path / "bay.nc")).to_dict()

    assert _heights(body) == (TOY_DATUM.name, TOY_DATUM.epoch)
    assert body["boundaries"] == [
        {"name": "sea", "places": ["sea_1", "sea_2", "sea_3"]},
        {"name": "river", "places": ["river"]},
    ]
    assert set(body["series"]) == {"water_level", "discharge"}
    assert body["time"]["steps"] == 145 and body["files"] == []


def test_boundary_read_of_a_file_that_is_not_one_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "other.nc"
    other.write_bytes(np.arange(8, dtype=np.uint8).tobytes())

    with pytest.raises(InputDataError) as caught:
        read_boundary(boundary_file=other)
    with pytest.raises(NotFoundError):
        read_boundary(boundary_file=tmp_path / "absent.nc")

    assert caught.value.details["reason"] == "invalid_netcdf"
