"""The 2D mesh of a D-Flow FM model, built with MeshKernel (Koga H0).

The mesh starts as square cells of the base size on the bounding box of the domain, of
which the cells that touch the domain are kept. They are refined either in refinement
zones (:class:`~hydraulik.engines.dflowfm.domain.RefinementZone`: MeshKernel's
refinement by levels on a lattice of samples in each zone, a cell halved until it is no
larger than the size of its zone) or by MeshKernel's wave-Courant criterion on the
bathymetry samples (a cell is split while a shallow-water wave crosses it slower than
the Courant time, down to the base size halved ``levels`` times); hanging nodes are
connected by triangles. Then only the faces whose centre lies in the domain, outside
its holes, stay: the mesh follows the outline and the coast of every island to half a
face, and an open boundary drawn on the outline meets the edges of the faces that
straddle it. MeshKernel finds the faces again in the edges that are left, and, like
D-Flow FM, it makes a face of every closed loop of up to six edges: a hole or a notch of
the outline that leaves out only one or two faces would come back as one face, and one
face made of two (a hexagon of two squares, a square and a triangle) has links that are
not orthogonal. So the faces that such a loop encloses are put back as they were
(``closed_loops``): the loop is water either way. Then every link is checked against
D-Flow FM's limit of orthogonality (:data:`MAX_COS_PHI`). A part that a passage narrower
than the faces cuts off stays in the mesh and is counted (``detached_faces``). Setting
the mesh again after the cut also compacts its node list, which MeshKernel 8.4.1 needs
before an interpolation. The bed level at the nodes and at the faces comes from a
triangulation of the samples; holes of the triangulation (-999, outside the hull of the
samples) take the closest sample.

HYDROLIB-core 1.6.1 writes the net file (``mesh2d_node_z`` with the standard name
``altitude``, which D-Flow FM reads as the bed level at the nodes) but no grid mapping,
and rewrites the file at every save, so :func:`add_crs_variable` adds the variable
``projected_coordinate_system`` after the last save: D-Flow FM looks for it first and
takes the EPSG code from its value (``io_netcdf.f90``, ``detect_coordinate_system``),
and treats every code but 4326 as Cartesian.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.engines.dflowfm.domain import RefinementZone
from hydraulik.exceptions import CalculationError, InvalidInputError
from hydraulik.nogat_formulas import Constant, Source, TierBSpec

__all__ = [
    "CRS_VARIABLE",
    "MAX_COS_PHI",
    "TIER_B",
    "BuiltMesh",
    "MeshGeometry",
    "MeshSummary",
    "add_crs_variable",
    "build_mesh",
    "crs_attributes",
]

Float = NDArray[np.float64]
Index = NDArray[np.intp]

CRS_VARIABLE: Final = "projected_coordinate_system"
"""The grid mapping variable that D-Flow FM looks for first."""

MAX_COS_PHI: Final = 0.5
"""The largest cosine of the angle between a link (from the centre of a face to the
centre of its neighbour) and the edge it crosses that D-Flow FM takes: its default
``Cosphiutrsh``, which Hydraulik does not change. A larger one stops the run with
"network is not orthogonal" (``cosphiunetcheck.f90``, DIMRset_2027.01)."""

_MISSING: Final = -999.0
"""MeshKernel's missing value: a node outside the hull of the samples, or the
orthogonality of an edge on the outline."""

_LATTICE_POINTS: Final = 1_000_000
"""The most lattice points of a refinement zone tested at once."""


@dataclass(frozen=True)
class MeshSummary:
    """What the mesh of a model is.

    Attributes
    ----------
    nodes, edges, faces : int
        The size of the mesh.
    base_faces : int
        Cells of the base size whose centre lies in the domain, before the refinement.
    closed_loops : int
        Holes or notches of the outline too small to stay open: MeshKernel, like D-Flow
        FM, makes a face of every closed loop of up to six edges, so the faces that
        such a loop encloses are put back as they were, with the bed level of the
        samples, rather than merged into one face.
    detached_faces : int
        Faces outside the largest connected part of the mesh: a passage narrower than
        the faces cuts the domain apart. They stay in the mesh.
    max_cos_phi : float
        The largest cosine of the angle between a link and the edge it crosses (0 for
        a link at right angles to its edge); at most :data:`MAX_COS_PHI`.
    refinement : str
        ``zones`` (the refinement zones), ``wave_courant`` or ``none``.
    courant_time_s : float or None
        The Courant time of the refinement [s].
    min_cell_size_m : float or None
        The smallest cell size the refinement may reach [m].
    levels : int
        How many times a base cell may be halved (the most of any zone).
    bed_level_min_m, bed_level_max_m : float
        The range of the bed level at the nodes [m above the datum].
    bed_nodes_filled : int
        Nodes outside the hull of the samples that took the closest sample.
    """

    nodes: int
    edges: int
    faces: int
    base_faces: int
    closed_loops: int
    detached_faces: int
    max_cos_phi: float
    refinement: str
    courant_time_s: float | None
    min_cell_size_m: float | None
    levels: int
    bed_level_min_m: float
    bed_level_max_m: float
    bed_nodes_filled: int

    def to_dict(self) -> dict[str, Any]:
        """Return the summary as a JSON-compatible dictionary.

        Returns
        -------
        dict
            One key per attribute.
        """
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "faces": self.faces,
            "base_faces": self.base_faces,
            "closed_loops": self.closed_loops,
            "detached_faces": self.detached_faces,
            "max_cos_phi": self.max_cos_phi,
            "refinement": {
                "type": self.refinement,
                "courant_time_s": self.courant_time_s,
                "min_cell_size_m": self.min_cell_size_m,
                "levels": self.levels,
            },
            "bed_level_min_m": self.bed_level_min_m,
            "bed_level_max_m": self.bed_level_max_m,
            "bed_nodes_filled": self.bed_nodes_filled,
        }


@dataclass(frozen=True, eq=False)
class MeshGeometry:
    """The nodes and faces of a mesh, for the checks of places against it.

    Attributes
    ----------
    node_x, node_y : ndarray
        Node coordinates [m].
    faces : ndarray of int
        The nodes of each face, shape ``(faces, max nodes)``, -1 after the last node.
    """

    node_x: Float
    node_y: Float
    faces: Index

    def contains(self, x_m: Float, y_m: Float) -> NDArray[np.bool_]:
        """Tell which points lie in a face of the mesh or on its edge.

        Parameters
        ----------
        x_m, y_m : ndarray
            The points [m].

        Returns
        -------
        ndarray of bool
            True for each point inside or on the outline of a face.
        """
        valid, first, second = _face_edges(self.faces)
        x1, y1 = self.node_x[first], self.node_y[first]
        x2, y2 = self.node_x[second], self.node_y[second]
        dx, dy = x2 - x1, y2 - y1
        length2 = np.where(valid, dx * dx + dy * dy, 1.0)
        length2 = np.where(length2 > 0.0, length2, 1.0)
        found = np.zeros(np.asarray(x_m).size, dtype=bool)
        for index, (x, y) in enumerate(zip(np.ravel(x_m), np.ravel(y_m), strict=True)):
            along = np.clip(((x - x1) * dx + (y - y1) * dy) / length2, 0.0, 1.0)
            gap2 = (x1 + along * dx - x) ** 2 + (y1 + along * dy - y) ** 2
            if bool((valid & (gap2 <= float(_ON_EDGE.value) ** 2)).any()):
                found[index] = True
                continue
            crossing = valid & ((y1 > y) != (y2 > y))
            x_cross = x1 + (y - y1) * dx / np.where(dy != 0.0, dy, 1.0)
            inside = (crossing & (x < x_cross)).sum(axis=1) % 2 == 1
            found[index] = bool(inside.any())
        return found

    def outline_along(
        self, line_x: Float, line_y: Float, tolerance_m: float
    ) -> tuple[int, float]:
        """Find the edges on the outline of the mesh that lie along a polyline.

        D-Flow FM opens a boundary on the outline edges that a ``.pli`` line meets;
        the rest of the line opens nothing.

        Parameters
        ----------
        line_x, line_y : ndarray
            The vertices of the polyline [m].
        tolerance_m : float
            How far the middle of an edge may be from the polyline [m].

        Returns
        -------
        tuple of (int, float)
            The number of edges with one face whose middle is within ``tolerance_m``
            of the line, and their total length [m].
        """
        valid, first, second = _face_edges(self.faces)
        pairs = np.sort(np.stack([first[valid], second[valid]], axis=1), axis=1)
        unique, counts = np.unique(pairs, axis=0, return_counts=True)
        outline = unique[counts == 1]
        x1, y1 = self.node_x[outline[:, 0]], self.node_y[outline[:, 0]]
        x2, y2 = self.node_x[outline[:, 1]], self.node_y[outline[:, 1]]
        mid_x, mid_y = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        closest = np.full(mid_x.size, np.inf)
        for ax, ay, bx, by in zip(
            line_x[:-1], line_y[:-1], line_x[1:], line_y[1:], strict=True
        ):
            dx, dy = bx - ax, by - ay
            along = np.clip(
                ((mid_x - ax) * dx + (mid_y - ay) * dy) / max(dx * dx + dy * dy, 1e-30),
                0.0,
                1.0,
            )
            gap = np.hypot(ax + along * dx - mid_x, ay + along * dy - mid_y)
            closest = np.minimum(closest, gap)
        near = closest <= tolerance_m
        return int(near.sum()), float(np.hypot(x2 - x1, y2 - y1)[near].sum())


@dataclass(frozen=True, eq=False)
class BuiltMesh:
    """A mesh ready to be written.

    Attributes
    ----------
    network : object
        The HYDROLIB-core ``Network`` that holds the mesh and its bed level.
    geometry : MeshGeometry
        Its nodes and faces.
    summary : MeshSummary
        Its size and how it was made.
    """

    network: Any
    geometry: MeshGeometry
    summary: MeshSummary


def _face_table(mesh: Any) -> Index:
    counts = np.asarray(mesh.nodes_per_face, dtype=np.intp)
    width = int(counts.max())
    table = np.full((counts.size, width), -1, dtype=np.intp)
    table[np.arange(width)[None, :] < counts[:, None]] = np.asarray(
        mesh.face_nodes, dtype=np.intp
    )
    return table


def _face_edges(faces: Index) -> tuple[NDArray[np.bool_], Index, Index]:
    """Return which slots of a face table hold a node, and both nodes of each edge."""
    valid = faces >= 0
    counts = valid.sum(axis=1)
    following = np.roll(faces, -1, axis=1)
    following[np.arange(faces.shape[0]), counts - 1] = faces[:, 0]
    return valid, np.where(valid, faces, 0), np.where(valid, following, 0)


def _face_polygons(shapely: Any, mesh: Any) -> Any:
    """Return every face of a MeshKernel mesh as a shapely polygon."""
    faces = _face_table(mesh)
    first = faces[:, :1]
    ring = np.concatenate([np.where(faces >= 0, faces, first), first], axis=1)
    x = np.asarray(mesh.node_x, dtype=np.float64)[ring]
    y = np.asarray(mesh.node_y, dtype=np.float64)[ring]
    return shapely.polygons(np.stack([x, y], axis=-1))


def _keep_faces(mk: Any, kernel: Any, mesh: Any, keep: NDArray[np.bool_]) -> None:
    """Set the mesh to the edges of the kept faces and the nodes of those edges."""
    valid, first, second = _face_edges(_face_table(mesh)[keep])
    pairs = np.unique(
        np.sort(np.stack([first[valid], second[valid]], axis=1), axis=1), axis=0
    )
    nodes, index = np.unique(pairs, return_inverse=True)
    kernel.mesh2d_set(
        mk.Mesh2d(
            node_x=np.asarray(mesh.node_x, dtype=np.float64)[nodes],
            node_y=np.asarray(mesh.node_y, dtype=np.float64)[nodes],
            edge_nodes=index.reshape(-1).astype(np.int32),
        )
    )


def _largest_part(mk: Any, mesh: Any) -> int:
    """Return the faces of the largest connected part of a mesh."""
    probe = mk.MeshKernel()
    probe.mesh2d_set(mesh)
    probe.mesh2d_remove_disconnected_regions()
    return int(np.asarray(probe.mesh2d_get().face_x).size)


def _loop_faces(shapely: Any, mesh: Any, centres: Any, kept: NDArray[np.bool_]) -> Any:
    """Return the faces left out of a mesh that a closed loop of the cut mesh encloses.

    Only a loop holds the centre of a face that was left out, since the kept faces do
    not overlap the others.
    """
    left_out = np.flatnonzero(~kept)
    tree = shapely.STRtree(_face_polygons(shapely, mesh))
    enclosed, _ = tree.query(centres[left_out], predicate="within")
    return left_out[enclosed]


def _max_cos_phi(kernel: Any, mesh: Any) -> float:
    """Return the largest cos phi of the links of a mesh, or refuse the mesh."""
    values = np.asarray(kernel.mesh2d_get_orthogonality().values, dtype=np.float64)
    cosine = np.where(values == _MISSING, 0.0, np.abs(values))
    if cosine.size == 0:
        return 0.0
    worst = int(np.argmax(cosine))
    largest = float(cosine[worst])
    if largest > MAX_COS_PHI:
        x, y = float(mesh.edge_x[worst]), float(mesh.edge_y[worst])
        raise CalculationError(
            f"{int((cosine > MAX_COS_PHI).sum())} links of the mesh are not orthogonal "
            f"enough for D-Flow FM: cos phi up to {largest:.3f} (at x {x:.1f}, y "
            f"{y:.1f}), above its limit of {MAX_COS_PHI}",
            details={
                "max_cos_phi": largest,
                "limit": MAX_COS_PHI,
                "links": int((cosine > MAX_COS_PHI).sum()),
                "x_m": x,
                "y_m": y,
            },
            hint="Change the cell size, the refinement zones or the holes near that "
            "point.",
            reason="mesh_not_orthogonal",
        )
    return largest


def _domain_polygon(shapely: Any, outline: Float, holes: Sequence[Float]) -> Any:
    """Return the domain as a valid shapely polygon, or refuse it."""
    rings = [np.asarray(hole, dtype=np.float64) for hole in holes]
    polygon = shapely.Polygon(outline, rings)
    if not polygon.is_valid:
        option = "holes" if shapely.Polygon(outline).is_valid else "domain"
        raise InvalidInputError(
            f"the domain of the model is not a valid polygon: "
            f"{shapely.is_valid_reason(polygon)}",
            details={"option": option},
            hint="Keep the outline from crossing itself and every hole inside it, "
            "apart from the other holes.",
            reason="invalid_domain",
        )
    return polygon


def _zone_samples(
    shapely: Any, zones: Sequence[RefinementZone], cell_size_m: float, extent: Any
) -> tuple[Float, Float, Float]:
    """Return samples whose value is the number of levels of their zone.

    A zone gets a lattice at the spacing of its smallest faces and the vertices of its
    outline at that spacing, so every larger face that overlaps the zone holds one of
    its samples. ``extent`` (the base mesh) clips the zones.
    """
    blocks = [np.empty((0, 3))]
    for index, zone in enumerate(zones):
        polygon = shapely.Polygon(zone.outline)
        if not polygon.is_valid:
            raise InvalidInputError(
                f"refinement zone {index} is not a valid polygon: "
                f"{shapely.is_valid_reason(polygon)}",
                details={"option": "refinement_zones", "zone": index},
                hint="Draw the outline of the zone without crossing itself.",
                reason="invalid_zone",
            )
        level = zone.levels(cell_size_m)
        area = shapely.intersection(polygon, extent)
        if level == 0 or area.is_empty:
            continue
        step = cell_size_m / 2**level
        shapely.prepare(area)
        west, south, east, north = area.bounds
        columns = np.arange(west + 0.5 * step, east, step)
        rows = np.arange(south + 0.5 * step, north, step)
        band = max(1, _LATTICE_POINTS // max(columns.size, 1))
        points = [shapely.get_coordinates(shapely.segmentize(area, step))]
        for start in range(0, rows.size, band):
            x, y = (a.ravel() for a in np.meshgrid(columns, rows[start : start + band]))
            inside = shapely.contains_xy(area, x, y)
            points.append(np.column_stack([x[inside], y[inside]]))
        found = np.concatenate(points)
        blocks.append(np.column_stack([found, np.full(found.shape[0], float(level))]))
    table = np.concatenate(blocks)
    return table[:, 0], table[:, 1], table[:, 2]


def _interpolate(
    mk: Any, kernel: Any, samples: Any, location: Any, where: Float
) -> tuple[Float, int]:
    """Interpolate the samples at the nodes or faces; fill holes by the closest one."""
    found = kernel.mesh2d_triangulation_interpolation(samples, location)
    values = np.array(found.values, dtype=np.float64)
    if values.size != where.size or not np.allclose(found.x_coordinates, where):
        raise CalculationError(
            "MeshKernel interpolated the bed level for another node list",
            details={"values": int(values.size), "locations": int(where.size)},
            reason="mesh_interpolation",
        )
    holes = values == _MISSING
    if holes.any():
        closest = kernel.mesh2d_averaging_interpolation(
            samples, location, mk.AveragingMethod.CLOSEST_POINT, 1.01, 1
        )
        values[holes] = np.asarray(closest.values, dtype=np.float64)[holes]
        left = int((values == _MISSING).sum())
        if left:
            raise InvalidInputError(
                f"the bathymetry samples do not reach {left} points of the mesh",
                details={"option": "bathymetry", "points": left},
                hint="Give samples that cover the whole domain.",
                reason="bathymetry_gap",
            )
    return values, int(holes.sum())


def build_mesh(
    domain: Float,
    cell_size_m: float,
    samples_xyz: tuple[Float, Float, Float],
    *,
    holes: Sequence[Float] = (),
    zones: Sequence[RefinementZone] = (),
    courant_time_s: float | None,
    levels: int,
) -> BuiltMesh:
    """Build the mesh of a model and its bed level.

    Parameters
    ----------
    domain : ndarray
        The outline, shape ``(vertices, 2)`` [m], closed or not.
    cell_size_m : float
        The size of the base cells [m]; the base mesh starts at the south-west corner
        of the outline's bounding box.
    samples_xyz : tuple of ndarray
        Bed-level samples x, y [m] and z [m above the datum].
    holes : sequence of ndarray, optional
        The land inside the outline that the mesh leaves out, each ring of shape
        ``(vertices, 2)`` [m].
    zones : sequence of RefinementZone, optional
        Where the faces are smaller than the base cells. Zones replace the wave-Courant
        refinement (:class:`~hydraulik.engines.dflowfm.model.DflowfmInputs` refuses
        both).
    courant_time_s : float or None
        The Courant time of the wave-Courant refinement [s]; ``None`` refines nothing
        but the zones.
    levels : int
        How many times the wave-Courant refinement may halve a base cell.

    Returns
    -------
    BuiltMesh
        The network with the bed level at nodes and faces, and its summary.

    Raises
    ------
    InvalidInputError
        If the outline and the holes are not a valid polygon (reason
        ``invalid_domain``), a zone is not one (``invalid_zone``), no face has its
        centre in the domain (``empty_domain``) or the samples do not reach a part of
        the mesh (``bathymetry_gap``).
    CalculationError
        If a link of the mesh is less orthogonal than D-Flow FM takes
        (:data:`MAX_COS_PHI`, reason ``mesh_not_orthogonal``).
    """
    mk = require("meshkernel", "dflowfm")
    shapely = require("shapely", "dflowfm")
    net_models = require("hydrolib.core.dflowfm.net.models", "dflowfm")
    outline = np.asarray(domain, dtype=np.float64)
    polygon = _domain_polygon(shapely, outline, holes)
    shapely.prepare(polygon)
    west, south = outline.min(axis=0)
    east, north = outline.max(axis=0)
    columns = max(1, math.ceil((east - west) / cell_size_m - 1e-9))
    rows = max(1, math.ceil((north - south) / cell_size_m - 1e-9))
    network = net_models.Network(is_geographic=False)
    kernel = network.meshkernel
    kernel.mesh2d_make_rectangular_mesh(
        mk.MakeGridParameters(
            num_columns=columns,
            num_rows=rows,
            origin_x=float(west),
            origin_y=float(south),
            block_size_x=cell_size_m,
            block_size_y=cell_size_m,
        )
    )
    base = kernel.mesh2d_get()
    cells = _face_polygons(shapely, base)
    base_faces = int(shapely.intersects(polygon, shapely.centroid(cells)).sum())
    _keep_faces(mk, kernel, base, shapely.intersects(polygon, cells))
    x, y, z = (np.ascontiguousarray(a, dtype=np.float64) for a in samples_xyz)
    samples = mk.GeometryList(x_coordinates=x, y_coordinates=y, values=z)
    refinement, depth = "none", 0
    if zones:
        extent = shapely.box(
            west, south, west + columns * cell_size_m, south + rows * cell_size_m
        )
        zone_x, zone_y, zone_levels = _zone_samples(shapely, zones, cell_size_m, extent)
        refinement, depth = "zones", int(zone_levels.max(initial=0))
        if depth > 0:
            kernel.mesh2d_refine_based_on_samples(
                samples=mk.GeometryList(
                    x_coordinates=zone_x, y_coordinates=zone_y, values=zone_levels
                ),
                relative_search_radius=1.0,
                minimum_num_samples=1,
                mesh_refinement_params=mk.MeshRefinementParameters(
                    refinement_type=mk.RefinementType.REFINEMENT_LEVELS,
                    min_edge_size=0.5 * cell_size_m / 2**depth,
                    max_refinement_iterations=depth,
                    connect_hanging_nodes=True,
                    smoothing_iterations=0,
                ),
            )
    elif courant_time_s is not None and levels > 0:
        refinement, depth = "wave_courant", levels
        kernel.mesh2d_refine_based_on_samples(
            samples=samples,
            relative_search_radius=0.5,
            minimum_num_samples=1,
            mesh_refinement_params=mk.MeshRefinementParameters(
                refinement_type=mk.RefinementType.WAVE_COURANT,
                max_courant_time=float(courant_time_s),
                min_edge_size=cell_size_m / 2**levels,
                max_refinement_iterations=levels,
                connect_hanging_nodes=True,
                smoothing_iterations=0,
            ),
        )
    refined = kernel.mesh2d_get()
    centres = shapely.centroid(_face_polygons(shapely, refined))
    inside = shapely.intersects(polygon, centres)
    kept = int(inside.sum())
    if kept == 0:
        raise InvalidInputError(
            f"no cell of {cell_size_m / 2**depth:g} m has its centre in the domain",
            details={"option": "cell_size_m", "value": cell_size_m},
            hint="Make the cells smaller or the domain larger.",
            reason="empty_domain",
        )
    _keep_faces(mk, kernel, refined, inside)
    mesh = kernel.mesh2d_get()
    # Each closed loop is one face more than the kept faces.
    loops = int(mesh.face_x.size) - kept
    if loops > 0:
        inside[_loop_faces(shapely, mesh, centres, inside)] = True
        _keep_faces(mk, kernel, refined, inside)
        mesh = kernel.mesh2d_get()
    max_cos_phi = _max_cos_phi(kernel, mesh)
    faces = int(mesh.face_x.size)
    node_z, filled = _interpolate(
        mk, kernel, samples, mk.Mesh2dLocation.NODES, np.asarray(mesh.node_x)
    )
    face_z, _ = _interpolate(
        mk, kernel, samples, mk.Mesh2dLocation.FACES, np.asarray(mesh.face_x)
    )
    # HYDROLIB-core 1.6.1 keeps the bed level only on its private Mesh2d.
    network._mesh2d.mesh2d_node_z = node_z
    network._mesh2d.mesh2d_face_z = face_z
    geometry = MeshGeometry(
        np.asarray(mesh.node_x, dtype=np.float64),
        np.asarray(mesh.node_y, dtype=np.float64),
        _face_table(mesh),
    )
    summary = MeshSummary(
        nodes=int(mesh.node_x.size),
        edges=int(mesh.edge_x.size),
        faces=faces,
        base_faces=base_faces,
        closed_loops=loops,
        detached_faces=faces - _largest_part(mk, mesh),
        max_cos_phi=max_cos_phi,
        refinement=refinement,
        courant_time_s=courant_time_s if refinement == "wave_courant" else None,
        min_cell_size_m=cell_size_m / 2**depth if depth else None,
        levels=depth,
        bed_level_min_m=float(node_z.min()),
        bed_level_max_m=float(node_z.max()),
        bed_nodes_filled=filled,
    )
    return BuiltMesh(network, geometry, summary)


def crs_attributes(crs: Any, epsg: int) -> dict[str, Any]:
    """Return the attributes of the grid mapping variable of a projected CRS.

    Parameters
    ----------
    crs : pyproj.CRS
        The CRS.
    epsg : int
        Its EPSG code.

    Returns
    -------
    dict
        The CF attributes of the CRS (``grid_mapping_name``, ``crs_wkt``, ...) with
        ``epsg`` and ``EPSG_code``, typed for a NetCDF-3 file.
    """
    attributes: dict[str, Any] = {"name": str(crs.name)}
    for key, value in crs.to_cf().items():
        if isinstance(value, str):
            attributes[key] = value
        elif isinstance(value, int | float) and not isinstance(value, bool):
            attributes[key] = np.float64(value)
    attributes["epsg"] = np.int32(epsg)
    attributes["EPSG_code"] = f"EPSG:{epsg}"
    attributes["value"] = "value is equal to EPSG code"
    return attributes


def add_crs_variable(
    path: Path, epsg: int, attributes: dict[str, Any], stamp: tuple[str, ...] = ()
) -> None:
    """Add ``projected_coordinate_system`` to a NetCDF file and point variables to it.

    Parameters
    ----------
    path : Path
        The file (NetCDF-3 or NetCDF-4), opened for appending.
    epsg : int
        The EPSG code, the value of the variable.
    attributes : dict
        Its attributes (:func:`crs_attributes`).
    stamp : tuple of str, optional
        Variables that get ``grid_mapping = "projected_coordinate_system"``.
    """
    netcdf4 = require("netCDF4", "dflowfm")
    with netcdf4.Dataset(path, "a") as dataset:
        if CRS_VARIABLE not in dataset.variables:
            variable = dataset.createVariable(CRS_VARIABLE, "i4", ())
            variable.setncatts(attributes)
            variable.assignValue(np.int32(epsg))
        for name in stamp:
            if name in dataset.variables:
                dataset[name].grid_mapping = CRS_VARIABLE


_ADR_0017: Final = Source(
    citation="Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is "
    "refined in zones by size and keeps the faces whose centre lies in the water",
    locator="Decision and Consequences: the places and the lines checked against the "
    "mesh",
    url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0017-dflowfm-mesh-holes-and-zones.md",
)
_ON_EDGE: Final = Constant(
    name="on_edge",
    value=1e-3,
    unit="m",
    source=Source(
        citation="Hydraulik, ADR-0021: the formulas of Hydraulik and their reference "
        "corpus",
        locator="Inventory, the Tier B row of the grid and its cells: a point within "
        "1 mm of an edge is in the face",
        url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0021-formulas-and-reference-corpus.md",
    ),
)
"""How near an edge a point counts as on it [m]."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="mesh_contains",
        function="hydraulik.engines.dflowfm.mesh.MeshGeometry.contains",
        definition="A point lies on the mesh when it lies within on_edge of an edge "
        "of a face, or inside a face by the parity of the crossings of a ray to the "
        "east.",
        convention="A point on an edge counts as in the face, as D-Flow FM's "
        "point-in-polygon test (pinpok) counts it.",
        source=_ADR_0017,
        constants=(_ON_EDGE,),
    ),
    TierBSpec(
        name="mesh_outline_along",
        function="hydraulik.engines.dflowfm.mesh.MeshGeometry.outline_along",
        definition="The outline edges (edges of one face) whose middle lies within a "
        "tolerance of a polyline, their number and their total length.",
        convention="The distance to the nearest point of any segment of the line; the "
        "lengths summed by NumPy's pairwise sum (CMP-3.6).",
        source=_ADR_0017,
    ),
)
"""The Tier B formulas of the module: the checks of places against a mesh (CMP-2.2)."""
