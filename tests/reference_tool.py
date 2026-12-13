"""Hydraulik's catalog as the tool of Szkarpawa's reference corpus (Nogat CMP-2.9).

``szkarpawa.testing.corpus`` (ECO-107) records and checks the cases of a tool through
four of its members: ``name``, ``commands()``, ``get_command()`` and ``run_command()``.
:data:`TOOL` gives it Hydraulik's catalog: :meth:`HydraulikTool.run_command` runs a
command as ``hydraulik <command> --json`` does and returns the envelope it prints, or,
when the command fails, the error document it writes on stderr. Every exception
becomes its error document there, as on the command line, so Szkarpawa never meets an
exception of Hydraulik and never writes an error document of its own.

The canonical form
------------------
Szkarpawa keeps ``result`` whole and leaves out the version, the notices' texts and the
error's message. Hydraulik's documents hold more than a computation in ``result``, and
CMP-2.9 leaves the lines of DEV §20 out, so the envelope that ``run_command`` returns
has already lost:

* ``attribution`` and ``terms_notice``, wherever they are in ``result`` (a run's
  ``results`` too), and so ``sources[].attribution`` of ``terrain download``;
* the ``ATTRIBUTION.txt`` entry of every ``files`` list (a product's paths too) and the
  ``ATTRIBUTION.txt`` target of a plan;
* the texts of a plan (``hydraulik-plan/1``) meant for a person: its ``steps`` and the
  ``message`` and ``hint`` of each blocker, whose ``reason`` stays (as Szkarpawa leaves
  the texts of the notices out; a hint also names the directory of the installed
  package);
* ``elapsed_s``, the wall time of ``model run`` and ``model couple``, which measures the
  machine, not the computation.

A written file of a form that carries the lines (DEV-20.5) is identified by
``content_sha256``, the SHA-256 of its content without them, instead of its ``sha256``
and ``size_bytes``: every CSV table (without its trailing columns ``attribution`` and
``terms_notice``), every GeoTIFF (its profile, its tags but those two, and the digest
and tags of each band) and every NetCDF file of ``hydraulik-boundary/1`` (its
dimensions, its variables with their attributes and data, and its global attributes
but those two). A file gains or loses lines without a change of its digest. A SWMM
report (``.rpt``) is identified the same way by its text without the three lines of
SWMM's own clock (:data:`SWMM_CLOCK`), which no fixed clock of Python reaches.

Recorded conditions
-------------------
:meth:`HydraulikTool.recorded_conditions` holds every case to the conditions it was
recorded under, whatever the machine:

* no ``HYDRAULIK_*`` or ``NOGAT_*`` variable, and an empty settings file;
* the fake programs of the tests as the engines, written into a directory of the run
  that results name ``$FAKES``: SFINCS is :data:`tests.synthetic.FAKE_SFINCS` as
  ``$FAKES/sfincs.exe`` (``HYDRAULIK_SFINCS_EXE``), which copies the map that
  ``FAKE_SFINCS_MAP`` names, and Kartograf is :mod:`tests.fake_kartograf_program` as
  ``$FAKES/kartograf.exe`` (``HYDRAULIK_KARTOGRAF_EXE``), which plays the scenario of
  ``FAKE_KARTOGRAF``;
* ``obserwator.fetch_pmaxtp`` answers with the PMAXTP answer recorded in
  ``tests/fixtures/rain/pmaxtp_fetch.json`` (:func:`recorded_fetch`);
* the clock of ``date_created`` in boundary files says :data:`CLOCK`, and the version
  of Hydraulik that boundary files and documents name is :data:`VERSION`.

A case adds conditions of its own under the key :data:`CONDITIONS` of its options,
which no option of the catalog can be called; the key is taken out before the command
runs::

    "$conditions": {
      "environment": {"FAKE_SFINCS_MAP": "$CASE/maps/sfincs_map.nc",
                      "FAKE_KARTOGRAF": {"plain": false},
                      "HYDRAULIK_SFINCS_EXE": null},
      "missing_packages": ["pyswmm"]
    }

``environment`` sets each variable for the case (``$CASE`` is its working directory,
``$FAKES`` the directory of the fake programs; an object is written as JSON) or, for
``null``, removes it. ``missing_packages`` names Python packages that Hydraulik then
finds missing, as without the extra that installs them.
"""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import shlex
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, tzinfo
from pathlib import Path
from typing import Any, Final

