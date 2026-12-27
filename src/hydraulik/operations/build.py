"""``model build``: write a SFINCS model directory from rasters the user supplies."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from hydraulik._formula_versions import recording
from hydraulik.attribution import (
    ATTRIBUTION_NAME,
    Attribution,
    read_attribution_file,
    read_csv_attribution,
    read_raster_attribution,
)
from hydraulik.documents import ModelDocument, PlanDocument
from hydraulik.exceptions import NotFoundError
from hydraulik.model.classes import HSG_LETTERS, load_classes
from hydraulik.model.options import OLD_RASTER_NAMES, BuildOptions
from hydraulik.operations._support import (
    attribution_names,
    extra_blocker,
    file_dicts,
    missing_extras,
    old_name_notices,
    refuse_option,
    require_extras,
    write_attribution,
)
from hydraulik.output import WritePlan, Writer, plan_directory

if TYPE_CHECKING:
    from hydraulik.boundary.forcing import BoundaryFile

__all__ = ["build_model"]

_PACKAGES = ("numpy", "rasterio", "geopandas", "shapely", "pyproj")
"""What the build imports: the ``model`` extra."""

_BOUNDARY_PACKAGES = ("netCDF4",)
"""What reading a ``hydraulik-boundary/1`` file adds: the ``sfincs`` extra."""

SoilGroup = Literal["A", "B", "C", "D"]


def _path(value: str | os.PathLike[str] | None) -> Path | None:
    return None if value is None else Path(value)


def _paths(
    value: str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None,
) -> tuple[Path, ...]:
    """Return the paths of an option that takes one file or several."""
    if value is None:
        return ()
    if isinstance(value, str | os.PathLike):
        return (Path(value),)
    return tuple(Path(item) for item in value)


def _landcover_step(options: BuildOptions) -> str:
    """Return the line of the ``--check`` plan about the land cover.

    The inputs of the land cover are looked for and the class table is read here, so
    that a plan fails on what a run would fail on.
    """
    for path, what in (
        *((path, "land-cover file") for path in options.landcover),
        (options.hsg, "soil raster"),
    ):
        if path is not None and not path.is_file():
            raise NotFoundError(
                f"{what} not found: {path}",
                details={"path": str(path)},
                reason="path_missing",
            )
    table = load_classes(options.classes)
    values = (
        "the shipped class values"
        if options.classes is None
        else f"the class values of {options.classes} ({len(table.overridden)} replaced)"
    )
    files = ", ".join(str(path) for path in options.landcover)
    step = f"paint the land cover of {files} with {values} into Manning n"
    if options.hsg is not None and options.default_hsg is not None:
        step += (
            f" and, with the soil groups of {options.hsg} (group {options.default_hsg} "
            "where it has none), into the curve number"
        )
    elif options.hsg is not None:
        step += f" and, with the soil groups of {options.hsg}, into the curve number"
    elif options.default_hsg is not None:
        step += (
            f" and, with soil group {options.default_hsg} everywhere, into the curve "
            "number"
        )
    if options.building_raise_m > 0.0:
        step += f"; raise the cells under roofs by {options.building_raise_m:g} m"
    return step


def _forcing_options(
    *,
    rain_file: str | os.PathLike[str] | None,
    boundary_file: Sequence[str | os.PathLike[str]] | None,
    water_level_edge_file: str | os.PathLike[str] | None,
    water_level_edge_layer: str | None,
    datum_name: str | None,
    datum_epoch: str | None,
    end: str | None,
    recession_min: float | None,
    infiltration: dict[str, object],
) -> None:
    """Check the options of the rain, the boundaries and the period."""
    if rain_file is None and not boundary_file:
        raise refuse_option(
            "rain_file",
            "a model needs a rain table, a boundary or both",
            "missing_option",
            "Give --rain-file (the table of `rainfall build`) or --boundary-file (a "
            "hydraulik-boundary/1 file of `boundary build`).",
        )
    seen: set[Path] = set()
    for path in boundary_file or ():
        resolved = Path(path).resolve()
        if resolved in seen:
            raise refuse_option(
                "boundary_file",
                f"names {path} twice",
                "duplicate_boundary",
                "Give each boundary file once; its discharges would be added twice.",
            )
        seen.add(resolved)
    if water_level_edge_file is not None and not boundary_file:
        raise refuse_option(
            "water_level_edge_file",
            "takes the water level of a --boundary-file, which was not given",
            "option_not_applicable",
        )
    if water_level_edge_layer is not None and water_level_edge_file is None:
        raise refuse_option(
            "water_level_edge_layer",
            "--water-level-edge-layer names a layer of --water-level-edge-file, which "
            "was not given",
            "option_not_applicable",
        )
    for given, other in (("datum_name", "datum_epoch"), ("datum_epoch", "datum_name")):
        named = {"datum_name": datum_name, "datum_epoch": datum_epoch}
        if named[given] is not None and named[other] is None:
            raise refuse_option(
                other,
                f"the datum of the terrain is its name and its epoch, and only "
                f"--{given.replace('_', '-')} was given",
                "missing_option",
                "Give both, for example --datum-name PL-EVRF2007-NH --datum-epoch "
                "2000.0.",
            )
    if recession_min is not None:
        if rain_file is None:
            raise refuse_option(
                "recession_min",
                "is the time after the rain, and --rain-file was not given",
                "option_not_applicable",
            )
        if end is not None:
            raise refuse_option(
                "recession_min",
                "the end of the model is --end or the rain plus --recession-min, not "
                "both",
                "exclusive_options",
            )
    if rain_file is None:
        for option, value in infiltration.items():
            if value is not None:
                raise refuse_option(
                    option,
                    "SFINCS infiltrates only rain, and --rain-file was not given",
                    "option_not_applicable",
                    "Drop the infiltration options of a model without rain.",
                )


def _prepare(
    *,
    dem_file: Sequence[str | os.PathLike[str]],
    dx_m: float,
    rain_file: str | os.PathLike[str] | None,
    boundary_file: Sequence[str | os.PathLike[str]] | None,
    water_level_edge_file: str | os.PathLike[str] | None,
    water_level_edge_layer: str | None,
    datum_name: str | None,
    datum_epoch: str | None,
    start: str | None,
    end: str | None,
    bbox: Sequence[float] | None,
    crs: str | None,
    geometry: str | os.PathLike[str] | None,
    layer: str | None,
    manning_n: float | None,
    manning_file: str | os.PathLike[str] | None,
    curve_number_file: str | os.PathLike[str] | None,
    retention_file: str | os.PathLike[str] | None,
    recession_min: float | None,
    outlet_file: str | os.PathLike[str] | None,
    outlet_layer: str | None,
    observation_points_file: str | os.PathLike[str] | None,
    cross_sections_file: str | os.PathLike[str] | None,
    cross_sections_layer: str | None,
    map_interval_min: float | None,
    maxima_interval_min: float | None,
    series_interval_s: float | None,
    landcover_file: (str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None),
    hsg_file: str | os.PathLike[str] | None,
    default_hsg: str | None,
    classes_file: str | os.PathLike[str] | None,
    building_raise_m: float | None,
) -> BuildOptions:
    """Check the combination of options and return them as ``BuildOptions``."""
    if not dem_file:
        raise refuse_option(
            "dem_file",
            "at least one elevation raster is required",
            "missing_option",
            "Give the terrain as a GeoTIFF, for Poland EPSG:2180.",
        )
    if dx_m <= 0:
        raise refuse_option("dx_m", "the cell size must be positive", "out_of_range")
    if bbox is not None and geometry is not None:
        raise refuse_option(
            "geometry",
            "a domain is --bbox or --geometry, not both",
            "exclusive_options",
            "Give the rectangle or the polygon of the domain.",
        )
    if bbox is not None and len(bbox) != 4:
        raise refuse_option(
            "bbox",
            f"four numbers are required (min_x,min_y,max_x,max_y), got {len(bbox)}",
            "invalid_bbox",
        )
    if bbox is not None and crs is None:
        raise refuse_option(
            "crs",
            "--bbox needs the CRS its numbers are in",
            "missing_option",
            "Give --crs, for example EPSG:2180 or EPSG:4326 (x is east or longitude).",
        )
    if crs is not None and bbox is None:
        raise refuse_option(
            "crs",
            "--crs describes --bbox, which was not given",
            "option_not_applicable",
        )
    if layer is not None and geometry is None:
        raise refuse_option(
            "layer",
            "--layer names a layer of --geometry, which was not given",
            "option_not_applicable",
        )
    if outlet_layer is not None and outlet_file is None:
        raise refuse_option(
            "outlet_layer",
            "--outlet-layer names a layer of --outlet-file, which was not given",
            "option_not_applicable",
        )
    if cross_sections_layer is not None and cross_sections_file is None:
        raise refuse_option(
            "cross_sections_layer",
            "--cross-sections-layer names a layer of --cross-sections-file, which was "
            "not given",
            "option_not_applicable",
        )
    for option, interval in (
        ("map_interval_min", map_interval_min),
        ("maxima_interval_min", maxima_interval_min),
        ("series_interval_s", series_interval_s),
    ):
        if interval is not None and interval <= 0:
            raise refuse_option(option, "the interval must be positive", "out_of_range")
    if manning_n is not None and manning_file is not None:
        raise refuse_option(
            "manning_file",
            "the roughness is --manning-n or --manning-file, not both",
            "exclusive_options",
        )
    if curve_number_file is not None and retention_file is not None:
        raise refuse_option(
            "retention_file",
            "the infiltration is --curve-number-file or --retention-file, not both",
            "exclusive_options",
            "SCS retention S in mm and the curve number say the same thing.",
        )
    if not landcover_file:
        for option, value in (
            ("hsg_file", hsg_file),
            ("default_hsg", default_hsg),
            ("classes_file", classes_file),
            ("building_raise_m", building_raise_m),
        ):
            if value is not None:
                raise refuse_option(
                    option,
                    f"--{option.replace('_', '-')} belongs to --landcover-file, which "
                    "was not given",
                    "option_not_applicable",
                    "Give the BDOT10k GeoPackage of the area with --landcover-file.",
                )
    else:
        if manning_n is not None or manning_file is not None:
            raise refuse_option(
                "landcover_file",
                "the roughness comes from the land cover, not from --manning-n or "
                "--manning-file",
                "exclusive_options",
                "Drop --landcover-file, or the Manning option; --classes-file changes "
                "the values of the land cover.",
            )
        if (hsg_file is not None or default_hsg is not None) and (
            curve_number_file is not None or retention_file is not None
        ):
            raise refuse_option(
                "hsg_file" if hsg_file is not None else "default_hsg",
                "the curve number comes from the land cover and the soil group, not "
                "from --curve-number-file or --retention-file",
                "exclusive_options",
                "Give the soil group, or the curve-number raster.",
            )
    if default_hsg is not None and default_hsg not in HSG_LETTERS:
        raise refuse_option(
            "default_hsg",
            f"the soil group is one of {', '.join(HSG_LETTERS)}, got {default_hsg!r}",
            "not_allowed",
        )
    if building_raise_m is not None and building_raise_m < 0:
        raise refuse_option(
            "building_raise_m", "the height must not be negative", "out_of_range"
        )
    if recession_min is not None and recession_min < 0:
        raise refuse_option(
            "recession_min", "--recession-min must not be negative", "out_of_range"
        )
    _forcing_options(
        rain_file=rain_file,
        boundary_file=boundary_file,
        water_level_edge_file=water_level_edge_file,
        water_level_edge_layer=water_level_edge_layer,
        datum_name=datum_name,
        datum_epoch=datum_epoch,
        end=end,
        recession_min=recession_min,
        infiltration={
            "curve_number_file": curve_number_file,
            "retention_file": retention_file,
            "hsg_file": hsg_file,
            "default_hsg": default_hsg,
        },
    )
    return BuildOptions(
        dem=tuple(Path(item) for item in dem_file),
        dx_m=float(dx_m),
        rain=_path(rain_file),
        boundary=tuple(Path(item) for item in boundary_file or ()),
        water_level_edge=_path(water_level_edge_file),
        water_level_edge_layer=water_level_edge_layer,
        datum_name=datum_name,
        datum_epoch=datum_epoch,
        start=start,
        stop=end,
        bbox=None if bbox is None else (bbox[0], bbox[1], bbox[2], bbox[3]),
        crs=crs,
        geometry=_path(geometry),
        layer=layer,
        manning=manning_n,
        manning_raster=_path(manning_file),
        curve_number_raster=_path(curve_number_file),
        retention_mm_raster=_path(retention_file),
        recession_min=None if recession_min is None else float(recession_min),
        outlet=_path(outlet_file),
        outlet_layer=outlet_layer,
        observation_points=_path(observation_points_file),
        cross_sections=_path(cross_sections_file),
        cross_sections_layer=cross_sections_layer,
        map_interval_min=map_interval_min,
        maxima_interval_min=maxima_interval_min,
        series_interval_s=series_interval_s,
        landcover=_paths(landcover_file),
        hsg=_path(hsg_file),
        default_hsg=default_hsg,
        classes=_path(classes_file),
        building_raise_m=0.0 if building_raise_m is None else float(building_raise_m),
    )


def _read_boundaries(options: BuildOptions) -> tuple[BoundaryFile, ...]:
    """Read the boundary files and check them against the options and SFINCS.

    The files are read in ``--check`` too, so that a plan fails on what a run would
    fail on and lists the files the boundaries need.
    """
    from hydraulik.boundary.forcing import read_boundary_files
    from hydraulik.engines.sfincs.boundary import check_boundaries
    from hydraulik.model.build import terrain_datum

    files = read_boundary_files(options.boundary)
    levels = [
        item.path
        for item in files
        if any(
            "water_level" in item.boundary.quantities_at(index)
            for index in range(len(item.boundary.places))
        )
    ]
    if levels and options.water_level_edge is None:
        raise refuse_option(
            "water_level_edge_file",
            f"the water level of {levels[0]} needs the edge of the domain where it "
            "applies",
            "missing_option",
            "Draw that edge as a line or a polygon (GeoPackage, GeoJSON, Shapefile) "
            "and give it with --water-level-edge-file.",
        )
    if not levels and options.water_level_edge is not None:
        raise refuse_option(
            "water_level_edge_file",
            "takes the water level of a --boundary-file, and no boundary has one",
            "option_not_applicable",
        )
    check_boundaries(files, terrain_datum=terrain_datum(options))
    return files


def _input_attribution(options: BuildOptions, *, tags: bool) -> Attribution:
    """Return the lines of Nogat DEV §20 that the path inputs carry (DEV-20.6).

    The ``ATTRIBUTION.txt`` beside each input, where a plain write of Kartograf
    leaves the lines of its data (G of GUGiK, SG of ISRIC SoilGrids), each directory
    read once, and, with ``tags``, the GeoTIFF tags ``attribution`` and
    ``terms_notice`` of each raster; in the order of the options.
    """
    rasters = {
        *options.dem,
        options.manning_raster,
        options.curve_number_raster,
        options.retention_mm_raster,
        options.hsg,
    }
    inputs = (
        *options.dem,
        options.geometry,
        options.manning_raster,
        options.curve_number_raster,
        options.retention_mm_raster,
        *options.landcover,
        options.hsg,
        options.outlet,
        options.water_level_edge,
        options.observation_points,
        options.cross_sections,
    )
    parts: list[Attribution] = []
    read: set[Path] = set()
    for path in inputs:
        if path is None:
            continue
        if path.absolute().parent not in read:
            read.add(path.absolute().parent)
            parts.append(read_attribution_file(path.parent))
        if tags and path in rasters:
            parts.append(read_raster_attribution(path))
    return Attribution.of(*parts)


def build_model(
    *,
    dem_file: Sequence[str | os.PathLike[str]],
    dx_m: float,
    rain_file: str | os.PathLike[str] | None = None,
    boundary_file: Sequence[str | os.PathLike[str]] | None = None,
    water_level_edge_file: str | os.PathLike[str] | None = None,
    water_level_edge_layer: str | None = None,
    datum_name: str | None = None,
    datum_epoch: str | None = None,
    start: str | None = None,
    end: str | None = None,
    bbox: Sequence[float] | None = None,
    crs: str | None = None,
    geometry: str | os.PathLike[str] | None = None,
    layer: str | None = None,
    manning_n: float | None = None,
    manning_file: str | os.PathLike[str] | None = None,
    curve_number_file: str | os.PathLike[str] | None = None,
    retention_file: str | os.PathLike[str] | None = None,
    recession_min: float | None = None,
    outlet_file: str | os.PathLike[str] | None = None,
    outlet_layer: str | None = None,
    observation_points_file: str | os.PathLike[str] | None = None,
    cross_sections_file: str | os.PathLike[str] | None = None,
    cross_sections_layer: str | None = None,
    map_interval_min: float | None = None,
    maxima_interval_min: float | None = None,
    series_interval_s: float | None = None,
    landcover_file: (
        str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None
    ) = None,
    hsg_file: str | os.PathLike[str] | None = None,
    default_hsg: SoilGroup | None = None,
    classes_file: str | os.PathLike[str] | None = None,
    building_raise_m: float | None = None,
    output_dir: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> ModelDocument | PlanDocument:
    """Write a SFINCS regular-grid model from rasters, rain and boundaries you supply.

    The terrain is averaged (or interpolated) onto a grid of ``dx_m`` cells that is
    aligned to ``dx_m``; the domain is a polygon, a rectangle or the cells with
    elevation; Manning ``n`` and the SCS curve number are uniform or rasters on the same
    grid, or are made from the BDOT10k land cover (``landcover_file``) and the
    hydrologic soil groups (``hsg_file``, ``default_hsg``); the rain is the table of
    ``rainfall build``; the boundaries are ``hydraulik-boundary/1`` files: a water level
    drives the cells of ``water_level_edge_file`` (``msk = 2``), a discharge enters at
    its place (a point source). Nothing reaches ``output_dir`` before every file is
    written and checked.

    Parameters
    ----------
    dem_file : sequence of path-like
        Elevation rasters (GeoTIFF) in a metric CRS with an EPSG code; the first sets
        the CRS of the model and wins where they overlap. The scale, the offset and the
        unit that a band declares are applied, so the model is in metres.
    dx_m : float
        Cell size [m].
    rain_file : path-like or None, optional
        Rain table (``time_min``, ``depth_mm``) from ``rainfall build``; it starts with
        the model. A model needs ``rain_file``, ``boundary_file`` or both.
    boundary_file : sequence of path-like or None, optional
        ``hydraulik-boundary/1`` files (``boundary build``): water levels (time series
        or a harmonic tide) and discharges, in any CRS the files declare. The water
        levels are of one kind and on the datum of the terrain.
    water_level_edge_file : path-like or None, optional
        Lines or polygons where the water level of the boundaries applies: the cells
        they touch on the edge of the domain take it (``msk = 2``). Required with a
        water level, refused without one.
    water_level_edge_layer : str or None, optional
        Layer of ``water_level_edge_file``; the first layer when not given.
    datum_name, datum_epoch : str or None, optional
        The vertical datum of the elevation rasters and its epoch, for example
        ``PL-EVRF2007-NH`` and ``2000.0``; both or neither. Required with a water level,
        which must be on the same datum.
    start, end : str or None, optional
        The period of the model as ISO 8601 UTC instants. By default the common span of
        the time-series boundaries; without a time series the start is
        2000-01-01T00:00:00Z and the end the rain plus ``recession_min`` (a tide without
        rain needs ``end``). Inside the span of the time series when there is one.
    bbox : sequence of float or None, optional
        ``min_x, min_y, max_x, max_y`` of the domain in ``crs``. At most one of
        ``bbox`` and ``geometry``; with neither the domain is every cell with elevation.
    crs : str or None, optional
        CRS of ``bbox``, for example ``"EPSG:2180"``. Required with ``bbox``.
    geometry : path-like or None, optional
        Polygon file (GeoPackage, GeoJSON, Shapefile) of the domain.
    layer : str or None, optional
        Layer of ``geometry``; the first layer when not given.
    manning_n : float or None, optional
        Uniform Manning ``n`` [s/m^(1/3)]; 0.04 when no Manning option is given.
    manning_file : path-like or None, optional
        Manning ``n`` per cell; at most one of ``manning_n`` and ``manning_file``.
    curve_number_file, retention_file : path-like or None, optional
        SCS curve number per cell, or SCS retention ``S`` [mm] per cell turned into
        the curve number (spec ``scs_curve_number`` of ``docs/FORMULAS.md``); at most
        one of them; none switches infiltration off. Need ``rain_file``: SFINCS
        infiltrates only rain.
    recession_min : float or None, optional
        Minutes the simulation lasts after the rain; 60 when not given. Needs
        ``rain_file``; not with ``end`` or a time-series boundary, which set the end.
    outlet_file, outlet_layer : path-like or None, optional
        Geometries (lines, points or polygons) where the water leaves the domain, and
        their layer; only the cells on the edge of the domain become outflow cells.
        Without an outlet and a water-level edge the boundary is closed.
    observation_points_file : path-like or None, optional
        Station table (``name``, ``x_m``, ``y_m`` in the CRS of the model).
    cross_sections_file, cross_sections_layer : path-like or None, optional
        Lines with a column ``name``, and their layer: SFINCS writes the discharge
        through each to ``sfincs_his.nc``, positive towards the left of the direction
        the line is drawn in. Drawn from the left bank to the right one, looking
        downstream, a line counts the flow of its river as positive.
    map_interval_min, maxima_interval_min : float or None, optional
        Minutes between two maps of the water depth, and between two maps of the
        maxima, which the results put together again. The whole run when not given:
        the depth at the start and at the end, the maxima once. The run must be a whole
        number of intervals.
    series_interval_s : float or None, optional
        Seconds between two values at the stations and the cross-sections, 60 when not
        given. Each is the flow or the level of that moment, not a mean.
    landcover_file : path-like, sequence of path-like or None, optional
        BDOT10k GeoPackage, or one of each county of the domain (``terrain download``
        writes them to ``landcover/``): Manning
        ``n`` and, with a soil group, the curve number are made from its classes
        (``docs/LAND_COVER.md``) and written as ``hydraulik_manning.tif`` and
        ``hydraulik_curve-number.tif``. Excludes ``manning_n`` and ``manning_file``.
    hsg_file : path-like or None, optional
        Raster of hydrologic soil groups (uint8: 1 A to 4 D, 0 no data; the nearest
        cell is taken). Needs ``landcover_file`` and ``rain_file``; excludes
        ``curve_number_file`` and ``retention_file``.
    default_hsg : {"A", "B", "C", "D"} or None, optional
        The soil group of the cells that ``hsg_file`` does not cover, or of every cell
        when there is no ``hsg_file``. Needs ``landcover_file`` and ``rain_file``.
    classes_file : path-like or None, optional
        CSV that replaces values of the shipped class table: a ``class`` column and any
        of ``manning_n`` and ``cn_a`` to ``cn_d``. Needs ``landcover_file``.
    building_raise_m : float or None, optional
        Height [m] by which the cells that are half or more under roofs are raised, so
        the water runs round the buildings (the roughness of a roof then applies); 0
        when not given: the buildings are ground that the water crosses. Needs
        ``landcover_file``.
    output_dir : path-like
        Directory for the model files; created when missing.
    force : bool, optional
        Replace files that exist.
    check : bool, optional
        Plan without effects: the files, the grid, the period and what is missing.

    Returns
    -------
    ModelDocument or PlanDocument
        ``hydraulik-model/1`` with the grid, the inputs that were used and the files,
        or the ``hydraulik-plan/1`` of ``check``. The notices name the defaults that
        were applied, the gaps that were found and a raster left under its old name
        (``old_file_name``). The attribution of the rain, of every boundary and of the
        other inputs (the ``ATTRIBUTION.txt`` beside each file, the tags
        ``attribution`` and ``terms_notice`` of a raster) goes into ``ATTRIBUTION.txt``
        and the document.

    Raises
    ------
    InvalidInputError
        If the options do not go together (reasons ``missing_option``,
        ``exclusive_options``, ``option_not_applicable``, ``not_allowed``,
        ``out_of_range``, ``invalid_bbox``, ``invalid_crs``, ``duplicate_boundary``),
        the domain is empty (``empty_domain``) or too large (``grid_too_large``), the
        outlet or the water-level edge is outside the domain or not on its edge, a
        station or a discharge point is outside it (``source_outside_domain``), the
        water levels are on another datum than the terrain (``datum_mismatch``,
        ``datum_missing``) or of two kinds (``mixed_water_level_kinds``), or the period
        is not inside the common span of the time series (``out_of_range``,
        ``no_common_period``, ``invalid_time``).
    NotFoundError
        If an input file does not exist.
    InputDataError
        If a raster, a vector file, a table or a boundary file cannot be read, the
        terrain does not cover the domain (``dem_gaps``) or the Manning raster does not
        (``manning_gaps``) or holds no Manning n (``out_of_range``), an elevation raster
        does not declare the code of its gaps (``nodata_undeclared``), a raster is in a
        unit of another quantity (``unit_mismatch``), the soil raster is not one of
        soil groups (``invalid_hsg``), or the land cover or the class table cannot be
        used (``landcover_layers_missing``, ``invalid_classes_table``).
    UnsupportedError
        If the CRS of the first elevation raster is not a metric EPSG CRS, or a
        boundary holds what SFINCS is not driven by (``boundary_quantity_unsupported``)
        or a constituent outside Delft3D's table (``constituent_unsupported``).
    MissingDependencyError
        If the ``model`` extra, or the ``sfincs`` extra for a boundary, is not
        installed.
    ConflictError
        If an output exists without ``force``, or the directory is inside a store.

    Examples
    --------
    >>> build_model(dem_file=[], dx_m=5.0, rain_file="rain.csv", output_dir="model")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.InvalidInputError: --dem-file: at least one elevation raster \
