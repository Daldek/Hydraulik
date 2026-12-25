"""The thresholds that flag a result, declared by the specs of Nogat CMP §2.

The water balance of a SFINCS run (``results read``, ``model run``, ``model couple``)
is flagged by :func:`balance_flag` (spec ``balance_residual``), :func:`rain_flag`
(``rain_check``) and :func:`time_flag` (``time_check``); SWMM's flow-routing continuity
error (``swmm run``, ``model couple``) by :func:`continuity_flag`
(``continuity_check``). Their thresholds are provisional, the project's own values
(ADR-0021, step C4), so the specs have the status ``unreferenced`` and every result
they flag carries the notice ``unreferenced_formula`` (CMP-5.1). ``docs/FORMULAS.md``
shows their equations, constants, ranges and sources.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from hydraulik._formulas import checked_inputs, checked_outputs
from hydraulik.nogat_formulas import (
    Constant,
    Constraint,
    FormulaSpec,
    Limit,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    Tolerance,
    Values,
    Variable,
)

__all__ = [
    "BALANCE",
    "CONTINUITY",
    "RAIN",
    "SPECS",
    "TIME",
    "Flag",
    "RainCheck",
    "TimeCheck",
    "balance_flag",
    "continuity_flag",
    "rain_flag",
    "time_flag",
]

# --- sources -------------------------------------------------------------------------

_FEASIBILITY = (
    "Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished "
    "notes)"
)
_PROVISIONAL = "provisional until it is set (ADR-0021, C4)"
_ADR_0005 = (
    "Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, "
    "in a process of its own (2026-10-25)"
)
_ADR_0005_URL = (
    "https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md"
)
_README_71 = Source(
    citation=_FEASIBILITY,
    locator="README 7.1: the checks of a run and their thresholds, " + _PROVISIONAL,
    access="author-provided",
)
_RESULTS = (
    "Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004)"
)
_RUNS = Source(
    citation=_ADR_0005,
    locator="Evidence: the bowl, 60 mm of rain in 30 min on 20 x 20 cells of 5 m (600 "
    "m3), one hour",
    url=_ADR_0005_URL,
)
_NO_UNIT = (
    "a percent and a choice have no unit: a change of units changes no input; the "
    "generic check compares no choice"
)


@dataclass(frozen=True)
class Flag:
    """The flag a threshold gives a result.

    Attributes
    ----------
    flag : str
        ``none``, or the flag or notice the result gets.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    flag: str
    notices: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class RainCheck:
    """The rain of a map against its file (spec ``rain_check``).

    Attributes
    ----------
    rain_difference : float
        Difference of the two as a share of the file's rain.
    flag : {"none", "rain_mismatch"}
        The flag the balance gets.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    rain_difference: float
    flag: str
    notices: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class TimeCheck:
    """The time of the last depth map against the end of the run (spec ``time_check``).

    Attributes
    ----------
    time_offset_s : float
        Distance of the last depth map from the end of the run [s].
    flag : {"none", "time_mismatch"}
        The flag the balance gets.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    time_offset_s: float
    flag: str
    notices: tuple[dict[str, Any], ...] = ()


# --- the balance ----------------------------------------------------------------------


def _balance_limits(run: Callable[..., Values]) -> None:
    limit = BALANCE.constant("residual_limit")
    beyond = math.nextafter(limit, math.inf)
    for percent, open_boundary, wanted in (
        (limit, "no", "none"),
        (beyond, "no", "balance_residual"),
        (-beyond, "no", "balance_residual"),
        (beyond, "yes", "none"),
        (-limit, "yes", "none"),
        (-beyond, "yes", "balance_gain"),
    ):
        found = run(residual_percent=percent, open_boundary=open_boundary).choice(
            "flag"
        )
        assert found == wanted, f"{percent!r} %, open {open_boundary}: {found}"


