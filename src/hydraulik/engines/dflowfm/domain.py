"""The domain of a D-Flow FM model: its CRS, its polygon and its refinement zones.

The domain is one polygon in a projected CRS in metres: an outline and, inside it, holes
for the land that the mesh leaves out (islands). A refinement zone is a polygon in which
the faces are at most ``size_m`` across (:class:`RefinementZone`); elsewhere the mesh
keeps the size of its base cells. :func:`read_domain` and :func:`read_refinement_zones`
read them from vector files (GeoPackage, GeoJSON, Shapefile) with geopandas, which is in
the extra ``model``, and reproject them to the CRS of the model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from hydraulik._optional import require
from hydraulik.exceptions import InputDataError, InvalidInputError, UnsupportedError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = [
    "TIER_B",
    "RefinementZone",
    "projected_crs",
    "read_domain",
    "read_refinement_zones",
]

Ring = tuple[tuple[float, float], ...]
"""The vertices of a polygon ring (x_m, y_m), closed or not."""


@dataclass(frozen=True)
class RefinementZone:
    """A part of the domain whose faces are at most ``size_m`` across.

    The base cells in the zone are halved until they are no larger than ``size_m``;
    MeshKernel connects the hanging nodes at the edge of the zone by triangles. Where
    zones overlap, the smaller size wins.

    Attributes
    ----------
    outline : tuple of (x_m, y_m)
        The polygon of the zone, closed or not, in the CRS of the model.
    size_m : float
        The largest face size in the zone [m], at most the size of the base cells.
    """

    outline: Ring
    size_m: float

    def levels(self, cell_size_m: float) -> int:
        """Return how many times a base cell is halved to be no larger than ``size_m``.

        Parameters
        ----------
        cell_size_m : float
            The size of the base cells [m].

        Returns
        -------
        int
            0 when the base cells are small enough already.

        Examples
        --------
        >>> RefinementZone(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), 200.0).levels(750.0)
        2
        """
        return max(0, math.ceil(math.log2(cell_size_m / self.size_m) - 1e-9))


def projected_crs(crs: str) -> tuple[int, Any]:
    """Return the EPSG code and the pyproj CRS of a projected CRS in metres.

    Parameters
    ----------
    crs : str
        The CRS, ``EPSG:<code>`` or anything else that PROJ reads.

    Returns
    -------
    tuple of (int, pyproj.CRS)
        Its EPSG code and the parsed CRS.

    Raises
    ------
    InvalidInputError
        If PROJ does not know it (reason ``invalid_crs``).
    UnsupportedError
        If it is geographic (``geographic_crs_unsupported``), or not projected in
        metres with an EPSG code (``crs_not_supported``).
    """
    pyproj = require("pyproj", "dflowfm")
    try:
        parsed = pyproj.CRS.from_user_input(crs)
    except pyproj.exceptions.CRSError as exc:
        raise InvalidInputError(
            f"{crs} is not a CRS that PROJ knows",
            details={"option": "crs", "value": crs},
            hint="Name it by its EPSG code, for example EPSG:2180.",
            reason="invalid_crs",
        ) from exc
    if parsed.is_geographic:
        raise UnsupportedError(
            f"{crs} is geographic; Hydraulik writes D-Flow FM models in a projected "
            "CRS (H0)",
            details={"option": "crs", "value": crs},
            hint="Use a projected CRS in metres, for Poland EPSG:2180.",
            reason="geographic_crs_unsupported",
        )
    epsg = parsed.to_epsg()
    units = {axis.unit_name.lower() for axis in parsed.axis_info}
    if epsg is None or not parsed.is_projected or not units <= {"metre", "meter"}:
        raise UnsupportedError(
            f"{crs} is not a projected CRS in metres with an EPSG code",
            details={"option": "crs", "value": crs},
            hint="Use a projected CRS in metres, for Poland EPSG:2180.",
            reason="crs_not_supported",
        )
    return int(epsg), parsed


def _ring(coordinates: Any) -> Ring:
    """Return the vertices of a closed shapely ring without its closing vertex."""
    return tuple((float(point[0]), float(point[1])) for point in coordinates[:-1])


def _require_valid(
    source: Path, layer: str | None, frame: Any, *, reason: str, hint: str
) -> None:
    """Refuse a layer with an invalid geometry, naming the first one and why."""
    shapely = require("shapely", "model")
    valid = frame.geometry.is_valid.to_numpy()
    if not valid.all():
        label = frame.index[~valid][0]
        raise InputDataError(
            f"feature {label} of {source.name} is not a valid geometry: "
            f"{shapely.is_valid_reason(frame.geometry.loc[label])}",
            details={"path": str(source), "layer": layer, "feature": str(label)},
            hint=hint,
            reason=reason,
        )


def read_domain(
    path: str | Path, crs: str, *, layer: str | None = None
) -> tuple[Ring, tuple[Ring, ...]]:
    """Read the domain of a model from a vector file: its outline and its holes.

    The polygons of the layer are joined into one polygon. Its exterior ring is the
    outline of the model (``DflowfmInputs.domain``) and its interior rings are the land
    that the mesh leaves out (``DflowfmInputs.holes``).

    Parameters
    ----------
    path : str or Path
        A vector file that geopandas reads (GeoPackage, GeoJSON, Shapefile, ...).
    crs : str
        The CRS of the model, projected in metres; the polygons are reprojected to it.
    layer : str or None, optional
        The layer of a multi-layer file; the first layer when ``None``.

    Returns
    -------
    tuple of (outline, holes)
        The outline as a tuple of (x_m, y_m) and the holes as a tuple of such rings,
        each without its closing vertex.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it cannot be read (``vector_unreadable``), has no CRS (``crs_missing``) or no
        geometry (``empty_geometry``), or its geometries are not valid polygons that
        join into one (``invalid_domain``).
    InvalidInputError, UnsupportedError
        If ``crs`` is not a projected CRS in metres (see :func:`projected_crs`).
    MissingDependencyError
        If the extra ``model`` is not installed.
    """
    from hydraulik.terrain.grid import read_layer

    source = Path(path)
    hint = "Give the water of the model as one polygon, with holes for the islands."
    epsg, _ = projected_crs(crs)
    frame = read_layer(source, layer, epsg)
    _require_valid(source, layer, frame, reason="invalid_domain", hint=hint)
    shape = frame.geometry.union_all()
    if shape.geom_type != "Polygon":
        raise InputDataError(
            f"{source.name} holds a {shape.geom_type}, not one polygon",
            details={"path": str(source), "layer": layer, "geometry": shape.geom_type},
            hint=hint,
            reason="invalid_domain",
        )
    return _ring(shape.exterior.coords), tuple(
        _ring(ring.coords) for ring in shape.interiors
    )


def read_refinement_zones(
    path: str | Path,
    crs: str,
    *,
    layer: str | None = None,
    size_field: str = "size_m",
) -> tuple[RefinementZone, ...]:
    """Read the refinement zones of a mesh from a vector file.

    Every polygon of the layer is a zone with the size of its feature; a multi-polygon
    gives a zone per part. A zone is refined in its whole outline: its holes are not.

    Parameters
    ----------
    path : str or Path
        A vector file that geopandas reads (GeoPackage, GeoJSON, Shapefile, ...).
    crs : str
        The CRS of the model, projected in metres; the polygons are reprojected to it.
    layer : str or None, optional
        The layer of a multi-layer file; the first layer when ``None``.
    size_field : str, optional
        The field with the largest face size of each zone [m].

    Returns
    -------
    tuple of RefinementZone
        In the order of the features.

    Raises
    ------
    NotFoundError
        If the file does not exist (reason ``path_missing``).
    InputDataError
        If it cannot be read (``vector_unreadable``), has no CRS (``crs_missing``) or no
        geometry (``empty_geometry``), lacks the size field (``field_missing``), or a
        feature is not a valid polygon or has no positive size (``invalid_zone``).
    InvalidInputError, UnsupportedError
        If ``crs`` is not a projected CRS in metres (see :func:`projected_crs`).
    MissingDependencyError
        If the extra ``model`` is not installed.
    """
    from hydraulik.terrain.grid import read_layer

    source = Path(path)
    hint = "Give every zone as a polygon with its largest face size in metres."
    epsg, _ = projected_crs(crs)
    frame = read_layer(source, layer, epsg)
    if size_field not in frame.columns:
        raise InputDataError(
            f"{source.name} has no field {size_field}",
            details={"path": str(source), "layer": layer, "field": size_field},
            hint="Give every zone its largest face size in metres in a field, and "
            "name it with size_field.",
            reason="field_missing",
        )
    _require_valid(source, layer, frame, reason="invalid_zone", hint=hint)
    zones = []
    for label, shape, size in zip(
        frame.index, frame.geometry, frame[size_field], strict=True
    ):
        try:
            size_m = float(size)
        except (TypeError, ValueError):
            size_m = math.nan
        polygonal = shape.geom_type in ("Polygon", "MultiPolygon")
        if not polygonal or not (math.isfinite(size_m) and size_m > 0.0):
            raise InputDataError(
                f"feature {label} of {source.name} must be a polygon with a positive "
                f"{size_field}, not a {shape.geom_type} with {size!r}",
                details={"path": str(source), "layer": layer, "feature": str(label)},
                hint=hint,
                reason="invalid_zone",
            )
        for part in getattr(shape, "geoms", (shape,)):
            zones.append(RefinementZone(_ring(part.exterior.coords), size_m))
    return tuple(zones)


TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="dflowfm_refinement_levels",
        function="hydraulik.engines.dflowfm.domain.RefinementZone.levels",
        definition="The refinement levels of a zone: ceil(log2(cell_size_m / size_m)), "
        "at least 0, a level being one halving of the base cell.",
        convention="A ratio within 1e-9 of a power of two takes that power, so a zone "
        "of exactly a halved size takes no extra level.",
        source=Source(
            citation="Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with "
            "holes, is refined in zones by size and keeps the faces whose centre lies "
            "in the water",
            locator="Decision: a zone of size s halves the base cells "
            "ceil(log2(cell_size_m / s)) times",
            url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0017-dflowfm-mesh-holes-and-zones.md",
        ),
    ),
)
"""The Tier B formulas of the module: the refinement levels of a zone (CMP-2.2)."""