import pytest

from hydraulik.attribution import ATTRIBUTION_NAME, CSV_COLUMNS
from hydraulik.catalog.commands import COMMANDS
from hydraulik.catalog.dispatch import find_command, run_command
from hydraulik.catalog.envelope import build_envelope
from hydraulik.catalog.spec import CommandSpec
from hydraulik.cli.parser import build_parser, options_from
from hydraulik.exceptions import error_document

from .synthetic import FAKE_SFINCS

__all__ = [
    "CLOCK",
    "CONDITIONS",
    "FAKES",
    "TOOL",
    "VERSION",
    "CorpusCommand",
    "HydraulikTool",
    "Outcome",
    "content_digest",
    "internal_errors",
    "recorded_fetch",
    "without_lines",
]

CONDITIONS: Final = "$conditions"
"""The key of a case's options that holds the conditions of that case."""
FAKES: Final = "$FAKES"
"""How results write the directory of the fake programs."""
CLOCK: Final = datetime(2026, 12, 13, tzinfo=UTC)
"""The instant that ``date_created`` of a boundary file says in the corpus."""
VERSION: Final = "0.2.0"
"""The version of Hydraulik that boundary files and documents name in the corpus."""
VERSIONED_MODULES: Final = ("hydraulik.boundary.adapters", "hydraulik.boundary.netcdf")
"""The modules that write the version of Hydraulik into a result or a file."""
PMAXTP_ANSWER: Final = Path(__file__).parent / "fixtures" / "rain" / "pmaxtp_fetch.json"
"""The answer of IMGW-PIB for (52.23, 21.01, POT), as ``obserwator pmaxtp fetch``."""
KARTOGRAF_PROGRAM: Final = Path(__file__).with_name("fake_kartograf_program.py")
"""The fake Kartograf, started as ``$FAKES/kartograf.exe``."""
LINE_FIELDS: Final = frozenset(CSV_COLUMNS)
"""The fields, columns and tags that hold the lines of DEV §20."""
DROPPED: Final = frozenset({*CSV_COLUMNS, "elapsed_s"})
"""The keys left out of every document of ``result``, at any depth."""
PLAN_SCHEMA: Final = "hydraulik-plan/1"
BOUNDARY_SCHEMA_ATTRIBUTE: Final = "hydraulik_schema"
SWMM_CLOCK: Final = ("Analysis begun on:", "Analysis ended on:", "Total elapsed time:")
"""The lines of a SWMM report that hold the clock of the run, not its results."""


@dataclass(frozen=True)
class CorpusCommand:
    """A command of the catalog as the corpus sees it.

    Attributes
    ----------
    spec : CommandSpec
        Its declaration.
    """

    spec: CommandSpec

    @property
    def name(self) -> str:
        """str: the catalog name."""
        return self.spec.name

    @property
    def network(self) -> bool:
        """bool: whether the command uses the network (left out by default)."""
        return self.spec.effects.network

    @property
    def computation_version(self) -> int:
        """int: the version the corpus guards."""
        return self.spec.computation_version

    @property
    def examples(self) -> tuple[dict[str, Any], ...]:
        """tuple of dict: the options of each catalog example, a new command's cases."""
        parser = build_parser()
        return tuple(
            options_from(parser.parse_args(shlex.split(example.call)[1:]), self.spec)
            for example in self.spec.examples
        )


@dataclass(frozen=True)
class Outcome:
    """What ``run_command`` returns: the envelope or the error document, canonical.

    Attributes
    ----------
    document : dict
        The ``hydraulik-result/1`` envelope or ``hydraulik-error/1`` document, in the
        canonical form of Hydraulik (see the module).
    """

    document: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Return the document, as Szkarpawa reads it."""
        return self.document


class _Clock(datetime):
    """``datetime`` whose ``now`` is :data:`CLOCK`."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> _Clock:
        return cls.fromtimestamp(CLOCK.timestamp(), tz)


