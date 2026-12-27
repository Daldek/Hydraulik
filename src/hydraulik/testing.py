"""Small valid files of Hydraulik's formats, for the tests of other projects (DEV-10.6).

``hydraulik-boundary/1`` is the format of Hydraulik that other projects use: Koga writes
it, Hydraulik's engine writers read it (ADR-0013). The builders here make a toy bay in
``EPSG:2180``: a sea to the north, whose water level is given along a line of three
places on the northern edge (boundary ``sea``), and a river entering from the south at
one place (boundary ``river``). A consumer's contract test reads a built file with its
own code, or hands its own file to :func:`hydraulik.boundary.netcdf.read_boundary_file`
and compares it with a built one, at the Hydraulik version it pins.

=====================  ==========================================================
Builder                Content
=====================  ==========================================================
:func:`boundary_set`   a validated :class:`~hydraulik.boundary.model.BoundarySet`
:func:`write_boundary` the same as a NetCDF file
=====================  ==========================================================

The module needs numpy, netCDF4 and pyproj (the extras ``sfincs`` and ``model``).
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Final, Literal

import numpy as np

from hydraulik import __version__
from hydraulik.boundary.model import (
    BoundarySet,
    Datum,
    Harmonics,
    Place,
    utc_seconds,
)
from hydraulik.boundary.netcdf import write_boundary_file
from hydraulik.exceptions import InvalidInputError

__all__ = [
    "TOY_CONSTITUENTS",
    "TOY_CRS",
    "TOY_DATUM",
    "TOY_EXTENT_M",
    "TOY_START",
    "boundary_set",
    "write_boundary",
]

TOY_CRS: Final = "EPSG:2180"
"""The CRS of the toy bay (PL-1992, metres)."""

TOY_DATUM: Final = Datum("EPSG:9651", "2000.0")
"""The datum of the toy bay's water level."""

TOY_START: Final = "2026-01-01T00:00:00Z"
"""The first instant of a toy time series (UTC)."""

TOY_EXTENT_M: Final = (500000.0, 600000.0, 502000.0, 601000.0)
"""West, south, east and north edge of the toy bay [m]; the sea line is the north
edge, the river enters at the middle of the south edge."""

TOY_CONSTITUENTS: Final = ("M2", "S2", "K1", "O1")
"""The constituents of the toy tide (kind ``harmonic``)."""

_SEA: Final = tuple(
    Place(f"sea_{index}", x, TOY_EXTENT_M[3], "sea")
    for index, x in enumerate((500000.0, 501000.0, 502000.0), start=1)
)
_RIVER: Final = Place("river", 501000.0, TOY_EXTENT_M[1] + 50.0, "river")
_M2_PERIOD_S: Final = 12.4206012 * 3600.0


def _provenance() -> dict[str, object]:
    return {
        "producer": {"tool": "hydraulik.testing", "version": __version__},
        "inputs": [],
    }


