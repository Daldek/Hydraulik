"""``results read`` and ``results export``: what a SFINCS run computed."""

from __future__ import annotations

import os
from pathlib import Path

from hydraulik.attribution import read_attribution_file
from hydraulik.documents import ExportDocument, PlanDocument, ResultsDocument
from hydraulik.exceptions import InvalidInputError, NotFoundError
from hydraulik.operations._results import locate_results, summarise
from hydraulik.operations._support import (
    extra_blocker,
    file_dicts,
    missing_extras,
    require_extras,
)
from hydraulik.output import Writer, plan_file

__all__ = ["export_results", "read_results"]

_MAPS = (
    "max_depth",
    "max_water_level",
    "max_velocity",
    "final_depth",
    "infiltration",
)
_TABLES = {
    "stations": (
        "station",
        "Give `model build` observation points (--observation-points-file).",
    ),
    "cross_sections": (
        "cross-section",
        "Give `model build` cross-sections (--cross-sections-file).",
    ),
}
"""The variables that are a CSV table: what they are of, and how a run gets them."""

_VARIABLES = (*_MAPS, *_TABLES)


def read_results(
    *,
    run_dir: str | os.PathLike[str],
    thresholds_m: list[float] | None = None,
    expected_rain_mm: float | None = None,
) -> ResultsDocument:
    """Read the results of a SFINCS run: maxima, flooded areas, water balance.

    Parameters
    ----------
    run_dir : path-like
        The directory of a run (``hydraulik model run``) or its ``sfincs_map.nc``; the
        station file next to it is read too.
    thresholds_m : list of float or None, optional
        Depths [m] for which the flooded area is reported; 0.1 and 0.3 by default. A
        threshold under the wet/dry threshold of the run is refused: the map does not
        hold depths under it.
    expected_rain_mm : float or None, optional
        The depth of the precipitation file [mm], to check the rain SFINCS applied.

    Returns
    -------
    ResultsDocument
        ``hydraulik-results/1``; the notices carry the flags of the balance. A run
        forced at its boundary (cells with ``msk = 2`` or a ``srcfile``) lists what
        forces it in ``balance.forcing`` and raises no residual or gain flag, since
        the water that crossed the boundary is not in the map; a run without rain
        books none.

    Raises
    ------
    NotFoundError
        If the directory has no ``sfincs_map.nc``.
    InputDataError
        If the file is not a SFINCS map, or UnsupportedError for a map that is not a
        regular grid.
    InvalidInputError
        If a threshold is not positive or is under ``huthresh``.
    MissingDependencyError
        If netCDF4 is not installed (extra ``sfincs``).

    Examples
    --------
    >>> read_results(run_dir="no-such-run")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.NotFoundError: SFINCS map not found: no-such-run
    """
    require_extras("numpy", "netCDF4")
    map_path, stations_path = locate_results(run_dir)
    return summarise(
        map_path,
        stations_path,
        thresholds_m=thresholds_m,
        expected_rain_mm=expected_rain_mm,
    )


def export_results(
    *,
    run_dir: str | os.PathLike[str],
    variable: str,
    output: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> ExportDocument | PlanDocument:
    """Write one map (GeoTIFF) or the station series (CSV) of a run to ``output``.

    Parameters
    ----------
    run_dir : path-like
        The directory of a run or its ``sfincs_map.nc``.
    variable : {"max_depth", "max_water_level", "max_velocity", "final_depth", \
"infiltration", "stations", "cross_sections"}
        What to export. The maps are GeoTIFF in the CRS of the model, no data outside
        the domain (and, for ``max_depth`` and ``max_water_level``, where the water
        stayed under ``huthresh``); ``stations`` is a CSV table with the level and depth
        at every output time, ``cross_sections`` one with the discharge [m3/s].
    output : path-like
        The file to write; its directory is created when missing.
    force : bool, optional
        Replace the file when it exists.
    check : bool, optional
        Plan without effects.

    Returns
    -------
    ExportDocument or PlanDocument
        ``hydraulik-export/1``, or the ``hydraulik-plan/1`` of ``check``. When the run
        has an ``ATTRIBUTION.txt``, the document carries its lines and the file carries
        them too: the GeoTIFF tags ``attribution`` and ``terms_notice``, or the trailing
        CSV columns of the same names.

    Raises
    ------
    InvalidInputError
        If ``variable`` is unknown.
    NotFoundError
        If the run has no map, or no stations or cross-sections for their table.
    ConflictError
        If ``output`` exists without ``force`` or lies inside a store.
    MissingDependencyError
        If netCDF4 (or rasterio for a GeoTIFF) is not installed.

    Examples
    --------
    >>> export_results(run_dir="r", variable="elevation", output="o.tif")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.InvalidInputError: unknown variable 'elevation'
    """
    if variable not in _VARIABLES:
        raise InvalidInputError(
            f"unknown variable {variable!r}",
            details={
                "option": "variable",
                "value": variable,
                "allowed": list(_VARIABLES),
            },
            reason="not_allowed",
        )
    table = _TABLES.get(variable)
    packages = ("numpy", "netCDF4") + (("rasterio",) if table is None else ())
    map_path, stations_path = locate_results(run_dir)

    def missing_series(kind: str, hint: str) -> NotFoundError:
        return NotFoundError(
            f"the run has no {kind} series next to {map_path.name}",
            details={"path": str(map_path.parent)},
            hint=hint,
            reason="results_missing",
        )

    if table is not None and stations_path is None:
        raise missing_series(*table)
    plan = plan_file(output, force=force)
    name = Path(output).name
    if check:
        read = map_path if table is None else stations_path
        assert read is not None
        return PlanDocument.from_write_plan(
            plan,
            steps=[f"read {read.name} and write {variable} to {name}"],
            blockers=[extra_blocker(item) for item in missing_extras(packages)],
        )
    require_extras(*packages)
    from hydraulik.engines.sfincs.results import (  # numpy: only when exporting
        export_geotiff,
        read_cross_sections,
        read_map,
        read_stations,
        write_cross_sections_csv,
        write_stations_csv,
    )

    attribution = read_attribution_file(map_path.parent)
    with Writer(plan) as writer:
        staged = writer.staged_path(name)
        if table is not None:
            assert stations_path is not None
            if variable == "stations":
                stations = read_stations(stations_path)
                write_stations_csv(stations, staged, attribution)
            else:
                sections = read_cross_sections(stations_path)
                write_cross_sections_csv(sections, staged, attribution)
            if not (stations if variable == "stations" else sections):
                raise missing_series(*table)
        else:
            export_geotiff(read_map(map_path), variable, staged, attribution)
        records = writer.commit()
    document = ExportDocument(
        variable=variable,
        format="geotiff" if table is None else "csv",
        source=str(map_path),
        files=file_dicts(records),
    )
    document.attribute(attribution)
    return document
