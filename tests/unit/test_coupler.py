"""The coupling loop on fakes: mass, the cap on a cell's water, both modes, refusals."""

from collections.abc import Iterable
from fractions import Fraction

import pytest

from hydraulik.coupling import scheme
from hydraulik.coupling.balance import CoupledBalance, coupled_balance
from hydraulik.coupling.coupler import (
    CouplerResult,
    CouplerSettings,
    ExchangeNode,
    Inlet,
    NodeResult,
    couple,
)
from hydraulik.coupling.scheme import IntervalVolumes
from hydraulik.data.tables import Hydrograph
from hydraulik.exceptions import EngineError, InvalidInputError

from ..coupling_fakes import FakeNetwork, FakeSurface

J1 = ExchangeNode("J1", 5.0, 5.0)


def balance_of(
    result: CouplerResult, surface: FakeSurface, initial_m3: float = 0.5
) -> CoupledBalance:
    """Book the run; the tanks held ``initial_m3`` before it, which is not rain."""
    return coupled_balance(
        rain_m3=surface.rain_m3,
        inflow_m3=0.0,
        network_inflow_m3=result.network_inflow_m3,
        surface_m3=result.surface_final_m3,
        network_m3=result.network_final_m3 - initial_m3,
        outfall_net_m3=result.outfall_net_m3,
        exchanged_m3=result.exchanged_m3,
        pending_m3=result.pending_m3,
    )


def test_the_interface_adds_no_mass_error_even_when_the_surface_overshoots() -> None:
    surface = FakeSurface([10.0, 10.0], rain_mm_h=600.0, end_s=300.0, step_s=3.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=300.0)

    result = couple(surface, network, [J1], CouplerSettings(interval_s=5))

    balance = balance_of(result, surface)
    node = result.nodes[0]
    assert result.intervals == 60
    assert 0.0 < max(result.overshoot_s) < 3.0  # SFINCS goes beyond its target
    assert abs(balance.total_error_m3) < 1e-6
    assert abs(balance.surface_side_error_m3) < 1e-6
    assert abs(balance.network_side_error_m3) < 1e-6
    assert surface.created_m3 == 0.0
    assert result.exchanged_m3 > 0.0 and node.capped_steps == 0


def test_water_that_swmm_floods_comes_back_to_the_cell_and_is_booked() -> None:
    surface = FakeSurface([10.0], rain_mm_h=600.0, end_s=300.0, step_s=3.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=300.0)

    result = couple(surface, network, [J1], CouplerSettings(interval_s=5))

    node = result.nodes[0]
    assert node.flooded_m3 > 0.0 and node.returned_m3 > 0.0
    assert node.returned_m3 + node.pending_m3 == pytest.approx(node.flooded_m3)
    assert abs(node.pending_m3) < 0.5  # about one interval of flooding
    assert max(node.spill_m3s) > 0.0
    assert abs(balance_of(result, surface).total_error_m3) < 1e-6


def test_a_node_never_takes_more_than_the_water_that_stands_in_its_cell() -> None:
    surface = FakeSurface([10.0], cell_m=1.0, depth_m=0.2, end_s=20.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=20.0)
    node_in_cell = ExchangeNode("J1", 0.5, 0.5)  # the cells are 1 m wide

    result = couple(surface, network, [node_in_cell], CouplerSettings(interval_s=5))

    node = result.nodes[0]
    assert node.capped_steps >= 1
    assert node.exchange_m3s[0] <= 0.2 / 6.0 + 1e-12  # depth * area / (dt_c + dtmax)
    assert surface.created_m3 == 0.0  # SFINCS would have created water
    assert result.exchanged_m3 <= 0.2 + 1e-9


def test_nodes_that_share_a_cell_share_what_the_cell_holds() -> None:
    surface = FakeSurface([10.0], cell_m=1.0, depth_m=0.2, end_s=20.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0, "J2": 10.0}, initial_m3=0.5, end_s=20.0)
    nodes = [ExchangeNode("J1", 0.4, 0.4), ExchangeNode("J2", 0.6, 0.6)]

    result = couple(surface, network, nodes, CouplerSettings(interval_s=5))

    first, second = result.nodes
    assert first.cell == second.cell
    assert surface.created_m3 == 0.0
    assert first.capped_steps >= 1 and second.capped_steps >= 1
    assert first.exchanged_m3 == pytest.approx(second.exchanged_m3)
    assert result.exchanged_m3 <= 0.2 + 1e-9


