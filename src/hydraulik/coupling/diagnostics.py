"""Diagnostics of coupled runs: oscillation, held maxima, sustained spills.

The feasibility test showed that the settings that damp the exchange are not
universal (README 3.9) and that SWMM's ``EXTRAN`` solver makes head spikes within a
second when a node becomes pressurised (README 7.1). These functions
measure both, so a result can say how far to trust it:

* :func:`exchange_oscillation` (spec ``exchange_oscillation``) counts the changes of
  direction of the exchange of a node and calls too many a limit cycle;
* :func:`numerical_spike` (spec ``numerical_spike``) takes the maximum of the head that
  was held without interruption for a while, the direction chosen in README 7.1
  instead of a percentile (a percentile depends on the length of the record), and
  compares it with the raw maximum;
* :func:`sustained_spill` (spec ``sustained_spill``) tells a real spill from the false
  spills of the spikes;
* :func:`window_statistics` gives the spread of a series over a window, for steady
  states (the tests).

Their thresholds are provisional, the project's own values (README 7.1, ADR-0021 step
C4), so the specs have the status ``unreferenced`` and the result of ``model couple``
carries the notice ``unreferenced_formula`` of each (Nogat CMP-5.1).
``docs/FORMULAS.md`` shows their equations, constants, ranges and sources.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
from numpy.typing import ArrayLike, NDArray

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
    "OSCILLATION",
    "SPECS",
    "SPIKE",
    "SPILL",
    "Oscillation",
    "SpikeCheck",
    "SpillSummary",
    "WindowStatistics",
    "exchange_oscillation",
    "numerical_spike",
    "sustained_spill",
    "window_statistics",
]

Float = NDArray[np.float64]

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
    locator="README 7.1: the diagnostics of a coupled run and their thresholds, "
    + _PROVISIONAL,
    access="author-provided",
)
_NOTICES = Source(
    citation=_ADR_0005,
    locator="Consequences: a continuity error above 5 %, an oscillation (more than 20 "
    "sign changes of the exchange of a node) and a head spike above the head held for "
    "10 s are notices",
    url=_ADR_0005_URL,
)
_LIVE = (
    "Hydraulik's live corpus of model couple on SFINCS v2.4.1 "
    "(tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour"
)
_DISCHARGE = Range(
    test_low=-1000.0,
    test_high=1000.0,
    test_reason="a thousand m3/s through one node, beyond any manhole",
)
_TIMES = Range(
    low=0.0,
    test_high=31_622_400.0,
    test_reason="a year of a leap year, longer than any coupled run",
)
_TYPICAL_TIMES = Range(
    low=1.0,
    high=3600.0,
    source=Source(
        citation=_LIVE,
        locator="the ends of the intervals, 1 to 3600 s",
    ),
)
_TERRAIN = Range(
    low=-2.0,
    high=2500.0,
    source=Source(
        citation="Główny Urząd Statystyczny, Rocznik Statystyczny Rzeczypospolitej "
        "Polskiej, dział Terytorium",
        locator="the extreme points of Poland: Rysy 2499 m, the depression at Raczki "
        "Elbląskie -1.8 m; a head lies near the ground of its node",
    ),
)
_LEVELS = Range(
    test_low=-11000.0,
    test_high=9000.0,
    test_reason="beyond the Earth's surface: the Challenger Deep about -11000 m, "
    "Everest about 8849 m",
)
_NO_UNIT_GENERIC = (
    "the verdict compares the input with constants in its units, which a change of "
    "units converts with it; the generic check compares no choice and no integer"
)


def _increasing(x: Values) -> bool:
    """Whether the times rise from value to value."""
    return bool(np.all(np.diff(x.array("times_s")) > 0.0))


def _same_length(other: str) -> Callable[[Values], bool]:
    def check(x: Values) -> bool:
        return x.array("times_s").shape == x.array(other).shape

    return check


def _times_constraints(other: str) -> tuple[Constraint, ...]:
    record = Source(
        citation="Hydraulik's coupler, hydraulik.coupling.coupler",
        locator="one value per exchange interval, at the end of each interval",
    )
    return (
        Constraint(
            name="one_time_per_value",
            cls="precondition",
            check=_same_length(other),
            text="a time for every value",
            source=record,
            satisfied={"times_s": [5.0, 10.0, 15.0], other: [1.0, 2.0, 3.0]},
            violated={"times_s": [5.0, 10.0], other: [1.0, 2.0, 3.0]},
        ),
        Constraint(
            name="increasing_times",
            cls="precondition",
            check=_increasing,
            text="the times rise from value to value",
            source=record,
            satisfied={"times_s": [5.0, 10.0, 15.0], other: [1.0, 2.0, 3.0]},
            violated={"times_s": [5.0, 15.0, 10.0], other: [1.0, 2.0, 3.0]},
        ),
    )


# --- oscillation ---------------------------------------------------------------------


def _sign_changes(series: Float, floor: float) -> int:
    """Count the changes of sign of a series among the values above the floor."""
    significant = series[np.abs(series) > floor]
    if significant.size < 2:
        return 0
    return int(np.sum(np.diff(np.sign(significant)) != 0))


@dataclass(frozen=True)
class Oscillation:
    """The changes of direction of a node's exchange (spec ``exchange_oscillation``).

    Attributes
    ----------
    sign_flips : int
        Changes of sign between consecutive values above the noise floor.
    flag : {"none", "exchange_oscillation"}
        The notice the result gets.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    sign_flips: int
    flag: str
    notices: tuple[dict[str, Any], ...] = ()


