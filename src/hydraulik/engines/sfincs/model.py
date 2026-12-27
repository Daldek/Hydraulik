"""Writing a SFINCS regular-grid model (ADR-0004).

The writer produces the files of SFINCS v2.4.1 in binary input mode, the default
(``inputformat = bin``), checked against the sources ``sfincs_input.f90``,
``sfincs_domain.f90``, ``sfincs_infiltration.f90`` and ``sfincs_boundaries.f90``:

* ``sfincs.ind``: int32 ``np`` (the number of active cells), then ``np`` int32 cell
  indices ``(m - 1) * nmax + n`` (1-based, ``n`` the row from the south edge, ``m`` the
  column from the west edge), in the order of increasing ``m`` and then ``n``;
* ``sfincs.msk`` (int8: 1 active, 2 water-level boundary, 3 outflow), ``sfincs.dep``
  (float32 [m]), ``sfincs.man`` (float32 Manning ``n``) and ``sfincs.scs`` (float32, the
  SCS retention ``S`` in inches of :mod:`hydraulik.model.scs`): one value per active
  cell in that same order;
* ``sfincs.rst``: the water level at the start per active cell, a restart file of
  flavour 3 (``read_binary_restart_file`` of ``sfincs_initial_conditions.F90``). The
  ``inifile`` would hold the same numbers, but v2.4.1 reads its name with a variable
  it never sets (``nchar``);
* ``sfincs.precip``: ``time [s]`` and ``intensity [mm/h]`` in text. SFINCS extrapolates
  the last segment linearly, so a series that ends falling goes negative and removes
  water without a warning (checked on SFINCS v2.4.1): every series ends with a flat
  segment that reaches ``tstop``;
* ``sfincs.obs``: ``x y "name"`` of the observation points (SFINCS keeps a name only
  when it is quoted and calls the others ``station_001``, ``station_002``, ...);
* ``sfincs.crs``: the cross-sections, for each its quoted name, ``rows 2`` and its
  vertices (``read_crs_file`` of ``sfincs_crosssections.f90``);
* ``sfincs.bnd``, ``.bzs``, ``.bca``, ``.src`` and ``.dis``: the boundaries
  (:mod:`hydraulik.engines.sfincs.boundary`);
* ``sfincs.inp``: the ``key = value`` file. ``tref`` and ``tstart`` are the start of
  the model and every time of the files counts seconds from it.

Arrays are shaped ``(rows, columns)`` with row 0 at the **south** edge, as SFINCS
stores them; :func:`hydraulik.terrain.grid` flips a north-up raster into that order.
The writer needs numpy, hence the ``model`` extra.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from hydraulik.engines.sfincs.boundary import (
    BoundaryPoint,
    DischargeForcing,
    WaterLevelForcing,
    render_bca,
    render_points,
    render_series,
)
from hydraulik.engines.sfincs.inp import FILES
from hydraulik.engines.tide import delft3d_names
from hydraulik.exceptions import InvalidInputError, UnsupportedError
from hydraulik.model.scs import RETENTION
from hydraulik.nogat_formulas import UNITS, Constant, Source, TierBSpec, convert

__all__ = [
    "FILES",
    "ModelInputs",
    "PrecipSeries",
    "RegularGrid",
    "TIER_B",
    "active_order",
    "next_to",
    "precip_breakpoints",
    "render_inp",
    "write_model",
]

_TIME_FORMAT: Final = "%Y%m%d %H%M%S"

_BOUNDARY_KEYS: Final = {
    "water_level_points": "bndfile",
    "water_level": "bzsfile",
    "tide": "bcafile",
    "discharge_points": "srcfile",
    "discharge": "disfile",
}
"""The ``sfincs.inp`` key of each boundary file, by role of :data:`FILES`."""


_EXTRACTION = Source(
    citation="Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), "
    "checked on SFINCS v2.4.1",
    locator="section 4, precipfile: "
    "time [s] and intensity [mm/h], linearly interpolated, the last segment extended "
    "linearly past the last record",
)
_INP = Source(
    citation="Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst",
    locator="tref, tstart and tstop as yyyymmdd HHMMSS; the precipitation file in "
    "mm/h against seconds from tref",
    url="https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/input.rst",
)
_STEP_HOLD = Constant(
    name="step_hold",
    value=Fraction(1),
    unit="s",
    source=Source(
        citation="Hydraulik's SFINCS writer, a convention of its own (ADR-0021, "
        "Inventory, the Tier B row of precipitation)",
        locator="a block written from its start to this time before its end keeps "
        "the volume within half of it times the jump of intensity per change of step",
    ),
)
_SECONDS_PER_HOUR = Constant(
    name="seconds_per_hour",
    value=UNITS["h"].factor,
    unit="s/h",
    source=UNITS["h"].source,
)

STEP_HOLD_S: Final = float(_STEP_HOLD.value)
"""A block of rain is written from its start to ``STEP_HOLD_S`` before its end, so the
linear interpolation of SFINCS reproduces the block (Tier B ``precip_breakpoints``)."""

Float = NDArray[np.float64]
Bool = NDArray[np.bool_]


@dataclass(frozen=True)
class RegularGrid:
    """A regular SFINCS grid without rotation.

    Attributes
    ----------
    x0_m, y0_m : float
        Lower-left corner of the grid, the edge of the first cell [m].
    dx_m : float
        Cell size [m]; cells are square.
    columns, rows : int
        ``mmax`` and ``nmax``.
    epsg : int
        EPSG code of the projected CRS (metres).
    """

    x0_m: float
    y0_m: float
    dx_m: float
    columns: int
    rows: int
    epsg: int = 2180

    @property
    def shape(self) -> tuple[int, int]:
        """tuple: ``(rows, columns)``, the shape of every array of the model."""
        return (self.rows, self.columns)

    def cell_of(self, x_m: float, y_m: float) -> tuple[int, int] | None:
        """Return the ``(row, column)`` of the cell that holds a point, or ``None``.

        Parameters
        ----------
        x_m, y_m : float
            Position in the CRS of the grid [m].

        Returns
        -------
        tuple of (int, int) or None
            0-based row from the south edge and column from the west edge.

        Examples
        --------
        >>> RegularGrid(0.0, 0.0, 2.0, 10, 5).cell_of(3.0, 1.0)
        (0, 1)
        """
        column = int((x_m - self.x0_m) // self.dx_m)
        row = int((y_m - self.y0_m) // self.dx_m)
        if 0 <= column < self.columns and 0 <= row < self.rows:
            return (row, column)
        return None

    def centre_of(self, row: int, column: int) -> tuple[float, float]:
        """Return the centre ``(x_m, y_m)`` of a cell."""
        return (
            self.x0_m + (column + 0.5) * self.dx_m,
            self.y0_m + (row + 0.5) * self.dx_m,
        )


@dataclass(frozen=True)
class PrecipSeries:
    """Uniform rain as breakpoints of a linearly interpolated series.

    Attributes
    ----------
    times_s : tuple of float
        Time of each breakpoint [s from ``tref``], increasing.
    intensity_mm_h : tuple of float
        Rain intensity at each breakpoint [mm/h], not negative.
    """

    times_s: tuple[float, ...]
    intensity_mm_h: tuple[float, ...]

    def depth_mm(self) -> float:
        """float: the depth [mm] SFINCS integrates (trapezoids of the breakpoints)."""
        t = np.asarray(self.times_s, dtype=float)
        i = np.asarray(self.intensity_mm_h, dtype=float)
        per_hour = convert(1.0, "h", "s")
        return float(np.sum(0.5 * (i[1:] + i[:-1]) * np.diff(t)) / per_hour)


def precip_breakpoints(
    step_depth_mm: Float | list[float],
    timestep_s: float,
    tstop_s: float,
    *,
    start_s: float = 0.0,
) -> PrecipSeries:
    """Turn the rain depth of each step into the breakpoints SFINCS expects.

    Each step is written at its start and :data:`STEP_HOLD_S` before its end; the rain
    stops with a zero at the end of the last step and a zero at ``tstop_s``, so the
    series ends flat.

    Parameters
    ----------
    step_depth_mm : array-like
        Depth of rain in each step [mm], such as ``HyetographResult.intensities_mm``.
    timestep_s : float
        Length of a step [s].
    tstop_s : float
        End of the simulation [s from ``tref``]; at least the end of the rain.
    start_s : float, optional
        Time the first step starts [s from ``tref``].

    Returns
    -------
    PrecipSeries
        The breakpoints.

    Raises
    ------
    InvalidInputError
        If a depth is negative, the step is not positive or ``tstop_s`` is before the
        end of the rain.

    Examples
    --------
    >>> series = precip_breakpoints([1.0, 2.0], 600.0, 3600.0)
    >>> round(series.depth_mm(), 3)
    2.999
    >>> series.intensity_mm_h[-2:]
    (0.0, 0.0)
    """
    depth = np.asarray(step_depth_mm, dtype=float)
    if timestep_s <= 0 or depth.size == 0 or (depth < 0).any():
        raise InvalidInputError(
            "rain steps need a positive timestep and non-negative depths",
            details={"option": "step_depth_mm"},
            reason="invalid_rain",
        )
    end_s = start_s + depth.size * timestep_s
    if tstop_s < end_s:
        raise InvalidInputError(
            f"the simulation ends at {tstop_s:g} s, before the rain at {end_s:g} s",
            details={"option": "tstop_s", "value": tstop_s},
            hint="Lengthen the simulation (the recession after the rain).",
            reason="out_of_range",
        )
    intensity = depth * convert(1.0, "h", "s") / timestep_s
    times: list[float] = []
    values: list[float] = []
    for index, value in enumerate(intensity):
        t0 = start_s + index * timestep_s
        times += [t0, t0 + timestep_s - min(STEP_HOLD_S, timestep_s / 2)]
        values += [float(value), float(value)]
    times.append(end_s)
    values.append(0.0)
    if tstop_s > end_s:
        times.append(float(tstop_s))
        values.append(0.0)
    else:  # the rain lasts to tstop: keep the last segment flat
        times.append(end_s + STEP_HOLD_S)
        values.append(0.0)
    return PrecipSeries(tuple(times), tuple(values))


@dataclass
class ModelInputs:
    """Everything a regular-grid SFINCS model is made of.

    Attributes
    ----------
    grid : RegularGrid
        The grid.
    elevation_m : ndarray
        Bed level of each cell [m], shape ``grid.shape``, row 0 at the south.
    active : ndarray of bool
        Cells that are part of the domain; the others are inactive (``msk = 0``).
    tref : datetime
        The start of the model, a UTC instant in whole seconds: ``tref`` and
        ``tstart`` of ``sfincs.inp``; every time of the files counts from it.
    tstop_s : float
        End of the simulation [s from ``tref``], whole seconds.
    precip : PrecipSeries or None
        Uniform rain; ``None`` for a model without rain (no ``precipfile``).
    outflow : ndarray of bool or None
        Active cells where water leaves freely (``msk = 3``): the water depth is kept
        at zero there. ``None`` closes the whole boundary.
    water_level_edge : ndarray of bool or None
        Active cells that take the water level of the boundary points (``msk = 2``);
        each needs a regular neighbour (``msk = 1``) to pass it on. Given exactly when
        ``water_level`` is.
    water_level : WaterLevelForcing or None
        The water level of the boundary points (``sfincs.bnd``, ``.bzs``, ``.bca``).
    discharge : DischargeForcing or None
        The point sources (``sfincs.src``, ``.dis``); each lies in a regular cell.
    manning : float or ndarray
        Manning ``n`` [s/m^(1/3)], uniform or per cell.
    retention_in : ndarray or None
        SCS potential maximum retention ``S`` of each cell [in] (spec
        ``scs_retention`` of :mod:`hydraulik.model.scs`), as ``sfincs.scs`` holds it;
        0 for no infiltration. ``None`` switches infiltration off.
    initial_level_m : float, ndarray or None
        The water level at the start [m], uniform (``zsini``) or per cell
        (``sfincs.rst``): a cell starts at the higher of it and its bed. ``None``
        leaves it to SFINCS, which takes 0 m, so a bed below 0 m starts under water.
    initial_abstraction : float
        ``sfacinf``, the share of ``S`` that is the initial abstraction (the ratio of
        the spec ``scs_retention``).
    observation_points : tuple of (x_m, y_m, name)
        Points whose water level SFINCS writes to ``sfincs_his.nc``.
    cross_sections : tuple of (name, ((x_m, y_m), ...))
        Lines through which SFINCS writes the discharge to ``sfincs_his.nc``, positive
        towards the left of the direction the line is drawn in.
    huthresh_m : float
        Wet/dry threshold [m]; one place feeds the solver and, later, a subgrid table.
    dtmax_s : float
        Upper bound of the adaptive time step [s].
    alpha : float
        CFL factor.
    advection : bool
        Momentum advection (SSWE): needed for supercritical flow in the mountains.
    dtout_s, dthisout_s : float
        Interval of the map output and of the point output [s].
    dtmaxout_s : float or None
        Interval in which SFINCS writes the maxima and starts them again [s]; ``None``
        for one interval, the whole run.
    extra : dict
        More ``sfincs.inp`` keys; they replace the generated ones.
    """

    grid: RegularGrid
    elevation_m: Float
    active: Bool
    tref: datetime
    tstop_s: float
    precip: PrecipSeries | None = None
    outflow: Bool | None = None
    water_level_edge: Bool | None = None
    water_level: WaterLevelForcing | None = None
    discharge: DischargeForcing | None = None
    manning: float | Float = 0.04
    retention_in: Float | None = None
    initial_level_m: float | Float | None = None
    initial_abstraction: float = RETENTION.constant("initial_abstraction_ratio")
    observation_points: tuple[tuple[float, float, str], ...] = ()
    cross_sections: tuple[tuple[str, tuple[tuple[float, float], ...]], ...] = ()
    huthresh_m: float = 0.05
    dtmax_s: float = 60.0
    alpha: float = 0.5
    advection: bool = True
    dtout_s: float = 600.0
    dthisout_s: float = 60.0
    dtmaxout_s: float | None = None
    extra: dict[str, str | float | int] = field(default_factory=dict)

    def mask(self) -> NDArray[np.int8]:
        """Return ``msk`` of every cell: 0 inactive, 1 active, 2 water level, 3 outflow.

        Returns
        -------
        ndarray of int8
            Shape ``grid.shape``.
        """
        mask = np.where(self.active, 1, 0).astype(np.int8)
        if self.water_level_edge is not None:
            mask[self.water_level_edge] = 2
        if self.outflow is not None:
            mask[self.outflow] = 3
        return mask

    def validate(self) -> None:
        """Check shapes and values before anything is written.

        Raises
        ------
        InvalidInputError
            If an array has the wrong shape, no cell is active, an outflow or a
            water-level cell is not active, the two overlap, a water-level cell has no
            regular neighbour, a Manning value is out of range, the observation
            points are outside the grid, ``tref`` is not a UTC instant in whole
            seconds, a boundary series does not cover the run, the water-level cells
            come without the water level or the other way round, or a discharge point
            is not in a regular active cell. The curve numbers are the spec's to
            check (:mod:`hydraulik.model.scs`).
        UnsupportedError
            If a constituent of the tide is not named as in Delft3D's table.
        """
        shape = self.grid.shape
        arrays: dict[str, NDArray[np.generic] | None] = {
            "elevation_m": self.elevation_m,
            "active": self.active,
            "outflow": self.outflow,
            "water_level_edge": self.water_level_edge,
            "retention_in": self.retention_in,
        }
        if isinstance(self.manning, np.ndarray):
            arrays["manning"] = self.manning
        if isinstance(self.initial_level_m, np.ndarray):
            arrays["initial_level_m"] = self.initial_level_m
        for name, array in arrays.items():
            if array is not None and array.shape != shape:
                raise InvalidInputError(
                    f"{name} has shape {array.shape}, the grid has {shape}",
                    details={"option": name, "value": str(array.shape)},
                    reason="shape_mismatch",
                )
        if not self.active.any():
            raise InvalidInputError(
                "no cell of the grid is active",
                details={"option": "active"},
                hint="Check that the domain polygon overlaps the elevation raster.",
                reason="empty_domain",
            )
        if self.outflow is not None and (self.outflow & ~self.active).any():
            raise InvalidInputError(
                "an outflow cell lies outside the active domain",
                details={"option": "outflow"},
                reason="outflow_outside_domain",
            )
        if isinstance(self.manning, np.ndarray):
            roughness = self.manning[self.active]
        else:
            roughness = np.asarray([self.manning], dtype=float)
        if np.any(~np.isfinite(roughness)) or np.any(roughness <= 0):
            raise InvalidInputError(
                "Manning n must be positive and finite on every active cell",
                details={"option": "manning"},
                reason="out_of_range",
            )
        if not np.all(np.isfinite(self.elevation_m[self.active])):
            raise InvalidInputError(
                "an active cell has no elevation",
                details={"option": "elevation_m"},
                hint="Fill the gaps of the DEM or shrink the domain.",
                reason="elevation_gap",
            )
        for _, _, name in self.observation_points:
            if not name or '"' in name or "\n" in name:
                raise InvalidInputError(
                    f"observation point name {name!r} is empty or has a quote",
                    details={"option": "observation_points_file", "value": name},
                    reason="invalid_station_name",
                )
        for x, y, name in self.observation_points:
            if self.grid.cell_of(x, y) is None:
                raise InvalidInputError(
                    f"observation point {name} lies outside the grid",
                    details={"option": "observation_points_file", "value": name},
                    reason="outside_grid",
                )
        self._validate_times()
        self._validate_water_level()
        self._validate_discharge()

    def _validate_times(self) -> None:
        offset = self.tref.utcoffset()
        if offset is None or offset != timedelta(0) or self.tref.microsecond:
            raise InvalidInputError(
                f"tref {self.tref.isoformat()} is not a UTC instant in whole seconds",
                details={"option": "tref", "value": self.tref.isoformat()},
                reason="invalid_time",
            )
        if (
            not (math.isfinite(self.tstop_s) and self.tstop_s > 0.0)
            or not float(self.tstop_s).is_integer()
        ):
            raise InvalidInputError(
                f"the run must last a positive whole number of seconds, not "
                f"{self.tstop_s:g}",
                details={"option": "tstop_s", "value": self.tstop_s},
                reason="out_of_range",
            )

    def _validate_series(
        self, option: str, size: int, times_s: Float, values: Float
    ) -> None:
        """Check that a boundary series has one column per point and covers the run."""
        times = np.asarray(times_s, dtype=np.float64)
        if times.ndim != 1 or times.size < 2 or not np.all(np.isfinite(times)):
            raise InvalidInputError(
                f"the {option} needs at least two times",
                details={"option": option},
                reason="invalid_times",
            )
        if np.any(np.diff(times) <= 0.0):
            raise InvalidInputError(
                f"the times of the {option} must increase",
                details={"option": option},
                reason="invalid_times",
            )
        if values.shape != (times.size, size):
            raise InvalidInputError(
                f"the {option} has the shape {values.shape}, its times and points "
                f"give {(times.size, size)}",
                details={"option": option, "value": str(values.shape)},
                reason="shape_mismatch",
            )
        if not np.all(np.isfinite(values)):
            raise InvalidInputError(
                f"the {option} has a missing value",
                details={"option": option},
                reason="invalid_values",
            )
        if times[0] > 0.0 or times[-1] < self.tstop_s:
            raise InvalidInputError(
                f"the {option} covers {times[0]:g} to {times[-1]:g} s, the run lasts "
                f"0 to {self.tstop_s:g} s",
                details={"option": option},
                reason="out_of_range",
            )

    def _validate_water_level(self) -> None:
        edge = self.water_level_edge
        cells = edge is not None and bool(edge.any())
        if cells and self.water_level is None:
            raise InvalidInputError(
                "the model has water-level cells (msk = 2) and no water level",
                details={"option": "water_level"},
                hint="SFINCS would hold them at 0 m; give the water level of the "
                "boundary points.",
                reason="missing_option",
            )
        if self.water_level is None:
            return
        if not cells:
            raise InvalidInputError(
                "the model has a water level and no water-level cells (msk = 2)",
                details={"option": "water_level_edge_file"},
                hint="SFINCS would ignore the boundary points; mark the cells of the "
                "edge where the level applies.",
                reason="missing_option",
            )
        assert edge is not None
        if (edge & ~self.active).any():
            raise InvalidInputError(
                "a water-level cell lies outside the active domain",
                details={"option": "water_level_edge_file"},
                reason="water_level_edge_outside_domain",
            )
        if self.outflow is not None and (edge & self.outflow).any():
            raise InvalidInputError(
                f"{int((edge & self.outflow).sum())} cells are both outflow and "
                "water-level cells",
                details={"option": "water_level_edge_file"},
                reason="water_level_edge_overlaps_outlet",
            )
        isolated = edge & ~next_to(self.mask() == 1)
        if isolated.any():
            row, column = np.argwhere(isolated)[0]
            x_m, y_m = self.grid.centre_of(int(row), int(column))
            raise InvalidInputError(
                f"{int(isolated.sum())} water-level cells have no regular neighbour "
                "(msk = 1) to pass the level on to",
                details={"option": "water_level_edge_file", "x_m": x_m, "y_m": y_m},
                hint="SFINCS sets the level of a water-level cell only through a "
                "regular neighbour; leave such cells out.",
                reason="water_level_edge_isolated",
            )
        forcing = self.water_level
        _check_points(forcing.points, "water_level")
        self._validate_series(
            "water_level", len(forcing.points), forcing.times_s, forcing.level_m
        )
        if not forcing.constituents:
            if forcing.amplitude_m is not None or forcing.phase_deg is not None:
                raise InvalidInputError(
                    "a tide without constituents",
                    details={"option": "water_level"},
                    reason="shape_mismatch",
                )
            return
        names = delft3d_names(forcing.constituents, engine="SFINCS")
        if names != forcing.constituents:
            raise UnsupportedError(
                f"SFINCS knows the constituents {', '.join(forcing.constituents)} as "
                f"{', '.join(names)}",
                details={"constituents": list(forcing.constituents)},
                hint="Write the names of Delft3D's table.",
                reason="constituent_unsupported",
            )
        expected = (len(forcing.points), len(forcing.constituents))
        for array in (forcing.amplitude_m, forcing.phase_deg):
            if array is None or array.shape != expected:
                raise InvalidInputError(
                    f"amplitude and phase are {expected} (points, constituents)",
                    details={"option": "water_level"},
                    reason="shape_mismatch",
                )
            if not np.all(np.isfinite(array)):
                raise InvalidInputError(
                    "a constituent has a missing amplitude or phase",
                    details={"option": "water_level"},
                    reason="invalid_values",
                )
        assert forcing.amplitude_m is not None
        if np.any(forcing.amplitude_m < 0.0):
            raise InvalidInputError(
                "an amplitude is negative",
                details={"option": "water_level"},
                reason="out_of_range",
            )

    def _validate_discharge(self) -> None:
        forcing = self.discharge
        if forcing is None:
            return
        _check_points(forcing.points, "discharge")
        self._validate_series(
            "discharge", len(forcing.points), forcing.times_s, forcing.discharge_m3s
        )
        mask = self.mask()
        for point in forcing.points:
            cell = self.grid.cell_of(point.x_m, point.y_m)
            value = 0 if cell is None else int(mask[cell])
            if value == 1:
                continue
            where = f"{point.place} of {point.path}" if point.path else point.place
            details = {
                "option": "discharge",
                "place": point.place,
                "path": point.path,
                "x_m": point.x_m,
                "y_m": point.y_m,
            }
            if value == 0:
                raise InvalidInputError(
                    f"the discharge point {where} lies outside the active domain",
                    details=details,
                    hint="SFINCS adds a discharge to the cell that holds the point; "
                    "move the place onto a cell of the domain.",
                    reason="source_outside_domain",
                )
            raise InvalidInputError(
                f"the discharge point {where} lies on a boundary cell (msk = {value})",
                details=details,
                hint="The level of a boundary cell is set by the boundary, so the "
                "water would be lost; move the place onto a regular cell.",
                reason="source_on_boundary",
            )


def next_to(cells: Bool) -> Bool:
    """Return the cells with at least one of ``cells`` among their four neighbours.

    SFINCS exchanges water between two cells that share a side; a water-level cell
    (``msk = 2``) acts only on a regular neighbour (``msk = 1``).

    Parameters
    ----------
    cells : ndarray of bool
        Shape ``(rows, columns)``.

    Returns
    -------
    ndarray of bool
        The same shape.

    Examples
    --------
    >>> import numpy as np
    >>> next_to(np.array([[True, False, False]])).tolist()
    [[False, True, False]]
    """
    padded = np.pad(cells, 1, constant_values=False)
    result: Bool = (
        padded[2:, 1:-1] | padded[:-2, 1:-1] | padded[1:-1, 2:] | padded[1:-1, :-2]
    )
    return result


def _check_points(points: tuple[BoundaryPoint, ...], option: str) -> None:
    if not points:
        raise InvalidInputError(
            f"the {option} has no point",
            details={"option": option},
            reason="no_places",
        )
    for point in points:
        if not (math.isfinite(point.x_m) and math.isfinite(point.y_m)):
            raise InvalidInputError(
                f"the point {point.place} of the {option} has no position",
                details={"option": option, "place": point.place},
                reason="invalid_coordinates",
            )


def active_order(active: Bool) -> NDArray[np.intp]:
    """Return the 0-based positions of the active cells in SFINCS order.

    SFINCS counts the cells with the row index running fastest (``m`` outer, ``n``
    inner), which is Fortran order of the ``(rows, columns)`` array.

    Parameters
    ----------
    active : ndarray of bool
        The mask, shape ``(rows, columns)``.

    Returns
    -------
    ndarray
        Positions into ``array.ravel(order="F")`` of the active cells.

    Examples
    --------
    >>> import numpy as np
    >>> active_order(np.array([[True, False], [True, True]])).tolist()
    [0, 1, 3]
    """
    return np.flatnonzero(active.ravel(order="F"))


def _per_cell(array: Float, active: Bool) -> Float:
    return np.asarray(array, dtype=np.float64).ravel(order="F")[active_order(active)]


def render_inp(inputs: ModelInputs, *, files: dict[str, str]) -> str:
    """Render ``sfincs.inp``.

    Parameters
    ----------
    inputs : ModelInputs
        The model.
    files : dict
        Names of the files that exist, by role (a subset of :data:`FILES`).

    Returns
    -------
    str
        The ``key = value`` text.
    """
    grid = inputs.grid
    start = inputs.tref.strftime(_TIME_FORMAT)
    tstop = inputs.tref + timedelta(seconds=inputs.tstop_s)
    keys: dict[str, str | float | int] = {
        "mmax": grid.columns,
        "nmax": grid.rows,
        "dx": grid.dx_m,
        "dy": grid.dx_m,
        "x0": grid.x0_m,
        "y0": grid.y0_m,
        "rotation": 0,
        "epsg": grid.epsg,
        "tref": start,
        "tstart": start,
        "tstop": tstop.strftime(_TIME_FORMAT),
        "inputformat": "bin",
        "outputformat": "net",
        "indexfile": files["index"],
        "mskfile": files["mask"],
        "depfile": files["elevation"],
    }
    if "initial_level" in files:
        keys["rstfile"] = files["initial_level"]
    elif inputs.initial_level_m is not None:
        keys["zsini"] = float(inputs.initial_level_m)
    if "precip" in files:
        keys["precipfile"] = files["precip"]
    keys.update(
        {
            "alpha": inputs.alpha,
            "huthresh": inputs.huthresh_m,
            "dtmax": inputs.dtmax_s,
            "advection": int(inputs.advection),
            "dtout": inputs.dtout_s,
            "dtmaxout": inputs.tstop_s
            if inputs.dtmaxout_s is None
            else inputs.dtmaxout_s,
            "dthisout": inputs.dthisout_s,
        }
    )
    if "precip" in files:
        # SFINCS v2.4.1 allocates cumprcp only with rain and writes it whenever
        # storecumprcp is on (sfincs_infiltration.f90, sfincs_ncoutput.F90).
        keys["storecumprcp"] = 1
    keys["storevelmax"] = 1
    if "manning" in files:
        keys["manningfile"] = files["manning"]
    else:
        keys["manning"] = float(np.asarray(inputs.manning).reshape(-1)[0])
    if "curve_number" in files:
        keys["scsfile"] = files["curve_number"]
        keys["sfacinf"] = inputs.initial_abstraction
    if "observations" in files:
        keys["obsfile"] = files["observations"]
    if "cross_sections" in files:
        keys["crsfile"] = files["cross_sections"]
    for role, key in _BOUNDARY_KEYS.items():
        if role in files:
            keys[key] = files[role]
    keys.update(inputs.extra)
    return "".join(f"{key:<16}= {value}\n" for key, value in keys.items())


def planned_files(inputs: ModelInputs) -> dict[str, str]:
    """Return the role to file name of the files the model will have.

    Parameters
    ----------
    inputs : ModelInputs
        The model.

    Returns
    -------
    dict
        A subset of :data:`FILES`: ``sfincs.precip`` only with rain, ``sfincs.man``
        only for a Manning array, ``sfincs.scs`` only with a retention,
        ``sfincs.obs`` only with points, ``sfincs.crs`` only with cross-sections,
        ``sfincs.rst`` only for a level per cell,
        ``sfincs.bnd`` and ``sfincs.bzs`` with a water level, ``sfincs.bca`` with a
        tide, ``sfincs.src`` and ``sfincs.dis`` with a discharge.
    """
    roles = ["inp", "index", "mask", "elevation"]
    if inputs.precip is not None:
        roles.append("precip")
    if isinstance(inputs.manning, np.ndarray):
        roles.append("manning")
    if inputs.retention_in is not None:
        roles.append("curve_number")
    if inputs.observation_points:
        roles.append("observations")
    if inputs.cross_sections:
        roles.append("cross_sections")
    if isinstance(inputs.initial_level_m, np.ndarray):
        roles.append("initial_level")
    if inputs.water_level is not None:
        roles += ["water_level_points", "water_level"]
        if inputs.water_level.constituents:
            roles.append("tide")
    if inputs.discharge is not None:
        roles += ["discharge_points", "discharge"]
    return {role: FILES[role] for role in roles}


def _restart_bytes(level_m: Float, active: Bool) -> bytes:
    """Return ``sfincs.rst``, the restart file of flavour 3: water levels alone.

    Two records with Fortran's markers of their length: the flavour, and the level of
    each active cell as float32 in the order of ``sfincs.dep``.
    """
    levels = _per_cell(level_m, active).astype(np.float32).tobytes()
    flavour, whole, length = (np.int32(n).tobytes() for n in (3, 4, len(levels)))
    return whole + flavour + whole + length + levels + length


def write_model(directory: Path, inputs: ModelInputs) -> dict[str, str]:
    """Write the files of a model into a directory.

    Parameters
    ----------
    directory : Path
        An existing directory (the staging directory of a build).
    inputs : ModelInputs
        The model; it is validated first.

    Returns
    -------
    dict
        Role to file name of what was written (see :func:`planned_files`).

    Raises
    ------
    InvalidInputError, UnsupportedError
        If the inputs do not validate (see :meth:`ModelInputs.validate`).
    """
    inputs.validate()
    files = planned_files(inputs)
    order = active_order(inputs.active)
    (directory / files["index"]).write_bytes(
        np.int32(order.size).tobytes() + (order + 1).astype(np.int32).tobytes()
    )
    mask = inputs.mask()
    (directory / files["mask"]).write_bytes(mask.ravel(order="F")[order].tobytes())
    (directory / files["elevation"]).write_bytes(
        _per_cell(inputs.elevation_m, inputs.active).astype(np.float32).tobytes()
    )
    if "manning" in files:
        (directory / files["manning"]).write_bytes(
            _per_cell(np.asarray(inputs.manning), inputs.active)
            .astype(np.float32)
            .tobytes()
        )
    if inputs.retention_in is not None:
        (directory / files["curve_number"]).write_bytes(
            _per_cell(inputs.retention_in, inputs.active).astype(np.float32).tobytes()
        )
    if isinstance(inputs.initial_level_m, np.ndarray):
        (directory / files["initial_level"]).write_bytes(
            _restart_bytes(inputs.initial_level_m, inputs.active)
        )
    texts: dict[str, str] = {}
    if inputs.precip is not None:
        texts["precip"] = "".join(
            f"{t:10.1f} {i:12.5f}\n"
            for t, i in zip(
                inputs.precip.times_s, inputs.precip.intensity_mm_h, strict=True
            )
        )
    if "observations" in files:
        texts["observations"] = "".join(
            f'{x:.3f} {y:.3f} "{name}"\n' for x, y, name in inputs.observation_points
        )
    if "cross_sections" in files:
        texts["cross_sections"] = "".join(
            f'"{name}"\n{len(line)} 2\n'
            + "".join(f"{x:.3f} {y:.3f}\n" for x, y in line)
            for name, line in inputs.cross_sections
        )
    if inputs.water_level is not None:
        level = inputs.water_level
        texts["water_level_points"] = render_points(level.points)
        texts["water_level"] = render_series(level.times_s, level.level_m)
        if level.constituents:
            texts["tide"] = render_bca(level)
    if inputs.discharge is not None:
        discharge = inputs.discharge
        texts["discharge_points"] = render_points(discharge.points)
        texts["discharge"] = render_series(discharge.times_s, discharge.discharge_m3s)
    texts["inp"] = render_inp(inputs, files=files)
    for role, text in texts.items():
        (directory / files[role]).write_text(text, encoding="utf-8")
    return files


TIER_B: Final = (
    TierBSpec(
        name="precip_breakpoints",
        function="hydraulik.engines.sfincs.model.precip_breakpoints",
        definition="the depth of each step of a rain table as the intensity "
        "breakpoints of sfincs.precip: the depth times 3600 over the step in seconds, "
        "in mm/h, written at the start of the step and step_hold (at most half the "
        "step) before its end; a zero at the end of the rain, and a zero at tstop "
        "(or step_hold after the rain when it lasts to tstop)",
        convention="SFINCS interpolates the records linearly and extends the last "
        "segment, so every series ends flat; the volume of a block is kept within "
        "step_hold / 2 times the jump of intensity per change of step; seconds per "
        "hour by the units table (CMP-4.3)",
        source=_EXTRACTION,
        constants=(_STEP_HOLD, _SECONDS_PER_HOUR),
    ),
    TierBSpec(
        name="precip_series_depth",
        function="hydraulik.engines.sfincs.model.PrecipSeries.depth_mm",
        definition="the depth SFINCS integrates from the breakpoints: the trapezoids "
        "(i0 + i1) / 2 (t1 - t0) over 3600, in mm",
        convention="linear between the breakpoints, as SFINCS reads them; NumPy's "
        "pairwise sum (CMP-3.6)",
        source=_EXTRACTION,
        constants=(_SECONDS_PER_HOUR,),
    ),
    TierBSpec(
        name="precip_file_depth",
        function="hydraulik.engines.sfincs.inp.precip_depth_mm",
        definition="the depth a sfincs.precip file gives: the trapezoids of its "
        "records, time in s and intensity in mm/h, over 3600, in mm",
        convention="linear between the records; nothing past the last one, since the "
        "writer ends every series flat; summed by math.fsum, correctly rounded "
        "(CMP-3.6); seconds per hour by the units table (CMP-4.3)",
        source=_EXTRACTION,
        constants=(_SECONDS_PER_HOUR,),
    ),
    TierBSpec(
        name="run_length",
        function="hydraulik.engines.sfincs.inp.tstop_s",
        definition="the length of a SFINCS run: tstop minus tstart of sfincs.inp, in "
        "seconds",
        convention="both are yyyymmdd HHMMSS on one clock, with no time zone, so the "
        "difference has no daylight-saving shift",
        source=_INP,
    ),
)
"""The conventions of the rain SFINCS reads and of the length of its run (CMP-2.2)."""
