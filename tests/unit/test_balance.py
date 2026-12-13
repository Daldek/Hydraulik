"""The coupled balance books infiltration, a network inflow and lost flooding."""

import pytest

from hydraulik.coupling.balance import coupled_balance
from hydraulik.flags import balance_flag


def test_every_term_closes_the_books_and_a_missing_one_shows_on_its_side() -> None:
    terms = {
        "rain_m3": 100.0,
        "inflow_m3": 0.0,
        "infiltration_m3": 10.0,
        "surface_m3": 50.0,  # 100 - 10 - 50 = 40 m3 went to the network
        "network_m3": 10.0,
        "outfall_net_m3": 20.0,
        "exchanged_m3": 40.0,
        "pending_m3": 4.0,  # spilled, not yet back on the street
        "lost_flooding_m3": 6.0,  # flooded out of nodes that have no cell
    }

    closed = coupled_balance(**terms)
    forgotten = coupled_balance(**{**terms, "lost_flooding_m3": 0.0})

    assert closed.total_error_m3 == pytest.approx(0.0)
    assert closed.surface_side_error_m3 == pytest.approx(0.0)
    assert closed.network_side_error_m3 == pytest.approx(0.0)
    assert balance_flag(closed.total_error_percent, "no").flag == "none"
    # the error is on the network side, SWMM's, and the surface side still closes
    assert forgotten.surface_side_error_m3 == pytest.approx(0.0)
    assert forgotten.network_side_error_m3 == pytest.approx(6.0)
    assert forgotten.total_error_percent == pytest.approx(6.0)
    assert balance_flag(forgotten.total_error_percent, "no").flag == "balance_residual"


def test_an_inflow_to_the_network_closes_the_books_of_a_dry_surface() -> None:
    terms = {
        "rain_m3": 0.0,
        "inflow_m3": 0.0,
        "network_inflow_m3": 100.0,  # a hydrograph given to a node
        "exchanged_m3": -30.0,  # the network gave 30 m3 to the street
        "surface_m3": 30.0,
        "network_m3": 10.0,
        "outfall_net_m3": 60.0,
    }

    closed = coupled_balance(**terms)
    short = coupled_balance(**{**terms, "outfall_net_m3": 58.0})

    assert closed.total_error_m3 == pytest.approx(0.0)
    assert closed.surface_side_error_m3 == pytest.approx(0.0)
    assert closed.network_side_error_m3 == pytest.approx(0.0)
    # the percentage is that of the water that entered, here only the hydrograph
    assert short.total_error_percent == pytest.approx(2.0)
    assert balance_flag(short.total_error_percent, "no").flag == "balance_residual"
    assert short.surface_side_error_m3 == pytest.approx(0.0)
    assert short.network_side_error_m3 == pytest.approx(2.0)


def test_a_small_term_beside_large_ones_stays_in_the_residuals() -> None:
    # 1e16 + 1 - 1e16 summed from the left in float64 loses the 1 m3 (CMP-3.6)
    balance = coupled_balance(
        rain_m3=1e16,
        inflow_m3=1.0,
        surface_m3=1e16,
        network_m3=0.0,
        outfall_net_m3=0.0,
        exchanged_m3=0.0,
    )

    assert balance.total_error_m3 == 1.0
    assert balance.surface_side_error_m3 == 1.0
