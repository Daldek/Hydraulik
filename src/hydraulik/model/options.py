"""The request of ``model build`` as data, without any scientific dependency.

``hydraulik model build --check`` plans the files before anything is read, and it must
do so on a machine without the ``model`` extra, so this module imports nothing heavy.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

from hydraulik.engines.sfincs.inp import FILES

__all__ = [
    "CURVE_NUMBER_RASTER",
    "DEFAULT_MANNING",
    "DEFAULT_RECESSION_MIN",
    "DEFAULT_START",
    "MANNING_RASTER",
    "OLD_RASTER_NAMES",
    "BuildOptions",
]

DEFAULT_MANNING: Final = 0.04
"""Manning ``n`` [s/m^(1/3)] of a model without a Manning option (mixed urban cover)."""

DEFAULT_RECESSION_MIN: Final = 60.0
"""Minutes the simulation lasts after the rain ends, so the surface water can move."""

DEFAULT_START: Final = datetime(2000, 1, 1, tzinfo=UTC)
"""The start of a model that has neither a time-series boundary nor ``start``."""

MANNING_RASTER: Final = "hydraulik_manning.tif"
"""The Manning ``n`` of the land cover as a GeoTIFF beside the model (a check, SFINCS
does not read it)."""

CURVE_NUMBER_RASTER: Final = "hydraulik_curve-number.tif"
"""The curve number of the land cover and the soil as a GeoTIFF beside the model."""

OLD_RASTER_NAMES: Final = {
    "manning.tif": MANNING_RASTER,
    "curve_number.tif": CURVE_NUMBER_RASTER,
}
"""The names of the two rasters before 0.2.0, each with its name now (DEV-19.21)."""


@dataclass(frozen=True)
class BuildOptions:
    """What ``model build`` was asked to do, checked for combinations.

    Attributes
    ----------
    dem : tuple of Path
        Elevation rasters; the first sets the CRS of the model and wins where they
        overlap, the next ones fill what the earlier ones leave without data.
    dx_m : float
        Cell size [m].
    rain : Path or None
        Rain table (``time_min``, ``depth_mm``); ``None`` for a model driven by its
        boundaries only.
    boundary : tuple of Path
        ``hydraulik-boundary/1`` files: water levels and discharges.
    water_level_edge, water_level_edge_layer : Path or None, str or None
        Lines or polygons along the edge of the domain where the water level of the
        boundary applies, and their layer.
    datum_name, datum_epoch : str or None
        The vertical datum of the elevation rasters and its epoch.
    start, stop : str or None
        The period of the model as ISO 8601 UTC instants; ``None`` takes the default.
    bbox : tuple of float or None
        ``(min_x, min_y, max_x, max_y)`` of the domain in ``crs``.
    crs : str or None
        CRS of ``bbox`` (``EPSG:2180``).
    geometry, layer : Path or None, str or None
        Polygon file and layer of the domain.
    manning : float or None
        Uniform Manning ``n``; :data:`DEFAULT_MANNING` when no Manning option is given.
    manning_raster : Path or None
        Manning ``n`` per cell.
    curve_number_raster, retention_mm_raster : Path or None
        SCS curve number per cell, or SCS retention ``S`` [mm] per cell (one of them).
    recession_min : float or None
        Minutes the run lasts after the rain; ``None`` when not given
        (:data:`DEFAULT_RECESSION_MIN` applies where the rain sets the end).
    outlet, outlet_layer : Path or None, str or None
        Geometries where water leaves the domain, and their layer.
    observation_points : Path or None
        Station table (``name``, ``x_m``, ``y_m``).
    cross_sections, cross_sections_layer : Path or None, str or None
        Lines, each with its ``name``, through which the discharge is written, and
        their layer.
    map_interval_min, maxima_interval_min : float or None
        Minutes between two maps of the depth, and between two maps of the maxima; the
        whole run when ``None``.
    series_interval_s : float or None
        Seconds between two values at the stations and the cross-sections; 60, or the
        whole of a shorter run, when ``None``.
    landcover : Path or None
        BDOT10k GeoPackage; Manning ``n`` (and, with a soil group, the curve number) are
        painted from its classes.
    hsg : Path or None
        Raster of hydrologic soil groups (uint8, 1 A to 4 D, 0 no data).
    default_hsg : str or None
        ``A`` to ``D``: the group of the cells that ``hsg`` does not cover, or of every
        cell without ``hsg``.
    classes : Path or None
        CSV that replaces values of the shipped class table.
    building_raise_m : float
        Height [m] by which a cell that is mostly under roofs is raised; 0 leaves the
        buildings as ground.
    """

    dem: tuple[Path, ...]
    dx_m: float
    rain: Path | None = None
    boundary: tuple[Path, ...] = ()
    water_level_edge: Path | None = None
    water_level_edge_layer: str | None = None
    datum_name: str | None = None
    datum_epoch: str | None = None
    start: str | None = None
    stop: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    crs: str | None = None
    geometry: Path | None = None
    layer: str | None = None
    manning: float | None = None
    manning_raster: Path | None = None
    curve_number_raster: Path | None = None
    retention_mm_raster: Path | None = None
    recession_min: float | None = None
    outlet: Path | None = None
    outlet_layer: str | None = None
    observation_points: Path | None = None
    cross_sections: Path | None = None
    cross_sections_layer: str | None = None
    map_interval_min: float | None = None
    maxima_interval_min: float | None = None
    series_interval_s: float | None = None
    landcover: Path | None = None
    hsg: Path | None = None
    default_hsg: str | None = None
    classes: Path | None = None
    building_raise_m: float = 0.0

    @property
    def landcover_infiltration(self) -> bool:
        """bool: whether the curve number is made from the land cover and the soil."""
        return self.landcover is not None and (
            self.hsg is not None or self.default_hsg is not None
        )

    def planned_names(self, boundary_roles: Sequence[str] = ()) -> tuple[str, ...]:
        """Return the names of the files the build writes, known before it starts.

        Parameters
        ----------
        boundary_roles : sequence of str, optional
            The roles of :data:`~hydraulik.engines.sfincs.inp.FILES` that the
            boundaries need (:func:`hydraulik.engines.sfincs.boundary.boundary_roles`
            of the files that were read).

        Returns
        -------
        tuple of str
            ``sfincs.inp``, the index, mask and elevation files always;
            ``sfincs.precip`` with rain; ``sfincs.man`` for a Manning raster or the land
            cover, ``sfincs.scs`` for a curve number or retention raster or the land
            cover with a soil group, ``sfincs.obs`` for observation points,
            ``sfincs.crs`` for cross-sections; the boundary files; with the land cover
            also :data:`MANNING_RASTER` and, with a soil group,
            :data:`CURVE_NUMBER_RASTER`.

        Examples
        --------
        >>> from pathlib import Path
        >>> BuildOptions((Path("a.tif"), ), 5.0, Path("rain.csv")).planned_names()[-1]
        'sfincs.precip'
        """
        roles = ["inp", "index", "mask", "elevation"]
        if self.rain is not None:
            roles.append("precip")
        if self.manning_raster is not None or self.landcover is not None:
            roles.append("manning")
        if (
            self.curve_number_raster is not None
            or self.retention_mm_raster is not None
            or self.landcover_infiltration
        ):
            roles.append("curve_number")
        if self.observation_points is not None:
            roles.append("observations")
        if self.cross_sections is not None:
            roles.append("cross_sections")
        roles += list(boundary_roles)
        names = [FILES[role] for role in roles]
        if self.landcover is not None:
            names.append(MANNING_RASTER)
            if self.landcover_infiltration:
                names.append(CURVE_NUMBER_RASTER)
        return tuple(names)
