"""Reading the text report of a SWMM run (README 3.10).

:data:`TIER_B` holds the Tier B formulas of the SWMM modules (Nogat CMP-2.2): the
modules that ``import hydraulik`` loads cannot hold a table, which imports NumPy.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = ["TIER_B", "routing_continuity_error_percent"]

_CONTINUITY = re.compile(
    r"Flow Routing Continuity.*?Continuity Error \(%\) \.+\s+(-?[\d.]+)", re.DOTALL
)


def routing_continuity_error_percent(report: str | Path) -> float | None:
    r"""Return the flow routing continuity error of a SWMM report [percent].

    The report has one continuity error per quantity that was computed (runoff, its
    quality, groundwater, flow routing, the quality of the routing); this is the one of
    the table "Flow Routing Continuity". It is the error of SWMM itself:
    the coupler's interface adds none, so this is the network-side error of the
    balance (README 3.1).

    Parameters
    ----------
    report : str or Path
        The text of the report, or the :class:`~pathlib.Path` of the ``.rpt`` file.

    Returns
    -------
    float or None
        The error [percent], or ``None`` if the report has no such table (the run did
        not finish).

    Examples
    --------
    >>> table = "Flow Routing Continuity\nContinuity Error (%) .....        -0.242"
    >>> routing_continuity_error_percent(table)
    -0.242
    """
    if isinstance(report, Path):
        text = report.read_text(encoding="utf-8", errors="replace")
    else:
        text = report
    matches = _CONTINUITY.findall(text)
    return float(matches[-1]) if matches else None


_SWMM_USER: Final = (
    "Rossman, L. A. (2015). Storm Water Management Model User's Manual Version 5.1, "
    "EPA/600/R-14/413b, U.S. EPA"
)
_SWMM_USER_URL: Final = (
    "https://www.epa.gov/water-research/storm-water-management-model-swmm"
)
_ADR_0002: Final = Source(
    citation="Hydraulik, ADR-0002: SWMM network from a table or from the user's own "
    "input file",
    locator="Decision: the network table",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0002-swmm-network-input.md",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="swmm_continuity_error",
        function="hydraulik.engines.swmm.report.routing_continuity_error_percent",
        definition="The flow routing continuity error of a SWMM run: the "
        "Continuity Error (%) of the table Flow Routing Continuity of its report.",
        convention="The report lists runoff and groundwater before it and the quality "
        "of the routing after it, each with an error of its own; none when the run did "
        "not finish.",
        source=Source(
            citation=_SWMM_USER,
            locator="the Status Report: Runoff Quantity Continuity and Flow Routing "
            "Continuity, each with its Continuity Error (%)",
            url=_SWMM_USER_URL,
        ),
    ),
    TierBSpec(
        name="swmm_rim",
        function="hydraulik.engines.swmm.run.SwmmStepper.rim_m",
        definition="The rim of a node: its invert plus its full depth "
        "(SwmmStepper.rim_m, InpJunction.rim_m); the invert of a network-table "
        "junction: its rim minus its depth (Junction.invert_m).",
        convention="Elevations in metres on the datum of the network; SWMM floods a "
        "node above its rim plus SurDepth.",
        source=Source(
            citation=_SWMM_USER,
            locator="[JUNCTIONS]: Elevation (invert), MaxDepth, SurDepth",
            url=_SWMM_USER_URL,
        ),
    ),
    TierBSpec(
        name="swmm_outfall_flow",
        function="hydraulik.engines.swmm.run.SwmmStepper.outfall_flow_m3s",
        definition="The flow out of the network through its outfalls: the flows of "
        "the links into the outfalls minus those of the links out of them.",
        convention="Positive leaves the network, a backwater is negative; math.fsum "
        "of the link flows (CMP-3.6).",
        source=_ADR_0002,
    ),
    TierBSpec(
        name="swmm_stored_volume",
        function="hydraulik.engines.swmm.run.SwmmStepper.stored_volume_m3",
        definition="The water in the network now: the volumes of all nodes and of all "
        "links.",
        convention="math.fsum of the volumes (CMP-3.6), as SWMM reports them.",
        source=_ADR_0002,
    ),
    TierBSpec(
        name="swmm_node_statistics",
        function="hydraulik.engines.swmm.run.SwmmStepper._node_stats",
        definition="What SWMM reports of a node: its largest depth, its largest head "
        "(the invert plus the largest depth), its peak inflow, its peak flooding "
        "rate, its flooded volume and the duration of its flooding; a node flooded "
        "when its flooded volume is positive (SwmmNodeStats.flooded).",
        convention="SWMM's statistics as they are; the kind of a node outfall, "
        "storage, divider or junction.",
        source=_ADR_0002,
    ),
    TierBSpec(
        name="swmm_conduit_length",
        function="hydraulik.engines.swmm.network.read_network_table",
        definition="The length of a conduit: the column length_m, else the distance "
        "between its two nodes, hypot(dx, dy).",
        convention="Coordinates in the CRS of the SFINCS grid, in metres; the outfall "
        "takes rim_m - depth_m as its invert.",
        source=_ADR_0002,
    ),
    TierBSpec(
        name="swmm_run_length",
        function="hydraulik.operations.swmm._prepare",
        definition="Part, the duration of swmm run on a network table: the last time "
        "of the inflow hydrograph plus recession_min (DEFAULT_RECESSION_MIN by "
        "default), minutes converted to seconds by the units table, rounded up to a "
        "whole second, at least 1 s.",
        convention="Seconds from the start of the run; a SWMM input of the user keeps "
        "its own duration.",
        source=_ADR_0002,
    ),
)
"""The Tier B formulas of the SWMM modules (CMP-2.2)."""
