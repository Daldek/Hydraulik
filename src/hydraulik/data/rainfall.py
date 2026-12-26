"""Design rain from Hydrolog and from the documents of Hydrolog and Obserwator.

Hydraulik makes the rain table of a model (:mod:`hydraulik.data.tables`) from

* a **hyetograph shape** of Hydrolog: the classes ``BlockHyetograph``,
  ``TriangularHyetograph``, ``BetaHyetograph`` and ``EulerIIHyetograph`` of
  ``hydrolog.precipitation`` (the library), or the document that
  ``hydrolog precip hyetograph --json`` prints (``hydrolog-precip-hyetograph/1``,
  either the whole ``hydrolog-result/1`` envelope or its ``result``);
* a **depth** that is given, or the PMAXTP depth of IMGW-PIB for a duration and a
  probability, from the document that ``obserwator pmaxtp fetch --json`` prints
  (``obserwator-result/1`` whose ``result`` is ``obserwator-pmaxtp-result/1``), which
  the user brings.

Nothing here uses the network or starts Obserwator (ADR-0024). Hydrolog is imported only
when a shape is generated, so the documents are read without it.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from hydraulik._formula_versions import record
from hydraulik._optional import require
from hydraulik.attribution import Attribution
from hydraulik.data.names import read_field
from hydraulik.data.tables import RainTable, rain_table_from_series
from hydraulik.exceptions import (
    CalculationError,
    InputDataError,
    InvalidInputError,
    NoDataError,
    NotFoundError,
)

__all__ = [
    "HYETOGRAPH_TYPES",
    "HyetographDocument",
    "Pmaxtp",
    "PmaxtpDepth",
    "generate_hyetograph",
    "pmaxtp_curve",
    "pmaxtp_depth",
    "read_hyetograph_document",
    "read_pmaxtp_document",
]

HYETOGRAPH_TYPES: Final = ("block", "triangular", "beta", "euler_ii")
"""The shapes of Hydrolog, by the names of ``hydrolog precip hyetograph``."""

_SHAPE_PARAMETERS: Final = {
    "block": (),
    "triangular": ("peak_position",),
    "beta": ("alpha", "beta"),
    "euler_ii": (),
}

_CLASSES: Final = {
    "block": "BlockHyetograph",
    "triangular": "TriangularHyetograph",
    "beta": "BetaHyetograph",
    "euler_ii": "EulerIIHyetograph",
}


def generate_hyetograph(
    hyetograph_type: str,
    total_mm: float,
    duration_min: float,
    timestep_min: float,
    *,
    alpha: float | None = None,
    beta: float | None = None,
    peak_position: float | None = None,
    depth_duration_mm: Mapping[float, float] | None = None,
) -> RainTable:
    """Generate a design hyetograph with Hydrolog.

    The hyetographs are Hydrolog's formulas (Nogat CMP-2.8): the ``formula_version``
    that each of them reports through Szkarpawa's recording, a dependency of
    Hydrolog, is recorded again under ``hydrolog.<spec name>`` (for example
    ``hydrolog.beta_hyetograph``), so the envelope's ``formula_versions`` carries it
    (:mod:`hydraulik._formula_versions`).

    Parameters
    ----------
    hyetograph_type : {"block", "triangular", "beta", "euler_ii"}
        The shape.
    total_mm : float
        Total depth [mm], positive. For ``euler_ii`` it is the depth of the curve at
        ``duration_min``, which Hydrolog checks.
    duration_min : float
        Duration [min], a whole number of steps (Hydrolog refuses another).
    timestep_min : float
        Length of a step [min].
    alpha, beta : float or None, optional
        Shape of ``beta`` (Hydrolog defaults 2 and 5 when not given).
    peak_position : float or None, optional
        Position of the peak of ``triangular`` (default 0.5), between 0 and 1.
    depth_duration_mm : mapping or None, optional
        The depth-duration curve of one probability that ``euler_ii`` is built from
        (ATV-DVWK-A 118), depth [mm] by duration [min], from the time step up to
        ``duration_min``; required for ``euler_ii``, refused for the other shapes.

    Returns
    -------
    RainTable
        The depth of every step.

    Raises
    ------
    InvalidInputError
        If the shape is unknown, a parameter does not belong to the shape (reason
        ``option_not_applicable``), ``euler_ii`` lacks its curve (``missing_option``)
        or Hydrolog refuses a value (reason ``out_of_range``).
    MissingDependencyError
        If Hydrolog is not installed (extra ``rainfall``).

    Examples
    --------
    >>> generate_hyetograph("block", 30.0, 60.0, 15.0).depth_mm
    (7.5, 7.5, 7.5, 7.5)
    """
    if hyetograph_type not in HYETOGRAPH_TYPES:
        raise InvalidInputError(
            f"unknown hyetograph type {hyetograph_type!r}",
            details={
                "option": "hyetograph_type",
                "value": hyetograph_type,
                "allowed": list(HYETOGRAPH_TYPES),
            },
            reason="not_allowed",
        )
    given = {"alpha": alpha, "beta": beta, "peak_position": peak_position}
    for name, value in given.items():
        if value is not None and name not in _SHAPE_PARAMETERS[hyetograph_type]:
            raise InvalidInputError(
                f"--{name.replace('_', '-')} does not apply to the {hyetograph_type} "
                "hyetograph",
                details={"option": name},
                hint="alpha and beta belong to beta, peak_position to triangular.",
                reason="option_not_applicable",
            )
    if hyetograph_type == "euler_ii" and depth_duration_mm is None:
        raise InvalidInputError(
            "the euler_ii hyetograph is built from a depth-duration curve",
            details={"option": "depth_duration_mm"},
            hint="Give the PMAXTP depths of one probability, from the time step up "
            "to the duration.",
            reason="missing_option",
        )
    if hyetograph_type != "euler_ii" and depth_duration_mm is not None:
        raise InvalidInputError(
            f"a depth-duration curve does not apply to the {hyetograph_type} "
            "hyetograph",
            details={"option": "depth_duration_mm"},
            hint="Only euler_ii is built from a curve.",
            reason="option_not_applicable",
        )
    hydrolog = require("hydrolog", "rainfall")
    precipitation = require("hydrolog.precipitation", "rainfall")
    szkarpawa = require("szkarpawa", "rainfall")  # Hydrolog records through it
    shape = getattr(precipitation, _CLASSES[hyetograph_type])
    parameters: dict[str, Any] = {k: v for k, v in given.items() if v is not None}
    if depth_duration_mm is not None:
        parameters["depth_duration_mm"] = dict(depth_duration_mm)
    try:
        with szkarpawa.recording_formulas() as used:
            result = shape(**parameters).generate(
                total_mm=total_mm, duration_min=duration_min, timestep_min=timestep_min
            )
    except hydrolog.InvalidParameterError as exc:
        raise InvalidInputError(
            str(exc),
            details={"tool": "hydrolog", "hyetograph_type": hyetograph_type},
            hint="Hydrolog refused the values; see `hydrolog precip hyetograph`.",
            reason="out_of_range",
        ) from exc
    except hydrolog.HydrologError as exc:
        raise CalculationError(str(exc), reason="hydrolog_failed") from exc
    for name, version in used.items():
        record(f"hydrolog.{name}", version)
    return rain_table_from_series(
        [float(t) for t in result.times_min],
        [float(d) for d in result.intensities_mm],
        name=f"the {hyetograph_type} hyetograph of Hydrolog",
        reason="invalid_hyetograph",
    )


def _document_body(document: object, name: str, reason: str) -> Mapping[str, Any]:
    """Return the domain part of a document: the envelope's ``result`` or itself."""
    if not isinstance(document, Mapping):
        raise InputDataError(
            f"{name}: not a JSON object",
            details={"path": name},
            reason=reason,
        )
    schema, result = document.get("schema"), document.get("result")
    if (
        isinstance(schema, str)
        and schema.endswith("-result/1")
        and isinstance(result, Mapping)
    ):
        return result
    return document


