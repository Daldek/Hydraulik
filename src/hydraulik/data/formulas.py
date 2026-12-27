"""The Tier B formulas of the data Hydraulik reads: rain, hydrographs, PMAXTP (CMP-2.2).

:data:`TIER_B` declares the conventions of the rain table and the hydrograph
(:mod:`hydraulik.data.tables`), of the hyetograph documents and the PMAXTP quantiles
(:mod:`hydraulik.data.rainfall`) and of the inflow of a SWMM stride
(:mod:`hydraulik.engines.swmm.run`). ``import hydraulik`` loads those modules, and the
reference module imports NumPy, so their table is here; the conversions they make read
the constants of these rows from :mod:`hydraulik._formula_constants`, which
``scripts/generate_formulas.py`` writes from them. ``docs/FORMULAS.md`` shows them.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Final

from hydraulik.nogat_formulas import UNITS, Constant, Source, TierBSpec

__all__ = ["TIER_B"]

_CONVENTIONS = Source(
    citation="Hydraulik ADR-0021: formulas and their reference corpus",
    locator="docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the "
    "Tier B rows of units, precipitation, hydrographs and PMAXTP",
)
_PMAXTP = Source(
    citation="IMGW-PIB, PMAXTP: maximum precipitation of a given duration and "
    "probability of exceedance, as obserwator pmaxtp fetch returns it",
    locator="the quantiles ks, the upper bound sg and the error rb, by duration in "
    "minutes and probability of exceedance in percent",
    url="https://klimat.imgw.pl/opady-maksymalne",
)
_SECONDS_PER_MINUTE = Constant(
    name="seconds_per_minute",
    value=UNITS["min"].factor,
    unit="s/min",
    source=UNITS["min"].source,
)
_MINUTES_PER_HOUR = Constant(
    name="minutes_per_hour",
    value=UNITS["h"].factor / UNITS["min"].factor,
    unit="min/h",
    source=UNITS["h"].source,
)
_HALF = Constant(
    name="middle_of_stride",
    value=Fraction(1, 2),
    unit="1",
    source=Source(
        citation="The midpoint rule of quadrature",
        locator="the value at the middle of an interval times its length integrates "
        "a linear function exactly",
    ),
)


TIER_B: Final = (
    TierBSpec(
        name="rain_table_steps",
        function="hydraulik.data.tables.rain_table_from_series",
        definition="a rain table is the depth that fell in each step of a regular "
        "series: time_min is the end of each step, the first value is the step, the "
        "k-th is k times the step within a relative and absolute 1e-9; depths are "
        "finite and not negative",
        convention="the first step starts at 0, the shape of a Hydrolog hyetograph "
        "(HyetographResult); read_rain_table reads a CSV table through it",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="hyetograph_document_steps",
        function="hydraulik.data.rainfall.read_hyetograph_document",
        definition="the times_min and depths_mm of a hydrolog-precip-hyetograph/1 "
        "document (or of its hydrolog-result/1 envelope) as a rain table",
        convention="the depths are Hydrolog's, taken as they are, checked by "
        "rain_table_steps: Hydrolog's times are the end of each step",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="rain_step_seconds",
        function="hydraulik.data.tables.RainTable.step_s",
        definition="the step in seconds: 60 times the step in minutes, the timestep "
        "of the precipitation breakpoints",
        convention="minutes to seconds by the units table (CMP-4.3)",
        source=UNITS["min"].source,
        constants=(_SECONDS_PER_MINUTE,),
    ),
    TierBSpec(
        name="rain_duration",
        function="hydraulik.data.tables.RainTable.duration_min",
        definition="the length of the rain: the step times the number of steps, in "
        "minutes",
        convention="the rain ends with its last step; the recession after it belongs "
        "to the model's period",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="rain_total",
        function="hydraulik.data.tables.RainTable.total_mm",
        definition="the total depth: the sum of the depths of the steps, in mm",
        convention="summed by math.fsum, correctly rounded (CMP-3.6)",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="rain_peak_intensity",
        function="hydraulik.data.tables.RainTable.peak_intensity_mm_per_h",
        definition="the intensity of the heaviest step: its depth times 60 over the "
        "step in minutes, in mm/h",
        convention="the rain of a step is uniform within it (a block); minutes per "
        "hour by the units table (CMP-4.3)",
        source=UNITS["h"].source,
        constants=(_MINUTES_PER_HOUR,),
    ),
    TierBSpec(
        name="hydrograph_minutes_to_seconds",
        function="hydraulik.data.tables.read_hydrograph",
        definition="the times of a hydrograph table, elapsed minutes, in seconds: 60 "
        "times each; the discharges in m3/s as read, not negative, the times "
        "strictly increasing",
        convention="elapsed time from the start of the run, the form of Hydrolog's "
        "node hydrographs (hydrolog route network); minutes to seconds by the units "
        "table (CMP-4.3)",
        source=UNITS["min"].source,
        constants=(_SECONDS_PER_MINUTE,),
    ),
    TierBSpec(
        name="hydrograph_interpolation",
        function="hydraulik.data.tables.Hydrograph.at",
        definition="the discharge at an instant: linear between the two records "
        "around it, the record itself at a recorded instant, 0 before the first and "
        "after the last record",
        convention="no flow outside the record: an inflow starts and ends with its "
        "table",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="hydrograph_volume",
        function="hydraulik.data.tables.Hydrograph.volume_m3",
        definition="the volume under the records by the trapezoid rule, the sum of "
        "(q0 + q1) / 2 (t1 - t0) over consecutive records, in m3",
        convention="the discharge is linear between the records, as Hydrograph.at "
        "takes it; summed by math.fsum, correctly rounded (CMP-3.6)",
        source=_CONVENTIONS,
    ),
    TierBSpec(
        name="swmm_stride_inflow",
        function="hydraulik.engines.swmm.run.stride_inflow_m3s",
        definition="the lateral inflow of a node during one SWMM stride: the "
        "hydrograph at the middle of the stride, held for the whole stride",
        convention="the midpoint rule, so a stride inside one linear segment of the "
        "hydrograph lets in its volume exactly; run_swmm applies it",
        source=_CONVENTIONS,
        constants=(_HALF,),
    ),
    TierBSpec(
        name="pmaxtp_quantile",
        function="hydraulik.data.rainfall.pmaxtp_depth",
        definition="the depth of a duration and a probability: the quantile ks of "
        "PMAXTP, with its upper bound sg and its error rb where the result has them, "
        "in mm",
        convention="the probability is of exceedance, in percent; the duration a "
        "whole number of minutes that PMAXTP gives; no interpolation between "
        "durations or probabilities (a missing pair is pmaxtp_no_data)",
        source=_PMAXTP,
    ),
    TierBSpec(
        name="pmaxtp_curve",
        function="hydraulik.data.rainfall.pmaxtp_curve",
        definition="the depth-duration curve of one probability: the quantile ks of "
        "every duration that has it, shortest first, the input of Euler II",
        convention="the durations PMAXTP gives, none added or interpolated; "
        "Hydrolog's EulerIIHyetograph refuses a curve that does not reach from the "
        "time step to the duration",
        source=_PMAXTP,
    ),
    TierBSpec(
        name="pmaxtp_keys",
        function="hydraulik.data.rainfall._quantiles",
        definition="the nested tables of PMAXTP by duration and probability, from "
        "their text keys: a duration is the first number in its key (t15 and 15.0 are "
        "15 min), a probability too (p50 is 50 %, 0.5 is 0.5 %)",
        convention="a whole probability is an integer key, so 50 and 50.0 are one "
        "key; a value that is not a number, a key without a number and a duration that "
        "is no whole number of minutes are left out",
        source=_PMAXTP,
    ),
)
"""The conventions of the rain table, the hydrographs and PMAXTP (CMP-2.2)."""