def test_the_coordinator_spills_a_full_node_through_the_exchange_law() -> None:
    surface = FakeSurface([10.0], end_s=60.0, step_s=1.0)
    network = FakeNetwork(
        {"J1": 10.0},
        tank_m2=20.0,
        initial_m3=60.0,
        capacity_m3s=0.0,
        flooding=False,
        end_s=60.0,
    )  # the head is 11 m, one metre above the street

    result = couple(
        surface,
        network,
        [J1],
        CouplerSettings(interval_s=5, mode="coordinator", relaxation=0.1),
    )

    node = result.nodes[0]
    assert result.exchanged_m3 < 0.0  # the network gave water to the surface
    assert min(node.exchange_m3s) < 0.0 and node.returned_m3 == 0.0
    assert result.surface_final_m3 > 0.0
    assert result.surface_final_m3 + result.network_final_m3 == pytest.approx(60.0)
    assert surface.created_m3 == 0.0


def test_a_rim_that_is_not_the_bed_of_the_cell_is_refused_before_any_step() -> None:
    surface = FakeSurface([10.0, 10.0], end_s=60.0)
    network = FakeNetwork({"J1": 10.5, "J2": 10.0}, initial_m3=0.5, end_s=60.0)
    nodes = [J1, ExchangeNode("J2", 15.0, 5.0)]

    with pytest.raises(InvalidInputError) as caught:
        couple(surface, network, nodes, CouplerSettings(interval_s=5))

    assert caught.value.details["reason"] == "rim_mismatch"
    assert caught.value.details["nodes"] == [
        {"node": "J1", "rim_m": 10.5, "bed_m": 10.0}
    ]
    assert surface.calls == [] and surface.time == 0.0
    couple(surface, network, nodes, CouplerSettings(interval_s=5, rim_tolerance_m=0.6))
    assert surface.calls  # the same pair runs once the tolerance allows it


def test_nodes_off_the_domain_exchange_nothing_and_without_any_the_run_is_refused() -> (
    None
):
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=30.0)
    surface = FakeSurface([10.0], end_s=30.0)
    nodes = [J1, ExchangeNode("J9", 500.0, 5.0)]

    result = couple(surface, network, nodes, CouplerSettings(interval_s=5))

    assert result.outside == ["J9"] and [n.name for n in result.nodes] == ["J1"]
    with pytest.raises(InvalidInputError) as caught:
        couple(
            FakeSurface([10.0], end_s=30.0),
            network,
            [ExchangeNode("J9", 500.0, 5.0)],
            CouplerSettings(interval_s=5),
        )
    assert caught.value.details["reason"] == "no_exchange_nodes"


def test_the_last_interval_is_shorter_when_the_run_is_not_a_multiple() -> None:
    surface = FakeSurface([10.0], rain_mm_h=600.0, end_s=12.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=12.0)

    result = couple(surface, network, [J1], CouplerSettings(interval_s=5))

    assert result.times_s == [5.0, 10.0, 12.0]
    assert network.time_s == 12.0
    assert abs(balance_of(result, surface).total_error_m3) < 1e-9


_SPEC_REFUSES = "outside_physical_range"


@pytest.mark.parametrize(
    ("settings", "stride", "reason", "subject"),
    [
        (CouplerSettings(interval_s=3), 2, "out_of_range", "exchange_interval_s"),
        (CouplerSettings(interval_s=0), 1, "out_of_range", "exchange_interval_s"),
        (CouplerSettings(interval_s=5, relaxation=0.0), 1, _SPEC_REFUSES, "weight"),
        (CouplerSettings(interval_s=5, relaxation=1.5), 1, _SPEC_REFUSES, "weight"),
        (
            CouplerSettings(interval_s=5, inlet=Inlet(weir_coefficient=-0.1)),
            1,
            _SPEC_REFUSES,
            "weir_coefficient",
        ),
        (
            CouplerSettings(interval_s=5, inlet=Inlet(area_m2=0.0)),
            1,
            _SPEC_REFUSES,
            "node_area_m2",
        ),
    ],
)
def test_settings_the_loop_cannot_honour_are_refused_before_any_step(
    settings: CouplerSettings, stride: int, reason: str, subject: str
) -> None:
    surface = FakeSurface([10.0])
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, stride_s=stride)

    with pytest.raises(InvalidInputError) as caught:
        couple(surface, network, [J1], settings)

    details = caught.value.details
    assert details["reason"] == reason
    assert subject in (details.get("option"), details.get("variable"))
    assert surface.calls == [] and network.time_s == 0.0


