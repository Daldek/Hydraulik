"""BDOT10k land cover to Manning ``n`` and the curve number on the grid (ADR-0007).

The features of a BDOT10k GeoPackage are painted as classes on a grid finer than the
model, in the order of the mapping (``bdot10k_land_class``): polygons of the land-cover
layers, then the roads (``OT_SKJZ_L``, lines buffered by ``road_buffer``) and last the
buildings (``OT_BUBD_A``, a mask over the classes). The share of each class in a cell of
the model then gives, with the values of the class table (``land_class_values``),

* Manning ``n``: the area-weighted mean of the ``n`` of the classes
  (``landcover_manning_n``);
* the curve number: the area-weighted mean of the ``CN`` of the classes for the soil
  group of the cell, the composite curve number of TR-55 (``landcover_curve_number``).

The painting grid (``painting_subdivision``) is painted tile by tile, so the memory
stays at a few tens of megabytes whatever the size of the model. A tile is a block of
cells of the model; every array of this module is shaped ``(rows, columns)`` with row 0
at the **south**, like the rest of the build. The cells mostly under roofs are raised
by ``building_raise``, and ``unclassified_land`` says when too much of the domain has
no polygon.

Roads are lines in BDOT10k. Those that lie on the ground are painted with the width of
their surface (``SZEROKOSCNAWIERZCHNI``); bridges, tunnels and the conventional lines
that join roads across a crossing are not painted.

The specs of this module are Nogat CMP §2 specs with the status ``unreferenced``: their
values are the project's own, provisional until they are set (ADR-0021, step C4), so
every result that depends on one carries the notice ``unreferenced_formula`` (CMP-5.1).
``docs/FORMULAS.md`` shows their equations, constants, ranges and sources.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from hydraulik._formulas import checked_inputs, checked_outputs, merged_notices
from hydraulik._optional import require
from hydraulik.documents import notice
from hydraulik.engines.sfincs.model import RegularGrid
from hydraulik.exceptions import InputDataError, NotFoundError
from hydraulik.model.classes import (
    BUILDING,
    COVER_VERSION,
    HSG_LETTERS,
    OTHER_VALUES,
    UNCLASSIFIED,
    ClassTable,
    MappingRow,
    load_classes,
    load_mapping,
    normalise,
    shipped_rows,
)
from hydraulik.nogat_formulas import (
    Constant,
    Constraint,
    FormulaSpec,
    Limit,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    Tolerance,
    Values,
    Variable,
)
from hydraulik.terrain.grid import polygon_mask

__all__ = [
    "CLASS_VALUES",
    "CURVE_NUMBER",
    "LAND_CLASS",
    "MANNING",
    "RAISE",
    "ROAD_BUFFER",
    "SPECS",
    "SUBDIVISION",
    "UNCLASSIFIED_LAND",
    "WETLAND_LAYER",
    "CellCurveNumber",
    "CellManning",
    "ClassValues",
    "LandClassOf",
    "LandCoverResult",
    "LandFlag",
    "RaisedCells",
    "RoadBuffer",
    "Subdivision",
    "build_landcover",
    "cell_curve_number",
    "cell_manning_n",
    "class_values",
    "land_class_of",
    "raised_elevation",
    "road_buffer_m",
    "subdivision",
    "unclassified_land",
    "wetland_cells",
]

Float = NDArray[np.float64]
Bool = NDArray[np.bool_]

_TILE_SUBCELLS: Final = 1 << 22
_TILE_CELLS: Final = 1 << 18
_MARGIN_M: Final = 30.0
_WIDTH_FIELD: Final = "SZEROKOSCNAWIERZCHNI"
_POSITION_FIELD: Final = "POLOZENIE"
_ON_GROUND: Final = "na powierzchni gruntu"
_GEOMETRY_FIELD: Final = "CECHAGEOMETRII"
_CONVENTIONAL: Final = "linia umowna"
WETLAND_LAYER: Final = "OT_OIMK_A"
"""The layer of BDOT10k that holds the wetlands (mokradło)."""

# --- sources -------------------------------------------------------------------------

_REPOSITORY = "https://github.com/Daldek/Hydraulik/blob/develop/"
_PROVISIONAL = "the project's own choice, provisional until it is set (ADR-0021, C4)"
_ADR_0007 = (
    "Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into "
    "each cell (2026-10-25)"
)
_ADR_0007_URL = _REPOSITORY + "docs/decisions/0007-land-cover-classes.md"
_ADR_0008 = (
    "Hydraulik ADR-0008: the land cover enters model build through five options, and "
    "roofs are raised only on request"
)
_ADR_0008_URL = _REPOSITORY + "docs/decisions/0008-land-cover-options-of-model-build.md"
_ADR_0021 = (
    "Hydraulik ADR-0021: formulas and their reference corpus, the class tables and "
    "thresholds unreferenced until their values are set (2026-12-13)"
)
_ADR_0021_URL = _REPOSITORY + "docs/decisions/0021-formulas-and-reference-corpus.md"
_LAND_COVER = "Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number"
_LAND_COVER_URL = _REPOSITORY + "docs/LAND_COVER.md"
_TR55 = (
    "USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, "
    "2nd ed. (210-VI-TR-55, June 1986)"
)
_TR55_URL = (
    "http://caee.webhost.utexas.edu/prof/maidment/CE365KSpr15/Docs/TR55Manual.pdf"
)
_NEH630_10 = (
    "USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: "
    "Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004)"
)
_NEH630_10_URL = "https://www.hydrocad.net/neh/630ch10.pdf"
_GUS = (
    "Główny Urząd Statystyczny, Rocznik Statystyczny Rzeczypospolitej Polskiej, dział "
    "Terytorium"
)
_CLASSES_CSV = Source(
    citation="Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv "
    "(ADR-0007)",
    locator="the column manning_n with its basis (TR-55 table 3-1, Kalyanapu et al. "
    "2009), " + _PROVISIONAL + "; the columns cover_layer and cover_value, the row of "
    "cover_cn.csv that gives the curve numbers",
    url=_REPOSITORY + "src/hydraulik/_data/landcover/classes.csv",
)
_COVER_CN = Source(
    citation="Hydrolog, the table cover_cn (its ADR-0086): curve numbers of the land "
    "cover classes of BDOT10k, from TR-55 (1986), tables 2-2a to 2-2c",
    locator=f"version {COVER_VERSION}, copied as "
    "src/hydraulik/_data/landcover/cover_cn.csv (ADR-0022)",
    url="https://github.com/Daldek/Hydrolog/blob/develop/docs/decisions/"
    "0086-the-cover-table-of-bdot10k-as-shared-data.md",
)
_MAPPING_CSV = Source(
    citation="Hydraulik's mapping of BDOT10k to the land classes, "
    "src/hydraulik/_data/landcover/mapping.csv (ADR-0007)",
    locator="a row per layer, attribute value and class, painted in the order of the "
    "file; " + _PROVISIONAL,
    url=_REPOSITORY + "src/hydraulik/_data/landcover/mapping.csv",
)
_TABLE_BOUNDS = Source(
    citation=_ADR_0021,
    locator="Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 "
    "s/m^(1/3); " + _PROVISIONAL,
    url=_ADR_0021_URL,
)
_PAINTER = Source(
    citation=_ADR_0007,
    locator="Options, A: the classes painted on a grid of about 1 m, the accuracy of "
    "BDOT10k (1 to 3 m), and averaged over the area of each cell; " + _PROVISIONAL,
    url=_ADR_0007_URL,
)
_COMPOSITE = Source(
    citation=_TR55,
    locator="figure 2-3, p. 2-10: the composite CN of pervious and connected "
    "impervious "
    "area, the impervious part at CN 98",
    url=_TR55_URL,
)
_SHARES = Source(
    citation=_ADR_0007,
    locator="Decision: the share of each class in a cell is the area of its painted "
    "cells, from none to the whole cell",
    url=_ADR_0007_URL,
)
_TERRAIN = Source(
    citation=_GUS,
    locator="the extreme points of Poland: Rysy 2499 m, the depression at Raczki "
    "Elbląskie -1.8 m",
)
_EARTH = (
    "beyond the Earth's surface: the Challenger Deep about -11000 m, Everest about "
    "8849 m"
)
_LIVE_DX = Source(
    citation="Hydraulik's reference corpus of model build (tests/reference/model) and "
    "ADR-0007",
    locator="cells of 5 m and 100 m; ADR-0007, Context: the cells of a model are 5 to "
    "25 m",
    url=_ADR_0007_URL,
)
_NO_UNIT = (
    "the inputs have no unit (classes, soil groups, a percent): a change of units "
    "changes no input"
)


# --- the class tables -----------------------------------------------------------------

_CLASS_NAMES: Final = tuple(row["class"] for row in shipped_rows("classes.csv"))
_MANNING_MIN: Final = 0.001
_MANNING_MAX: Final = 1.0
_CN_MIN: Final = 30.0
_CN_MAX: Final = 100.0
_ANY: Final = "any"
_WITHOUT: Final = "none"
_MAPPED: Final = {
    (row["layer"], row["value"] or (_WITHOUT if row["field"] else _ANY)): row["class"]
    for row in shipped_rows("mapping.csv")
}
_LAYERS: Final = tuple(dict.fromkeys(layer for layer, _ in _MAPPED))
_VALUES: Final = tuple(dict.fromkeys(value for _, value in _MAPPED))


@cache
def _shipped_table() -> ClassTable:
    """Return the shipped class table, read once."""
    return load_classes()


@dataclass(frozen=True)
class ClassValues:
    """The values of a land class for a soil group (spec ``land_class_values``).

    Attributes
    ----------
    manning_n : float
        Manning ``n`` of the class [s/m^(1/3)].
    curve_number : float
        Curve number of the class for the soil group.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    manning_n: float
    curve_number: float
    notices: tuple[dict[str, Any], ...] = ()