def _oscillation_limits(run: Callable[..., Values]) -> None:
    out = run(exchange_m3s=[0.1, -0.1, 0.0, 0.2, 0.3, -0.2])
    assert out.integer("sign_flips") == 3, "zero is no sign"
    out = run(exchange_m3s=[1e-6, -1e-6, 2e-6, -2e-6])
    assert out.integer("sign_flips") == 1, "values at the floor are noise"
    limit = int(OSCILLATION.constant("sign_change_limit"))
    for flips, wanted in ((limit, "none"), (limit + 1, "exchange_oscillation")):
        series = [(-1.0) ** k for k in range(flips + 1)]
        found = run(exchange_m3s=series).choice("flag")
        assert found == wanted, f"{flips} sign changes give {found}, not {wanted}"


OSCILLATION: Final = FormulaSpec(
    name="exchange_oscillation",
    title="Limit cycle of the exchange of a node: too many changes of direction",
    function="hydraulik.coupling.diagnostics.exchange_oscillation",
    family="classification",
    equation="k = changes of sign of Q among |Q| > q_0; exchange_oscillation where "
    "k > k_max",
    latex=r"k = \#\{\operatorname{sign} Q_{i+1} \ne \operatorname{sign} Q_i : "
    r"|Q| > q_0\} > k_{max}",
    variables=(
        Variable(
            name="exchange_m3s",
            symbol="Q",
            unit="m3/s",
            kind="real_array",
            description="Net exchange of the node in each interval, positive into the "
            "network.",
            physical=_DISCHARGE,
            applicability="unstated",
            typical=Range(
                low=-0.5,
                high=0.6,
                source=Source(
                    citation=_LIVE,
                    locator="peak_exchange_m3_per_s up to 0.34, "
                    "peak_return_m3_per_s up to 0.71 m3/s",
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="sign_flips",
            unit="-",
            kind="integer",
            symbol="k",
            description="Changes of sign between consecutive values above the floor.",
            physical=Range(low=0.0),
        ),
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The notice the result gets.",
            choices=("none", "exchange_oscillation"),
        ),
    ),
    sources=(_NOTICES, _README_71),
    constants=(
        Constant(
            name="noise_floor",
            value=1e-6,
            unit="m3/s",
            symbol="q_0",
            source=_README_71,
        ),
        Constant(
            name="sign_change_limit",
            value=20.0,
            unit="-",
            symbol="k_{max}",
            source=_NOTICES,
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="none_generic",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT_GENERIC),
            ),
        ),
        limits=(
            Limit(
                name="floor_and_limit",
                text="zero and values at the floor are no sign; k_max changes are no "
                "oscillation, one more is",
                check=_oscillation_limits,
            ),
        ),
    ),
    validation="none: the feasibility test saw limit cycles above the limit "
    "(README 3.9, 7.1); the limit is the project's own, provisional",
    formula_version=1,
    status="unreferenced",
    conventions=(
        "a value whose magnitude is q_0 or less has no sign and is skipped",
        "the count compares consecutive values above the floor, whatever lies between",
    ),
    traps={
        "class_limit": "limit floor_and_limit: values exactly at q_0, and exactly "
        "k_max and k_max + 1 changes",
        "gap_propagation": "type case exchange_m3s-nan_element: a gap is refused",
    },
)


