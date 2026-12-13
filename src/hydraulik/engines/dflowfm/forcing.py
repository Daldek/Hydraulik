"""Boundaries and meteo of a D-Flow FM model (``hydraulik-boundary/1`` to D-Flow FM).

A water-level boundary is the places of one ``boundary_name`` that have a water level:
two or more places are a line in the order of the file; a lone gauge needs the polyline
along which its level applies (``water_level_edges``). A discharge boundary of one place
given a polyline (``discharge_edges``, a river at the edge of the domain) is a line too,
across which the discharge of its place enters (``dischargebnd``: D-Flow FM takes the
value of a point as the discharge of the whole line and shares it among the cells of
the line by their conveyance, ``setau.f90``). Each line is a ``.pli`` with a ``.bc``
that has one block per point, ``<boundary>_0001``, ``<boundary>_0002``, ...: a time
series of ``waterlevelbnd`` or ``dischargebnd``, or the ``astronomic`` constituents
with Delft3D's names and the mean level as the component ``A0`` (DIMRset_2027.01 maps
``A0`` to a constant term: ``ec_astro.f90``, ``asc_map_components`` and ``asc``). Every
other place with a discharge is a point source: a ``[Lateral]`` with ``locationType =
2d`` and one coordinate, which D-Flow FM gives to the cell that holds the point
(``meteo1.f90``, ``selectelset_internal_nodes``), and a ``lateral_discharge`` series in
``laterals.bc``; the block has only the keys that DIMRset_2027.01 reads
(``init_lateral_forcings``), so no ``name``.

The rules every engine shares come from :mod:`hydraulik.boundary.forcing`: a quantity
the writer does not drive is refused, the water levels are of one kind and on the datum
of the bathymetry, the default period is the common span of the time series used, and a
gap inside the period is bridged by linear interpolation in time and counted. Each
series is written at the start, at each of its own instants inside the period and at the
stop, which linear interpolation reproduces exactly. Wind and air pressure go to
``meteo.nc`` on their regular grid, read by three ``[Spatial]`` blocks.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, NoReturn

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.attribution import Attribution
from hydraulik.boundary.forcing import (
    BoundaryFile,
    check_datums,
    check_period,
    common_span,
    refuse_quantities,
    series_on,
    time_axis,
    water_level_kind,
)
from hydraulik.boundary.model import BoundarySet, Datum, utc_text
from hydraulik.engines.dflowfm.mesh import CRS_VARIABLE
from hydraulik.engines.tide import delft3d_names
from hydraulik.exceptions import InvalidInputError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = [
    "DRIVEN_QUANTITIES",
    "TIER_B",
    "BoundaryLine",
    "BoundaryPlan",
    "MeteoField",
    "PointSource",
    "bc_time_unit",
    "lateral_forcing",
    "line_forcing",
    "model_period",
    "plan_boundaries",
    "write_meteo",
]

Float = NDArray[np.float64]

DRIVEN_QUANTITIES: Final = ("water_level", "discharge")
"""The quantities of the contract that the D-Flow FM writer drives."""

LATERALS_BC: Final = "laterals.bc"
"""The forcing file of every point source."""

METEO_NAME: Final = "meteo.nc"
"""The file of the wind and air pressure."""

_NAME: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_ENGINE: Final = "D-Flow FM"
_LINE_QUANTITIES: Final = {
    "water_level": ("waterlevelbnd", "m", "water-level"),
    "discharge": ("dischargebnd", "m3/s", "discharge"),
}
"""The D-Flow FM quantity, its unit and the word for the messages of a boundary line
of each quantity of the contract."""


@dataclass(frozen=True, eq=False)
class MeteoField:
    """Wind and air pressure on a regular grid in the CRS of the model.

    Attributes
    ----------
    x_m, y_m : ndarray
        The grid lines [m], each strictly increasing, at least two.
    times_s : ndarray
        UTC instants [s since 1970-01-01T00:00:00Z], strictly increasing.
    wind_east_ms, wind_north_ms : ndarray
        Eastward and northward wind 10 m above the surface [m/s], shape
        ``(times, y, x)``. A Cartesian D-Flow FM model applies them along its x and
        y axes.
    air_pressure_pa : ndarray
        Air pressure at the surface [Pa], same shape.
    """

    x_m: Float
    y_m: Float
    times_s: Float
    wind_east_ms: Float
    wind_north_ms: Float
    air_pressure_pa: Float

    def validate(self, domain: Float, start_s: float, stop_s: float) -> None:
        """Check the field against the domain and the period of the model.

        Parameters
        ----------
        domain : ndarray
            The outline of the model, shape ``(vertices, 2)`` [m].
        start_s, stop_s : float
            The period of the model [UTC s].

        Raises
        ------
        InvalidInputError
            If an axis is not strictly increasing, an array has the wrong shape or a
            missing value (reasons ``invalid_meteo``, ``shape_mismatch``), or the grid
            or the times do not cover the domain or the period (``out_of_range``).
        """
        for option, axis in (
            ("x_m", self.x_m),
            ("y_m", self.y_m),
            ("times_s", self.times_s),
        ):
            values = np.asarray(axis, dtype=np.float64)
            if (
                values.ndim != 1
                or values.size < 2
                or not np.all(np.isfinite(values))
                or np.any(np.diff(values) <= 0.0)
            ):
                _refuse(
                    f"meteo {option} must hold at least two increasing values",
                    "invalid_meteo",
                    option=f"meteo.{option}",
                )
        shape = (self.times_s.size, self.y_m.size, self.x_m.size)
        for option, field in (
            ("wind_east_ms", self.wind_east_ms),
            ("wind_north_ms", self.wind_north_ms),
            ("air_pressure_pa", self.air_pressure_pa),
        ):
            if field.shape != shape:
                _refuse(
                    f"meteo {option} has the shape {field.shape}, the times and the "
                    f"grid give {shape}",
                    "shape_mismatch",
                    option=f"meteo.{option}",
                )
            if not np.all(np.isfinite(field)):
                _refuse(
                    f"meteo {option} has a missing value",
                    "invalid_meteo",
                    option=f"meteo.{option}",
                )
        west, south = domain.min(axis=0)
        east, north = domain.max(axis=0)
        if (
            self.x_m[0] > west
            or self.x_m[-1] < east
            or self.y_m[0] > south
            or self.y_m[-1] < north
        ):
            _refuse(
                "the meteo grid does not cover the domain",
                "out_of_range",
                option="meteo",
                hint="Give a grid that reaches beyond every side of the domain.",
            )
        if self.times_s[0] > start_s or self.times_s[-1] < stop_s:
            _refuse(
                f"the meteo times ({utc_text(self.times_s[0])} to "
                f"{utc_text(self.times_s[-1])}) do not cover the period of the model "
                f"({utc_text(start_s)} to {utc_text(stop_s)})",
                "out_of_range",
                option="meteo.times_s",
            )


@dataclass(frozen=True, eq=False)
class BoundaryLine:
    """An open boundary on a polyline, with a water level or a discharge at each point.

    Attributes
    ----------
    boundary : str
        The boundary name, the label of the ``.pli`` and the stem of its files.
    quantity : str
        ``water_level`` or ``discharge`` (the discharge of the whole line).
    x_m, y_m : ndarray
        The points of the line [m].
    source : BoundaryFile
        The set that holds the series or the constituents.
    places : tuple of int
        For each point, the place of ``source`` whose value it takes (a lone place
        gives its value to every point of its edge).
    """

    boundary: str
    quantity: str
    x_m: Float
    y_m: Float
    source: BoundaryFile
    places: tuple[int, ...]

    @property
    def engine_quantity(self) -> str:
        """str: the quantity of the ``[Boundary]`` block and the ``.bc`` series."""
        return _LINE_QUANTITIES[self.quantity][0]

    @property
    def engine_unit(self) -> str:
        """str: the unit of the ``.bc`` series."""
        return _LINE_QUANTITIES[self.quantity][1]

    @property
    def what(self) -> str:
        """str: ``water-level`` or ``discharge``, for the messages."""
        return _LINE_QUANTITIES[self.quantity][2]


@dataclass(frozen=True, eq=False)
class PointSource:
    """A discharge place, written as a 2D lateral.

    Attributes
    ----------
    name : str
        The place name, the ``id`` of the lateral and the name of its forcing block.
    x_m, y_m : float
        Where the discharge enters [m].
    source : BoundaryFile
        The set that holds the discharge.
    place : int
        The position of the place in ``source``.
    """

    name: str
    x_m: float
    y_m: float
    source: BoundaryFile
    place: int


@dataclass(frozen=True, eq=False)
class BoundaryPlan:
    """What the boundary sets of a model become.

    Attributes
    ----------
    files : tuple of BoundaryFile
        The sets, labelled ``boundary set <n> (<title>)`` for the messages.
    lines : tuple of BoundaryLine
        The open boundaries on lines: water levels and discharges.
    laterals : tuple of PointSource
        The point sources.
    water_level_kind : str or None
        ``timeSeries`` or ``harmonic``; ``None`` without a water level.
    constituents : mapping of str to tuple of str
        Delft3D's names of the constituents of each harmonic line, by boundary.
    attribution : Attribution
        The lines of every set, merged.
    """

    files: tuple[BoundaryFile, ...]
    lines: tuple[BoundaryLine, ...]
    laterals: tuple[PointSource, ...]
    water_level_kind: str | None
    constituents: Mapping[str, tuple[str, ...]]
    attribution: Attribution


def _refuse(
    message: str,
    reason: str,
    *,
    option: str | None = None,
    hint: str | None = None,
    **details: object,
) -> NoReturn:
    body: dict[str, object] = dict(details)
    if option is not None:
        body["option"] = option
    raise InvalidInputError(message, details=body, hint=hint, reason=reason)


def _epsg(crs: str) -> int:
    return int(crs.split(":", 1)[1])


def _check_name(name: str, what: str) -> None:
    if not _NAME.fullmatch(name):
        _refuse(
            f"the {what} name {name!r} cannot name D-Flow FM files: use letters, "
            "digits, '_', '-' and '.'",
            "invalid_name",
            option=what,
            value=name,
        )


def _polyline(points: Sequence[tuple[float, float]], option: str, value: str) -> Float:
    line = np.asarray(points, dtype=np.float64)
    if (
        line.ndim != 2
        or line.shape[0] < 2
        or line.shape[1] != 2
        or not np.all(np.isfinite(line))
        or np.any(np.all(np.diff(line, axis=0) == 0.0, axis=1))
    ):
        _refuse(
            f"the line of {value} needs two or more points, no two in a row the same",
            "invalid_boundary_line",
            option=option,
            value=value,
        )
    return line


def plan_boundaries(
    boundaries: Sequence[BoundarySet],
    *,
    epsg: int,
    bathymetry_datum: Datum | None,
    water_level_edges: Mapping[str, Sequence[tuple[float, float]]],
    discharge_edges: Mapping[str, Sequence[tuple[float, float]]],
) -> BoundaryPlan:
    """Check the boundary sets of a model and sort them into lines and laterals.

    Parameters
    ----------
    boundaries : sequence of BoundarySet
        The sets, each validated here.
    epsg : int
        The EPSG code of the model; every set is in it.
    bathymetry_datum : Datum or None
        The datum of the bed level.
    water_level_edges : mapping of str to sequence of (x_m, y_m)
        The edge of each water-level boundary of one place, by boundary name.
    discharge_edges : mapping of str to sequence of (x_m, y_m)
        The line across which the discharge of a discharge boundary of one place
        enters, by boundary name; the other discharge places are point sources.

    Returns
    -------
    BoundaryPlan
        The boundary lines, the point sources and the attribution.

    Raises
    ------
    InvalidInputError
        If a set breaks the contract or is in another CRS (``crs_mismatch``); the
        rules of :mod:`hydraulik.boundary.forcing` are broken (``datum_missing``,
        ``datum_mismatch``, ``mixed_water_level_kinds``); a place has a water level
        and a discharge (``mixed_place_quantities``); a name cannot name a file
        (``invalid_name``) or is used twice (``duplicate_boundary_name``,
        ``duplicate_place``); a lone gauge has no edge (``edge_missing``); an edge is
        given for a boundary that is not a water-level boundary (or a discharge
        boundary) of one place (``option_not_applicable``); a line has fewer than two
        distinct points (``invalid_boundary_line``).
    UnsupportedError
        If a set holds a quantity the writer does not drive
        (``boundary_quantity_unsupported``) or a constituent that Delft3D's table
        does not have (``constituent_unsupported``).
    """
    files = tuple(
        BoundaryFile(
            f"boundary set {number}" + (f" ({set_.title})" if set_.title else ""), set_
        )
        for number, set_ in enumerate(boundaries, start=1)
    )
    for item in files:
        item.boundary.validate()
        if _epsg(item.boundary.crs) != epsg:
            _refuse(
                f"{item.path} is in {item.boundary.crs}, the model in EPSG:{epsg}",
                "crs_mismatch",
                option="boundaries",
                hint="Write the boundary in the CRS of the model.",
            )
    refuse_quantities(files, DRIVEN_QUANTITIES, engine=_ENGINE)
    kind = water_level_kind(files)
    check_datums(files, bathymetry_datum, option="bathymetry_datum")
    groups: dict[str, tuple[BoundaryFile, list[int]]] = {}
    flows: dict[str, tuple[BoundaryFile, list[int]]] = {}
    laterals: list[PointSource] = []
    constituents: dict[str, tuple[str, ...]] = {}

    def claim(name: str) -> None:
        _check_name(name, "boundary")
        if name in groups or name in flows:
            _refuse(
                f"two boundaries are called {name}",
                "duplicate_boundary_name",
                option="boundaries",
                boundary=name,
            )

    for item in files:
        boundary = item.boundary
        levels: list[int] = []
        own_flows: dict[str, list[int]] = {}
        for index, place in enumerate(boundary.places):
            taken = boundary.quantities_at(index)
            if "water_level" in taken and "discharge" in taken:
                _refuse(
                    f"the place {place.name} has a water level and a discharge; a "
                    "place is either a point of a water-level line or a point source",
                    "mixed_place_quantities",
                    option="boundaries",
                    place=place.name,
                )
            if "water_level" in taken:
                levels.append(index)
            elif "discharge" in taken and place.boundary in discharge_edges:
                own_flows.setdefault(place.boundary, []).append(index)
            elif "discharge" in taken:
                _check_name(place.name, "place")
                if any(source.name == place.name for source in laterals):
                    _refuse(
                        f"two point sources are called {place.name}",
                        "duplicate_place",
                        option="boundaries",
                        place=place.name,
                    )
                laterals.append(PointSource(place.name, place.x, place.y, item, index))
        names: tuple[str, ...] = ()
        if levels and boundary.harmonics is not None:
            names = delft3d_names(boundary.harmonics.constituents, engine=_ENGINE)
        own: dict[str, list[int]] = {}
        for index in levels:
            own.setdefault(boundary.places[index].boundary, []).append(index)
        for name, indices in own.items():
            claim(name)
            groups[name] = (item, indices)
            if boundary.harmonics is not None:
                constituents[name] = names
        for name, indices in own_flows.items():
            if len(indices) > 1:
                _refuse(
                    f"an edge is given for {name}, a discharge boundary of "
                    f"{len(indices)} places; only one place enters across a line",
                    "option_not_applicable",
                    option="discharge_edges",
                    boundary=name,
                )
            claim(name)
            flows[name] = (item, indices)
    for option, edges, found in (
        ("water_level_edges", water_level_edges, groups),
        ("discharge_edges", discharge_edges, flows),
    ):
        what = "water-level" if option == "water_level_edges" else "discharge"
        for name in edges:
            if name not in found or len(found[name][1]) > 1:
                _refuse(
                    f"an edge is given for {name}, which is not a {what} boundary of "
                    "one place",
                    "option_not_applicable",
                    option=option,
                    boundary=name,
                )
    lines: list[BoundaryLine] = []
    for name, (item, indices) in groups.items():
        if len(indices) == 1:
            if name not in water_level_edges:
                _refuse(
                    f"the water-level boundary {name} is one gauge; give the edge "
                    "along which its level applies",
                    "edge_missing",
                    option="water_level_edges",
                    boundary=name,
                )
            edge = _polyline(water_level_edges[name], "water_level_edges", name)
            places = tuple(indices * edge.shape[0])
        else:
            edge = _polyline(
                [
                    (item.boundary.places[i].x, item.boundary.places[i].y)
                    for i in indices
                ],
                "boundaries",
                name,
            )
            places = tuple(indices)
        lines.append(
            BoundaryLine(name, "water_level", edge[:, 0], edge[:, 1], item, places)
        )
    for name, (item, indices) in flows.items():
        edge = _polyline(discharge_edges[name], "discharge_edges", name)
        lines.append(
            BoundaryLine(
                name,
                "discharge",
                edge[:, 0],
                edge[:, 1],
                item,
                tuple(indices * edge.shape[0]),
            )
        )
    return BoundaryPlan(
        files=files,
        lines=tuple(lines),
        laterals=tuple(laterals),
        water_level_kind=kind,
        constituents=constituents,
        attribution=Attribution.of(*(b.attribution for b in boundaries)),
    )


def model_period(
    plan: BoundaryPlan, start_s: float | None, stop_s: float | None
) -> tuple[float, float]:
    """Return the period of the model.

    The default is the common span of the time series the model uses
    (:func:`~hydraulik.boundary.forcing.common_span`); a start or a stop given
    explicitly must lie in it (:func:`~hydraulik.boundary.forcing.check_period`).

    Parameters
    ----------
    plan : BoundaryPlan
        The boundaries.
    start_s, stop_s : float or None
        The period asked for [UTC s]; ``None`` takes the common span.

    Returns
    -------
    tuple of float
        Start and stop [UTC s].

    Raises
    ------
    InvalidInputError
        If the series have no common span (reason ``no_common_period``), a model
        without time series has no explicit start and stop (``missing_option``), or
        the start or stop is not a number, lies outside the span or the start is not
        before the stop (``out_of_range``).
    """
    for option, value in (("start_s", start_s), ("stop_s", stop_s)):
        if value is not None and not np.isfinite(value):
            _refuse(f"{option} is not a number", "out_of_range", option=option)
    span = common_span(plan.files)
    if span is None and (start_s is None or stop_s is None):
        _refuse(
            "a model without time-series boundaries needs an explicit start and stop",
            "missing_option",
            option="start_s" if start_s is None else "stop_s",
        )
    start = span[0] if start_s is None and span is not None else start_s
    stop = span[1] if stop_s is None and span is not None else stop_s
    assert start is not None and stop is not None
    check_period(span, start, stop)
    return start, stop


def bc_time_unit(refdate_s: float) -> str:
    """Return the unit of the time column of a ``.bc`` file, from the model's date.

    Parameters
    ----------
    refdate_s : float
        ``RefDate`` of the model [UTC s], a midnight.

    Returns
    -------
    str
        For example ``seconds since 2026-01-01 00:00:00 +00:00``.
    """
    day = datetime.fromtimestamp(refdate_s, tz=UTC)
    return f"seconds since {day:%Y-%m-%d} 00:00:00 +00:00"


def _hydrolib() -> tuple[Any, Any, Any]:
    bc = require("hydrolib.core.dflowfm.bc.models", "dflowfm")
    ext = require("hydrolib.core.dflowfm.ext.models", "dflowfm")
    poly = require("hydrolib.core.dflowfm.polyfile.models", "dflowfm")
    return bc, ext, poly


def line_forcing(
    line: BoundaryLine,
    plan: BoundaryPlan,
    *,
    period: tuple[float, float],
    refdate_s: float,
    filled: dict[str, int],
) -> tuple[Any, Any]:
    """Return the ``.pli`` and the ``.bc`` of a boundary line.

    Parameters
    ----------
    line : BoundaryLine
        The line.
    plan : BoundaryPlan
        The plan it belongs to (kind and constituents).
    period : tuple of float
        Start and stop of the model [UTC s].
    refdate_s : float
        ``RefDate`` of the model [UTC s].
    filled : dict
        Counts of filled values by ``<place>:<quantity>``, updated here.

    Returns
    -------
    tuple
        The HYDROLIB-core ``PolyFile`` and ``ForcingModel`` (without file paths).
    """
    bc, _, poly = _hydrolib()
    points = [
        poly.Point(x=float(x), y=float(y), data=[])
        for x, y in zip(line.x_m, line.y_m, strict=True)
    ]
    polyfile = poly.PolyFile(
        objects=[
            poly.PolyObject(
                metadata=poly.Metadata(
                    name=line.boundary, n_rows=len(points), n_columns=2
                ),
                points=points,
            )
        ]
    )
    blocks = []
    unit = bc_time_unit(refdate_s)
    harmonics = line.source.boundary.harmonics
    axis = time_axis((line.source,), line.quantity, *period)
    for number, index in enumerate(line.places, start=1):
        name = f"{line.boundary}_{number:04d}"
        if harmonics is not None:
            rows: list[list[str | float]] = [
                ["A0", float(harmonics.mean_level_m[index]), 0.0]
            ]
            rows += [
                [component, float(amplitude), float(phase)]
                for component, amplitude, phase in zip(
                    plan.constituents[line.boundary],
                    harmonics.amplitude_m[index],
                    harmonics.phase_deg[index],
                    strict=True,
                )
            ]
            blocks.append(
                bc.Astronomic(
                    name=name,
                    function="astronomic",
                    quantityunitpair=[
                        bc.QuantityUnitPair(quantity="astronomic component", unit="-"),
                        bc.QuantityUnitPair(
                            quantity="waterlevelbnd amplitude", unit="m"
                        ),
                        bc.QuantityUnitPair(quantity="waterlevelbnd phase", unit="deg"),
                    ],
                    datablock=rows,
                )
            )
            continue
        values, count = series_on(line.source, line.quantity, index, axis)
        filled[f"{line.source.boundary.places[index].name}:{line.quantity}"] = count
        blocks.append(
            bc.TimeSeries(
                name=name,
                function="timeseries",
                timeinterpolation="linear",
                quantityunitpair=[
                    bc.QuantityUnitPair(quantity="time", unit=unit),
                    bc.QuantityUnitPair(
                        quantity=line.engine_quantity, unit=line.engine_unit
                    ),
                ],
                datablock=[
                    [float(t - refdate_s), float(v)]
                    for t, v in zip(axis, values, strict=True)
                ],
            )
        )
    return polyfile, bc.ForcingModel(forcing=blocks)


def lateral_forcing(
    plan: BoundaryPlan,
    *,
    period: tuple[float, float],
    refdate_s: float,
    filled: dict[str, int],
) -> tuple[list[Any], Any]:
    """Return the ``[Lateral]`` blocks of the point sources and their ``.bc``.

    Parameters
    ----------
    plan : BoundaryPlan
        The boundaries.
    period : tuple of float
        Start and stop of the model [UTC s].
    refdate_s : float
        ``RefDate`` of the model [UTC s].
    filled : dict
        Counts of filled values by ``<place>:<quantity>``, updated here.

    Returns
    -------
    tuple
        The HYDROLIB-core ``Lateral`` blocks and the ``ForcingModel`` of
        :data:`LATERALS_BC`; no blocks without point sources.
    """
    bc, ext, _ = _hydrolib()
    unit = bc_time_unit(refdate_s)
    blocks = []
    for lateral in plan.laterals:
        axis = time_axis((lateral.source,), "discharge", *period)
        values, count = series_on(lateral.source, "discharge", lateral.place, axis)
        filled[f"{lateral.name}:discharge"] = count
        blocks.append(
            bc.TimeSeries(
                name=lateral.name,
                function="timeseries",
                timeinterpolation="linear",
                quantityunitpair=[
                    bc.QuantityUnitPair(quantity="time", unit=unit),
                    bc.QuantityUnitPair(quantity="lateral_discharge", unit="m3/s"),
                ],
                datablock=[
                    [float(t - refdate_s), float(v)]
                    for t, v in zip(axis, values, strict=True)
                ],
            )
        )
    forcing = bc.ForcingModel(forcing=blocks)
    forcing.filepath = Path(LATERALS_BC)
    laterals = [
        ext.Lateral(
            id=lateral.name,
            locationtype="2d",
            numcoordinates=1,
            xcoordinates=[float(lateral.x_m)],
            ycoordinates=[float(lateral.y_m)],
            discharge=forcing,
        )
        for lateral in plan.laterals
    ]
    return laterals, forcing


def write_meteo(
    path: Path,
    meteo: MeteoField,
    *,
    refdate_s: float,
    epsg: int,
    crs_attributes: dict[str, Any],
) -> None:
    """Write wind and air pressure as CF NetCDF on their regular grid.

    D-Flow FM's EC module finds the grid by ``units = m`` with ``axis`` X and Y (or
    the standard names ``projection_x_coordinate`` and ``projection_y_coordinate``),
    the time by ``<unit> since``, and each field by its standard name
    (``eastward_wind``, ``northward_wind``, ``air_pressure``).

    Parameters
    ----------
    path : Path
        The file to write.
    meteo : MeteoField
        The fields.
    refdate_s : float
        ``RefDate`` of the model [UTC s]; the times count from it.
    epsg : int
        The EPSG code of the model.
    crs_attributes : dict
        The attributes of the grid mapping variable.
    """
    netcdf4 = require("netCDF4", "dflowfm")
    with netcdf4.Dataset(path, "w", format="NETCDF4") as dataset:
        dataset.Conventions = "CF-1.8"
        dataset.title = "wind and air pressure of a D-Flow FM model (Hydraulik)"
        dataset.createDimension("time", None)
        dataset.createDimension("y", meteo.y_m.size)
        dataset.createDimension("x", meteo.x_m.size)
        time = dataset.createVariable("time", "f8", ("time",))
        time.setncatts(
            {
                "standard_name": "time",
                "units": bc_time_unit(refdate_s),
                "calendar": "standard",
                "axis": "T",
            }
        )
        time[:] = meteo.times_s - refdate_s
        for name, values, axis in (("x", meteo.x_m, "X"), ("y", meteo.y_m, "Y")):
            variable = dataset.createVariable(name, "f8", (name,))
            variable.setncatts(
                {
                    "standard_name": f"projection_{name}_coordinate",
                    "units": "m",
                    "axis": axis,
                }
            )
            variable[:] = values
        crs = dataset.createVariable(CRS_VARIABLE, "i4", ())
        crs.setncatts(crs_attributes)
        crs.assignValue(np.int32(epsg))
        for name, units, field in (
            ("eastward_wind", "m s-1", meteo.wind_east_ms),
            ("northward_wind", "m s-1", meteo.wind_north_ms),
            ("air_pressure", "Pa", meteo.air_pressure_pa),
        ):
            variable = dataset.createVariable(
                name, "f4", ("time", "y", "x"), zlib=True, fill_value=np.float32(-999.0)
            )
            variable.setncatts(
                {"standard_name": name, "units": units, "grid_mapping": CRS_VARIABLE}
            )
            variable[:] = np.asarray(field, dtype=np.float32)


_ADR_0016: Final = Source(
    citation="Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core "
    "and MeshKernel from hydraulik-boundary/1, run with three checks and read per face",
    locator="Decision: write_model, RefDate and the times of .bc and meteo.nc",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0016-dflowfm-model-files.md",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="dflowfm_model_period",
        function="hydraulik.engines.dflowfm.forcing.model_period",
        definition="The period of a D-Flow FM model: the start and the stop given, "
        "else the common span of the time series it uses (boundary_common_span).",
        convention="UTC seconds; a start or a stop given must lie in the span; a "
        "model without time series needs both.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_time_unit",
        function="hydraulik.engines.dflowfm.forcing.bc_time_unit",
        definition="The unit of the time of a .bc file and of meteo.nc: seconds since "
        "the midnight of RefDate, +00:00.",
        convention="RefDate is the UTC day of the start and Tzone = 0.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_line_forcing",
        function="hydraulik.engines.dflowfm.forcing.line_forcing",
        definition="The .bc block of each point of a boundary line: a time series on "
        "the line's time axis in seconds from RefDate, gaps bridged and counted; a "
        "tide as an astronomic block with the mean level Z0 as A0.",
        convention="Linear interpolation in time (timeinterpolation linear); A0 is the "
        "constant term of the astronomic forcing, amplitude Z0 and phase 0.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_lateral_forcing",
        function="hydraulik.engines.dflowfm.forcing.lateral_forcing",
        definition="The lateral_discharge of each point source in m3/s on its time "
        "axis, in seconds from RefDate, gaps bridged and counted.",
        convention="A 2D lateral of one coordinate, the counterpart of a SFINCS "
        "discharge point; linear interpolation in time.",
        source=_ADR_0016,
    ),
    TierBSpec(
        name="dflowfm_meteo_times",
        function="hydraulik.engines.dflowfm.forcing.write_meteo",
        definition="The times of the wind and pressure fields of meteo.nc, in seconds "
        "from RefDate.",
        convention="CF time with the standard calendar; the fields keep their values "
        "(m s-1, Pa), written as float32 with the fill value -999.",
        source=_ADR_0016,
    ),
)
"""The Tier B formulas of the module: the period and the times of the forcing
(CMP-2.2)."""
