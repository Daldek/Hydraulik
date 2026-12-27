"""Reading ``sfincs.inp`` of a model directory (ADR-0004).

The file is ``key = value`` text. Only what Hydraulik needs is interpreted: which
files the run will produce and the grid and the times that a result is checked
against. The writer is :func:`hydraulik.engines.sfincs.model.render_inp`.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Final

from hydraulik._formula_constants import CONSTANTS
from hydraulik.exceptions import InputDataError, NotFoundError

__all__ = [
    "FILES",
    "INP_NAME",
    "LOG_NAME",
    "MAP_NAME",
    "STATIONS_NAME",
    "model_start_time",
    "patch_inp",
    "planned_outputs",
    "precip_depth_mm",
    "read_inp",
    "tstop_s",
]

INP_NAME: Final = "sfincs.inp"
MAP_NAME: Final = "sfincs_map.nc"
STATIONS_NAME: Final = "sfincs_his.nc"
LOG_NAME: Final = "sfincs.log"

FILES: Final = {
    "inp": INP_NAME,
    "index": "sfincs.ind",
    "mask": "sfincs.msk",
    "elevation": "sfincs.dep",
    "manning": "sfincs.man",
    "curve_number": "sfincs.scs",
    "initial_level": "sfincs.rst",
    "precip": "sfincs.precip",
    "observations": "sfincs.obs",
    "cross_sections": "sfincs.crs",
    "water_level_points": "sfincs.bnd",
    "water_level": "sfincs.bzs",
    "tide": "sfincs.bca",
    "discharge_points": "sfincs.src",
    "discharge": "sfincs.dis",
}
"""File names of a model directory by role (the model writer and ``model build``)."""

_TIME_FORMAT: Final = "%Y%m%d %H%M%S"


def read_inp(path: str | Path) -> dict[str, str]:
    r"""Return the ``key = value`` pairs of a ``sfincs.inp``.

    Parameters
    ----------
    path : str or Path
        The file, or the model directory that holds ``sfincs.inp``.

    Returns
    -------
    dict
        Lower-case key to the value text, both stripped. Lines without ``=`` are
        skipped.

    Raises
    ------
    NotFoundError
        If there is no ``sfincs.inp``.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     _ = (pathlib.Path(tmp) / "sfincs.inp").write_text("MMAX = 10\ndx=5.0\n")
    ...     read_inp(tmp)
    {'mmax': '10', 'dx': '5.0'}
    """
    source = Path(path)
    if source.is_dir():
        source = source / INP_NAME
    if not source.is_file():
        raise NotFoundError(
            f"{INP_NAME} not found: {source}",
            details={"path": str(source)},
            hint="Name a model directory written by `hydraulik model build`.",
            reason="model_missing",
        )
    values: dict[str, str] = {}
    for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip():
            values[key.strip().lower()] = value.strip()
    return values


def patch_inp(path: str | Path, updates: dict[str, str | float | int]) -> None:
    r"""Set keys of a ``sfincs.inp`` in place; keys that are absent are added.

    The coupler uses it on the copy of the model in staging, for example to keep
    ``dtmax`` below the exchange interval; the model of the user is never touched.

    Parameters
    ----------
    path : str or Path
        The file, or the directory that holds ``sfincs.inp``.
    updates : dict
        Key to its new value; keys are compared in lower case.

    Raises
    ------
    NotFoundError
        If there is no ``sfincs.inp``.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     _ = (pathlib.Path(tmp) / "sfincs.inp").write_text("dtmax = 60\ndx = 5\n")
    ...     patch_inp(tmp, {"DTMAX": 1, "huthresh": 0.05})
    ...     read_inp(tmp)
    {'dtmax': '1', 'dx': '5', 'huthresh': '0.05'}
    """
    read_inp(path)  # the same error for a missing file
    source = Path(path)
    if source.is_dir():
        source = source / INP_NAME
    remaining = {key.lower(): value for key, value in updates.items()}
    lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
    for number, line in enumerate(lines):
        key, separator, _ = line.partition("=")
        if separator and key.strip().lower() in remaining:
            name = key.strip().lower()
            lines[number] = f"{key.strip():<16}= {remaining.pop(name)}"
    lines += [f"{key:<16}= {value}" for key, value in remaining.items()]
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")


def tstop_s(inp: dict[str, str]) -> float:
    """Return the length of the run [s] from ``tstart`` and ``tstop``.

    Parameters
    ----------
    inp : dict
        The result of :func:`read_inp`.

    Returns
    -------
    float
        ``tstop - tstart`` in seconds.

    Raises
    ------
    InputDataError
        If a time is missing or is not ``YYYYMMDD HHMMSS``.

    Examples
    --------
    >>> tstop_s({"tstart": "20000101 000000", "tstop": "20000101 020000"})
    7200.0
    """
    try:
        start = datetime.strptime(inp["tstart"], _TIME_FORMAT)
        stop = datetime.strptime(inp["tstop"], _TIME_FORMAT)
    except (KeyError, ValueError) as exc:
        raise InputDataError(
            "sfincs.inp has no valid tstart and tstop",
            details={"keys": ["tstart", "tstop"]},
            hint="Times are written as YYYYMMDD HHMMSS.",
            reason="invalid_inp",
        ) from exc
    return (stop - start).total_seconds()


def planned_outputs(inp: dict[str, str]) -> tuple[str, ...]:
    """Return the files a run of this model writes, known before it starts.

    Parameters
    ----------
    inp : dict
        The result of :func:`read_inp`.

    Returns
    -------
    tuple of str
        ``sfincs_map.nc`` and ``sfincs.log`` always, ``sfincs_his.nc`` when the model
        has observation points or cross-sections.

    Examples
    --------
    >>> planned_outputs({"obsfile": "sfincs.obs"})
    ('sfincs_map.nc', 'sfincs_his.nc', 'sfincs.log')
    """
    names = [MAP_NAME]
    if "obsfile" in inp or "crsfile" in inp:
        names.append(STATIONS_NAME)
    names.append(LOG_NAME)
    return tuple(names)


def model_start_time(inp: dict[str, str]) -> datetime:
    """Return the start of the simulation, ``tstart`` or, without it, ``tref``.

    Parameters
    ----------
    inp : dict
        The result of :func:`read_inp`.

    Returns
    -------
    datetime
        The start as SFINCS reads it, without a time zone (UTC in a model of
        ``model build``).

    Raises
    ------
    InputDataError
        If neither is a time of SFINCS (reason ``invalid_inp``).

    Examples
    --------
    >>> model_start_time({"tref": "20260101 000000", "tstart": "20260101 063000"})
    datetime.datetime(2026, 1, 1, 6, 30)
    """
    text = inp.get("tstart", inp.get("tref", ""))
    try:
        return datetime.strptime(text, _TIME_FORMAT)
    except ValueError as exc:
        raise InputDataError(
            f"{INP_NAME}: {text!r} is not a time YYYYMMDD HHMMSS",
            details={"option": "tstart", "value": text},
            reason="invalid_inp",
        ) from exc


def precip_depth_mm(path: str | Path) -> float:
    r"""Return the depth of rain [mm] that a ``sfincs.precip`` file gives.

    SFINCS interpolates the records linearly, so the depth is the area of the
    trapezoids, correctly summed; the writer ends every series flat, so nothing is
    extrapolated (Tier B ``precip_file_depth`` of
    :mod:`hydraulik.engines.sfincs.model`).

    Parameters
    ----------
    path : str or Path
        The file: ``time [s]`` and ``intensity [mm/h]`` per line.

    Returns
    -------
    float
        The depth [mm].

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If a line is not two numbers.

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "sfincs.precip"
    ...     _ = p.write_text("0 60\n3600 60\n")
    ...     precip_depth_mm(p)
    60.0
    """
    source = Path(path)
    if not source.is_file():
        raise NotFoundError(
            f"precipitation file not found: {source}",
            details={"path": str(source)},
            reason="path_missing",
        )
    records: list[tuple[float, float]] = []
    for line in source.read_text(encoding="utf-8", errors="replace").splitlines():
        words = line.split()
        if not words:
            continue
        try:
            records.append((float(words[0]), float(words[1])))
        except (IndexError, ValueError) as exc:
            raise InputDataError(
                f"{source.name}: cannot read the line {line!r}",
                details={"path": str(source)},
                hint="Each line is the time [s] and the intensity [mm/h].",
                reason="invalid_precip",
            ) from exc
    per_hour = CONSTANTS["precip_file_depth"]["seconds_per_hour"]
    return math.fsum(
        0.5 * (a[1] + b[1]) * (b[0] - a[0]) / per_hour
        for a, b in zip(records, records[1:], strict=False)
    )
