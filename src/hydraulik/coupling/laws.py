"""The exchange of a surface cell and a sewer node, declared by the specs of CMP §2.

:data:`LAW` (``exchange_law``) declares the discharge between a cell and a node: the
free weir of Rubinato et al. (2017) over the rim, reduced by Villemonte's factor once
the head rises above it and capped by the orifice law, and the spill of a node by the
orifice law (extraction note 3, the feasibility test, README 3.6);
:func:`exchange_discharge_m3s` computes it. :data:`RELAXATION`
(``exchange_relaxation``) declares the under-relaxation of the exchange (:func:`relax`)
and :data:`AVAILABLE_WATER` (``available_water_limit``) the limit of the water a cell
gives its nodes (:func:`limit_to_available_water`). ``docs/FORMULAS.md`` shows their
equations, constants, ranges and sources. Discharges are positive from the surface into
the network and negative when a node spills.

The coefficients of the law are those calibrated for a manhole without a lid by
Rubinato et al. (2017); they do not describe street inlets with a grate, the main
uncertainty of the coupling (laboratory test, README 3.13).
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._formulas import checked_inputs, checked_outputs
from hydraulik.nogat_formulas import (
    UNITS,
    Conservation,
    Constant,
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    TierBSpec,
    Tolerance,
    Values,
    Variable,
    assert_within,
)

__all__ = [
    "AVAILABLE_WATER",
    "LAW",
    "RELAXATION",
    "SPECS",
    "TIER_B",
    "Exchange",
    "Limited",
    "Relaxed",
    "exchange_discharge_m3s",
    "limit_to_available_water",
    "relax",
]

# --- sources -------------------------------------------------------------------------

_RUBINATO = (
    "Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and "
    "Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface "
    "flow exchange equations in steady and unsteady flow conditions. Journal of "
    "Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024"
)
_RUBINATO_URL = "https://publications.aston.ac.uk/id/eprint/47123/"
_ROSSMAN = (
    "Rossman, L. A. (2017). Storm Water Management Model Reference Manual, Volume II "
    "- Hydraulics, EPA/600/R-17/111, U.S. EPA"
)
_ROSSMAN_URL = "https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100S9AS.TXT"
_CASSIOPEE = Source(
    citation="INRAE, UMR G-EAU. Cassiopee documentation 4.16.3",
    locator="Villemonte 1947: K = [1 - (h2/h1)^n]^0.385, n = 1.5 for a rectangular "
    "weir",
    url="https://hydraulique.g-eau.fr/cassiopee/4.16.3/assets/docs/en/calculators/"
    "structures/villemonte_1947.html",
)
_ITZI = Source(
    citation="Itzi, docs/conf_file.rst, the defaults of [drainage]",
    locator="orifice_coeff 0.167, free_weir_coeff 0.54",
    url="https://github.com/ItziModel/itzi/blob/main/docs/conf_file.rst",
)
_SWMM_UM52 = Source(
    citation="Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model "
    "User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA",
    locator="p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default",
    url="https://www.epa.gov/system/files/documents/2022-04/"
    "swmm-users-manual-version-5.2.pdf",
)
_NIST = Source(
    citation="Thompson, A. and Taylor, B. N. (2008). Guide for the Use of the "
    "International System of Units (SI), NIST Special Publication 811",
    locator="Appendix B.9: standard acceleration of free fall, 9.806 65 m/s2, exact",
    url="https://www.nist.gov/pml/special-publication-811/"
    "nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9",
)
_FEASIBILITY = (
    "Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's "
    "notes, extraction note 3 and README)"
)
_ADR_0005 = Source(
    citation="Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes "
    "through the BMI, in a process of its own (2026-10-25)",
    locator="Decision, the loop",
    url="https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/"
    "0005-coupler.md",
)
_TESTS = (
    "Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 "
    "cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the "
    "networks of tests/unit"
)
_LIVE_DEPTH = Source(
    citation=_TESTS,
    locator="the live runs of the bowl on SFINCS v2.4.1 (the live corpus of model "
    "couple): the water stands up to 0.44 m over the rim of the manhole",
)
_LIVE_HEAD = Source(
    citation=_TESTS,
    locator="the live runs of the bowl: from the invert, 2 m below the rim, to 0.46 m "
    "over it in coordinator, where the head is held (0.98 m in a numerical spike)",
)
_LIVE_DISCHARGE = Source(
    citation=_TESTS,
    locator="the live runs of the bowl: up to 0.54 m3/s into the manhole, and the law "
    "spills up to 0.16 m3/s in coordinator",
)
_NODE_AREAS = Source(
    citation=_TESTS,
    locator="1.167 m2, SWMM's MIN_SURFAREA, in the live runs and the unit tests; up "
    "to 2 m2 at the points of the law's decimal oracle",
)

_EXCHANGE_POINTS: Final = (
    # surface depth, head above the rim, node area, C_w, C_o
    (0.05, -1.0, 1.167, 0.54, 0.167),
    (0.3, -0.5, 1.167, 0.54, 0.167),
    (0.08, 0.02, 1.167, 0.54, 0.167),
    (0.2, 0.15, 2.0, 0.6, 0.2),
    (0.004, -2.0, 1.167, 0.54, 0.167),
    (0.1, 0.4, 1.167, 0.54, 0.167),
    (0.0, 0.005, 0.5, 0.54, 0.167),
    (0.02, 0.019, 1.167, 0.54, 0.167),
)
"""Inputs of the exact oracle: every branch of the law."""


@dataclass(frozen=True)
class Exchange:
    """The discharge between a cell and a node (spec ``exchange_law``).

    Attributes
    ----------
    discharge_m3s : float
        Discharge [m3/s], positive from the surface into the node, negative when the
        node spills.
    notices : tuple of dict
        ``outside_applicability`` of a free weir deeper than the tested one.
    """

    discharge_m3s: float
    notices: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class Relaxed:
    """A relaxed discharge (spec ``exchange_relaxation``).

    Attributes
    ----------
    relaxed_m3s : float
        The discharge used in the interval [m3/s].
    notices : tuple of dict
        None: the spec states no applicability range.
    """

    relaxed_m3s: float
    notices: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class Limited:
    """The discharges of the nodes of a cell, limited (spec ``available_water_limit``).

    Attributes
    ----------
    limited_m3s : numpy.ndarray
        The discharge of each node of the cell [m3/s].
    share : float
        The part of the asked inflow the cell gives, one where no limit applied.
    notices : tuple of dict
        None: the spec states no applicability range.
    """

    limited_m3s: NDArray[np.float64]
    share: float
    notices: tuple[dict[str, Any], ...] = ()


# --- the exchange law ----------------------------------------------------------------


def _diameter_m(node_area_m2: float) -> float:
    """Return the diameter of a circular node of that area [m]."""
    return 2.0 * math.sqrt(node_area_m2 / math.pi)


def _weir_tested(x: Values) -> bool:
    """Whether a flow into the node keeps within the depth of the tested free weir."""
    depth, head = x.real("surface_depth_m"), x.real("head_above_rim_m")
    tested = LAW.constant("tested_depth_ratio") * _diameter_m(x.real("node_area_m2"))
    return head >= depth or depth <= tested


def _orifice_m3s(x: Values, head_difference_m: float) -> float:
    """Return the orifice discharge of a level difference, linear near zero [m3/s]."""
    dh = abs(head_difference_m)
    coefficient = (
        x.real("orifice_coefficient")
        * x.real("node_area_m2")
        * math.sqrt(2.0 * LAW.constant("g"))
    )
    linear_below = LAW.constant("linear_below")
    if dh < linear_below:  # pragma: no mutate: the branches meet there, within an ulp
        return coefficient * math.sqrt(linear_below) * dh / linear_below
    return coefficient * math.sqrt(dh)


def _exchange_m3s(x: Values) -> float:
    depth, head = x.real("surface_depth_m"), x.real("head_above_rim_m")
    if head >= depth:  # pragma: no mutate: at head = depth both branches give zero
        return -_orifice_m3s(x, head - depth)
    if depth <= 0.0:  # pragma: no mutate: at depth 0 the weir gives 0 as well
        return 0.0
    perimeter = 2.0 * math.sqrt(math.pi * x.real("node_area_m2"))
    weir = (
        LAW.constant("weir_fraction")
        * x.real("weir_coefficient")
        * perimeter
        * math.pow(depth, LAW.constant("weir_exponent"))
        * math.sqrt(2.0 * LAW.constant("g"))
    )
    if head > 0.0:  # pragma: no mutate: at head 0 Villemonte's factor is exactly 1
        ratio = math.pow(head / depth, LAW.constant("villemonte_n"))
        weir *= math.pow(1.0 - ratio, LAW.constant("villemonte_exponent"))
    # Below the rim the water falls freely into the node: the head of the orifice is
    # the surface depth, not the difference with the lower head of the node.
    return min(weir, _orifice_m3s(x, depth - max(head, 0.0)))


# pragma: no mutate start, test code: the oracles of the spec's limits (CMP-6.2), run
# only by the tests; their mutants change the checks, not the formula
def _decimal_exchange(point: tuple[float, ...]) -> Decimal:
    """Return the law at a point in decimal arithmetic of 50 digits, another form."""
    depth, head, area, weir_c, orifice_c = (Decimal(repr(v)) for v in point)
    pi = Decimal("3.14159265358979323846264338327950288419716939937511")
    root_2g = (2 * Decimal("9.80665")).sqrt()
    linear = Decimal("0.01")

    def orifice(level: Decimal) -> Decimal:
        level = abs(level)
        if level < linear:
            return orifice_c * area * root_2g * level / linear.sqrt()
        return orifice_c * area * root_2g * level.sqrt()

    if head >= depth:
        return -orifice(head - depth)
    if depth <= 0:
        return Decimal(0)
    weir = 2 * weir_c * 2 * (pi * area).sqrt() * depth * depth.sqrt() * root_2g / 3
    if head > 0:
        ratio = head / depth
        weir *= ((1 - ratio * ratio.sqrt()).ln() * Decimal("0.385")).exp()
    return min(weir, orifice(depth - max(head, Decimal(0))))


def _exchange_oracle(run: Callable[..., Values]) -> None:
    for point in _EXCHANGE_POINTS:
        with localcontext() as context:
            context.prec = 50
            exact = float(_decimal_exchange(point))
        names = (
            "surface_depth_m",
            "head_above_rim_m",
            "node_area_m2",
            "weir_coefficient",
            "orifice_coefficient",
        )
        out = run(**dict(zip(names, point, strict=True)))
        assert_within(
            out.real("discharge_m3s"),
            exact,
            rel=1e-14,
            abs=1e-18,
            reason="the law in float64 against the same law written in another "
            "form in decimal arithmetic of 50 digits: a few roundings of square "
            "roots, powers and products",
        )


def _continuous(run: Callable[..., Values]) -> None:
    """Check that the discharge has no jump at the rim or at the water's surface."""
    for depth in (0.004, 0.05, 0.3):
        at_rim = [
            run(surface_depth_m=depth, head_above_rim_m=h).real("discharge_m3s")
            for h in (-1e-9, 1e-9)
        ]
        at_surface = [
            run(surface_depth_m=depth, head_above_rim_m=depth + h).real("discharge_m3s")
            for h in (-1e-9, 1e-9)
        ]
        assert_within(
            at_rim[1],
            at_rim[0],
            rel=1e-6,
            reason="the free weir and the weir reduced by Villemonte's factor meet "
            "at the rim: a head 1e-9 m above it reduces the weir by 0.385 (1e-9/h1) "
            "^ 1.5 and the orifice cap by 1e-9 / (2 h1), below 1.3e-7 relative",
        )
        assert_within(
            at_surface,
            [0.0, 0.0],
            abs=1e-8,
            reason="the inflow and the spill both vanish where the head reaches the "
            "surface: the linear branch of the orifice law gives C_o A sqrt(2 g) / "
            "sqrt(0.01), 8.6 m3/s per m of level difference at the base point, so "
            "8.6e-9 m3/s at 1e-9 m",
        )