def _groups_in_order(run: Callable[..., Values]) -> None:
    for name in _CLASS_NAMES:
        curve = [
            run(class_name=name, soil_group=group).real("curve_number")
            for group in HSG_LETTERS
        ]
        assert curve == sorted(curve), f"{name}: {curve} falls from group A to D"


CLASS_VALUES: Final = FormulaSpec(
    name="land_class_values",
    title="Manning n and SCS curve number of a land class and soil group, from "
    "Hydraulik's class table",
    function="hydraulik.model.landcover.class_values",
    family="classification",
    equation="(n, CN) = T(class, soil group), T the land-class table classes.csv with "
    "the curve numbers of cover_cn.csv",
    latex=r"(n, CN) = T(\text{class}, \text{HSG})",
    variables=(
        Variable(
            name="class_name",
            symbol=r"\text{class}",
            unit="-",
            kind="choice",
            description="A land class of the table.",
            choices=_CLASS_NAMES,
        ),
        Variable(
            name="soil_group",
            symbol=r"\text{HSG}",
            unit="-",
            kind="choice",
            description="Hydrologic soil group.",
            choices=HSG_LETTERS,
        ),
    ),
    outputs=(
        Output(
            name="manning_n",
            unit="s/m^(1/3)",
            symbol="n",
            description="Manning n of the class for shallow overland flow.",
            physical=Range(low=_MANNING_MIN, high=_MANNING_MAX, source=_TABLE_BOUNDS),
        ),
        Output(
            name="curve_number",
            unit="-",
            symbol="CN",
            description="Curve number of the class for the soil group, ARC II.",
            physical=Range(low=_CN_MIN, high=_CN_MAX),
        ),
    ),
    sources=(
        _CLASSES_CSV,
        _COVER_CN,
        Source(
            citation=_ADR_0007,
            locator="Decision: the tables ship with the package; a --classes-file file "
            "replaces values and never adds classes",
            url=_ADR_0007_URL,
        ),
        Source(
            citation=_LAND_COVER, locator="The classes, Sources", url=_LAND_COVER_URL
        ),
    ),
    constants=(
        Constant(
            name="manning_n_min",
            value=_MANNING_MIN,
            unit="s/m^(1/3)",
            source=_TABLE_BOUNDS,
        ),
        Constant(
            name="manning_n_max",
            value=_MANNING_MAX,
            unit="s/m^(1/3)",
            source=_TABLE_BOUNDS,
        ),
        Constant(
            name="curve_number_min",
            value=_CN_MIN,
            unit="-",
            source=Source(
                citation=_TR55,
                locator="table 2-2c, footnote 4, p. 2-7: actual curve number is less "
                "than 30; use CN = 30 for runoff computations",
                url=_TR55_URL,
            ),
        ),
        Constant(
            name="curve_number_max",
            value=_CN_MAX,
            unit="-",
            source=Source(
                citation=_NEH630_10,
                locator="table 10-1, p. 10-6: CN 100 is S = 0",
                url=_NEH630_10_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="no_dimensional_input",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT),
            ),
        ),
        limits=(
            Limit(
                name="groups_in_order",
                text="CN does not fall from group A to D in any class",
                check=_groups_in_order,
            ),
        ),
    ),
    validation="none: n are literature values for shallow overland flow, chosen per "
    "class by Hydraulik (ADR-0007), and CN those of Hydrolog's table; neither is "
    "calibrated for Polish catchments",
    formula_version=2,
    status="unreferenced",
    conventions=(
        (
            "n for shallow overland flow, several times that of channel and floodplain "
            "tables (docs/LAND_COVER.md)"
        ),
        "CN of the antecedent runoff condition II, Ia = 0.2 S, as TR-55 tables them",
        (
            "a --classes-file file replaces values of the table; model build takes the "
            "shipped value of every value it does not replace"
        ),
        (
            "every table, the shipped one and a --classes-file file, keeps n from "
            "manning_n_min to manning_n_max and CN from curve_number_min to "
            "curve_number_max, not decreasing from group A to D (model/classes.py, "
            "reason invalid_classes_table)"
        ),
        "the class unclassified, land that no polygon covers, has the values of grass",
        (
            "roofs and roads are painted over the plots with the curve numbers of a "
            "paved or an unpaved square, although the curve number of a built-up plot "
            "already counts its impervious part (docs/LAND_COVER.md)"
        ),
    ),
    assumptions=(
        (
            "the values of a class fit Polish land of that class; nobody has reviewed "
            "or "
            "calibrated them (docs/LAND_COVER.md)"
        ),
    ),
    no_traps_reason="a lookup of categorical keys: no numeric class limit and no "
    "series",
)


def class_values(class_name: str, soil_group: str) -> ClassValues:
    """Return the Manning n and curve number of a land class, spec land_class_values.

    Parameters
    ----------
    class_name : str
        A class of the shipped table.
    soil_group : {"A", "B", "C", "D"}
        Hydrologic soil group.

    Returns
    -------
    ClassValues
        The values of the shipped table and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the class or the soil group is unknown (reason ``invalid_choice``).
    """
    x, notices = checked_inputs(
        CLASS_VALUES, class_name=class_name, soil_group=soil_group
    )
    table = _shipped_table()
    item = table.classes[table.index(x.choice("class_name"))]
    curve = item.curve_numbers[HSG_LETTERS.index(x.choice("soil_group"))]
    out = checked_outputs(
        CLASS_VALUES, {"manning_n": item.manning_n, "curve_number": curve}
    )
    return ClassValues(out.real("manning_n"), out.real("curve_number"), notices)


@dataclass(frozen=True)
class LandClassOf:
    """The class of a BDOT10k feature (spec ``bdot10k_land_class``).

    Attributes
    ----------
    land_class : str
        The class of the table.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    land_class: str
    notices: tuple[dict[str, Any], ...] = ()


def _every_row(run: Callable[..., Values]) -> None:
    for (layer, value), land_class in _MAPPED.items():
        found = run(layer=layer, value=value).choice("land_class")
        assert found == land_class, f"{layer} {value}: {found}, not {land_class}"


LAND_CLASS: Final = FormulaSpec(
    name="bdot10k_land_class",
    title="Land class of a BDOT10k feature from its layer and attribute value",
    function="hydraulik.model.landcover.land_class_of",
    family="classification",
    equation="class = M(layer, value), M the mapping table mapping.csv",
    latex=r"\text{class} = M(\text{layer}, \text{value})",
    variables=(
        Variable(
            name="layer",
            symbol=r"\text{layer}",
            unit="-",
            kind="choice",
            description="The layer of the BDOT10k GeoPackage.",
            choices=_LAYERS,
        ),
        Variable(
            name="value",
            symbol=r"\text{value}",
            unit="-",
            kind="choice",
            description="The value of the layer's attribute in the mapping: any for "
            "a layer whose features are all one class, * for every value the other "
            "rows of the layer do not name, none for a feature without the attribute.",
            choices=_VALUES,
        ),
    ),
    outputs=(
        Output(
            name="land_class",
            unit="-",
            kind="choice",
            description="The class of the table.",
            choices=_CLASS_NAMES,
        ),
    ),
    sources=(
        _MAPPING_CSV,
        Source(
            citation=_ADR_0007,
            locator="Context: the classification list of GUGiK is the reference; "
            "Decision: the rows are painted in order",
            url=_ADR_0007_URL,
        ),
        Source(citation=_LAND_COVER, locator="The mapping", url=_LAND_COVER_URL),
    ),
    constraints=(
        Constraint(
            name="row_in_mapping",
            cls="precondition",
            check=lambda x: (x.choice("layer"), x.choice("value")) in _MAPPED,
            text="the mapping has a row of the layer and the value",
            source=_MAPPING_CSV,
            satisfied={"layer": "OT_PTTR_A", "value": "roślinność trawiasta"},
            violated={"layer": "OT_PTWP_A", "value": "żwir"},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="no_dimensional_input",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT),
            ),
        ),
        limits=(
            Limit(
                name="every_row",
                text="each row of the mapping gives its class",
                check=_every_row,
            ),
        ),
    ),
    validation="none: Hydraulik's reading of the BDOT10k classification (ADR-0007), "
    "checked against no land survey",
    formula_version=2,
    status="unreferenced",
    conventions=(
        (
            "attribute values compare in Unicode NFC, case-folded, runs of white space "
            "as "
            "one space"
        ),
        (
            "a feature is painted by every row it matches, in the order of the file: a "
            "later row lies over an earlier one, the buildings last as a mask of roofs"
        ),
        (
            "a value that no row of its layer names, where the layer has no * row, is "
            "not "
            "painted and is reported (landcover_unmapped)"
        ),
        "land that no feature covers is the class unclassified",
    ),
    no_traps_reason="a lookup of categorical keys: no numeric class limit and no "
    "series",
    base={"layer": "OT_PTWP_A", "value": _ANY},
)


def land_class_of(layer: str, value: str) -> LandClassOf:
    """Return the land class of a feature of the land cover, spec bdot10k_land_class.

    Parameters
    ----------
    layer : str
        The layer of the feature.
    value : str
        The value of its attribute as the mapping writes it, ``any`` for a layer
        without one, ``*`` for the other values, ``none`` for a feature without the
        attribute.

    Returns
    -------
    LandClassOf
        The class and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the layer or the value is unknown (reason ``invalid_choice``) or the
        mapping has no such row (``precondition_failed``).
    """
    x, notices = checked_inputs(LAND_CLASS, layer=layer, value=value)
    found = _MAPPED[(x.choice("layer"), x.choice("value"))]
    out = checked_outputs(LAND_CLASS, {"land_class": found})
    return LandClassOf(out.choice("land_class"), notices)


# --- the painting grid and the roads --------------------------------------------------


@dataclass(frozen=True)
class Subdivision:
    """The painting grid of a cell (spec ``painting_subdivision``).

    Attributes
    ----------
    subdivision : int
        Cells of the painting grid along a side of a cell of the model.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    subdivision: int
    notices: tuple[dict[str, Any], ...] = ()


