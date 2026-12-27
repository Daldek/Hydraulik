"""Helpers shared by the operations: blockers, extras, file records (DEV-19.10)."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import shutil
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Final

from hydraulik._install import install_command
from hydraulik.attribution import (
    ATTRIBUTION_NAME,
    Attribution,
    read_attribution_file,
)
from hydraulik.documents import notice
from hydraulik.exceptions import InvalidInputError, MissingDependencyError
from hydraulik.output import STAGING_DIR, FileRecord, Writer

__all__ = [
    "EXTRAS",
    "attribution_names",
    "blocker",
    "extra_blocker",
    "extra_found",
    "extra_version",
    "file_dicts",
    "missing_extras",
    "old_name_notices",
    "refuse_option",
    "require_extras",
    "stage_model",
    "unknown_inflow_node",
    "write_attribution",
]

EXTRAS: Final[dict[str, tuple[str, str]]] = {
    "numpy": ("numpy", "model"),
    "netCDF4": ("netcdf4", "sfincs"),
    "rasterio": ("rasterio", "model"),
    "geopandas": ("geopandas", "model"),
    "shapely": ("shapely", "model"),
    "pyproj": ("pyproj", "model"),
    "pyswmm": ("pyswmm", "swmm"),
    "hydrolog": ("hydrolog", "rainfall"),
    "hydrolib.core": ("hydrolib-core", "dflowfm"),
    "meshkernel": ("meshkernel", "dflowfm"),
    "xugrid": ("xugrid", "dflowfm"),
}
"""Import name to (distribution, extra of Hydraulik that installs it)."""


def blocker(reason: str, message: str, hint: str | None = None) -> dict[str, str]:
    """Return a blocker of a plan: why the real run would fail.

    Parameters
    ----------
    reason : str
        ``engine_missing`` or ``extra_missing``.
    message : str
        One English sentence.
    hint : str or None, optional
        What to do about it.

    Returns
    -------
    dict
        ``{"reason", "message"}`` and ``"hint"`` when there is one.

    Examples
    --------
    >>> blocker("engine_missing", "no SFINCS")
    {'reason': 'engine_missing', 'message': 'no SFINCS'}
    """
    entry = {"reason": reason, "message": message}
    if hint:
        entry["hint"] = hint
    return entry


def extra_found(module: str) -> bool:
    """Tell whether a Python package can be imported, without importing it."""
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def extra_version(module: str) -> str | None:
    """Return the installed version of a package of :data:`EXTRAS`, or ``None``."""
    distribution = EXTRAS[module][0] if module in EXTRAS else module
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def missing_extras(modules: Iterable[str]) -> list[str]:
    """Return those of ``modules`` that cannot be imported, in the order given."""
    return [name for name in modules if not extra_found(name)]


def extra_blocker(module: str) -> dict[str, str]:
    """Return the blocker for a package that an extra of Hydraulik would install."""
    extra = EXTRAS[module][1]
    return blocker(
        "extra_missing",
        f"{module} is not installed (extra [{extra}] of Hydraulik)",
        f"Install it: {install_command(extra)}",
    )


def require_extras(*modules: str) -> None:
    """Raise ``missing_dependency`` naming every missing package of ``modules``.

    Raises
    ------
    MissingDependencyError
        If any package cannot be imported; ``details.extras`` lists the extras and the
        hint gives one command that installs them.
    """
    missing = missing_extras(modules)
    if not missing:
        return
    extras = sorted({EXTRAS[name][1] for name in missing})
    raise MissingDependencyError(
        f"not installed: {', '.join(missing)}",
        details={"modules": missing, "extras": extras},
        hint=f"Install them: {install_command(*extras)}",
        reason="extra_missing",
    )


def file_dicts(records: Iterable[FileRecord]) -> list[dict[str, object]]:
    """Return the ``files[]`` entries of the written files (DEV-19.19)."""
    return [record.to_dict() for record in records]


def old_name_notices(
    directory: Path, renamed: Mapping[str, str], written: Iterable[str]
) -> list[dict[str, str]]:
    """Return an ``info`` notice for each file of the directory left under an old name.

    The writer never deletes anything (Nogat DEV §19), so a file that an earlier
    version wrote under its old name stays beside the one written under the new name;
    the notice keeps a script that still reads the old name from taking it unknowingly.

    Parameters
    ----------
    directory : Path
        The output directory, after the commit.
    renamed : mapping of str to str
        Old name to new name of the files the command writes.
    written : iterable of str
        The names this run wrote.

    Returns
    -------
    list of dict
        One ``old_file_name`` notice per old file beside its newly written successor.
    """
    names = set(written)
    return [
        notice(
            "info",
            "old_file_name",
            f"{old} in {directory} was left as it was: it is the name before 0.2.0 "
            f"of {new}, which this run wrote",
            f"zostawiono plik {old} w {directory}: to nazwa pliku {new} sprzed wersji "
            "0.2.0, a ten przebieg zapisał nową",
        )
        for old, new in renamed.items()
        if new in names and (directory / old).is_file()
    ]


def refuse_option(
    option: str, why: str, reason: str, hint: str | None = None
) -> InvalidInputError:
    """Return the ``validation_error`` of a combination of options that cannot work.

    Parameters
    ----------
    option : str
        Name of the option the error is about, in snake_case.
    why : str
        One English clause after the flag.
    reason : str
        ``details.reason``: ``missing_option``, ``exclusive_options``,
        ``option_not_applicable`` or a finer one.
    hint : str or None, optional
        What to do about it.

    Returns
    -------
    InvalidInputError
        To be raised by the caller.

    Examples
    --------
    >>> str(refuse_option("crs", "goes with --bbox", "option_not_applicable"))
    '--crs: goes with --bbox'
    """
    return InvalidInputError(
        f"--{option.replace('_', '-')}: {why}",
        details={"option": option},
        hint=hint,
        reason=reason,
    )


def unknown_inflow_node(
    node: str, allowed: Sequence[str], *, junctions_only: bool
) -> InvalidInputError:
    """Return the ``validation_error`` of an inflow at a node the source does not have.

    Parameters
    ----------
    node : str
        The name that ``--inflow-node`` gave.
    allowed : sequence of str
        The names the source has (the first 50 go into ``details.allowed``).
    junctions_only : bool
        True for a network table, whose outfall takes no inflow; False for the user's
        SWMM input, where any node does.

    Returns
    -------
    InvalidInputError
        Reason ``unknown_node``, to be raised by the caller.

    Examples
    --------
    >>> str(unknown_inflow_node("X", ["J1"], junctions_only=False))
    "the SWMM input has no node 'X'"
    """
    return InvalidInputError(
        f"the network table has no junction {node!r}"
        if junctions_only
        else f"the SWMM input has no node {node!r}",
        details={
            "option": "inflow_node",
            "value": node,
            "allowed": list(allowed)[:50],
        },
        hint=(
            "Name a junction of the table; the outfall takes no inflow."
            if junctions_only
            else "Name a node of the SWMM input."
        ),
        reason="unknown_node",
    )


def refuse_output_in_model(model: Path, output_dir: str | os.PathLike[str]) -> None:
    """Refuse an output directory below the model directory, before any effect.

    The run is staged inside the output directory and starts with a copy of the model
    directory, so the copy would copy itself until the path is too long. The model
    directory itself is allowed: :func:`stage_model` leaves its staging out.

    Parameters
    ----------
    model : Path
        The model directory.
    output_dir : path-like
        The output directory, which may not exist yet.

    Raises
    ------
    InvalidInputError
        If the output directory lies in a directory that would be copied, a link to
        one too (reason ``output_inside_model``).
    """
    target = Path(output_dir).resolve()
    source = model.resolve()
    if target == source:
        return
    copied = [entry.resolve() for entry in source.iterdir() if entry.is_dir()]
    if any(target.is_relative_to(folder) for folder in (source, *copied)):
        raise refuse_option(
            "output_dir",
            f"{target} lies inside the model directory {source}, which the run copies",
            "output_inside_model",
            "Give the model directory itself or a directory beside it, for example "
            f"{source.with_name(source.name + '-run')}.",
        )


def stage_model(model: Path, staging: Path, outputs: Iterable[str]) -> None:
    """Copy the files of a model directory into the directory an engine will run in.

    The run happens in staging so that nothing reaches the output directory before it
    has succeeded. Files of a previous run (``outputs``) and hidden entries, among them
    the staging directory of the writer, are left out.

    Parameters
    ----------
    model : Path
        The model directory (it may be the output directory itself).
    staging : Path
        An existing directory.
    outputs : iterable of str
        Names of the files the run will write.
    """
    skip = set(outputs)
    for entry in model.iterdir():
        if (
            entry.name.startswith(".")
            or entry.name in skip
            or entry.name == STAGING_DIR
        ):
            continue
        target = staging / entry.name
        if entry.is_dir():
            shutil.copytree(entry, target)
        else:
            shutil.copy2(entry, target)


def attribution_names(
    attribution: Attribution, output_dir: str | os.PathLike[str]
) -> tuple[str, ...]:
    """Return the attribution file to plan in an output directory, if it needs one.

    A later write merges into the file that is there (Nogat DEV-20.5), so the file is
    planned only when the merge changes its text: the lines add something to it, or
    it still holds lines that ECO-065 retired, which the merge drops. Plan it with
    ``merged=(ATTRIBUTION_NAME,)`` so that an existing one is replaced without
    ``--force``.

    Parameters
    ----------
    attribution : Attribution
        What the outputs must carry.
    output_dir : path-like
        Where the outputs go.

    Returns
    -------
    tuple of str
        ``(ATTRIBUTION_NAME,)`` or nothing.
    """
    path = Path(output_dir) / ATTRIBUTION_NAME
    text = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
    there = Attribution.from_lines(text.splitlines())
    if not attribution or Attribution.of(there, attribution).to_file() == text:
        return ()
    return (ATTRIBUTION_NAME,)


def write_attribution(writer: Writer, attribution: Attribution) -> None:
    """Write the attribution file into staging when the plan has it.

    The lines are merged with those of the file already in the output directory,
    each once and in the order of Nogat DEV-20.4 and DEV-20.7.

    Parameters
    ----------
    writer : Writer
        The writer of the command, inside its ``with`` block.
    attribution : Attribution
        What the outputs must carry.
    """
    if ATTRIBUTION_NAME in {target.name for target in writer.plan.targets}:
        there = read_attribution_file(writer.plan.directory, as_written=True)
        writer.staged_path(ATTRIBUTION_NAME).write_text(
            Attribution.of(there, attribution).to_file(), encoding="utf-8"
        )
