"""The coupling scheme of SFINCS and SWMM, declared by the spec of Nogat CMP §2.

:data:`INTERVAL` (``coupling_interval``) declares the explicit scheme of the coupling
(ADR-0005), one exchange interval at a time: the volume that leaves the surface is the
discharge used times the time SFINCS advanced, SWMM gets it as a lateral inflow over
the interval with the discharge of an inflow from outside, and what SWMM flooded comes
back to the cell at the rate the loop set. :func:`interval_volumes` computes the volumes
of one node in one interval; :func:`hydraulik.coupling.coupler.couple` runs the loop
and adds them up. ``docs/FORMULAS.md`` shows the equation, the ranges and the sources.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Final

from hydraulik._formulas import checked_inputs, checked_outputs
from hydraulik.nogat_formulas import (
    Conservation,
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    Tolerance,
    Values,
    Variable,
    assert_within,
)

__all__ = ["INTERVAL", "SPECS", "IntervalVolumes", "interval_volumes"]

_ADR_0005 = (
    "Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, "
    "in a process of its own (2026-10-25)"
)
_ADR_0005_URL = (
    "https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md"
)
_TESTS = (
    "Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 "
    "cells of 5 m, a manhole of 1.167 m2) and the networks of tests/unit"
)
_LIVE_DISCHARGE = Source(
    citation=_TESTS,
    locator="the live runs of the bowl on SFINCS v2.4.1 (the live corpus of model "
    "couple): up to 0.54 m3/s into the manhole, and the law spills up to 0.16 m3/s "
    "in coordinator",
)
_LIVE_SPILL = Source(
    citation=_TESTS,
    locator="the live runs of the bowl: SWMM's flooding comes back at up to 0.71 m3/s",
)
_LIVE_INFLOW = Source(
    citation=_TESTS,
    locator="the live runs of the bowl: the hydrograph of hydrolog route network "
    "peaks at 0.175 m3/s; the unit tests give 0.01 to 0.11 m3/s",
)
_DISCHARGE_TEST = Range(
    test_low=-1000.0,
    test_high=1000.0,
    test_reason="a thousand m3/s through one node, beyond any manhole",
)
_EXACT_SCALING = Tolerance(
    abs=1e-300,
    reason="a power of two scales the products and the quotient exactly in binary, "
    "but for subnormal volumes",
)
_SECONDS = Range(
    low=0.0,
    low_inclusive=False,
    test_high=86400.0,
    test_reason="a day, longer than any exchange interval",
)
_FLOAT64 = Source(
    citation="IEEE 754 binary64, the float64 of NumPy: largest finite number 1.8e308",
    locator="the quotient dt_s / dt_c of the lateral inflow",
)


@dataclass(frozen=True)
class IntervalVolumes:
    """The volumes of one node in one exchange interval (spec ``coupling_interval``).

    Attributes
    ----------
    taken_m3 : float
        Volume that left the surface into the node [m3]; negative when the law
        spilled.
    returned_m3 : float
        Volume of SWMM's flooding handed back to the cell [m3].
    lateral_inflow_m3s : float
        The lateral inflow SWMM gets over the interval [m3/s].
    notices : tuple of dict
        None: the spec states no applicability range.
    """

    taken_m3: float
    returned_m3: float
    lateral_inflow_m3s: float
    notices: tuple[dict[str, Any], ...] = ()


def _volumes(x: Values) -> dict[str, float]:
    discharge, advanced = x.real("discharge_m3s"), x.real("advanced_s")
    # Q (dt_s / dt_c), not V / dt_c: a subnormal V would carry its rounding into q.
    lateral = discharge * (advanced / x.real("interval_s")) + x.real("inflow_m3s")
    return {
        "taken_m3": discharge * advanced,
        "returned_m3": x.real("spill_m3s") * advanced,
        "lateral_inflow_m3s": lateral,
    }


def _finite_volumes(x: Values) -> bool:
    """Whether the volumes and the lateral inflow are finite float64 numbers."""
    return all(math.isfinite(value) for value in _volumes(x).values())


# pragma: no mutate start, test code: the residuals of the conservation laws and the
# oracle of the spec's limits (CMP-6.2, CMP-6.5), run only by the tests; their
# mutants change the checks, not the formula
def _network_gets_the_surface_water(x: Values, out: Values) -> float:
    """Return (lateral - inflow) dt_c - V over the larger, which must vanish."""
    interval = x.real("interval_s")
    given = (out.real("lateral_inflow_m3s") - x.real("inflow_m3s")) * interval
    taken = out.real("taken_m3")
    scale = max(abs(given), abs(taken), x.real("inflow_m3s") * interval, 1e-300)
    return (given - taken) / scale


def _surface_loses_the_exchange(x: Values, out: Values) -> float:
    """Return (Q - s) dt_s - (V - R) over the larger, which must vanish."""
    advanced = x.real("advanced_s")
    lost = (x.real("discharge_m3s") - x.real("spill_m3s")) * advanced
    booked = out.real("taken_m3") - out.real("returned_m3")
    scale = max(abs(lost), abs(out.real("taken_m3")), abs(out.real("returned_m3")))
    return (lost - booked) / max(scale, 1e-300)


def _interval_oracle(run: Callable[..., Values]) -> None:
    points = (
        (0.05, 0.0, 1.0, 1.25, 0.0),
        (0.012, 0.003, 5.0, 4.5, 0.4),
        (-0.02, 0.0, 2.0, 2.0, 0.0),
        (0.3, -0.01, 1.0, 0.75, 1.5),
    )
    for discharge, spill, interval, advanced, inflow in points:
        q, s, dt_c, dt_s, q_in = (
            Fraction(v) for v in (discharge, spill, interval, advanced, inflow)
        )
        out = run(
            discharge_m3s=discharge,
            spill_m3s=spill,
            interval_s=interval,
            advanced_s=advanced,
            inflow_m3s=inflow,
        )
        assert_within(
            [
                out.real("taken_m3"),
                out.real("returned_m3"),
                out.real("lateral_inflow_m3s"),
            ],
            [float(q * dt_s), float(s * dt_s), float(q * dt_s / dt_c + q_in)],
            rel=1e-15,
            abs=1e-18,
            reason="exact rational V = Q dt_s, R = s dt_s and Q dt_s / dt_c + q_in: "
            "one rounding of each product, the quotient and the sum",
        )


# pragma: no mutate end
INTERVAL: Final = FormulaSpec(
    name="coupling_interval",
    title="Volumes of one node in one interval of the explicit coupling of SFINCS and "
    "SWMM",
    function="hydraulik.coupling.scheme.interval_volumes",
    family="scheme",
    equation=(
        "V = Q dt_s; R = s dt_s; q = Q dt_s / dt_c + q_in; the surface loses V - R, "
        "the network gets q dt_c; s = P / dt_c in swmm_flooding (P flooded by SWMM "
        "and not yet handed back), s = 0 in coordinator"
    ),
    latex=(
        r"V = Q\,\Delta t_s,\quad R = s\,\Delta t_s,\quad "
        r"q = Q\,\frac{\Delta t_s}{\Delta t_c} + q_{in}"
    ),
    variables=(
        Variable(
            name="discharge_m3s",
            symbol="Q",
            unit="m3/s",
            description="Discharge used in the interval: the law, relaxed and limited "
            "to the water of the cell; positive into the node.",
            physical=_DISCHARGE_TEST,
            applicability="unstated",
            typical=Range(low=-0.5, high=0.6, source=_LIVE_DISCHARGE),
        ),
        Variable(
            name="spill_m3s",
            symbol="s",
            unit="m3/s",
            description="Rate at which SWMM's flooding comes back to the cell in the "
            "interval.",
            physical=_DISCHARGE_TEST,
            applicability="unstated",
            typical=Range(low=0.0, high=0.8, source=_LIVE_SPILL),
        ),
        Variable(
            name="interval_s",
            symbol=r"\Delta t_c",
            unit="s",
            description="Length of the exchange interval.",
            physical=_SECONDS,
            applicability="unstated",
            typical=Range(
                low=1.0,
                high=30.0,
                source=Source(
                    citation=_ADR_0005,
                    locator="Evidence: dt_c of 1 s and 5 s; the catalog of model "
                    "couple, 30 s halves the exchange of a surcharged network",
                    url=_ADR_0005_URL,
                ),
            ),
        ),
        Variable(
            name="advanced_s",
            symbol=r"\Delta t_s",
            unit="s",
            description="Time SFINCS advanced in the interval, up to one adaptive step "
            "beyond its end.",
            physical=_SECONDS,
            applicability="unstated",
            typical=Range(
                low=0.5,
                high=60.0,
                source=Source(
                    citation=_ADR_0005,
                    locator="Decision, the loop: SFINCS overshoots the end of the "
                    "interval by up to one step, dtmax at most dt_c",
                    url=_ADR_0005_URL,
                ),
            ),
        ),
        Variable(
            name="inflow_m3s",
            symbol="q_{in}",
            unit="m3/s",
            description="Discharge of an inflow from outside the model at the middle "
            "of the interval.",
            physical=Range(
                low=0.0,
                test_high=1000.0,
                test_reason="a thousand m3/s into one node, beyond any sewer",
            ),
            applicability="unstated",
            typical=Range(low=0.0, high=0.2, source=_LIVE_INFLOW),
        ),
    ),
    outputs=(
        Output(
            name="taken_m3",
            unit="m3",
            symbol="V",
            description="Volume that left the surface into the node.",
            physical=Range(),
        ),
        Output(
            name="returned_m3",
            unit="m3",
            symbol="R",
            description="Volume of SWMM's flooding handed back to the cell.",
            physical=Range(),
        ),
        Output(
            name="lateral_inflow_m3s",
            unit="m3/s",
            symbol="q",
            description="Lateral inflow SWMM gets over the interval.",
            physical=Range(),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0005,
            locator="Decision, the loop: V = Q (t_new - t_old), SWMM gets V / dt_c; "
            "two ways to spill",
            url=_ADR_0005_URL,
        ),
        Source(
            citation="Hydraulik's feasibility test of the coupling of SFINCS and SWMM "
            "(the author's notes)",
            locator="extraction note 3: the explicit scheme that exchanges volumes",
            access="author-provided",
        ),
    ),
    constraints=(
        Constraint(
            name="finite_volumes",
            cls="precondition",
            check=_finite_volumes,
            text="V, R and Q dt_s / dt_c + q_in are finite float64 numbers: an "
            "interval above about 1e-300 s at the discharges and times of the test "
            "ranges",
            source=_FLOAT64,
            satisfied={"discharge_m3s": 0.1, "interval_s": 5.0},
            violated={"discharge_m3s": 0.1, "interval_s": 5e-324},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        monotonic={"discharge_m3s": 1},
        scalings=(
            Scaling(
                name="discharge",
                inputs={"discharge_m3s": 1, "spill_m3s": 1, "inflow_m3s": 1},
                outputs={"taken_m3": 1, "returned_m3": 1, "lateral_inflow_m3s": 1},
                tolerance=_EXACT_SCALING,
            ),
            Scaling(
                name="time",
                inputs={"interval_s": 1, "advanced_s": 1},
                outputs={"taken_m3": 1, "returned_m3": 1},
                tolerance=_EXACT_SCALING,
            ),
        ),
        conservation=(
            Conservation(
                name="network_gets_the_surface_water",
                text="over the interval SWMM gets the volume that left the surface, "
                "besides the inflow: (q - q_in) dt_c = V",
                residual=_network_gets_the_surface_water,
                tolerance=Tolerance(
                    abs=1e-15,
                    reason="relative to the larger volume: the quotient by dt_c, the "
                    "sum and the product round by a few ulp",
                ),
            ),
            Conservation(
                name="surface_loses_the_exchange",
                text="the surface loses what the node took less what came back: "
                "(Q - s) dt_s = V - R",
                residual=_surface_loses_the_exchange,
                tolerance=Tolerance(
                    abs=1e-15,
                    reason="relative to the larger volume: two products and a "
                    "difference round by a few ulp",
                ),
            ),
        ),
        limits=(
            Limit(
                name="exact_rational",
                text="the volumes and the lateral inflow equal V = Q dt_s, R = s dt_s "
                "and Q dt_s / dt_c + q_in in exact rational arithmetic",
                check=_interval_oracle,
            ),
        ),
    ),
    validation=(
        "none; ADR-0005 reports the water balance of live runs of the bowl on SFINCS "
        "v2.4.1: a total error of -0.125 % of the rain at dt_c = 1 s, of which the "
        "interface adds none"
    ),
    formula_version=1,
    status="oracle only",
    conventions=(
        (
            "an explicit scheme: each interval the law, the relaxation and the limit "
            "set the discharges, SFINCS advances, then SWMM advances in strides of "
            "1 s to the end of the interval"
        ),
        (
            "volumes, not rates, are exchanged: what left the surface in the time "
            "SFINCS advanced is what SWMM gets over the interval, so the interface "
            "adds no water; what remains is a shift of at most one step of SFINCS"
        ),
        (
            "swmm_flooding: what SWMM floods out of a node in an interval comes back "
            "to its cell over the next interval, s = P / dt_c; coordinator: the law "
            "spills the node and s = 0"
        ),
        (
            "an inflow from outside enters at its discharge at the middle of the "
            "interval (the midpoint rule); the outfalls' volume is booked by the "
            "trapezoid rule of SWMM's strides"
        ),
    ),
    traps={
        "many_small_terms": "the loop adds the volumes of every interval of a run "
        "(couple): math.fsum, against an exact sum over a long run in "
        "tests/unit/test_coupler.py",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="V = Q dt_s, R = s dt_s and Q dt_s / dt_c + q_in in exact "
            "rational arithmetic (fractions)",
            test="tests/unit/test_formulas_coupling.py (limit exact_rational)",
        ),
    ),
)


def interval_volumes(
    discharge_m3s: float,
    spill_m3s: float,
    interval_s: float,
    advanced_s: float,
    inflow_m3s: float,
) -> IntervalVolumes:
    """Return the volumes of one node in one exchange interval, spec coupling_interval.

    The first two inputs are the discharge used in the interval, positive into the
    node, and the rate at which SWMM's flooding comes back to the cell, and the last
    is the discharge of an inflow from outside the model, each in cubic metres per
    second (their names carry the unit, so the standard's check of this docstring,
    which allows no digit, keeps them out of the list below).

    Parameters
    ----------
    interval_s : float
        Length of the interval [s].
    advanced_s : float
        Time SFINCS advanced in the interval [s].

    Returns
    -------
    IntervalVolumes
        The volume taken and the volume returned [m³] and the lateral inflow of SWMM
        [m³/s].

    Raises
    ------
    InvalidInputError
        If an input is refused by the spec.
    """
    x, notices = checked_inputs(
        INTERVAL,
        discharge_m3s=discharge_m3s,
        spill_m3s=spill_m3s,
        interval_s=interval_s,
        advanced_s=advanced_s,
        inflow_m3s=inflow_m3s,
    )
    out = checked_outputs(INTERVAL, _volumes(x))
    return IntervalVolumes(
        out.real("taken_m3"),
        out.real("returned_m3"),
        out.real("lateral_inflow_m3s"),
        notices,  # pragma: no mutate: the spec has no applicability range: always ()
    )


SPECS: Final = (INTERVAL,)
"""The Tier A formula of this module."""
