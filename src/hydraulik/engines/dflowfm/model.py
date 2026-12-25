"""Writing a D-Flow FM 2D model (Koga H0, DIMRset_2027.01).

The writer is built on MIT libraries: MeshKernel makes the mesh
(:mod:`hydraulik.engines.dflowfm.mesh`), HYDROLIB-core writes the files and netCDF4
adds what HYDROLIB-core leaves out. A model directory holds:

=====================  =========================================================
File                   Content
=====================  =========================================================
``<name>.mdu``         the master definition, ``[external forcing]
                       extForceFileNew``
``<name>_net.nc``      the UGRID mesh, ``mesh2d_node_z`` (``BedLevType = 3``) and
                       ``projected_coordinate_system``
``<name>.ext``         the new external forcing format, ``fileVersion = 3.00``
``<boundary>.pli``     the line of a water-level or a discharge boundary
``<boundary>.bc``      its levels or its discharge: one block per point of the line
``laterals.bc``        the discharge of every point source (``[Lateral]``)
``meteo.nc``           wind and air pressure (``[Spatial]`` windx, windy and
                       airpressure)
``<name>_obs.xyn``     the observation points
``ATTRIBUTION.txt``    the attribution of the inputs and of the boundaries
                       (ADR-0012)
=====================  =========================================================

Names of quantities are lower case (D-Flow FM compares some of them with lower-case
literals). HYDROLIB-core 1.6.1 writes three MDU keys that DIMRset_2027.01 lists as
deprecated (``[geometry] sigmaGrowthFactor``, ``[numerics] vertAdvTypSal`` and
``vertAdvTypTem``) and four it does not know (``[numerics] maxitverticalforester``,
``[output] waterLevelClasses``, ``waterDepthClasses`` and
``VelocityMagnitudeClasses``), which D-Flow FM reports as warnings; its models refuse
to leave them out. ``autoStart`` and the empty ``iniFieldFile`` and ``extForceFile``
are left out. The model is in UTC (``Tzone = 0``), its ``RefDate`` the day of its
start; the water starts level at ``WaterLevIni``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, NoReturn

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.attribution import ATTRIBUTION_NAME, Attribution
from hydraulik.boundary.forcing import series_on
from hydraulik.boundary.model import BoundarySet, Datum, utc_text
from hydraulik.engines.dflowfm.domain import RefinementZone, projected_crs
from hydraulik.engines.dflowfm.forcing import (
    LATERALS_BC,
    METEO_NAME,
    BoundaryPlan,
    MeteoField,
    lateral_forcing,
    line_forcing,
    model_period,
    plan_boundaries,
    write_meteo,
)
from hydraulik.engines.dflowfm.mesh import (
    BuiltMesh,
    MeshSummary,
    add_crs_variable,
    build_mesh,
    crs_attributes,
)
from hydraulik.exceptions import InvalidInputError
from hydraulik.nogat_formulas import Constant, Source, TierBSpec
from hydraulik.terrain.projection import require_true_areas

__all__ = ["TIER_B", "DflowfmInputs", "WrittenModel", "write_model"]

Float = NDArray[np.float64]

_MODEL_NAME: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,58}")
"""D-Flow FM refuses an MDU name longer than 59 characters (``setmd_ident``)."""

_MAX_TIME_STEP_S: Final = 30.0
_MAX_LEVELS: Final = 10
"""The most times the refinement may halve a base cell."""


@dataclass(frozen=True, eq=False)
class DflowfmInputs:
    """Everything a D-Flow FM 2D model is made of.

    Attributes
    ----------
    crs : str
        ``EPSG:<code>`` of a projected CRS in metres; every coordinate is in it. A
        geographic CRS is refused in H0.
    domain : tuple of (x_m, y_m)
        The outline of the model, closed or not; the mesh lies inside it.
    cell_size_m : float
        The size of the square cells of the base mesh [m], the faces outside the
        refinement zones.
    bathymetry_x_m, bathymetry_y_m, bathymetry_z_m : ndarray
        Bed-level samples [m]; ``z`` above ``bathymetry_datum``, positive up.
    bathymetry_datum : Datum or None
        The datum of the bed level; required with a water-level boundary.
    boundaries : tuple of BoundarySet
        The boundary sets (``hydraulik-boundary/1``) in the CRS of the model.
    water_level_edges : mapping of str to tuple of (x_m, y_m)
        For each water-level boundary of one place (a lone gauge), the polyline along
        which its level applies, by boundary name. A boundary of two or more places
        is its own line.
    discharge_edges : mapping of str to tuple of (x_m, y_m)
        For each discharge boundary of one place that enters across a line (a river
        at the edge of the domain), that line, on the outline of the mesh, by boundary
        name: its discharge is the discharge of the whole line (``dischargebnd``).
        Every other discharge place is a point source (a 2D lateral).
    meteo : MeteoField or None
        Wind and air pressure.
    start_s, stop_s : float or None
        The period [UTC s since 1970-01-01T00:00:00Z]; ``None`` takes the common span
        of the time-series boundaries.
    observation_points : tuple of (x_m, y_m, name)
        Points whose water level D-Flow FM writes to the history file.
    manning_n : float
        Manning's ``n`` of the whole domain [s/m^(1/3)].
    initial_water_level_m : float or None
        The water level of the whole domain at the start [m above
        ``bathymetry_datum``] (``WaterLevIni``); a face whose bed lies higher starts
        dry. ``None`` takes the mean over the water-level places of the boundaries
        (each place once) of its level at the start of the model: a time series
        interpolated linearly to the start (its gaps bridged as in the ``.bc``), a
        harmonic place its mean level ``A0``; 0 without a water-level boundary.
    map_interval_s, his_interval_s : float
        Interval of the map output and of the history output [s], whole seconds.
    holes : tuple of tuple of (x_m, y_m)
        The land inside the domain that the mesh leaves out (islands), each a ring
        inside the outline and apart from the others. A hole too small to stay open
        becomes water again (``MeshSummary.closed_loops``).
    refinement_zones : tuple of RefinementZone
        Polygons whose faces are at most their ``size_m``; they replace the
        wave-Courant refinement, so ``courant_time_s`` must then be ``None``.
    courant_time_s : float or None
        The Courant time of MeshKernel's wave-Courant refinement on the samples [s]
        (120 is a usual value); ``None``, the default, keeps the base mesh outside
        the refinement zones.
    refinement_levels : int
        How many times the wave-Courant refinement may halve a base cell; without
        ``courant_time_s`` it has no effect.
    attribution : Attribution
        The attribution of the data that made the bathymetry, the domain and the
        meteo (ADR-0012); with the attribution of the boundaries it goes to
        ``ATTRIBUTION.txt`` and :attr:`WrittenModel.attribution`.
    name : str
        The model name: ``<name>.mdu``, ``DFM_OUTPUT_<name>`` (letters, digits, ``_``
        and ``-``, at most 59 characters).
    """

    crs: str
    domain: tuple[tuple[float, float], ...]
    cell_size_m: float
    bathymetry_x_m: Float
    bathymetry_y_m: Float
    bathymetry_z_m: Float
    bathymetry_datum: Datum | None = None
    boundaries: tuple[BoundarySet, ...] = ()
    water_level_edges: Mapping[str, tuple[tuple[float, float], ...]] = field(
        default_factory=dict
    )
    discharge_edges: Mapping[str, tuple[tuple[float, float], ...]] = field(
        default_factory=dict
    )
    meteo: MeteoField | None = None
    start_s: float | None = None
    stop_s: float | None = None
    observation_points: tuple[tuple[float, float, str], ...] = ()
    manning_n: float = 0.023
    initial_water_level_m: float | None = None
    map_interval_s: float = 3600.0
    his_interval_s: float = 600.0
    holes: tuple[tuple[tuple[float, float], ...], ...] = ()
    refinement_zones: tuple[RefinementZone, ...] = ()
    courant_time_s: float | None = None
    refinement_levels: int = 3
    attribution: Attribution = Attribution()
    name: str = "model"

    def validate(self) -> None:
        """Check the values that need no library and no boundary.

        Raises
        ------
        InvalidInputError
            If the name cannot name the model (reason ``invalid_name``), a size, an
            interval, Manning's ``n`` or the initial water level is out of range
            (``out_of_range``), the domain or a hole is not a polygon
            (``invalid_domain``), a refinement zone is not one (``invalid_zone``) or
            comes with ``courant_time_s`` (``option_not_applicable``), the samples are
            not three or more finite points (``shape_mismatch``,
            ``invalid_bathymetry``) or an observation point is unnamed, named twice or
            has no coordinates (``invalid_station_name``, ``duplicate_station``).
        """
        if not _MODEL_NAME.fullmatch(self.name):
            _refuse(
                f"the model name {self.name!r} must be letters, digits, '_' and '-', "
                "at most 59 characters",
                "invalid_name",
                "name",
            )
        positive = {
            "cell_size_m": self.cell_size_m,
            "manning_n": self.manning_n,
            "map_interval_s": self.map_interval_s,
            "his_interval_s": self.his_interval_s,
        }
        if self.courant_time_s is not None:
            positive["courant_time_s"] = self.courant_time_s
        for option, value in positive.items():
            if not (math.isfinite(value) and value > 0.0):
                _refuse(
                    f"{option} must be positive, not {value}", "out_of_range", option
                )
        for option in ("map_interval_s", "his_interval_s"):
            value = positive[option]
            if value < 1.0 or value != round(value):
                _refuse(
                    f"{option} must be whole seconds, not {value}",
                    "out_of_range",
                    option,
                )
        if self.initial_water_level_m is not None and not math.isfinite(
            self.initial_water_level_m
        ):
            _refuse(
                "initial_water_level_m must be a number, not "
                f"{self.initial_water_level_m}",
                "out_of_range",
                "initial_water_level_m",
            )
        if not 0 <= self.refinement_levels <= _MAX_LEVELS:
            _refuse(
                f"refinement_levels must be 0 to {_MAX_LEVELS}, not "
                f"{self.refinement_levels}",
                "out_of_range",
                "refinement_levels",
            )
        if not _is_polygon(self.domain):
            _refuse(
                "the domain must be a polygon of three or more points with an area",
                "invalid_domain",
                "domain",
            )
        for index, hole in enumerate(self.holes):
            if not _is_polygon(hole):
                _refuse(
                    f"hole {index} must be a polygon of three or more points with an "
                    "area",
                    "invalid_domain",
                    "holes",
                    hole=index,
                )
        self._validate_zones()
        arrays = (self.bathymetry_x_m, self.bathymetry_y_m, self.bathymetry_z_m)
        if any(np.ndim(a) != 1 or np.size(a) != np.size(arrays[0]) for a in arrays):
            _refuse(
                "the bathymetry x, y and z are three 1-D arrays of one length",
                "shape_mismatch",
                "bathymetry",
            )
        if np.size(arrays[0]) < 3 or not all(np.all(np.isfinite(a)) for a in arrays):
            _refuse(
                "the bathymetry needs three or more samples, each with x, y and z",
                "invalid_bathymetry",
                "bathymetry",
            )
        names = [name for _, _, name in self.observation_points]
        for x, y, name in self.observation_points:
            if not name.strip() or any(c in name for c in "'\"\n\r") or len(name) > 255:
                _refuse(
                    f"observation point name {name!r} is empty, too long or quoted",
                    "invalid_station_name",
                    "observation_points",
                )
            if names.count(name) > 1:
                _refuse(
                    f"two observation points are called {name}",
                    "duplicate_station",
                    "observation_points",
                )
            if not (math.isfinite(x) and math.isfinite(y)):
                _refuse(
                    f"observation point {name} has no coordinates",
                    "invalid_station_name",
                    "observation_points",
                )

    def _validate_zones(self) -> None:
        for index, zone in enumerate(self.refinement_zones):
            if not _is_polygon(zone.outline):
                _refuse(
                    f"refinement zone {index} must be a polygon of three or more "
                    "points with an area",
                    "invalid_zone",
                    "refinement_zones",
                    zone=index,
                )
            size = zone.size_m
            if not (
                math.isfinite(size)
                and 0.0 < size <= self.cell_size_m
                and zone.levels(self.cell_size_m) <= _MAX_LEVELS
            ):
                _refuse(
                    f"refinement zone {index}: size_m must lie between "
                    f"{self.cell_size_m / 2**_MAX_LEVELS:g} and {self.cell_size_m:g} "
                    f"(the base cells halved at most {_MAX_LEVELS} times), not {size}",
                    "out_of_range",
                    "refinement_zones",
                    zone=index,
                )
        if self.refinement_zones and self.courant_time_s is not None:
            _refuse(
                "the refinement zones set the face sizes; set courant_time_s to None",
                "option_not_applicable",
                "courant_time_s",
            )


@dataclass(frozen=True, eq=False)
class WrittenModel:
    """What :func:`write_model` wrote.

    Attributes
    ----------
    files : mapping of str to str
        Role to file name: ``mdu``, ``net``, ``ext``, ``pli:<boundary>``,
        ``bc:<boundary>``, ``laterals``, ``meteo``, ``observations``,
        ``attribution``.
    mesh : MeshSummary
        Nodes, edges, faces and the refinement.
    start_s, stop_s : float
        The period of the model [UTC s].
    refdate_s : float
        ``RefDate`` of the MDU [UTC s].
    filled_values : mapping of str to int
        Values of each series bridged by interpolation, by ``<place>:<quantity>``.
    boundary_edges : mapping of str to int
        Edges of the outline of the mesh along each boundary line (water level or
        discharge), by boundary.
    attribution : Attribution
        The attribution of the inputs and of the boundaries, for the documents of the
        model.
    """

    files: Mapping[str, str]
    mesh: MeshSummary
    start_s: float
    stop_s: float
    refdate_s: float
    filled_values: Mapping[str, int]
    boundary_edges: Mapping[str, int]
    attribution: Attribution

    def to_dict(self) -> dict[str, Any]:
        """Return the summary as a JSON-compatible dictionary.

        Returns
        -------
        dict
            ``files``, ``mesh``, ``period`` (``start``, ``stop`` in UTC),
            ``filled_values`` (with their ``total``), ``boundary_edges``,
            ``attribution`` and ``terms_notice``.
        """
        return {
            "files": dict(self.files),
            "mesh": self.mesh.to_dict(),
            "period": {"start": utc_text(self.start_s), "stop": utc_text(self.stop_s)},
            "filled_values": {
                "total": sum(self.filled_values.values()),
                "series": dict(self.filled_values),
            },
            "boundary_edges": dict(self.boundary_edges),
            "attribution": list(self.attribution.lines),
            "terms_notice": list(self.attribution.notice),
        }


def _refuse(message: str, reason: str, option: str, **details: object) -> NoReturn:
    raise InvalidInputError(
        message, details={"option": option, **details}, reason=reason
    )


def _is_polygon(points: object) -> bool:
    """Tell whether points are three or more finite vertices around an area."""
    try:
        ring = np.asarray(points, dtype=np.float64)
    except (TypeError, ValueError):
        return False
    if ring.ndim != 2 or ring.shape[1:] != (2,) or not np.all(np.isfinite(ring)):
        return False
    x, y = ring[:, 0], ring[:, 1]
    area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    return bool(np.unique(ring, axis=0).shape[0] >= 3 and area > 0.0)


def _latitude(crs: Any, outline: Float) -> float:
    """Return the latitude of the middle of the domain, for Coriolis (``AngLat``)."""
    pyproj = require("pyproj", "dflowfm")
    centre = 0.5 * (outline.min(axis=0) + outline.max(axis=0))
    to_wgs84 = pyproj.Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    _, latitude = to_wgs84.transform(float(centre[0]), float(centre[1]))
    return round(float(latitude), 4)


def _user_step_s(map_interval_s: float, his_interval_s: float) -> float:
    """Return ``DtUser``: D-Flow FM writes its output at the end of a user step."""
    common = math.gcd(int(map_interval_s), int(his_interval_s))
    largest = min(common, int(_USER_STEP_MAX.value))
    return float(max(d for d in range(1, largest + 1) if common % d == 0))


def _initial_level(inputs: DflowfmInputs, plan: BoundaryPlan, start_s: float) -> float:
    """Return ``WaterLevIni``: the given level or the boundaries' level at the start."""
    if inputs.initial_water_level_m is not None:
        return float(inputs.initial_water_level_m)
    levels: dict[tuple[int, int], float] = {}
    for line in plan.lines:
        if line.quantity != "water_level":
            continue
        harmonics = line.source.boundary.harmonics
        for index in line.places:
            key = (id(line.source), index)
            if key in levels:
                continue
            if harmonics is not None:
                levels[key] = float(harmonics.mean_level_m[index])
            else:
                values, _ = series_on(
                    line.source, "water_level", index, np.array([start_s])
                )
                levels[key] = float(values[0])
    return math.fsum(levels.values()) / len(levels) if levels else 0.0


