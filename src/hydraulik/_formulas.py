"""Hydraulik's formulas under Nogat's computation standard: the registry and the glue.

Every Tier A formula of Hydraulik is declared once, by a ``FormulaSpec`` of Nogat's
reference module :mod:`hydraulik.nogat_formulas` next to its function (Nogat CMP-2.1),
and leaves its checks to that module (CMP-3.5) through the two calls of this one::

    x, notices = checked_inputs(RELAXATION, new_m3s=new, previous_m3s=old, weight=w)
    relaxed = ...  # the equation, with the constants of the spec
    out = checked_outputs(RELAXATION, {"relaxed_m3s": relaxed})

:func:`checked_inputs` runs ``validate`` with :data:`ERRORS`, which turns a refusal
into :class:`~hydraulik.exceptions.InvalidInputError` (code ``validation_error``,
``details.reason`` of the standard: ``outside_physical_range`` (CMP-3.1),
``precondition_failed`` (CMP-3.2), ``invalid_type``, ``invalid_shape`` or
``invalid_choice`` (CMP-4.2); ``details.variable``, or ``details.constraint`` for a
constraint, names the input, beside ``details.formula``). It returns the standard's
notices as Hydraulik's: ``outside_applicability`` (CMP-3.3) and, for a formula with the
status ``unreferenced``, ``unreferenced_formula`` (CMP-5.1), each a notice of the
envelope (``level``, ``code``, ``message``) with the standard's ``details``. A formula
returns them in the ``notices`` of its result, and its caller passes them on to the
document of the command, so they reach the envelope; a formula that one run
evaluates many times (per tile of the land cover, per node of a network) gives the
command one notice per formula, code and subject (:func:`merged_notices`).
:func:`checked_outputs` runs ``check_outputs``
(:class:`~hydraulik.exceptions.CalculationError`, code ``calculation_error``, for a
result a formula must not return, CMP-3.4) and records the spec's
``formula_version`` (:mod:`hydraulik._formula_versions`, CMP-2.8).

The formula modules are :data:`FORMULA_MODULES`: each lists its specs in ``SPECS``
and its Tier B formulas in ``TIER_B`` (CMP-2.2); :data:`DELEGATED` lists the
computations delegated to third-party libraries and engines (CMP-1.2). From them
``scripts/generate_formulas.py`` writes ``docs/FORMULAS.md``, the cards
``formulas/<name>.toml`` and :mod:`hydraulik._formula_constants` (CMP-2.6). This
module and the formula modules import NumPy through the reference module; the catalog,
the options of the commands and ``import hydraulik`` never import them.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterable, Mapping
from typing import Any, Final, cast

from hydraulik._formula_versions import record
from hydraulik.exceptions import CalculationError, InvalidInputError
from hydraulik.nogat_formulas import (
    Delegated,
    FormulaSpec,
    Notice,
    TierBSpec,
    Values,
    check_outputs,
    validate,
)

__all__ = [
    "DELEGATED",
    "ERRORS",
    "FORMULA_MODULES",
    "FormulaErrors",
    "checked_inputs",
    "checked_outputs",
    "merged_notices",
    "notice_of",
    "specs",
    "tier_b",
]

FORMULA_MODULES: Final[tuple[str, ...]] = (
    "hydraulik.model.scs",
    "hydraulik.coupling.laws",
    "hydraulik.coupling.scheme",
    "hydraulik.data.formulas",
    "hydraulik.engines.sfincs.model",
    "hydraulik.engines.sfincs.bmi",
    "hydraulik.engines.dflowfm.layout",
    "hydraulik.boundary.forcing",
    "hydraulik.boundary.model",
    "hydraulik.engines.sfincs.boundary",
    "hydraulik.model.build",
    "hydraulik.terrain.grid",
    "hydraulik.terrain.projection",
    "hydraulik.engines.sfincs.results",
    "hydraulik.coupling.balance",
    "hydraulik.coupling.probe",
    "hydraulik.engines.swmm.report",
    "hydraulik.engines.dflowfm.forcing",
    "hydraulik.engines.dflowfm.model",
    "hydraulik.engines.dflowfm.domain",
    "hydraulik.engines.dflowfm.mesh",
    "hydraulik.engines.dflowfm.results",
    "hydraulik.model.landcover",
    "hydraulik.coupling.diagnostics",
    "hydraulik.flags",
)
"""The modules that declare formulas, in the order of ``docs/FORMULAS.md``."""

_INTEGRATION: Final = "tests/integration/"
_OFFLINE: Final = "tests/unit/test_delegated.py::"

DELEGATED: Final[tuple[Delegated, ...]] = (
    Delegated(
        name="sfincs_flow",
        library="SFINCS, the engine Hydraulik finds (ADR-0019): 2D flow, the SCS "
        "infiltration with sfacinf 0.2, the msk 2 levels, the tide, discharge points, "
        "the map and cumprcp/cuminf (engines.sfincs.run.run_sfincs, "
        "engines.sfincs.bmi.SfincsBmi)",
        versions="v2.4.1 of the recipe build-sfincs.sh (commit 850d3535); a newer "
        "build whose qext is in m3/s (coupling.probe)",
        smoke_case="the chain test's catchment in two halves, CN 79 and CN 98, under "
        "one rain: the infiltration of each half is the SCS equation of its curve "
        "number within 0.1 mm, and the balance closes within 0.1 percent (live)",
        test=f"{_INTEGRATION}test_terrain_to_model.py::"
        "test_the_model_runs_on_sfincs_and_every_half_infiltrates_by_the_scs_equation",
    ),
    Delegated(
        name="swmm_routing",
        library="SWMM of the pyswmm wheel (swmm-toolkit): dynamic-wave routing, "
        "flooding, the continuity error (engines.swmm.run.SwmmStepper, run_swmm)",
        versions="pyswmm>=2.0 (2.2.0 locked; swmm-toolkit 0.17.0, SWMM 5.2.4)",
        smoke_case="0.05 m3/s for 900 s into the chain network: 45 m3 enter within "
        "1 percent, nothing floods, the continuity error from the totals is SWMM's "
        "own within 0.01 percent and below 5 percent",
        test=f"{_INTEGRATION}test_swmm_run.py::"
        "test_a_steady_inflow_leaves_by_the_outfall_and_the_water_is_accounted_for",
    ),
    Delegated(
        name="dflowfm_flow",
        library="D-Flow FM, the engine Hydraulik finds (ADR-0015): 2D flow on the "
        "mesh, its boundaries and water balance (engines.dflowfm.run.run_model)",
        versions="DIMRset_2027.01 (the image hydraulik/dflowfm:dimrset_2027.01); "
        "another release is found with a hint",
        smoke_case="a river's discharge into a closed bay for 6 h: the volume the "
        "boundary lets in is the trapezoidal volume of the river within 1 percent "
        "(live)",
        test=f"{_INTEGRATION}test_dflowfm_live.py::"
        "test_a_river_across_the_south_coast_fills_a_closed_bay_from_its_initial_level",
    ),
    Delegated(
        name="gdal_raster",
        library="GDAL through rasterio: resampling, by Hydraulik's choice the average "
        "of finer source cells, bilinear otherwise and the nearest cell for codes; "
        "rasterising; the bounds of a reprojected raster (terrain.grid)",
        versions="rasterio>=1.4 (1.5.2 locked, GDAL 3.12.2 of its wheel)",
        smoke_case="the average resampling of the 2 x 2 block 1, 2, 3, 6 onto one "
        "cell is its mean 3, exactly",
        test=f"{_OFFLINE}test_gdal_averages_a_two_by_two_block_into_its_mean",
    ),
    Delegated(
        name="pyproj_transform",
        library="pyproj: CRS transforms and checks (engines.sfincs.boundary, "
        "model.build, engines.dflowfm.domain, terrain.grid)",
        versions="pyproj>=3.6 (3.8.0 locked, PROJ 9.8.1 of its wheel)",
        smoke_case="19 E 52 N to EPSG:3857 is the closed form of IOGP Guidance Note "
        "7-2, R lambda and R ln tan(pi/4 + phi/2), and to EPSG:2180 the false easting "
        "500000 m, within 1e-6 m",
        test=f"{_OFFLINE}"
        "test_pyproj_gives_the_closed_form_of_web_mercator_and_the_false_easting",
    ),
    Delegated(
        name="shapely_geometry",
        library="Shapely and GeoPandas: geometry, buffers, intersections, validity, "
        "point in polygon (terrain.grid, engines.dflowfm.domain, model.landcover, "
        "engines.dflowfm.mesh)",
        versions="shapely>=2.0 (2.2.0 locked, GEOS 3.14.1), geopandas>=1.0 (1.2.0 "
        "locked)",
        smoke_case="two 2 m squares of EPSG:2180 overlapping by 1 m: areas 4, "
        "intersection 1, union 7, exactly",
        test=f"{_OFFLINE}test_shapely_and_geopandas_give_exact_areas_of_squares_in_"
        "epsg_2180",
    ),
    Delegated(
        name="meshkernel_mesh",
        library="MeshKernel: the base mesh, refinement, bed levels, orthogonality, "
        "connected parts; by Hydraulik's rule the faces whose centre lies in the "
        "domain stay and those a closed loop encloses come back "
        "(engines.dflowfm.mesh.build_mesh)",
        versions="meshkernel>=8.4.1,<9 (8.4.1 locked, MeshKernel 8.4.1)",
        smoke_case="the base mesh of a rectangle of 3 x 2 cells has 6 faces, 12 "
        "nodes and 17 edges on its corners",
        test=f"{_OFFLINE}"
        "test_meshkernel_makes_the_faces_of_a_rectangle_of_three_by_two_cells",
    ),
    Delegated(
        name="hydrolib_model_files",
        library="HYDROLIB-core: the D-Flow FM model files (engines.dflowfm.model, "
        "engines.dflowfm.forcing)",
        versions="hydrolib-core>=1.6.1,<2 (1.6.1 locked)",
        smoke_case="an MDU written with refdate 20261213, tstop 21600 and "
        "uniffrictcoef 0.023 reads back with the same values",
        test=f"{_OFFLINE}test_hydrolib_core_reads_back_the_values_of_an_mdu_it_wrote",
    ),
    Delegated(
        name="netcdf_files",
        library="netCDF4: the NetCDF files (boundary.netcdf, engines.sfincs.results, "
        "engines.dflowfm.results)",
        versions="netcdf4>=1.7 (1.7.5.1.post1 locked, netCDF-C 4.10.1 of its wheel)",
        smoke_case="four float64 values, 0.1 and 1e-300 among them, read back bit "
        "for bit, and a masked value as the fill",
        test=f"{_OFFLINE}test_netcdf4_reads_back_the_values_and_the_fill_it_wrote",
    ),
)
"""Computations delegated to third-party libraries and engines (CMP-1.2).

