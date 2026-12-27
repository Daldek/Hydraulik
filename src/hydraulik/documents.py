"""Typed result documents of Hydraulik (AGI-4.1, AGI-4.4).

Every machine-readable document has a top-level ``schema`` of the form
``hydraulik-<kind>/<n>``. A library function returns a :class:`Document`; its
:meth:`Document.to_dict` is identical to what the CLI prints as ``result`` in the
envelope. Adding an optional field keeps ``<n>``; removing a field or changing its
meaning increments it (AGI-4.1). The JSON Schemas are in ``hydraulik/schemas/``.
"""

from __future__ import annotations

import dataclasses
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import PurePath
from typing import Any, ClassVar

from hydraulik.attribution import Attribution

__all__ = [
    "BoundaryDocument",
    "CommandListDocument",
    "CommandsDocument",
    "ConfigDocument",
    "CoupleDocument",
    "Document",
    "EnginesDocument",
    "ExportDocument",
    "GuideDocument",
    "ModelDocument",
    "PlanDocument",
    "RainDocument",
    "ResultsDocument",
    "RunDocument",
    "SwmmDocument",
    "TerrainDocument",
    "notice",
    "to_jsonable",
]


def to_jsonable(value: object) -> Any:
    """Return a JSON-compatible copy of ``value``.

    Dataclasses become dictionaries, paths become strings, enums their value, tuples
    and sets lists, a number that is not finite ``None``; unknown objects become their
    ``str``.

    Parameters
    ----------
    value : object
        Value to convert.

    Returns
    -------
    object
        ``None``, ``bool``, ``int``, ``float``, ``str``, ``list`` or ``dict``.

    Examples
    --------
    >>> to_jsonable({"path": PurePath("a/b"), "ids": (1, 2)})["ids"]
    [1, 2]
    """
    if isinstance(value, float) and not math.isfinite(value):
        return None  # JSON has no NaN and no infinity (Nogat DAT-6.3)
    if value is None or isinstance(value, str | bool | int | float):
        return value
    if isinstance(value, Document):
        return value.to_dict()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: to_jsonable(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, Enum):
        return to_jsonable(value.value)
    if isinstance(value, Mapping):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [to_jsonable(item) for item in value]
    if isinstance(value, set | frozenset):
        return sorted((to_jsonable(item) for item in value), key=str)
    return str(value)


class Notice(dict[str, str]):
    """A notice of the envelope and its Polish text, which no document carries.

    Attributes
    ----------
    polish : str
        The message for a person who reads Polish (AGI-9.2).
    """

    polish: str


class Bilingual(str):
    """An English text of a document and its Polish one, which no document carries.

    Attributes
    ----------
    polish : str
        The text for a person who reads Polish (AGI-9.2).
    """

    __slots__ = ("polish",)
    polish: str

    def __new__(cls, english: str, polish: str) -> Bilingual:
        """Return ``english`` with its Polish text."""
        made = super().__new__(cls, english)
        made.polish = polish
        return made


def notice(level: str, code: str, message: str, polish: str) -> Notice:
    """Return a notice of the result envelope (AGI-4.2).

    Parameters
    ----------
    level : {"info", "warning"}
        How much attention it needs.
    code : str
        Short identifier in snake_case, for example ``balance_residual``.
    message : str
        One English sentence.
    polish : str
        The same in Polish, for the command line without ``--json``.

    Returns
    -------
    Notice
        ``{"level", "code", "message"}``, with ``polish`` as an attribute.

    Examples
    --------
    >>> notice("info", "no_flooding", "nothing to map", "nie ma czego pokazać")
    {'level': 'info', 'code': 'no_flooding', 'message': 'nothing to map'}
    """
    made = Notice(level=level, code=code, message=message)
    made.polish = polish
    return made