def _planned_files(
    name: str, inputs: DflowfmInputs, plan: BoundaryPlan, attribution: Attribution
) -> dict[str, str]:
    files = {"mdu": f"{name}.mdu", "net": f"{name}_net.nc", "ext": f"{name}.ext"}
    for line in plan.lines:
        files[f"pli:{line.boundary}"] = f"{line.boundary}.pli"
        files[f"bc:{line.boundary}"] = f"{line.boundary}.bc"
    if plan.laterals:
        files["laterals"] = LATERALS_BC
    if inputs.meteo is not None:
        files["meteo"] = METEO_NAME
    if inputs.observation_points:
        files["observations"] = f"{name}_obs.xyn"
    if attribution:
        files["attribution"] = ATTRIBUTION_NAME
    names = list(files.values())
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        _refuse(
            f"two files of the model would be called {', '.join(twice)}",
            "duplicate_output_name",
            "boundaries",
            names=twice,
        )
    return files


def _check_places(
    built: BuiltMesh, plan: BoundaryPlan, inputs: DflowfmInputs
) -> dict[str, int]:
    """Refuse point sources and stations off the mesh and lines off its outline."""
    geometry = built.geometry
    if plan.laterals:
        inside = geometry.contains(
            np.array([p.x_m for p in plan.laterals]),
            np.array([p.y_m for p in plan.laterals]),
        )
        for lateral, ok in zip(plan.laterals, inside, strict=True):
            if not ok:
                _refuse(
                    f"the point source {lateral.name} lies outside the mesh",
                    "place_outside_domain",
                    "boundaries",
                    place=lateral.name,
                )
    if inputs.observation_points:
        inside = geometry.contains(
            np.array([x for x, _, _ in inputs.observation_points]),
            np.array([y for _, y, _ in inputs.observation_points]),
        )
        for (_, _, name), ok in zip(inputs.observation_points, inside, strict=True):
            if not ok:
                _refuse(
                    f"observation point {name} lies outside the mesh",
                    "station_outside_domain",
                    "observation_points",
                    value=name,
                )
    edges: dict[str, int] = {}
    for line in plan.lines:
        count, along_m = geometry.outline_along(
            line.x_m, line.y_m, float(_EDGE_TOLERANCE.value) * inputs.cell_size_m
        )
        length_m = float(np.hypot(np.diff(line.x_m), np.diff(line.y_m)).sum())
        if along_m < float(_ALONG_OUTLINE.value) * length_m:
            raise InvalidInputError(
                f"the {line.what} line {line.boundary} runs along the outline of the "
                f"mesh for {along_m:.0f} m of its {length_m:.0f} m; D-Flow FM opens a "
                "boundary only where a line meets the outline",
                details={
                    "option": "discharge_edges"
                    if line.quantity == "discharge"
                    else "boundaries",
                    "boundary": line.boundary,
                    "along_outline_m": along_m,
                    "length_m": length_m,
                },
                hint="Draw the line (or place the gauges) on the edge of the domain.",
                reason="boundary_off_edge",
            )
        edges[line.boundary] = count
    return edges


