"""The Tier B formulas of the data against exact arithmetic (Nogat CMP-3.6, CMP-6.2).

The sums of ``rain_total``, ``hydrograph_volume`` and ``precip_file_depth`` are
correctly rounded: in each case three terms whose built-in ``sum`` (compensated since
Python 3.12, but not correctly rounded) misses the exact sum of the same float terms,
computed in ``fractions`` and rounded once, by one unit in the last place. The midpoint
rule of ``swmm_stride_inflow`` lets in the volume of a linear hydrograph, and
``swmm_node_area`` holds SWMM's rounding of 12.566 ft2.
"""

import math
from fractions import Fraction
from pathlib import Path

import pytest

from hydraulik.coupling.laws import LAW, TIER_B
from hydraulik.data.tables import Hydrograph, RainTable
from hydraulik.engines.sfincs.inp import precip_depth_mm
from hydraulik.engines.swmm.run import stride_inflow_m3s
from hydraulik.nogat_formulas import assert_within

pytestmark = pytest.mark.formula

TINY = 2.0**-60
"""A term far below the last place of the others, which decides a tie of them."""


def _exact(terms: list[float]) -> float:
    """Return the sum of the float terms in exact arithmetic, rounded once."""
    return float(sum((Fraction(term) for term in terms), Fraction(0)))


def test_rain_total_is_the_correctly_rounded_sum_of_the_steps() -> None:
    depths = [1.0, 1e16, 1e-16]
    table = RainTable(5.0, tuple(depths))

    assert sum(depths) != _exact(depths)
    assert table.total_mm == _exact(depths)


def test_hydrograph_volume_is_the_correctly_rounded_sum_of_the_trapezoids() -> None:
    series = Hydrograph((0.0, 1.0, 2.0, 3.0), (0.0, TINY, 2.0, 2e16))
    trapezoids = [TINY / 2, 1.0, 1e16]

    assert sum(trapezoids) != _exact(trapezoids)
    assert series.volume_m3 == _exact(trapezoids)


def test_precip_file_depth_is_the_correctly_rounded_sum_of_the_trapezoids(
    tmp_path: Path,
) -> None:
    path = tmp_path / "sfincs.precip"
    path.write_text(f"0 0\n7200 {TINY!r}\n14400 2\n21600 2e16\n")
    trapezoids = [TINY, 2.0, 2e16]

    assert sum(trapezoids) != _exact(trapezoids)
    assert precip_depth_mm(path) == _exact(trapezoids)


def test_the_midpoint_of_each_stride_lets_in_the_volume_of_a_linear_hydrograph() -> (
    None
):
    series = Hydrograph((0.0, 60.0, 90.0), (0.0, 2.0, 0.5))
    strides = [stride_inflow_m3s(series, start, 1.0) * 1.0 for start in range(90)]

    assert_within(
        math.fsum(strides),
        series.volume_m3,
        rel=1e-14,
        reason="ninety correctly summed midpoint values, each within an ulp or two",
    )


def test_swmm_node_area_is_swmms_rounding_of_its_square_feet() -> None:
    row = next(row for row in TIER_B if row.name == "swmm_node_area")
    constants = {c.name: c.value for c in row.constants}
    square_feet = constants["min_surfarea_ft2"]
    converted = square_feet * constants["square_metres_per_square_foot"]

    assert_within(
        LAW.constant("default_node_area"),
        float(converted),
        abs=0.0005,
        reason="SWMM's manual prints the area in m2 to three decimals",
    )