def test_a_network_that_ends_before_the_surface_is_an_error() -> None:
    surface = FakeSurface([10.0], end_s=12.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=8.0)

    with pytest.raises(EngineError) as caught:
        couple(surface, network, [J1], CouplerSettings(interval_s=5))

    assert caught.value.details["reason"] == "swmm_time"


def test_an_inflow_at_an_exchange_node_is_added_to_what_the_surface_gives() -> None:
    surface = FakeSurface([10.0, 10.0], rain_mm_h=600.0, end_s=300.0, step_s=3.0)
    network = FakeNetwork({"J1": 10.0}, tank_m2=50.0, initial_m3=0.5, end_s=300.0)
    steady = Hydrograph((0.0, 300.0), (0.01, 0.01))  # 3 m3 over the run

    result = couple(
        surface, network, [J1], CouplerSettings(interval_s=5), {"J1": steady}
    )

    balance = balance_of(result, surface)
    assert result.network_inflow_m3 == pytest.approx(3.0)
    assert result.inflows_m3 == {"J1": pytest.approx(3.0)}
    assert result.exchanged_m3 > 0.1  # the node took water from the street as well
    assert network.inflow["J1"] > 0.01  # and the call carried both of them
    assert abs(balance.network_side_error_m3) < 1e-6  # neither replaced the other
    assert abs(balance.total_error_m3) < 1e-6


def test_an_inflow_at_a_node_without_a_cell_enters_the_network_all_the_same() -> None:
    surface = FakeSurface([10.0], end_s=60.0, step_s=1.0)
    network = FakeNetwork(
        {"J1": 10.0, "J2": 10.0}, tank_m2=50.0, initial_m3=2.0, end_s=60.0
    )
    pulse = Hydrograph((0.0, 30.0, 60.0), (0.0, 0.1, 0.0))  # 3 m3

    result = couple(
        surface, network, [J1], CouplerSettings(interval_s=5), {"J2": pulse}
    )

    assert [n.name for n in result.nodes] == ["J1"]  # J2 exchanges nothing
    assert result.inflows_m3 == {"J2": pytest.approx(3.0)}
    assert network.volume["J2"] > 2.0 + 1.0  # the pulse is stored in the tank of J2
    assert abs(balance_of(result, surface, initial_m3=4.0).total_error_m3) < 1e-6


def test_an_inflow_is_given_at_the_middle_of_each_interval_the_last_one_shorter() -> (
    None
):
    surface = FakeSurface([10.0], end_s=12.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0}, tank_m2=100.0, initial_m3=2.0, end_s=12.0)
    ramp = Hydrograph((0.0, 100.0), (0.0, 1.0))  # t / 100 m3/s

    result = couple(surface, network, [J1], CouplerSettings(interval_s=5), {"J1": ramp})

    assert result.times_s == [5.0, 10.0, 12.0]
    # 2.5 s, 7.5 s and 11 s: a line is integrated exactly, 12 s of it is 12**2 / 200
    assert result.network_inflow_m3 == pytest.approx(0.72)
    assert network.inflow["J1"] == pytest.approx(0.11)  # the rate of the last interval


def test_an_inflow_at_a_node_the_network_does_not_have_is_refused_before_any_step() -> (
    None
):
    surface = FakeSurface([10.0], end_s=60.0)
    network = FakeNetwork({"J1": 10.0}, initial_m3=0.5, end_s=60.0)
    settings = CouplerSettings(interval_s=5)

    with pytest.raises(InvalidInputError) as caught:
        couple(surface, network, [J1], settings, {"X": Hydrograph((0.0, 60.0), (1, 1))})

    assert caught.value.details["reason"] == "unknown_node"
    assert caught.value.details["value"] == "X"
    assert surface.calls == [] and network.time_s == 0.0


def _exact_sum(terms: Iterable[float]) -> float:
    """Return the correctly rounded sum of the terms, from exact rationals."""
    return float(sum((Fraction(term) for term in terms), Fraction(0)))


