"""Oscillation, held maxima and sustained spills of coupled runs, and their balance.

The class limits and conventions of the diagnostics are the limits of their specs
(``tests/unit/test_formulas_unreferenced.py``); this file holds what a limit does not
say: the steady states of the window statistics, the held maximum of a long record,
the totals of the spills and the balance with its threshold.
"""

import numpy as np
import pytest

from hydraulik.coupling.balance import coupled_balance
from hydraulik.coupling.diagnostics import (
    numerical_spike,
    sustained_spill,
    window_statistics,
)
from hydraulik.exceptions import InvalidInputError
from hydraulik.flags import balance_flag


def test_window_statistics_of_a_steady_state_have_no_spread() -> None:
    t = np.arange(1, 601)
    stats = window_statistics(t, np.full(600, 0.034), end_s=600, length_s=300)

    assert stats.mean == pytest.approx(0.034)
    assert stats.std == 0.0
    assert stats.sign_flips == 0
    assert stats.drift == pytest.approx(0.0)


def test_window_statistics_see_a_limit_cycle() -> None:
    t = np.arange(1, 301)
    q = np.where(t % 2 == 0, 0.2, -0.2)

    stats = window_statistics(t, q, end_s=300, length_s=300)

    assert stats.sign_flips == 299
    assert stats.std == pytest.approx(0.2)


def test_window_statistics_refuse_an_empty_window() -> None:
    with pytest.raises(ValueError, match="no value"):
        window_statistics([1, 2], [1.0, 2.0], end_s=100, length_s=10)


def test_held_maximum_does_not_depend_on_the_length_of_the_record() -> None:
    # A percentile would: README 7.1 (one measured peak, p99 = 0.054, 0.039, 0.005).
    peak = np.zeros(600)
    peak[100:130] = 0.053
    short = numerical_spike(np.arange(600.0), peak)
    long = numerical_spike(np.arange(21600.0), np.concatenate([peak, np.zeros(21000)]))

    assert short.held_max_head_m == long.held_max_head_m == pytest.approx(0.053)
    assert short.flag == long.flag == "none"


def test_a_ragged_record_is_refused_with_the_reason() -> None:
    with pytest.raises(InvalidInputError) as caught:
        numerical_spike([0.0, 1.0], [1.0])

    assert caught.value.details["reason"] == "precondition_failed"
    assert caught.value.details["constraint"] == "one_time_per_value"


def test_the_totals_of_the_spills_count_every_interval() -> None:
    t = list(range(1, 21))

    real = sustained_spill(t, [0.0] * 5 + [2.0] * 12 + [0.0] * 3)
    false = sustained_spill(t, [0.0] * 5 + [0.05] * 2 + [0.0] * 13)

    assert real.sustained and real.longest_s == 12.0
    assert not false.sustained and false.longest_s == 2.0
    assert false.total_m3 == pytest.approx(0.1)
    assert false.sustained_m3 == 0.0


def test_balance_closes_when_every_volume_is_booked() -> None:
    balance = coupled_balance(
        rain_m3=100.0,
        inflow_m3=0.0,
        surface_m3=60.0,
        network_m3=10.0,
        outfall_net_m3=30.0,
        exchanged_m3=40.0,
    )

    assert balance.total_error_m3 == 0.0
    assert balance.surface_side_error_m3 == 0.0
    assert balance.network_side_error_m3 == 0.0
    assert balance_flag(balance.total_error_percent, "no").flag == "none"


def test_balance_separates_the_surface_error_from_the_network_error() -> None:
    balance = coupled_balance(
        rain_m3=100.0,
        inflow_m3=0.0,
        surface_m3=59.9,
        network_m3=10.0,
        outfall_net_m3=27.0,
        exchanged_m3=40.0,
        sink_m3=0.0,
    )

    assert balance.surface_side_error_m3 == pytest.approx(0.1)
    assert balance.network_side_error_m3 == pytest.approx(3.0)
    assert balance.total_error_m3 == pytest.approx(3.1)
    flagged = balance_flag(balance.total_error_percent, "no")
    assert flagged.flag == "balance_residual"


def test_balance_counts_backwater_and_pending_spill() -> None:
    balance = coupled_balance(
        rain_m3=100.0,
        inflow_m3=0.0,
        surface_m3=250.0,
        network_m3=5.0,
        outfall_net_m3=-160.0,
        exchanged_m3=-195.0,
        outfall_gross_inflow_m3=200.0,
        pending_m3=5.0,
    )

    assert balance.total_error_m3 == pytest.approx(0.0)
    assert balance.total_error_percent == 0.0


def test_one_head_of_a_step_longer_than_the_hold_is_a_spike() -> None:
    found = numerical_spike([15.0, 30.0, 45.0, 60.0], [30.0, 35.0, 30.0, 30.0])
    assert found.held_max_head_m == 30.0
    assert found.flag == "numerical_spike"