def write_model(directory: str | Path, inputs: DflowfmInputs) -> WrittenModel:
    """Write the files of a D-Flow FM 2D model into a directory.

    Every check runs before the first file is written.

    Parameters
    ----------
    directory : str or Path
        Where the files go (created when missing; the staging directory of a build).
    inputs : DflowfmInputs
        The model.

    Returns
    -------
    WrittenModel
        The role to file name map and the summary: the mesh (nodes, edges, faces,
        refinement), the period, the bridged values and the attribution.

    Raises
    ------
    InvalidInputError
        If the inputs, the boundaries or the places break a rule (see
        :meth:`DflowfmInputs.validate`, :func:`~hydraulik.engines.dflowfm.forcing.
        plan_boundaries`, :func:`~hydraulik.engines.dflowfm.forcing.model_period`);
        the outline and the holes, or a refinement zone, are not a valid polygon
        (``invalid_domain``, ``invalid_zone``) or no whole face fits in the domain
        (``empty_domain``); a point source or a station lies off the mesh
        (``place_outside_domain``, ``station_outside_domain``) or a boundary line off
        its outline (``boundary_off_edge``).
    CalculationError
        If a link of the mesh is less orthogonal than D-Flow FM takes
        (``mesh_not_orthogonal``, :data:`~hydraulik.engines.dflowfm.mesh.MAX_COS_PHI`).
    UnsupportedError
        If the CRS is geographic (``geographic_crs_unsupported``) or not metric
        (``crs_not_supported``), distorts areas by more than 1 % (``area_distorted``),
        or a boundary holds a quantity or a constituent the
        writer cannot drive.
    MissingDependencyError
        If the extra ``dflowfm`` is not installed.
    """
    inputs.validate()
    epsg, crs = projected_crs(inputs.crs)
    outline = np.asarray(inputs.domain, dtype=np.float64)
    min_x, min_y = (float(value) for value in outline.min(axis=0))
    max_x, max_y = (float(value) for value in outline.max(axis=0))
    require_true_areas(epsg, (min_x, min_y, max_x, max_y), extra="dflowfm")
    plan = plan_boundaries(
        inputs.boundaries,
        epsg=epsg,
        bathymetry_datum=inputs.bathymetry_datum,
        water_level_edges=inputs.water_level_edges,
        discharge_edges=inputs.discharge_edges,
    )
    start_s, stop_s = model_period(plan, inputs.start_s, inputs.stop_s)
    if inputs.meteo is not None:
        inputs.meteo.validate(outline, start_s, stop_s)
    attribution = Attribution.of(inputs.attribution, plan.attribution)
    files = _planned_files(inputs.name, inputs, plan, attribution)
    built = build_mesh(
        outline,
        inputs.cell_size_m,
        (inputs.bathymetry_x_m, inputs.bathymetry_y_m, inputs.bathymetry_z_m),
        holes=[np.asarray(hole, dtype=np.float64) for hole in inputs.holes],
        zones=inputs.refinement_zones,
        courant_time_s=inputs.courant_time_s,
        levels=inputs.refinement_levels,
    )
    boundary_edges = _check_places(built, plan, inputs)
    latitude = _latitude(crs, outline)
    attributes = crs_attributes(crs, epsg)

    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    day = datetime.fromtimestamp(start_s, tz=UTC).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    refdate_s = day.timestamp()
    period = (start_s, stop_s)
    filled: dict[str, int] = {}
    ext_models = require("hydrolib.core.dflowfm.ext.models", "dflowfm")
    boundaries = []
    for line in plan.lines:
        polyfile, forcing = line_forcing(
            line, plan, period=period, refdate_s=refdate_s, filled=filled
        )
        polyfile.save(folder / files[f"pli:{line.boundary}"])
        forcing.filepath = Path(files[f"bc:{line.boundary}"])
        boundaries.append(
            ext_models.Boundary(
                quantity=line.engine_quantity,
                locationfile=Path(files[f"pli:{line.boundary}"]),
                forcingfile=forcing,
            )
        )
    laterals, _ = lateral_forcing(
        plan, period=period, refdate_s=refdate_s, filled=filled
    )
    spatial = []
    if inputs.meteo is not None:
        write_meteo(
            folder / files["meteo"],
            inputs.meteo,
            refdate_s=refdate_s,
            epsg=epsg,
            crs_attributes=attributes,
        )
        spatial = [
            ext_models.Spatial(
                quantity=quantity,
                datafile=Path(files["meteo"]),
                datafiletype="netcdf",
                interpolationmethod="linearSpaceTime",
                operand="override",
            )
            for quantity in ("windx", "windy", "airpressure")
        ]
    ext = ext_models.ExtModel(boundary=boundaries, lateral=laterals, spatial=spatial)
    ext.filepath = Path(files["ext"])
    _write_mdu(
        folder,
        files,
        inputs,
        built,
        ext,
        latitude=latitude,
        refdate=day,
        period=period,
        initial_level_m=_initial_level(inputs, plan, start_s),
    )
    add_crs_variable(
        folder / files["net"],
        epsg,
        attributes,
        stamp=("mesh2d_node_z", "mesh2d_face_z"),
    )
    if attribution:
        (folder / files["attribution"]).write_text(
            attribution.to_file(), encoding="utf-8"
        )
    return WrittenModel(
        files=MappingProxyType(files),
        mesh=built.summary,
        start_s=start_s,
        stop_s=stop_s,
        refdate_s=refdate_s,
        filled_values=MappingProxyType(filled),
        boundary_edges=MappingProxyType(boundary_edges),
        attribution=attribution,
    )


