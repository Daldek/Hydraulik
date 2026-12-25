"""How far the areas of a projection are from the true ones, and the limit of a model.

SFINCS and D-Flow FM take the metres of the CRS as metres on the ground: the volume of
the rain, the water stored and every area are those of the projection. In a national or
UTM zone they differ from the true ones by a few tenths of a percent; in EPSG:3857 a
square metre of the map is 0.4 m2 of Poland, so a model there gets 2.5 times the rain
and slopes 1.6 times too gentle. :func:`require_true_areas` refuses such a grid. Needs
pyproj (the extras ``model`` and ``dflowfm``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final

from hydraulik._optional import require
from hydraulik.exceptions import UnsupportedError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = ["AREA_LIMIT", "TIER_B", "AreaScale", "area_scale", "require_true_areas"]

AREA_LIMIT: Final = 0.01
"""The largest error of the areas of a grid, as a share of the true area."""


@dataclass(frozen=True)
class AreaScale:
    """The areas of a projection over the true areas, within an extent.

    Attributes
    ----------
    min, max : float
        The smallest and the largest ratio at the corners, the middles of the sides
        and the centre of the extent; 1 is a true area.
    """

    min: float
    max: float


def area_scale(
    epsg: int, extent: tuple[float, float, float, float], *, extra: str = "model"
) -> AreaScale:
    """Return the areal scale of a projected CRS within an extent.

    Parameters
    ----------
    epsg : int
        EPSG code of the projected CRS.
    extent : tuple of float
        ``(min_x, min_y, max_x, max_y)`` in the CRS [m].
    extra : str, optional
        The extra of Hydraulik that installs pyproj for the caller.

    Returns
    -------
    AreaScale
        The smallest and the largest scale; infinite where the projection has none.

    Examples
    --------
    >>> scale = area_scale(3857, (2330000.0, 6830000.0, 2340000.0, 6840000.0))
    >>> round(scale.min, 1)
    2.7
    """
    pyproj = require("pyproj", extra)
    projection = pyproj.Proj(f"EPSG:{epsg}")
    min_x, min_y, max_x, max_y = extent
    points = [
        (x, y)
        for x in (min_x, (min_x + max_x) / 2, max_x)
        for y in (min_y, (min_y + max_y) / 2, max_y)
    ]
    scales = []
    for x, y in points:
        longitude, latitude = projection(x, y, inverse=True)
        scale = math.inf
        if math.isfinite(longitude) and math.isfinite(latitude):
            scale = float(projection.get_factors(longitude, latitude).areal_scale)
        scales.append(scale if math.isfinite(scale) else math.inf)
    return AreaScale(min(scales), max(scales))


def require_true_areas(
    epsg: int, extent: tuple[float, float, float, float], *, extra: str = "model"
) -> AreaScale:
    """Refuse a CRS whose areas are more than :data:`AREA_LIMIT` off within an extent.

    Parameters
    ----------
    epsg, extent, extra
        As for :func:`area_scale`.

    Returns
    -------
    AreaScale
        The scale, when the grid may be built.

    Raises
    ------
    UnsupportedError
        If an area of the grid is more than 1 % larger or smaller than the true one
        (reason ``area_distorted``).
    """
    scale = area_scale(epsg, extent, extra=extra)
    if scale.min >= 1.0 - AREA_LIMIT and scale.max <= 1.0 + AREA_LIMIT:
        return scale
    worst = max(scale.max, 1.0 / scale.min)
    raise UnsupportedError(
        f"EPSG:{epsg} distorts areas here: the model would count "
        + (
            f"{scale.min:.2f} to {scale.max:.2f} m2 for each m2 of ground"
            if math.isfinite(worst)
            else "areas the projection does not define"
        ),
        details={
            "crs": f"EPSG:{epsg}",
            "limit": AREA_LIMIT,
            **(
                {"area_scale_min": scale.min, "area_scale_max": scale.max}
                if math.isfinite(worst)
                else {}
            ),
        },
        hint="Reproject the terrain to a CRS made for the area, for Poland EPSG:2180: "
        "gdalwarp -t_srs EPSG:2180 -r bilinear in.tif out.tif.",
        reason="area_distorted",
    )


_PROJ: Final = Source(
    citation="PROJ, proj_factors: areal_scale, the ratio of an area on the projection "
    "to the area on the ellipsoid (Snyder, J. P. 1987. Map projections: a working "
    "manual. USGS Professional Paper 1395, p. 20-24)",
    locator="proj_factors, areal_scale",
    url="https://proj.org/en/stable/development/reference/functions.html#c.proj_factors",
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="grid_area_scale",
        function="hydraulik.terrain.projection.area_scale",
        definition="The smallest and the largest areal scale of the projection at the "
        "corners, the middles of the sides and the centre of the grid; a grid with one "
        "more than 1 % from 1 is refused (AREA_LIMIT, the project's own choice).",
        convention="An area on the grid divided by this scale is the true area; the "
        "areas of a model and of its results are those of the projection.",
        source=_PROJ,
    ),
)
"""The Tier B formula of the module (CMP-2.2)."""