def _rounding(run: Callable[..., Values]) -> None:
    for dx_m, wanted in (
        (0.5, 1),
        (1.0, 1),
        (2.4, 2),
        (2.5, 2),
        (3.5, 4),
        (5.0, 5),
        (10.5, 10),
        (25.0, 10),
    ):
        found = run(dx_m=dx_m).integer("subdivision")
        assert found == wanted, f"dx {dx_m} m gives {found}, not {wanted}"


SUBDIVISION: Final = FormulaSpec(
    name="painting_subdivision",
    title="Cells of the painting grid of the land cover along a side of a cell of the "
    "model",
    function="hydraulik.model.landcover.subdivision",
    family="classification",
    equation="k = min(k_max, max(1, round(dx / c))), half to even",
    latex=r"k = \min\left(k_{max}, \max\left(1, \operatorname{round}(dx / c)\right)"
    r"\right)",
    variables=(
        Variable(
            name="dx_m",
            symbol="dx",
            unit="m",
            description="Cell size of the model.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=10000.0,
                test_reason="ten kilometres, coarser than any grid of a flood model",
            ),
            applicability="unstated",
            typical=Range(low=1.0, high=100.0, source=_LIVE_DX),
        ),
    ),
    outputs=(
        Output(
            name="subdivision",
            unit="-",
            kind="integer",
            symbol="k",
            description="Cells of the painting grid along a side of a cell.",
            physical=Range(low=1.0, high=10.0),
        ),
    ),
    sources=(
        _PAINTER,
        Source(citation=_LAND_COVER, locator="Method, 1", url=_LAND_COVER_URL),
    ),
    constants=(
        Constant(
            name="painting_cell",
            value=1.0,
            unit="m",
            symbol="c",
            source=_PAINTER,
        ),
        Constant(
            name="max_subdivision",
            value=10.0,
            unit="-",
            symbol="k_{max}",
            source=Source(
                citation=_LAND_COVER,
                locator="Method, 1: at most ten painting cells to a side of a cell; "
                + _PROVISIONAL,
                url=_LAND_COVER_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="none_generic",
                inputs={},
                outputs={},
                tolerance=Tolerance(
                    abs=0.0,
                    reason="the count rounds dx by a painting cell in metres, a "
                    "constant that a change of units converts with dx; the generic "
                    "check compares no integer (limit rounding does)",
                ),
            ),
        ),
        limits=(
            Limit(
                name="rounding",
                text="dx of 2.5 and 3.5 m round half to even (2 and 4), at least one "
                "and at most k_max cells",
                check=_rounding,
            ),
        ),
    ),
    validation="none: the painting cell matches the accuracy of BDOT10k (ADR-0007); "
    "a finer grid gives the same shares at that accuracy",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "round half to even (Python's round): a cell of 2.5 m has two painting "
            "cells "
            "to a side"
        ),
        (
            "the painting cell is dx / k, about the painting cell c, never finer than "
            "dx "
            "/ k_max"
        ),
    ),
    traps={
        "class_limit": "limit rounding: dx of 2.5 and 3.5 m, exactly half a painting "
        "cell over a whole number, and 10.5 m beyond k_max",
    },
)


def subdivision(dx_m: float) -> Subdivision:
    """Return the painting cells along a side of a cell, spec painting_subdivision.

    Parameters
    ----------
    dx_m : float
        Cell size of the model [m].

    Returns
    -------
    Subdivision
        The number of painting cells along a side of a cell and the notice of the
        spec.

    Raises
    ------
    InvalidInputError
        If the cell size is refused by the spec.
    """
    x, notices = checked_inputs(SUBDIVISION, dx_m=dx_m)
    cells = round(x.real("dx_m") / SUBDIVISION.constant("painting_cell"))
    count = max(1, min(int(SUBDIVISION.constant("max_subdivision")), cells))
    out = checked_outputs(SUBDIVISION, {"subdivision": count})
    return Subdivision(out.integer("subdivision"), notices)


@dataclass(frozen=True)
class RoadBuffer:
    """The buffers of the road lines (spec ``road_buffer``).

    Attributes
    ----------
    buffer_m : numpy.ndarray
        Distance each line is buffered by [m], half the width of its surface.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    buffer_m: Float
    notices: tuple[dict[str, Any], ...] = ()


ROAD_BUFFER: Final = FormulaSpec(
    name="road_buffer",
    title="Distance by which a BDOT10k road line is buffered: half the width of its "
    "surface",
    function="hydraulik.model.landcover.road_buffer_m",
    family="empirical",
    equation="b = w / 2, w = w_0 where BDOT10k gives no width",
    latex=r"b = \frac{w}{2}, \quad w = w_0 \text{ without a width}",
    variables=(
        Variable(
            name="surface_width_m",
            symbol="w",
            unit="m",
            kind="real_array",
            description="Width of the surface of each road (SZEROKOSCNAWIERZCHNI), a "
            "gap where BDOT10k gives none.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=100.0,
                test_reason="a hundred metres, wider than the surface of any road",
            ),
            applicability="unstated",
            typical=Range(
                low=2.0,
                high=5.0,
                source=Source(
                    citation="Hydraulik's tests of the land cover "
                    "(tests/unit/test_landcover.py) and ADR-0007",
                    locator="roads of 2 and 4 m, and the width w_0 that a road "
                    "without one gets",
                ),
            ),
            gaps_allowed=True,
            min_length=0,
        ),
    ),
    outputs=(
        Output(
            name="buffer_m",
            unit="m",
            symbol="b",
            kind="real_array",
            description="Distance each line is buffered by, flat at its ends.",
            physical=Range(low=0.0),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0007,
            locator="Decision: roads on the ground are buffered by half the width of "
            "their surface, 5 m where it is missing",
            url=_ADR_0007_URL,
        ),
        Source(citation=_LAND_COVER, locator="Method, 2", url=_LAND_COVER_URL),
    ),
    constants=(
        Constant(
            name="default_width",
            value=5.0,
            unit="m",
            symbol="w_0",
            source=Source(
                citation=_ADR_0007,
                locator="Decision: 5 m where the width is missing; " + _PROVISIONAL,
                url=_ADR_0007_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="measured_widths",
                inputs={"surface_width_m": 1},
                outputs={"buffer_m": 1},
                tolerance=Tolerance(
                    abs=1e-300,
                    reason="a power of two scales half a width exactly, but for "
                    "subnormal widths; a gap takes "
                    "w_0, which the drawn widths, without gaps, never need",
                ),
            ),
        ),
        limits=(
            Limit(
                name="gap_takes_the_default",
                text="a road without a width is buffered by half of w_0",
                inputs={"surface_width_m": [math.nan, 4.0]},
                expected={"buffer_m": [2.5, 2.0]},
                tolerance=Tolerance(abs=0.0, reason="halves of 5 and 4 are exact"),
            ),
        ),
    ),
    validation="none: the width of the surface is the paved width of BDOT10k; "
    "nobody has compared the painted roads with a survey",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "a width that BDOT10k leaves empty, writes as zero or negative, or that is "
            "no number is a gap"
        ),
        (
            "only roads on the ground are buffered: bridges, tunnels and the "
            "conventional "
            "lines of crossings are not painted"
        ),
        "the buffer is flat at the ends of a line",
    ),
    no_traps_reason="half a width or of w_0: no denominator, root, logarithm or "
    "exponential; a gap takes w_0 (limit gap_takes_the_default)",
)


def road_buffer_m(surface_width_m: Float) -> RoadBuffer:
    """Return the distance each road line is buffered by, spec road_buffer.

    Parameters
    ----------
    surface_width_m : numpy.ndarray
        Width of the surface of each road [m], NaN where the database gives
        none.

    Returns
    -------
    RoadBuffer
        The buffer of each line [m] and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If a width is refused by the spec.
    """
    x, notices = checked_inputs(ROAD_BUFFER, surface_width_m=surface_width_m)
    width = x.array("surface_width_m")
    used = np.where(np.isnan(width), ROAD_BUFFER.constant("default_width"), width)
    out = checked_outputs(ROAD_BUFFER, {"buffer_m": used / 2.0})
    return RoadBuffer(out.array("buffer_m"), notices)


# --- the values of the cells ----------------------------------------------------------

_SHARE_TOLERANCE: Final = 1e-9
_SHARE_SUM = Source(
    citation="Hydraulik's painter of the land cover, hydraulik.model.landcover",
    locator="the shares are the painted cells of each class over their number: their "
    "sum is one up to the rounding of the quotients, far below 1e-9",
)
_CLASS_N = Range(
    low=0.0,
    low_inclusive=False,
    test_high=8.0,
    test_reason="ten times the largest n of TR-55 table 3-1 (woods, dense underbrush, "
    "0.80)",
)
_TYPICAL_N = Range(
    low=0.011,
    high=0.40,
    source=Source(
        citation=_CLASSES_CSV.citation,
        locator="manning_n: 0.011 (smooth surfaces, roofs, roads) to 0.40 (forest, "
        "shrubs)",
        url=_CLASSES_CSV.url,
    ),
)
_SHARE = Range(low=0.0, high=1.0)


def _share_sum(share: Float, roof: Float | None = None) -> bool:
    """Whether the shares of each cell add up to one, within the tolerance."""
    total = share.sum(axis=0)
    if roof is not None:
        total = total + roof
    return bool(np.all(np.abs(total - 1.0) <= _SHARE_TOLERANCE))


def _manning_shares(x: Values) -> bool:
    share, roof = x.array("class_share"), x.array("roof_share")
    if roof.shape != share.shape[1:]:
        return True  # the precondition one_share_per_cell refuses it
    return _share_sum(share, roof)


@dataclass(frozen=True)
class CellManning:
    """The Manning n of the cells (spec ``landcover_manning_n``).

    Attributes
    ----------
    manning_n : numpy.ndarray
        Manning ``n`` of each cell [s/m^(1/3)].
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    manning_n: Float
    notices: tuple[dict[str, Any], ...] = ()