BALANCE: Final = FormulaSpec(
    name="balance_residual",
    title="Flag of the residual of a water balance: an error of a closed model, a gain "
    "of an open one",
    function="hydraulik.flags.balance_flag",
    family="classification",
    equation="balance_residual where closed and |r| > r_max; balance_gain where open "
    "and r < -r_max; else none",
    latex=r"|r| > r_{max}\ \text{(closed)}, \quad r < -r_{max}\ \text{(open)}",
    variables=(
        Variable(
            name="residual_percent",
            symbol="r",
            unit="%",
            description="Residual of the balance: of the rain (a SFINCS run) or of the "
            "water that entered (a coupled run).",
            physical=Range(
                test_low=-10000.0,
                test_high=10000.0,
                test_reason="a residual a hundred times the water that entered",
            ),
            applicability="unstated",
            typical=Range(
                low=-20.0,
                high=20.0,
                source=Source(
                    citation=_ADR_0005,
                    locator="Evidence: -0.125 % of a right run, -12.1 % and +19.0 % "
                    "with the wrong unit of qext",
                    url=_ADR_0005_URL,
                ),
            ),
        ),
        Variable(
            name="open_boundary",
            symbol=r"\text{open}",
            unit="-",
            kind="choice",
            description="yes when the model has outflow cells, so the residual is the "
            "water that left over them.",
            choices=("no", "yes"),
        ),
    ),
    outputs=(
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The flag the balance gets.",
            choices=("none", "balance_residual", "balance_gain"),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0005,
            locator="Decision, the worker: the parent books the water and flags a "
            "residual above 1 %; with outflow cells only a gain is an error",
            url=_ADR_0005_URL,
        ),
        _README_71,
    ),
    constants=(
        Constant(
            name="residual_limit",
            value=1.0,
            unit="%",
            symbol="r_{max}",
            source=Source(
                citation=_ADR_0005,
                locator="Decision, the worker: a residual above 1 %; " + _PROVISIONAL,
                url=_ADR_0005_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="no_dimensional_input",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT),
            ),
        ),
        limits=(
            Limit(
                name="at_the_limits",
                text="a residual of exactly r_max raises no flag, the next float "
                "beyond "
                "does; an open model is flagged only for a gain",
                check=_balance_limits,
            ),
        ),
    ),
    validation="none: a right coupled run closes within 0.3 % (ADR-0005, Evidence); "
    "the threshold is the project's own",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "a run forced at its boundary (water-level cells, discharge points) "
            "exchanges "
            "water the map does not hold: its residual is no check and is not flagged"
        ),
        "a SFINCS run without rain books no balance and is not flagged",
        "the residual must exceed r_max, not equal it",
    ),
    traps={
        "class_limit": "limit at_the_limits: residuals of exactly r_max and -r_max and "
        "the next floats beyond",
    },
)


