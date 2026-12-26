"""The grid of a model and the rasters that fill it (ADR-0004).

A model is built on a regular grid of square cells that is aligned to its cell size: the
corner of the grid is a multiple of ``dx_m``, so models built from the same terrain with
the same cell size share their cell edges. The CRS of the grid is the CRS of the first
elevation raster; it must be projected, in metres and have an EPSG code (SFINCS reads
``epsg`` and ``dx`` in metres).

Every array that this module returns is shaped ``(rows, columns)`` with row 0 at the
**south** edge, the order of SFINCS (:mod:`hydraulik.engines.sfincs.model`); a raster is
north-up on disk and is flipped here, so nothing else has to think about it.

A raster is brought onto the grid with ``rasterio.warp.reproject``: the mean of the
source cells when they are finer than the grid (a 1 m terrain averaged to 5 m keeps
the volume of the terrain), bilinear interpolation otherwise. A cell that no source
cell covers is NaN. The scale, the offset and the unit that a band declares are applied
(:func:`resample_raster`), and an elevation raster with an undeclared code of a gap is
refused (:func:`resample_elevation`). Needs the ``model`` extra.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._formula_versions import as_tag, current
from hydraulik._optional import require
from hydraulik.data.names import height_system
from hydraulik.engines.sfincs.model import RegularGrid
from hydraulik.exceptions import (
    InputDataError,
    InvalidInputError,
    NotFoundError,
    UnsupportedError,
)
from hydraulik.nogat_formulas import UNITS, Source, TierBSpec, convert

__all__ = [
    "MAX_CELLS",
    "NODATA",
    "RASTER_SCHEMA",
    "TIER_B",
    "Extent",
    "Resampled",
    "edge_cells",
    "grid_for_extent",
    "model_epsg",
    "polygon_mask",
    "raster_extent",
    "raster_height_system",
    "read_geometry",
    "read_layer",
    "resample_codes",
    "resample_elevation",
    "resample_raster",
    "write_grid_raster",
]

MAX_CELLS: Final = 25_000_000
"""The most cells a model may have: about 200 MB for each array of the build."""

NODATA: Final = -9999.0
"""The no-data value of the GeoTIFFs that Hydraulik writes."""

RASTER_SCHEMA: Final = "hydraulik-raster/1"
"""The id of their form, the tag ``hydraulik_schema``: one ``float32`` band in the CRS
of the model, whose quantity the tag ``variable`` names (docs/USAGE.md)."""

Float = NDArray[np.float64]
Bool = NDArray[np.bool_]
Extent = tuple[float, float, float, float]
"""``(min_x, min_y, max_x, max_y)`` in the CRS of the grid [m]."""

_LENGTH_NAMES: Final = {
    "metre": "m",
    "metres": "m",
    "meter": "m",
    "meters": "m",
    "centimetre": "cm",
    "centimetres": "cm",
    "centimeter": "cm",
    "centimeters": "cm",
    "millimetre": "mm",
    "millimetres": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "foot": "ft",
    "feet": "ft",
    "inch": "in",
    "inches": "in",
}
"""The words GDAL's drivers write for a unit of length, by the key of the units table;
the keys themselves (``m``, ``cm``) are known too."""

_GAP_CODES: Final = (-9999.0, -32767.0, -32768.0, -99999.0)
"""The usual codes of a gap in an elevation raster."""

ELEVATION_LIMIT_M: Final = 9000.0
"""No bed of a flood model lies further from 0 m: what does is the code of a gap."""


@dataclass(frozen=True)
class Resampled:
    """A raster on the grid and how it got there.

    Attributes
    ----------
    values : ndarray
        The raster on the grid, shape ``(rows, columns)``, row 0 south; NaN where no
        source cell covers the cell or the source has no data.
    cell_size_m : float
        Cell size of the source in the CRS of the grid [m].
    resampling : {"average", "bilinear"}
        How the source was brought onto the grid.
    converted_from : str or None
        The unit of the band, when the values were converted from it.
    unread_unit : str or None
        The text the band has as its unit, when no unit is known by it: the values were
        taken as they are.
    """

    values: Float
    cell_size_m: float
    resampling: str
    converted_from: str | None = None
    unread_unit: str | None = None


def _open(path: Path) -> Any:
    """Open a raster, or raise ``not_found`` or ``data_error`` with its name."""
    rasterio = require("rasterio", "model")
    if not path.is_file():
        raise NotFoundError(
            f"raster not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )
    try:
        return rasterio.open(path)
    except Exception as exc:  # noqa: BLE001 - rasterio raises several error types
        raise InputDataError(
            f"{path.name} is not a raster that GDAL can read: {exc}",
            details={"path": str(path)},
            hint="Give a GeoTIFF or another raster with a CRS.",
            reason="raster_unreadable",
        ) from exc


def _systems(crs: Any) -> tuple[Any, str | None]:
    """Return the horizontal CRS of a raster and the key of its system of heights.

    A raster of heights may have both in one compound CRS (``EPSG:2180+9651``, Nogat
    DAT-5.2). The grid is made in the horizontal part.
    """
    pyproj = require("pyproj", "model")
    whole = pyproj.CRS.from_wkt(crs.to_wkt())
    if not whole.is_compound:
        return crs, None
    horizontal, vertical = whole.sub_crs_list[:2]
    authority = vertical.to_authority()
    name = vertical.name if authority is None else ":".join(authority)
    rasterio = require("rasterio", "model")
    return rasterio.crs.CRS.from_wkt(horizontal.to_wkt()), height_system(name)


def raster_height_system(path: Path) -> str | None:
    """Return the system of heights that an elevation raster names in its CRS.

    Parameters
    ----------
    path : Path
        The raster.

    Returns
    -------
    str or None
        A key of Nogat DAT-5.2 (``EPSG:9651``); ``None`` when the raster names none.
    """
    with _open(path) as source:
        return None if source.crs is None else _systems(source.crs)[1]


def _no_crs(path: Path) -> InputDataError:
    """Return the refusal of a raster that names no CRS, with the way to give it one."""
    hint = "Assign the CRS of the data to the raster, for Poland EPSG:2180."
    if path.suffix.lower() == ".asc":
        hint = (
            f"An ASC grid names its CRS in {path.stem}.prj beside it: `kartograf "
            "elevation download --prj` writes that file with the sheets of GUGiK."
        )
    return InputDataError(
        f"{path.name} has no CRS",
        details={"path": str(path)},
        hint=hint,
        reason="crs_missing",
    )


def model_epsg(path: Path) -> int:
    """Return the EPSG code of the CRS of a raster, which becomes the CRS of the model.

    Parameters
    ----------
    path : Path
        The first elevation raster.

    Returns
    -------
    int
        The EPSG code of its projected CRS.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the raster has no CRS (reason ``crs_missing``) or cannot be read.
    UnsupportedError
        If the CRS has no EPSG code, is not projected or is not in metres (reason
        ``crs_not_supported``).
    """
    with _open(path) as source:
        crs = source.crs
    if crs is None:
        raise _no_crs(path)
    crs, _ = _systems(crs)
    epsg = crs.to_epsg()
    if epsg is None or not crs.is_projected or crs.linear_units_factor[1] != 1.0:
        raise UnsupportedError(
            f"the CRS of {path.name} is not projected, in metres, with an EPSG code",
            details={"path": str(path), "crs": crs.to_string()[:80]},
            hint="Reproject the raster to a metric CRS, for Poland EPSG:2180.",
            reason="crs_not_supported",
        )
    return int(epsg)


def raster_extent(path: Path, epsg: int) -> Extent:
    """Return the bounds of a raster in the CRS of the model.

    Parameters
    ----------
    path : Path
        The raster.
    epsg : int
        EPSG code of the CRS of the model.

    Returns
    -------
    tuple of float
        ``(min_x, min_y, max_x, max_y)`` [m]; for another CRS the box that holds the
        reprojected raster.
    """
    warp = require("rasterio.warp", "model")
    with _open(path) as source:
        if source.crs is None:
            raise _no_crs(path)
        bounds = warp.transform_bounds(
            _systems(source.crs)[0], f"EPSG:{epsg}", *source.bounds, densify_pts=21
        )
    return (float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))


def grid_for_extent(extent: Extent, dx_m: float, epsg: int) -> RegularGrid:
    """Return the grid of cells of ``dx_m`` that covers an extent, aligned to ``dx_m``.

    The lower-left corner is rounded down to a multiple of ``dx_m``, so grids of the
    same cell size built from different areas share their cell edges.

    Parameters
    ----------
    extent : tuple of float
        ``(min_x, min_y, max_x, max_y)`` [m].
    dx_m : float
        Cell size [m].
    epsg : int
        EPSG code of the CRS of the extent.

    Returns
    -------
    RegularGrid
        The grid.

    Raises
    ------
    InvalidInputError
        If the extent is empty or the grid would have more than :data:`MAX_CELLS` cells
        (reason ``grid_too_large``).

    Examples
    --------
    >>> grid = grid_for_extent((101.0, 202.0, 119.5, 209.0), 5.0, 2180)
    >>> (grid.x0_m, grid.y0_m, grid.columns, grid.rows)
    (100.0, 200.0, 4, 2)
    """
    min_x, min_y, max_x, max_y = extent
    if not (max_x > min_x and max_y > min_y) or dx_m <= 0:
        raise InvalidInputError(
            "the extent of the domain is empty",
            details={"option": "dx_m", "value": dx_m},
            reason="empty_domain",
        )
    x0 = math.floor(min_x / dx_m + 1e-9) * dx_m
    y0 = math.floor(min_y / dx_m + 1e-9) * dx_m
    columns = math.ceil(round((max_x - x0) / dx_m, 6))
    rows = math.ceil(round((max_y - y0) / dx_m, 6))
    if columns * rows > MAX_CELLS:
        raise InvalidInputError(
            f"the grid would have {columns} x {rows} = {columns * rows} cells, "
            f"more than {MAX_CELLS}",
            details={"option": "dx_m", "value": dx_m, "columns": columns, "rows": rows},
            hint="Use a larger --dx-m or a smaller domain (--bbox or --geometry).",
            reason="grid_too_large",
        )
    return RegularGrid(float(x0), float(y0), float(dx_m), columns, rows, epsg)


def _transform(grid: RegularGrid) -> Any:
    """Return the affine transform of the north-up version of the grid."""
    transform = require("rasterio.transform", "model")
    return transform.from_origin(
        grid.x0_m, grid.y0_m + grid.rows * grid.dx_m, grid.dx_m, grid.dx_m
    )


def _length_factor(path: Path, declared: str, unit: str) -> float | None:
    """Return the factor from the declared unit of a band to ``unit``.

    ``None`` stands for a text that names no known unit; a unit of another quantity is
    refused.
    """
    text = declared.strip().lower()
    key = _LENGTH_NAMES.get(text, text)
    known = {
        name.lower(): item
        for item in UNITS.values()
        for name in (item.name, item.text, item.cf)
        if name
    }.get(key)
    if known is None:
        return None
    if known.quantity != UNITS[unit].quantity:
        raise InputDataError(
            f"{path.name} is in {declared}, and a length in {unit} is expected",
            details={"path": str(path), "unit": declared, "expected": unit},
            hint="Give the raster of the quantity that the option names, or correct "
            "the unit of its band.",
            reason="unit_mismatch",
        )
    return convert(1.0, known.name, unit)


def resample_raster(
    path: Path, grid: RegularGrid, *, unit: str | None = None
) -> Resampled:
    """Bring band 1 of a raster onto the grid.

    The scale and the offset of the band are applied, as every reader of GDAL's data
    model must (an elevation is often stored as whole centimetres with a scale of
    0.01).

    Parameters
    ----------
    path : Path
        The raster; its nodata value marks cells without data.
    grid : RegularGrid
        The grid to fill.
    unit : str or None, optional
        The unit of length the values are wanted in, a key of the units table. A band
        that declares another unit of length is converted; ``None`` reads the numbers
        as they are, for a quantity without a unit of length.

    Returns
    -------
    Resampled
        The values on the grid (row 0 south, NaN where there is no data), the cell size
        of the source and the resampling that was used: ``average`` when the source
        cells are finer than the grid, ``bilinear`` otherwise.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the raster cannot be read, has no CRS or is in a unit of another quantity
        (reason ``unit_mismatch``).
    """
    rasterio = require("rasterio", "model")
    enums = require("rasterio.enums", "model")
    warp = require("rasterio.warp", "model")
    target = f"EPSG:{grid.epsg}"
    converted_from = unread_unit = None
    factor = 1.0
    destination = np.full(grid.shape, np.nan, dtype=np.float64)
    with _open(path) as source:
        if source.crs is None:
            raise _no_crs(path)
        crs, _ = _systems(source.crs)
        if crs == rasterio.crs.CRS.from_string(target):
            cell_size = abs(float(source.res[0]))
        else:
            transform, _, _ = warp.calculate_default_transform(
                crs, target, source.width, source.height, *source.bounds
            )
            cell_size = abs(float(transform.a))
        method = (
            enums.Resampling.average
            if cell_size < grid.dx_m - 1e-9
            else enums.Resampling.bilinear
        )
        warp.reproject(
            source=rasterio.band(source, 1),
            destination=destination,
            src_crs=crs,
            dst_transform=_transform(grid),
            dst_crs=target,
            src_nodata=source.nodata,
            dst_nodata=np.nan,
            resampling=method,
        )
        scale, offset = float(source.scales[0]), float(source.offsets[0])
        declared = source.units[0]
    if unit is not None and declared:
        found = _length_factor(path, declared, unit)
        if found is None:
            unread_unit = declared
        elif found != 1.0:
            factor, converted_from = found, declared
    # the mean and the interpolation are linear, so the order does not matter
    if (scale * factor, offset) != (1.0, 0.0):
        destination = (destination * scale + offset) * factor
    destination[~np.isfinite(destination)] = np.nan
    return Resampled(
        np.flipud(destination), cell_size, method.name, converted_from, unread_unit
    )


def _undeclared_gap(path: Path, factor: float) -> float | None:
    """Return a value of band 1 that can only be the code of a gap, or ``None``.

    Read block by block, and only when the band declares no number as its nodata: a
    program that writes NaN for its own gaps may leave the code of another.
    """
    with _open(path) as source:
        if source.nodata is not None and not math.isnan(source.nodata):
            return None
        scale, offset = float(source.scales[0]), float(source.offsets[0])
        for _, window in source.block_windows(1):
            block = source.read(1, window=window)
            far = block[(block <= -ELEVATION_LIMIT_M) | (block >= ELEVATION_LIMIT_M)]
            if not far.size:
                continue
            metres = (far.astype(np.float64) * scale + offset) * factor
            code = np.isin(far, _GAP_CODES) | (np.abs(metres) >= ELEVATION_LIMIT_M)
            if code.any():
                return float(far[code][0])
    return None


def resample_elevation(path: Path, grid: RegularGrid) -> Resampled:
    """Bring an elevation raster onto the grid, in metres, and refuse a gap in it.

    A raster that marks its gaps by a number and does not declare it (``nodata``)
    would give the model pits of kilometres, or, averaged, of some metres.

    Parameters
    ----------
    path : Path
        The elevation raster.
    grid : RegularGrid
        The grid to fill.

    Returns
    -------
    Resampled
        As :func:`resample_raster`, the values in metres.

    Raises
    ------
    NotFoundError, InputDataError
        As :func:`resample_raster`, and if a value is the code of a gap that the raster
        does not declare, or lies beyond :data:`ELEVATION_LIMIT_M` (reason
        ``nodata_undeclared``).
    """
    layer = resample_raster(path, grid, unit="m")
    factor = (
        1.0
        if layer.converted_from is None
        else _length_factor(path, layer.converted_from, "m") or 1.0
    )
    code = _undeclared_gap(path, factor)
    if code is None:
        far = layer.values[np.abs(layer.values) >= ELEVATION_LIMIT_M]
        code = float(far[0]) if far.size else None
    if code is not None:
        raise InputDataError(
            f"{path.name} has the value {code:g}, which is no elevation, and does not "
            "declare it as its nodata value",
            details={"path": str(path), "value": code},
            hint="Declare it: gdal_translate -a_nodata <value> in.tif out.tif.",
            reason="nodata_undeclared",
        )
    return layer


def resample_codes(path: Path, grid: RegularGrid) -> NDArray[np.uint8]:
    """Bring band 1 of a raster of class codes onto the grid by the nearest cell.

    A class raster (the hydrologic soil groups) must not be averaged or interpolated:
    the code of the source cell that holds the centre of a cell of the grid is taken.

    Parameters
    ----------
    path : Path
        The raster; its no-data value and the area it does not cover give code 0.
    grid : RegularGrid
        The grid to fill.

    Returns
    -------
    ndarray of uint8
        The codes on the grid, shape ``(rows, columns)``, row 0 south; 0 where there is
        no data. A value that is not a whole number from 0 to 255 becomes 0.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the raster cannot be read or has no CRS.
    """
    rasterio = require("rasterio", "model")
    enums = require("rasterio.enums", "model")
    warp = require("rasterio.warp", "model")
    destination = np.full(grid.shape, np.nan, dtype=np.float32)
    with _open(path) as source:
        if source.crs is None:
            raise _no_crs(path)
        warp.reproject(
            source=rasterio.band(source, 1),
            destination=destination,
            src_crs=_systems(source.crs)[0],
            dst_transform=_transform(grid),
            dst_crs=f"EPSG:{grid.epsg}",
            src_nodata=source.nodata,
            dst_nodata=np.nan,
            resampling=enums.Resampling.nearest,
        )
    whole = np.isfinite(destination) & (destination == np.rint(destination))
    valid = whole & (destination >= 0) & (destination <= 255)
    codes: NDArray[np.uint8] = np.flipud(
        np.where(valid, np.rint(destination), 0).astype(np.uint8)
    )
    return codes


def write_grid_raster(
    path: Path,
    grid: RegularGrid,
    values: Float,
    *,
    tags: dict[str, str] | None = None,
) -> None:
    """Write an array on the grid as a GeoTIFF in the CRS of the model.

    Every GeoTIFF Hydraulik writes comes from here: it carries the tag
    ``hydraulik_schema`` with :data:`RASTER_SCHEMA` (Nogat DAT-6.4) and the tag
    ``formula_versions``, the ``formula_version`` of each Tier A formula that ran in
    the operation before it (Nogat CMP-2.8, :func:`hydraulik._formula_versions.current`;
    compact JSON, by the name of the spec), unless none ran.

    Parameters
    ----------
    path : Path
        The file to create; it is overwritten.
    grid : RegularGrid
        The grid; ``values`` has its shape, row 0 at the south.
    values : ndarray
        One value per cell; a value that is not finite becomes :data:`NODATA`.
    tags : dict of str to str or None, optional
        Tags of the dataset (the variable, what it was made from).

    Raises
    ------
    MissingDependencyError
        If rasterio is not installed (extra ``model``).
    """
    rasterio = require("rasterio", "model")
    north_up = np.flipud(values)
    data = np.where(np.isfinite(north_up), north_up, NODATA).astype(np.float32)
    written = {"hydraulik_schema": RASTER_SCHEMA, **(tags or {})}
    versions = current()
    if versions:
        written["formula_versions"] = as_tag(versions)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=grid.rows,
        width=grid.columns,
        count=1,
        dtype="float32",
        crs=f"EPSG:{grid.epsg}",
        transform=_transform(grid),
        nodata=NODATA,
        compress="deflate",
    ) as target:
        target.write(data, 1)
        target.update_tags(**written)


def read_layer(path: Path, layer: str | None, epsg: int) -> Any:
    """Read a vector layer in the model CRS, without the features that hold no shape.

    Parameters
    ----------
    path : Path
        A vector file that geopandas reads (GeoPackage, GeoJSON, Shapefile, ...).
    layer : str or None
        The layer of a multi-layer file; the first layer when ``None``.
    epsg : int
        EPSG code of the CRS of the model; the geometries are reprojected to it.

    Returns
    -------
    geopandas.GeoDataFrame
        The features with a geometry and their fields.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If it cannot be read, has no CRS (reason ``crs_missing``) or holds no geometry
        (reason ``empty_geometry``).
    """
    geopandas = require("geopandas", "model")
    if not path.is_file():
        raise NotFoundError(
            f"vector file not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )
    try:
        frame = geopandas.read_file(path, layer=layer)
    except Exception as exc:  # noqa: BLE001 - the readers raise several error types
        raise InputDataError(
            f"{path.name} cannot be read as a vector layer: {exc}",
            details={"path": str(path), "layer": layer},
            hint="Name an existing layer of the file.",
            reason="vector_unreadable",
        ) from exc
    if frame.crs is None:
        raise InputDataError(
            f"{path.name} has no CRS",
            details={"path": str(path)},
            hint="Assign the CRS of the data to the layer.",
            reason="crs_missing",
        )
    frame = frame.to_crs(epsg=epsg)
    frame = frame[frame.geometry.notna() & ~frame.geometry.is_empty]
    if frame.empty:
        raise InputDataError(
            f"{path.name} holds no geometry",
            details={"path": str(path), "layer": layer},
            reason="empty_geometry",
        )
    return frame


def read_geometry(path: Path, layer: str | None, epsg: int) -> Any:
    """Read a vector file and return its geometries as one shape in the model CRS.

    Parameters
    ----------
    path : Path
        A vector file that geopandas reads (GeoPackage, GeoJSON, Shapefile, ...).
    layer : str or None
        The layer of a multi-layer file; the first layer when ``None``.
    epsg : int
        EPSG code of the CRS of the model; the geometries are reprojected to it.

    Returns
    -------
    shapely.geometry.base.BaseGeometry
        The union of every geometry of the layer.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If it cannot be read, has no CRS (reason ``crs_missing``) or holds no geometry
        (reason ``empty_geometry``).
    """
    return read_layer(path, layer, epsg).geometry.union_all()


def polygon_mask(shape: Any, grid: RegularGrid, *, all_touched: bool) -> Bool:
    """Mark the cells of the grid that a shape covers.

    Parameters
    ----------
    shape : shapely geometry
        In the CRS of the grid.
    grid : RegularGrid
        The grid.
    all_touched : bool
        True marks every cell the shape touches (a line or a point of an outlet), False
        only the cells whose centre lies inside it (a domain).

    Returns
    -------
    ndarray of bool
        Shape ``(rows, columns)``, row 0 south.
    """
    features = require("rasterio.features", "model")
    mask = features.rasterize(
        [(shape, 1)],
        out_shape=grid.shape,
        transform=_transform(grid),
        fill=0,
        all_touched=all_touched,
        dtype="uint8",
    )
    marked: Bool = np.flipud(mask).astype(bool)
    return marked


def edge_cells(active: Bool) -> Bool:
    """Return the active cells that touch the edge of the domain.

    A cell is on the edge when one of its four neighbours is not active or lies outside
    the grid.

    Parameters
    ----------
    active : ndarray of bool
        The domain.

    Returns
    -------
    ndarray of bool
        The cells of ``active`` with a neighbour outside the domain.

    Examples
    --------
    >>> import numpy as np
    >>> int(edge_cells(np.ones((3, 3), dtype=bool)).sum())
    8
    """
    padded = np.pad(active, 1, constant_values=False)
    inside = padded[2:, 1:-1] & padded[:-2, 1:-1] & padded[1:-1, 2:] & padded[1:-1, :-2]
    result: Bool = active & ~inside
    return result


_ADR_0004: Final = Source(
    citation="Hydraulik, ADR-0004: Write the regular-grid SFINCS model ourselves, "
    "without hydromt_sfincs",
    locator="Decision",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0004-own-regular-grid-writer.md",
)
_SFINCS: Final = Source(
    citation="Deltares. SFINCS documentation, Input: grid and mask (msk)",
    locator="a regular grid of x0, y0, dx, mmax, nmax; cells exchange water across "
    "their four sides",
    url="https://sfincs.readthedocs.io/en/latest/input.html",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="grid_corner",
        function="hydraulik.terrain.grid.grid_for_extent",
        definition="The grid of cells of dx_m over an extent: the lower-left corner "
        "floor(min / dx_m) dx_m, and ceil((max - corner) / dx_m) columns and rows.",
        convention="The corner on a multiple of dx_m, so grids of one cell size share "
        "their edges; a ratio within 1e-9 of a whole number counts as whole and the "
        "counts are rounded to six decimals before the ceiling.",
        source=_ADR_0004,
    ),
    TierBSpec(
        name="grid_edge_cells",
        function="hydraulik.terrain.grid.edge_cells",
        definition="The active cells of which one of the four neighbours is not "
        "active or lies outside the grid.",
        convention="Neighbours by sides (four), not corners.",
        source=_SFINCS,
    ),
    TierBSpec(
        name="grid_cell_of",
        function="hydraulik.engines.sfincs.model.RegularGrid.cell_of",
        definition="The cell (row, column) of a point: floor((y - y0) / dx) and "
        "floor((x - x0) / dx), none outside the grid.",
        convention="Row 0 at the south and column 0 at the west edge; a point on a "
        "shared edge belongs to the cell to its north or east.",
        source=_SFINCS,
    ),
    TierBSpec(
        name="grid_centre_of",
        function="hydraulik.engines.sfincs.model.RegularGrid.centre_of",
        definition="The centre of a cell: (x0 + (column + 1/2) dx, y0 + (row + 1/2) "
        "dx).",
        convention="Row 0 at the south and column 0 at the west edge.",
        source=_SFINCS,
    ),
    TierBSpec(
        name="grid_next_to",
        function="hydraulik.engines.sfincs.model.next_to",
        definition="The cells with at least one of the given cells among their four "
        "neighbours.",
        convention="Neighbours by sides, as SFINCS exchanges water between cells "
        "that share a side.",
        source=_SFINCS,
    ),
)
"""The Tier B formulas of the module: the grid and its cells (CMP-2.2)."""