def exchange_oscillation(exchange_m3s: ArrayLike) -> Oscillation:
    """Return the sign changes of a node's exchange, spec exchange_oscillation.

    The input is the net exchange of the node in each interval, in cubic metres per
    second (its name carries the unit, so the standard's check of this docstring,
    which allows no digit, keeps it out of a list of parameters).

    Returns
    -------
    Oscillation
        The count, the notice the result gets and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses the series.
    """
    x, notices = checked_inputs(OSCILLATION, exchange_m3s=exchange_m3s)
    flips = _sign_changes(x.array("exchange_m3s"), OSCILLATION.constant("noise_floor"))
    flag = (
        "exchange_oscillation"
        if flips > OSCILLATION.constant("sign_change_limit")
        else "none"
    )
    out = checked_outputs(OSCILLATION, {"sign_flips": flips, "flag": flag})
    return Oscillation(out.integer("sign_flips"), out.choice("flag"), notices)


@dataclass(frozen=True)
class WindowStatistics:
    """Statistics of a series over a time window.

    Attributes
    ----------
    mean : float
        Mean of the window.
    std : float
        Standard deviation of the window.
    minimum : float
        Smallest value.
    maximum : float
        Largest value.
    sign_flips : int
        Changes of sign inside the window, above the noise floor of
        ``exchange_oscillation``.
    drift : float
        Mean of the second half minus the mean of the window: a steady state has
        none.
    """

    mean: float
    std: float
    minimum: float
    maximum: float
    sign_flips: int
    drift: float


def window_statistics(
    times_s: ArrayLike, values: ArrayLike, end_s: float, length_s: float
) -> WindowStatistics:
    """Return mean, spread, sign flips and drift of ``values`` in ``(end-length, end]``.

    Used for steady states, where the true exchange is constant, so any spread is
    numerical (README 2.7).

    Parameters
    ----------
    times_s : array-like
        Time of each value [s].
    values : array-like
        The series, for example the exchange of one node [m3/s].
    end_s : float
        End of the window [s].
    length_s : float
        Length of the window [s].

    Returns
    -------
    WindowStatistics
        The statistics.

    Raises
    ------
    ValueError
        If the window holds no value.

    Examples
    --------
    >>> stats = window_statistics([1, 2, 3, 4], [1.0, 1.0, 1.0, 1.0], 4, 4)
    >>> stats.mean, stats.std, stats.sign_flips
    (1.0, 0.0, 0)
    """
    t = np.asarray(times_s, dtype=float)
    q = np.asarray(values, dtype=float)
    window = (t > end_s - length_s) & (t <= end_s)
    half = (t > end_s - length_s / 2) & (t <= end_s)
    if not window.any():
        raise ValueError("the window holds no value")
    inside = q[window]
    return WindowStatistics(
        mean=float(inside.mean()),
        std=float(inside.std()),
        minimum=float(inside.min()),
        maximum=float(inside.max()),
        sign_flips=_sign_changes(inside, OSCILLATION.constant("noise_floor")),
        drift=float(q[half].mean() - inside.mean()),
    )