is required
    """
    options = _prepare(
        dem_file=dem_file,
        dx_m=dx_m,
        rain_file=rain_file,
        boundary_file=boundary_file,
        water_level_edge_file=water_level_edge_file,
        water_level_edge_layer=water_level_edge_layer,
        datum_name=datum_name,
        datum_epoch=datum_epoch,
        start=start,
        end=end,
        bbox=bbox,
        crs=crs,
        geometry=geometry,
        layer=layer,
        manning_n=manning_n,
        manning_file=manning_file,
        curve_number_file=curve_number_file,
        retention_file=retention_file,
        recession_min=recession_min,
        outlet_file=outlet_file,
        outlet_layer=outlet_layer,
        observation_points_file=observation_points_file,
        cross_sections_file=cross_sections_file,
        cross_sections_layer=cross_sections_layer,
        map_interval_min=map_interval_min,
        maxima_interval_min=maxima_interval_min,
        series_interval_s=series_interval_s,
        landcover_file=landcover_file,
        hsg_file=hsg_file,
        default_hsg=default_hsg,
        classes_file=classes_file,
        building_raise_m=building_raise_m,
    )
    packages = _PACKAGES + (_BOUNDARY_PACKAGES if options.boundary else ())
    if not check:
        require_extras(*packages)
    missing = missing_extras(packages)
    files = _read_boundaries(options) if options.boundary and not missing else ()
    roles: tuple[str, ...] = ()
    if files:
        from hydraulik.engines.sfincs.boundary import boundary_roles

        roles = boundary_roles(files)
    attribution = Attribution.of(
        read_csv_attribution(options.rain) if options.rain else Attribution(),
        *(item.boundary.attribution for item in files),
        _input_attribution(options, tags="rasterio" not in missing),
    )
    names = options.planned_names(roles) + attribution_names(attribution, output_dir)
    plan = plan_directory(output_dir, names, force=force, merged=(ATTRIBUTION_NAME,))
    if check:
        return _plan(options, files, names, plan, missing)
    from hydraulik.engines.sfincs.model import write_model
    from hydraulik.model.build import build_inputs
    from hydraulik.terrain.grid import write_grid_raster

    with recording():  # the GeoTIFFs carry the versions of the formulas that ran
        built = build_inputs(options, files)
        with Writer(plan) as writer:
            write_model(writer.staging, built.inputs)
            for name, (values, tags) in built.rasters.items():
                write_grid_raster(
                    writer.staging / name, built.inputs.grid, values, tags=tags
                )
            write_attribution(writer, attribution)
            records = writer.commit()
    document = ModelDocument(**built.report, files=file_dicts(records))
    document.attribute(attribution)
    document.notices.extend(built.notices)
    document.notices.extend(old_name_notices(plan.directory, OLD_RASTER_NAMES, names))
    return document


def _plan(
    options: BuildOptions,
    files: Sequence[BoundaryFile],
    names: tuple[str, ...],
    plan: WritePlan,
    missing: list[str],
) -> PlanDocument:
    """Return the ``hydraulik-plan/1`` of ``--check``."""
    edge = ", the water-level edge" if options.water_level_edge else ""
    steps = [
        f"put {len(options.dem)} elevation raster(s) on a grid of "
        f"{options.dx_m:g} m cells",
        f"fill the domain, Manning n, the curve number, the outlet{edge} and the "
        "stations",
    ]
    if options.landcover:
        steps.insert(1, _landcover_step(options))
    if options.rain is not None:
        steps.append(f"read {options.rain} and write its rain from the start")
    if options.boundary:
        steps.append(
            f"read {len(options.boundary)} boundary file(s) and write their water "
            "levels and discharges"
        )
    steps += [
        "write the files of the model",
        f"move {', '.join(names)} into {plan.directory}",
    ]
    if not missing:
        from hydraulik.boundary.model import utc_text
        from hydraulik.data.tables import read_rain_table
        from hydraulik.model.build import model_period, plan_grid

        grid, _, domain, _ = plan_grid(options)
        steps.insert(
            0,
            f"the domain is {domain['source']}: a grid of {grid.columns} x "
            f"{grid.rows} cells of {grid.dx_m:g} m in EPSG:{grid.epsg}",
        )
        rain = read_rain_table(options.rain) if options.rain is not None else None
        period = model_period(options, files, rain)
        steps.insert(
            1,
            f"run from {utc_text(period.start_s)} (tref and tstart) to "
            f"{utc_text(period.stop_s)}",
        )
    return PlanDocument.from_write_plan(
        plan, steps=steps, blockers=[extra_blocker(name) for name in missing]
    )
