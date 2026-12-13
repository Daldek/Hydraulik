"""The formulas keep the computation standard (Nogat CMP): documents, cards, tests.

Every Tier A formula of Hydraulik is declared by a spec in a module of
``hydraulik._formulas.FORMULA_MODULES`` (``specs()``). The documents generated from the
specs are fresh (CMP-2.6, DEV-10.4) and each card follows Nogat's ``card-1``, copied
into ``schemas/nogat/``; the docstring of each formula's function names its spec and
holds no digit (CMP-2.7); the tests of the formulas carry the marker ``formula`` and
compare numbers with explicit tolerances (CMP-6.8). ``tests/unit/test_formulas_*.py``
hold each spec's generated and reference-case tests and its ``spec_problems``. Each
computation delegated to a library or an engine (``DELEGATED``, CMP-1.2) names a smoke
test that exists. Each Tier B row (``tier_b()``, CMP-2.2) names a function that exists,
and the names of the specs and the rows are unique, since they key
``_formula_constants``.
"""

import ast
import importlib
import importlib.util
import tomllib
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from hydraulik._formulas import DELEGATED, specs, tier_b
from hydraulik.nogat_formulas import (
    Delegated,
    FormulaSpec,
    TierBSpec,
    card,
    docstring_problems,
    tolerance_problems,
)

from . import _nogat

ROOT = Path(__file__).resolve().parents[2]
SPECS = specs()
TIER_B = tier_b()


def _marks_formula(path: Path) -> bool:
    """Return whether a test file uses the marker ``pytest.mark.formula``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    return any(
        isinstance(node, ast.Attribute)
        and node.attr == "formula"
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "mark"
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "pytest"
        for node in ast.walk(tree)
    )


FORMULA_TESTS = sorted(
    path for path in (ROOT / "tests").rglob("test_*.py") if _marks_formula(path)
)
"""The test files of the formulas: those whose tests carry the marker ``formula``."""


def _generator() -> ModuleType:
    found = importlib.util.spec_from_file_location(
        "generate_formulas", ROOT / "scripts" / "generate_formulas.py"
    )
    assert found is not None and found.loader is not None
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


def _function(spec: FormulaSpec | TierBSpec) -> Callable[..., object]:
    """Return the function a spec or a Tier B row declares, by its import path."""
    parts = spec.function.split(".")
    for end in range(len(parts) - 1, 0, -1):
        try:
            found: Any = importlib.import_module(".".join(parts[:end]))
        except ModuleNotFoundError:
            continue
        for name in parts[end:]:
            found = getattr(found, name)
        return found  # type: ignore[no-any-return]
    raise AssertionError(f"{spec.function} cannot be imported")


def test_the_generated_documents_are_fresh() -> None:
    assert _generator()._stale() == []


@pytest.mark.parametrize("spec", SPECS, ids=lambda spec: spec.name)
def test_the_card_follows_nogats_schema(spec: FormulaSpec) -> None:
    data = card(spec)
    committed = ROOT / "formulas" / f"{spec.name}.toml"

    _nogat.validator("card-1").validate(data)
    assert tomllib.loads(committed.read_text(encoding="utf-8")) == data


def test_formula_names_are_unique() -> None:
    names = [spec.name for spec in SPECS] + [row.name for row in TIER_B]

    assert len(names) == len(set(names))


@pytest.mark.parametrize("row", TIER_B, ids=lambda row: row.name)
def test_the_function_of_a_tier_b_row_exists(row: TierBSpec) -> None:
    _function(row)


@pytest.mark.parametrize("spec", SPECS, ids=lambda spec: spec.name)
def test_the_docstring_names_its_spec_and_holds_no_digit(spec: FormulaSpec) -> None:
    assert docstring_problems(spec, _function(spec)) == []


def test_the_tests_named_after_the_formulas_carry_the_marker() -> None:
    named = sorted((ROOT / "tests").rglob("test_formulas_*.py"))

    assert [path for path in named if path not in FORMULA_TESTS] == []


@pytest.mark.parametrize(
    "path", FORMULA_TESTS, ids=lambda path: str(path.relative_to(ROOT))
)
def test_the_tests_of_a_formula_state_their_tolerances(path: Path) -> None:
    assert tolerance_problems(path.read_text(encoding="utf-8"), str(path)) == []


def _defines(path: Path, names: list[str]) -> bool:
    """Return whether ``path`` defines the nested classes and functions ``names``."""
    body: list[ast.stmt] = ast.parse(path.read_text(encoding="utf-8"), str(path)).body
    for name in names:
        found = [
            node
            for node in body
            if isinstance(node, ast.FunctionDef | ast.ClassDef) and node.name == name
        ]
        if not found:
            return False
        body = found[0].body
    return True


@pytest.mark.parametrize("delegated", DELEGATED, ids=lambda delegated: delegated.name)
def test_a_delegated_computation_names_its_smoke_test(delegated: Delegated) -> None:
    path, *names = delegated.test.split("::")

    assert names
    assert _defines(ROOT / path, names)
