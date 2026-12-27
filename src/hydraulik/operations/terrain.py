"""``terrain download``: terrain, land cover and soil groups of an area (Kartograf)."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Final

from hydraulik.attribution import (
    ATTRIBUTION_NAME,
    Attribution,
    line_code,
    read_attribution_file,
)
from hydraulik.data.kartograf import (
    PRODUCTS,
    RECIPES,
    KartografCli,
    KartografRun,
    Recipe,
    StoredFile,
)
from hydraulik.documents import Notice, PlanDocument, TerrainDocument, notice
from hydraulik.engines.detect import EngineStatus, find_kartograf
from hydraulik.exceptions import (
    CancelledError,
    ConflictError,
    HydraulikError,
    InputDataError,
    MissingDependencyError,
    NotFoundError,
    TerminatedError,
)
from hydraulik.operations._support import (
    attribution_names,
    blocker,
    file_dicts,
    refuse_option,
    write_attribution,
)
from hydraulik.output import (
    WritePlan,
    Writer,
    plan_directory,
    sha256_file,
    termination_as_error,
)
from hydraulik.settings import load_settings

__all__ = ["download_terrain"]

logger = logging.getLogger(__name__)

_REASONS: Final = ("output_in_store", "duplicate_output_name", "output_exists")
"""The reasons of a conflict, in the order DEV-19.6 and DEV-19.11 check them."""

_PRJ_2180: Final = (
    'PROJCS["ETRF2000-PL_CS92",GEOGCS["ETRF2000-PL",DATUM["ETRF2000_Poland",'
    'SPHEROID["GRS_1980",6378137.0,298.257222101]],PRIMEM["Greenwich",0.0],'
    'UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
    'PARAMETER["False_Easting",500000.0],PARAMETER["False_Northing",-5300000.0],'
    'PARAMETER["Central_Meridian",19.0],PARAMETER["Scale_Factor",0.9993],'
    'PARAMETER["Latitude_Of_Origin",0.0],UNIT["Meter",1.0]]'
)
"""EPSG:2180 as PROJ writes it for a ``.prj``: an ASC sheet of GUGiK names no CRS."""


@dataclass(frozen=True)
class _Area:
    """The area of the request, as Kartograf's options and as a document."""

    options: dict[str, Any]
    document: dict[str, Any]
    crs: str | None