Each names the range Hydraulik declares and the version ``uv.lock`` holds, one smoke
case with a known answer and the test that holds it; the engines' tests are live,
except SWMM's, whose engine comes with pyswmm.
"""


class FormulaErrors:
    """Hydraulik's exceptions for the standard's refusals and failed results (ERR-1).

    The ``errors`` that :func:`checked_inputs` and :func:`checked_outputs` give the
    reference module.
    """

    def validation(self, message: str, details: dict[str, object]) -> Exception:
        """Return an ``InvalidInputError`` (``validation_error``) with the details."""
        return InvalidInputError(message, details=details)

    def calculation(self, message: str, details: dict[str, object]) -> Exception:
        """Return a ``CalculationError`` (``calculation_error``) with the details."""
        return CalculationError(message, details=details)


ERRORS: Final = FormulaErrors()
"""The :class:`~hydraulik.nogat_formulas.Errors` of Hydraulik (ERR-1)."""


def notice_of(notice: Notice) -> dict[str, Any]:
    """Return a notice of the standard as a notice of Hydraulik's envelope.

    Parameters
    ----------
    notice : Notice
        ``outside_applicability`` (CMP-3.3) or ``unreferenced_formula`` (CMP-5.1).

    Returns
    -------
    dict
        ``level``, ``code`` and ``message`` of an envelope notice (AGI-4.2), and the
        standard's ``details``: the formula, the variable or the constraint, its
        value, range and source.
    """
    return notice.as_dict()


def checked_inputs(
    spec: FormulaSpec, /, **inputs: object
) -> tuple[Values, tuple[dict[str, Any], ...]]:
    """Check the inputs of a formula (CMP-3.1 to CMP-3.3, CMP-4.2, CMP-5.1).

    Parameters
    ----------
    spec : FormulaSpec
        The formula's spec.
    **inputs : object
        Every input of the spec, as the function received it.

    Returns
    -------
    tuple of Values and tuple of dict
        The checked inputs (``float``, ``int``, ``str`` or new ``float64`` arrays)
        and the notices of the result, in the order of the spec
        (:func:`notice_of`).

    Raises
    ------
    InvalidInputError
        If an input is refused (``details.reason`` of the standard).
    """
    values, notices = validate(spec, inputs, errors=ERRORS)
    return values, tuple(notice_of(notice) for notice in notices)


def checked_outputs(
    spec: FormulaSpec,
    outputs: Mapping[str, object],
    inputs: Mapping[str, object] | None = None,
) -> Values:
    """Check the outputs of a formula and record its version (CMP-3.4, CMP-2.8).

    Parameters
    ----------
    spec : FormulaSpec
        The formula's spec.
    outputs : Mapping
        Every output of the spec by name.
    inputs : Mapping, optional
        The checked inputs, needed for an output that copies the gaps of an input.

    Returns
    -------
    Values
        The checked outputs; a value within its boundary tolerance of a bound is
        set to the bound.

    Raises
    ------
    CalculationError
        If an output is not finite or lies beyond its physical range.
    """
    checked = check_outputs(spec, outputs, inputs=inputs, errors=ERRORS)
    record(spec.name, spec.formula_version)
    return checked


def specs() -> tuple[FormulaSpec, ...]:
    """Return the spec of every Tier A formula, module by module.

    Returns
    -------
    tuple of FormulaSpec
        In the order of :data:`FORMULA_MODULES` and of each module's ``SPECS``; a
        module without ``SPECS`` has none.
    """
    found: list[FormulaSpec] = []
    for name in FORMULA_MODULES:
        module = importlib.import_module(name)
        found += cast("tuple[FormulaSpec, ...]", getattr(module, "SPECS", ()))
    return tuple(found)


def tier_b() -> tuple[TierBSpec, ...]:
    """Return the Tier B formulas, module by module (CMP-2.2).

    Returns
    -------
    tuple of TierBSpec
        In the order of :data:`FORMULA_MODULES`; a module without ``TIER_B`` has
        none.
    """
    found: list[TierBSpec] = []
    for name in FORMULA_MODULES:
        module = importlib.import_module(name)
        found += cast("tuple[TierBSpec, ...]", getattr(module, "TIER_B", ()))
    return tuple(found)


def merged_notices(notices: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return one notice per formula, code and subject of many evaluations (CMP-5.1).

    A formula that one run evaluates many times gives the same notice each time; the
    command's result carries it once (``unreferenced_formula`` on every result,
    CMP-5.1).

    Parameters
    ----------
    notices : iterable of mapping
        The notices of the evaluations, in their order.

    Returns
    -------
    list of dict
        The first notice of each formula (``details.formula``), code and subject
        (``details.variable`` or ``details.constraint``), in the order first seen; a
        notice without a formula is kept as it is.
    """
    found: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in notices:
        details = item.get("details") or {}
        formula = details.get("formula")
        if formula is None:
            found.append(item if isinstance(item, dict) else dict(item))
            continue
        subject = details.get("variable") or details.get("constraint") or ""
        key = (str(formula), str(item["code"]), str(subject))
        if key not in seen:
            seen.add(key)
            found.append(dict(item))
    return found
