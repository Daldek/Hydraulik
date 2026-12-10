"""The boundary files of the SFINCS writer and the rules that make them."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydraulik.boundary.forcing import BoundaryFile
from hydraulik.boundary.model import Datum, Harmonics, utc_seconds
from hydraulik.engines.sfincs.boundary import (
    BoundaryPoint,
    DischargeForcing,
    WaterLevelForcing,
    forcing_from_boundaries,
)
from hydraulik.engines.sfincs.inp import read_inp
from hydraulik.engines.sfincs.model import ModelInputs, RegularGrid, write_model
from hydraulik.exceptions import HydraulikError, InvalidInputError
from hydraulik.testing import TOY_DATUM, TOY_START, boundary_set

GRID = RegularGrid(0.0, 0.0, 10.0, columns=3, rows=2)
TREF = datetime(2026, 1, 1, tzinfo=UTC)
EDGE = np.array([[False, False, False], [True, True, True]])  # the north row
SEA = (
    BoundaryPoint("sea.nc", "sea_1", "sea", 0.0, 20.0),
    BoundaryPoint("sea.nc", "sea_2", "sea", 30.0, 20.0),
)
LEVEL = WaterLevelForcing(
    points=SEA,
    times_s=np.array([0.0, 600.0]),
    level_m=np.array([[0.2, 0.25], [0.3, 0.35]]),
)
RIVER = DischargeForcing(
    points=(BoundaryPoint("river.nc", "river", "river", 5.0, 5.0),),
    times_s=np.array([0.0, 600.0]),
    discharge_m3s=np.array([[20.0], [50.0]]),
)


def _inputs(**changes: Any) -> ModelInputs:
    values: dict[str, Any] = {
        "grid": GRID,
        "elevation_m": np.zeros(GRID.shape),
        "active": np.ones(GRID.shape, dtype=bool),
        "tref": TREF,
        "tstop_s": 600.0,
        "water_level_edge": EDGE,
        "water_level": LEVEL,
        "discharge": RIVER,
    }
    values.update(changes)
    return ModelInputs(**values)


def _reason(call: Any) -> str:
    with pytest.raises(HydraulikError) as caught:
        call()
    return str(caught.value.details["reason"])


def test_a_time_series_boundary_is_written_as_bnd_bzs_src_and_dis(
    tmp_path: Path,
) -> None:
    files = write_model(tmp_path, _inputs())

    assert (tmp_path / "sfincs.bnd").read_text() == "0.000 20.000\n30.000 20.000\n"
    assert (tmp_path / "sfincs.bzs").read_text() == (
        "       0.0     0.2000     0.2500\n     600.0     0.3000     0.3500\n"
    )
    assert (tmp_path / "sfincs.src").read_text() == "5.000 5.000\n"
    assert (tmp_path / "sfincs.dis").read_text() == (
        "       0.0    20.0000\n     600.0    50.0000\n"
    )
    mask = np.frombuffer((tmp_path / "sfincs.msk").read_bytes(), dtype=np.int8)
    assert mask.tolist() == [1, 2, 1, 2, 1, 2]  # column by column, the north row is 2
    assert "tide" not in files and "precip" not in files
    keys = read_inp(tmp_path)
    assert (keys["tref"], keys["tstart"], keys["tstop"]) == (
        "20260101 000000",
        "20260101 000000",
        "20260101 001000",
    )
    assert (keys["bndfile"], keys["bzsfile"]) == ("sfincs.bnd", "sfincs.bzs")
    assert (keys["srcfile"], keys["disfile"]) == ("sfincs.src", "sfincs.dis")
    # without rain SFINCS has no cumprcp to write, so neither key is there
    assert "precipfile" not in keys and "storecumprcp" not in keys
    assert "bcafile" not in keys


def test_a_tide_is_written_as_one_bca_block_per_point_and_its_mean_level_in_bzs(
    tmp_path: Path,
) -> None:
    tide = WaterLevelForcing(
        points=SEA,
        times_s=np.array([0.0, 600.0]),
        level_m=np.array([[0.2, 0.25], [0.2, 0.25]]),
        constituents=("M2", "SIGMA1"),
        amplitude_m=np.array([[0.5, 0.01], [0.51, 0.011]]),
        phase_deg=np.array([[30.0, 200.5], [35.0, 201.0]]),
    )

    write_model(tmp_path, _inputs(water_level=tide, discharge=None))

    def header(place: str) -> list[str]:
        return [
            "[forcing]",
            "Name" + " " * 28 + "= " + place,
            "Function" + " " * 24 + "= astronomic",
            "Quantity" + " " * 24 + "= astronomic component",
            "Unit" + " " * 28 + "= -",
            "Quantity" + " " * 24 + "= waterlevelbnd amplitude",
            "Unit" + " " * 28 + "= m",
            "Quantity" + " " * 24 + "= waterlevelbnd phase",
            "Unit" + " " * 28 + "= deg",
        ]

    expected = [
        *header("sea_1"),
        "M2           0.500000      30.0000",
        "SIGMA1       0.010000     200.5000",
        "",
        *header("sea_2"),
        "M2           0.510000      35.0000",
        "SIGMA1       0.011000     201.0000",
    ]
    assert (tmp_path / "sfincs.bca").read_text().splitlines() == expected
    assert (tmp_path / "sfincs.bzs").read_text().splitlines()[-1] == (
        "     600.0     0.2000     0.2500"
    )
    assert read_inp(tmp_path)["bcafile"] == "sfincs.bca"


ALIAS = replace(
    LEVEL,
    constituents=("SIG1",),
    amplitude_m=np.ones((2, 1)),
    phase_deg=np.ones((2, 1)),
)
ON_THE_EDGE = replace(RIVER, points=(replace(RIVER.points[0], y_m=15.0),))
OUTSIDE = replace(RIVER, points=(replace(RIVER.points[0], y_m=-5.0),))


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"discharge": OUTSIDE}, "source_outside_domain"),
        ({"discharge": ON_THE_EDGE}, "source_on_boundary"),
        (
            {"water_level_edge": np.ones(GRID.shape, dtype=bool)},
            "water_level_edge_isolated",
        ),
        ({"water_level_edge": None}, "missing_option"),
        ({"water_level": None}, "missing_option"),
        ({"tstop_s": 1200.0}, "out_of_range"),
        ({"tref": datetime(2026, 1, 1)}, "invalid_time"),
        ({"water_level": ALIAS}, "constituent_unsupported"),
    ],
)
def test_boundaries_that_sfincs_cannot_take_are_refused_before_anything_is_written(
    tmp_path: Path, changes: dict[str, Any], reason: str
) -> None:
    assert _reason(lambda: write_model(tmp_path, _inputs(**changes))) == reason
    assert list(tmp_path.iterdir()) == []


def _toy(**changes: Any) -> BoundaryFile:
    return BoundaryFile("toy.nc", replace(boundary_set(), **changes))


def _forcing(
    *files: BoundaryFile, datum: Datum | None = TOY_DATUM, **period: str
) -> Any:
    start = utc_seconds(period.get("start", TOY_START))
    stop = utc_seconds(period.get("stop", "2026-01-02T00:00:00Z"))
    return forcing_from_boundaries(
        files, terrain_datum=datum, epsg=2180, start_s=start, stop_s=stop
    )


def test_the_places_of_the_toy_bay_become_three_bnd_points_and_one_src_point() -> None:
    forcing = _forcing(_toy())

    level, sources = forcing.water_level, forcing.discharge
    assert [p.place for p in level.points] == ["sea_1", "sea_2", "sea_3"]
    assert [p.place for p in sources.points] == ["river"]
    assert level.times_s[0] == 0.0 and level.times_s[-1] == 86400.0
    assert level.level_m.shape == (145, 3) and forcing.filled_values == 0
    assert sources.discharge_m3s[0, 0] == pytest.approx(20.0, abs=0.01)


def test_a_gap_inside_the_period_is_bridged_in_time_and_counted() -> None:
    toy = boundary_set()
    level = toy.series["water_level"].copy()
    expected = 0.5 * (level[10, 0] + level[12, 0])
    level[11, 0] = np.nan

    forcing = _forcing(_toy(series={**toy.series, "water_level": level}))

    assert forcing.filled_values == 1
    assert forcing.water_level.level_m[11, 0] == pytest.approx(expected)


def test_a_place_in_another_crs_is_moved_into_the_crs_of_the_model() -> None:
    pyproj = pytest.importorskip("pyproj")
    toy = boundary_set()
    to_wgs84 = pyproj.Transformer.from_crs("EPSG:2180", "EPSG:4326", always_xy=True)
    moved = [to_wgs84.transform(p.x, p.y) for p in toy.places]
    places = tuple(
        replace(p, x=x, y=y) for p, (x, y) in zip(toy.places, moved, strict=True)
    )

    forcing = _forcing(_toy(crs="EPSG:4326", places=places))

    first = forcing.water_level.points[0]
    assert (first.x_m, first.y_m) == pytest.approx((500000.0, 601000.0), abs=0.01)


@pytest.mark.parametrize(
    ("datum", "reason"),
    [(None, "datum_missing"), (Datum("PL-EVRF2007-NH", "1990.0"), "datum_mismatch")],
)
def test_a_water_level_must_be_on_the_stated_datum_of_the_terrain(
    datum: Datum | None, reason: str
) -> None:
    assert _reason(lambda: _forcing(_toy(), datum=datum)) == reason


def test_rules_of_the_contract_that_sfincs_enforces() -> None:
    harmonic = boundary_set("harmonic")
    unknown = replace(
        harmonic,
        harmonics=replace(
            harmonic.harmonics,  # type: ignore[type-var]
            constituents=("M2", "S2", "K1", "2MK5"),
        ),
    )
    toy = boundary_set()
    with_u = {**toy.series, "u": np.zeros_like(toy.series["water_level"])}

    assert (
        _reason(lambda: _forcing(_toy(), BoundaryFile("tide.nc", harmonic)))
        == "mixed_water_level_kinds"
    )
    assert (
        _reason(lambda: _forcing(BoundaryFile("tide.nc", unknown)))
        == "constituent_unsupported"
    )
    assert _reason(lambda: _forcing(_toy(series=with_u))) == (
        "boundary_quantity_unsupported"
    )
    assert (
        _reason(lambda: _forcing(_toy(), start="2025-12-31T00:00:00Z"))
        == "out_of_range"
    )


def test_two_tides_must_have_the_same_constituents_in_any_order() -> None:
    harmonic = boundary_set("harmonic")
    assert isinstance(harmonic.harmonics, Harmonics)
    reordered = replace(
        harmonic.harmonics,
        constituents=harmonic.harmonics.constituents[::-1],
        amplitude_m=harmonic.harmonics.amplitude_m[:, ::-1],
        phase_deg=harmonic.harmonics.phase_deg[:, ::-1],
    )
    fewer = replace(
        harmonic.harmonics,
        constituents=("M2", "S2"),
        amplitude_m=harmonic.harmonics.amplitude_m[:, :2],
        phase_deg=harmonic.harmonics.phase_deg[:, :2],
    )
    first = BoundaryFile("a.nc", harmonic)

    forcing = _forcing(
        first, BoundaryFile("b.nc", replace(harmonic, harmonics=reordered))
    )

    assert forcing.water_level.constituents == ("M2", "S2", "K1", "O1")
    np.testing.assert_allclose(
        forcing.water_level.amplitude_m[3:], harmonic.harmonics.amplitude_m
    )
    with pytest.raises(HydraulikError) as caught:
        _forcing(first, BoundaryFile("c.nc", replace(harmonic, harmonics=fewer)))
    assert caught.value.details["reason"] == "constituents_differ"
    assert isinstance(
        pytest.raises(
            InvalidInputError, lambda: _forcing(_toy(), stop=TOY_START)
        ).value,
        InvalidInputError,
    )