def _area(
    bbox: Sequence[float] | None,
    crs: str | None,
    geometry: str | os.PathLike[str] | None,
    layer: str | None,
) -> _Area:
    """Check the options that describe the area and return them for Kartograf."""
    if bbox is not None and geometry is not None:
        raise refuse_option(
            "geometry",
            "an area is --bbox or --geometry, not both",
            "exclusive_options",
            "Give the rectangle or the polygon of the area.",
        )
    if bbox is None and geometry is None:
        raise refuse_option(
            "bbox",
            "an area is required: --bbox with --crs, or --geometry",
            "missing_option",
            "Give the rectangle (min_x,min_y,max_x,max_y) or a vector file.",
        )
    if bbox is not None:
        if len(bbox) != 4:
            raise refuse_option(
                "bbox",
                f"four numbers are required (min_x,min_y,max_x,max_y), got {len(bbox)}",
                "invalid_bbox",
            )
        min_x, min_y, max_x, max_y = (float(item) for item in bbox)
        if not (min_x < max_x and min_y < max_y):
            raise refuse_option(
                "bbox",
                "each minimum must be below its maximum (min_x,min_y,max_x,max_y)",
                "invalid_bbox",
            )
        if crs is None:
            raise refuse_option(
                "crs",
                "--bbox needs the CRS its numbers are in",
                "missing_option",
                "Give --crs, for example EPSG:2180 or EPSG:4326 (x is east or "
                "longitude).",
            )
        if layer is not None:
            raise refuse_option(
                "layer",
                "--layer names a layer of --geometry, which was not given",
                "option_not_applicable",
            )
        numbers = [min_x, min_y, max_x, max_y]
        return _Area(
            {"bbox": numbers},
            {"source": "bbox", "bbox": numbers, "crs": crs},
            crs,
        )
    assert geometry is not None
    if crs is not None:
        raise refuse_option(
            "crs",
            "--crs describes --bbox, which was not given",
            "option_not_applicable",
        )
    path = Path(geometry).expanduser().resolve()
    if not path.is_file():
        raise NotFoundError(
            f"vector file not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )
    return _Area(
        {"geometry": str(path), "layer": layer},
        {"source": "geometry", "path": str(path), "layer": layer},
        None,
    )


def _chosen(products: Sequence[str] | None) -> tuple[str, ...]:
    """Return the products to fetch in the order they are fetched."""
    if products is None:
        return PRODUCTS
    unknown = [name for name in products if name not in RECIPES]
    if unknown:
        error = refuse_option(
            "products",
            f"unknown product {unknown[0]!r}",
            "not_allowed",
            f"Choose from: {', '.join(PRODUCTS)}.",
        )
        error.details["allowed"] = list(PRODUCTS)
        raise error
    if not products:
        raise refuse_option(
            "products", "at least one product is required", "missing_option"
        )
    return tuple(name for name in PRODUCTS if name in products)


def _crs_option(cli: KartografCli, recipe: Recipe) -> str:
    """Return Kartograf's option for the CRS of a rectangle.

    It is ``crs`` where the schema of the command has it, else its old name,
    ``bbox_crs``.
    """
    return "crs" if "crs" in cli.schema(recipe.command).options else "bbox_crs"


def _options(
    cli: KartografCli, recipe: Recipe, area: _Area, directory: Path, force: bool
) -> dict[str, Any]:
    """Return the options of the Kartograf call that fetches one product."""
    crs = {} if area.crs is None else {_crs_option(cli, recipe): area.crs}
    return {
        **recipe.options,
        **area.options,
        **crs,
        "output_dir": str(directory),
        "force": True if force else None,
    }


def _check_crs(cli: KartografCli, names: Sequence[str], area: _Area) -> None:
    """Refuse a rectangle in a CRS that the installed Kartograf does not take."""
    if area.crs is None:
        return
    for name in names:
        recipe = RECIPES[name]
        info = cli.schema(recipe.command)
        option = info.options.get(_crs_option(cli, recipe))
        if option is not None and option.allowed and area.crs not in option.allowed:
            raise refuse_option(
                "crs",
                f"Kartograf takes {', '.join(option.allowed)} for the CRS of a "
                f"rectangle, not {area.crs}",
                "not_allowed",
                "Give the rectangle in one of those CRS, or give --geometry, a file "
                "in any CRS.",
            )


@dataclass(frozen=True)
class _Stored:
    """What Kartograf's store has of the files a product would download."""

    files: Mapping[str, StoredFile]
    missing: tuple[str, ...]
    notices: tuple[dict[str, str], ...] = ()


def _in_store(cli: KartografCli, recipe: Recipe, plan: KartografRun) -> _Stored:
    """Look the files of a plan up in the store (Nogat DAT-9.2).

    A store that cannot be read is no reason to fail: the files are downloaded, with a
    warning.
    """
    names = [
        Path(target["path"]).name
        for target in plan.targets
        if Path(target["path"]).name != ATTRIBUTION_NAME
    ]
    try:
        found = {name: cli.stored(recipe.segment, name) for name in names}
    except (CancelledError, TerminatedError):
        raise
    except HydraulikError as exc:
        return _Stored({}, tuple(names), (_store_warning(str(exc)),))
    files = {name: file for name, file in found.items() if file is not None}
    notices: tuple[dict[str, str], ...] = ()
    if recipe.sheets is not None:
        unknown = [name for name, file in files.items() if not file.grid_measured]
        notices = tuple(_grid_warning(name) for name in unknown)
        files = {name: file for name, file in files.items() if name not in unknown}
    if len(files) < len(names) and recipe.unit_option is None:
        files = {}
    missing = tuple(name for name in names if name not in files)
    return _Stored(files, missing, notices)


def _grid_warning(name: str) -> dict[str, str]:
    return notice(
        "warning",
        "store_grid_unknown",
        f"{name} is in the store of Kartograf, but nothing says that its heights have "
        "the grid of 1 m (a cutout from before Kartograf 0.15.4), so it is downloaded",
        f"{name} jest w magazynie Kartografa, ale nic nie mówi, że jego wysokości mają "
        "siatkę 1 m (wycinek sprzed Kartografa 0.15.4), więc jest pobierany",
    )


def _store_warning(why: str) -> dict[str, str]:
    return notice(
        "warning",
        "store_unreadable",
        f"the store of Kartograf cannot be used, so the files are downloaded: {why}",
        f"magazynu Kartografa nie da się użyć, więc pliki są pobierane: {why}",
    )


def _copy(
    recipe: Recipe, stored: Mapping[str, StoredFile], directory: Path, force: bool
) -> KartografRun:
    """Copy files of the store into the directory, checked against their digest."""
    lines = Attribution.of(*(file.attribution for file in stored.values()))
    names = (*stored, *attribution_names(lines, directory))
    plan = plan_directory(directory, names, force=force, merged=(ATTRIBUTION_NAME,))
    with Writer(plan) as writer:
        for name, file in stored.items():
            staged = writer.staged_path(name)
            try:
                shutil.copyfile(file.path, staged)
            except OSError as exc:
                raise InputDataError(
                    f"{file.path} cannot be read: {exc}",
                    details={"path": str(file.path)},
                    reason="store_file_broken",
                ) from exc
            if sha256_file(staged) != file.sha256:
                raise InputDataError(
                    f"{file.path} is not the file its sidecar describes (SHA-256)",
                    details={"path": str(file.path)},
                    reason="store_file_broken",
                )
        write_attribution(writer, lines)
        records = writer.commit()
    return KartografRun(
        command=recipe.command,
        argv=(),
        status="ok",
        files=tuple(file_dicts(records)),
        skipped=(),
        items=tuple({"id": Path(name).stem, "status": "ok"} for name in stored),
        notices=tuple(
            notice(
                "info",
                "from_store",
                f"{name} is the version {file.label} of the store, not downloaded",
                f"{name} to wersja {file.label} z magazynu, nie pobrana",
            )
            for name, file in stored.items()
        ),
        targets=(),
    )


def _fetch(
    cli: KartografCli,
    recipe: Recipe,
    area: _Area,
    directory: Path,
    force: bool,
    stored: _Stored,
) -> KartografRun:
    """Get the files of a product: from the store, and what it lacks from Kartograf."""
    whole = _options(cli, recipe, area, directory, force)

    def download() -> KartografRun:
        run = cli.run(recipe.command, whole)
        if run.refused_as_coarser and _has_sheets(cli, recipe):
            run = _fetch_sheets(cli, recipe, area, directory, force)
        return run

    if not stored.files:
        run = download()
        return replace(run, notices=(*stored.notices, *run.notices))
    try:
        parts = [_copy(recipe, stored.files, directory, force)]
    except InputDataError as exc:
        run = download()
        return replace(run, notices=(_store_warning(str(exc)), *run.notices))
    for name in stored.missing:
        assert recipe.unit_option is not None  # else nothing was taken from the store
        unit = Path(name).stem
        options = {
            **recipe.options,
            recipe.unit_option: unit,
            "output_dir": whole["output_dir"],
            "force": whole["force"],
        }
        try:
            parts.append(cli.run(recipe.command, options))
        except (CancelledError, TerminatedError):
            raise
        except HydraulikError as exc:
            (item,) = _unit_items(unit, None, exc)
            parts.append(
                replace(parts[0], status="failed", files=(), items=(item,), notices=())
            )
    states = {part.status for part in parts}
    return KartografRun(
        command=recipe.command,
        argv=parts[-1].argv,
        status="ok" if states == {"ok"} else "partial",
        files=tuple(file for part in parts for file in part.files),
        skipped=tuple(entry for part in parts for entry in part.skipped),
        items=tuple(item for part in parts for item in part.items),
        notices=tuple(entry for part in parts for entry in part.notices),
        targets=(),
    )


def _has_sheets(cli: KartografCli, recipe: Recipe) -> bool:
    """Whether the installed Kartograf can fetch the product as sheets."""
    if recipe.sheets is None:
        return False
    info = cli.schema(recipe.command)
    return all(info.problem(*option) is None for option in recipe.sheets.items())


def _fetch_sheets(
    cli: KartografCli, recipe: Recipe, area: _Area, directory: Path, force: bool
) -> KartografRun:
    """Fetch the product as sheets, where its source has no finer grid as one file."""
    assert recipe.sheets is not None
    options = _options(
        cli, replace(recipe, options=recipe.sheets), area, directory, force
    )
    run = cli.run(recipe.command, options)
    sheets = [Path(f["path"]).name for f in run.files if f["path"].endswith(".asc")]
    if not sheets:
        return run
    systems = [Path(name).with_suffix(".prj").name for name in sheets]
    with Writer(plan_directory(directory, systems, force=force)) as writer:
        for name in systems:
            writer.staged_path(name).write_text(_PRJ_2180, encoding="ascii")
        written = file_dicts(writer.commit())
    told = notice(
        "warning",
        "terrain_in_sheets",
        "the newest terrain here has a grid of 5 m, so Kartograf gives no 1 m cutout; "
        f"the newest 1 m edition came in {len(sheets)} sheet(s) instead, whole and "
        "perhaps of several years: give each .asc file to model build --dem-file",
        "najnowszy teren ma tu siatkę 5 m, więc Kartograf nie daje wycinka 1 m; "
        f"zamiast niego przyszło najnowsze wydanie 1 m, arkusze: {len(sheets)}, całe i "
        "być może z różnych lat: podaj każdy plik .asc w model build --dem-file",
    )
    files = (*run.files, *written)
    return replace(run, files=files, notices=(told, *run.notices))


def _targets(root: Path, runs: Mapping[str, KartografRun]) -> list[dict[str, str]]:
    """Return the targets of the plans of Kartograf as ``hydraulik-plan/1`` targets."""
    targets: list[dict[str, str]] = []
    for run in runs.values():
        for entry in run.targets:
            path = Path(entry["path"])
            try:
                name = path.relative_to(root).as_posix()
            except ValueError:
                name = path.name
            target = {"name": name, "path": str(path), "action": entry["action"]}
            if "reason" in entry:
                target["reason"] = entry["reason"]
            targets.append(target)
    return targets


def _reason(target: Mapping[str, str]) -> str:
    reason = target.get("reason", "output_exists")
    return reason if reason in _REASONS else "output_exists"


def _conflicts(plan: WritePlan, targets: Sequence[Mapping[str, str]]) -> list[str]:
    found = set(plan.conflicts)
    found.update(_reason(t) for t in targets if t["action"] == "conflict")
    return [reason for reason in _REASONS if reason in found]


def _raise_conflicts(plan: WritePlan, targets: Sequence[Mapping[str, str]]) -> None:
    """Fail before the first byte when a plan lists a conflict (DEV-19.6)."""
    refused = [t for t in targets if t["action"] == "conflict"]
    if not refused:
        return
    reason = _conflicts(plan, targets)[0]
    raise ConflictError(
        f"{len(refused)} output file(s) cannot be written",
        reason=reason,
        details={"paths": [t["path"] for t in refused]},
        hint=(
            "Use --force to replace them, or choose another --output-dir."
            if reason == "output_exists"
            else "Choose another --output-dir."
        ),
    )


def _outcome(items: Sequence[Mapping[str, Any]]) -> str:
    failed = any(item["status"] == "failed" for item in items)
    succeeded = any(item["status"] == "ok" for item in items)
    if not failed:
        return "ok"
    return "partial" if succeeded else "failed"


def _unit_items(
    name: str, run: KartografRun | None, error: HydraulikError | None
) -> list[dict[str, Any]]:
    """Return the per-unit outcomes of one product, ids prefixed with the product."""
    if error is not None:
        item: dict[str, Any] = {
            "id": name,
            "status": "failed",
            "code": error.code,
            "message": str(error),
        }
        if "reason" in error.details:
            item["reason"] = error.details["reason"]
        return [item]
    assert run is not None
    if run.items:
        items = [{**entry, "id": f"{name}/{entry['id']}"} for entry in run.items]
        for entry in items:
            if entry["status"] == "failed":
                entry.setdefault("code", "source_unavailable")
        return items
    if run.status == "ok":
        return [{"id": name, "status": "ok"}]
    return [
        {
            "id": name,
            "status": "failed",
            "code": "source_unavailable",
            "reason": "kartograf_failed",
            "message": f"Kartograf reported {run.status} without per-unit outcomes",
        }
    ]


def _source(name: str, recipe: Recipe, found: Attribution) -> dict[str, str]:
    """Return the entry of ``sources`` of a product: its provider, licence and line.

    The line is the provider's line of Nogat DEV §20 (GO, G, SG) that Kartograf wrote
    into the ``ATTRIBUTION.txt`` of the directory; empty when it wrote none.
    """
    return {
        "product": name,
        "provider": recipe.source.provider,
        "licence": recipe.source.licence,
        "attribution": "\n".join(
            line for line in found.lines if line_code(line) in recipe.source.lines
        ),
        "url": recipe.source.url,
    }


def _document(
    status: EngineStatus,
    area: _Area,
    root: Path,
    names: Sequence[str],
    runs: Mapping[str, KartografRun],
    errors: Mapping[str, HydraulikError],
) -> TerrainDocument:
    """Assemble ``hydraulik-terrain/1`` from what the calls returned.

    The lines of Nogat DEV §20 are those Kartograf wrote into the ``ATTRIBUTION.txt``
    of each product directory that got files, merged (DEV-20.4).
    """
    products: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    notices: list[dict[str, str]] = []
    sources: list[dict[str, Any]] = []
    found: list[Attribution] = []
    for name in names:
        recipe = RECIPES[name]
        run = runs.get(name)
        summary = recipe.summary
        if run is not None and "--sheet-system=1992" in run.argv:
            summary = "the newest 1 m terrain model (NMT) as ASC sheets in EPSG:2180"
        products.append(
            {
                "product": name,
                "command": recipe.command,
                "directory": str(root / name),
                "status": "failed" if run is None else run.status,
                "files": [] if run is None else [f["path"] for f in run.files],
                "summary": summary,
            }
        )
        items.extend(_unit_items(name, run, errors.get(name)))
        if run is None:
            continue
        files.extend(dict(entry) for entry in run.files)
        skipped.extend(
            {**entry, "id": f"{name}/{entry['id']}"} for entry in run.skipped
        )
        notices.extend(
            entry
            if isinstance(entry, Notice)  # Hydraulik's own, in both languages
            else notice(
                entry["level"] if entry["level"] in ("info", "warning") else "info",
                entry["code"],
                f"kartograf {recipe.command}: {entry['message']}",
                f"kartograf {recipe.command}: uwaga „{entry['code']}”; jej treść po "
                "angielsku podaje --json",
            )
            for entry in run.notices
        )
        if run.files:
            found.append(read_attribution_file(root / name, as_written=True))
            sources.append(_source(name, recipe, found[-1]))
    document = TerrainDocument(
        engine={
            "name": "kartograf",
            "version": status.version,
            "location": status.location,
        },
        area=area.document,
        products=products,
        files=files,
        skipped=skipped,
        sources=sources,
    )
    document.items.extend(items)
    document.status = _outcome(items)
    document.notices.extend(notices)
    document.attribute(Attribution.of(*found))
    return document


def download_terrain(
    *,
    bbox: Sequence[float] | None = None,
    crs: str | None = None,
    geometry: str | os.PathLike[str] | None = None,
    layer: str | None = None,
    products: Sequence[str] | None = None,
    output_dir: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> TerrainDocument | PlanDocument:
    """Download the terrain, land cover and soil groups of an area with Kartograf.

    Kartograf is started as a program, once per product, and writes plain files with
    its ``--output-dir`` (DEV-19.1) into one sub-directory of ``output_dir`` for each
    product: ``elevation`` (the 1 m terrain model as one GeoTIFF in EPSG:2180; where the
    newest edition has a grid of 5 m, the newest 1 m one as ASC sheets, each with
    a ``.prj`` that Hydraulik writes, and the notice ``terrain_in_sheets``),
    ``landcover`` (the BDOT10k GeoPackage of the county or counties) and ``soil`` (the
    hydrologic soil groups as a GeoTIFF). Before the first byte is fetched, the plan of
    every product is read with ``--check`` and a conflict in any of them fails the whole
    call (DEV-19.6); nothing is replaced without ``force``. A file that the store of
    Kartograf already has is copied from it, checked against its digest, and only what
    the store lacks is downloaded (Nogat DAT-9.2); the notice ``from_store`` names its
    version. Hydraulik writes nothing into the store. Kartograf writes the lines
    of Nogat DEV §20 that its data carry (G of GUGiK, or GO for sheets as published; SG
    of ISRIC SoilGrids) into the
    ``ATTRIBUTION.txt`` of each sub-directory, which ``model build`` reads.

    Parameters
    ----------
    bbox : sequence of float or None, optional
        ``min_x, min_y, max_x, max_y`` of the area in ``crs``. Exactly one of ``bbox``
        and ``geometry`` is required.
    crs : str or None, optional
        CRS of ``bbox``; the CRS that Kartograf takes (for example ``EPSG:2180`` or
        ``EPSG:4326``). Required with ``bbox``.
    geometry : path-like or None, optional
        Vector file (GeoPackage or Shapefile) of the area; its extent is the area.
    layer : str or None, optional
        Layer of ``geometry``; the first layer when not given.
    products : sequence of str or None, optional
        Which of ``elevation``, ``landcover`` and ``soil`` to fetch; all three when not
        given.
    output_dir : path-like
        Directory for the files; created when missing. It must not be, or lie in, the
        store of another Nogat tool.
    force : bool, optional
        Replace files that exist.
    check : bool, optional
        Plan without effects: Kartograf is asked for its plan of every product (it
        fetches nothing, it may use the network to look at what exists).

    Returns
    -------
    TerrainDocument or PlanDocument
        ``hydraulik-terrain/1`` with the files written, or the ``hydraulik-plan/1`` of
        ``check``. Its status is ``partial`` when a product failed after another had
        succeeded and ``failed`` when every product of several failed; ``items`` has the
        outcome of every unit. Its ``attribution`` and ``terms_notice`` are the lines of
        the ``ATTRIBUTION.txt`` of the product directories, and each entry of
        ``sources`` has the line of its provider.

    Raises
    ------
    InvalidInputError
        If the options do not go together or the CRS of ``bbox`` is one Kartograf does
        not take (reasons ``missing_option``, ``exclusive_options``,
        ``option_not_applicable``, ``invalid_bbox``, ``not_allowed``).
    NotFoundError
        If ``geometry`` does not exist.
    MissingDependencyError
        If Kartograf is not found (reason ``engine_missing``), or the installed one
        cannot write plain files or lacks an option the call needs (reason
        ``engine_incompatible``).
    ConflictError
        If a target exists without ``force``, or ``output_dir`` is inside a store.
    HydraulikError
        The error Kartograf reported when the only product failed.

    Examples
    --------
    >>> download_terrain(output_dir="data")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.InvalidInputError: --bbox: an area is required: --bbox with \
--crs, or --geometry
    """
    area = _area(bbox, crs, geometry, layer)
    names = _chosen(products)
    plan = plan_directory(output_dir, (), force=force)
    root = plan.directory
    settings = load_settings()
    status, words = find_kartograf(settings)
    steps = [
        f"{name}: kartograf {RECIPES[name].command} for the area: "
        f"{RECIPES[name].summary}, into {root / name}"
        for name in names
    ]
    if words is None:
        reason = "engine_missing" if status.via is None else "engine_incompatible"
        if check:
            return PlanDocument(
                output_dir=str(root),
                force=force,
                targets=[],
                conflicts=list(plan.conflicts),
                steps=steps,
                blockers=[blocker(reason, status.detail, status.hint)],
            )
        raise MissingDependencyError(
            status.detail,
            details={"engine": "kartograf"},
            hint=status.hint,
            reason=reason,
        )
    cli = KartografCli(words, timeout_s=float(settings.value("kartograf.timeout_s")))
    _check_crs(cli, names, area)
    if check and plan.store_paths:
        return PlanDocument(
            output_dir=str(root),
            force=force,
            targets=[],
            conflicts=list(plan.conflicts),
            steps=steps,
        )
    if not check:
        plan.raise_on_conflict()
    runs: dict[str, KartografRun] = {}
    errors: dict[str, HydraulikError] = {}
    with termination_as_error():
        plans = {
            name: cli.run(
                RECIPES[name].command,
                _options(cli, RECIPES[name], area, root / name, force),
                check=True,
            )
            for name in names
        }
        targets = _targets(root, plans)
        stored = {name: _in_store(cli, RECIPES[name], plans[name]) for name in names}
        if check:
            steps += [
                f"{name}: take {file_name} from the store of Kartograf (version "
                f"{file.label}) instead of downloading it"
                for name in names
                for file_name, file in stored[name].files.items()
            ]
            planned = PlanDocument(
                output_dir=str(root),
                force=force,
                targets=targets,
                conflicts=_conflicts(plan, targets),
                steps=steps,
            )
            planned.notices.extend(n for name in names for n in stored[name].notices)
            return planned
        _raise_conflicts(plan, targets)
        for name in names:
            recipe = RECIPES[name]
            logger.info("terrain download: fetching %s (%s)", name, recipe.command)
            try:
                runs[name] = _fetch(cli, recipe, area, root / name, force, stored[name])
            except (CancelledError, TerminatedError):
                raise
            except HydraulikError as exc:
                errors[name] = exc
    if len(names) == 1 and names[0] in errors:
        raise errors[names[0]]
    return _document(status, area, root, names, runs, errors)
