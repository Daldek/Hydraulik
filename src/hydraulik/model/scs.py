"""The SCS curve number and its retention, declared by the specs of Nogat CMP §2.

:data:`RETENTION` (``scs_retention``) declares the potential maximum retention ``S``
in inches of a curve number, which ``sfincs.scs`` holds, and :func:`retention_in`
computes it; :data:`CURVE_NUMBER` (``scs_curve_number``) declares the curve number of
a retention in mm, which ``--retention-mm-raster`` gives, and
:func:`curve_number_from_retention` computes it. ``docs/FORMULAS.md`` shows their
equations, constants, ranges and sources. SFINCS applies the infiltration itself, with
this ``S`` and the ratio of the initial abstraction that the spec of ``scs_retention``
holds (a computation delegated to the engine, CMP-1.2).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._formulas import checked_inputs, checked_outputs
from hydraulik.nogat_formulas import (
    UNITS,
    Constant,
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Source,
    TierBSpec,
    Tolerance,
    Values,
    Variable,
    assert_within,
    convert,
)

__all__ = [
    "CURVE_NUMBER",
    "RETENTION",
    "SPECS",
    "TIER_B",
    "CurveNumbers",
    "Retention",
    "curve_number_from_retention",
    "retention_in",
]

# --- sources -------------------------------------------------------------------------

_NEH630_10 = (
    "USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: "
    "Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004)"
)
_NEH630_10_URL = "https://www.hydrocad.net/neh/630ch10.pdf"
_TR55 = (
    "USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, "
    "2nd ed. (210-VI-TR-55, June 1986)"
)
_TR55_URL = (
    "http://caee.webhost.utexas.edu/prof/maidment/CE365KSpr15/Docs/TR55Manual.pdf"
)
_EQ_10_12 = Source(
    citation=_NEH630_10,
    locator="eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches",
    url=_NEH630_10_URL,
)
_TR55_LIMIT = Source(
    citation=_TR55,
    locator="chapter 2, limitations, p. 2-11: when the weighted CN is less than 40, "
    "use another procedure to determine runoff",
    url=_TR55_URL,
)
_CLASS_TABLE = Source(
    citation="Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv "
    "(ADR-0007), the curve numbers model build gives the cells",
    locator="the curve numbers of cover_cn.csv the classes take: 30 (forest on soil "
    "group A) to 98 (water, roofs and paved roads)",
    url="https://github.com/Daldek/Hydraulik/blob/develop/src/hydraulik/_data/"
    "landcover/classes.csv",
)
_SFINCS_DOC = Source(
    citation="Deltares, SFINCS documentation at the tag v2.4.1",
    locator="docs/input.rst, the Curve Number method: scsfile, the maximum soil "
    "moisture storage capacity in inches; docs/parameters.rst: sfacinf",
    url="https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/input.rst",
)
_FLOAT64 = Source(
    citation="IEEE 754 binary64, the float64 of NumPy: largest finite number 1.8e308",
    locator="the quotient 1000 / CN of NEH 630-10 eq. 10-12",
)

_CONSTANTS: Final = (
    Constant(
        name="s_scale",
        value=1000.0,
        unit="in",
        symbol="1000",
        source=_EQ_10_12,
    ),
    Constant(
        name="s_offset",
        value=10.0,
        unit="in",
        symbol="10",
        source=_EQ_10_12,
    ),
)


@dataclass(frozen=True)
class Retention:
    """The retention of the curve numbers of the cells (spec ``scs_retention``).

    Attributes
    ----------
    retention_in : numpy.ndarray
        Potential maximum retention ``S`` of each cell [in], as ``sfincs.scs`` holds
        it; 0 where a cell has no curve number (no infiltration).
    notices : tuple of dict
        ``outside_applicability`` of the curve numbers below the range of the method.
    """

    retention_in: NDArray[np.float64]
    notices: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class CurveNumbers:
    """The curve numbers of the retentions of the cells (spec ``scs_curve_number``).

    Attributes
    ----------
    curve_number : numpy.ndarray
        Curve number of each cell; a gap where the retention has one.
    notices : tuple of dict
        ``outside_applicability`` of the retentions above the range of the method.
    """

    curve_number: NDArray[np.float64]
    notices: tuple[dict[str, Any], ...] = ()


# --- retention -----------------------------------------------------------------------


def _finite_retention(x: Values) -> bool:
    """Whether ``1000 / CN`` is a finite float64 for every curve number given."""
    cn = x.array("curve_number")
    given = cn[~np.isnan(cn)]
    # The physical range refuses CN = 0 before this check: the quotient can overflow
    # but never divides by zero.
    with np.errstate(over="ignore"):
        return bool(np.isfinite(RETENTION.constant("s_scale") / given).all())


# pragma: no mutate start, test code: an oracle of the spec's limits (CMP-6.2), run
# only by the tests; its mutants change the check, not the formula
def _retention_oracle(run: Callable[..., Values]) -> None:
    whole = list(range(1, 101))
    exact = [Fraction(1000, cn) - 10 for cn in whole]
    assert_within(
        run(curve_number=[float(cn) for cn in whole]).array("retention_in"),
        [float(value) for value in exact],
        abs=2e-15,
        rel=1e-15,
        reason="exact rational S = 1000/CN - 10: 1000/CN rounds by half an ulp of a "
        "number of at least 10 (about 1e-15), which the difference near CN 100 keeps "
        "as an absolute error",
    )


# pragma: no mutate end
RETENTION: Final = FormulaSpec(
    name="scs_retention",
    title="Potential maximum retention S of the SCS curve number, in inches",
    function="hydraulik.model.scs.retention_in",
    family="empirical",
    equation="S = 1000 / CN - 10 [in]; a cell without CN has S = 0",
    latex=r"S = \frac{1000}{CN} - 10",
    variables=(
        Variable(
            name="curve_number",
            symbol="CN",
            unit="-",
            kind="real_array",
            description="Curve number of each cell of the model, NaN where it has "
            "none.",
            physical=Range(
                low=0.0,
                high=100.0,
                low_inclusive=False,
                source=Source(
                    citation=_NEH630_10,
                    locator="table 10-1, p. 10-6: from CN 100, S = 0, to CN 0, S "
                    "infinite",
                    url=_NEH630_10_URL,
                ),
            ),
            applicability=Range(low=40.0, high=100.0, source=_TR55_LIMIT),
            typical=Range(low=30.0, high=98.0, source=_CLASS_TABLE),
            gaps_allowed=True,
        ),
    ),
    outputs=(
        Output(
            name="retention_in",
            unit="in",
            symbol="S",
            kind="real_array",
            description="Potential maximum retention after runoff begins, as "
            "sfincs.scs holds it.",
            physical=Range(low=0.0),
        ),
    ),
    sources=(
        _EQ_10_12,
        Source(citation=_TR55, locator="eq. 2-4, p. 2-1", url=_TR55_URL),
        _SFINCS_DOC,
    ),
    constraints=(
        Constraint(
            name="finite_retention",
            cls="precondition",
            check=_finite_retention,
            text="1000 / CN is a finite float64: CN above about 5.6e-306",
            source=_FLOAT64,
            satisfied={"curve_number": [80.0]},
            violated={"curve_number": [1e-307]},
        ),
    ),
    constants=(
        *_CONSTANTS,
        Constant(
            name="initial_abstraction_ratio",
            value=0.2,
            unit="-",
            symbol=r"\lambda",
            source=Source(
                citation=_NEH630_10,
                locator="eq. 10-10, p. 10-3: Ia = 0.2 S; p. 10-4: another ratio "
                "needs another set of curve numbers",
                url=_NEH630_10_URL,
            ),
        ),
    ),
    properties=Properties(
        units="unit_specific",
        monotonic={"curve_number": -1},
        limits=(
            Limit(
                name="no_retention",
                text="CN = 100 gives S = 0",
                inputs={"curve_number": [100.0]},
                expected={"retention_in": [0.0]},
                tolerance=Tolerance(abs=0.0, reason="1000/100 - 10 is exactly 0"),
            ),
            Limit(
                name="gap_is_no_infiltration",
                text="a cell without a curve number gets S = 0, as CN 100",
                inputs={"curve_number": [math.nan, 80.0]},
                expected={"retention_in": [0.0, 2.5]},
                tolerance=Tolerance(
                    abs=0.0, reason="1000/80 - 10 = 2.5 is exact in binary"
                ),
            ),
            Limit(
                name="exact_rational",
                text="S equals 1000/CN - 10 in exact rational arithmetic for every "
                "whole CN from 1 to 100",
                check=_retention_oracle,
            ),
        ),
    ),
    validation="none: S is the definition of the curve number (NEH 630-10, eq. "
    "10-12); NEH 630 chapters 9 and 10 report how the curve numbers fit observed "
    "runoff",
    formula_version=1,
    status="referenced",
    conventions=(
        "S in inches, as SFINCS reads its scsfile (SFINCS v2.4.1, docs/input.rst)",
        (
            "the initial abstraction Ia = lambda S with lambda = 0.2, the ratio the "
            "curve numbers of NEH 630 chapter 9 are made for, written as sfacinf; "
            "SFINCS applies it"
        ),
        (
            "a cell without a curve number (a gap of the raster or of the soil "
            "groups) gets S = 0, as CN 100: no infiltration, all rain runs off; model "
            "build reports it with the warning cn_gaps"
        ),
        (
            "the curve number of the antecedent runoff condition II, as the tables "
            "give it"
        ),
    ),
    assumptions=(
        (
            "SFINCS computes the infiltration of the SCS method from S and lambda (a "
            "computation delegated to the engine, CMP-1.2)"
        ),
    ),
    traps={
        "singular_at_bound": "1000 / CN at the excluded bound CN = 0: the range case "
        "curve_number-physical_low is refused, and the precondition finite_retention "
        "refuses curve_number-physical_low_inside (5e-324)",
    },
    reference_cases=("tests/fixtures/formulas/scs-cases.json",),
    oracles=(
        Oracle(
            kind="exact",
            description="S = 1000/CN - 10 in exact rational arithmetic (fractions) "
            "for every whole CN from 1 to 100",
            test="tests/unit/test_formulas_scs.py (limit exact_rational)",
        ),
    ),
)


def retention_in(curve_number: NDArray[np.float64]) -> Retention:
    """Return the SCS retention of each curve number, spec scs_retention.

    Parameters
    ----------
    curve_number : numpy.ndarray
        Curve number of each cell, NaN where a cell has none.

    Returns
    -------
    Retention
        The retention of each cell [in] and the notices of the curve numbers.

    Raises
    ------
    InvalidInputError
        If a curve number is refused by the spec.
    """
    x, notices = checked_inputs(RETENTION, curve_number=curve_number)
    cn = x.array("curve_number")
    scale, offset = RETENTION.constant("s_scale"), RETENTION.constant("s_offset")
    storage = np.where(np.isnan(cn), 0.0, scale / cn - offset)
    out = checked_outputs(RETENTION, {"retention_in": storage})
    return Retention(out.array("retention_in"), notices)


# --- curve number --------------------------------------------------------------------


# pragma: no mutate start, test code: an oracle of the spec's limits (CMP-6.2), run
# only by the tests; its mutants change the check, not the formula
def _curve_number_oracle(run: Callable[..., Values]) -> None:
    retentions = [Fraction(n, 4) for n in range(0, 4001, 37)]
    exact = [Fraction(25400) / (s + 254) for s in retentions]
    assert_within(
        run(retention_mm=[float(s) for s in retentions]).array("curve_number"),
        [float(value) for value in exact],
        rel=5e-16,
        reason="exact rational CN = 1000 / (10 + S/25.4) = 25400 / (S + 254) for S "
        "on a grid of quarter mm: one rounding of the sum and one of the quotient",
    )


# pragma: no mutate end
CURVE_NUMBER: Final = FormulaSpec(
    name="scs_curve_number",
    title="SCS curve number of a potential maximum retention S in mm",
    function="hydraulik.model.scs.curve_number_from_retention",
    family="empirical",
    equation="CN = 1000 / (10 + S / 25.4) = 25400 / (S + 254) [S in mm]",
    latex=r"CN = \frac{1000}{10 + S / 25.4}",
    variables=(
        Variable(
            name="retention_mm",
            symbol="S",
            unit="mm",
            kind="real_array",
            description="Potential maximum retention of each cell, NaN where the "
            "raster has none.",
            physical=Range(
                low=0.0,
                test_high=25146.0,
                test_reason="the retention of CN 1 by NEH 630-10 eq. 10-13; a larger "
                "S is a curve number below 1, which no table gives",
            ),
            applicability=Range(
                low=0.0,
                high=381.0,
                source=Source(
                    citation=_TR55,
                    locator="chapter 2, limitations, p. 2-11: a weighted CN of 40 or "
                    "more, S = 25.4 (1000/40 - 10) = 381 mm by NEH 630-10 eq. 10-13",
                    url=_TR55_URL,
                ),
            ),
            typical=Range(
                low=5.0,
                high=600.0,
                source=Source(
                    citation=_CLASS_TABLE.citation,
                    locator="the retention of its curve numbers 98 to 30 by NEH "
                    "630-10 eq. 10-13: 5.2 to 592.7 mm",
                    url=_CLASS_TABLE.url,
                ),
            ),
            gaps_allowed=True,
        ),
    ),
    outputs=(
        Output(
            name="curve_number",
            unit="-",
            symbol="CN",
            kind="real_array",
            description="Curve number of each cell; a gap where the retention has one.",
            physical=Range(low=0.0, high=100.0, low_inclusive=False),
            gaps_allowed=True,
            gaps_from="retention_mm",
        ),
    ),
    sources=(
        Source(
            citation=_NEH630_10,
            locator="eq. 10-13, p. 10-4: CN = 1000 / (10 + S / 25.4), S in mm",
            url=_NEH630_10_URL,
        ),
        _EQ_10_12,
    ),
    constants=_CONSTANTS,
    properties=Properties(
        units="unit_specific",
        monotonic={"retention_mm": -1},
        limits=(
            Limit(
                name="no_retention",
                text="S = 0 gives CN = 100",
                inputs={"retention_mm": [0.0]},
                expected={"curve_number": [100.0]},
                tolerance=Tolerance(abs=0.0, reason="25400 / 254 is exactly 100"),
            ),
            Limit(
                name="exact_rational",
                text="CN equals 25400 / (S + 254) in exact rational arithmetic for S "
                "on a grid of quarter mm up to 1000 mm",
                check=_curve_number_oracle,
            ),
        ),
    ),
    validation="none: CN is the definition of the retention (NEH 630-10, eq. 10-13)",
    formula_version=1,
    status="referenced",
    conventions=(
        (
            "S in mm, the form of NEH 630-10 eq. 10-13: the inch form of eq. 10-12 "
            "with the exact 25.4 mm/in of the units table"
        ),
        (
            "a gap of the retention raster stays a gap; the model takes it as a cell "
            "without a curve number (scs_retention)"
        ),
    ),
    no_traps_reason="the denominator S + 254 mm is at least 254 mm on the physical "
    "range, and the formula has no root, logarithm or exponential",
    reference_cases=("tests/fixtures/formulas/scs-cases.json",),
    oracles=(
        Oracle(
            kind="exact",
            description="CN = 25400 / (S + 254) in exact rational arithmetic "
            "(fractions) for S on a grid of quarter mm",
            test="tests/unit/test_formulas_scs.py (limit exact_rational)",
        ),
    ),
)


def curve_number_from_retention(retention_mm: NDArray[np.float64]) -> CurveNumbers:
    """Return the SCS curve number of each retention, spec scs_curve_number.

    Parameters
    ----------
    retention_mm : numpy.ndarray
        Potential maximum retention of each cell [mm], NaN where it has none.

    Returns
    -------
    CurveNumbers
        The curve number of each cell and the notices of the retentions.

    Raises
    ------
    InvalidInputError
        If a retention is refused by the spec.
    """
    x, notices = checked_inputs(CURVE_NUMBER, retention_mm=retention_mm)
    retention = x.array("retention_mm")
    scale = convert(CURVE_NUMBER.constant("s_scale"), "in", "mm")
    offset = convert(CURVE_NUMBER.constant("s_offset"), "in", "mm")
    out = checked_outputs(
        CURVE_NUMBER, {"curve_number": scale / (retention + offset)}, inputs=x
    )
    return CurveNumbers(out.array("curve_number"), notices)


SPECS: Final = (RETENTION, CURVE_NUMBER)
"""The Tier A formulas of this module, in the order of ``docs/FORMULAS.md``."""

TIER_B: Final = (
    TierBSpec(
        name="retention_inch_to_mm",
        function="hydraulik.model.scs.curve_number_from_retention",
        definition="the retention in inches of NEH 630-10 eq. 10-12 in mm: 25.4 mm "
        "per inch, so its 1000 and 10 become 25400 and 254 for S in mm (eq. 10-13)",
        convention="inches to millimetres by the units table (CMP-4.3), exact; no "
        "literal 25.4 in the code",
        source=UNITS["in"].source,
        constants=(
            Constant(
                name="mm_per_inch",
                value=UNITS["in"].factor / UNITS["mm"].factor,
                unit="mm/in",
                source=UNITS["in"].source,
            ),
        ),
    ),
)
"""The unit conversion of the curve number of a retention in mm (CMP-2.2)."""