class Document:
    """Base class of the result documents.

    A subclass is a dataclass with a class attribute ``SCHEMA``
    (``hydraulik-<kind>/<n>``); its fields are the keys of the document.

    Attributes
    ----------
    formula_versions : dict of str to int
        The ``formula_version`` of each Tier A formula that gave the result, by the
        name of its spec (Nogat CMP-2.8); :func:`hydraulik.run_command` records it
        and the envelope carries it. Not a key of the document.
    notices : list of dict
        The notices of the envelope (AGI-4.2). Not a key of the document.
    """

    SCHEMA: ClassVar[str]
    formula_versions: dict[str, int]
    notices: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """Return the document as a JSON-compatible dictionary, ``schema`` first.

        Returns
        -------
        dict
            The same dictionary the CLI prints as ``result`` (AGI-4.4).
        """
        body: dict[str, Any] = {"schema": self.SCHEMA}
        if dataclasses.is_dataclass(self):
            for field in dataclasses.fields(self):
                body[field.name] = to_jsonable(getattr(self, field.name))
        return body

    def to_json(self, indent: int | None = 2) -> str:
        """Return the document as JSON text.

        Parameters
        ----------
        indent : int or None, optional
            Indentation; ``None`` gives one compact line.

        Returns
        -------
        str
            JSON with non-ASCII characters kept.
        """
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass
class _Carrier:
    """Mixin for the envelope parts a document carries besides its own keys."""

    def __post_init__(self) -> None:
        self.notices: list[dict[str, Any]] = []
        self.items: list[dict[str, Any]] = []
        self.status = "ok"
        self.formula_versions: dict[str, int] = {}


@dataclass
class _Attributed:
    """Mixin for a document that may carry data of a provider whose terms need words.

    Attributes
    ----------
    attribution : list of str
        The lines the providers' terms require with the data or with what was made
        from them (Polish, verbatim; :mod:`hydraulik.attribution`); empty when no
        such data went in.
    terms_notice : list of str
        The links to the terms of that data that apply; empty when none.
    """

    attribution: list[str] = field(default_factory=list, kw_only=True)
    terms_notice: list[str] = field(default_factory=list, kw_only=True)

    def attribute(self, attribution: Attribution) -> None:
        """Set both lists from an :class:`~hydraulik.attribution.Attribution`."""
        self.attribution = list(attribution.lines)
        self.terms_notice = list(attribution.notice)


@dataclass
class CommandListDocument(_Carrier, Document):
    """``hydraulik-command-list/1``: the summary of the command catalog (AGI-2.4).

    Attributes
    ----------
    tool : str
        ``hydraulik``.
    version : str
        Package version.
    commands : list of dict
        One entry per command as in the vendored ``command-list-1`` schema: name,
        ``operation_id``, summary, ``read_only``, effects, plan command and
        computation version.
    """

    SCHEMA: ClassVar[str] = "hydraulik-command-list/1"
    tool: str
    version: str
    commands: list[dict[str, Any]]


@dataclass
class CommandsDocument(_Carrier, Document):
    """``hydraulik-commands/1``: the command catalog or one entry of it.

    Attributes
    ----------
    tool : str
        ``hydraulik``.
    version : str
        Package version.
    commands : list of dict
        Command declarations as in the vendored ``commands-1`` schema.
    """

    SCHEMA: ClassVar[str] = "hydraulik-commands/1"
    tool: str
    version: str
    commands: list[dict[str, Any]]


@dataclass
class ConfigDocument(_Carrier, Document):
    """``hydraulik-config/1``: the settings with their sources (DEV-18.6).

    Attributes
    ----------
    config_file : dict
        ``path``, ``source`` and ``exists`` of the settings file looked for.
    settings : list of dict
        ``key``, ``value``, ``source`` (``option``, ``env``, ``file``, ``default``),
        ``name`` (the variable or the table, else ``None``), ``env`` and
        ``description`` of each setting.
    credentials : list
        Credentials the tool reads; always empty for Hydraulik.
    store : dict or None
        The models root ``{root, source, name, exists, size_bytes}`` (ADR-0020).
    """

    SCHEMA: ClassVar[str] = "hydraulik-config/1"
    config_file: dict[str, Any]
    settings: list[dict[str, Any]]
    credentials: list[dict[str, Any]] = field(default_factory=list)
    store: dict[str, Any] | None = None


@dataclass
class GuideDocument(_Carrier, Document):
    """``hydraulik-guide/1``: a rendered agent guide.

    Attributes
    ----------
    format : str
        ``agents``, ``llms`` or ``agents-md-block``.
    text : str
        The rendered text.
    injected_into : str or None
        File whose block was replaced (or would be, with ``--check``).
    changed : bool
        Whether that file changed (or would change).
    """

    SCHEMA: ClassVar[str] = "hydraulik-guide/1"
    format: str
    text: str
    injected_into: str | None = None
    changed: bool = False