def test_the_totals_of_a_long_run_are_the_exact_sums_of_its_intervals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The trap many_small_terms of the spec coupling_interval (Nogat CMP-3.6): a
    # running total of 1000 terms of 0.1 m3 drifts to 99.9999999999986 m3.
    volumes: list[IntervalVolumes] = []
    interval_volumes = scheme.interval_volumes

    def spy(*args: float) -> IntervalVolumes:
        volumes.append(interval_volumes(*args))
        return volumes[-1]

    monkeypatch.setattr(scheme, "interval_volumes", spy)
    surface = FakeSurface([10.0], rain_mm_h=60.0, end_s=1000.0, step_s=1.0)
    network = FakeNetwork(
        {"J1": 10.0}, tank_m2=50.0, initial_m3=1.0, capacity_m3s=0.1, end_s=1000.0
    )
    steady = Hydrograph((0.0, 1000.0), (0.1, 0.1))

    result = couple(
        surface, network, [J1], CouplerSettings(interval_s=1), {"J1": steady}
    )

    node = result.nodes[0]
    assert len(volumes) == result.intervals == 1000
    assert result.inflows_m3["J1"] == _exact_sum([0.1 * 1.0] * 1000) == 100.0
    assert result.outfall_net_m3 == _exact_sum(
        [0.5 * (0.0 + 0.1)] + [0.5 * (0.1 + 0.1)] * 999
    )
    assert node.exchanged_m3 == _exact_sum(v.taken_m3 - v.returned_m3 for v in volumes)
    assert node.returned_m3 == _exact_sum(v.returned_m3 for v in volumes)
    assert node.exchanged_m3 > 0.0  # the node took the rain of its cell


def test_a_free_weir_deeper_than_the_tested_one_gives_one_counted_notice() -> None:
    surface = FakeSurface([10.0], depth_m=0.2, end_s=20.0, step_s=1.0)
    network = FakeNetwork({"J1": 10.0}, tank_m2=50.0, initial_m3=0.5, end_s=20.0)

    result = couple(surface, network, [J1], CouplerSettings(interval_s=5))

    (notice,) = result.notices  # one for the run, not one per evaluation
    details = notice["details"]
    assert notice["code"] == "outside_applicability"
    assert details["formula"] == "exchange_law"
    assert details["constraint"] == "free_weir_tested_depth"
    assert details["count"] == details["evaluations"] == result.intervals == 4
    assert (details["node"], details["time_s"]) == ("J1", 0.0)


def test_the_totals_of_a_run_are_exact_sums_over_its_nodes() -> None:
    # 2^53 + 3 + 3 + 0.1 rounds to 2^53 + 6; Python's compensated sum gives 2^53 + 8
    volumes = (2.0**53, 3.0, 3.0, 0.1)
    nodes = [
        NodeResult(f"J{i}", i, exchanged_m3=v, flooded_m3=v, pending_m3=v)
        for i, v in enumerate(volumes)
    ]
    result = CouplerResult(
        nodes=nodes, inflows_m3={f"J{i}": v for i, v in enumerate(volumes)}
    )

    assert result.exchanged_m3 == 2.0**53 + 6.0
    assert result.pending_m3 == 2.0**53 + 6.0
    assert result.flooded_m3 == 2.0**53 + 6.0
    assert result.network_inflow_m3 == 2.0**53 + 6.0


class _Spreading(FakeSurface):
    """A surface whose water leaves the exchange cell for its neighbours at once."""

    def advance_to(self, time_s: float) -> float:
        reached = super().advance_to(time_s)
        self.levels[0] = self.beds[0] + 0.05 * (self.levels[0] - self.beds[0])
        return reached


def test_water_taken_back_after_an_overshoot_is_no_more_than_the_cell_holds() -> None:
    surface = _Spreading([10.0], end_s=30.0, step_s=1.6)
    network = FakeNetwork({"J1": 10.0}, initial_m3=6.0, capacity_m3s=0.0, end_s=30.0)

    result = couple(surface, network, [J1], CouplerSettings(interval_s=1))

    node = result.nodes[0]
    assert min(node.spill_m3s) < 0.0  # one interval gave more than SWMM had flooded
    assert surface.created_m3 == 0.0  # SFINCS would have created water
    assert node.returned_m3 + node.pending_m3 == pytest.approx(node.flooded_m3)