_MANNING_BASE: Final[dict[str, object]] = {
    "class_share": [[0.5, 0.25], [0.25, 0.0], [0.0, 0.25]],
    "roof_share": [0.25, 0.5],
    "class_manning_n": [0.15, 0.40, 0.035],
    "roof_manning_n": 0.011,
}


MANNING: Final = FormulaSpec(
    name="landcover_manning_n",
    title="Manning n of a cell of the model: the area-weighted mean of its land "
    "classes",
    function="hydraulik.model.landcover.cell_manning_n",
    family="index",
    equation="n = sum_c s_c n_c + r n_roof",
    latex=r"n = \sum_c s_c\, n_c + r\, n_{roof}",
    variables=(
        Variable(
            name="class_share",
            symbol="s_c",
            unit="-",
            kind="real_array",
            dims=2,
            description="Share of the cell of each class (rows) in each cell "
            "(columns): free of roofs where the roofs count, all of it where not.",
            physical=_SHARE,
            applicability="unstated",
            typical=Range(low=0.0, high=1.0, source=_SHARES),
        ),
        Variable(
            name="roof_share",
            symbol="r",
            unit="-",
            kind="real_array",
            description="Share of each cell under roofs where the roofs count, zero "
            "where not.",
            physical=_SHARE,
            applicability="unstated",
            typical=Range(low=0.0, high=1.0, source=_SHARES),
        ),
        Variable(
            name="class_manning_n",
            symbol="n_c",
            unit="s/m^(1/3)",
            kind="real_array",
            description="Manning n of each class (land_class_values, --classes-file).",
            physical=_CLASS_N,
            applicability="unstated",
            typical=_TYPICAL_N,
        ),
        Variable(
            name="roof_manning_n",
            symbol="n_{roof}",
            unit="s/m^(1/3)",
            description="Manning n of the class building.",
            physical=_CLASS_N,
            applicability="unstated",
            typical=_TYPICAL_N,
        ),
    ),
    outputs=(
        Output(
            name="manning_n",
            unit="s/m^(1/3)",
            symbol="n",
            kind="real_array",
            description="Manning n of each cell.",
            physical=Range(low=0.0, low_inclusive=False),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0007,
            locator="Decision: Manning n is the area-weighted mean; buildings change n "
            "only where they are raised; " + _PROVISIONAL,
            url=_ADR_0007_URL,
        ),
        Source(citation=_LAND_COVER, locator="Method, 3 and 4", url=_LAND_COVER_URL),
    ),
    constraints=(
        Constraint(
            name="one_value_per_class",
            cls="precondition",
            check=lambda x: (
                x.array("class_share").shape[0] == x.array("class_manning_n").shape[0]
            ),
            text="a row of shares and an n for every class",
            source=_SHARES,
            satisfied={"class_manning_n": [0.15, 0.40, 0.035]},
            violated={"class_manning_n": [0.15, 0.40]},
        ),
        Constraint(
            name="one_share_per_cell",
            cls="precondition",
            check=lambda x: (
                x.array("class_share").shape[1:] == x.array("roof_share").shape
            ),
            text="a column of shares and a roof share for every cell",
            source=_SHARES,
            satisfied={"roof_share": [0.25, 0.5]},
            violated={"roof_share": [0.25, 0.5, 0.0]},
        ),
        Constraint(
            name="shares_add_up_to_one",
            cls="physical",
            check=_manning_shares,
            text="sum_c s_c + r = 1 in every cell, within 1e-9",
            source=_SHARE_SUM,
            satisfied={"roof_share": [0.25, 0.5]},
            violated={"roof_share": [0.25, 0.75]},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="roughness",
                inputs={"class_manning_n": 1, "roof_manning_n": 1},
                outputs={"manning_n": 1},
                tolerance=Tolerance(
                    abs=1e-300,
                    reason="a power of two scales every product and their sum "
                    "exactly in binary, but for subnormal products",
                ),
            ),
        ),
        limits=(
            Limit(
                name="one_class",
                text="a cell wholly of one class gets its n",
                inputs={
                    "class_share": [[0.0], [1.0], [0.0]],
                    "roof_share": [0.0],
                },
                expected={"manning_n": [0.40]},
                tolerance=Tolerance(abs=0.0, reason="one times n is exact"),
            ),
            Limit(
                name="under_a_roof",
                text="a cell wholly under a roof that counts gets the n of the roof",
                inputs={
                    "class_share": [[0.0], [0.0], [0.0]],
                    "roof_share": [1.0],
                },
                expected={"manning_n": [0.011]},
                tolerance=Tolerance(abs=0.0, reason="one times n is exact"),
            ),
        ),
    ),
    validation="none: the area weighting is Hydraulik's choice (ADR-0007), compared "
    "with no observed flow",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "the roofs count only where the buildings are raised (--building-raise-m "
            "above "
            "zero): then s_c are the shares free of roofs and r the share under them; "
            "otherwise r = 0 and s_c are the shares of the classes under and beside "
            "the "
            "roofs"
        ),
        "the shares are those of the painting grid (painting_subdivision)",
    ),
    assumptions=(
        (
            "the n of a cell of mixed land is the mean of the n of its classes "
            "weighted by "
            "their area"
        ),
    ),
    no_traps_reason="one product per class, at most the classes of the table, with "
    "shares that add up to one: no denominator, root or exponential, no gap and no "
    "long sum",
    base=_MANNING_BASE,
)


def cell_manning_n(
    class_share: Float,
    roof_share: Float,
    class_manning_n: Float,
    roof_manning_n: float,
) -> CellManning:
    """Return the Manning n of each cell, spec landcover_manning_n.

    Parameters
    ----------
    class_share : numpy.ndarray
        Share of each class (rows) in each cell (columns).
    roof_share : numpy.ndarray
        Share of each cell under roofs that count.
    class_manning_n : numpy.ndarray
        Manning n of each class.
    roof_manning_n : float
        Manning n of the roofs.

    Returns
    -------
    CellManning
        The n of each cell and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(
        MANNING,
        class_share=class_share,
        roof_share=roof_share,
        class_manning_n=class_manning_n,
        roof_manning_n=roof_manning_n,
    )
    weighted = np.tensordot(x.array("class_manning_n"), x.array("class_share"), axes=1)
    roofs = x.array("roof_share") * x.real("roof_manning_n")
    out = checked_outputs(MANNING, {"manning_n": weighted + roofs})
    return CellManning(out.array("manning_n"), notices)


@dataclass(frozen=True)
class CellCurveNumber:
    """The curve number of the cells (spec ``landcover_curve_number``).

    Attributes
    ----------
    curve_number : numpy.ndarray
        Curve number of each cell; NaN where its soil group is unknown.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    curve_number: Float
    notices: tuple[dict[str, Any], ...] = ()


def _curve_shares(x: Values) -> bool:
    return _share_sum(x.array("class_share"))


def _whole_groups(x: Values) -> bool:
    group = x.array("soil_group")
    known = group[~np.isnan(group)]
    return bool(np.all(known == np.floor(known)))


_CURVE_BASE: Final[dict[str, object]] = {
    "class_share": [[0.5, 0.25], [0.25, 0.25], [0.25, 0.5]],
    "class_curve_number": [
        [49.0, 69.0, 79.0, 84.0],
        [30.0, 55.0, 70.0, 77.0],
        [98.0, 98.0, 98.0, 98.0],
    ],
    "soil_group": [1.0, 3.0],
}