@dataclass
class PlanDocument(_Carrier, Document):
    """``hydraulik-plan/1``: the plan of ``--check`` without effects (DEV-19.10).

    Attributes
    ----------
    output_dir : str
        Directory the files would go into.
    force : bool
        Whether existing files would be replaced.
    targets : list of dict
        ``name``, ``path``, ``action`` (``write``, ``replace`` or ``conflict``) and,
        for a conflict, ``reason``.
    conflicts : list of str
        Reasons that would make the real run fail; empty when it would succeed.
    steps : list of str
        What else the real run would do (for example the engine run).
    blockers : list of dict
        Reasons other than the output that would make the real run fail, each
        ``{"reason", "message"}`` and, when there is one, ``"hint"`` (an engine or an
        extra that is missing). Empty when the run would go ahead.
    """

    SCHEMA: ClassVar[str] = "hydraulik-plan/1"
    output_dir: str
    force: bool
    targets: list[dict[str, Any]]
    conflicts: list[str]
    steps: list[str] = field(default_factory=list)
    blockers: list[dict[str, str]] = field(default_factory=list)

    @classmethod
    def from_write_plan(
        cls,
        plan: Any,
        steps: list[str] | None = None,
        blockers: list[dict[str, str]] | None = None,
    ) -> PlanDocument:
        """Build the document from a :class:`hydraulik.output.WritePlan`."""
        body = plan.to_dict()
        return cls(
            output_dir=body["output_dir"],
            force=body["force"],
            targets=body["targets"],
            conflicts=body["conflicts"],
            steps=list(steps or []),
            blockers=list(blockers or []),
        )


@dataclass
class EnginesDocument(_Carrier, Document):
    """``hydraulik-engines/1``: what Hydraulik found on this machine.

    Attributes
    ----------
    engines : list of dict
        ``name`` (``sfincs``, ``sfincs-library``, ``d-flow-fm``, ``swmm``,
        ``kartograf``), ``found``, ``via``, ``location``, ``version``, ``detail`` and
        ``hint`` of each program. The ``version`` of ``d-flow-fm`` is the Delft3D
        release it was built from (``DIMRset_2027.01``) when it says one; its ``hint``
        is also set when it is found but is not that release.
    extras : list of dict
        ``name`` (the Python package), ``extra`` (the extra of Hydraulik that installs
        it), ``found`` and ``version``.
    features : list of dict
        For each command that needs an engine or an extra: ``command``,
        ``available``, ``needs`` and ``missing``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-engines/1"
    engines: list[dict[str, Any]]
    extras: list[dict[str, Any]]
    features: list[dict[str, Any]]


@dataclass
class ResultsDocument(_Carrier, _Attributed, Document):
    """``hydraulik-results/1``: what a SFINCS run computed.

    Attributes
    ----------
    source : str
        The ``sfincs_map.nc`` that was read.
    engine : dict
        ``build_revision``, ``status``, ``runtime_s`` and ``average_dt_s`` of the run.
    grid : dict
        ``epsg``, ``dx_m``, ``x0_m``, ``y0_m``, ``rows``, ``columns``,
        ``active_cells``, ``area_m2``, ``area_basis`` (``projection``: every area of
        the document is that of the grid, not the true one) and ``huthresh_m``.
    depth : dict
        ``max_depth_m``, its position and the highest water level there
        (``max_depth_water_level_m``), ``max_velocity_m_per_s`` and the flooded area by
        depth threshold.
    balance : dict
        ``rain_m3``, ``infiltration_m3``, ``stored_m3``, ``residual_m3``,
        ``residual_percent``, ``open_boundary``, ``forcing`` (``water_level`` and
        ``discharge`` when the run is forced at its boundary, which then raises no
        residual or gain flag), ``expected_rain_m3``, ``flags``.
    stations : list of dict
        ``name``, position, ``max_depth_m`` and ``time_of_max_s`` of each station.
    cross_sections : list of dict
        ``name``, ``max_discharge_m3_per_s``, ``min_discharge_m3_per_s`` (the largest
        flow against the direction counted as positive, when negative) and
        ``time_of_max_s`` of each cross-section.
    """

    SCHEMA: ClassVar[str] = "hydraulik-results/1"
    source: str
    engine: dict[str, Any]
    grid: dict[str, Any]
    depth: dict[str, Any]
    balance: dict[str, Any]
    stations: list[dict[str, Any]] = field(default_factory=list)
    cross_sections: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class RunDocument(_Carrier, _Attributed, Document):
    """``hydraulik-run/1``: one SFINCS run and what it computed.

    Attributes
    ----------
    engine : dict
        ``kind`` (always ``exe``: the SFINCS executable you built), ``location`` and
        ``version`` of the SFINCS that ran.
    elapsed_s : float
        Wall time of the run [s].
    results : dict
        The ``hydraulik-results/1`` document of the run.
    files : list of dict
        The files written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-run/1"
    engine: dict[str, Any]
    elapsed_s: float
    results: dict[str, Any]
    files: list[dict[str, Any]]