def boundary_set(
    kind: Literal["timeSeries", "harmonic"] = "timeSeries",
    *,
    hours: float = 24.0,
    step_min: float = 10.0,
) -> BoundarySet:
    """Build the boundary of the toy bay.

    ``timeSeries``: from :data:`TOY_START`, every ``step_min`` for ``hours``, the water
    level of the three sea places (a semidiurnal tide of 0.5 m around 0.2 m, 5 cm
    higher at each place to the east) and the discharge of the river (20 m3/s with a
    flood wave of 30 m3/s more at the middle of the period). ``harmonic``: the tide of
    the three sea places as :data:`TOY_CONSTITUENTS` with their mean levels.

    Parameters
    ----------
    kind : {"timeSeries", "harmonic"}, optional
        The kind of the boundary.
    hours : float, optional
        Length of the series [h] (``timeSeries`` only).
    step_min : float, optional
        Step of the series [min] (``timeSeries`` only).

    Returns
    -------
    BoundarySet
        A validated set in :data:`TOY_CRS`, its water level on :data:`TOY_DATUM`.

    Raises
    ------
    InvalidInputError
        If ``kind`` is neither kind, or the series would have fewer than two instants
        (reason ``out_of_range``).

    Examples
    --------
    >>> boundary = boundary_set()
    >>> boundary.kind, [p.name for p in boundary.places], boundary.times_s.size
    ('timeSeries', ['sea_1', 'sea_2', 'sea_3', 'river'], 145)
    """
    if kind == "harmonic":
        count = len(_SEA)
        boundary = BoundarySet(
            crs=TOY_CRS,
            places=_SEA,
            times_s=np.empty(0),
            series={},
            datum=TOY_DATUM,
            harmonics=Harmonics(
                TOY_CONSTITUENTS,
                np.array([[0.5, 0.15, 0.08, 0.06]] * count)
                + 0.01 * np.arange(count)[:, None],
                np.array([[30.0, 60.0, 200.0, 180.0]] * count)
                + 5.0 * np.arange(count)[:, None],
                0.2 + 0.05 * np.arange(count, dtype=np.float64),
            ),
            title="the tide of the toy bay (hydraulik.testing)",
            source=f"hydraulik.testing {__version__}",
            history=("built by hydraulik.testing.boundary_set",),
            provenance=_provenance(),
        )
        boundary.validate()
        return boundary
    if kind != "timeSeries":
        raise InvalidInputError(
            f"kind must be timeSeries or harmonic, not {kind!r}",
            details={"option": "kind", "value": kind},
            reason="not_allowed",
        )
    if not (math.isfinite(hours) and math.isfinite(step_min) and step_min > 0.0):
        steps = 0
    else:
        steps = math.floor(hours * 60.0 / step_min + 1e-9)
    if steps < 1:
        raise InvalidInputError(
            "a toy series needs at least two instants",
            details={"option": "hours", "value": hours},
            reason="out_of_range",
        )
    elapsed_s = np.arange(steps + 1, dtype=np.float64) * step_min * 60.0
    tide = 0.2 + 0.5 * np.sin(2.0 * np.pi * elapsed_s / _M2_PERIOD_S)
    level = tide[:, None] + 0.05 * np.arange(len(_SEA), dtype=np.float64)[None, :]
    middle_s = 0.5 * elapsed_s[-1]
    flow = 20.0 + 30.0 * np.exp(-(((elapsed_s - middle_s) / (4.0 * 3600.0)) ** 2))
    nan_column = np.full((elapsed_s.size, 1), np.nan)
    nan_columns = np.full((elapsed_s.size, len(_SEA)), np.nan)
    boundary = BoundarySet(
        crs=TOY_CRS,
        places=(*_SEA, _RIVER),
        times_s=utc_seconds(TOY_START) + elapsed_s,
        series={
            "water_level": np.hstack([level, nan_column]),
            "discharge": np.hstack([nan_columns, flow[:, None]]),
        },
        datum=TOY_DATUM,
        title="the sea and the river of the toy bay (hydraulik.testing)",
        source=f"hydraulik.testing {__version__}",
        history=("built by hydraulik.testing.boundary_set",),
        provenance=_provenance(),
    )
    boundary.validate()
    return boundary


def write_boundary(
    path: str | os.PathLike[str],
    kind: Literal["timeSeries", "harmonic"] = "timeSeries",
    *,
    hours: float = 24.0,
    step_min: float = 10.0,
) -> Path:
    """Write the boundary of the toy bay as a ``hydraulik-boundary/1`` file.

    Parameters
    ----------
    path : path-like
        The NetCDF file to write (replaced when it exists).
    kind : {"timeSeries", "harmonic"}, optional
        The kind of the boundary.
    hours, step_min : float, optional
        Length and step of the series, as in :func:`boundary_set`.

    Returns
    -------
    Path
        ``path``.
    """
    target = Path(path)
    write_boundary_file(target, boundary_set(kind, hours=hours, step_min=step_min))
    return target