def balance_flag(residual_percent: float, open_boundary: str) -> Flag:
    """Return the flag of the residual of a water balance, spec balance_residual.

    Parameters
    ----------
    residual_percent : float
        The residual [percent of the water that entered].
    open_boundary : {"no", "yes"}
        Whether the model has outflow cells.

    Returns
    -------
    Flag
        ``none``, ``balance_residual`` or ``balance_gain``, and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(
        BALANCE, residual_percent=residual_percent, open_boundary=open_boundary
    )
    percent, limit = x.real("residual_percent"), BALANCE.constant("residual_limit")
    if x.choice("open_boundary") == "yes":
        flag = "balance_gain" if percent < -limit else "none"
    else:
        flag = "balance_residual" if abs(percent) > limit else "none"
    out = checked_outputs(BALANCE, {"flag": flag})
    return Flag(out.choice("flag"), notices)


# --- the rain and the time of a map ---------------------------------------------------


def _rain_limits(run: Callable[..., Values]) -> None:
    expected = 1000.0
    tolerance = RAIN.constant("rain_tolerance")
    edge = expected + tolerance * expected
    for rain, wanted in (
        (edge, "none"),
        (math.nextafter(edge, math.inf), "rain_mismatch"),
        (expected - tolerance * expected, "none"),
        (math.nextafter(expected - tolerance * expected, 0.0), "rain_mismatch"),
    ):
        found = run(rain_m3=rain, expected_rain_m3=expected).choice("flag")
        assert found == wanted, f"rain {rain!r} of {expected}: {found}, not {wanted}"


RAIN: Final = FormulaSpec(
    name="rain_check",
    title="Flag of a SFINCS map whose rain differs from the precipitation file",
    function="hydraulik.flags.rain_flag",
    family="classification",
    equation="d = |P - P_f| / P_f; rain_mismatch where d > d_max",
    latex=r"\frac{|P - P_f|}{P_f} > d_{max}",
    variables=(
        Variable(
            name="rain_m3",
            symbol="P",
            unit="m3",
            description="Rain the map holds over the domain (cumprcp).",
            physical=Range(
                low=0.0,
                test_high=1e9,
                test_reason="a billion m3, 100 mm on 10,000 km2",
            ),
            applicability="unstated",
            typical=Range(low=100.0, high=1000.0, source=_RUNS),
        ),
        Variable(
            name="expected_rain_m3",
            symbol="P_f",
            unit="m3",
            description="Rain of the precipitation file over the domain.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=1e9,
                test_reason="a billion m3, 100 mm on 10,000 km2",
            ),
            applicability="unstated",
            typical=Range(low=100.0, high=1000.0, source=_RUNS),
        ),
    ),
    constraints=(
        Constraint(
            name="finite_difference",
            cls="precondition",
            check=lambda x: math.isfinite(
                abs(x.real("rain_m3") - x.real("expected_rain_m3"))
                / x.real("expected_rain_m3")
            ),
            text="|P - P_f| / P_f is a finite float64",
            source=Source(
                citation="IEEE 754 binary64, the float64 of NumPy: largest finite "
                "number 1.8e308",
                locator="the quotient of the rain check",
            ),
            satisfied={"rain_m3": 600.0, "expected_rain_m3": 600.0},
            violated={"rain_m3": 1e9, "expected_rain_m3": 1e-310},
        ),
    ),
    outputs=(
        Output(
            name="rain_difference",
            unit="-",
            symbol="d",
            description="Difference of the two as a share of the file's rain.",
            physical=Range(low=0.0),
        ),
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The flag the balance gets.",
            choices=("none", "rain_mismatch"),
        ),
    ),
    sources=(
        Source(
            citation=_RESULTS,
            locator="surface_balance: the rain of the map against the precipitation "
            "file, with the threshold of the balance",
        ),
        _README_71,
    ),
    constants=(
        Constant(
            name="rain_tolerance",
            value=0.01,
            unit="-",
            symbol="d_{max}",
            source=Source(
                citation=_RESULTS,
                locator="surface_balance: 1 % of the file's rain, the threshold of the "
                "balance; " + _PROVISIONAL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="volumes",
                inputs={"rain_m3": 1, "expected_rain_m3": 1},
                outputs={},
                tolerance=Tolerance(
                    abs=0.0,
                    reason="a power of two scales both volumes and leaves their "
                    "relative difference exactly; so the flag (no choice is compared)",
                ),
            ),
        ),
        limits=(
            Limit(
                name="at_the_limit",
                text="a difference of exactly d_max raises no flag, more does",
                check=_rain_limits,
            ),
        ),
    ),
    validation="none: SFINCS applies the rain of its file (cumprcp); a difference "
    "points at a wrong file or unit; the threshold is the project's own",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "checked only when the run had rain, its map holds the accumulated rain "
            "and "
            "the file's rain is known and above zero"
        ),
        "the difference must exceed d_max of the file's rain, not equal it",
    ),
    traps={
        "class_limit": "limit at_the_limit: a map rain of exactly (1 + d_max) P_f and "
        "the next float beyond",
    },
)


def rain_flag(rain_m3: float, expected_rain_m3: float) -> RainCheck:
    """Return the flag of a map whose rain differs from its file, spec rain_check.

    The inputs are the rain the map holds over the domain and the rain of the
    precipitation file over it, in cubic metres (their names carry the unit, so the
    standard's check of this docstring, which allows no digit, keeps them out of a
    list of parameters).

    Returns
    -------
    RainCheck
        The relative difference, ``none`` or ``rain_mismatch``, and the notice of the
        spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(
        RAIN, rain_m3=rain_m3, expected_rain_m3=expected_rain_m3
    )
    rain, expected = x.real("rain_m3"), x.real("expected_rain_m3")
    difference = abs(rain - expected)
    flag = (
        "rain_mismatch"
        if difference > RAIN.constant("rain_tolerance") * expected
        else "none"
    )
    out = checked_outputs(
        RAIN, {"rain_difference": difference / expected, "flag": flag}
    )
    return RainCheck(out.real("rain_difference"), out.choice("flag"), notices)