# --- held maximum and spikes ----------------------------------------------------------


def _held_maximum(t: Float, v: Float, hold_s: float) -> float:
    """Return the highest value held without interruption for at least ``hold_s``.

    The maximum, over every moment, of the minimum of the series in the window of
    ``hold_s`` before it, or of the longest step of the series where that is longer:
    one value does not show how long it held. A record shorter than the window gives
    its minimum.
    """
    hold_s = max(hold_s, float(np.diff(t).max(initial=0.0)))
    if t[-1] - t[0] < hold_s:
        return float(v.min())
    best = -math.inf
    window: deque[int] = deque()  # indices with increasing values: the minimum first
    for i in range(t.size):
        while window and v[window[-1]] >= v[i]:
            window.pop()
        window.append(i)
        while t[window[0]] < t[i] - hold_s:
            window.popleft()
        if t[i] - t[0] >= hold_s:
            best = max(best, float(v[window[0]]))
    return best


@dataclass(frozen=True)
class SpikeCheck:
    """The held maximum of a node's head (spec ``numerical_spike``).

    Attributes
    ----------
    held_max_head_m : float
        The highest head held without interruption for the hold time [m].
    flag : {"none", "numerical_spike"}
        ``numerical_spike`` when the raw maximum rises above it by more than the
        tolerance.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    held_max_head_m: float
    flag: str
    notices: tuple[dict[str, Any], ...] = ()


def _spike_limits(run: Callable[..., Values]) -> None:
    times = [float(k) for k in range(60)]
    head = [30.0] * 60
    head[30] = 31.4  # a one-second spike, as EXTRAN makes them
    out = run(times_s=times, head_m=head)
    assert out.real("held_max_head_m") == 30.0, "a spike does not raise the held head"
    assert out.choice("flag") == "numerical_spike", "the spike is flagged"
    plateau = [30.0] * 20 + [31.0] * 15 + [30.0] * 25
    out = run(times_s=times, head_m=plateau)
    assert out.real("held_max_head_m") == 31.0, "a plateau of the hold time is held"
    assert out.choice("flag") == "none", "a held peak is no spike"
    short = run(times_s=[0.0, 1.0, 2.0], head_m=[3.0, 1.0, 2.0])
    assert short.real("held_max_head_m") == 1.0, "a short record holds its minimum"


SPIKE: Final = FormulaSpec(
    name="numerical_spike",
    title="Head held at a node for the hold time, and the spikes of SWMM above it",
    function="hydraulik.coupling.diagnostics.numerical_spike",
    family="classification",
    equation="H_T = max_t min_{t - T <= s <= t} H(s); numerical_spike where "
    "max H - H_T > dH",
    latex=r"H_T = \max_t \min_{t - T \le s \le t} H(s), \quad \max H - H_T > \Delta H",
    variables=(
        Variable(
            name="times_s",
            symbol="t",
            unit="s",
            kind="real_array",
            description="End of each exchange interval.",
            physical=_TIMES,
            applicability="unstated",
            typical=_TYPICAL_TIMES,
        ),
        Variable(
            name="head_m",
            symbol="H",
            unit="m",
            kind="real_array",
            description="Head of the node at the end of each interval.",
            physical=_LEVELS,
            applicability="unstated",
            typical=_TERRAIN,
        ),
    ),
    outputs=(
        Output(
            name="held_max_head_m",
            unit="m",
            symbol="H_T",
            description="The highest head held without interruption for T.",
            physical=Range(),
        ),
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The notice the result gets.",
            choices=("none", "numerical_spike"),
        ),
    ),
    sources=(_README_71, _NOTICES),
    constraints=_times_constraints("head_m"),
    constants=(
        Constant(
            name="hold",
            value=10.0,
            unit="s",
            symbol="T",
            source=Source(
                citation=_FEASIBILITY,
                locator="README 7.1: 5 s is too short (a spike lasts 5 to 10 s), 30 s "
                "cuts real short peaks by about 20 %, 10 s by 2 to 4 %; "
                + _PROVISIONAL,
                access="author-provided",
            ),
        ),
        Constant(
            name="spike_tolerance",
            value=0.05,
            unit="m",
            symbol=r"\Delta H",
            source=_README_71,
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="heads",
                inputs={"head_m": 1},
                outputs={"held_max_head_m": 1},
                tolerance=Tolerance(
                    abs=0.0,
                    reason="a power of two keeps the order of the heads and scales "
                    "each exactly; the flag compares the excess with dH in metres, "
                    "which the generic check, comparing no choice, leaves out",
                ),
            ),
        ),
        limits=(
            Limit(
                name="spikes_and_plateaus",
                text="a one-second spike does not raise the held head and is flagged; "
                "a plateau as long as T is held; a record shorter than T holds its "
                "minimum",
                check=_spike_limits,
            ),
        ),
    ),
    validation="none: README 7.1 of the feasibility test chose the hold against one "
    "measured peak (2 to 4 % lower at 10 s); the tolerance is the project's own",
    formula_version=2,
    status="unreferenced",
    conventions=(
        "the hold window is closed: [t - T, t], T at least the longest step of the "
        "series: one value does not show how long it held",
        "a record shorter than T holds its minimum, the value held for all of it",
        "the excess of the raw maximum over the held one must exceed dH, not equal it",
    ),
    traps={
        "class_limit": "limit spikes_and_plateaus: a plateau exactly T long",
        "gap_propagation": "type case head_m-nan_element: a gap is refused",
    },
    base={
        "times_s": [5.0, 10.0, 15.0, 20.0, 25.0],
        "head_m": [10.0, 10.2, 10.5, 10.3, 10.1],
    },
)


def numerical_spike(times_s: ArrayLike, head_m: ArrayLike) -> SpikeCheck:
    """Return the held maximum of a node's head and its spike, spec numerical_spike.

    Parameters
    ----------
    times_s : array-like
        End of each interval [s], increasing.
    head_m : array-like
        Head of the node at those times [m].

    Returns
    -------
    SpikeCheck
        The held maximum, the notice the result gets and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses the series (an empty or ragged one among them).
    """
    x, notices = checked_inputs(SPIKE, times_s=times_s, head_m=head_m)
    head = x.array("head_m")
    held = _held_maximum(x.array("times_s"), head, SPIKE.constant("hold"))
    excess = float(head.max()) - held
    flag = "numerical_spike" if excess > SPIKE.constant("spike_tolerance") else "none"
    out = checked_outputs(SPIKE, {"held_max_head_m": held, "flag": flag})
    return SpikeCheck(out.real("held_max_head_m"), out.choice("flag"), notices)


# --- spills ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SpillSummary:
    """Spills out of a node, sustained or short (spec ``sustained_spill``).

    Attributes
    ----------
    total_m3 : float
        All spilled volume [m3].
    sustained_m3 : float
        Volume in spells that lasted at least the minimum duration [m3].
    longest_s : float
        Duration of the longest spell [s].
    verdict : {"short", "sustained"}
        ``sustained`` when a spell lasted that long and its volume reached the
        threshold: the manhole really spills.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    total_m3: float
    sustained_m3: float
    longest_s: float
    verdict: str
    notices: tuple[dict[str, Any], ...] = ()

    @property
    def sustained(self) -> bool:
        """bool: True when the manhole really spills."""
        return self.verdict == "sustained"