CURVE_NUMBER: Final = FormulaSpec(
    name="landcover_curve_number",
    title="Curve number of a cell of the model: the composite of its land classes for "
    "its soil group",
    function="hydraulik.model.landcover.cell_curve_number",
    family="index",
    equation="CN = sum_c s_c CN_c(g), g the soil group of the cell",
    latex=r"CN = \sum_c s_c\, CN_c(g)",
    variables=(
        Variable(
            name="class_share",
            symbol="s_c",
            unit="-",
            kind="real_array",
            dims=2,
            description="Share of each class (rows) in each cell (columns), the roofs "
            "at the class building.",
            physical=_SHARE,
            applicability="unstated",
            typical=Range(low=0.0, high=1.0, source=_SHARES),
        ),
        Variable(
            name="class_curve_number",
            symbol="CN_c",
            unit="-",
            kind="real_array",
            dims=2,
            description="Curve number of each class (rows) for the soil groups A to D "
            "(columns), land_class_values or --classes-file.",
            physical=Range(
                low=0.0,
                high=100.0,
                low_inclusive=False,
                source=Source(
                    citation=_NEH630_10,
                    locator="table 10-1, p. 10-6: from CN 100, S = 0, to CN 0, S "
                    "infinite",
                    url=_NEH630_10_URL,
                ),
            ),
            applicability="unstated",
            typical=Range(
                low=30.0,
                high=98.0,
                source=Source(
                    citation=_CLASSES_CSV.citation,
                    locator="cn_a to cn_d: 30 (forest on group A) to 98 (water, roofs, "
                    "paved roads)",
                    url=_CLASSES_CSV.url,
                ),
            ),
        ),
        Variable(
            name="soil_group",
            symbol="g",
            unit="-",
            kind="real_array",
            description="Soil group of each cell, 0 for A to 3 for D, a gap where it "
            "is "
            "unknown.",
            physical=Range(low=0.0, high=3.0),
            applicability="unstated",
            typical=Range(
                low=0.0,
                high=3.0,
                source=Source(
                    citation=_LAND_COVER,
                    locator="Method, 4: the soil group of the nearest cell of the HSG "
                    "raster (1 A to 4 D, 0 no data), or the default group",
                    url=_LAND_COVER_URL,
                ),
            ),
            gaps_allowed=True,
        ),
    ),
    outputs=(
        Output(
            name="curve_number",
            unit="-",
            symbol="CN",
            kind="real_array",
            description="Curve number of each cell; a gap where its soil group is "
            "unknown.",
            physical=Range(low=0.0, high=100.0, low_inclusive=False),
            gaps_allowed=True,
            gaps_from="soil_group",
        ),
    ),
    sources=(
        _COMPOSITE,
        Source(
            citation=_ADR_0007,
            locator="Decision: the curve number is the area-weighted mean for the soil "
            "group of the cell (TR-55 composite curve number); " + _PROVISIONAL,
            url=_ADR_0007_URL,
        ),
        Source(citation=_LAND_COVER, locator="Method, 4", url=_LAND_COVER_URL),
    ),
    constraints=(
        Constraint(
            name="four_soil_groups",
            cls="precondition",
            check=lambda x: x.array("class_curve_number").shape[1:] == (4,),
            text="a curve number for each of the soil groups A to D",
            source=_COMPOSITE,
            satisfied={"class_curve_number": _CURVE_BASE["class_curve_number"]},
            violated={"class_curve_number": [[49.0, 69.0], [30.0, 55.0], [98.0, 98.0]]},
        ),
        Constraint(
            name="one_row_per_class",
            cls="precondition",
            check=lambda x: (
                x.array("class_share").shape[0]
                == x.array("class_curve_number").shape[0]
            ),
            text="a row of shares and of curve numbers for every class",
            source=_SHARES,
            satisfied={"class_curve_number": _CURVE_BASE["class_curve_number"]},
            violated={"class_curve_number": [[49.0, 69.0, 79.0, 84.0]]},
        ),
        Constraint(
            name="one_group_per_cell",
            cls="precondition",
            check=lambda x: (
                x.array("class_share").shape[1:] == x.array("soil_group").shape
            ),
            text="a column of shares and a soil group for every cell",
            source=_SHARES,
            satisfied={"soil_group": [1.0, 3.0]},
            violated={"soil_group": [1.0, 3.0, 2.0]},
        ),
        Constraint(
            name="whole_soil_groups",
            cls="physical",
            check=_whole_groups,
            text="every soil group is a whole number",
            source=Source(
                citation=_LAND_COVER,
                locator="Method, 4: the soil groups A, B, C and D",
                url=_LAND_COVER_URL,
            ),
            satisfied={"soil_group": [1.0, 3.0]},
            violated={"soil_group": [1.5, 3.0]},
        ),
        Constraint(
            name="shares_add_up_to_one",
            cls="physical",
            check=_curve_shares,
            text="sum_c s_c = 1 in every cell, within 1e-9",
            source=_SHARE_SUM,
            satisfied={"class_share": _CURVE_BASE["class_share"]},
            violated={"class_share": [[0.5, 0.25], [0.25, 0.25], [0.5, 0.5]]},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="curve_numbers",
                inputs={"class_curve_number": 1},
                outputs={"curve_number": 1},
                tolerance=Tolerance(
                    abs=1e-300,
                    reason="a power of two scales every product and their sum "
                    "exactly in binary, but for subnormal products",
                ),
            ),
        ),
        limits=(
            Limit(
                name="one_class",
                text="a cell wholly of one class gets its curve number for the soil "
                "group of the cell",
                inputs={"class_share": [[1.0], [0.0], [0.0]], "soil_group": [2.0]},
                expected={"curve_number": [79.0]},
                tolerance=Tolerance(abs=0.0, reason="one times CN is exact"),
            ),
            Limit(
                name="unknown_group",
                text="a cell without a soil group has no curve number",
                inputs={"class_share": [[1.0], [0.0], [0.0]], "soil_group": [math.nan]},
                expected={"curve_number": [math.nan]},
                tolerance=Tolerance(abs=0.0, reason="a gap stays a gap"),
            ),
        ),
    ),
    validation="none: TR-55 (figure 2-3) composes the CN of a plot from its pervious "
    "and impervious parts; its use for the painted classes of a cell is Hydraulik's "
    "(ADR-0007), compared with no observed runoff",
    formula_version=1,
    status="unreferenced",
    conventions=(
        (
            "the roofs count at the class building whether or not the buildings are "
            "raised: a roof sheds the rain either way"
        ),
        (
            "the soil group of a cell is that of the nearest cell of the HSG raster, "
            "or "
            "--default-hsg where it has none; a cell without one has no curve number, "
            "so "
            "no infiltration (scs_retention)"
        ),
        "the shares are those of the painting grid (painting_subdivision)",
    ),
    assumptions=(
        (
            "the curve number of a cell of mixed land is the mean of the curve numbers "
            "of "
            "its classes weighted by their area, every impervious part connected"
        ),
    ),
    traps={
        "gap_propagation": "limit unknown_group and type case soil_group-nan_element: "
        "a gap of the soil group is a gap of the curve number, and of nothing else",
    },
    base=_CURVE_BASE,
)


def cell_curve_number(
    class_share: Float, class_curve_number: Float, soil_group: Float
) -> CellCurveNumber:
    """Return the curve number of each cell, spec landcover_curve_number.

    Parameters
    ----------
    class_share : numpy.ndarray
        Share of each class (rows) in each cell (columns).
    class_curve_number : numpy.ndarray
        Curve number of each class (rows) for the soil groups A to D (columns).
    soil_group : numpy.ndarray
        Soil group of each cell, its position among A to D; NaN where unknown.

    Returns
    -------
    CellCurveNumber
        The curve number of each cell and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(
        CURVE_NUMBER,
        class_share=class_share,
        class_curve_number=class_curve_number,
        soil_group=soil_group,
    )
    share, table = x.array("class_share"), x.array("class_curve_number")
    group = x.array("soil_group")
    known = ~np.isnan(group)
    column = np.where(known, group, 0.0).astype(np.intp)
    total = np.zeros(group.shape)
    for code in range(share.shape[0]):
        if share[code].any():
            total += share[code] * table[code][column]
    out = checked_outputs(
        CURVE_NUMBER, {"curve_number": np.where(known, total, np.nan)}, inputs=x
    )
    return CellCurveNumber(out.array("curve_number"), notices)


# --- the roofs and the unclassified land ----------------------------------------------


@dataclass(frozen=True)
class RaisedCells:
    """The cells raised under roofs (spec ``building_raise``).

    Attributes
    ----------
    raised_elevation_m : numpy.ndarray
        Elevation of each cell [m], raised where it is mostly under roofs.
    roof_cells : int
        The cells mostly under roofs.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    raised_elevation_m: Float
    roof_cells: int
    notices: tuple[dict[str, Any], ...] = ()


def _half_under_roofs(run: Callable[..., Values]) -> None:
    below = math.nextafter(0.5, 0.0)
    out = run(elevation_m=[1.0, 1.0], roof_share=[0.5, below], raise_m=3.0)
    assert out.array("raised_elevation_m").tolist() == [4.0, 1.0], "share 0.5 raised"
    assert out.integer("roof_cells") == 1, "one cell half under roofs"
    still = run(elevation_m=[1.0, 1.0], roof_share=[1.0, 0.5], raise_m=0.0)
    assert still.array("raised_elevation_m").tolist() == [1.0, 1.0], "no raise of 0"
    assert still.integer("roof_cells") == 2, "two cells counted with no raise"