def recorded_fetch() -> Callable[..., Any]:
    """Return a stand-in of ``obserwator.fetch_pmaxtp`` that answers from a recording.

    Every point and method get the quantiles of :data:`PMAXTP_ANSWER` with their own
    coordinates and method, as Obserwator returns them (``PMaXTPResult``).
    """
    from obserwator import PMaXTPData, PMaXTPResult

    recorded = json.loads(PMAXTP_ANSWER.read_text(encoding="utf-8"))["result"]

    def fetch_pmaxtp(
        latitude: float, longitude: float, *, method: str = "POT", **_: Any
    ) -> Any:
        return PMaXTPResult(
            method=method,
            latitude=latitude,
            longitude=longitude,
            data=PMaXTPData(**recorded["data"]),
        )

    return fetch_pmaxtp


def _program(path: Path, body: str) -> None:
    """Write an executable Python program run by the interpreter of the tests."""
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)


def _digest(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _csv_digest(path: Path) -> str:
    """SHA-256 of a CSV table without its trailing columns of DEV §20."""
    data = path.read_bytes()
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    if rows and tuple(rows[0][-len(CSV_COLUMNS) :]) == CSV_COLUMNS:
        text = io.StringIO()
        writer = csv.writer(text, lineterminator="\n")
        writer.writerows(row[: -len(CSV_COLUMNS)] for row in rows)
        data = text.getvalue().encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _geotiff_digest(path: Path) -> str | None:
    """SHA-256 of a GeoTIFF without the tags of DEV §20; ``None`` for another file."""
    import rasterio
    from rasterio.errors import RasterioIOError

    try:
        raster = rasterio.open(path)
    except RasterioIOError:
        return None
    with raster:
        if raster.driver != "GTiff":
            return None
        profile = dict(raster.profile)
        profile["crs"] = None if raster.crs is None else raster.crs.to_string()
        profile["transform"] = list(raster.transform)[:6]
        return _digest(
            {
                "profile": profile,
                "tags": {
                    key: value
                    for key, value in raster.tags().items()
                    if key not in LINE_FIELDS
                },
                "bands": [
                    {
                        "tags": raster.tags(index),
                        "description": raster.descriptions[index - 1],
                        "sha256": hashlib.sha256(
                            raster.read(index).tobytes()
                        ).hexdigest(),
                    }
                    for index in raster.indexes
                ],
            }
        )


def _netcdf_digest(path: Path) -> str | None:
    """SHA-256 of a boundary file without the attributes of DEV §20; else ``None``."""
    import netCDF4
    import numpy as np

    with netCDF4.Dataset(path) as dataset:
        if BOUNDARY_SCHEMA_ATTRIBUTE not in dataset.ncattrs():
            return None
        variables: dict[str, Any] = {}
        for name, variable in dataset.variables.items():
            variable.set_auto_maskandscale(False)
            values = variable[...]
            data = (
                json.dumps(np.asarray(values, dtype=object).tolist()).encode("utf-8")
                if variable.dtype is str
                else np.ascontiguousarray(values).tobytes()
            )
            variables[name] = {
                "dtype": str(variable.dtype),
                "dimensions": list(variable.dimensions),
                "attributes": {
                    key: repr(variable.getncattr(key)) for key in variable.ncattrs()
                },
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        return _digest(
            {
                "attributes": {
                    key: repr(dataset.getncattr(key))
                    for key in dataset.ncattrs()
                    if key not in LINE_FIELDS
                },
                "dimensions": {
                    name: len(dimension)
                    for name, dimension in dataset.dimensions.items()
                },
                "variables": variables,
            }
        )


def _report_digest(path: Path) -> str:
    """SHA-256 of a SWMM report without the lines of SWMM's own clock."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    kept = [line for line in lines if not line.strip().startswith(SWMM_CLOCK)]
    return hashlib.sha256("\n".join(kept).encode("utf-8")).hexdigest()


def content_digest(path: Path) -> str | None:
    """Return the SHA-256 of a written file without the lines of DEV §20 or a clock.

    Parameters
    ----------
    path : Path
        A file that a command wrote.

    Returns
    -------
    str or None
        The digest of a CSV table, a GeoTIFF, a boundary file or a SWMM report (see
        the module); ``None`` for any other file, which keeps its ``sha256`` and
        ``size_bytes``.
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _csv_digest(path)
    if suffix in (".tif", ".tiff"):
        return _geotiff_digest(path)
    if suffix == ".nc":
        return _netcdf_digest(path)
    if suffix == ".rpt":
        return _report_digest(path)
    return None


def _is_attribution_file(path: object) -> bool:
    return isinstance(path, str) and Path(path).name == ATTRIBUTION_NAME


def _file_entry(entry: Any) -> Any:
    """Return a file entry with ``content_sha256`` for a file that can hold lines."""
    if not (isinstance(entry, dict) and "sha256" in entry):
        return entry
    path = Path(entry["path"])
    digest = content_digest(path) if path.is_file() else None
    if digest is None:
        return entry
    form: dict[str, Any] = {}
    for key, value in entry.items():
        if key == "sha256":
            form["content_sha256"] = digest
        elif key != "size_bytes":
            form[key] = value
    return form


def _files(entries: list[Any]) -> list[Any]:
    """Return a ``files`` list without ``ATTRIBUTION.txt``, written files identified."""
    return [
        _file_entry(entry)
        for entry in entries
        if not _is_attribution_file(
            entry.get("path") if isinstance(entry, dict) else entry
        )
    ]


def _plan(document: dict[str, Any]) -> dict[str, Any]:
    """Return a plan without its texts for a person and its ``ATTRIBUTION.txt``."""
    form = {key: value for key, value in document.items() if key != "steps"}
    form["targets"] = [
        target
        for target in document.get("targets", [])
        if not _is_attribution_file(target.get("path"))
    ]
    form["blockers"] = [
        {"reason": blocker["reason"]} for blocker in document.get("blockers", [])
    ]
    return form


def without_lines(value: Any) -> Any:
    """Return a ``result`` in Hydraulik's canonical form (see the module).

    Parameters
    ----------
    value : object
        The ``result`` of an envelope, or a part of it.

    Returns
    -------
    object
        A copy without the lines of DEV §20, the texts of a plan and the wall time,
        and with ``content_sha256`` for the written files that can hold lines.
    """
    if isinstance(value, list):
        return [without_lines(item) for item in value]
    if not isinstance(value, dict):
        return value
    if value.get("schema") == PLAN_SCHEMA:
        value = _plan(value)
    form: dict[str, Any] = {}
    for key, item in value.items():
        if key in DROPPED:
            continue
        if key == "files" and isinstance(item, list):
            form[key] = [without_lines(entry) for entry in _files(item)]
        else:
            form[key] = without_lines(item)
    return form


def _replaced(value: Any, old: str, new: str) -> Any:
    """Return ``value`` with ``old`` written ``new`` in every string."""
    if isinstance(value, str):
        return value.replace(old, new)
    if isinstance(value, dict):
        return {key: _replaced(item, old, new) for key, item in value.items()}
    if isinstance(value, list):
        return [_replaced(item, old, new) for item in value]
    return value


def _expanded(value: Any, work: Path, fakes: Path) -> str:
    """Return the value of a variable of a case's conditions (see the module)."""
    value = _replaced(_replaced(value, "$CASE", str(work)), FAKES, str(fakes))
    return value if isinstance(value, str) else json.dumps(value)


@contextlib.contextmanager
def _case_conditions(conditions: Mapping[str, Any], fakes: Path) -> Iterator[None]:
    """Apply the conditions of one case (see the module) while it runs."""
    unknown = set(conditions) - {"environment", "missing_packages"}
    if unknown:
        raise ValueError(f"unknown conditions of a case: {sorted(unknown)}")
    work = Path.cwd()
    with pytest.MonkeyPatch.context() as patch:
        for name, value in conditions.get("environment", {}).items():
            if value is None:
                patch.delenv(name, raising=False)
            else:
                patch.setenv(name, _expanded(value, work, fakes))
        missing = frozenset(conditions.get("missing_packages", ()))
        if missing:
            from hydraulik.operations import _support

            found = _support.extra_found
            patch.setattr(
                _support,
                "extra_found",
                lambda module: module not in missing and found(module),
            )
        yield


def internal_errors(paths: Iterable[Path]) -> list[str]:
    """Return the recorded cases of corpus files that ended in ``internal_error``.

    Parameters
    ----------
    paths : iterable of Path
        Corpus files (``tests/reference/<group>/<verb>.json``).

    Returns
    -------
    list of str
        ``<command>, case <name>`` of each: a defect of Hydraulik or of the adapter,
        which a recording must never keep as a result.
    """
    found: list[str] = []
    for path in paths:
        body = json.loads(Path(path).read_text(encoding="utf-8"))
        found.extend(
            f"{body['command']}, case {case['name']}"
            for case in body["cases"]
            if case["canonical"].get("error", {}).get("code") == "internal_error"
        )
    return found


class HydraulikTool:
    """Hydraulik's catalog with the four members that the corpus calls.

    Attributes
    ----------
    name : str
        ``hydraulik``.
    """

    name: Final = "hydraulik"

    def __init__(self) -> None:
        self._fakes: Path | None = None

    def commands(self) -> tuple[CorpusCommand, ...]:
        """Return every command of the catalog, in its order."""
        return tuple(CorpusCommand(spec) for spec in COMMANDS)

    def get_command(self, name: str) -> CorpusCommand:
        """Return the command called ``name`` (``InvalidInputError`` if none is)."""
        return CorpusCommand(find_command(name))

    def run_command(
        self, name: str, options: Mapping[str, Any] | None = None
    ) -> Outcome:
        """Run a command in the working directory, as ``hydraulik <name> --json``.

        Parameters
        ----------
        name : str
            The catalog name.
        options : Mapping, optional
            The options of the case, with its conditions under :data:`CONDITIONS`.

        Returns
        -------
        Outcome
            The envelope, or the error document of any exception, in the canonical
            form of Hydraulik.

        Raises
        ------
        RuntimeError
            Outside :meth:`recorded_conditions`.
        """
        if self._fakes is None:
            raise RuntimeError("Run the corpus inside TOOL.recorded_conditions()")
        given = dict(options or {})
        conditions = given.pop(CONDITIONS, {})
        document: dict[str, Any]
        with _case_conditions(conditions, self._fakes):
            try:
                result = run_command(name, **given)
                document = build_envelope(name, result, check=bool(given.get("check")))
            except Exception as exc:  # noqa: BLE001 - as the CLI: a document for any
                document = error_document(exc, command=name, lang="en")
            else:
                document["result"] = without_lines(document["result"])
        return Outcome(_replaced(document, str(self._fakes), FAKES))

    @contextlib.contextmanager
    def recorded_conditions(self) -> Iterator[None]:
        """Hold the cases to the conditions of their recording (see the module)."""
        import obserwator

        with (
            tempfile.TemporaryDirectory(prefix="hydraulik-corpus-") as base,
            pytest.MonkeyPatch.context() as patch,
        ):
            root = Path(base).resolve()
            fakes = root / "fakes"
            fakes.mkdir()
            _program(fakes / "sfincs.exe", FAKE_SFINCS)
            _program(
                fakes / "kartograf.exe",
                "import runpy\n"
                f"runpy.run_path({str(KARTOGRAF_PROGRAM)!r}, run_name='__main__')\n",
            )
            settings = root / "nogat.toml"
            settings.write_text("", encoding="utf-8")
            for variable in list(os.environ):
                if variable.startswith(("HYDRAULIK_", "NOGAT_")):
                    patch.delenv(variable)
            patch.setenv("NOGAT_CONFIG", str(settings))
            patch.setenv("HYDRAULIK_SFINCS_EXE", str(fakes / "sfincs.exe"))
            patch.setenv("HYDRAULIK_KARTOGRAF_EXE", str(fakes / "kartograf.exe"))
            patch.setattr(obserwator, "fetch_pmaxtp", recorded_fetch())
            patch.setattr("hydraulik.boundary.netcdf.datetime", _Clock)
            for module in VERSIONED_MODULES:
                patch.setattr(f"{module}.__version__", VERSION)
            self._fakes = fakes
            try:
                yield
            finally:
                self._fakes = None


TOOL: Final = HydraulikTool()
"""Hydraulik's catalog as the tool of the reference corpus."""
