"""Building the inputs of a SFINCS model from rasters the user supplies (ADR-0004).

The first step of ``model build``: the user brings a terrain (GeoTIFFs), optionally a
Manning raster and a curve-number raster (or the SCS retention ``S`` in mm), a design
rain or the boundaries of ``hydraulik-boundary/1`` (or both) and, where the water
leaves, an outlet; this module puts them on one grid and fills
:class:`~hydraulik.engines.sfincs.model.ModelInputs`, which
:func:`~hydraulik.engines.sfincs.model.write_model` turns into files. Nothing is guessed
about land cover here: where a raster does not cover the domain the build says so
(an error for the terrain and the roughness, a warning for the curve number).

The domain is, in this order: the polygon of ``geometry``, the rectangle of ``bbox``,
or every cell where the terrain has data. A polygon or a rectangle must lie within the
terrain: a cell of the domain without elevation is an error, not a hole.

The period of the model (:func:`model_period`) starts at ``start``, at the start of the
common span of the time-series boundaries, or at :data:`DEFAULT_START` when there is
neither; it ends at ``stop``, at the end of that span, or, without a time series, at
the end of the rain plus the recession. ``tref`` and ``tstart`` of SFINCS are the
start, so the rain starts with the model.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.boundary.forcing import BoundaryFile, check_period, common_span
from hydraulik.boundary.model import Datum, utc_seconds, utc_text
from hydraulik.data.names import decimal_year, height_system
from hydraulik.data.tables import RainTable, read_rain_table, read_station_table
from hydraulik.documents import notice
from hydraulik.engines.sfincs.boundary import (
    SfincsForcing,
    WaterLevelForcing,
    forcing_from_boundaries,
)
from hydraulik.engines.sfincs.model import (
    ModelInputs,
    RegularGrid,
    next_to,
    precip_breakpoints,
)
from hydraulik.exceptions import InputDataError, InvalidInputError
from hydraulik.model.classes import COVER_VERSION, HSG_LETTERS, load_classes
from hydraulik.model.landcover import (
    CLASS_VALUES,
    RAISE,
    WETLAND_LAYER,
    LandCoverResult,
    build_landcover,
    raised_elevation,
    wetland_cells,
)
from hydraulik.model.options import (
    CURVE_NUMBER_RASTER,
    DEFAULT_MANNING,
    DEFAULT_RECESSION_MIN,
    DEFAULT_START,
    MANNING_RASTER,
    BuildOptions,
)
from hydraulik.model.scs import RETENTION, curve_number_from_retention, retention_in
from hydraulik.nogat_formulas import Source, TierBSpec, convert
from hydraulik.terrain.grid import (
    Extent,
    Resampled,
    edge_cells,
    grid_for_extent,
    model_epsg,
    polygon_mask,
    raster_extent,
    raster_height_system,
    read_geometry,
    read_layer,
    resample_codes,
    resample_elevation,
    resample_raster,
)
from hydraulik.terrain.projection import AreaScale, require_true_areas

__all__ = [
    "TIER_B",
    "BuiltModel",
    "Period",
    "build_inputs",
    "model_period",
    "plan_grid",
    "terrain_datum",
]

Float = NDArray[np.float64]
Bool = NDArray[np.bool_]

SECTION_SHIFT: Final = (0.13, 0.07)
"""How far a cross-section is moved east and north, in cells."""

SECTION_STEPS: Final = ((0, 0), (1, 1), (1, 0), (0, 1), (2, 1), (1, 2))
"""How much further it may be moved east and north, in steps of the 4-byte numbers that
SFINCS keeps its coordinates in: 0.03 m in PL-1992, 0.5 m in PL-2000."""

SECTION_FACES: Final = 1000
"""The faces of cells SFINCS v2.4.1 holds for one cross-section
(``sfincs_crosssections.f90``, ``crs_uv_index``); it does not check the number."""


@dataclass(frozen=True)
class BuiltModel:
    """The inputs of the model and what was done to make them.

    Attributes
    ----------
    inputs : ModelInputs
        Ready for :func:`~hydraulik.engines.sfincs.model.write_model`.
    report : dict
        The body of the ``hydraulik-model/1`` document: ``grid``, ``domain``,
        ``elevation``, ``roughness``, ``infiltration``, ``rain``, ``outlet``,
        ``observation_points``, ``landcover`` and ``boundary``.
    notices : list of dict
        Notices for the result: defaults that were applied and gaps that were found.
    rasters : dict
        File name to ``(values, tags)`` of the rasters that go beside the model files
        (:data:`~hydraulik.model.options.MANNING_RASTER` and, with a soil group,
        :data:`~hydraulik.model.options.CURVE_NUMBER_RASTER`); empty without the land
        cover.
    """

    inputs: ModelInputs
    report: dict[str, Any]
    notices: list[dict[str, str]]
    rasters: dict[str, tuple[Float, dict[str, str]]]


@dataclass(frozen=True)
class Period:
    """The period of a model.

    Attributes
    ----------
    start_s, stop_s : float
        Its start (``tref`` and ``tstart``) and its end [UTC s], whole seconds.
    start_default : bool
        True when nothing chose the start and it is :data:`DEFAULT_START`.
    """

    start_s: float
    stop_s: float
    start_default: bool = False

    @property
    def tstop_s(self) -> float:
        """float: the length of the run [s], ``tstop`` from ``tref``."""
        return self.stop_s - self.start_s

    @property
    def tref(self) -> datetime:
        """datetime: the start as a UTC instant."""
        return datetime.fromtimestamp(self.start_s, UTC)


def _heights(datum: Datum | None) -> dict[str, str | float | None]:
    """Return ``vertical_crs`` and ``vertical_epoch`` of a document (DAT-5.2)."""
    if datum is None:
        return {"vertical_crs": None, "vertical_epoch": None}
    return {
        "vertical_crs": height_system(datum.name),
        "vertical_epoch": decimal_year(datum.epoch),
    }


def terrain_datum(options: BuildOptions) -> Datum | None:
    """Return the datum of the terrain, ``None`` when it was not stated.

    Parameters
    ----------
    options : BuildOptions
        The request; ``datum_name`` and ``datum_epoch`` come together.

    Returns
    -------
    Datum or None
        The datum.
    """
    if options.datum_name is None or options.datum_epoch is None:
        return None
    return Datum(options.datum_name, options.datum_epoch)


def _check_heights(options: BuildOptions) -> None:
    """Refuse elevation rasters of two systems of heights (Nogat DAT-5.2).

    A raster that names its system in its CRS must agree with the others that do, and
    with the datum of the terrain when it is stated. One that names none passes: its
    system is not known.
    """
    stated = terrain_datum(options)
    first = None if stated is None else (height_system(stated.name), "--datum-name")
    for path in options.dem:
        system = raster_height_system(path)
        if system is None:
            continue
        if first is None:
            first = (system, path.name)
        elif system != first[0]:
            raise InvalidInputError(
                f"the heights of {path.name} are in {system}, those of {first[1]} in "
                f"{first[0]}",
                details={
                    "option": "dem_file",
                    "path": str(path),
                    "datums": [first[0], system],
                },
                hint="Convert the rasters to one system of heights; Hydraulik never "
                "joins two.",
                reason="datum_mismatch",
            )


def model_period(
    options: BuildOptions, files: Sequence[BoundaryFile], rain: RainTable | None
) -> Period:
    """Return the period of the model.

    The start is ``start``, else the start of the common span of the time-series
    boundaries, else :data:`DEFAULT_START`. The end is ``stop``, else the end of that
    span, else the end of the rain plus ``recession_min`` (60 min by default). A start
    is rounded up and an end down to whole seconds.

    Parameters
    ----------
    options : BuildOptions
        The request.
    files : sequence of BoundaryFile
        The boundaries that were read.
    rain : RainTable or None
        The rain table, which starts with the model.

    Returns
    -------
    Period
        The start and the end [UTC s].

    Raises
    ------
    InvalidInputError
        If ``start`` or ``stop`` is not an ISO 8601 instant with a time zone
        (``invalid_time``), the period is empty, lies outside the common span of the
        time series or is shorter than the rain (``out_of_range``), the series have no
        common span (``no_common_period``), a harmonic boundary without rain has no
        ``stop`` (``missing_option``), or ``recession_min`` is given while the time
        series set the end (``option_not_applicable``).
    """
    span = common_span(files)
    if span is not None and options.recession_min is not None:
        raise InvalidInputError(
            "--recession-min: the time series of the boundaries set the end of the "
            "model",
            details={"option": "recession_min"},
            hint="Give --end to end the model before the end of the series.",
            reason="option_not_applicable",
        )
    start_default = False
    if options.start is not None:
        start = float(math.ceil(utc_seconds(options.start, option="start")))
    elif span is not None:
        start = float(math.ceil(span[0]))
    else:
        start = DEFAULT_START.timestamp()
        start_default = True
    if options.stop is not None:
        stop = float(math.floor(utc_seconds(options.stop, option="end")))
    elif span is not None:
        stop = float(math.floor(span[1]))
    elif rain is not None:
        recession = (
            DEFAULT_RECESSION_MIN
            if options.recession_min is None
            else options.recession_min
        )
        stop = start + math.ceil(
            convert(rain.duration_min, "min", "s") + convert(recession, "min", "s")
        )
    else:
        raise InvalidInputError(
            "--end: a model driven by a tide alone needs its end",
            details={"option": "end"},
            hint="Give --end as an ISO 8601 UTC instant, or a rain or a time-series "
            "boundary that sets the end.",
            reason="missing_option",
        )
    check_period(span, start, stop)
    if rain is not None and stop - start < convert(rain.duration_min, "min", "s"):
        raise InvalidInputError(
            f"the rain lasts {rain.duration_min:g} min from the start "
            f"{utc_text(start)}, the model ends at {utc_text(stop)}",
            details={"option": "end", "value": utc_text(stop)},
            hint="The rain starts with the model; end the model after the rain.",
            reason="out_of_range",
        )
    return Period(start, stop, start_default)


def _bbox_shape(bbox: tuple[float, float, float, float], crs: str, epsg: int) -> Any:
    """Return the rectangle ``bbox`` given in ``crs`` as a shape in the model CRS."""
    pyproj = require("pyproj", "model")
    geopandas = require("geopandas", "model")
    shapely = require("shapely.geometry", "model")
    min_x, min_y, max_x, max_y = bbox
    if not (min_x < max_x and min_y < max_y):
        raise InvalidInputError(
            "--bbox is min_x,min_y,max_x,max_y and each minimum must be below its "
            "maximum",
            details={"option": "bbox", "value": str(list(bbox))},
            reason="invalid_bbox",
        )
    try:
        source = pyproj.CRS.from_user_input(crs)
    except pyproj.exceptions.CRSError as exc:
        raise InvalidInputError(
            f"--crs {crs!r} is not a CRS: {exc}",
            details={"option": "crs", "value": crs},
            hint="Name it by its EPSG code, for example EPSG:2180 or EPSG:4326.",
            reason="invalid_crs",
        ) from exc
    series = geopandas.GeoSeries([shapely.box(min_x, min_y, max_x, max_y)], crs=source)
    return series.to_crs(epsg=epsg).iloc[0]


def plan_grid(
    options: BuildOptions,
) -> tuple[RegularGrid, Any, dict[str, Any], AreaScale]:
    """Return the grid, the shape of the domain, its description and its area scale.

    Parameters
    ----------
    options : BuildOptions
        The request.

    Returns
    -------
    tuple
        The grid, the shape of the domain in the model CRS (``None`` when the domain is
        the terrain itself), the ``domain`` entry of the document and the areas of the
        grid over the true ones.

    Raises
    ------
    NotFoundError, InputDataError, UnsupportedError, InvalidInputError
        If a raster or a vector file is missing or unusable, the CRS of the first
        elevation raster is not a metric EPSG CRS or distorts the areas of the grid,
        two of them have heights in different systems (``datum_mismatch``),
        ``--bbox`` is malformed, or the grid is empty or too large.
    """
    epsg = model_epsg(options.dem[0])
    _check_heights(options)
    shape: Any = None
    domain: dict[str, Any] = {"source": "dem"}
    if options.geometry is not None:
        shape = read_geometry(options.geometry, options.layer, epsg)
        domain = {
            "source": "geometry",
            "path": str(options.geometry),
            "layer": options.layer,
        }
    elif options.bbox is not None:
        assert options.crs is not None  # the operation refuses --bbox without --crs
        shape = _bbox_shape(options.bbox, options.crs, epsg)
        domain = {
            "source": "bbox",
            "bbox": list(options.bbox),
            "crs": options.crs,
        }
    if shape is not None:
        bounds = shape.bounds
        extent: Extent = (
            float(bounds[0]),
            float(bounds[1]),
            float(bounds[2]),
            float(bounds[3]),
        )
    else:
        extents = [raster_extent(path, epsg) for path in options.dem]
        extent = (
            min(e[0] for e in extents),
            min(e[1] for e in extents),
            max(e[2] for e in extents),
            max(e[3] for e in extents),
        )
    grid = grid_for_extent(extent, options.dx_m, epsg)
    scale = require_true_areas(
        epsg,
        (
            grid.x0_m,
            grid.y0_m,
            grid.x0_m + grid.columns * grid.dx_m,
            grid.y0_m + grid.rows * grid.dx_m,
        ),
    )
    return grid, shape, domain, scale


def _statistics(values: Float, where: Bool) -> dict[str, float]:
    """Return the minimum, mean and maximum of ``values`` over the cells ``where``."""
    chosen = values[where & np.isfinite(values)]
    return {
        "min": float(chosen.min()),
        "mean": float(chosen.mean()),
        "max": float(chosen.max()),
    }


def _unit_notices(path: Path, layer: Resampled, unit: str) -> list[dict[str, str]]:
    """Return what became of the unit that the band of a raster declares."""
    if layer.converted_from is not None:
        return [
            notice(
                "info",
                "unit_converted",
                f"{path.name} is in {layer.converted_from}: converted to {unit}",
                f"{path.name} ma jednostkę {layer.converted_from}: przeliczono na "
                f"{unit}",
            )
        ]
    if layer.unread_unit is not None:
        return [
            notice(
                "warning",
                "unit_not_read",
                f"{path.name} has the unit {layer.unread_unit!r}, which is not known: "
                f"its values are taken as {unit}",
                f"{path.name} ma nieznaną jednostkę {layer.unread_unit!r}: wartości "
                f"przyjęto jako {unit}",
            )
        ]
    return []


def _elevation(
    paths: tuple[Path, ...], grid: RegularGrid, notices: list[dict[str, str]]
) -> tuple[Float, list[Any]]:
    """Put the elevation rasters on the grid; the first wins where they overlap."""
    merged: Float = np.full(grid.shape, np.nan)
    sources: list[dict[str, Any]] = []
    for path in paths:
        layer = resample_elevation(path, grid)
        notices.extend(_unit_notices(path, layer, "m"))
        fill = np.isnan(merged) & np.isfinite(layer.values)
        merged[fill] = layer.values[fill]
        sources.append(
            {
                "path": str(path),
                "cell_size_m": layer.cell_size_m,
                "resampling": layer.resampling,
                "cells": int(fill.sum()),
            }
        )
    return merged, sources


def _first_gap(gaps: Bool, grid: RegularGrid) -> dict[str, float]:
    """Return the centre of the first (south-west) cell of ``gaps`` for a hint."""
    row, column = np.argwhere(gaps)[0]
    x_m, y_m = grid.centre_of(int(row), int(column))
    return {"x_m": x_m, "y_m": y_m}


def _soil_groups(
    options: BuildOptions,
    grid: RegularGrid,
    active: Bool,
    notices: list[dict[str, str]],
) -> tuple[NDArray[np.int8], dict[str, Any]]:
    """Return the soil group of every cell and a report of them.

    The groups are 0 (A) to 3 (D) and -1 where none is known: the cells that the soil
    raster does not cover, or every cell when there is no raster. ``default_hsg`` fills
    the cells without a group. Every cell under a wetland of the land cover is D, also
    over the raster and the default (ADR-0022).
    """
    if options.hsg is not None:
        codes = resample_codes(options.hsg, grid)
        wrong = active & (codes > len(HSG_LETTERS))
        if wrong.any():
            raise InputDataError(
                f"{int(wrong.sum())} cells of the domain have a code above "
                f"{len(HSG_LETTERS)} in {options.hsg.name}: it is not a raster of "
                "soil groups",
                details={
                    "path": str(options.hsg),
                    "cells": int(wrong.sum()),
                    "value": int(codes[wrong].max()),
                },
                hint="Give the soil groups as 1 (A) to 4 (D) and 0 for no data, the "
                "raster that `terrain download` writes to soil/.",
                reason="invalid_hsg",
            )
        known = (codes >= 1) & (codes <= len(HSG_LETTERS))
        groups = np.where(known, codes.astype(np.int8) - 1, -1).astype(np.int8)
    else:
        groups = np.full(grid.shape, -1, dtype=np.int8)
    filled = 0
    if options.default_hsg is not None:
        lacking = active & (groups < 0)
        filled = int(lacking.sum())
        groups = np.where(lacking, HSG_LETTERS.index(options.default_hsg), groups)
        groups = groups.astype(np.int8)
        if filled and options.hsg is not None:
            message = (
                f"{filled} cells of the domain have no soil group in "
                f"{options.hsg.name}: they get group {options.default_hsg} "
                "(--default-hsg)"
            )
            polish = (
                f"liczba komórek obszaru bez grupy gleb w {options.hsg.name}: "
                f"{filled}; dostały grupę {options.default_hsg} (--default-hsg)"
            )
            notices.append(notice("warning", "hsg_default", message, polish))
        elif filled:
            message = (
                f"no soil raster: every cell gets group {options.default_hsg} "
                "(--default-hsg)"
            )
            polish = (
                f"brak rastra gleb: każda komórka dostała grupę {options.default_hsg} "
                "(--default-hsg)"
            )
            notices.append(notice("info", "hsg_default", message, polish))
    assert options.landcover is not None  # the operation refuses a soil group alone
    wetlands = wetland_cells(options.landcover, grid)
    wet = None if wetlands is None else active & wetlands
    if wet is not None and wet.any():
        groups = np.where(wet, HSG_LETTERS.index("D"), groups).astype(np.int8)
        message = (
            f"{int(wet.sum())} cells of the domain lie under a wetland of BDOT10k "
            f"({WETLAND_LAYER}): they get soil group D"
        )
        polish = (
            f"liczba komórek obszaru pod mokradłami BDOT10k ({WETLAND_LAYER}): "
            f"{int(wet.sum())}; dostały grupę gleb D"
        )
        notices.append(notice("info", "hsg_wetlands", message, polish))
    report: dict[str, Any] = {
        "path": None if options.hsg is None else str(options.hsg),
        "default": options.default_hsg,
        "default_cells": filled,
        "wetland_cells": None if wet is None else int(wet.sum()),
        "cells": {
            letter: int((active & (groups == index)).sum())
            for index, letter in enumerate(HSG_LETTERS)
        },
    }
    return groups, report


def _raise_buildings(
    elevation: Float,
    active: Bool,
    landcover: LandCoverResult,
    raise_m: float,
    notices: list[dict[str, Any]],
) -> tuple[Float, dict[str, Any]]:
    """Raise the cells that are mostly under roofs (``building_raise``) and say so."""
    raised = raised_elevation(
        elevation[active], landcover.building_fraction[active], raise_m
    )
    share_of_cell = RAISE.constant("building_share")
    count = raised.roof_cells
    report: dict[str, Any] = {
        "cells": count,
        "share": share_of_cell,
        "raise_m": raise_m,
    }
    if count == 0:
        notices.extend(raised.notices)
        return elevation, report
    share = f"{100.0 * share_of_cell:g} %"
    if raise_m > 0.0:
        elevation = elevation.copy()
        elevation[active] = raised.raised_elevation_m
        message = (
            f"{count} cells are {share} or more under roofs: raised by {raise_m:g} m, "
            "the water runs round them"
        )
        polish = (
            f"liczba komórek zabudowanych w {share} lub więcej: {count}; podniesiono "
            f"je o {raise_m:g} m, a woda je opływa"
        )
    else:
        message = (
            f"{count} cells are {share} or more under roofs: the buildings are ground "
            "that the water crosses (--building-raise-m 0)"
        )
        polish = (
            f"liczba komórek zabudowanych w {share} lub więcej: {count}; budynki są "
            "gruntem, przez który woda płynie (--building-raise-m 0)"
        )
    notices.append(notice("info", "landcover_buildings", message, polish))
    notices.extend(raised.notices)
    return elevation, report


def _water_level_edge(
    options: BuildOptions,
    grid: RegularGrid,
    active: Bool,
    outflow: Bool | None,
    notices: list[dict[str, str]],
) -> tuple[Bool | None, dict[str, Any] | None]:
    """Return the cells with ``msk = 2`` and their entry of the document.

    The cells are chosen as the outflow cells of the outlet are: the cells of the edge
    of the domain that the geometries touch. A touched cell without a regular
    neighbour (a corner between two such cells) stays a regular cell, since SFINCS
    passes the level on only to a regular neighbour.
    """
    if options.water_level_edge is None:
        return None, None
    shape = read_geometry(
        options.water_level_edge, options.water_level_edge_layer, grid.epsg
    )
    path = str(options.water_level_edge)
    touched = polygon_mask(shape, grid, all_touched=True) & active
    if not touched.any():
        raise InvalidInputError(
            "the water-level edge does not touch the domain",
            details={"option": "water_level_edge_file", "value": path},
            hint="Draw the edge along the side of the domain where the water level of "
            "the boundary applies, in any CRS the file declares.",
            reason="water_level_edge_outside_domain",
        )
    edge = touched & edge_cells(active)
    if not edge.any():
        raise InvalidInputError(
            "the water-level edge lies inside the domain, not on its edge",
            details={"option": "water_level_edge_file", "value": path},
            hint="Only a cell at the edge of the domain takes the level of the "
            "boundary.",
            reason="water_level_edge_not_on_edge",
        )
    if outflow is not None and (edge & outflow).any():
        raise InvalidInputError(
            f"{int((edge & outflow).sum())} cells of the edge are touched by both "
            "--outlet-file and --water-level-edge-file",
            details={"option": "water_level_edge_file", "value": path},
            hint="A cell lets the water out or takes the level of the boundary, not "
            "both; draw the two apart.",
            reason="water_level_edge_overlaps_outlet",
        )
    regular = active & ~edge
    if outflow is not None:
        regular &= ~outflow
    kept = edge & next_to(regular)
    left = int((edge & ~kept).sum())
    if not kept.any():
        raise InvalidInputError(
            "no cell of the water-level edge has a regular neighbour to pass the level "
            "on to",
            details={"option": "water_level_edge_file", "value": path},
            hint="Draw the edge along one side of the domain.",
            reason="water_level_edge_isolated",
        )
    if left:
        notices.append(
            notice(
                "info",
                "water_level_edge_corners",
                f"{left} cells the water-level edge touches have no regular neighbour "
                "(msk = 1) and stay regular cells",
                f"liczba komórek brzegu poziomu wody bez zwykłej komórki obok "
                f"(msk = 1): {left}; pozostają zwykłymi komórkami",
            )
        )
    report = {
        "path": path,
        "layer": options.water_level_edge_layer,
        "cells": int(kept.sum()),
    }
    return kept, report


def _boundary_level(grid: RegularGrid, level: WaterLevelForcing) -> Float:
    """Return the level of the nearest boundary point at the start, for every cell."""
    result: Float = np.full(grid.shape, level.level_m[0, 0])
    if len(level.points) == 1:
        return result
    x = grid.x0_m + (np.arange(grid.columns) + 0.5) * grid.dx_m
    y = grid.y0_m + (np.arange(grid.rows) + 0.5) * grid.dx_m
    nearest = np.full(grid.shape, np.inf)
    for point, value in zip(level.points, level.level_m[0], strict=True):
        distance = (x[None, :] - point.x_m) ** 2 + (y[:, None] - point.y_m) ** 2
        closer = distance < nearest
        nearest[closer] = distance[closer]
        result[closer] = value
    return result


def _joined(start: Bool, within: Bool) -> Bool:
    """Return the cells of ``within`` joined to one of ``start`` through cell faces."""
    # a frame of cells outside, so that no neighbour falls off the grid
    free = np.pad(within, 1, constant_values=False)
    columns = free.shape[1]
    reached = np.pad(start & within, 1, constant_values=False).ravel()
    free = free.ravel() & ~reached
    front = np.flatnonzero(reached)
    while front.size:
        beside = np.concatenate(
            [front - 1, front + 1, front - columns, front + columns]
        )
        front = np.unique(beside[free[beside]])
        free[front] = False
        reached[front] = True
    result: Bool = reached.reshape(-1, columns)[1:-1, 1:-1]
    return result


def _initial_level(
    grid: RegularGrid,
    elevation: Float,
    active: Bool,
    edge: Bool | None,
    level: WaterLevelForcing | None,
    notices: list[dict[str, str]],
) -> tuple[float | Float | None, dict[str, Any] | None]:
    """Return the water level at the start and what it is made of.

    SFINCS starts every cell at the higher of its bed and the level at the start, 0 m
    when the model does not name one: land below 0 m, a polder of the Żuławy, would
    start under water. A model without a water level starts dry. One with a water level
    starts with the first level of the boundary where the sea reaches from the edge,
    and dry elsewhere, behind a dike too.
    """
    if level is None or edge is None:
        lowest = float(elevation[active].min())
        return (float(math.floor(lowest)) if lowest < 0.0 else None), None
    sea = _boundary_level(grid, level)
    below = active & (elevation < sea)
    wet = _joined(edge, below)
    cut_off = int((below & ~wet).sum())
    low, high = float(level.level_m[0].min()), float(level.level_m[0].max())
    span = f"{low:.2f} m" if low == high else f"{low:.2f} to {high:.2f} m"
    span_pl = f"{low:.2f} m" if low == high else f"od {low:.2f} do {high:.2f} m"
    first = "the mean level of the tide" if level.constituents else "its first level"
    first_pl = "średnim poziomie pływu" if level.constituents else "pierwszym poziomie"
    notices.append(
        notice(
            "info",
            "initial_level",
            f"the water starts at {first} ({span}) in the {int(wet.sum())} cells that "
            f"it reaches from the edge; {cut_off} other cells below it, behind a dike "
            "or in a hollow, start dry",
            f"woda zaczyna przy {first_pl} brzegu ({span_pl}); liczba komórek, do "
            f"których sięga od brzegu: {int(wet.sum())}; komórki niższe, lecz "
            f"odcięte wałem albo w zagłębieniu, zaczynają suche: {cut_off}",
        )
    )
    report = {
        "level_min_m": low,
        "level_max_m": high,
        "wet_cells": int(wet.sum()),
        "dry_cells_below": cut_off,
    }
    return np.where(wet, sea, elevation), report


def _far_points(
    grid: RegularGrid,
    level: WaterLevelForcing | None,
    notices: list[dict[str, str]],
) -> None:
    """Warn of water-level points further from the grid than its diagonal is long."""
    if level is None:
        return
    x = np.asarray([point.x_m for point in level.points])
    y = np.asarray([point.y_m for point in level.points])
    east, north = grid.columns * grid.dx_m, grid.rows * grid.dx_m
    distance = np.hypot(
        np.maximum(np.maximum(grid.x0_m - x, x - grid.x0_m - east), 0.0),
        np.maximum(np.maximum(grid.y0_m - y, y - grid.y0_m - north), 0.0),
    )
    diagonal = math.hypot(east, north)
    far = np.flatnonzero(distance > diagonal)
    if not far.size:
        return
    furthest = int(np.argmax(distance))
    name, away = level.points[furthest].place, distance[furthest] / 1000.0
    notices.append(
        notice(
            "warning",
            "boundary_points_far",
            f"{far.size} of {distance.size} water-level points lie further from the "
            f"model than its diagonal of {diagonal / 1000.0:.1f} km, {name} the "
            f"furthest at {away:.1f} km: check their coordinates (x is the easting) "
            "and whether that water level holds at the edge of the model",
            f"liczba punktów poziomu wody dalej od modelu niż jego przekątna "
            f"({diagonal / 1000.0:.1f} km): {far.size} z {distance.size}; najdalej "
            f"leży {name}, {away:.1f} km: sprawdź współrzędne (x to współrzędna "
            "wschodnia) i to, czy ten poziom wody obowiązuje na brzegu modelu",
        )
    )


def _interval_s(option: str, minutes: float | None, tstop_s: float) -> float | None:
    """Return an output interval in seconds; the run is a whole number of them.

    SFINCS writes no map at the end of a run that ends between two outputs, so its
    last map, and the water stored in it, would be that of an earlier time.
    """
    if minutes is None:
        return None
    interval = convert(minutes, "min", "s")
    count = tstop_s / interval
    if count < 1.0 - 1e-9 or abs(count - round(count)) > 1e-6:
        raise InvalidInputError(
            f"--{option.replace('_', '-')}: the run of {tstop_s / 60.0:g} min is not a "
            f"whole number of intervals of {minutes:g} min",
            details={"option": option, "value": minutes, "run_min": tstop_s / 60.0},
            hint="Take a divisor of the length of the run, or end the run elsewhere "
            "(--recession-min, --end).",
            reason="out_of_range",
        )
    return interval


def _line_as_read(
    vertices: Float, grid: RegularGrid
) -> tuple[Float, Any] | tuple[None, None]:
    """Return the vertices of a cross-section and the line that SFINCS makes of them.

    SFINCS counts the faces on both sides of a cell whose centre lies on the line, so a
    line drawn along the centres would get twice its discharge: the line is moved off
    them. It reads the coordinates as 4-byte reals, so the move is tried on those.
    ``None`` when these cannot tell the line from the centres.
    """
    shapely = require("shapely", "model")
    corner = np.asarray((grid.x0_m, grid.y0_m))
    step = float(np.spacing(np.float32(np.abs(vertices).max())))
    if step > grid.dx_m / 2.0:
        return None, None  # the centres of two cells can be one number
    for more in SECTION_STEPS:
        moved = vertices + np.asarray(SECTION_SHIFT) * grid.dx_m + step * np.array(more)
        read = np.round(moved, 3).astype(np.float32).astype(np.float64)
        line = shapely.linestrings(read)
        near = polygon_mask(line.buffer(grid.dx_m), grid, all_touched=True)
        cells = np.argwhere(near)[:, ::-1]
        centres = (corner + (cells + 0.5) * grid.dx_m).astype(np.float32)
        if not shapely.intersects(shapely.points(centres), line).any():
            return moved, line
    return None, None


def _crossed_faces(line: Any, grid: RegularGrid, active: Bool) -> int:
    """Return how many faces between two active cells a line crosses.

    A face counts when the line meets the segment between the centres of its cells, as
    SFINCS chooses them.
    """
    shapely = require("shapely", "model")
    row, column = np.nonzero(
        polygon_mask(line.buffer(1.5 * grid.dx_m), grid, all_touched=True) & active
    )
    count = 0
    for down, right in ((0, 1), (1, 0)):
        inside = (row + down < grid.rows) & (column + right < grid.columns)
        here = np.stack([column[inside], row[inside]], axis=1)
        there = here + (right, down)
        both = active[there[:, 1], there[:, 0]]
        ends = np.stack([here[both], there[both]], axis=1) + 0.5
        links = shapely.linestrings(ends * grid.dx_m + (grid.x0_m, grid.y0_m))
        count += int(shapely.intersects(links, line).sum())
    return count


def _cross_sections(
    options: BuildOptions, grid: RegularGrid, active: Bool
) -> tuple[tuple[str, tuple[tuple[float, float], ...]], ...]:
    """Read the lines of ``--cross-sections-file`` and check that SFINCS can use them.

    Each line is moved off the centres of the cells (:func:`_line_as_read`).
    """
    if options.cross_sections is None:
        return ()
    path = options.cross_sections
    shapely = require("shapely", "model")

    def fail(why: str, reason: str = "invalid_cross_sections") -> InputDataError:
        return InputDataError(
            f"{path.name}: {why}",
            details={"path": str(path)},
            hint="Give one line per cross-section with its name in the column `name`, "
            "drawn across the river from the left bank to the right one.",
            reason=reason,
        )

    frame = read_layer(path, options.cross_sections_layer, grid.epsg)
    if "name" not in frame.columns:
        raise fail("it has no column `name`")
    sections: list[tuple[str, tuple[tuple[float, float], ...]]] = []
    for value, shape in zip(frame["name"], frame.geometry, strict=True):
        name = "" if value is None or value != value else str(value).strip()
        if not name or '"' in name or "\n" in name:
            raise fail(f"the name {name!r} is empty or has a quote")
        if name in (known for known, _ in sections):
            raise fail(f"the name {name} occurs twice")
        line = shapely.force_2d(shape)
        if line.geom_type == "MultiLineString":
            line = shapely.line_merge(line)
        if line.geom_type != "LineString":
            raise fail(f"{name} is not one line")
        vertices, line = _line_as_read(shapely.get_coordinates(line), grid)
        if vertices is None:
            raise fail(
                f"SFINCS keeps coordinates as 4-byte numbers, too coarse in EPSG:"
                f"{grid.epsg} to place {name} among cells of {grid.dx_m:g} m; take "
                "larger cells or a CRS with smaller coordinates (EPSG:2180)"
            )
        faces = _crossed_faces(line, grid, active)
        if faces == 0:
            raise fail(
                f"{name} crosses no cell of the domain", "cross_section_outside_domain"
            )
        if faces > SECTION_FACES:
            raise fail(
                f"{name} crosses {faces} faces of cells, and SFINCS holds "
                f"{SECTION_FACES} per cross-section",
                "cross_section_too_long",
            )
        sections.append((name, tuple((float(x), float(y)) for x, y in vertices)))
    return tuple(sections)


def _period_notices(period: Period, forcing: SfincsForcing) -> list[dict[str, str]]:
    """Return the notices about the start and the gaps of the boundaries."""
    notices: list[dict[str, str]] = []
    level = forcing.water_level
    if period.start_default and level is not None and level.constituents:
        notices.append(
            notice(
                "info",
                "default_start",
                f"no time series and no --start: the model starts at "
                f"{utc_text(period.start_s)} and the tide is that of this date "
                "(--start sets another)",
                f"brak szeregu czasowego i --start: model zaczyna się "
                f"{utc_text(period.start_s)}, a pływ jest z tej daty (inną ustawia "
                "--start)",
            )
        )
    if forcing.filled_values:
        notices.append(
            notice(
                "warning",
                "boundary_gaps",
                f"{forcing.filled_values} values of the boundaries were missing inside "
                "the period and were bridged by linear interpolation in time",
                f"liczba brakujących wartości warunków brzegowych w okresie modelu: "
                f"{forcing.filled_values}; uzupełniono je liniowo w czasie",
            )
        )
    return notices


def _boundary_report(
    files: Sequence[BoundaryFile],
    forcing: SfincsForcing,
    edge: dict[str, Any] | None,
    initial: dict[str, Any] | None,
    period: Period,
) -> dict[str, Any] | None:
    """Return the ``boundary`` entry of the document, ``None`` without a boundary."""
    if not files:
        return None
    level = forcing.water_level
    sources = forcing.discharge

    def described(points: Sequence[Any]) -> list[dict[str, Any]]:
        return [
            {
                "path": point.path,
                "place": point.place,
                "boundary": point.boundary,
                "x_m": point.x_m,
                "y_m": point.y_m,
            }
            for point in points
        ]

    return {
        "files": [
            {
                "path": item.path,
                "kind": item.boundary.kind,
                "crs": item.boundary.crs,
                **_heights(item.boundary.datum),
                "places": [
                    {
                        "name": place.name,
                        "boundary": place.boundary,
                        "quantities": list(item.boundary.quantities_at(index)),
                    }
                    for index, place in enumerate(item.boundary.places)
                ],
            }
            for item in files
        ],
        "water_level_edge": edge,
        "initial_level": initial,
        "tref": utc_text(period.start_s),
        "tstart": utc_text(period.start_s),
        "tstop": utc_text(period.stop_s),
        "water_level_points": described(level.points) if level else [],
        "discharge_points": described(sources.points) if sources else [],
        "constituents": list(level.constituents) if level else [],
        "filled_values": forcing.filled_values,
    }


def build_inputs(
    options: BuildOptions, files: Sequence[BoundaryFile] = ()
) -> BuiltModel:
    """Read the rasters and put them on one grid.

    Parameters
    ----------
    options : BuildOptions
        The request.
    files : sequence of BoundaryFile, optional
        The boundaries of ``options.boundary``, read
        (:func:`hydraulik.boundary.forcing.read_boundary_files`).

    Returns
    -------
    BuiltModel
        The inputs of the model, the report and the notices.

    Raises
    ------
    NotFoundError
        If a file does not exist.
    InputDataError
        If a raster or a table cannot be read, a domain cell has no elevation (reason
        ``dem_gaps``) or no Manning ``n`` (``manning_gaps``) or one outside the range
        of ``--manning-n`` (``out_of_range``), an elevation raster holds the code of a
        gap that it does not declare (``nodata_undeclared``), a band is in a unit of
        another quantity (``unit_mismatch``), the soil raster holds a
        code that is no soil group (``invalid_hsg``), or the land cover or the class
        table cannot be used (``landcover_layers_missing``,
        ``invalid_classes_table``).
    UnsupportedError
        If the CRS of the first elevation raster is not a metric EPSG CRS or distorts
        areas by more than 1 % (reason ``area_distorted``), or a boundary cannot be
        written for SFINCS (reasons
        ``boundary_quantity_unsupported``, ``constituent_unsupported``,
        ``constituents_differ``).
    InvalidInputError
        If the domain holds no cell, the outlet or the water-level edge lies outside
        the domain or not on its edge, a station or a discharge point is outside it,
        the period cannot be made (:func:`model_period`), the water levels are of two
        kinds or on another datum than the terrain, or the spec of a formula refuses a
        curve number or a retention of a cell (:mod:`hydraulik.model.scs`, reason
        ``outside_physical_range`` or ``precondition_failed``).
    """
    rain = read_rain_table(options.rain) if options.rain is not None else None
    datum = terrain_datum(options)
    period = model_period(options, files, rain)
    grid, shape, domain, scale = plan_grid(options)
    notices: list[dict[str, str]] = []
    elevation, sources = _elevation(options.dem, grid, notices)
    valid = np.isfinite(elevation)
    if shape is None:
        active = valid
    else:
        active = polygon_mask(shape, grid, all_touched=False)
        gaps = active & ~valid
        if gaps.any():
            raise InputDataError(
                f"{int(gaps.sum())} of the {int(active.sum())} cells of the domain "
                "have no elevation",
                details={
                    "cells": int(gaps.sum()),
                    "domain_cells": int(active.sum()),
                    **_first_gap(gaps, grid),
                },
                hint="Give elevation rasters that cover the whole domain, or shrink "
                "--bbox or --geometry.",
                reason="dem_gaps",
            )
    if not active.any():
        raise InvalidInputError(
            "the domain holds no cell: no cell centre lies inside it and on the "
            "elevation",
            details={"option": "dx_m", "value": options.dx_m},
            hint="Check that the domain overlaps the elevation rasters, or use a "
            "smaller --dx-m.",
            reason="empty_domain",
        )
    elevation = np.where(active, elevation, np.nan)

    landcover: LandCoverResult | None = None
    soil: dict[str, Any] | None = None
    buildings: dict[str, Any] | None = None
    if options.landcover is not None:
        class_table = load_classes(options.classes)
        groups: NDArray[np.int8] | None = None
        if options.landcover_infiltration:
            groups, soil = _soil_groups(options, grid, active, notices)
        landcover = build_landcover(
            options.landcover,
            grid,
            active,
            class_table,
            soil_groups=groups,
            building_roughness=options.building_raise_m > 0.0,
        )
        notices.extend(landcover.notices)
        elevation, buildings = _raise_buildings(
            elevation, active, landcover, options.building_raise_m, notices
        )

    manning: float | Float
    roughness: dict[str, Any]
    if landcover is not None:
        manning = landcover.manning
        roughness = {
            "source": "landcover",
            **{f"{k}_s_m13": v for k, v in _statistics(manning, active).items()},
        }
    elif options.manning_raster is not None:
        layer = resample_raster(options.manning_raster, grid)
        gaps = active & ~np.isfinite(layer.values)
        if gaps.any():
            raise InputDataError(
                f"{int(gaps.sum())} cells of the domain have no Manning n",
                details={"cells": int(gaps.sum()), **_first_gap(gaps, grid)},
                hint="Give a Manning raster that covers the domain, or a uniform "
                "--manning-n.",
                reason="manning_gaps",
            )
        manning = layer.values
        low, high = (
            CLASS_VALUES.constant("manning_n_min"),
            CLASS_VALUES.constant("manning_n_max"),
        )
        strange = active & ((manning < low) | (manning > high))
        if strange.any():
            raise InputDataError(
                f"{int(strange.sum())} cells of the domain have a Manning n outside "
                f"{low:g} to {high:g} s/m^(1/3)",
                details={
                    "path": str(options.manning_raster),
                    "cells": int(strange.sum()),
                    "min": low,
                    "max": high,
                    "value": float(manning[strange].max()),
                },
                hint="The raster holds n, not the Strickler coefficient 1/n; the range "
                "is that of --manning-n.",
                reason="out_of_range",
            )
        roughness = {
            "source": "raster",
            "path": str(options.manning_raster),
            "resampling": layer.resampling,
            **{f"{k}_s_m13": v for k, v in _statistics(manning, active).items()},
        }
    else:
        manning = DEFAULT_MANNING if options.manning is None else options.manning
        roughness = {"source": "uniform", "value_s_m13": manning}
        if options.manning is None:
            notices.append(
                notice(
                    "info",
                    "manning_default",
                    f"no Manning option: n = {DEFAULT_MANNING:g} s/m^(1/3) everywhere",
                    f"nie podano współczynnika Manninga: wszędzie n = "
                    f"{DEFAULT_MANNING:g} s/m^(1/3)",
                )
            )

    curve_number: Float | None = None
    storage_in: Float | None = None
    infiltration: dict[str, Any] | None = None
    resampling: str | None = None
    if options.curve_number_raster is not None:
        layer = resample_raster(options.curve_number_raster, grid)
        curve_number = layer.values
        resampling = layer.resampling
        origin = {
            "source": "curve_number_raster",
            "path": str(options.curve_number_raster),
        }
    elif options.retention_mm_raster is not None:
        layer = resample_raster(options.retention_mm_raster, grid, unit="mm")
        notices.extend(_unit_notices(options.retention_mm_raster, layer, "mm"))
        converted = curve_number_from_retention(layer.values[active])
        notices.extend(converted.notices)
        curve_number = np.full(grid.shape, np.nan)
        curve_number[active] = converted.curve_number
        resampling = layer.resampling
        origin = {
            "source": "retention_mm_raster",
            "path": str(options.retention_mm_raster),
        }
    elif landcover is not None and landcover.curve_number is not None:
        curve_number = landcover.curve_number
        resampling = "nearest" if options.hsg is not None else None
        origin = {"source": "landcover"}
    if curve_number is not None:
        missing = active & ~np.isfinite(curve_number)
        infiltration = {
            **origin,
            **({} if resampling is None else {"resampling": resampling}),
            "gap_cells": int(missing.sum()),
            "initial_abstraction": RETENTION.constant("initial_abstraction_ratio"),
        }
        if missing.all():
            from_soil = origin["source"] == "landcover"
            raise InputDataError(
                "the soil raster covers no cell of the domain"
                if from_soil
                else "the infiltration raster covers no cell of the domain",
                details={"path": origin.get("path", str(options.hsg))},
                hint="Check its CRS and extent"
                + (", or give --default-hsg." if from_soil else "."),
                reason="cn_gaps",
            )
        storage = retention_in(curve_number[active])
        notices.extend(storage.notices)
        storage_in = np.full(grid.shape, np.nan)
        storage_in[active] = storage.retention_in
        infiltration["curve_number"] = _statistics(curve_number, active)
        if soil is not None:
            infiltration["hsg"] = soil
        if missing.any():
            notices.append(
                notice(
                    "warning",
                    "cn_gaps",
                    f"{int(missing.sum())} cells of the domain have no curve number: "
                    "no infiltration there, all rain becomes runoff"
                    + (
                        " (--default-hsg gives them a soil group)"
                        if landcover is not None
                        else ""
                    ),
                    f"liczba komórek obszaru bez CN: {int(missing.sum())}; nie ma tam "
                    "infiltracji i cały opad spływa"
                    + (
                        " (grupę gleb nadaje im --default-hsg)"
                        if landcover is not None
                        else ""
                    ),
                )
            )
    elif rain is not None:
        notices.append(
            notice(
                "info",
                "no_infiltration",
                "land cover without a soil group: infiltration is off and all rain "
                "becomes runoff (--hsg-file or --default-hsg switches it on)"
                if landcover is not None
                else "no curve number or retention raster: infiltration is off and all "
                "rain becomes runoff",
                "pokrycie terenu bez grup gleb: infiltracja jest wyłączona i cały opad "
                "spływa (włącza ją --hsg-file albo --default-hsg)"
                if landcover is not None
                else "brak rastra CN albo retencji: infiltracja jest wyłączona i cały "
                "opad spływa",
            )
        )

    tstop_s = period.tstop_s
    precip = None
    if rain is not None:
        precip = precip_breakpoints(list(rain.depth_mm), rain.step_s, tstop_s)

    outflow: Bool | None = None
    outlet: dict[str, Any] | None = None
    if options.outlet is not None:
        line = read_geometry(options.outlet, options.outlet_layer, grid.epsg)
        touched = polygon_mask(line, grid, all_touched=True) & active
        if not touched.any():
            raise InvalidInputError(
                "the outlet does not touch the domain",
                details={"option": "outlet_file", "value": str(options.outlet)},
                hint="Draw the outlet across the edge of the domain where the water "
                "leaves, in any CRS the file declares.",
                reason="outlet_outside_domain",
            )
        outflow = touched & edge_cells(active)
        if not outflow.any():
            raise InvalidInputError(
                "the outlet lies inside the domain, not on its edge",
                details={"option": "outlet_file", "value": str(options.outlet)},
                hint="Only a cell at the edge of the domain can let the water out.",
                reason="outlet_not_on_edge",
            )
        outlet = {
            "path": str(options.outlet),
            "layer": options.outlet_layer,
            "cells": int(outflow.sum()),
        }
    elif options.water_level_edge is None:
        notices.append(
            notice(
                "info",
                "closed_boundary",
                "no outlet: the boundary is closed and the water stays in the model",
                "brak odpływu: brzeg jest zamknięty i woda zostaje w modelu",
            )
        )
    edge, edge_report = _water_level_edge(options, grid, active, outflow, notices)

    stations = (
        read_station_table(options.observation_points)
        if options.observation_points is not None
        else ()
    )
    for x_m, y_m, name in stations:
        cell = grid.cell_of(x_m, y_m)
        if cell is not None and not active[cell]:
            raise InvalidInputError(
                f"station {name} lies outside the domain",
                details={"option": "observation_points_file", "value": name},
                hint="Put the stations on cells of the domain.",
                reason="station_outside_domain",
            )

    sections = _cross_sections(options, grid, active)
    map_interval_s = _interval_s("map_interval_min", options.map_interval_min, tstop_s)
    maxima_interval_s = _interval_s(
        "maxima_interval_min", options.maxima_interval_min, tstop_s
    )
    series_interval_s = min(60.0, tstop_s)
    if options.series_interval_s is not None:
        series_interval_s = options.series_interval_s
        if series_interval_s > tstop_s:
            raise InvalidInputError(
                f"--series-interval-s: the run lasts {tstop_s:g} s",
                details={"option": "series_interval_s", "value": series_interval_s},
                reason="out_of_range",
            )

    forcing = forcing_from_boundaries(
        files,
        terrain_datum=datum,
        epsg=grid.epsg,
        start_s=period.start_s,
        stop_s=period.stop_s,
    )
    _far_points(grid, forcing.water_level, notices)
    initial_level, initial = _initial_level(
        grid, elevation, active, edge, forcing.water_level, notices
    )
    # SFINCS writes each output at most once a time step, which is alpha times dtmax at
    # most: with longer steps the outputs would come late and too few
    shortest_s = min(
        series_interval_s, map_interval_s or tstop_s, maxima_interval_s or tstop_s
    )
    inputs = ModelInputs(
        grid=grid,
        elevation_m=elevation,
        active=active,
        tref=period.tref,
        tstop_s=tstop_s,
        precip=precip,
        outflow=outflow,
        water_level_edge=edge,
        water_level=forcing.water_level,
        discharge=forcing.discharge,
        manning=manning,
        retention_in=storage_in,
        initial_level_m=initial_level,
        observation_points=stations,
        cross_sections=sections,
        dtout_s=map_interval_s or tstop_s,
        dthisout_s=series_interval_s,
        dtmaxout_s=maxima_interval_s,
        dtmax_s=min(ModelInputs.dtmax_s, shortest_s / ModelInputs.alpha),
    )
    inputs.validate()
    notices.extend(_period_notices(period, forcing))
    report: dict[str, Any] = {
        "grid": {
            "epsg": grid.epsg,
            "dx_m": grid.dx_m,
            "x0_m": grid.x0_m,
            "y0_m": grid.y0_m,
            "rows": grid.rows,
            "columns": grid.columns,
            "cells": grid.rows * grid.columns,
            "active_cells": int(active.sum()),
            "area_m2": float(active.sum()) * grid.dx_m * grid.dx_m,
            "area_basis": "projection",
            "area_scale_min": round(scale.min, 6),
            "area_scale_max": round(scale.max, 6),
            "outflow_cells": 0 if outflow is None else int(outflow.sum()),
        },
        "domain": domain,
        "elevation": {
            **{f"{k}_m": v for k, v in _statistics(elevation, active).items()},
            "sources": sources,
            **_heights(datum),
        },
        "roughness": roughness,
        "infiltration": infiltration,
        "rain": None
        if rain is None
        else {
            "path": str(options.rain),
            "start": utc_text(period.start_s),
            "total_mm": rain.total_mm,
            "duration_min": rain.duration_min,
            "timestep_min": rain.step_min,
            "peak_intensity_mm_per_h": rain.peak_intensity_mm_per_h,
            "recession_min": convert(
                tstop_s - convert(rain.duration_min, "min", "s"), "s", "min"
            ),
            "tstop_s": tstop_s,
        },
        "outlet": outlet,
        "observation_points": [
            {"name": name, "x_m": x_m, "y_m": y_m} for x_m, y_m, name in stations
        ],
        "cross_sections": [name for name, _ in sections],
        "output": {
            "map_interval_s": map_interval_s or tstop_s,
            "maxima_interval_s": maxima_interval_s or tstop_s,
            "series_interval_s": series_interval_s,
        },
        "boundary": _boundary_report(files, forcing, edge_report, initial, period),
    }
    if landcover is not None:
        report["landcover"] = {**landcover.report, "buildings": buildings}
    else:
        report["landcover"] = None
    rasters: dict[str, tuple[Float, dict[str, str]]] = {}
    if landcover is not None and options.landcover is not None:
        rasters[MANNING_RASTER] = (
            landcover.manning,
            {
                "variable": "manning_n",
                "description": "Manning n [s/m^(1/3)] of the land cover",
                "source": options.landcover.name,
            },
        )
        if landcover.curve_number is not None:
            rasters[CURVE_NUMBER_RASTER] = (
                landcover.curve_number,
                {
                    "variable": "curve_number",
                    "description": "SCS curve number of the land cover and the soil",
                    "source": options.landcover.name,
                    "cover_cn_version": str(COVER_VERSION),
                },
            )
    return BuiltModel(inputs, report, notices, rasters)


_ADR_0014: Final = Source(
    citation="Hydraulik, ADR-0014: SFINCS takes its water level and discharges from "
    "hydraulik-boundary/1, written by Hydraulik",
    locator="Decision: Time and Period",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0014-sfincs-boundaries.md",
)
_ADR_0004: Final = Source(
    citation="Hydraulik, ADR-0004: Write the regular-grid SFINCS model ourselves, "
    "without hydromt_sfincs",
    locator="Decision",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0004-own-regular-grid-writer.md",
)
_INVENTORY: Final = Source(
    citation="Hydraulik, ADR-0021: the formulas of Hydraulik and their reference "
    "corpus",
    locator="Inventory, the Tier B row of the grid and its cells",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0021-formulas-and-reference-corpus.md",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="sfincs_model_period",
        function="hydraulik.model.build.model_period",
        definition="The period of a model: the start given, else the start of the "
        "common span of the time series, else DEFAULT_START; the stop given, else "
        "the end of the span, else the end of the rain plus recession_min (60 min "
        "by default), minutes converted to seconds by the units table.",
        convention="UTC seconds; a start rounded up and a stop down to whole seconds; "
        "the rain starts with the model and the model must outlast it.",
        source=_ADR_0014,
    ),
    TierBSpec(
        name="sfincs_initial_level",
        function="hydraulik.model.build._initial_level",
        definition="The water level at the start. With a water-level boundary, per "
        "cell (sfincs.rst): the first level of the nearest boundary point (of a tide "
        "its mean level) in the cells whose bed is below it and that are joined to a "
        "water-level cell (msk = 2) through the faces of such cells; the bed in the "
        "others, which start dry. Without one, uniform (zsini): the lowest bed of the "
        "domain rounded down to a whole metre when it lies below 0 m, else not "
        "written.",
        convention="SFINCS starts each cell at the higher of its bed and this level, "
        "and takes 0 m when it is not given.",
        source=Source(
            citation="Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst",
            locator="Initial water level: zsini, inifile and the restart file; the "
            "layout of the restart file in source/src/sfincs_initial_conditions.F90, "
            "read_binary_restart_file, flavour 3",
            url="https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/input.rst",
        ),
    ),
    TierBSpec(
        name="cross_section_line",
        function="hydraulik.model.build._cross_sections",
        definition="The line of a cross-section in sfincs.crs: that of "
        "--cross-sections-file in the CRS of the model, moved by 0.13 of a cell east "
        "and 0.07 north, and by up to two steps of a float32 more where the rounding "
        "of SFINCS would put it back on a centre; it must cross 1 to 1000 faces "
        "between active cells.",
        convention="SFINCS sums the discharge of the faces whose two cell centres lie "
        "on either side of the line, positive to the left of its direction. A centre "
        "on the line counts for the faces on both of its sides; the shift keeps the "
        "line off the centres and changes no other face of a line drawn by hand but "
        "by chance.",
        source=Source(
            citation="Deltares. SFINCS v2.4.1, the source code",
            locator="source/src/sfincs_crosssections.f90, read_crs_file and "
            "get_discharges_through_crosssections; sfincs_quadtree.F90, "
            "find_uv_points_intersected_by_polyline",
            url="https://github.com/Deltares/SFINCS/tree/v2.4.1/source/src",
        ),
    ),
    TierBSpec(
        name="boundary_points_distance",
        function="hydraulik.model.build._far_points",
        definition="The distance of each water-level point from the rectangle of the "
        "grid; the warning boundary_points_far when it is longer than the diagonal of "
        "that rectangle.",
        convention="A plausibility check: SFINCS takes the level of the two nearest "
        "points whatever their distance. The model is built.",
        source=_ADR_0014,
    ),
    TierBSpec(
        name="sfincs_run_length",
        function="hydraulik.model.build.Period.tstop_s",
        definition="tstop: the stop minus the start [s].",
        convention="Seconds from tref, which is the start.",
        source=_ADR_0014,
    ),
    TierBSpec(
        name="model_grid_extent",
        function="hydraulik.model.build.plan_grid",
        definition="The extent the grid covers: the bounds of --geometry or of --bbox "
        "in the model CRS, else the union of the bounds of the elevation rasters; the "
        "grid of grid_for_extent on it.",
        convention="The CRS of the model is that of the first elevation raster.",
        source=_ADR_0004,
    ),
    TierBSpec(
        name="model_elevation_merge",
        function="hydraulik.model.build._elevation",
        definition="The elevation of each cell from the first elevation raster that "
        "has a finite value there.",
        convention="The first raster given wins where rasters overlap; a cell without "
        "a value stays NaN.",
        source=_INVENTORY,
    ),
    TierBSpec(
        name="domain_statistics",
        function="hydraulik.model.build._statistics",
        definition="The minimum, the mean and the maximum of a raster over the finite "
        "cells of the domain.",
        convention="Gaps left out; the mean by NumPy's pairwise sum (CMP-3.6).",
        source=_INVENTORY,
    ),
    TierBSpec(
        name="water_level_cells",
        function="hydraulik.model.build._water_level_edge",
        definition="The cells with msk = 2: the edge cells of the domain (edge_cells) "
        "that the lines of --water-level-edge-file touch, without the outlet cells, "
        "and of them only those with a regular neighbour (msk = 1) among their four "
        "neighbours.",
        convention="A touched cell is every cell the line passes through "
        "(all_touched); SFINCS passes the level of a msk = 2 cell on to a regular "
        "neighbour only.",
        source=_INVENTORY,
    ),
    TierBSpec(
        name="domain_and_outlet_cells",
        function="hydraulik.model.build.build_inputs",
        definition="Part: the domain is the cells whose centre lies in --geometry or "
        "--bbox (or every cell with an elevation without them); the outlet cells (msk "
        "= 3) are the edge cells of the domain that the lines of --outlet-file touch.",
        convention="Cell centres for a polygon, every touched cell for a line; a "
        "domain cell without an elevation is refused (dem_gaps).",
        source=_INVENTORY,
    ),
)
"""The Tier B formulas of the module: the period, the grid and the cells of a model
(CMP-2.2)."""