def _write_mdu(
    folder: Path,
    files: Mapping[str, str],
    inputs: DflowfmInputs,
    built: BuiltMesh,
    ext: Any,
    *,
    latitude: float,
    refdate: datetime,
    period: tuple[float, float],
    initial_level_m: float,
) -> None:
    """Assemble the MDU with HYDROLIB-core and save the model with its files."""
    mdu_models = require("hydrolib.core.dflowfm.mdu.models", "dflowfm")
    net_models = require("hydrolib.core.dflowfm.net.models", "dflowfm")
    xyn_models = require("hydrolib.core.dflowfm.xyn.models", "dflowfm")
    refdate_s = refdate.timestamp()
    user_step_s = _user_step_s(inputs.map_interval_s, inputs.his_interval_s)
    model = mdu_models.FMModel()
    model.serializer_config.skip_empty_properties = True
    model.general.autostart = None  # deprecated in DIMRset_2027.01
    netfile = net_models.NetworkModel(network=built.network)
    netfile.filepath = Path(files["net"])
    model.geometry.netfile = netfile
    model.geometry.bedlevtype = 3
    model.geometry.anglat = latitude
    model.geometry.waterlevini = initial_level_m
    model.time.refdate = int(refdate.strftime("%Y%m%d"))
    model.time.tzone = 0.0
    model.time.tunit = "S"
    model.time.tstart = period[0] - refdate_s
    model.time.tstop = period[1] - refdate_s
    model.time.dtuser = user_step_s
    model.time.dtmax = min(_MAX_TIME_STEP_S, user_step_s)
    model.physics.uniffricttype = 1
    model.physics.uniffrictcoef = inputs.manning_n
    model.external_forcing.extforcefilenew = ext
    if inputs.observation_points:
        observations = xyn_models.XYNModel(
            points=[
                xyn_models.XYNPoint(x=float(x), y=float(y), n=name)
                for x, y, name in inputs.observation_points
            ]
        )
        observations.filepath = Path(files["observations"])
        model.output.obsfile = [observations]
    model.output.hisinterval = [float(inputs.his_interval_s)]
    model.output.mapinterval = [float(inputs.map_interval_s)]
    model.output.mapformat = 4
    model.output.wrihis_waterlevel_s1 = True
    model.output.wrimap_waterlevel_s1 = True
    model.output.wrimap_waterdepth = True
    model.output.wrimap_velocity_vector = True
    model.output.wrimap_velocity_magnitude = True
    model.filepath = folder / files["mdu"]
    model.save(recurse=True)