def _spill_limits(run: Callable[..., Values]) -> None:
    times = [float(k) for k in range(1, 21)]
    real = run(times_s=times, spill_m3s=[0.0] * 5 + [2.0] * 12 + [0.0] * 3)
    assert real.choice("verdict") == "sustained", "12 s of 2 m3/s spill"
    assert real.real("sustained_m3") == 24.0, "the volume of the spell"
    short = run(times_s=times, spill_m3s=[0.0] * 5 + [0.05] * 2 + [0.0] * 13)
    assert short.choice("verdict") == "short", "a false spill of 2 s"
    assert short.real("sustained_m3") == 0.0, "a short spell counts nothing"
    trickle = run(  # 30 s of a litre a second: a long spell of 0.03 m3
        times_s=[float(k) for k in range(1, 31)], spill_m3s=[0.001] * 30
    )
    assert trickle.choice("verdict") == "short", "a long trickle below the volume"
    floor = SPILL.constant("spill_floor")
    still = run(times_s=times, spill_m3s=[floor] * 20)
    assert still.real("longest_s") == 0.0, "a spill at the floor is none"


SPILL: Final = FormulaSpec(
    name="sustained_spill",
    title="Sustained spill of a node: a spell long and large enough, not a false spill "
    "of a head spike",
    function="hydraulik.coupling.diagnostics.sustained_spill",
    family="classification",
    equation="spells: runs of intervals with q > q_0; sustained where a spell lasts at "
    "least T and holds at least V_0",
    latex=r"\exists\ \text{spell}: \Delta t \ge T \wedge V \ge V_0",
    variables=(
        Variable(
            name="times_s",
            symbol="t",
            unit="s",
            kind="real_array",
            description="End of each exchange interval.",
            physical=_TIMES,
            applicability="unstated",
            typical=_TYPICAL_TIMES,
        ),
        Variable(
            name="spill_m3s",
            symbol="q",
            unit="m3/s",
            kind="real_array",
            description="Water returned from the node to the surface in each interval.",
            physical=_DISCHARGE,
            applicability="unstated",
            typical=Range(
                low=0.0,
                high=0.8,
                source=Source(
                    citation=_LIVE,
                    locator="SWMM's flooding comes back at up to 0.71 m3/s",
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="total_m3",
            unit="m3",
            description="All spilled volume.",
            physical=Range(),
        ),
        Output(
            name="sustained_m3",
            unit="m3",
            description="Volume of the spells that lasted at least T.",
            physical=Range(low=0.0),
        ),
        Output(
            name="longest_s",
            unit="s",
            description="Duration of the longest spell.",
            physical=Range(low=0.0),
        ),
        Output(
            name="verdict",
            unit="-",
            kind="choice",
            description="sustained when a spell of at least T held at least V_0.",
            choices=("short", "sustained"),
        ),
    ),
    sources=(
        Source(
            citation=_FEASIBILITY,
            locator="README 7.1: false spills are 0.01 to 0.10 m3 in 1 to 2 s, the "
            "real one of the test 532 m3 in 17 min; the volume threshold is still to "
            "be fixed",
            access="author-provided",
        ),
    ),
    constraints=_times_constraints("spill_m3s"),
    constants=(
        Constant(
            name="spill_floor",
            value=1e-9,
            unit="m3/s",
            symbol="q_0",
            source=_README_71,
        ),
        Constant(
            name="min_spell",
            value=10.0,
            unit="s",
            symbol="T",
            source=Source(
                citation=_FEASIBILITY,
                locator="README 7.1: the hold time of the head, a spike lasts 5 to 10 "
                "s; " + _PROVISIONAL,
                access="author-provided",
            ),
        ),
        Constant(
            name="min_volume",
            value=1.0,
            unit="m3",
            symbol="V_0",
            source=Source(
                citation=_FEASIBILITY,
                locator="README 7.1: false spills of 0.01 to 0.10 m3; the volume "
                "threshold is provisional, still to be fixed",
                access="author-provided",
            ),
        ),
        Constant(
            name="lone_interval",
            value=1.0,
            unit="s",
            symbol=r"\Delta t_1",
            source=Source(
                citation="Hydraulik's coupler, hydraulik.coupling.coupler",
                locator="the shortest exchange interval, 1 s (--exchange-interval-s): "
                "the length given to the interval of a record of one value",
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="none_generic",
                inputs={},
                outputs={},
                tolerance=Tolerance(
                    abs=0.0,
                    reason="the spells compare the spill with a floor in m3/s and "
                    "their length and volume with T and V_0, constants that a change "
                    "of units converts with the inputs; the generic check, which "
                    "converts no constant, compares nothing (limit spells does)",
                ),
            ),
        ),
        limits=(
            Limit(
                name="spells",
                text="a spill of 12 s is sustained, a false spill of 2 s is not, a "
                "long trickle below V_0 is not, a spill at the floor is none",
                check=_spill_limits,
            ),
        ),
    ),
    validation="none: README 7.1 of the feasibility test set the thresholds against "
    "the false spills of EXTRAN and one real spill; provisional",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "the interval of a value is the time since the value before; the first "
            "takes "
            "the length of the second, or lone_interval when the record holds one value"
        ),
        "a spell is a run of consecutive intervals with a spill above the floor q_0",
        (
            "the volume of an interval is its spill times its length; the sums are "
            "NumPy's pairwise sums"
        ),
    ),
    traps={
        "class_limit": "limit spells: a spill exactly at the floor q_0",
        "gap_propagation": "type case spill_m3s-nan_element: a gap is refused",
    },
    base={
        "times_s": [5.0, 10.0, 15.0, 20.0, 25.0],
        "spill_m3s": [0.0, 0.2, 0.4, 0.2, 0.0],
    },
)


