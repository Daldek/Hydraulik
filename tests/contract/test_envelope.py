"""Envelopes and error documents of the CLI validate against the Nogat schemas."""

import json
from typing import Any

import pytest

from hydraulik.catalog.dispatch import find_command
from hydraulik.catalog.envelope import build_envelope, exit_code_of
from hydraulik.cli import main
from hydraulik.documents import ConfigDocument, PlanDocument

from . import _nogat


def _run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.mark.parametrize(
    "args",
    [
        ("config", "show", "--json"),
        ("commands", "list", "--json"),
        ("commands", "schema", "--command", "config show", "--json"),
        ("commands", "guide", "--format", "llms", "--json"),
    ],
)
def test_cli_envelope_validates_against_the_result_schema(
    capsys: pytest.CaptureFixture[str], args: tuple[str, ...]
) -> None:
    code, out, _ = _run(capsys, *args)
    envelope = json.loads(out)

    _nogat.validator("result-1").validate(envelope)
    assert code == 0
    # CMP-2.9: a consumer keys a stored result by the command's computation version.
    command = find_command(envelope["command"])
    assert envelope["computation_version"] == command.computation_version


@pytest.mark.parametrize(
    "args",
    [
        ("commands", "schema", "--command", "x y", "--json"),
        ("commands", "guide", "--format", "pdf", "--json"),
        ("nonsense", "--json"),
    ],
)
def test_cli_error_document_validates_against_the_error_schema(
    capsys: pytest.CaptureFixture[str], args: tuple[str, ...]
) -> None:
    code, out, err = _run(capsys, *args)

    document = json.loads(err.strip().splitlines()[-1])
    _nogat.validator("error-1").validate(document)
    assert out == ""
    assert code == document["exit_code"]


def _document(status: str, items: list[dict[str, Any]] | None) -> ConfigDocument:
    document = ConfigDocument(config_file={}, settings=[])
    document.status = status
    document.items = items or []
    return document


def test_partial_envelope_carries_both_kinds_of_item() -> None:
    items = [
        {"id": "a", "status": "ok"},
        {"id": "b", "status": "failed", "code": "no_data"},
    ]

    envelope = build_envelope("terrain download", _document("partial", items))

    _nogat.validator("result-1").validate(envelope)
    assert exit_code_of(envelope["status"]) == 10


def test_failed_envelope_has_no_ok_item() -> None:
    items = [{"id": "b", "status": "failed", "code": "source_unavailable"}]

    envelope = build_envelope("terrain download", _document("failed", items))

    _nogat.validator("result-1").validate(envelope)
    assert exit_code_of(envelope["status"]) == 11


def test_envelope_without_a_result_is_valid() -> None:
    envelope = build_envelope("config show", None, status="cancelled")

    _nogat.validator("result-1").validate(envelope)
    assert exit_code_of("cancelled") == 130


def test_envelope_of_a_plan_is_marked_as_check() -> None:
    plan = PlanDocument(output_dir="out", force=False, targets=[], conflicts=[])

    envelope = build_envelope("model build", plan, check=True)

    _nogat.validator("result-1").validate(envelope)
    assert envelope["check"] is True


def test_formula_versions_follow_the_computation_version_sorted_or_are_absent() -> None:
    document = _document("ok", None)
    document.formula_versions = {"scs_retention": 1, "exchange_law": 2}

    envelope = build_envelope("model build", document)

    _nogat.validator("result-1").validate(envelope)
    keys = list(envelope)
    assert keys[keys.index("computation_version") + 1] == "formula_versions"
    assert list(envelope["formula_versions"].items()) == [
        ("exchange_law", 2),
        ("scs_retention", 1),
    ]
    assert "formula_versions" not in build_envelope(
        "config show", _document("ok", None)
    )
