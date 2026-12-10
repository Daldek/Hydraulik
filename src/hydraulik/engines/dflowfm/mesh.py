"""The 2D mesh of a D-Flow FM model, built with MeshKernel (Koga H0).

The mesh starts as square cells of the base size inside the domain polygon (a cell
crossed by the outline is left out, so the mesh never reaches beyond the domain), is
refined by MeshKernel's wave-Courant criterion on the bathymetry samples (a cell is
split while a shallow-water wave crosses it slower than the Courant time, down to the
base size halved ``levels`` times; hanging nodes are connected by triangles) and gets
its bed level at the nodes and at the faces by triangulation of the samples. MeshKernel
8.4.1 needs the mesh set again after it is changed (``mesh2d_set(mesh2d_get())``),
otherwise the interpolation answers for an uncompacted node list; holes of the
triangulation (-999, outside the hull of the samples) take the closest sample.

HYDROLIB-core 1.6.1 writes the net file (``mesh2d_node_z`` with the standard name
``altitude``, which D-Flow FM reads as the bed level at the nodes) but no grid mapping,
and rewrites the file at every save, so :func:`add_crs_variable` adds the variable
``projected_coordinate_system`` after the last save: D-Flow FM looks for it first and
takes the EPSG code from its value (``io_netcdf.f90``, ``detect_coordinate_system``),
and treats every code but 4326 as Cartesian.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
from hydraulik.exceptions import CalculationError, InvalidInputError

__all__ = [
    "CRS_VARIABLE",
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

_HOLE: Final = -999.0
_ON_EDGE_M: Final = 1e-3
"""A point this close to the edge of a face [m] is in the face, as D-Flow FM's
point-in-polygon test (``pinpok``) counts a point on an edge as inside."""


@dataclass(frozen=True)
class MeshSummary:
    """What the mesh of a model is.

    Attributes
    ----------
    nodes, edges, faces : int
        The size of the mesh.
    base_faces : int
        Cells of the base mesh, before the refinement.
    refinement : str
        ``wave_courant`` or ``none``.
    courant_time_s : float or None
        The Courant time of the refinement [s].
    min_cell_size_m : float or None
        The smallest cell size the refinement may reach [m].
    levels : int
        How many times a base cell may be halved.
    bed_level_min_m, bed_level_max_m : float
        The range of the bed level at the nodes [m above the datum].
    bed_nodes_filled : int
        Nodes outside the hull of the samples that took the closest sample.
    """

    nodes: int
    edges: int
    faces: int
    base_faces: int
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

    def _edges(self) -> tuple[NDArray[np.bool_], Index, Index]:
        valid = self.faces >= 0
        counts = valid.sum(axis=1)
        following = np.roll(self.faces, -1, axis=1)
        following[np.arange(self.faces.shape[0]), counts - 1] = self.faces[:, 0]
        return valid, np.where(valid, self.faces, 0), np.where(valid, following, 0)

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
        valid, first, second = self._edges()
        x1, y1 = self.node_x[first], self.node_y[first]
        x2, y2 = self.node_x[second], self.node_y[second]
        dx, dy = x2 - x1, y2 - y1
        length2 = np.where(valid, dx * dx + dy * dy, 1.0)
        length2 = np.where(length2 > 0.0, length2, 1.0)
        found = np.zeros(np.asarray(x_m).size, dtype=bool)
        for index, (x, y) in enumerate(zip(np.ravel(x_m), np.ravel(y_m), strict=True)):
            along = np.clip(((x - x1) * dx + (y - y1) * dy) / length2, 0.0, 1.0)
            gap2 = (x1 + along * dx - x) ** 2 + (y1 + along * dy - y) ** 2
            if bool((valid & (gap2 <= _ON_EDGE_M**2)).any()):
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
        valid, first, second = self._edges()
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
    holes = values == _HOLE
    if holes.any():
        closest = kernel.mesh2d_averaging_interpolation(
            samples, location, mk.AveragingMethod.CLOSEST_POINT, 1.01, 1
        )
        values[holes] = np.asarray(closest.values, dtype=np.float64)[holes]
        left = int((values == _HOLE).sum())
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
    courant_time_s : float or None
        The Courant time of the wave-Courant refinement [s]; ``None`` refines nothing.
    levels : int
        How many times a base cell may be halved.

    Returns
    -------
    BuiltMesh
        The network with the bed level at nodes and faces, and its summary.

    Raises
    ------
    InvalidInputError
        If no whole base cell fits in the domain (reason ``empty_domain``) or the
        samples do not reach a part of the mesh (``bathymetry_gap``).
    """
    mk = require("meshkernel", "dflowfm")
    net_models = require("hydrolib.core.dflowfm.net.models", "dflowfm")
    outline = np.asarray(domain, dtype=np.float64)
    if not np.array_equal(outline[0], outline[-1]):
        outline = np.vstack([outline, outline[:1]])
    west, south = outline.min(axis=0)
    east, north = outline.max(axis=0)
    columns = max(1, math.ceil((east - west) / cell_size_m - 1e-9))
    rows = max(1, math.ceil((north - south) / cell_size_m - 1e-9))
    network = net_models.Network(is_geographic=False)
    kernel = network.meshkernel
    kernel.mesh2d_make_rectangular_mesh_from_polygon(
        mk.MakeGridParameters(
            num_columns=columns,
            num_rows=rows,
            origin_x=float(west),
            origin_y=float(south),
            block_size_x=cell_size_m,
            block_size_y=cell_size_m,
        ),
        mk.GeometryList(
            x_coordinates=np.ascontiguousarray(outline[:, 0]),
            y_coordinates=np.ascontiguousarray(outline[:, 1]),
        ),
    )
    base_faces = int(kernel.mesh2d_get().face_x.size)
    if base_faces == 0:
        raise InvalidInputError(
            f"no whole cell of {cell_size_m:g} m fits in the domain",
            details={"option": "cell_size_m", "value": cell_size_m},
            hint="Make the cells smaller or the domain larger.",
            reason="empty_domain",
        )
    x, y, z = (np.ascontiguousarray(a, dtype=np.float64) for a in samples_xyz)
    samples = mk.GeometryList(x_coordinates=x, y_coordinates=y, values=z)
    refine = courant_time_s is not None and levels > 0
    min_cell_size_m = cell_size_m / 2**levels if refine else None
    if refine:
        kernel.mesh2d_refine_based_on_samples(
            samples=samples,
            relative_search_radius=0.5,
            minimum_num_samples=1,
            mesh_refinement_params=mk.MeshRefinementParameters(
                refinement_type=mk.RefinementType.WAVE_COURANT,
                max_courant_time=float(courant_time_s or 0.0),
                min_edge_size=float(min_cell_size_m or cell_size_m),
                max_refinement_iterations=levels,
                connect_hanging_nodes=True,
                smoothing_iterations=0,
            ),
        )
    # MeshKernel 8.4.1 interpolates for an uncompacted node list after a change;
    # setting the mesh again compacts it.
    kernel.mesh2d_set(kernel.mesh2d_get())
    mesh = kernel.mesh2d_get()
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
        faces=int(mesh.face_x.size),
        base_faces=base_faces,
        refinement="wave_courant" if refine else "none",
        courant_time_s=courant_time_s if refine else None,
        min_cell_size_m=min_cell_size_m,
        levels=levels if refine else 0,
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
