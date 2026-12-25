"""The unreferenced formulas against their specs (Nogat CMP §6): generated and limits.

The class tables, the values of the cells and the thresholds are the project's own
values, so their specs have the status ``unreferenced`` until they are set (ADR-0021,
step C4): no reference case and no oracle, and every result carries the notice
``unreferenced_formula`` (CMP-5.1), which the generated cases check. The range, type and
property tests are generated from the specs (CMP-6.5); the limits hold the class
limits and conventions of each, and each spec and its function keep the standard
(``spec_problems``).
"""

from collections.abc import Callable
from pathlib import Path

import hypothesis.strategies as st
import pytest
from hypothesis import given

from hydraulik import flags
from hydraulik._formulas import ERRORS
from hydraulik.coupling import diagnostics
from hydraulik.model import landcover
from hydraulik.nogat_formulas import (
    Case,
    FormulaSpec,
    assert_limits,
    assert_properties,
    assert_property_contract,
    range_cases,
    run_case,
    spec_problems,
    strategies,
    type_cases,
)

pytestmark = pytest.mark.formula

ROOT = Path(__file__).resolve().parents[2]
FAMILY: tuple[tuple[FormulaSpec, Callable[..., object]], ...] = (
    (landcover.CLASS_VALUES, landcover.class_values),
    (landcover.LAND_CLASS, landcover.land_class_of),
    (landcover.SUBDIVISION, landcover.subdivision),
    (landcover.ROAD_BUFFER, landcover.road_buffer_m),
    (landcover.MANNING, landcover.cell_manning_n),
    (landcover.CURVE_NUMBER, landcover.cell_curve_number),
    (landcover.RAISE, landcover.raised_elevation),
    (landcover.UNCLASSIFIED_LAND, landcover.unclassified_land),
    (diagnostics.OSCILLATION, diagnostics.exchange_oscillation),
    (diagnostics.SPIKE, diagnostics.numerical_spike),
    (diagnostics.SPILL, diagnostics.sustained_spill),
    (flags.BALANCE, flags.balance_flag),
    (flags.RAIN, flags.rain_flag),
    (flags.TIME, flags.time_flag),
    (flags.CONTINUITY, flags.continuity_flag),
)
NAMES = [spec.name for spec, _ in FAMILY]


def _generated() -> list[object]:
    return [
        pytest.param(spec, function, param.values[0], id=f"{spec.name}-{param.id}")
        for spec, function in FAMILY
        for param in range_cases(spec) + type_cases(spec)
    ]


@pytest.mark.parametrize(("spec", "function", "case"), _generated())
def test_ranges_and_types(
    spec: FormulaSpec, function: Callable[..., object], case: Case
) -> None:
    run_case(spec, function, case, ERRORS)


@pytest.mark.parametrize(("spec", "function"), FAMILY, ids=NAMES)
def test_limits_and_the_standard(
    spec: FormulaSpec, function: Callable[..., object]
) -> None:
    assert_limits(spec, function, ERRORS)
    assert spec_problems(spec, function, root=ROOT) == []


@pytest.mark.parametrize(("spec", "function"), FAMILY, ids=NAMES)
@given(data=st.data())
def test_properties(
    spec: FormulaSpec, function: Callable[..., object], data: st.DataObject
) -> None:
    inputs = data.draw(strategies(spec))
    assert_property_contract(spec, function, inputs, ERRORS)
    assert_properties(spec, function, inputs, ERRORS)


def test_every_spec_of_the_three_modules_is_tested_here() -> None:
    declared = [*landcover.SPECS, *diagnostics.SPECS, *flags.SPECS]

    assert [spec.name for spec in declared] == NAMES
    assert {spec.status for spec in declared} == {"unreferenced"}