def _load_json(path: Path, reason: str) -> object:
    if not path.is_file():
        raise NotFoundError(
            f"document not found: {path}",
            details={"path": str(path)},
            reason="path_missing",
        )
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputDataError(
            f"{path.name}: not a JSON document ({exc})",
            details={"path": str(path)},
            hint="Give the output of the tool's --json option, saved to a file.",
            reason=reason,
        ) from exc


@dataclass(frozen=True)
class HyetographDocument:
    """A hyetograph read from a Hydrolog document.

    Attributes
    ----------
    table : RainTable
        The depth of every step.
    hyetograph_type : str or None
        The shape the document says it has.
    parameters : dict
        The shape parameters the document lists.
    attribution : Attribution
        The ``attribution`` and ``terms_notice`` of the document.
    """

    table: RainTable
    hyetograph_type: str | None
    parameters: dict[str, Any] = field(default_factory=dict)
    attribution: Attribution = field(default_factory=Attribution)


def read_hyetograph_document(path: str | os.PathLike[str]) -> HyetographDocument:
    """Read the hyetograph document ``hydrolog precip hyetograph --json`` prints.

    Parameters
    ----------
    path : path-like
        A JSON file: the ``hydrolog-result/1`` envelope or its ``result``
        (``hydrolog-precip-hyetograph/1``).

    Returns
    -------
    HyetographDocument
        The steps (``times_min`` and ``depths_mm`` of the document) and the shape.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If it is not JSON, lacks ``times_min`` or ``depths_mm``, or the steps are not
        a regular series from time zero (reason ``invalid_hyetograph``).

    Examples
    --------
    >>> import json, pathlib, tempfile
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "h.json"
    ...     _ = p.write_text(json.dumps({"times_min": [5, 10], "depths_mm": [1, 3]}))
    ...     read_hyetograph_document(p).table.total_mm
    4.0
    """
    source = Path(path)
    raw = _load_json(source, "invalid_hyetograph")
    body = _document_body(raw, source.name, "invalid_hyetograph")
    times, depths = body.get("times_min"), body.get("depths_mm")
    if not isinstance(times, list) or not isinstance(depths, list):
        raise InputDataError(
            f"{source.name}: lacks times_min and depths_mm",
            details={"path": str(source)},
            hint="Give the result of `hydrolog precip hyetograph --json`.",
            reason="invalid_hyetograph",
        )
    try:
        table = rain_table_from_series(
            [float(t) for t in times],
            [float(d) for d in depths],
            name=source.name,
            details={"path": str(source)},
            reason="invalid_hyetograph",
        )
    except (TypeError, ValueError) as exc:
        raise InputDataError(
            f"{source.name}: a time or a depth is not a number",
            details={"path": str(source)},
            reason="invalid_hyetograph",
        ) from exc
    kind = body.get("hyetograph_type")
    parameters = body.get("parameters")
    return HyetographDocument(
        table,
        kind if isinstance(kind, str) else None,
        dict(parameters) if isinstance(parameters, Mapping) else {},
        Attribution.from_document(raw),
    )