_ADR_0017: Final = Source(
    citation="Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is "
    "refined in zones by size and keeps the faces whose centre lies in the water",
    locator="Context: the outline edges within half a cell of a line, under the half "
    "of its length that write_model asks of a water-level line",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0017-dflowfm-mesh-holes-and-zones.md",
)
_ADR_0018: Final = Source(
    citation="Hydraulik, ADR-0018: A D-Flow FM mesh never merges faces, and a model "
    "takes an initial level, a discharge across a line and the attribution of its "
    "inputs",
    locator="Decision: DflowfmInputs.initial_water_level_m is [geometry] WaterLevIni",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0018-dflowfm-models-after-the-lagoon-trials.md",
)
_MANUAL: Final = "Deltares. D-Flow Flexible Mesh User Manual, Delft3D FM Suite 2D3D"
_MANUAL_URL: Final = (
    "https://content.oss.deltares.nl/delft3dfm2d3d/D-Flow_FM_User_Manual.pdf"
)
_USER_STEP_MAX: Final = Constant(
    name="user_step_max",
    value=300.0,
    unit="s",
    source=Source(
        citation="Hydraulik, ADR-0021: the formulas of Hydraulik and their reference "
        "corpus",
        locator="Inventory, the Tier B row of the time axis: DtUser, the largest "
        "divisor up to 300 s of both output intervals",
        url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0021-formulas-and-reference-corpus.md",
    ),
)
"""The largest user time step ``DtUser`` of a model [s]."""
_EDGE_TOLERANCE: Final = Constant(
    name="edge_tolerance", value=0.5, unit="cell", source=_ADR_0017
)
"""How far the middle of an outline edge may lie from a boundary line [cells]."""
_ALONG_OUTLINE: Final = Constant(
    name="along_outline", value=0.5, unit="-", source=_ADR_0017
)
"""The share of a boundary line's length that must run along the outline."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="dflowfm_user_step",
        function="hydraulik.engines.dflowfm.model._user_step_s",
        definition="DtUser: the largest divisor, up to user_step_max, of the greatest "
        "common divisor of the map and the history output intervals (whole "
        "seconds).",
        convention="D-Flow FM writes its output at the end of a user step, so every "
        "output time is a multiple of DtUser.",
        source=Source(
            citation=_MANUAL,
            locator="the [time] keywords of the MDU: DtUser, MapInterval, HisInterval",
            url=_MANUAL_URL,
        ),
        constants=(_USER_STEP_MAX,),
    ),
    TierBSpec(
        name="dflowfm_initial_level",
        function="hydraulik.engines.dflowfm.model._initial_level",
        definition="WaterLevIni: the level given, else the mean over the places of "
        "the water-level lines of their level at the start (the mean level Z0 of a "
        "tide), else 0.",
        convention="Each place once, its gaps bridged; the mean of math.fsum over "
        "the places (CMP-3.6); 0 is D-Flow FM's default.",
        source=_ADR_0018,
    ),
    TierBSpec(
        name="dflowfm_places_on_mesh",
        function="hydraulik.engines.dflowfm.model._check_places",
        definition="A point source or a station must lie in a face of the mesh "
        "(mesh_contains); a boundary line must run along the outline, the outline "
        "edges within edge_tolerance of a cell of it adding up to along_outline of "
        "its length.",
        convention="D-Flow FM opens a boundary only where a .pli line meets the "
        "outline and would otherwise open nothing without an error.",
        source=_ADR_0017,
        constants=(_EDGE_TOLERANCE, _ALONG_OUTLINE),
    ),
    TierBSpec(
        name="dflowfm_polygon",
        function="hydraulik.engines.dflowfm.model._is_polygon",
        definition="Points are a polygon when they are three or more distinct finite "
        "vertices whose shoelace area, half the absolute sum of x_i y_(i+1) - "
        "y_i x_(i+1), is positive.",
        convention="Closed or not, in either orientation.",
        source=_ADR_0017,
    ),
    TierBSpec(
        name="dflowfm_latitude",
        function="hydraulik.engines.dflowfm.model._latitude",
        definition="AngLat: the latitude (WGS 84) of the centre of the bounding box "
        "of the domain, rounded to four decimals.",
        convention="Coriolis at one latitude for the whole model; the transform is "
        "pyproj's (delegated).",
        source=Source(
            citation=_MANUAL,
            locator="the [geometry] keyword AngLat, the latitude for Coriolis",
            url=_MANUAL_URL,
        ),
    ),
)
"""The Tier B formulas of the module: the MDU conventions and the checks of the
places (CMP-2.2)."""
