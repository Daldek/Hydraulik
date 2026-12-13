"""The versions of the formulas a computation used (Nogat CMP-2.8).

Every Tier A formula with a spec records its name and ``formula_version`` when it
returns a checked result (:func:`hydraulik._formulas.checked_outputs`); a
:func:`recording` block collects what ran inside it, so a result can carry the version
of each formula it depends on. :func:`hydraulik.catalog.dispatch.run_command` records
around every operation and the envelope carries the record in ``formula_versions``,
beside the command's ``computation_version``; a GeoTIFF that Hydraulik writes carries
the record of the operation that writes it, what ran before (:func:`current`), in its
tag ``formula_versions`` (:func:`hydraulik.terrain.grid.write_grid_raster`). The
coupled run of ``model couple`` records in its own process and hands its record over
in ``coupling.json``.

The module is a leaf without NumPy, so the catalog imports it.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

__all__ = ["as_tag", "current", "record", "recording"]

_RECORDS: ContextVar[tuple[dict[str, int], ...]] = ContextVar(
    "hydraulik_formula_versions", default=()
)


@contextmanager
def recording() -> Iterator[dict[str, int]]:
    """Collect the formulas that return a result inside the block.

    Blocks nest: a formula is recorded in every block around it. The record is kept
    in a context variable, so threads and tasks do not see each other's.

    Yields
    ------
    dict of str to int
        Spec name to ``formula_version``, filled while the block runs.

    Examples
    --------
    >>> with recording() as used:
    ...     record("relaxation", 1)
    >>> used
    {'relaxation': 1}
    """
    found: dict[str, int] = {}
    token = _RECORDS.set((*_RECORDS.get(), found))
    try:
        yield found
    finally:
        _RECORDS.reset(token)


def record(name: str, version: int) -> None:
    """Record that the formula ``name`` of ``version`` gave a result.

    Parameters
    ----------
    name : str
        Name of the formula's spec.
    version : int
        Its ``formula_version``.
    """
    for found in _RECORDS.get():
        found[name] = version


def as_tag(versions: Mapping[str, int]) -> str:
    """Return a record as the text of the GeoTIFF tag ``formula_versions``.

    Parameters
    ----------
    versions : Mapping of str to int
        Spec name to ``formula_version``.

    Returns
    -------
    str
        Compact JSON with the names sorted, as the envelope lists them.

    Examples
    --------
    >>> as_tag({"scs_retention": 1, "exchange_law": 2})
    '{"exchange_law":2,"scs_retention":1}'
    """
    return json.dumps(dict(sorted(versions.items())), separators=(",", ":"))


def current() -> dict[str, int]:
    """Return what the recording blocks around the caller hold so far.

    Returns
    -------
    dict of str to int
        Spec name to ``formula_version``; empty outside every block.

    Examples
    --------
    >>> with recording():
    ...     record("relaxation", 1)
    ...     current()
    {'relaxation': 1}
    """
    merged: dict[str, int] = {}
    for found in _RECORDS.get():
        merged.update(found)
    return merged