RAISE: Final = FormulaSpec(
    name="building_raise",
    title="Elevation of the cells of the model that lie mostly under roofs, raised by "
    "--building-raise-m",
    function="hydraulik.model.landcover.raised_elevation",
    family="classification",
    equation="z' = z + h where r >= r_b, else z' = z",
    latex=r"z' = \begin{cases} z + h & r \ge r_b \\ z & r < r_b \end{cases}",
    variables=(
        Variable(
            name="elevation_m",
            symbol="z",
            unit="m",
            kind="real_array",
            description="Elevation of each cell of the domain.",
            physical=Range(test_low=-11000.0, test_high=9000.0, test_reason=_EARTH),
            applicability="unstated",
            typical=Range(low=-2.0, high=2500.0, source=_TERRAIN),
        ),
        Variable(
            name="roof_share",
            symbol="r",
            unit="-",
            kind="real_array",
            description="Share of each cell under roofs.",
            physical=_SHARE,
            applicability="unstated",
            typical=Range(low=0.0, high=1.0, source=_SHARES),
        ),
        Variable(
            name="raise_m",
            symbol="h",
            unit="m",
            description="The height of --building-raise-m.",
            physical=Range(
                low=0.0,
                test_high=1000.0,
                test_reason="a kilometre, higher than any building a model raises",
            ),
            applicability="unstated",
            typical=Range(
                low=0.0,
                high=10.0,
                source=Source(
                    citation=_ADR_0008,
                    locator="Decision: the default raise of 0; docs/USAGE.md: 3 m is "
                    "what the checks of this project used",
                    url=_ADR_0008_URL,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="raised_elevation_m",
            unit="m",
            symbol="z'",
            kind="real_array",
            description="Elevation of each cell, raised where it is mostly under "
            "roofs.",
            physical=Range(),
        ),
        Output(
            name="roof_cells",
            unit="-",
            kind="integer",
            description="The cells mostly under roofs, raised or not.",
            physical=Range(low=0.0),
        ),
    ),
    sources=(
        Source(
            citation=_ADR_0008,
            locator="Decision: a cell with half or more of its area under roofs is "
            "raised by building_raise_m, whose default is 0",
            url=_ADR_0008_URL,
        ),
        Source(citation=_LAND_COVER, locator="In model build", url=_LAND_COVER_URL),
    ),
    constraints=(
        Constraint(
            name="one_share_per_cell",
            cls="precondition",
            check=lambda x: x.array("elevation_m").shape == x.array("roof_share").shape,
            text="a roof share for every cell",
            source=_SHARES,
            satisfied={"elevation_m": [10.0, 12.0], "roof_share": [0.75, 0.25]},
            violated={"elevation_m": [10.0, 12.0], "roof_share": [0.75]},
        ),
    ),
    constants=(
        Constant(
            name="building_share",
            value=0.5,
            unit="-",
            symbol="r_b",
            source=Source(
                citation=_ADR_0008,
                locator="Decision: half or more of its area under roofs; "
                + _PROVISIONAL,
                url=_ADR_0008_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="heights",
                inputs={"elevation_m": 1, "raise_m": 1},
                outputs={"raised_elevation_m": 1},
                tolerance=Tolerance(
                    abs=0.0, reason="a power of two scales a sum of two numbers exactly"
                ),
            ),
        ),
        limits=(
            Limit(
                name="half_under_roofs",
                text="a cell exactly half under roofs is raised, the next share below "
                "is not; a raise of zero leaves every cell and still counts them",
                check=_half_under_roofs,
            ),
        ),
    ),
    validation="none: raising the footprints makes the water run round the "
    "buildings, a common choice for regular grids; the share and the height are the "
    "project's own (ADR-0008), compared with no observed flood",
    formula_version=1,
    status="unreferenced",
    conventions=(
        "a share of exactly r_b counts as under roofs",
        (
            "the cells mostly under roofs are counted whatever the raise; the "
            "elevation "
            "changes only for a raise above zero"
        ),
    ),
    traps={
        "class_limit": "limit half_under_roofs: a share of exactly r_b and the next "
        "float below it",
    },
    base={"elevation_m": [10.0, 12.0], "roof_share": [0.75, 0.25], "raise_m": 3.0},
)


def raised_elevation(
    elevation_m: Float, roof_share: Float, raise_m: float
) -> RaisedCells:
    """Return the elevation of the cells raised under roofs, spec building_raise.

    Parameters
    ----------
    elevation_m : numpy.ndarray
        Elevation of each cell of the domain [m].
    roof_share : numpy.ndarray
        Share of each cell under roofs.
    raise_m : float
        Height the cells mostly under roofs are raised by [m].

    Returns
    -------
    RaisedCells
        The elevation of each cell, the cells mostly under roofs and the notice of
        the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses an input.
    """
    x, notices = checked_inputs(
        RAISE, elevation_m=elevation_m, roof_share=roof_share, raise_m=raise_m
    )
    elevation, lift = x.array("elevation_m"), x.real("raise_m")
    roofs = x.array("roof_share") >= RAISE.constant("building_share")
    raised = np.where(roofs, elevation + lift, elevation) if lift > 0.0 else elevation
    out = checked_outputs(
        RAISE, {"raised_elevation_m": raised, "roof_cells": int(roofs.sum())}
    )
    return RaisedCells(
        out.array("raised_elevation_m"), out.integer("roof_cells"), notices
    )


@dataclass(frozen=True)
class LandFlag:
    """Whether too much of the domain has no polygon (spec ``unclassified_land``).

    Attributes
    ----------
    flag : {"none", "landcover_unclassified"}
        The notice the result gets.
    notices : tuple of dict
        ``unreferenced_formula``.
    """

    flag: str
    notices: tuple[dict[str, Any], ...] = ()


def _unclassified_limit(run: Callable[..., Values]) -> None:
    limit = UNCLASSIFIED_LAND.constant("unclassified_limit")
    for percent, wanted in (
        (limit, "landcover_unclassified"),
        (math.nextafter(limit, 0.0), "none"),
    ):
        found = run(unclassified_percent=percent).choice("flag")
        assert found == wanted, f"{percent!r} % gives {found}, not {wanted}"


UNCLASSIFIED_LAND: Final = FormulaSpec(
    name="unclassified_land",
    title="Warning that a share of the domain has no BDOT10k polygon",
    function="hydraulik.model.landcover.unclassified_land",
    family="classification",
    equation="landcover_unclassified where p >= p_u, else none",
    latex=r"p \ge p_u",
    variables=(
        Variable(
            name="unclassified_percent",
            symbol="p",
            unit="%",
            description="Share of the domain that no polygon covers.",
            physical=Range(
                low=0.0,
                test_high=1000.0,
                test_reason="a share of the domain is at most 100 %; the sum of the "
                "painted areas may pass it by a rounding",
            ),
            applicability="unstated",
            typical=Range(
                low=0.0,
                high=100.0,
                source=Source(
                    citation=_LAND_COVER,
                    locator="Method, 1: land that no polygon covers, none where "
                    "BDOT10k covers the domain, all of it outside Poland",
                    url=_LAND_COVER_URL,
                ),
            ),
        ),
    ),
    outputs=(
        Output(
            name="flag",
            unit="-",
            kind="choice",
            description="The notice the result gets.",
            choices=("none", "landcover_unclassified"),
        ),
    ),
    sources=(
        Source(
            citation=_LAND_COVER,
            locator="Method, 1: a warning when it is 1 % of the domain or more",
            url=_LAND_COVER_URL,
        ),
    ),
    constants=(
        Constant(
            name="unclassified_limit",
            value=1.0,
            unit="%",
            symbol="p_u",
            source=Source(
                citation=_LAND_COVER,
                locator="Method, 1: 1 % of the domain or more; " + _PROVISIONAL,
                url=_LAND_COVER_URL,
            ),
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="no_dimensional_input",
                inputs={},
                outputs={},
                tolerance=Tolerance(abs=0.0, reason=_NO_UNIT),
            ),
        ),
        limits=(
            Limit(
                name="at_the_limit",
                text="a share of exactly p_u warns, the next float below does not",
                check=_unclassified_limit,
            ),
        ),
    ),
    validation="none: a threshold of the project's own for a warning",
    formula_version=1,
    status="unreferenced",
    conventions=("the unclassified land gets the values of grass (land_class_values)",),
    traps={
        "class_limit": "limit at_the_limit: a share of exactly p_u and the next float "
        "below it",
    },
)


def unclassified_land(unclassified_percent: float) -> LandFlag:
    """Return whether the unclassified land needs a warning, spec unclassified_land.

    Parameters
    ----------
    unclassified_percent : float
        Share of the domain that no polygon covers [percent].

    Returns
    -------
    LandFlag
        The notice the result gets and the notice of the spec.

    Raises
    ------
    InvalidInputError
        If the spec refuses the share.
    """
    x, notices = checked_inputs(
        UNCLASSIFIED_LAND, unclassified_percent=unclassified_percent
    )
    limit = UNCLASSIFIED_LAND.constant("unclassified_limit")
    flag = (
        "landcover_unclassified" if x.real("unclassified_percent") >= limit else "none"
    )
    out = checked_outputs(UNCLASSIFIED_LAND, {"flag": flag})
    return LandFlag(out.choice("flag"), notices)


SPECS: Final = (
    CLASS_VALUES,
    LAND_CLASS,
    SUBDIVISION,
    ROAD_BUFFER,
    MANNING,
    CURVE_NUMBER,
    RAISE,
    UNCLASSIFIED_LAND,
)
"""The Tier A formulas of this module, in the order of ``docs/FORMULAS.md``."""


@dataclass(frozen=True)
class LandCoverResult:
    """What the land cover gives the model.

    Attributes
    ----------
    manning : ndarray
        Manning ``n`` of each cell of the domain [s/m^(1/3)]; NaN elsewhere.
    curve_number : ndarray or None
        Curve number of each cell of the domain; NaN where the soil group is unknown.
        ``None`` when no soil group was given.
    building_fraction : ndarray
        Share of each cell under roofs, 0 to 1.
    report : dict
        The ``landcover`` entry of the ``hydraulik-model/1`` document.
    notices : list of dict
        Warnings and remarks for the result.
    """

    manning: Float
    curve_number: Float | None
    building_fraction: Float
    report: dict[str, Any]
    notices: list[dict[str, Any]]


def _tiles(rows: int, columns: int, sub: int) -> Iterator[tuple[slice, slice]]:
    """Yield blocks of cells of the model whose painted raster has a bounded size."""
    side = max(1, min(math.isqrt(_TILE_SUBCELLS) // sub, math.isqrt(_TILE_CELLS)))
    for row in range(0, rows, side):
        for column in range(0, columns, side):
            yield (
                slice(row, min(row + side, rows)),
                slice(column, min(column + side, columns)),
            )


@dataclass
class _Layer:
    """The geometries of one row of the mapping, ready to be painted."""

    code: int
    building: bool
    geometry: Any
    tree: Any


def _layers_of(path: Path) -> set[str]:
    """Return the names of the layers of a vector file."""
    geopandas = require("geopandas", "model")
    if not path.is_file():
        raise NotFoundError(
            f"land-cover file not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )
    try:
        return set(geopandas.list_layers(path)["name"])
    except Exception as exc:  # noqa: BLE001 - the readers raise several error types
        raise InputDataError(
            f"{path.name} cannot be read as a vector file: {exc}",
            details={"path": str(path)},
            hint="Give the BDOT10k GeoPackage that `terrain download` writes.",
            reason="vector_unreadable",
        ) from exc


def _read(
    paths: Sequence[Path], grid: RegularGrid, layers: Sequence[str]
) -> tuple[dict[str, Any], list[str]]:
    """Read the land cover: the layers that the files have, and those none has.

    The packages of neighbouring counties meet at the border, so their features are
    put together as they are.
    """
    pandas = require("pandas", "model")
    parts: dict[str, list[Any]] = {}
    for path in paths:
        present = _layers_of(path)
        wanted = [layer for layer in dict.fromkeys(layers) if layer in present]
        if not any(layer.startswith("OT_PT") for layer in wanted):
            raise InputDataError(
                f"{path.name} has none of the land-cover layers of BDOT10k (OT_PT*_A)",
                details={"path": str(path), "layers": sorted(present)[:20]},
                hint="Give the BDOT10k GeoPackage that `terrain download` writes.",
                reason="landcover_layers_missing",
            )
        for layer, frame in _frames(path, grid, wanted).items():
            parts.setdefault(layer, []).append(frame)
    frames = {
        layer: found[0] if len(found) == 1 else pandas.concat(found, ignore_index=True)
        for layer, found in parts.items()
    }
    return frames, [layer for layer in dict.fromkeys(layers) if layer not in frames]


def _frames(path: Path, grid: RegularGrid, layers: Sequence[str]) -> dict[str, Any]:
    """Read layers within the extent of the grid and a margin, in its CRS."""
    geopandas = require("geopandas", "model")
    shapely = require("shapely.geometry", "model")
    extent = shapely.box(
        grid.x0_m - _MARGIN_M,
        grid.y0_m - _MARGIN_M,
        grid.x0_m + grid.columns * grid.dx_m + _MARGIN_M,
        grid.y0_m + grid.rows * grid.dx_m + _MARGIN_M,
    )
    area = geopandas.GeoSeries([extent], crs=f"EPSG:{grid.epsg}")
    frames: dict[str, Any] = {}
    for layer in layers:
        try:
            frame = geopandas.read_file(path, layer=layer, bbox=area)
        except Exception as exc:  # noqa: BLE001 - the readers raise several error types
            raise InputDataError(
                f"layer {layer} of {path.name} cannot be read: {exc}",
                details={"path": str(path), "layer": layer},
                reason="vector_unreadable",
            ) from exc
        if frame.crs is None:
            raise InputDataError(
                f"layer {layer} of {path.name} has no CRS",
                details={"path": str(path), "layer": layer},
                reason="crs_missing",
            )
        frame = frame[frame.geometry.notna() & ~frame.geometry.is_empty]
        frame = frame.to_crs(epsg=grid.epsg)
        if len(frame) and not frame.geometry.is_valid.all():
            frame = frame.assign(geometry=frame.geometry.make_valid())
        frames[layer] = frame.reset_index(drop=True)
    return frames


def wetland_cells(paths: Sequence[Path], grid: RegularGrid) -> Bool | None:
    """Mark the cells of the grid that lie under a wetland of BDOT10k (``OT_OIMK_A``).

    The soil under a mapped wetland is hydrologic soil group D: its water table is near
    the surface (NEH 630 chapter 7; ADR-0022).

    Parameters
    ----------
    paths : sequence of Path
        The BDOT10k GeoPackages.
    grid : RegularGrid
        The grid of the model.

    Returns
    -------
    ndarray of bool or None
        The cells whose centre lies in a wetland, row 0 south; ``None`` when no file
        has a layer of wetlands.
    """
    marked: Bool | None = None
    for path in paths:
        if WETLAND_LAYER not in _layers_of(path):
            continue
        if marked is None:
            marked = np.zeros(grid.shape, dtype=bool)
        wetlands = _frames(path, grid, [WETLAND_LAYER])[WETLAND_LAYER].geometry
        if len(wetlands):
            marked |= polygon_mask(wetlands.union_all(), grid, all_touched=False)
    return marked


def _roads(frame: Any) -> tuple[Any, dict[str, int], tuple[dict[str, Any], ...]]:
    """Return the roads on the ground as polygons of the width of their surface.

    The notices are those of ``road_buffer``, none when no road is left to paint.
    """
    pandas = require("pandas", "model")
    stats = {
        "features": len(frame),
        "skipped_not_on_ground": 0,
        "skipped_conventional": 0,
        "default_width": 0,
    }
    keep = np.ones(len(frame), dtype=bool)
    if _POSITION_FIELD in frame:
        ground = frame[_POSITION_FIELD].map(
            lambda value: pandas.isna(value) or normalise(value) == _ON_GROUND
        )
        stats["skipped_not_on_ground"] = int((~ground).sum())
        keep &= ground.to_numpy(dtype=bool)
    if _GEOMETRY_FIELD in frame:
        conventional = frame[_GEOMETRY_FIELD].map(
            lambda value: not pandas.isna(value) and normalise(value) == _CONVENTIONAL
        )
        stats["skipped_conventional"] = int((conventional & keep).sum())
        keep &= ~conventional.to_numpy(dtype=bool)
    frame = frame[keep].reset_index(drop=True)
    if _WIDTH_FIELD in frame:
        width = pandas.to_numeric(frame[_WIDTH_FIELD], errors="coerce").to_numpy(float)
    else:
        width = np.full(len(frame), np.nan)
    measured = np.isfinite(width) & (width > 0)
    stats["default_width"] = int((~measured).sum())
    if not len(frame):
        return frame, stats, ()
    buffer = road_buffer_m(np.where(measured, width, np.nan))
    buffered = frame.geometry.buffer(buffer.buffer_m, cap_style="flat")
    return frame.assign(geometry=buffered), stats, buffer.notices


def _paint_rows(
    frames: dict[str, Any], mapping: Sequence[MappingRow], table: ClassTable
) -> tuple[list[_Layer], dict[str, Any], list[dict[str, Any]]]:
    """Select the features of every row of the mapping, in painting order.

    The notices are those of ``road_buffer`` and ``bdot10k_land_class``.
    """
    pandas = require("pandas", "model")
    painted: list[_Layer] = []
    report: dict[str, Any] = {"roads": None, "unmapped": []}
    formulas: list[dict[str, Any]] = []
    by_layer: dict[str, list[MappingRow]] = {}
    for row in mapping:
        by_layer.setdefault(row.layer, []).append(row)
    prepared: dict[str, Any] = {}
    for layer, frame in frames.items():
        if layer.endswith("_L"):
            frame, stats, buffers = _roads(frame)
            report["roads"] = stats
            formulas.extend(buffers)
        prepared[layer] = frame
    explicit: dict[tuple[str, str], set[str]] = {}
    for row in mapping:
        if row.field and row.value and row.value != OTHER_VALUES:
            explicit.setdefault((row.layer, row.field), set()).add(normalise(row.value))
    starred = {(row.layer, row.field) for row in mapping if row.value == OTHER_VALUES}
    normalised: dict[tuple[str, str], Any] = {}
    for (layer, field), known_values in explicit.items():
        frame = prepared.get(layer)
        if frame is None:
            continue
        if field not in frame:
            if len(frame):  # painted by the layer's row for a feature without its kind
                report["unmapped"].append(
                    {
                        "layer": layer,
                        "field": field,
                        "value": None,
                        "features": len(frame),
                    }
                )
            frame = prepared[layer] = frame.assign(**{field: None})
        series = frame[field].map(
            lambda value: None if pandas.isna(value) else normalise(value)
        )
        normalised[(layer, field)] = series
        if (layer, field) in starred:
            continue
        unknown = ~series.isin(known_values) & series.notna()
        for raw, count in Counter(frame.loc[unknown, field].astype(str)).items():
            report["unmapped"].append(
                {"layer": layer, "field": field, "value": raw, "features": count}
            )
    for row in mapping:
        frame = prepared.get(row.layer)
        if frame is None or not len(frame):
            continue
        without = _WITHOUT if row.field else _ANY
        land = land_class_of(row.layer, row.value or without)  # the row applies
        formulas.extend(land.notices)
        if row.field is None:
            mask = np.ones(len(frame), dtype=bool)
        else:
            series = normalised[(row.layer, row.field)]
            if row.value is None:
                mask = series.isna().to_numpy(bool)
            elif row.value == OTHER_VALUES:
                mask = ~series.isin(explicit[(row.layer, row.field)]).to_numpy(bool)
            else:
                mask = (series == normalise(row.value)).to_numpy(bool)
        geometry = frame.geometry[mask].reset_index(drop=True)
        if not len(geometry):
            continue
        painted.append(
            _Layer(
                table.index(land.land_class),
                land.land_class == BUILDING,
                geometry,
                geometry.sindex,
            )
        )
    return painted, report, formulas


def _class_without_kind(mapping: Sequence[MappingRow], layer: str) -> str:
    """Return the class of the features of ``layer`` whose kind is not known."""
    return next(
        row.class_name
        for row in mapping
        if row.layer == layer and row.value in (None, OTHER_VALUES)
    )


def _paint_tile(
    rows: Sequence[_Layer],
    extent: tuple[float, float, float, float],
    shape: tuple[int, int],
    sub_m: float,
    fill: int,
) -> tuple[NDArray[np.uint8], NDArray[np.uint8]]:
    """Paint one tile; return the classes and the roofs, row 0 at the north."""
    features = require("rasterio.features", "model")
    transform = require("rasterio.transform", "model").from_origin(
        extent[0], extent[3], sub_m, sub_m
    )
    shapely = require("shapely.geometry", "model")
    box = shapely.box(*extent)
    canvas = np.full(shape, fill, dtype=np.uint8)
    roofs = np.zeros(shape, dtype=np.uint8)
    for row in rows:
        hits = row.tree.query(box, predicate="intersects")
        if not len(hits):
            continue
        shapes = [
            (geometry, 1 if row.building else row.code)
            for geometry in row.geometry.iloc[hits]
        ]
        features.rasterize(
            shapes,
            out=roofs if row.building else canvas,
            transform=transform,
            all_touched=False,
        )
    return canvas, roofs


def _shares(
    canvas: NDArray[np.uint8],
    roofs: NDArray[np.uint8],
    codes: int,
    sub: int,
    cells: tuple[int, int],
) -> tuple[Float, Float, Float]:
    """Return the shares of the classes in the cells of a painted tile.

    The result is the share of each class in each cell under any roof or not, the share
    of each class free of roofs, and the share of the roofs; row 0 is at the south.
    """
    rows, columns = cells
    under_all = np.zeros((codes, rows, columns))
    free = np.zeros((codes, rows, columns))
    covered = roofs.astype(bool)
    area = float(sub * sub)
    for code in np.unique(canvas):
        hit = canvas == code
        under_all[code] = hit.reshape(rows, sub, columns, sub).sum(axis=(1, 3)) / area
        free[code] = (hit & ~covered).reshape(rows, sub, columns, sub).sum(
            axis=(1, 3)
        ) / area
    roof = covered.reshape(rows, sub, columns, sub).sum(axis=(1, 3)) / area
    return under_all[:, ::-1], free[:, ::-1], roof[::-1]


def _class_value_arrays(
    table: ClassTable,
) -> tuple[Float, Float, list[dict[str, Any]]]:
    """Return the n of each class and its curve number for each soil group.

    A value the table keeps from the shipped one comes from ``land_class_values``; a
    value of a ``--classes-file`` file is the user's. The notices are those of the spec.
    """
    manning = np.empty(len(table.classes))
    curve = np.empty((len(table.classes), len(HSG_LETTERS)))
    notices: list[dict[str, Any]] = []
    for code, item in enumerate(table.classes):
        for group, letter in enumerate(HSG_LETTERS):
            shipped = class_values(item.name, letter)
            notices.extend(shipped.notices)
            replaced = (item.name, f"cn_{letter.lower()}") in table.replaced
            curve[code, group] = (
                item.curve_numbers[group] if replaced else shipped.curve_number
            )
        replaced = (item.name, "manning_n") in table.replaced
        manning[code] = item.manning_n if replaced else shipped.manning_n
    return manning, curve, notices


def build_landcover(
    paths: Sequence[Path],
    grid: RegularGrid,
    active: Bool,
    table: ClassTable,
    *,
    soil_groups: NDArray[np.int8] | None,
    building_roughness: bool,
) -> LandCoverResult:
    """Turn BDOT10k GeoPackages into Manning ``n`` and curve numbers on the grid.

    Parameters
    ----------
    paths : sequence of Path
        The GeoPackages, one of each county of the domain (``terrain download`` writes
        them into ``landcover/``).
    grid : RegularGrid
        The grid of the model.
    active : ndarray of bool
        The cells of the domain; the tiles without one are not painted.
    table : ClassTable
        The classes and their values.
    soil_groups : ndarray of int8 or None
        The hydrologic soil group of each cell, 0 for A to 3 for D and -1 where it is
        unknown; ``None`` computes no curve number.
    building_roughness : bool
        Whether the roughness of the ``building`` class applies under the roofs. It
        does where the buildings are raised, because the water then runs off the roof;
        otherwise water crosses the footprint of a building like any other ground, and
        the ``n`` of the class under the roof is kept.

    Returns
    -------
    LandCoverResult
        The arrays, the report and the notices.

    Raises
    ------
    NotFoundError
        If a file does not exist.
    InputDataError
        If one cannot be read as a vector file, has no BDOT10k land-cover layer
        (reason ``landcover_layers_missing``) or a layer has no CRS.
    """
    mapping = load_mapping(table)
    frames, missing = _read(paths, grid, [row.layer for row in mapping])
    painted, report, formulas = _paint_rows(frames, mapping, table)
    painting = subdivision(grid.dx_m)
    sub = painting.subdivision
    sub_m = grid.dx_m / sub
    codes = len(table.classes)
    fill = table.index(UNCLASSIFIED)
    roof = table.index(BUILDING)
    manning_of, curve_of, looked_up = _class_value_arrays(table)
    formulas += [*painting.notices, *looked_up]
    manning = np.full(grid.shape, np.nan)
    curve_number = None if soil_groups is None else np.full(grid.shape, np.nan)
    building = np.zeros(grid.shape)
    area = np.zeros(codes)
    for rows_slice, columns_slice in _tiles(grid.rows, grid.columns, sub):
        domain = active[rows_slice, columns_slice]
        if not domain.any():
            continue
        rows, columns = domain.shape
        extent = (
            grid.x0_m + columns_slice.start * grid.dx_m,
            grid.y0_m + rows_slice.start * grid.dx_m,
            grid.x0_m + columns_slice.stop * grid.dx_m,
            grid.y0_m + rows_slice.stop * grid.dx_m,
        )
        canvas, roofs = _paint_tile(
            painted, extent, (rows * sub, columns * sub), sub_m, fill
        )
        under_all, free, covered = _shares(canvas, roofs, codes, sub, (rows, columns))
        cells = rows * columns
        if building_roughness:  # the roofs count: the classes free of them, the roofs
            weights, roof_weights = free, covered
        else:  # the classes under the roofs count, the roofs do not
            weights, roof_weights = under_all, np.zeros((rows, columns))
        weighted = cell_manning_n(
            weights.reshape(codes, cells),
            roof_weights.reshape(cells),
            manning_of,
            float(manning_of[roof]),
        )
        formulas.extend(weighted.notices)
        manning[rows_slice, columns_slice] = weighted.manning_n.reshape(rows, columns)
        building[rows_slice, columns_slice] = covered
        shares = free.copy()
        shares[roof] = covered
        area += (shares * domain).sum(axis=(1, 2)) * grid.dx_m * grid.dx_m
        if soil_groups is not None and curve_number is not None:
            groups = soil_groups[rows_slice, columns_slice]
            composite = cell_curve_number(
                shares.reshape(codes, cells),
                curve_of,
                np.where(groups >= 0, groups, np.nan).reshape(cells),
            )
            formulas.extend(composite.notices)
            curve_number[rows_slice, columns_slice] = composite.curve_number.reshape(
                rows, columns
            )
    manning = np.where(active, manning, np.nan)
    if curve_number is not None:
        curve_number = np.where(active, curve_number, np.nan)
    total_area = float(active.sum()) * grid.dx_m * grid.dx_m
    classes = [
        {
            "class": name,
            "area_m2": float(value),
            "percent": 100.0 * float(value) / total_area,
        }
        for name, value in sorted(
            zip(table.names, area, strict=True), key=lambda pair: -pair[1]
        )
        if value > 0.0
    ]
    unclassified = 100.0 * float(area[fill]) / total_area
    land = unclassified_land(unclassified)
    formulas.extend(land.notices)
    notices: list[dict[str, Any]] = []
    if land.flag == "landcover_unclassified":
        notices.append(
            notice(
                "warning",
                "landcover_unclassified",
                f"{unclassified:.1f} % of the domain has no BDOT10k polygon: it gets "
                f"the values of the class {UNCLASSIFIED} (grass)",
                f"część obszaru bez wielokąta BDOT10k: {unclassified:.1f} %; dostała "
                f"wartości klasy {UNCLASSIFIED} (trawa)",
            )
        )
    unmapped = report["unmapped"]
    unnamed = [item for item in unmapped if item["value"] is not None]
    if unnamed:
        first = unnamed[0]
        notices.append(
            notice(
                "warning",
                "landcover_unmapped",
                f"{sum(item['features'] for item in unnamed)} features have an "
                f"attribute value that the mapping does not name (for example "
                f"{first['layer']} {first['field']} = {first['value']!r}): they are "
                f"not painted",
                f"liczba obiektów z wartością atrybutu, której tabela przypisania nie "
                f"zna: {sum(item['features'] for item in unnamed)}; pominięto je (na "
                f"przykład {first['layer']} {first['field']} = {first['value']!r})",
            )
        )
    kindless = [item for item in unmapped if item["value"] is None]
    unknown = [
        f"{item['layer']} has no column {item['field']}, its {item['features']} "
        f"features are painted as {_class_without_kind(mapping, item['layer'])}"
        for item in kindless
    ]
    unknown_pl = [
        f"{item['layer']} nie ma kolumny {item['field']}, a jej obiekty "
        f"({item['features']}) dostały klasę "
        f"{_class_without_kind(mapping, item['layer'])}"
        for item in kindless
    ]
    if unknown:
        notices.append(
            notice(
                "warning",
                "landcover_attribute_missing",
                f"{'; '.join(unknown)}: their kinds cannot be read, so check the "
                f"Manning n and the curve numbers, or give the BDOT10k GeoPackage "
                f"with the column names of GUGiK, which `terrain download` writes",
                f"{'; '.join(unknown_pl)}: nie da się odczytać ich rodzajów, więc "
                f"sprawdź n Manninga i CN albo podaj GeoPackage BDOT10k z nazwami "
                f"kolumn GUGiK, który zapisuje `terrain download`",
            )
        )
    if missing:
        notices.append(
            notice(
                "info",
                "landcover_layers_missing",
                f"the file has no layer {', '.join(missing)}: nothing of that kind is "
                f"painted",
                f"plik nie ma warstw {', '.join(missing)}: niczego tego rodzaju nie ma "
                f"w modelu",
            )
        )
    notices.extend(merged_notices(formulas))
    document = {
        "path": str(paths[0]),
        **({"paths": [str(path) for path in paths]} if len(paths) > 1 else {}),
        "table": {
            "source": table.source,
            "overridden": list(table.overridden),
            "cover_cn_version": COVER_VERSION,
        },
        "layers": {"missing": missing},
        "classes": classes,
        "unclassified_percent": unclassified,
        "roads": report["roads"],
        "unmapped": unmapped,
        "painting_cell_m": sub_m,
    }
    return LandCoverResult(manning, curve_number, building, document, notices)
