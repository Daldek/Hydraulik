"""``hydraulik.testing`` builds valid files of ``hydraulik-boundary/1`` (DEV-10.6)."""

from pathlib import Path

import numpy as np
import pytest

from hydraulik.boundary.model import utc_seconds
from hydraulik.boundary.netcdf import describe_boundary, read_boundary_file
from hydraulik.exceptions import InvalidInputError
from hydraulik.testing import (
    TOY_CONSTITUENTS,
    TOY_DATUM,
    TOY_EXTENT_M,
    TOY_START,
    boundary_set,
    write_boundary,
)


@pytest.mark.parametrize("kind", ["timeSeries", "harmonic"])
def test_a_built_file_reads_back_as_the_set_it_was_built_from(
    tmp_path: Path, kind: str
) -> None:
    built = boundary_set(kind)  # type: ignore[arg-type]
    read = read_boundary_file(write_boundary(tmp_path / "toy.nc", kind))  # type: ignore[arg-type]

    assert read.kind == kind and read.datum == TOY_DATUM
    assert read.places == built.places
    if kind == "harmonic":
        assert read.harmonics is not None and built.harmonics is not None
        assert read.harmonics.constituents == TOY_CONSTITUENTS
        np.testing.assert_allclose(
            read.harmonics.amplitude_m, built.harmonics.amplitude_m
        )
    else:
        np.testing.assert_array_equal(read.times_s, built.times_s)
        for name in ("water_level", "discharge"):
            np.testing.assert_array_equal(read.series[name], built.series[name])


def test_the_toy_sea_lies_on_the_north_edge_and_the_river_enters_from_the_south() -> (
    None
):
    boundary = boundary_set(hours=6.0, step_min=30.0)
    west, south, east, north = TOY_EXTENT_M
    summary = describe_boundary(boundary)

    sea = [p for p in boundary.places if p.boundary == "sea"]
    assert [p.y for p in sea] == [north] * 3 and sea[0].x == west and sea[-1].x == east
    (river,) = (p for p in boundary.places if p.boundary == "river")
    assert south < river.y < north and summary["time"]["steps"] == 13
    assert boundary.times_s[0] == utc_seconds(TOY_START)
    assert [p["quantities"] for p in summary["places"]] == [["water_level"]] * 3 + [
        ["discharge"]
    ]


def test_a_series_without_two_instants_is_refused() -> None:
    with pytest.raises(InvalidInputError):
        boundary_set(hours=0.1, step_min=10.0)