@dataclass
class ExportDocument(_Carrier, _Attributed, Document):
    """``hydraulik-export/1``: a map or a table written from the results of a run.

    Attributes
    ----------
    variable : str
        What was exported (``max_depth``, ``max_water_level``, ``max_velocity``,
        ``final_depth``, ``infiltration``, ``stations`` or ``cross_sections``).
    format : str
        ``geotiff`` or ``csv``.
    source : str
        The result file it was made from.
    files : list of dict
        The file written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-export/1"
    variable: str
    format: str
    source: str
    files: list[dict[str, Any]]


@dataclass
class SwmmDocument(_Carrier, _Attributed, Document):
    """``hydraulik-swmm/1``: one SWMM run and what it computed.

    Attributes
    ----------
    engine : dict
        ``name`` (``pyswmm``), ``version`` and ``toolkit`` (the version of
        ``swmm-toolkit``, which carries the SWMM engine).
    source : dict
        ``kind`` (``network`` for a network table, ``inp`` for the user's own SWMM
        input), ``path`` and, when an inflow hydrograph was applied, ``inflow`` with
        its ``path``, ``node``, ``volume_m3`` and ``duration_s``.
    duration_s : float
        Simulated time [s].
    totals : dict
        ``external_inflow_m3``, ``outflow_m3``, ``flooding_m3``, ``final_storage_m3``
        and ``continuity_error_percent`` (SWMM's own flow-routing continuity error).
    nodes : list of dict
        ``name``, ``kind`` and the peaks of every node.
    conduits : list of dict
        ``name`` and the peaks of every conduit.
    files : list of dict
        The files written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-swmm/1"
    engine: dict[str, Any]
    source: dict[str, Any]
    duration_s: float
    totals: dict[str, float]
    nodes: list[dict[str, Any]]
    conduits: list[dict[str, Any]]
    files: list[dict[str, Any]]


@dataclass
class RainDocument(_Carrier, _Attributed, Document):
    """``hydraulik-rain/1``: a design rain written as a rain table.

    Attributes
    ----------
    source : str
        ``design`` for a hyetograph that Hydrolog generated, ``hyetograph`` for one
        read from the document of ``hydrolog precip hyetograph``.
    hyetograph_type : str or None
        ``block``, ``triangular``, ``beta`` or ``euler_ii``; ``None`` when a document
        does not say.
    parameters : dict
        The shape parameters that were given or that the document lists: ``alpha``
        and ``beta``, ``peak_position``, or the ``depth_duration_mm`` of an
        ``euler_ii`` storm built from PMAXTP (depth [mm] by duration [min]).
    total_mm, duration_min, timestep_min : float
        Depth of the rain [mm], its length and the length of a step [min], as written.
    n_steps : int
        Number of steps.
    peak_intensity_mm_per_h : float
        Intensity of the heaviest step [mm/h].
    depth : dict or None
        How the depth was found: ``source`` (``given`` or ``pmaxtp``), ``value_mm``
        and, for PMAXTP, ``via`` (``document``) with its ``path``, ``duration_min``,
        ``probability_percent``, ``method``, the point, the confidence bound and
        error of the quantile, the ``edition`` of the atlas (``1996-2025``) and
        ``fetched_at``, both ``None`` when the document does not name them. ``None``
        for a document, which carries its depth.
    files : list of dict
        The file written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-rain/1"
    source: str
    hyetograph_type: str | None
    parameters: dict[str, Any]
    total_mm: float
    duration_min: float
    timestep_min: float
    n_steps: int
    peak_intensity_mm_per_h: float
    depth: dict[str, Any] | None
    files: list[dict[str, Any]]


@dataclass
class BoundaryDocument(_Carrier, _Attributed, Document):
    """``hydraulik-boundary/1``: a boundary file of a model (`boundary build`, `read`).

    The JSON form of the NetCDF contract (``docs/BOUNDARY.md``): the metadata of the
    file and a summary of each series, not its values.

    Attributes
    ----------
    kind : str
        ``timeSeries`` or ``harmonic``.
    title, source : str
        What the file holds and where it comes from, in words.
    crs : str
        ``EPSG:<code>`` of the places.
    vertical_crs : str or None
        The system of heights of the water level (a key of Nogat DAT-5.2 where it has
        one); ``None`` without a water level.
    vertical_epoch : float or str or None
        Its epoch: a decimal year, or a span of years as a text.
    quantities : list of str
        The quantities of the contract the file holds (``water_level``,
        ``discharge``, ...).
    places : list of dict
        ``name``, ``boundary``, ``x``, ``y`` and the ``quantities`` given there.
    boundaries : list of dict
        ``name`` and the ``places`` of each boundary, in the order of the file.
    time : dict or None
        ``start``, ``end`` (ISO 8601 UTC), ``steps`` and ``step_s`` (``None`` when
        the steps differ) of a time series; ``None`` for harmonics.
    series : dict
        By quantity: ``units``, ``min``, ``max`` and ``missing`` (count of NaN).
    constituents : list of dict or None
        ``name``, ``amplitude_m`` and ``phase_deg`` (one value per place) of
        harmonics; ``None`` for a time series.
    mean_level_m : list of float or None
        The mean level of each place of harmonics [m above the datum].
    history : list of str
        What was done to the data, in order.
    provenance : dict
        ``producer`` (``tool``, ``version``), the ``computation`` of a command and
        the ``inputs`` (``format``, ``name``, ``sha256``).
    files : list of dict
        The file written by ``boundary build`` (``path``, ``size_bytes``, ``sha256``,
        ``status``); empty for ``boundary read``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-boundary/1"
    kind: str
    title: str
    source: str
    crs: str
    vertical_crs: str | None
    vertical_epoch: float | str | None
    quantities: list[str]
    places: list[dict[str, Any]]
    boundaries: list[dict[str, Any]]
    time: dict[str, Any] | None
    series: dict[str, Any]
    constituents: list[dict[str, Any]] | None
    mean_level_m: list[float] | None
    history: list[str]
    provenance: dict[str, Any]
    files: list[dict[str, Any]]


@dataclass
class ModelDocument(_Carrier, _Attributed, Document):
    """``hydraulik-model/1``: a SFINCS model written from rasters (`model build`).

    Attributes
    ----------
    grid : dict
        ``epsg``, ``dx_m``, ``x0_m``, ``y0_m``, ``rows``, ``columns``, ``cells``,
        ``active_cells``, ``area_m2``, ``area_basis`` (``projection``: every area of
        the document is that of the grid), ``area_scale_min`` and ``area_scale_max``
        (the areas of the grid over the true ones) and ``outflow_cells``.
    domain : dict
        ``source`` (``dem``, ``bbox`` or ``geometry``) and what describes it.
    elevation : dict
        ``min_m``, ``mean_m`` and ``max_m`` over the active cells (raised buildings
        included), ``sources``: for each raster its ``path``, ``cell_size_m``,
        ``resampling`` (``average`` or ``bilinear``) and the number of ``cells`` it
        supplied, and ``vertical_crs`` and ``vertical_epoch`` of its heights, ``None``
        when they were not stated.
    roughness : dict
        ``source`` (``uniform``, ``raster`` or ``landcover``) and the Manning ``n``
        (``value_s_m13``, or ``min_s_m13``, ``mean_s_m13`` and ``max_s_m13``, with
        ``path`` and ``resampling`` for a raster).
    infiltration : dict or None
        ``None`` when infiltration is off; otherwise ``source``
        (``curve_number_raster``, ``retention_mm_raster`` or ``landcover``), ``path``
        and ``resampling`` of a raster, ``gap_cells`` (active cells without a curve
        number), the ``curve_number`` statistics, ``initial_abstraction`` and, from the
        land cover, ``hsg``: ``path`` of the soil raster, ``default`` group,
        ``default_cells`` it filled, ``wetland_cells`` under a mapped wetland (group
        D; ``None`` without that layer) and the ``cells`` of each group ``A`` to ``D``.
    rain : dict or None
        ``None`` for a model without rain; otherwise ``path``, ``start`` (UTC, the
        start of the model), ``total_mm``, ``duration_min``, ``timestep_min``,
        ``peak_intensity_mm_per_h``, ``recession_min`` (the run after the rain) and
        ``tstop_s``.
    outlet : dict or None
        ``path``, ``layer`` and the number of outflow ``cells``; ``None`` without an
        outlet.
    observation_points : list of dict
        ``name``, ``x_m`` and ``y_m`` of each station.
    cross_sections : list of str
        The names of the cross-sections whose discharge SFINCS writes.
    output : dict
        ``map_interval_s``, ``maxima_interval_s`` and ``series_interval_s``, the time
        between two maps of the depth, two of the maxima and two values of the stations
        and cross-sections.
    files : list of dict
        The files written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    landcover : dict or None
        ``None`` without ``--landcover-file``; otherwise ``path`` of the GeoPackage
        (the first of several, all in ``paths``), the class ``table`` (``source``,
        ``overridden``, ``cover_cn_version``), ``layers`` (``missing``), the
        ``classes`` with their ``area_m2`` and ``percent`` of the domain,
        ``unclassified_percent``, the ``roads`` painted and skipped, the ``unmapped``
        attribute values (``value`` ``None``: the layer has no column ``field``, and all
        its features are painted as those without their kind), ``painting_cell_m`` and
        ``buildings`` (``cells`` that are ``share`` or more under roofs, ``raise_m``).
    boundary : dict or None
        ``None`` without ``--boundary-file``; otherwise the ``files`` (each its
        ``path``, ``kind``, ``crs``, ``vertical_crs``, ``vertical_epoch`` and
        ``places`` with their ``boundary`` and ``quantities``), the
        ``water_level_edge`` (``path``, ``layer``, ``cells`` with ``msk = 2``; ``None``
        without a water level), the ``initial_level`` (``level_min_m``,
        ``level_max_m``, ``wet_cells``, ``dry_cells_below``; ``None`` without a water
        level), ``tref``, ``tstart`` and ``tstop`` (UTC), the
        ``water_level_points`` of ``sfincs.bnd`` and the ``discharge_points`` of
        ``sfincs.src`` (each its ``path``, ``place``, ``boundary``, ``x_m`` and ``y_m``
        in the CRS of the model), the ``constituents`` of ``sfincs.bca`` (Delft3D's
        names) and ``filled_values``, the values missing inside the period that were
        bridged in time.
    """

    SCHEMA: ClassVar[str] = "hydraulik-model/1"
    grid: dict[str, Any]
    domain: dict[str, Any]
    elevation: dict[str, Any]
    roughness: dict[str, Any]
    infiltration: dict[str, Any] | None
    rain: dict[str, Any] | None
    outlet: dict[str, Any] | None
    observation_points: list[dict[str, Any]]
    files: list[dict[str, Any]]
    landcover: dict[str, Any] | None = None
    boundary: dict[str, Any] | None = None
    cross_sections: list[str] = field(default_factory=list)
    output: dict[str, Any] = field(default_factory=dict)


@dataclass
class CoupleDocument(_Carrier, _Attributed, Document):
    """``hydraulik-couple/1``: one coupled SFINCS and SWMM run (`model couple`).

    Attributes
    ----------
    engine : dict
        ``sfincs`` (``library``, ``build_revision``, ``qext_unit``) and ``swmm``
        (``name``, ``version``, ``toolkit``).
    coupling : dict
        ``mode``, ``exchange_interval_s``, ``relaxation``, ``rim_tolerance_m``,
        ``inlet`` (``area_m2``, ``weir_coefficient``, ``orifice_coefficient``),
        ``intervals``, ``overshoot_s`` (``mean``, ``max``: how far SFINCS went beyond
        the end of an interval), ``capped_steps``, ``nodes_outside`` (nodes with no
        cell) and, when an inflow hydrograph was applied, ``inflow`` with its ``path``,
        ``node``, ``volume_m3`` (the table), ``given_m3`` (what entered the node) and
        ``duration_s``.
    balance : dict
        The water of the run in m3: ``rain_m3``, ``infiltration_m3``, ``surface_m3``,
        ``network_m3``, ``network_inflow_m3`` (the inflow hydrograph),
        ``outfall_net_m3``, ``outfall_gross_inflow_m3``, ``exchanged_m3``,
        ``pending_m3``, ``lost_flooding_m3``, the three errors (``total_error_m3``,
        ``surface_side_error_m3``, ``network_side_error_m3``), ``total_error_percent``,
        ``open_boundary``, ``forcing`` (``water_level`` and ``discharge`` when the
        model is forced at its boundary: then no residual or gain flag is raised),
        ``expected_rain_m3`` and ``flags``.
    surface : dict
        ``grid``, ``depth`` (maxima and flooded areas), ``stations`` and
        ``cross_sections`` of the SFINCS run, as in ``hydraulik-results/1``.
    network : dict
        ``duration_s``, ``totals`` (SWMM's water balance and continuity error; its
        ``external_inflow_m3`` is the lateral inflow in all: the inflow hydrograph and
        the net water taken from the surface, which is negative where the network
        spilled), and the peaks of every ``nodes`` and ``conduits`` entry, as in
        ``hydraulik-swmm/1``.
    nodes : list of dict
        For each exchange node: volumes (``exchanged_m3``, ``flooded_m3``,
        ``returned_m3``, ``pending_m3``), peaks, ``held_max_head_m`` with
        ``numerical_spike``, ``sign_flips`` and the ``spill`` summary.
    elapsed_s : float
        Wall time of the coupled run [s].
    files : list of dict
        The files written: ``path``, ``size_bytes``, ``sha256``, ``status``.
    """

    SCHEMA: ClassVar[str] = "hydraulik-couple/1"
    engine: dict[str, Any]
    coupling: dict[str, Any]
    balance: dict[str, Any]
    surface: dict[str, Any]
    network: dict[str, Any]
    nodes: list[dict[str, Any]]
    elapsed_s: float
    files: list[dict[str, Any]]


@dataclass
class TerrainDocument(_Carrier, _Attributed, Document):
    """``hydraulik-terrain/1``: terrain, land cover and soil groups from Kartograf.

    Attributes
    ----------
    engine : dict
        ``name`` (``kartograf``), ``version`` and ``location`` of the program that ran.
    area : dict
        ``source`` (``bbox`` or ``geometry``) with ``bbox`` and ``crs``, or ``path`` and
        ``layer``.
    products : list of dict
        One entry for each product asked for, in the order fetched: ``product``
        (``elevation``, ``landcover`` or ``soil``), ``command`` (the Kartograf command),
        ``directory``, ``status`` (``ok``, ``partial`` or ``failed``), ``files`` (the
        paths of ``files`` that belong to it) and ``summary`` (what the product is).
    files : list of dict
        Every file written: ``path``, ``size_bytes``, ``sha256`` and ``status``
        (``written`` or ``replaced``), as Kartograf reported them (DEV-19.19).
    skipped : list of dict
        The units that plain mode left out, ``id`` (with the product in front),
        ``reason`` and ``message`` (DEV-19.4).
    sources : list of dict
        ``product``, ``provider``, ``licence``, ``attribution`` (the provider's line
        of Nogat DEV §20 in the ``ATTRIBUTION.txt`` of the product directory, G or SG;
        empty when Kartograf wrote none) and ``url`` of the data.
    attribution, terms_notice : list of str
        The lines of the ``ATTRIBUTION.txt`` that Kartograf wrote into the product
        directories, merged (Nogat DEV-20.4).
    """

    SCHEMA: ClassVar[str] = "hydraulik-terrain/1"
    engine: dict[str, Any]
    area: dict[str, Any]
    products: list[dict[str, Any]]
    files: list[dict[str, Any]]
    skipped: list[dict[str, Any]]
    sources: list[dict[str, Any]]