# pragma: no mutate end
LAW: Final = FormulaSpec(
    name="exchange_law",
    title="Discharge between a surface cell and a sewer node: free weir, Villemonte, "
    "orifice cap and spill",
    function="hydraulik.coupling.laws.exchange_discharge_m3s",
    family="empirical",
    equation=(
        "with the surface depth h1 and the head h2 over the rim of the node, its area "
        "A and perimeter P = 2 sqrt(pi A): h2 >= h1: Q = -Q_o(h2 - h1); h1 <= 0: Q = "
        "0; otherwise Q = min(2/3 C_w P sqrt(2 g) h1^(3/2) K, Q_o(h1 - max(h2, 0))) "
        "with K = [1 - (h2/h1)^(3/2)]^0.385 if h2 > 0, else K = 1; Q_o(d) = C_o A "
        "sqrt(2 g) sqrt(d) for d >= 0.01 m, C_o A sqrt(2 g) d / sqrt(0.01) below"
    ),
    latex=(
        r"Q = \begin{cases} -Q_o(h_2 - h_1) & h_2 \ge h_1 \\ 0 & h_1 \le 0 \\ "
        r"\min\left(\tfrac{2}{3} C_w P \sqrt{2g}\, h_1^{3/2} K,\ "
        r"Q_o(h_1 - \max(h_2, 0))\right) & \text{otherwise} \end{cases},\quad "
        r"K = \left[1 - (h_2/h_1)^{3/2}\right]^{0.385},\quad "
        r"Q_o(d) = C_o A \sqrt{2g} \begin{cases} \sqrt{d} & d \ge \delta \\ "
        r"d / \sqrt{\delta} & d < \delta \end{cases},\quad P = 2\sqrt{\pi A}"
    ),
    variables=(
        Variable(
            name="surface_depth_m",
            symbol="h_1",
            unit="m",
            description="Depth of the water of the cell over the rim of the node, the "
            "bed of the cell.",
            physical=Range(
                low=0.0,
                test_high=100.0,
                test_reason="a hundred metres of water over a manhole, beyond any "
                "urban flood",
            ),
            applicability="unstated",
            typical=Range(low=0.0, high=0.5, source=_LIVE_DEPTH),
        ),
        Variable(
            name="head_above_rim_m",
            symbol="h_2",
            unit="m",
            description="Hydraulic head of the node over its rim; negative below it.",
            physical=Range(
                test_low=-100.0,
                test_high=100.0,
                test_reason="a hundred metres of head under or over a rim, beyond any "
                "sewer depth or surcharge",
            ),
            applicability="unstated",
            typical=Range(low=-2.0, high=0.5, source=_LIVE_HEAD),
        ),
        Variable(
            name="node_area_m2",
            symbol="A",
            unit="m2",
            description="Reference area of the node, the footprint of the manhole "
            "(also SWMM's MIN_SURFAREA).",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=100.0,
                test_reason="a chamber of 100 m2, larger than any manhole",
            ),
            applicability="unstated",
            typical=Range(low=1.0, high=2.0, source=_NODE_AREAS),
        ),
        Variable(
            name="weir_coefficient",
            symbol="C_w",
            unit="-",
            description="Discharge coefficient of the free weir.",
            physical=Range(
                low=0.0,
                test_high=10.0,
                test_reason="ten times the largest coefficient Rubinato et al. "
                "calibrated, 0.587 of the free weir",
            ),
            applicability="unstated",
            typical=Range(
                low=0.493,
                high=0.587,
                source=Source(
                    citation=_RUBINATO,
                    locator="table 3, p. 429: S1, free weir, 0.493 to 0.587 within "
                    "the experimental error (0.540 expected, Hydraulik's default)",
                    url=_RUBINATO_URL,
                ),
            ),
        ),
        Variable(
            name="orifice_coefficient",
            symbol="C_o",
            unit="-",
            description="Discharge coefficient of the orifice.",
            physical=Range(
                low=0.0,
                test_high=10.0,
                test_reason="ten times the largest coefficient of a sharp-edged "
                "orifice, 0.61",
            ),
            applicability="unstated",
            typical=Range(
                low=0.159,
                high=0.174,
                source=Source(
                    citation=_RUBINATO,
                    locator="table 3, p. 429: S3 and S4, orifice, 0.159 to 0.174 "
                    "within the experimental error (0.167 expected, Hydraulik's "
                    "default)",
                    url=_RUBINATO_URL,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="discharge_m3s",
            unit="m3/s",
            symbol="Q",
            description="Discharge from the surface into the node; negative when the "
            "node spills.",
            physical=Range(),
        ),
    ),
    sources=(
        Source(
            citation=_RUBINATO,
            locator="eqs. (1), (3) and (4), pp. 422-423: the free weir over the "
            "perimeter of the manhole, the orifice of its area",
            url=_RUBINATO_URL,
        ),
        Source(
            citation=_ROSSMAN,
            locator="eq. 6-26, p. 120 (also eq. 6-13, p. 112): Villemonte's factor",
            url=_ROSSMAN_URL,
        ),
        _CASSIOPEE,
        _NIST,
    ),
    constraints=(
        Constraint(
            name="free_weir_tested_depth",
            cls="applicability",
            check=_weir_tested,
            text="where water flows into the node, its depth over the rim is at most "
            "0.062 D, D = 2 sqrt(A / pi) the diameter of the node",
            source=Source(
                citation=_RUBINATO,
                locator="section 4.1.1, p. 426: the free weir is shown to be valid up "
                "to the depth 0.062 D, the maximum tested",
                url=_RUBINATO_URL,
            ),
            satisfied={"surface_depth_m": 0.05, "head_above_rim_m": -1.0},
            violated={"surface_depth_m": 0.25, "head_above_rim_m": -1.0},
        ),
    ),
    constants=(
        Constant(name="g", value=9.80665, unit="m/s2", symbol="g", source=_NIST),
        Constant(
            name="weir_fraction",
            value=Fraction(2, 3),
            unit="-",
            symbol=r"\tfrac{2}{3}",
            source=Source(
                citation=_RUBINATO, locator="eq. (1), p. 422", url=_RUBINATO_URL
            ),
        ),
        Constant(
            name="weir_exponent",
            value=Fraction(3, 2),
            unit="-",
            symbol=r"\tfrac{3}{2}",
            source=Source(
                citation=_RUBINATO, locator="eq. (1), p. 422", url=_RUBINATO_URL
            ),
        ),
        Constant(
            name="villemonte_n",
            value=Fraction(3, 2),
            unit="-",
            symbol="n",
            source=Source(
                citation=_ROSSMAN,
                locator="eq. 6-26, p. 120: n = 3/2 for transverse weirs (Cassiopee: "
                "1.5 for a rectangular weir)",
                url=_ROSSMAN_URL,
            ),
        ),
        Constant(
            name="villemonte_exponent",
            value=0.385,
            unit="-",
            symbol="0.385",
            source=Source(
                citation=_ROSSMAN,
                locator="eq. 6-26, p. 120, after Villemonte (1947), Engineering "
                "News-Record, p. 866, whose scan could not be reached; Cassiopee "
                "gives the same exponent",
                url=_ROSSMAN_URL,
            ),
        ),
        Constant(
            name="linear_below",
            value=0.01,
            unit="m",
            symbol=r"\delta",
            source=Source(
                citation=_FEASIBILITY,
                locator="README 3.6: the orifice law is linear below 1 cm so that its "
                "slope stays bounded at a level difference of 0; the author's value, "
                "no open source (CMP-2.4 deviation until the author's values)",
                access="author-provided",
            ),
        ),
        Constant(
            name="tested_depth_ratio",
            value=0.062,
            unit="-",
            symbol="0.062",
            source=Source(
                citation=_RUBINATO,
                locator="section 4.1.1, p. 426: the deepest free weir tested, 0.062 "
                "of the diameter of the manhole",
                url=_RUBINATO_URL,
            ),
        ),
        Constant(
            name="default_node_area",
            value=1.167,
            unit="m2",
            symbol="A",
            source=_SWMM_UM52,
        ),
        Constant(
            name="default_weir_coefficient",
            value=0.54,
            unit="-",
            symbol="C_w",
            source=Source(
                citation=_RUBINATO,
                locator="table 3, p. 429: S1, free weir, 0.540 (also Itzi's "
                "free_weir_coeff)",
                url=_RUBINATO_URL,
            ),
        ),
        Constant(
            name="default_orifice_coefficient",
            value=0.167,
            unit="-",
            symbol="C_o",
            source=Source(
                citation=_RUBINATO,
                locator="table 3, p. 429: S3, orifice, 0.167 (also Itzi's "
                "orifice_coeff)",
                url=_RUBINATO_URL,
            ),
        ),
    ),
    properties=Properties(
        units="unit_specific",
        monotonic={"surface_depth_m": 1, "head_above_rim_m": -1, "weir_coefficient": 1},
        limits=(
            Limit(
                name="dry_cell",
                text="a cell without water over the rim, the head below it, exchanges "
                "nothing",
                inputs={"surface_depth_m": 0.0, "head_above_rim_m": -1.0},
                expected={"discharge_m3s": 0.0},
                tolerance=Tolerance(abs=0.0, reason="the law returns exactly 0 there"),
            ),
            Limit(
                name="equal_levels",
                text="a head at the level of the surface exchanges nothing",
                inputs={"surface_depth_m": 0.2, "head_above_rim_m": 0.2},
                expected={"discharge_m3s": 0.0},
                tolerance=Tolerance(abs=0.0, reason="Q_o(0) is exactly 0"),
            ),
            Limit(
                name="continuous",
                text="no jump where the head crosses the rim or reaches the surface",
                check=_continuous,
            ),
            Limit(
                name="decimal_oracle",
                text="the law equals the same law written in another form in decimal "
                "arithmetic of 50 digits, in each of its branches",
                check=_exchange_oracle,
            ),
        ),
    ),
    validation=(
        "Rubinato et al. (2017), table 3, p. 429: R2 of 0.988 of the calibrated free "
        "weir (S1) and of 0.998 of the orifice (S3, S4) against their steady "
        "measurements on a manhole of 240 mm at a scale of 1/6"
    ),
    formula_version=1,
    status="referenced",
    conventions=(
        "SI units: g = 9.806 65 m/s2, the conventional standard gravity (NIST SP 811)",
        (
            "discharge positive from the surface into the node, negative when the node "
            "spills; depth and head measured from the rim of the node, which is the "
            "bed of its cell"
        ),
        (
            "Hydraulik's defaults: C_w = 0.54, C_o = 0.167 (Rubinato et al. 2017, a "
            "manhole without a lid) and A = 1.167 m2, SWMM's MIN_SURFAREA, which the "
            "coupling writes into the SWMM input so that both use the same node"
        ),
    ),
    assumptions=(
        (
            "Villemonte's factor reduces the free weir once the head rises above the "
            "rim, instead of the submerged weir of Rubinato et al. (eq. (2), "
            "coefficient 0.056): Hydraulik's choice, which keeps the law continuous"
        ),
        (
            "the orifice law caps the flow from the surface into the node with the "
            "coefficient of the spill; Rubinato et al. give that equation (eq. (3)) no "
            "coefficient"
        ),
        (
            "below the rim the water falls freely into the node: the head of the "
            "orifice is the surface depth"
        ),
        "the velocity head of the surface flow is neglected, as in Rubinato et al.",
    ),
    traps={
        "singular_at_bound": "the square root of the orifice law at a level "
        "difference of 0: linear below 1 cm (the constant linear_below), so its slope "
        "stays bounded; the limits equal_levels and continuous",
    },
    reference_cases=("tests/fixtures/formulas/exchange-cases.json",),
    oracles=(
        Oracle(
            kind="algorithm",
            description="the law written in another form and evaluated in decimal "
            "arithmetic of 50 digits, in each of its branches",
            test="tests/unit/test_formulas_coupling.py (limit decimal_oracle)",
        ),
    ),
    base={"surface_depth_m": 0.05, "head_above_rim_m": -1.0, "node_area_m2": 1.167},
)


def exchange_discharge_m3s(
    surface_depth_m: float,
    head_above_rim_m: float,
    node_area_m2: float,
    weir_coefficient: float,
    orifice_coefficient: float,
) -> Exchange:
    """Return the discharge between a surface cell and a node, spec exchange_law.

    The third input is the reference area of the node in square metres, the footprint
    of the manhole (its name carries the unit, so the standard's check of this
    docstring, which allows no digit, keeps it out of the list below).

    Parameters
    ----------
    surface_depth_m : float
        Depth of the water of the cell over the rim [m].
    head_above_rim_m : float
        Head of the node over its rim [m]; negative below it.
    weir_coefficient, orifice_coefficient : float
        The coefficients of the free weir and of the orifice [-].

    Returns
    -------
    Exchange
        The discharge [m³/s], positive into the node, and the notices of the inputs.

    Raises
    ------
    InvalidInputError
        If an input is refused by the spec.
    """
    x, notices = checked_inputs(
        LAW,
        surface_depth_m=surface_depth_m,
        head_above_rim_m=head_above_rim_m,
        node_area_m2=node_area_m2,
        weir_coefficient=weir_coefficient,
        orifice_coefficient=orifice_coefficient,
    )
    out = checked_outputs(LAW, {"discharge_m3s": _exchange_m3s(x)})
    return Exchange(out.real("discharge_m3s"), notices)


# --- the relaxation ------------------------------------------------------------------


# pragma: no mutate start, test code: an oracle of the spec's limits (CMP-6.2), run
# only by the tests; its mutants change the check, not the formula
def _relaxation_oracle(run: Callable[..., Values]) -> None:
    points = ((1.0, 0.0, 0.1), (0.3, -0.2, 0.7), (-0.05, 0.4, 0.25), (2.5, 2.5, 0.3))
    for new, old, weight in points:
        exact = Fraction(weight) * Fraction(new) + (1 - Fraction(weight)) * Fraction(
            old
        )
        out = run(new_m3s=new, previous_m3s=old, weight=weight)
        assert_within(
            out.real("relaxed_m3s"),
            float(exact),
            rel=1e-15,
            abs=1e-17,
            reason="exact rational w Q + (1 - w) Q_prev: one rounding of 1 - w, two "
            "products and a sum",
        )


# pragma: no mutate end
RELAXATION: Final = FormulaSpec(
    name="exchange_relaxation",
    title="Under-relaxation of the exchange discharge",
    function="hydraulik.coupling.laws.relax",
    family="scheme",
    equation="Q = w Q_new + (1 - w) Q_previous",
    latex=r"Q = w\,Q_{new} + (1 - w)\,Q_{previous}",
    variables=(
        Variable(
            name="new_m3s",
            symbol="Q_{new}",
            unit="m3/s",
            description="Discharge the law gives in this interval.",
            physical=Range(
                test_low=-1000.0,
                test_high=1000.0,
                test_reason="a thousand m3/s through one node, beyond any manhole",
            ),
            applicability="unstated",
            typical=Range(low=-0.5, high=0.6, source=_LIVE_DISCHARGE),
        ),
        Variable(
            name="previous_m3s",
            symbol="Q_{previous}",
            unit="m3/s",
            description="Discharge used in the previous interval.",
            physical=Range(
                test_low=-1000.0,
                test_high=1000.0,
                test_reason="a thousand m3/s through one node, beyond any manhole",
            ),
            applicability="unstated",
            typical=Range(low=-0.5, high=0.6, source=_LIVE_DISCHARGE),
        ),
        Variable(
            name="weight",
            symbol="w",
            unit="-",
            description="Weight of the new discharge; 1 is no relaxation.",
            physical=Range(low=0.0, high=1.0, low_inclusive=False),
            applicability="unstated",
            typical=Range(
                low=0.1,
                high=1.0,
                source=Source(
                    citation=_ADR_0005.citation,
                    locator="Decision, two ways to spill: 1 in swmm_flooding, 0.1 in "
                    "coordinator, the defaults of --relaxation",
                    url=_ADR_0005.url,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="relaxed_m3s",
            unit="m3/s",
            symbol="Q",
            description="Discharge used in this interval.",
            physical=Range(),
        ),
    ),
    sources=(
        _ADR_0005,
        Source(
            citation=_FEASIBILITY,
            locator="README 2.5 and 3.9: the relaxation of the coordinator, 0.1",
            access="author-provided",
        ),
    ),
    properties=Properties(
        units="homogeneous",
        monotonic={"new_m3s": 1, "previous_m3s": 1},
        scalings=(
            Scaling(
                name="discharge",
                inputs={"new_m3s": 1, "previous_m3s": 1},
                outputs={"relaxed_m3s": 1},
                tolerance=Tolerance(
                    abs=1e-300,
                    reason="a power of two scales the products and the sum exactly in "
                    "binary, but for subnormal discharges",
                ),
            ),
        ),
        limits=(
            Limit(
                name="no_relaxation",
                text="w = 1 gives the new discharge",
                inputs={"new_m3s": 0.3, "previous_m3s": -0.2, "weight": 1.0},
                expected={"relaxed_m3s": 0.3},
                tolerance=Tolerance(
                    abs=0.0, reason="1 Q_new + 0 Q_previous is exactly Q_new"
                ),
            ),
            Limit(
                name="exact_rational",
                text="the relaxed discharge equals w Q_new + (1 - w) Q_previous in "
                "exact rational arithmetic",
                check=_relaxation_oracle,
            ),
        ),
    ),
    validation="none",
    formula_version=1,
    status="oracle only",
    conventions=(
        (
            "w is the option --relaxation; 1 (no relaxation) in swmm_flooding and 0.1 "
            "in coordinator unless given"
        ),
        (
            "the volume handed to the other model is that of the relaxed discharge, so "
            "the relaxation keeps the water balance (coupling_interval)"
        ),
    ),
    traps={
        "stability_bound": "w = 0 would freeze the exchange and w above 1 "
        "over-relax it: the range cases weight-physical_low and "
        "weight-physical_high_beyond are refused",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="w Q_new + (1 - w) Q_previous in exact rational arithmetic "
            "(fractions)",
            test="tests/unit/test_formulas_coupling.py (limit exact_rational)",
        ),
    ),
)


def relax(new_m3s: float, previous_m3s: float, weight: float) -> Relaxed:
    """Return the relaxed exchange discharge, spec exchange_relaxation.

    The first two inputs are the discharge the law gives in this interval and the one
    used in the previous interval, in cubic metres per second (their names carry the
    unit, so the standard's check of this docstring, which allows no digit, keeps
    them out of the list below).

    Parameters
    ----------
    weight : float
        Weight of the new discharge [-].

    Returns
    -------
    Relaxed
        The discharge used in the interval [m³/s].

    Raises
    ------
    InvalidInputError
        If an input is refused by the spec.
    """
    x, notices = checked_inputs(
        RELAXATION, new_m3s=new_m3s, previous_m3s=previous_m3s, weight=weight
    )
    weight_ = x.real("weight")
    relaxed = weight_ * x.real("new_m3s") + (1.0 - weight_) * x.real("previous_m3s")
    out = checked_outputs(RELAXATION, {"relaxed_m3s": relaxed})
    return Relaxed(
        out.real("relaxed_m3s"),
        notices,  # pragma: no mutate: the spec has no applicability range: always ()
    )


# --- the limit to the water of a cell ------------------------------------------------


def _water(x: Values) -> tuple[float, float]:
    """Return the water of the cell, h A [m3], and the sum of the inflows [m3/s]."""
    stored = x.real("depth_m") * x.real("cell_area_m2")
    asked = math.fsum(max(q, 0.0) for q in x.array("discharge_m3s").tolist())
    return stored, asked


def _share(x: Values) -> float:
    if x.real("depth_m") == 0.0:
        return 0.0
    stored, asked = _water(x)
    wanted = x.real("window_s") * asked
    if stored >= wanted:  # pragma: no mutate: the quotient is exactly 1 there too
        return 1.0
    return stored / wanted


def _limited(x: Values) -> tuple[NDArray[np.float64], float]:
    discharges = x.array("discharge_m3s")
    share = _share(x)
    inflows = discharges > 0.0  # pragma: no mutate: s times a zero Q is that zero
    return np.where(inflows, discharges * share, discharges), share


def _normal_water(x: Values) -> bool:
    """Whether the share of a wet cell is 1 or a quotient of normal numbers."""
    if x.real("depth_m") == 0.0:
        return True
    stored, asked = _water(x)
    smallest = sys.float_info.min
    limited = stored < x.real("window_s") * asked
    return stored >= smallest and (not limited or asked >= smallest)


# pragma: no mutate start, test code: the residual of the conservation law and the
# oracle of the spec's limits (CMP-6.2, CMP-6.5), run only by the tests; their
# mutants change the checks, not the formula
def _kept(x: Values, out: Values) -> float:
    """Return what the nodes take beyond the water of the cell, over the larger."""
    held = x.real("depth_m") * x.real("cell_area_m2") / x.real("window_s")
    taken = math.fsum(max(q, 0.0) for q in out.array("limited_m3s").tolist())
    scale = max(held, taken, 1e-300)
    return max(taken - held, 0.0) / scale


def _limit_oracle(run: Callable[..., Values]) -> None:
    cases = (
        ([1.0], 0.01, 4.0, 2.0),
        ([0.3, 0.1, -0.2], 0.02, 25.0, 1.5),
        ([0.002, 0.004], 0.1, 25.0, 61.0),
        ([0.5, 0.5], 0.0, 25.0, 2.0),
        ([-0.5, 0.0], 0.05, 25.0, 2.0),
    )
    for discharges, depth, area, window in cases:
        held = Fraction(depth) * Fraction(area) / Fraction(window)
        asked = sum((Fraction(q) for q in discharges if q > 0), Fraction(0))
        if depth == 0:
            share = Fraction(0)
        else:
            share = Fraction(1) if asked == 0 else min(Fraction(1), held / asked)
        exact = [float(Fraction(q) * share) if q > 0 else q for q in discharges]
        out = run(
            discharge_m3s=discharges,
            depth_m=depth,
            cell_area_m2=area,
            window_s=window,
        )
        assert_within(
            out.array("limited_m3s"),
            exact,
            rel=1e-15,
            abs=1e-18,
            reason="exact rational h A / W shared in proportion of the inflows: a few "
            "roundings of products, a sum and a quotient",
        )


# pragma: no mutate end
AVAILABLE_WATER: Final = FormulaSpec(
    name="available_water_limit",
    title="Inflow of the nodes of a cell limited to the water that stands in it",
    function="hydraulik.coupling.laws.limit_to_available_water",
    family="scheme",
    equation=(
        "Q_i' = s Q_i for Q_i > 0, Q_i' = Q_i otherwise; s = min(1, h A / (W sum_j "
        "max(Q_j, 0))) in a wet cell, s = 1 there when no node takes water, s = 0 in "
        "a dry cell (h = 0); W = dt_c + dtmax"
    ),
    latex=(
        r"Q_i' = \begin{cases} s\,Q_i & Q_i > 0 \\ Q_i & \text{otherwise} "
        r"\end{cases},\quad s = \begin{cases} \min\left(1, \frac{h A}{W \sum_j "
        r"\max(Q_j, 0)}\right) & h > 0 \\ 0 & h = 0 \end{cases}"
    ),
    variables=(
        Variable(
            name="discharge_m3s",
            symbol="Q",
            unit="m3/s",
            kind="real_array",
            description="Discharge of each node of the cell, positive into the "
            "network.",
            physical=Range(
                test_low=-1000.0,
                test_high=1000.0,
                test_reason="a thousand m3/s through one node, beyond any manhole",
            ),
            applicability="unstated",
            typical=Range(low=-0.5, high=0.6, source=_LIVE_DISCHARGE),
        ),
        Variable(
            name="depth_m",
            symbol="h",
            unit="m",
            description="Depth of the water in the cell.",
            physical=Range(
                low=0.0,
                test_high=100.0,
                test_reason="a hundred metres of water, beyond any urban flood",
            ),
            applicability="unstated",
            typical=Range(low=0.0, high=0.5, source=_LIVE_DEPTH),
        ),
        Variable(
            name="cell_area_m2",
            symbol="A",
            unit="m2",
            description="Area of the cell.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=1e6,
                test_reason="a cell of 1 km by 1 km, coarser than any model of a town",
            ),
            applicability="unstated",
            typical=Range(
                low=1.0,
                high=100.0,
                source=Source(
                    citation=_TESTS,
                    locator="cells of 1 m to 10 m, the bowl 5 m",
                ),
            ),
        ),
        Variable(
            name="window_s",
            symbol="W",
            unit="s",
            description="The exchange interval plus the largest step of SFINCS.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=86400.0,
                test_reason="a day, longer than any exchange interval",
            ),
            applicability="unstated",
            typical=Range(
                low=2.0,
                high=60.0,
                source=Source(
                    citation=_ADR_0005.citation,
                    locator="Decision, the loop: dt_c of 1 s to 30 s, dtmax at most "
                    "dt_c in the staged model",
                    url=_ADR_0005.url,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="limited_m3s",
            unit="m3/s",
            symbol="Q'",
            kind="real_array",
            description="The discharge each node takes or gives in the interval.",
            physical=Range(),
        ),
        Output(
            name="share",
            unit="-",
            symbol="s",
            description="The part of the asked inflow the cell gives; 0 in a dry cell.",
            physical=Range(low=0.0, high=1.0),
        ),
    ),
    sources=(
        Source(
            citation=_RUBINATO,
            locator="eq. (10), p. 425: a boundary cell cannot lose more water than it "
            "holds, the exchange limited to the depth times the area over the time "
            "step",
            url=_RUBINATO_URL,
        ),
        _ADR_0005,
    ),
    constraints=(
        Constraint(
            name="normal_water",
            cls="precondition",
            check=_normal_water,
            text="in a wet cell, h A is a normal float64 number, and so is the sum "
            "of the inflows where the water of the cell limits them: at least "
            "2.2e-308",
            source=Source(
                citation="IEEE 754 binary64, the float64 of NumPy: smallest normal "
                "number 2.2250738585072014e-308",
                locator="below it a number is subnormal and loses precision, which "
                "the share h A / (W sum max(Q, 0)) would carry",
            ),
            satisfied={"depth_m": 0.1},
            violated={"depth_m": 1e-310},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        monotonic={"depth_m": 1, "cell_area_m2": 1, "window_s": -1},
        scalings=(
            Scaling(
                name="length",
                inputs={"discharge_m3s": 3, "depth_m": 1, "cell_area_m2": 2},
                outputs={"limited_m3s": 3},
                tolerance=Tolerance(
                    abs=1e-300,
                    reason="powers of two scale the products, the sum and the "
                    "quotient exactly in binary, but for subnormal discharges",
                ),
            ),
            Scaling(
                name="time",
                inputs={"discharge_m3s": -1, "window_s": 1},
                outputs={"limited_m3s": -1},
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=1e-15,
                    reason="powers of two scale the products, the sum and the "
                    "quotient exactly in binary, but for subnormal discharges: a "
                    "halved subnormal discharge underflows and can break a rounding "
                    "tie of the sum of the inflows, an ulp of the share and of each "
                    "limited discharge",
                ),
            ),
        ),
        conservation=(
            Conservation(
                name="water_of_the_cell",
                text="the nodes of a cell together take at most the water that stands "
                "in it over the window, h A / W",
                residual=_kept,
                tolerance=Tolerance(
                    abs=1e-15,
                    reason="relative to the larger of the water and the inflow: the "
                    "share and its products round by a few ulp",
                ),
            ),
        ),
        limits=(
            Limit(
                name="no_inflow",
                text="nodes that only spill keep their discharges, with share 1, in "
                "a wet cell",
                inputs={"discharge_m3s": [-0.2, 0.0]},
                expected={"limited_m3s": [-0.2, 0.0], "share": 1.0},
                tolerance=Tolerance(abs=0.0, reason="nothing is computed then"),
            ),
            Limit(
                name="dry_cell",
                text="a dry cell gives no water: every inflow becomes 0, a spill "
                "stays, the share is 0",
                inputs={"discharge_m3s": [0.4, -0.1], "depth_m": 0.0},
                expected={"limited_m3s": [0.0, -0.1], "share": 0.0},
                tolerance=Tolerance(abs=0.0, reason="the share is exactly 0"),
            ),
            Limit(
                name="exact_rational",
                text="the limited discharges equal h A / W shared in proportion of "
                "the inflows in exact rational arithmetic",
                check=_limit_oracle,
            ),
        ),
    ),
    validation="none",
    formula_version=1,
    status="oracle only",
    conventions=(
        (
            "only water from the surface into the network is limited; a spill is "
            "never limited"
        ),
        (
            "the nodes of one cell share one limit in proportion of their inflows "
            "(ADR-0005)"
        ),
        (
            "the window W is the exchange interval plus dtmax of SFINCS, the longest "
            "interval SFINCS may take before the exchange is set again"
        ),
    ),
    assumptions=(
        (
            "SFINCS clips the level at the bed and creates the water it could not "
            "remove (extraction note 7), so the coupler never asks a cell for more "
            "than it holds over W; Hydraulik's construction"
        ),
    ),
    traps={
        "difference_denominator": "the share h A / (W sum max(Q, 0)) when no node "
        "takes water: the limit no_inflow (share 1, discharges unchanged), and s = 0 "
        "in a dry cell whatever the nodes ask (the limit dry_cell)",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="h A / W shared in proportion of the inflows in exact "
            "rational arithmetic (fractions)",
            test="tests/unit/test_formulas_coupling.py (limit exact_rational)",
        ),
    ),
)


def limit_to_available_water(
    discharge_m3s: Sequence[float] | NDArray[np.float64],
    depth_m: float,
    cell_area_m2: float,
    window_s: float,
) -> Limited:
    """Limit the inflow of the nodes of a cell to its water, spec available_water_limit.

    The first input is the requested discharge of each node of the cell in cubic
    metres per second, and the third the area of the cell in square metres (their
    names carry the unit, so the standard's check of this docstring, which allows no
    digit, keeps them out of the list below).

    Parameters
    ----------
    depth_m : float
        Depth of the water in the cell [m].
    window_s : float
        The exchange interval plus the largest step of SFINCS [s].

    Returns
    -------
    Limited
        The discharge of each node [m³/s] and the share of the asked inflow.

    Raises
    ------
    InvalidInputError
        If an input is refused by the spec.
    """
    x, notices = checked_inputs(
        AVAILABLE_WATER,
        discharge_m3s=discharge_m3s,
        depth_m=depth_m,
        cell_area_m2=cell_area_m2,
        window_s=window_s,
    )
    limited, share = _limited(x)
    out = checked_outputs(AVAILABLE_WATER, {"limited_m3s": limited, "share": share})
    return Limited(
        out.array("limited_m3s"),
        out.real("share"),
        notices,  # pragma: no mutate: the spec has no applicability range: always ()
    )


SPECS: Final = (LAW, RELAXATION, AVAILABLE_WATER)
"""The Tier A formulas of this module, in the order of ``docs/FORMULAS.md``."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="swmm_node_area",
        function="hydraulik.coupling.coupler.Inlet.area_m2",
        definition="the default area of a node: SWMM's MIN_SURFAREA, 12.566 ft2 (a "
        "manhole of 4 ft), which is 1.16742 m2 at 0.3048 m per foot; SWMM's manual "
        "gives it in SI units as 1.167 m2, the constant default_node_area of "
        "exchange_law",
        convention="the default is SWMM's own SI value, 1.167 m2 (0.036 % under the "
        "converted 12.566 ft2), so a coupled node and SWMM's own node have one area; "
        "Hydraulik converts no square feet",
        source=_SWMM_UM52,
        constants=(
            Constant(
                name="min_surfarea_ft2",
                value=Fraction(12_566, 1000),
                unit="ft2",
                source=_SWMM_UM52,
            ),
            Constant(
                name="square_metres_per_square_foot",
                value=UNITS["ft"].factor ** 2,
                unit="m2/ft2",
                source=UNITS["ft"].source,
            ),
        ),
    ),
    TierBSpec(
        name="inlet_scaled",
        function="hydraulik.coupling.coupler.Inlet.scaled",
        definition="An inlet with both coefficients of the exchange law, C_w and C_o, "
        "multiplied by one factor; the area unchanged.",
        convention="One factor for both coefficients; no caller in Hydraulik's code, "
        "the tests vary the coefficients with it.",
        source=Source(
            citation=_RUBINATO,
            locator="the weir coefficient C_w and the orifice coefficient C_o of the "
            "exchange equations",
            url=_RUBINATO_URL,
        ),
    ),
)
"""The Tier B formulas of the module: the default area of a node and the scaled inlet
(CMP-2.2)."""