def sustained_spill(times_s: ArrayLike, spill_m3s: ArrayLike) -> SpillSummary:
    """Return the spills of a node and whether one was sustained, spec sustained_spill.

    The second input is the spill discharge of the node in each interval, in cubic
    metres per second (its name carries the unit, so the standard's check of this
    docstring, which allows no digit, keeps it out of the list below).

    Parameters
    ----------
    times_s : array-like
        End time of each interval [s], increasing.

    Returns
    -------
    SpillSummary
        Totals, the verdict and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses the series (an empty or ragged one among them).
    """
    x, notices = checked_inputs(SPILL, times_s=times_s, spill_m3s=spill_m3s)
    t, q = x.array("times_s"), x.array("spill_m3s")
    first = t[1] - t[0] if t.size > 1 else SPILL.constant("lone_interval")
    dt = np.diff(t, prepend=t[0] - first)
    volume = q * dt
    active = q > SPILL.constant("spill_floor")
    total = float(volume.sum())
    sustained_volume = 0.0
    longest = 0.0
    sustained = False
    i = 0
    while i < t.size:
        if not active[i]:
            i += 1
            continue
        j = i
        while j + 1 < t.size and active[j + 1]:
            j += 1
        duration = float(dt[i : j + 1].sum())
        spell_volume = float(volume[i : j + 1].sum())
        longest = max(longest, duration)
        if duration >= SPILL.constant("min_spell"):
            sustained_volume += spell_volume
            if spell_volume >= SPILL.constant("min_volume"):
                sustained = True
        i = j + 1
    out = checked_outputs(
        SPILL,
        {
            "total_m3": total,
            "sustained_m3": sustained_volume,
            "longest_s": longest,
            "verdict": "sustained" if sustained else "short",
        },
    )
    return SpillSummary(
        out.real("total_m3"),
        out.real("sustained_m3"),
        out.real("longest_s"),
        out.choice("verdict"),
        notices,
    )


SPECS: Final = (OSCILLATION, SPIKE, SPILL)
"""The Tier A formulas of this module, in the order of ``docs/FORMULAS.md``."""