def _quantiles(table: object) -> dict[int, dict[float, float]]:
    """Return ``{duration: {probability: mm}}`` from the nested dicts of PMAXTP.

    The keys are text (``"15"`` and ``"50"``); a prefix such as ``t15`` or ``p50`` is
    tolerated. A duration is the first number in its key (``"15.0"`` is 15, not 150),
    and one that is no whole number of minutes is left out. A probability keeps its
    fraction (``"0.5"`` is 0.5, not 5); a whole one is an ``int`` (``"50"`` is 50), so
    ``row.get(50)`` finds it.
    """
    found: dict[int, dict[float, float]] = {}
    if not isinstance(table, Mapping):
        return found
    for duration, row in table.items():
        if not isinstance(row, Mapping):
            continue
        minutes = re.search(r"\d+(?:\.\d+)?", str(duration))
        if minutes is None or not float(minutes.group()).is_integer():
            continue
        values: dict[float, float] = {}
        for probability, value in row.items():
            found_number = re.search(r"\d+(?:\.\d+)?", str(probability))
            if (
                found_number
                and isinstance(value, int | float)
                and not isinstance(value, bool)
            ):
                number = float(found_number.group())
                values[int(number) if number.is_integer() else number] = float(value)
        found[int(float(minutes.group()))] = values
    return found


@dataclass(frozen=True)
class Pmaxtp:
    """The PMAXTP result of one point.

    Attributes
    ----------
    method : str or None
        ``POT`` or ``AMP``.
    latitude, longitude : float or None
        The point [degrees].
    quantiles_mm : dict
        ``{duration_min: {probability_percent: depth_mm}}`` (``ks``).
    upper_bound_mm, error_mm : dict
        The same layout for the upper confidence bound (``sg``) and the estimation
        error (``rb``).
    attribution : Attribution
        The ``attribution`` and ``terms_notice`` of the document it was read from.
    edition : str or None
        The edition of the atlas the depths are of, the years of its series
        (``1996-2025``), as the document names it. ``None`` when it names none:
        Obserwator up to 3.12.0 wrote none, and what it fetched was of 1986-2015.
    fetched_at : str or None
        When IMGW-PIB gave the depths (UTC, ISO 8601), as the document says.
    """

    method: str | None
    latitude: float | None
    longitude: float | None
    quantiles_mm: dict[int, dict[float, float]]
    upper_bound_mm: dict[int, dict[float, float]] = field(default_factory=dict)
    error_mm: dict[int, dict[float, float]] = field(default_factory=dict)
    attribution: Attribution = field(default_factory=Attribution)
    edition: str | None = None
    fetched_at: str | None = None


