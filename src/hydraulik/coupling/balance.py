"""Mass balance of a coupled run (extraction note 3, README 3.1).

The coupler exchanges volumes, so the interface adds no error: the surface side closes
to the error of SFINCS alone and the network side to SWMM's own continuity error.
:func:`coupled_balance` books every term so both can be told apart and a residual
above the threshold is reported (spec of 2026-08-20, section 6).

The terms, all in cubic metres: water enters the surface as ``rain`` and ``inflow`` and
the network as ``network_inflow`` (a hydrograph that enters a node from outside the
surface); it leaves the surface by ``infiltration``, by ``sink`` (a free edge the
coupler drains) and by the exchange with the network; it is left on the surface
(``surface``) or in the network (``network``), has left the network through the outfall
(``outfall_net``), is spilled by SWMM but not yet back on the surface (``pending``), or
flooded out of a node that has no surface cell (``lost_flooding``, booked by
:func:`lost_flooding_m3`). The volumes and residuals are the Tier B formulas of
:data:`TIER_B` (Nogat CMP-2.2).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from hydraulik.nogat_formulas import Constant, Source, TierBSpec

__all__ = [
    "BALANCE_WARNING_PERCENT",
    "TIER_B",
    "CoupledBalance",
    "coupled_balance",
    "lost_flooding_m3",
]

BALANCE_WARNING_PERCENT: Final = 1.0
"""Residual [percent of the water that entered] above which the balance is flagged."""


@dataclass(frozen=True)
class CoupledBalance:
    """Water volumes of a coupled run and their residuals [m3].

    Attributes
    ----------
    rain_m3, inflow_m3 : float
        Water that entered the surface as rain and as discharge.
    network_inflow_m3 : float
        Water that entered the network from outside the surface (an inflow hydrograph).
    infiltration_m3 : float
        Water that infiltrated.
    surface_m3 : float
        Water left on the surface at the end.
    network_m3 : float
        Water stored in the network at the end.
    outfall_net_m3 : float
        Net volume through the outfall (positive = left the network).
    outfall_gross_inflow_m3 : float
        Volume that entered the network from the outfall (backwater).
    sink_m3 : float
        Water removed at a free surface edge by the coupler.
    exchanged_m3 : float
        Net volume given from the surface to the network.
    pending_m3 : float
        Spilled by SWMM but not yet returned to the surface (one interval).
    lost_flooding_m3 : float
        Flooded out of nodes that have no cell on the surface.
    total_error_m3 : float
        ``rain + inflow + network_inflow - infiltration - surface - network - outfall -
        sink - pending - lost_flooding``.
    surface_side_error_m3 : float
        ``rain + inflow - infiltration - surface - exchanged - sink``: the error of
        SFINCS, or the water that left over its outflow cells.
    network_side_error_m3 : float
        ``exchanged + network_inflow - pending - network - outfall - lost_flooding``:
        SWMM's continuity error.
    total_error_percent : float
        ``total_error`` as a percentage of the water that entered (rain, inflow, network
        inflow and backwater).
    """

    rain_m3: float
    inflow_m3: float
    surface_m3: float
    network_m3: float
    outfall_net_m3: float
    outfall_gross_inflow_m3: float
    sink_m3: float
    exchanged_m3: float
    pending_m3: float
    total_error_m3: float
    surface_side_error_m3: float
    network_side_error_m3: float
    total_error_percent: float
    infiltration_m3: float = 0.0
    lost_flooding_m3: float = 0.0
    network_inflow_m3: float = 0.0

    @property
    def flagged(self) -> bool:
        """bool: True when the total error exceeds :data:`BALANCE_WARNING_PERCENT`."""
        return abs(self.total_error_percent) > BALANCE_WARNING_PERCENT


def coupled_balance(
    *,
    rain_m3: float,
    inflow_m3: float,
    surface_m3: float,
    network_m3: float,
    outfall_net_m3: float,
    exchanged_m3: float,
    outfall_gross_inflow_m3: float = 0.0,
    sink_m3: float = 0.0,
    pending_m3: float = 0.0,
    infiltration_m3: float = 0.0,
    lost_flooding_m3: float = 0.0,
    network_inflow_m3: float = 0.0,
) -> CoupledBalance:
    """Book the volumes of a coupled run.

    Parameters
    ----------
    rain_m3, inflow_m3 : float
        Water that entered the surface [m3].
    surface_m3 : float
        Water on the surface at the end [m3].
    network_m3 : float
        Water in the network at the end [m3].
    outfall_net_m3 : float
        Net volume through the outfall, positive = left the network [m3].
    exchanged_m3 : float
        Net volume from the surface to the network [m3].
    outfall_gross_inflow_m3 : float, optional
        Volume that entered the network through the outfall [m3].
    sink_m3 : float, optional
        Water the coupler removed at a free edge [m3].
    pending_m3 : float, optional
        Spilled but not yet returned to the surface [m3].
    infiltration_m3 : float, optional
        Water that infiltrated into the ground [m3].
    lost_flooding_m3 : float, optional
        Water that flooded out of nodes without a surface cell [m3].
    network_inflow_m3 : float, optional
        Water that entered the network from outside the surface, an inflow
        hydrograph given to a node [m3].

    Returns
    -------
    CoupledBalance
        The terms and the residuals.

    Examples
    --------
    >>> balance = coupled_balance(
    ...     rain_m3=100.0, inflow_m3=0.0, surface_m3=60.0, network_m3=10.0,
    ...     outfall_net_m3=30.0, exchanged_m3=40.0,
    ... )
    >>> balance.total_error_m3, balance.flagged
    (0.0, False)
    >>> coupled_balance(
    ...     rain_m3=100.0, inflow_m3=0.0, surface_m3=50.0, network_m3=10.0,
    ...     outfall_net_m3=30.0, exchanged_m3=40.0, infiltration_m3=10.0,
    ... ).total_error_m3
    0.0
    >>> coupled_balance(  # 40 m3 enter the network from a hydrograph
    ...     rain_m3=100.0, inflow_m3=0.0, surface_m3=80.0, network_m3=30.0,
    ...     outfall_net_m3=30.0, exchanged_m3=20.0, network_inflow_m3=40.0,
    ... ).total_error_m3
    0.0
    """
    total = math.fsum(
        (
            rain_m3,
            inflow_m3,
            network_inflow_m3,
            -infiltration_m3,
            -surface_m3,
            -network_m3,
            -outfall_net_m3,
            -sink_m3,
            -pending_m3,
            -lost_flooding_m3,
        )
    )
    entered = math.fsum(
        (rain_m3, inflow_m3, network_inflow_m3, outfall_gross_inflow_m3)
    )
    surface_side = math.fsum(
        (rain_m3, inflow_m3, -infiltration_m3, -surface_m3, -exchanged_m3, -sink_m3)
    )
    network_side = math.fsum(
        (
            exchanged_m3,
            network_inflow_m3,
            -pending_m3,
            -network_m3,
            -outfall_net_m3,
            -lost_flooding_m3,
        )
    )
    percent = float(_PERCENT.value)
    return CoupledBalance(
        rain_m3=rain_m3,
        inflow_m3=inflow_m3,
        surface_m3=surface_m3,
        network_m3=network_m3,
        outfall_net_m3=outfall_net_m3,
        outfall_gross_inflow_m3=outfall_gross_inflow_m3,
        sink_m3=sink_m3,
        exchanged_m3=exchanged_m3,
        pending_m3=pending_m3,
        total_error_m3=total,
        surface_side_error_m3=surface_side,
        network_side_error_m3=network_side,
        total_error_percent=percent * total / entered if entered > 0.0 else 0.0,
        infiltration_m3=infiltration_m3,
        lost_flooding_m3=lost_flooding_m3,
        network_inflow_m3=network_inflow_m3,
    )


def lost_flooding_m3(flooding_m3: float, returned_m3: float) -> float:
    """Return the water SWMM flooded out of nodes without a surface cell [m3].

    The Tier B formula ``lost_flooding`` of :data:`TIER_B`.

    Parameters
    ----------
    flooding_m3 : float
        SWMM's flooding of all nodes [m3].
    returned_m3 : float
        The part of it handed back to the surface [m3]: the flooding of the exchange
        nodes in the mode ``swmm_flooding``, none in the mode ``coordinator``.

    Returns
    -------
    float
        The rest, or 0 under the floor of the table.

    Examples
    --------
    >>> lost_flooding_m3(5.0, 3.0)
    2.0
    >>> lost_flooding_m3(3.0, 5.0)
    0.0
    """
    lost = max(flooding_m3 - returned_m3, 0.0)
    return lost if lost > float(_NOISE_M3.value) else 0.0


_ADR_0009: Final = Source(
    citation="Hydraulik, ADR-0009: A hydrograph enters one node of the coupled "
    "network, and the balance has a term for it",
    locator="Decision: the balance, total = rain + inflow + network_inflow - "
    "infiltration - surface - network - outfall - sink - pending - lost, in percent "
    "of the water that entered",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0009-network-inflow-of-model-couple.md",
)
_ADR_0005: Final = Source(
    citation="Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes "
    "through the BMI, in a process of its own",
    locator="Decision: the volumes the coupler books",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0005-coupler.md",
)
_PERCENT: Final = Constant(
    name="percent",
    value=100.0,
    unit="% per 1",
    symbol="100",
    source=Source(
        citation="BIPM (2019). The International System of Units (SI), 9th edition, "
        "version 4.01",
        locator="section 5.4.7: the symbol % (percent) is the number 0.01",
        url="https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf",
    ),
)
"""Percent per unit share."""
_NOISE_M3: Final = Constant(
    name="lost_flooding_floor",
    value=1e-9,
    unit="m3",
    source=_ADR_0005,
)
"""The flooding left without a cell below which none is booked [m3]."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="coupled_balance",
        function="hydraulik.coupling.balance.coupled_balance",
        definition="The residuals of a coupled run: total = rain + inflow + "
        "network_inflow - infiltration - surface - network - outfall_net - sink - "
        "pending - lost_flooding; surface side = rain + inflow - infiltration - "
        "surface - exchanged - sink; network side = exchanged + network_inflow - "
        "pending - network - outfall_net - lost_flooding; the total in percent of "
        "the water that entered (rain + inflow + network_inflow + "
        "outfall_gross_inflow).",
        convention="Volumes in m3; each residual by math.fsum of its terms "
        "(CMP-3.6); the percent is 0 when no water entered.",
        source=_ADR_0009,
        constants=(_PERCENT,),
    ),
    TierBSpec(
        name="coupler_totals",
        function="hydraulik.coupling.coupler.CouplerResult.exchanged_m3",
        definition="The totals of a coupled run over its nodes: exchanged_m3, "
        "pending_m3 and flooded_m3 the sums of the nodes' volumes, "
        "network_inflow_m3 the sum of the volumes given by the inflow hydrographs.",
        convention="math.fsum over the nodes (CMP-3.6).",
        source=_ADR_0005,
    ),
    TierBSpec(
        name="coupler_intervals",
        function="hydraulik.coupling.coupler.CouplerResult.overshoot_s",
        definition="The number of exchange intervals that ran (intervals) and how far "
        "SFINCS went beyond the end of each (overshoot_s = reached - end).",
        convention="Seconds from the start of the run.",
        source=_ADR_0005,
    ),
    TierBSpec(
        name="lost_flooding",
        function="hydraulik.coupling.balance.lost_flooding_m3",
        definition="The water SWMM floods out of nodes without a surface cell: its "
        "flooding of all nodes minus what returned to the surface, at least 0; under "
        "lost_flooding_floor none.",
        convention="In the mode swmm_flooding the flooding of the exchange nodes "
        "returns to the surface, in the mode coordinator none does.",
        source=_ADR_0005,
        constants=(_NOISE_M3,),
    ),
    TierBSpec(
        name="coupling_summary",
        function="hydraulik.coupling.worker.summarise",
        definition="The summary of a coupled run: the number of intervals, the last "
        "time SFINCS reached, the mean and the largest overshoot, and the volumes of "
        "the run (coupler_totals).",
        convention="The mean by NumPy's pairwise sum (CMP-3.6); 0 without an interval.",
        source=_ADR_0005,
    ),
    TierBSpec(
        name="coupling_node_summary",
        function="hydraulik.coupling.worker._node_summary",
        definition="Per node its volumes, the peak exchange, the peak return "
        "max(largest spill, -smallest exchange, 0), the highest level of its cell "
        "and the highest head of the node.",
        convention="Discharges positive from the surface into the network; the "
        "diagnostics of the node are those of hydraulik.coupling.diagnostics.",
        source=_ADR_0005,
    ),
)
"""The Tier B formulas of a coupled run: its volumes, residuals and summary
(CMP-2.2)."""
