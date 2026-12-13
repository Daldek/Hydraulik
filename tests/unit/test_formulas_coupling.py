"""The coupling formulas against their specs (Nogat CMP §6): generated and published.

The range, type and property tests of ``exchange_law``, ``exchange_relaxation``,
``available_water_limit`` and ``coupling_interval`` are generated from their specs
(CMP-6.5). The reference cases are those of the files the specs name (CMP-6.1): the
spill and the orifice cap of ``exchange_law`` from USBR's table of submerged orifices.
The limits hold the oracles (CMP-6.2), the law in decimal arithmetic of 50 digits and
the exact rational arithmetic of the other three, and each spec and its function keep
the standard (``spec_problems``, with the reference-case files under the root).
"""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from hypothesis import example, given

from hydraulik._formulas import ERRORS
from hydraulik.coupling.laws import (
    AVAILABLE_WATER,
    LAW,
    RELAXATION,
    exchange_discharge_m3s,
    limit_to_available_water,
    relax,
)
from hydraulik.coupling.scheme import INTERVAL, interval_volumes
from hydraulik.nogat_formulas import (
    Case,
    FormulaSpec,
    ReferenceCase,
    assert_case,
    assert_limits,
    assert_properties,
    assert_property_contract,
    load_cases,
    range_cases,
    run_case,
    spec_problems,
    strategies,
    type_cases,
)

pytestmark = pytest.mark.formula

ROOT = Path(__file__).resolve().parents[2]
FAMILY: tuple[tuple[FormulaSpec, Callable[..., object]], ...] = (
    (LAW, exchange_discharge_m3s),
    (RELAXATION, relax),
    (AVAILABLE_WATER, limit_to_available_water),
    (INTERVAL, interval_volumes),
)


def _generated() -> list[object]:
    return [
        pytest.param(spec, function, param.values[0], id=f"{spec.name}-{param.id}")
        for spec, function in FAMILY
        for param in range_cases(spec) + type_cases(spec)
    ]


def _published() -> list[object]:
    return [
        pytest.param(spec, function, case, id=f"{spec.name}-{case.case_id}")
        for spec, function in FAMILY
        for path in spec.reference_cases
        for case in load_cases(ROOT / path, spec.name)
    ]


@pytest.mark.parametrize(("spec", "function", "case"), _generated())
def test_ranges_and_types(
    spec: FormulaSpec, function: Callable[..., object], case: Case
) -> None:
    run_case(spec, function, case, ERRORS)


@pytest.mark.parametrize(("spec", "function", "case"), _published())
def test_reference_cases(
    spec: FormulaSpec, function: Callable[..., object], case: ReferenceCase
) -> None:
    assert_case(spec, function, case, ERRORS)


@pytest.mark.parametrize(
    ("spec", "function"), FAMILY, ids=[spec.name for spec, _ in FAMILY]
)
def test_limits_oracles_and_the_standard(
    spec: FormulaSpec, function: Callable[..., object]
) -> None:
    assert_limits(spec, function, ERRORS)
    assert spec_problems(spec, function, root=ROOT) == []


@given(inputs=strategies(LAW))
def test_exchange_law_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(LAW, exchange_discharge_m3s, inputs, ERRORS)
    assert_properties(LAW, exchange_discharge_m3s, inputs, ERRORS)


@given(inputs=strategies(RELAXATION))
def test_relaxation_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(RELAXATION, relax, inputs, ERRORS)
    assert_properties(RELAXATION, relax, inputs, ERRORS)


@given(inputs=strategies(AVAILABLE_WATER))
# Counterexamples (CMP-6.9). The share of a dry cell jumped from 0 to 1 when a halved
# inflow of 5e-324 underflowed (scaling time): a dry cell now gives nothing. A
# subnormal sum of the inflows, and a subnormal h A, moved the share (scaling length):
# the precondition normal_water refuses them. A halved 5e-324 broke a rounding tie of
# the sum of the inflows, an ulp of the share (scaling time).
@example(
    inputs={
        "discharge_m3s": np.array([5e-324]),
        "depth_m": 0.0,
        "cell_area_m2": 25.0,
        "window_s": 2.0,
    }
)
@example(
    inputs={
        "discharge_m3s": np.array([1e-310, -1000.0, -0.5]),
        "depth_m": 2.2250738585072014e-308,
        "cell_area_m2": 1.0,
        "window_s": 18000.0,
    }
)
@example(
    inputs={
        "discharge_m3s": np.array([0.3, 282.0, -522.7]),
        "depth_m": 0.3,
        "cell_area_m2": 5e-324,
        "window_s": 2.2250738585072014e-308,
    }
)
@example(
    inputs={
        "discharge_m3s": np.array([0.2750310352313511, 5e-324, 1.0]),
        "depth_m": 0.1,
        "cell_area_m2": 1.0,
        "window_s": 1.0,
    }
)
def test_available_water_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(AVAILABLE_WATER, limit_to_available_water, inputs, ERRORS)
    assert_properties(AVAILABLE_WATER, limit_to_available_water, inputs, ERRORS)


@given(inputs=strategies(INTERVAL))
# Counterexamples (CMP-6.9). V / dt_c overflowed (CMP-3.4): the precondition
# finite_volumes refuses it. A subnormal V = Q dt_s rounded otherwise when Q doubled,
# so V / dt_c jumped by 1 (scaling discharge): q is now Q (dt_s / dt_c) + q_in.
@example(
    inputs={
        "discharge_m3s": 0.1,
        "spill_m3s": 0.0,
        "interval_s": 5e-324,
        "advanced_s": 1.0,
        "inflow_m3s": 0.0,
    }
)
@example(
    inputs={
        "discharge_m3s": -0.5,
        "spill_m3s": 0.5,
        "interval_s": 5e-324,
        "advanced_s": 5e-324,
        "inflow_m3s": 194.5,
    }
)
def test_interval_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(INTERVAL, interval_volumes, inputs, ERRORS)
    assert_properties(INTERVAL, interval_volumes, inputs, ERRORS)
