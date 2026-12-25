"""The SCS formulas against their specs (Nogat CMP §6): generated and published.

The range, type and property tests of ``scs_retention`` and ``scs_curve_number`` are
generated from their specs (CMP-6.5). The reference cases are those of the files the
specs name (CMP-6.1): NEH 630-10 table 10-1 read both ways and KZGW 2017 example 6.1.
The limits hold the exact rational oracles (CMP-6.2), and each spec and its function
keep the standard (``spec_problems``, with the reference-case files under the root).
One hand-written test covers what the generated cases cannot see: they keep only the
notices among the warnings of a call, so a stray NumPy warning beside a refusal passes
them (found by the mutation testing of CMP-7.1).
"""

import warnings
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given

from hydraulik._formulas import ERRORS
from hydraulik.exceptions import InvalidInputError
from hydraulik.model.scs import (
    CURVE_NUMBER,
    RETENTION,
    curve_number_from_retention,
    retention_in,
)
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
    (RETENTION, retention_in),
    (CURVE_NUMBER, curve_number_from_retention),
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


@given(inputs=strategies(RETENTION))
def test_retention_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(RETENTION, retention_in, inputs, ERRORS)
    assert_properties(RETENTION, retention_in, inputs, ERRORS)


@given(inputs=strategies(CURVE_NUMBER))
def test_curve_number_properties(inputs: dict[str, object]) -> None:
    assert_property_contract(CURVE_NUMBER, curve_number_from_retention, inputs, ERRORS)
    assert_properties(CURVE_NUMBER, curve_number_from_retention, inputs, ERRORS)


def test_a_curve_number_refused_for_its_overflow_gives_the_error_alone() -> None:
    # The precondition finite_retention refuses a curve number whose 1000 / CN
    # overflows (CMP-3.2) with validation_error, and NumPy reports no overflow
    # beside it: the overflow is what the check looks for, not a fault.
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with pytest.raises(InvalidInputError) as caught:
            retention_in(np.array([80.0, 1e-307]))
    assert caught.value.details["reason"] == "precondition_failed"
    assert caught.value.details["constraint"] == "finite_retention"
