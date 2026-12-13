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
    "hydraulik.model.landcover",
    "hydraulik.coupling.diagnostics",
    "hydraulik.flags",
)
"""The modules that declare formulas, in the order of ``docs/FORMULAS.md``."""

DELEGATED: Final[tuple[Delegated, ...]] = ()
"""Computations delegated to third-party libraries and engines (CMP-1.2)."""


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
        In the order of :data:`FORMULA_MODULES` and of each module's ``SPECS``.
    """
    found: list[FormulaSpec] = []
    for name in FORMULA_MODULES:
        module = importlib.import_module(name)
        found += cast("tuple[FormulaSpec, ...]", module.SPECS)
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
            found.append(dict(item))
            continue
        subject = details.get("variable") or details.get("constraint") or ""
        key = (str(formula), str(item["code"]), str(subject))
        if key not in seen:
            seen.add(key)
            found.append(dict(item))
    return found