def read_pmaxtp_document(path: str | os.PathLike[str]) -> Pmaxtp:
    """Read the PMAXTP document ``obserwator pmaxtp fetch --json`` prints.

    Parameters
    ----------
    path : path-like
        A JSON file: the ``obserwator-result/1`` envelope or its ``result``
        (``method``, ``latitude``, ``longitude``, ``data`` with ``ks``, and since
        Obserwator 3.12.1 ``edition`` and ``fetched_at``).

    Returns
    -------
    Pmaxtp
        The quantiles by duration and probability, the edition of the atlas they are
        of, and the lines of the document.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If it is not JSON or has no quantiles (reason ``invalid_pmaxtp``).
    """
    source = Path(path)
    raw = _load_json(source, "invalid_pmaxtp")
    body = _document_body(raw, source.name, "invalid_pmaxtp")
    data = body.get("data")
    if not isinstance(data, Mapping) or not _quantiles(data.get("ks")):
        raise InputDataError(
            f"{source.name}: no PMAXTP quantiles (data.ks)",
            details={"path": str(source)},
            hint="Give the result of `obserwator pmaxtp fetch --json`.",
            reason="invalid_pmaxtp",
        )

    def number(key: str) -> float | None:
        value = read_field(body, key, "Obserwator")
        return float(value) if isinstance(value, int | float) else None

    def text(key: str) -> str | None:
        value = body.get(key)
        return value if isinstance(value, str) else None

    return Pmaxtp(
        text("method"),
        number("latitude"),
        number("longitude"),
        _quantiles(data.get("ks")),
        _quantiles(data.get("sg")),
        _quantiles(data.get("rb")),
        Attribution.from_document(raw),
        edition=text("edition"),
        fetched_at=text("fetched_at"),
    )


@dataclass(frozen=True)
class PmaxtpDepth:
    """One depth of a PMAXTP result.

    Attributes
    ----------
    depth_mm : float
        The quantile for the duration and the probability [mm].
    duration_min : int
        The duration [min].
    probability_percent : float
        The probability of exceedance [percent].
    upper_bound_mm, error_mm : float or None
        The upper confidence bound and the estimation error, when the result has them.
    """

    depth_mm: float
    duration_min: int
    probability_percent: float
    upper_bound_mm: float | None
    error_mm: float | None


def pmaxtp_depth(
    pmaxtp: Pmaxtp, duration_min: float, probability_percent: float
) -> PmaxtpDepth:
    """Pick the depth of a duration and a probability.

    Parameters
    ----------
    pmaxtp : Pmaxtp
        The result of a point.
    duration_min : float
        A duration PMAXTP gives [min] (a whole number).
    probability_percent : float
        A probability of exceedance PMAXTP gives [percent].

    Returns
    -------
    PmaxtpDepth
        The depth and its bounds.

    Raises
    ------
    NoDataError
        If the result has no value for the pair (reason ``pmaxtp_no_data``); the error
        lists the durations and probabilities it has.

    Examples
    --------
    >>> p = Pmaxtp("POT", 52.0, 21.0, {60: {1: 55.0, 50: 25.0}})
    >>> pmaxtp_depth(p, 60, 1).depth_mm
    55.0
    """
    duration = int(duration_min) if float(duration_min).is_integer() else None
    row = pmaxtp.quantiles_mm.get(duration, {}) if duration is not None else {}
    value = row.get(probability_percent)
    if duration is None or value is None:
        probabilities = sorted({p for r in pmaxtp.quantiles_mm.values() for p in r})
        raise NoDataError(
            f"PMAXTP has no depth for {duration_min:g} min "
            f"at {probability_percent:g} %",
            details={
                "durations_min": sorted(pmaxtp.quantiles_mm),
                "probabilities_percent": probabilities,
            },
            hint=(
                "Choose one of the durations and probabilities listed in "
                "details; they are those of PMAXTP."
            ),
            reason="pmaxtp_no_data",
        )
    return PmaxtpDepth(
        value,
        duration,
        # 10.0 of the command line is the document's 10
        next(given for given in row if given == probability_percent),
        pmaxtp.upper_bound_mm.get(duration, {}).get(probability_percent),
        pmaxtp.error_mm.get(duration, {}).get(probability_percent),
    )


def pmaxtp_curve(pmaxtp: Pmaxtp, probability_percent: float) -> dict[float, float]:
    """Return the depth-duration curve of one probability, the input of Euler II.

    Parameters
    ----------
    pmaxtp : Pmaxtp
        The result of a point.
    probability_percent : float
        A probability of exceedance PMAXTP gives [percent].

    Returns
    -------
    dict
        ``{duration_min: depth_mm}`` of every duration that has the probability,
        shortest first. Hydrolog's ``EulerIIHyetograph`` takes it as it is and
        refuses a curve that does not reach from the time step to the duration.

    Examples
    --------
    >>> p = Pmaxtp("POT", 52.0, 21.0, {15: {10: 20.0}, 60: {10: 35.0, 50: 18.0}})
    >>> pmaxtp_curve(p, 10)
    {15: 20.0, 60: 35.0}
    """
    return {
        duration: row[probability_percent]
        for duration, row in sorted(pmaxtp.quantiles_mm.items())
        if probability_percent in row
    }
