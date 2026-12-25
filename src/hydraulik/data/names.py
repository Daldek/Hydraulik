"""The names of the ecosystem's data model (Nogat DAT §10), for the readers of files.

A producer's file is read by its present field names and by the ones they replace, for
good, since a stored file is not rewritten (DAT-1.1, DAT-1.2). The names and the systems
of heights come from the copy of Nogat's ``vocabulary.json`` in ``_data/nogat``, so no
reader keeps a list of its own.
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Mapping
from importlib import resources
from typing import Any

from hydraulik.exceptions import InputDataError

__all__ = ["decimal_year", "height_system", "present_name", "read_field"]


@functools.cache
def _vocabulary() -> Mapping[str, Any]:
    text = (
        resources.files("hydraulik")
        .joinpath("_data", "nogat", "vocabulary.json")
        .read_text(encoding="utf-8")
    )
    document: Mapping[str, Any] = json.loads(text)
    return document


@functools.cache
def _old_names(project: str) -> Mapping[str, tuple[str, ...]]:
    """Return the names each present field of a project's documents replaces."""
    names = {f["name"]: tuple(f["old"]) for f in _vocabulary()["data_fields"]}
    for entry in _vocabulary()["renamed_fields"]:
        if entry["project"] == project:
            for old, new in entry["fields"].items():
                names[new] = (*names.get(new, ()), old)
    return names


def present_name(
    names: Mapping[str, Any] | list[str], name: str, project: str
) -> str | None:
    """Return the name under which a document has a field: the present or an old one.

    Parameters
    ----------
    names : Mapping or list of str
        The document, or the header of a table.
    name : str
        The present name (``discharge_m3_per_s``).
    project : str
        The project that writes the document, by its name in Nogat's registry.

    Returns
    -------
    str or None
        The name; the present one where both stand, ``None`` when there is neither.

    Examples
    --------
    >>> present_name(["time_min", "discharge_m3s"], "discharge_m3_per_s", "Hydrolog")
    'discharge_m3s'
    """
    candidates = (name, *_old_names(project).get(name, ()))
    return next((item for item in candidates if item in names), None)


def read_field(document: Mapping[str, Any], name: str, project: str) -> Any:
    """Return the value of a field by its present name, or by an old one.

    Parameters
    ----------
    document : Mapping
        The document, or one object of it.
    name : str
        The present name (``vertical_crs``).
    project : str
        The project that writes the document.

    Returns
    -------
    object
        The value; ``None`` when the document has the field under no name. A ``null``
        under one name does not hide the value under another.

    Raises
    ------
    InputDataError
        If two of the names hold different values (``names_disagree``). Two names of one
        system of heights are the same value.

    Examples
    --------
    >>> read_field({"datum": "PL-EVRF2007-NH"}, "vertical_crs", "Oceanolog")
    'PL-EVRF2007-NH'
    """
    names = (name, *_old_names(project).get(name, ()))
    given = [item for item in names if document.get(item) is not None]
    if not given:
        return None
    value = document[given[0]]
    for other in given[1:]:
        if _meaning(name, document[other]) != _meaning(name, value):
            raise InputDataError(
                f"the fields {given[0]} and {other} are one field and hold different "
                "values",
                details={"field": given[0], "former": other},
                hint=f"Keep {given[0]} alone.",
                reason="names_disagree",
            )
    return value


def _meaning(name: str, value: Any) -> Any:
    """Return a value in the form in which two names of its field are compared."""
    if name.endswith("vertical_crs") and isinstance(value, str):
        return height_system(value)
    return decimal_year(value) if name == "vertical_epoch" else value


def decimal_year(epoch: Any) -> Any:
    """Return an epoch as Nogat DAT-5.2 writes it: a decimal year as a number.

    Parameters
    ----------
    epoch : object
        ``2000.0`` as a number or, as older files have it, as a text; or a span of
        years, ``1986-2005``.

    Returns
    -------
    object
        The number, or the epoch as it was given where it is no single year.

    Examples
    --------
    >>> decimal_year("2000.0"), decimal_year("1986-2005")
    (2000.0, '1986-2005')
    """
    if isinstance(epoch, str) and re.fullmatch(r"\d{4}(\.\d+)?", epoch.strip()):
        return float(epoch)
    return epoch


@functools.cache
def _systems() -> Mapping[str, str]:
    return {
        name: item["key"]
        for item in _vocabulary()["height_systems"]
        for name in (item["key"], *item["old"])
    }


def height_system(name: str) -> str:
    """Return the key of a system of heights from its key or an old name (DAT-5.2).

    Parameters
    ----------
    name : str
        ``EPSG:9651``, or a name it replaces.

    Returns
    -------
    str
        The key; a name the table of DAT-5.2 does not hold, as it was given.

    Examples
    --------
    >>> height_system("PL-EVRF2007-NH"), height_system("EPSG:9651")
    ('EPSG:9651', 'EPSG:9651')
    """
    return _systems().get(name.strip(), name.strip())