def _time_limits(run: Callable[..., Values]) -> None:
    end = 3600.0
    tolerance = TIME.constant("time_tolerance")
    for time_s, wanted in (
        (end - tolerance, "none"),
        (math.nextafter(end - tolerance, 0.0), "time_mismatch"),
        (end + tolerance, "none"),
    ):
        found = run(map_time_s=time_s, end_time_s=end).choice("flag")
        assert found == wanted, f"a map at {time_s!r} s: {found}, not {wanted}"


TIME: Final = FormulaSpec(
    name="time_check",
    title="Flag of a SFINCS map whose last depth map is not at the end of the run",
    function="hydraulik.flags.time_flag",
    family="classification",
    equation="o = |t_map - t_end|; time_mismatch where o > o_max",
    latex=r"|t_{map} - t_{end}| > o_{max}",
    variables=(
        Variable(
            name="map_time_s",
            symbol="t_{map}",
            unit="s",
            description="Time of the last depth map, from the start of the run.",
            physical=Range(
                low=0.0,
                test_high=31_622_400.0,
                test_reason="a year of a leap year, longer than any run",
            ),
            applicability="unstated",
            typical=Range(
                low=1800.0,
                high=14400.0,
                source=Source(
                    citation="Hydraulik's model build (hydraulik.model.build)",
                    locator="a run of a design rain of 15 to 180 min and the recession "
                    "of 60 min of --recession-min",
                ),
            ),
        ),
        Variable(
            name="end_time_s",
            symbol="t_{end}",
            unit="s",
            description="End of the run (tstop), the time of the accumulated maps.",
            physical=Range(
                low=0.0,
                test_high=31_622_400.0,
                test_reason="a year of a leap year, longer than any run",
            ),
            applicability="unstated",
            typical=Range(
                low=1800.0,
                high=14400.0,
                source=Source(
                    citation="Hydraulik's model build (hydraulik.model.build)",
                    locator="a run of a design rain of 15 to 180 min and the recession "
                    "of 60 min of --recession-min",
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="time_offset_s",
            unit="s",
            symbol="o",
            description="Distance of the last depth map from the end of the run.",
            physical=Range(low=0.0),
        ),
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The flag the balance gets.",
            choices=("none", "time_mismatch"),
        ),
    ),
    sources=(
        Source(
            citation=_RESULTS,
            locator="surface_balance: the depth map stored at the end gives the water "
            "left on the surface; one taken earlier does not",
        ),
        _README_71,
    ),
    constants=(
        Constant(
            name="time_tolerance",
            value=1.0,
            unit="s",
            symbol="o_{max}",
            source=Source(
                citation=_RESULTS,
                locator="surface_balance: 1 s; " + _PROVISIONAL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="times",
                inputs={"map_time_s": 1, "end_time_s": 1},
                outputs={"time_offset_s": 1},
                tolerance=Tolerance(
                    abs=0.0,
                    reason="a power of two scales a difference exactly; the flag "
                    "compares it with o_max in seconds, which the generic check, "
                    "comparing no choice, leaves out",
                ),
            ),
        ),
        limits=(
            Limit(
                name="at_the_limit",
                text="a map exactly o_max from the end raises no flag, the next float "
                "beyond does",
                check=_time_limits,
            ),
        ),
    ),
    validation="none: a run that ends between two output times keeps its last map "
    "earlier; the threshold is the project's own",
    formula_version=1,
    status="unreferenced",
    conventions=(
        "checked only when the map gives the end of the run",
        "the distance must exceed o_max, not equal it",
    ),
    traps={
        "class_limit": "limit at_the_limit: a distance of exactly o_max and the next "
        "float beyond",
    },
)


def time_flag(map_time_s: float, end_time_s: float) -> TimeCheck:
    """Return the flag of a map whose last depth map is off the end, spec time_check.

    Parameters
    ----------
    map_time_s : float
        Time of the last depth map [s from the start].
    end_time_s : float
        End of the run [s from the start].

    Returns
    -------
    TimeCheck
        The distance, ``none`` or ``time_mismatch``, and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(TIME, map_time_s=map_time_s, end_time_s=end_time_s)
    offset = abs(x.real("map_time_s") - x.real("end_time_s"))
    flag = "time_mismatch" if offset > TIME.constant("time_tolerance") else "none"
    out = checked_outputs(TIME, {"time_offset_s": offset, "flag": flag})
    return TimeCheck(out.real("time_offset_s"), out.choice("flag"), notices)


# --- SWMM -----------------------------------------------------------------------------


def _continuity_limits(run: Callable[..., Values]) -> None:
    limit = CONTINUITY.constant("continuity_limit")
    for error, wanted in (
        (limit, "none"),
        (math.nextafter(limit, math.inf), "continuity_error"),
        (-limit, "none"),
        (math.nextafter(-limit, -math.inf), "continuity_error"),
    ):
        found = run(continuity_error_percent=error).choice("flag")
        assert found == wanted, f"an error of {error!r} %: {found}, not {wanted}"


CONTINUITY: Final = FormulaSpec(
    name="continuity_check",
    title="Notice of a SWMM run whose flow-routing continuity error is too large",
    function="hydraulik.flags.continuity_flag",
    family="classification",
    equation="continuity_error where |e| > e_max",
    latex=r"|e| > e_{max}",
    variables=(
        Variable(
            name="continuity_error_percent",
            symbol="e",
            unit="%",
            description="SWMM's own flow-routing continuity error.",
            physical=Range(
                test_low=-1000.0,
                test_high=1000.0,
                test_reason="ten times all the water of the run",
            ),
            applicability="unstated",
            typical=Range(
                low=-3.0,
                high=12.0,
                source=Source(
                    citation="Hydraulik's live corpus of model couple on SFINCS v2.4.1 "
                    "(tests/reference_live/model/couple.json) and ADR-0005",
                    locator="-0.48 to 11.3 % in the live runs; -2.3 % with SLOT "
                    "(ADR-0005, Evidence)",
                    url=_ADR_0005_URL,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The notice the result gets.",
            choices=("none", "continuity_error"),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0005,
            locator="Consequences: a continuity error above 5 % is a notice",
            url=_ADR_0005_URL,
        ),
        _README_71,
    ),
    constants=(
        Constant(
            name="continuity_limit",
            value=5.0,
            unit="%",
            symbol="e_{max}",
            source=Source(
                citation=_ADR_0005,
                locator="Consequences: above 5 %; " + _PROVISIONAL,
                url=_ADR_0005_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="no_dimensional_input",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT),
            ),
        ),
        limits=(
            Limit(
                name="at_the_limit",
                text="an error of exactly e_max, either sign, gives no notice, the "
                "next "
                "float beyond does",
                check=_continuity_limits,
            ),
        ),
    ),
    validation="none: SWMM reports the error of its own routing; the threshold is the "
    "project's own",
    formula_version=1,
    status="unreferenced",
    conventions=(
        "the error of the flow routing, the last continuity error of SWMM's report",
        "the error must exceed e_max, either sign, not equal it",
    ),
    traps={
        "class_limit": "limit at_the_limit: errors of exactly e_max and -e_max and the "
        "next floats beyond",
    },
)


def continuity_flag(continuity_error_percent: float) -> Flag:
    """Return the notice of SWMM's continuity error, spec continuity_check.

    Parameters
    ----------
    continuity_error_percent : float
        SWMM's flow-routing continuity error [percent].

    Returns
    -------
    Flag
        ``none`` or ``continuity_error``, and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses the error.
    """
    x, notices = checked_inputs(
        CONTINUITY, continuity_error_percent=continuity_error_percent
    )
    error = x.real("continuity_error_percent")
    limit = CONTINUITY.constant("continuity_limit")
    flag = "continuity_error" if abs(error) > limit else "none"
    out = checked_outputs(CONTINUITY, {"flag": flag})
    return Flag(out.choice("flag"), notices)


SPECS: Final = (BALANCE, RAIN, TIME, CONTINUITY)
"""The Tier A formulas of this module, in the order of ``docs/FORMULAS.md``."""
