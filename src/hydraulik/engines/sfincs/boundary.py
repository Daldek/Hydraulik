"""The boundary files of a SFINCS model, from ``hydraulik-boundary/1`` (ADR-0013).

A water level drives the cells of the mask with ``msk = 2``; a discharge enters at a
point. Checked against the sources of SFINCS v2.4.1 (``sfincs_input.f90``,
``sfincs_boundaries.f90``, ``sfincs_domain.f90``, ``sfincs_discharges.f90``,
``sfincs_continuity.f90`` and Delft3D's ``astro.f90`` that SFINCS builds):

* ``sfincs.bnd`` (key ``bndfile``): ``x y`` of each water-level point, one per line, in
  the order of the places across the files;
* ``sfincs.bzs`` (``bzsfile``): on each line the time [s from ``tref``] and one level
  [m] per bnd point, interpolated linearly in time. A cell with ``msk = 2`` takes the
  level of its two nearest bnd points weighted by the inverse of their distance (with
  one point, that point's level), never below its bed, and passes it to its regular
  neighbours (``msk = 1``) through a weakly reflective boundary; a cell with ``msk = 2``
  and no regular neighbour is never set;
* ``sfincs.bca`` (``bcafile``): one ``[forcing]`` block per bnd point in the order of
  ``sfincs.bnd``, its lines ``NAME amplitude phase`` with the names of Delft3D's table
  (:func:`hydraulik.engines.tide.delft3d_names`), the same constituents in the same
  order in every block (SFINCS keeps one list of names). The tide is added to the level
  of ``sfincs.bzs``, which holds the mean level Z0: SFINCS puts an ``A0`` of amplitude
  0 in front of the constituents and ``astro.f90`` never sets its frequency, so Z0
  cannot go into ``sfincs.bca``. The nodal factors are those of ``tref``, which is UTC,
  so the Greenwich phase lags of the contract apply as they are;
* ``sfincs.src`` (``srcfile``): ``x y`` of each discharge point, and ``sfincs.dis``
  (``disfile``): the time and one discharge [m3/s] per src point. The water is added
  to the cell that holds the point, so it must be a regular active cell.

SFINCS keeps these times as 4-byte reals, so ``tref`` is the start of the model and
the times stay small. The module needs numpy and, for a boundary in another CRS than
the model, pyproj.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._optional import require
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
from hydraulik.boundary.model import Datum
from hydraulik.engines.tide import delft3d_names
from hydraulik.exceptions import InvalidInputError, UnsupportedError
from hydraulik.nogat_formulas import Source, TierBSpec

__all__ = [
    "DRIVEN_QUANTITIES",
    "TIER_B",
    "BoundaryPoint",
    "DischargeForcing",
    "SfincsForcing",
    "WaterLevelForcing",
    "boundary_roles",
    "check_boundaries",
    "forcing_from_boundaries",
    "render_bca",
    "render_points",
    "render_series",
    "tide_constituents",
]

ENGINE: Final = "SFINCS"

DRIVEN_QUANTITIES: Final = ("water_level", "discharge")
"""The quantities of the contract that the SFINCS writer takes."""

Float = NDArray[np.float64]


@dataclass(frozen=True)
class BoundaryPoint:
    """A place of a boundary file as a point of the model.

    Attributes
    ----------
    path : str
        The boundary file.
    place : str
        The name of the place in it.
    boundary : str
        Its ``boundary_name``.
    x_m, y_m : float
        Position in the CRS of the model [m].
    """

    path: str
    place: str
    boundary: str
    x_m: float
    y_m: float


@dataclass(frozen=True, eq=False)
class WaterLevelForcing:
    """The water level at the boundary points: ``sfincs.bnd``, ``.bzs``, ``.bca``.

    Attributes
    ----------
    points : tuple of BoundaryPoint
        The bnd points, in the order of the files.
    times_s : ndarray
        Times [s from ``tref``], increasing, from 0 to ``tstop`` at least.
    level_m : ndarray
        Level of each point at each time [m above the datum of the terrain], shape
        ``(times, points)``; for a harmonic boundary its mean level Z0.
    constituents : tuple of str
        Delft3D's names of the constituents of the tide; empty for time series.
    amplitude_m, phase_deg : ndarray or None
        Amplitude [m] and Greenwich phase lag [degrees, UTC] of each constituent at
        each point, shape ``(points, constituents)``; ``None`` for time series.
    """

    points: tuple[BoundaryPoint, ...]
    times_s: Float
    level_m: Float
    constituents: tuple[str, ...] = ()
    amplitude_m: Float | None = None
    phase_deg: Float | None = None


@dataclass(frozen=True, eq=False)
class DischargeForcing:
    """The discharge of the point sources: ``sfincs.src`` and ``sfincs.dis``.

    Attributes
    ----------
    points : tuple of BoundaryPoint
        The src points, in the order of the files.
    times_s : ndarray
        Times [s from ``tref``], increasing, from 0 to ``tstop`` at least.
    discharge_m3s : ndarray
        Discharge into the model at each point and time [m3/s], shape
        ``(times, points)``.
    """

    points: tuple[BoundaryPoint, ...]
    times_s: Float
    discharge_m3s: Float


@dataclass(frozen=True, eq=False)
class SfincsForcing:
    """What the boundaries of a model become in SFINCS.

    Attributes
    ----------
    water_level : WaterLevelForcing or None
        The water level, ``None`` without one.
    discharge : DischargeForcing or None
        The point sources, ``None`` without a discharge.
    filled_values : int
        Values that were missing inside the period and were bridged in time.
    """

    water_level: WaterLevelForcing | None
    discharge: DischargeForcing | None
    filled_values: int


def tide_constituents(files: Sequence[BoundaryFile]) -> tuple[str, ...]:
    """Return Delft3D's names of the tide of the harmonic files, in one order.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.

    Returns
    -------
    tuple of str
        The constituents in the order of the first harmonic file; empty when no file
        is harmonic.

    Raises
    ------
    UnsupportedError
        If a name is not in Delft3D's table (reason ``constituent_unsupported``), two
        names are one constituent (``duplicate_constituent``), or two files have
        different constituents (``constituents_differ``): SFINCS reads one list of
        names for every boundary point.
    """
    names: tuple[str, ...] = ()
    first = ""
    for item in files:
        harmonics = item.boundary.harmonics
        if harmonics is None:
            continue
        mapped = delft3d_names(harmonics.constituents, engine=ENGINE)
        if not names:
            names, first = mapped, item.path
        elif set(mapped) != set(names):
            raise UnsupportedError(
                f"{item.path} has the constituents {', '.join(mapped)}, {first} has "
                f"{', '.join(names)}; SFINCS reads one list for every boundary point",
                details={
                    "constituents": {first: list(names), item.path: list(mapped)},
                },
                hint="Give every harmonic boundary the same constituents "
                "(`boundary build --constituents`).",
                reason="constituents_differ",
            )
    return names


def check_boundaries(
    files: Sequence[BoundaryFile], *, terrain_datum: Datum | None
) -> None:
    """Refuse boundaries that a SFINCS model cannot take.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.
    terrain_datum : Datum or None
        The datum of the terrain, ``None`` when it was not stated.

    Raises
    ------
    UnsupportedError
        If a file holds a quantity other than a water level or a discharge (reason
        ``boundary_quantity_unsupported``), or the constituents cannot be written
        (:func:`tide_constituents`).
    InvalidInputError
        If the water levels are of two kinds (``mixed_water_level_kinds``), on another
        datum than the terrain (``datum_mismatch``) or the terrain's datum is not
        stated (``datum_missing``).
    """
    refuse_quantities(files, DRIVEN_QUANTITIES, engine=ENGINE)
    water_level_kind(files)
    check_datums(files, terrain_datum)
    tide_constituents(files)


def _taken(files: Sequence[BoundaryFile], quantity: str) -> bool:
    return any(
        quantity in item.boundary.quantities_at(index)
        for item in files
        for index in range(len(item.boundary.places))
    )


def boundary_roles(files: Sequence[BoundaryFile]) -> tuple[str, ...]:
    """Return the roles of :data:`~hydraulik.engines.sfincs.inp.FILES` they need.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries of the model.

    Returns
    -------
    tuple of str
        ``water_level_points``, ``water_level`` and ``initial_level``, the start of the
        water, for a water level, ``tide`` for a harmonic one, ``discharge_points`` and
        ``discharge`` for a discharge.

    Examples
    --------
    >>> boundary_roles(())
    ()
    """
    roles: list[str] = []
    if _taken(files, "water_level"):
        roles += ["initial_level", "water_level_points", "water_level"]
        if any(item.boundary.kind == "harmonic" for item in files):
            roles.append("tide")
    if _taken(files, "discharge"):
        roles += ["discharge_points", "discharge"]
    return tuple(roles)


def _model_xy(item: BoundaryFile, epsg: int) -> tuple[Float, Float]:
    """Return the coordinates of the places of a file in the CRS of the model."""
    x = np.asarray([place.x for place in item.boundary.places], dtype=np.float64)
    y = np.asarray([place.y for place in item.boundary.places], dtype=np.float64)
    target = f"EPSG:{epsg}"
    if item.boundary.crs == target:
        return x, y
    pyproj = require("pyproj", "model")
    try:
        transformer = pyproj.Transformer.from_crs(
            item.boundary.crs, target, always_xy=True
        )
    except pyproj.exceptions.CRSError as exc:
        raise InvalidInputError(
            f"{item.path}: its CRS {item.boundary.crs} cannot be moved to {target}",
            details={"path": item.path, "crs": item.boundary.crs},
            reason="invalid_crs",
        ) from exc
    moved_x, moved_y = transformer.transform(x, y)
    result_x = np.asarray(moved_x, dtype=np.float64)
    result_y = np.asarray(moved_y, dtype=np.float64)
    if not (np.all(np.isfinite(result_x)) and np.all(np.isfinite(result_y))):
        raise InvalidInputError(
            f"{item.path}: a place has no position in {target}",
            details={"path": item.path, "crs": item.boundary.crs},
            reason="invalid_coordinates",
        )
    return result_x, result_y


def forcing_from_boundaries(
    files: Sequence[BoundaryFile],
    *,
    terrain_datum: Datum | None,
    epsg: int,
    start_s: float,
    stop_s: float,
) -> SfincsForcing:
    """Turn the boundaries of a model into the series of the SFINCS files.

    Parameters
    ----------
    files : sequence of BoundaryFile
        The boundaries, in the order the points are written.
    terrain_datum : Datum or None
        The datum of the terrain.
    epsg : int
        The CRS of the model; places in another CRS are moved into it.
    start_s, stop_s : float
        The period of the model [UTC s]; ``start_s`` is ``tref``.

    Returns
    -------
    SfincsForcing
        The water level of every place that takes one and the discharge of every place
        that takes one, from 0 to ``stop_s - start_s`` [s from ``tref``], gaps
        bridged.

    Raises
    ------
    UnsupportedError, InvalidInputError
        As :func:`check_boundaries`, and for a period that is empty or outside the
        common span of the time series (reason ``out_of_range``).
    """
    check_boundaries(files, terrain_datum=terrain_datum)
    check_period(common_span(files), start_s, stop_s)
    constituents = tide_constituents(files)
    level_axis = time_axis(files, "water_level", start_s, stop_s)
    discharge_axis = time_axis(files, "discharge", start_s, stop_s)
    filled = 0
    level_points: list[BoundaryPoint] = []
    levels: list[Float] = []
    amplitudes: list[Float] = []
    phases: list[Float] = []
    source_points: list[BoundaryPoint] = []
    discharges: list[Float] = []
    for item in files:
        boundary = item.boundary
        x, y = _model_xy(item, epsg)
        harmonics = boundary.harmonics
        order: list[int] = []
        if harmonics is not None:
            mapped = delft3d_names(harmonics.constituents, engine=ENGINE)
            order = [mapped.index(name) for name in constituents]
        for index, place in enumerate(boundary.places):
            point = BoundaryPoint(
                item.path, place.name, place.boundary, float(x[index]), float(y[index])
            )
            taken = boundary.quantities_at(index)
            if "water_level" in taken:
                level_points.append(point)
                if harmonics is not None:
                    amplitudes.append(harmonics.amplitude_m[index, order])
                    phases.append(harmonics.phase_deg[index, order])
                    mean = float(harmonics.mean_level_m[index])
                    levels.append(np.full(level_axis.size, mean))
                else:
                    values, count = series_on(item, "water_level", index, level_axis)
                    levels.append(values)
                    filled += count
            if "discharge" in taken:
                source_points.append(point)
                values, count = series_on(item, "discharge", index, discharge_axis)
                discharges.append(values)
                filled += count
    water_level = None
    if level_points:
        water_level = WaterLevelForcing(
            points=tuple(level_points),
            times_s=level_axis - start_s,
            level_m=np.column_stack(levels),
            constituents=constituents,
            amplitude_m=np.vstack(amplitudes) if constituents else None,
            phase_deg=np.vstack(phases) if constituents else None,
        )
    discharge = None
    if source_points:
        discharge = DischargeForcing(
            points=tuple(source_points),
            times_s=discharge_axis - start_s,
            discharge_m3s=np.column_stack(discharges),
        )
    return SfincsForcing(water_level, discharge, filled)


def render_points(points: Sequence[BoundaryPoint]) -> str:
    r"""Render ``sfincs.bnd`` or ``sfincs.src``: ``x y`` of each point.

    Parameters
    ----------
    points : sequence of BoundaryPoint
        The points, in the CRS of the model.

    Returns
    -------
    str
        One line per point.

    Examples
    --------
    >>> render_points([BoundaryPoint("a.nc", "p", "b", 500000.0, 600000.25)])
    '500000.000 600000.250\n'
    """
    return "".join(f"{point.x_m:.3f} {point.y_m:.3f}\n" for point in points)


def render_series(times_s: Float, values: Float) -> str:
    """Render ``sfincs.bzs`` or ``sfincs.dis``: the time and one value per point.

    Parameters
    ----------
    times_s : ndarray
        Times [s from ``tref``].
    values : ndarray
        Shape ``(times, points)``: levels [m] or discharges [m3/s].

    Returns
    -------
    str
        One line per time.

    Examples
    --------
    >>> import numpy as np
    >>> print(render_series(np.array([0.0, 600.0]), np.array([[0.2, 1.5], [0.3, 2.0]])))
           0.0     0.2000     1.5000
         600.0     0.3000     2.0000
    <BLANKLINE>
    """
    return "".join(
        f"{time:10.1f}" + "".join(f" {value:10.4f}" for value in row) + "\n"
        for time, row in zip(times_s, values, strict=True)
    )


def render_bca(forcing: WaterLevelForcing) -> str:
    """Render ``sfincs.bca``: one ``[forcing]`` block per bnd point.

    Parameters
    ----------
    forcing : WaterLevelForcing
        A harmonic water level.

    Returns
    -------
    str
        The blocks in the order of the points; SFINCS skips every line with
        ``Name``, ``Function``, ``Quantity`` or ``Unit`` and reads the others as
        ``NAME amplitude phase``.
    """
    assert forcing.amplitude_m is not None and forcing.phase_deg is not None
    blocks: list[str] = []
    for index, point in enumerate(forcing.points):
        lines = [
            "[forcing]",
            f"{'Name':<32}= {point.place}",
            f"{'Function':<32}= astronomic",
            f"{'Quantity':<32}= astronomic component",
            f"{'Unit':<32}= -",
            f"{'Quantity':<32}= waterlevelbnd amplitude",
            f"{'Unit':<32}= m",
            f"{'Quantity':<32}= waterlevelbnd phase",
            f"{'Unit':<32}= deg",
        ]
        lines += [
            f"{name:<8} {amplitude:12.6f} {phase:12.4f}"
            for name, amplitude, phase in zip(
                forcing.constituents,
                forcing.amplitude_m[index],
                forcing.phase_deg[index],
                strict=True,
            )
        ]
        blocks.append("\n".join(lines) + "\n")
    return "\n".join(blocks)


TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="sfincs_boundary_times",
        function="hydraulik.engines.sfincs.boundary.forcing_from_boundaries",
        definition="The series of the SFINCS boundary files: each quantity on its time "
        "axis over the period, the time in seconds from tref (the start), gaps "
        "bridged and their count summed.",
        convention="tref = tstart, the start of the model in UTC; the mean level of a "
        "tide goes into bzs, never as the A0 line of bca (SFINCS v2.4.1 never sets "
        "the frequency of A0).",
        source=Source(
            citation="Hydraulik, ADR-0014: SFINCS takes its water level and discharges "
            "from hydraulik-boundary/1, written by Hydraulik",
            locator="Decision: Time; option D rejected",
            url="https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0014-sfincs-boundaries.md",
        ),
    ),
)
"""The Tier B formulas of the module: the times of the boundary files (CMP-2.2)."""
