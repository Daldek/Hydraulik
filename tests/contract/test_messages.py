"""The translation resources of the human-readable output are complete (DEV-2.3)."""

import json

import pytest

from hydraulik.cli import main
from hydraulik.cli.messages import EN, PL, text
from hydraulik.cli.render import render_envelope
from hydraulik.documents import notice


def test_polish_and_english_have_the_same_keys() -> None:
    assert set(EN) == set(PL)


def test_polish_differs_from_english_where_it_is_translated() -> None:
    assert text("error.label", "pl") != text("error.label", "en")


@pytest.mark.parametrize(
    ("line", "said"),
    [
        (
            "rainfall build --output",
            [
                "Błąd: validation_error: Opcja wymaga wartości.",
                "opcja: --output",
                "Wskazówka: --output: ",
            ],
        ),
        ("rainfall build --total-mm wet", ["opcja: --total-mm", "oczekiwano: liczba"]),
        (
            "model build --dem-file a.tif --dx-m -5 --rain-file r.csv --output-dir m",
            ["Wartość poza dozwolonym zakresem.", "wartość: -5"],
        ),
        (
            "rainfall build --latitude 52",
            [
                "Ta opcja została usunięta",
                "Wskazówka: Uruchom `obserwator pmaxtp fetch",
            ],
        ),
        ("no such", ["Nieznane polecenie", "dozwolone:"]),
        ("config show -v -q", ["Opcje wykluczają się", "- --verbose", "- --quiet"]),
        (
            "swmm run --inp-file none.inp --output-dir out",
            ["Plik lub katalog nie istnieje.", "none.inp"],
        ),
    ],
)
def test_an_error_is_told_in_polish_alone(
    capsys: pytest.CaptureFixture[str], line: str, said: list[str]
) -> None:
    main([*line.split(), "--lang", "pl"])

    *told, last = capsys.readouterr().err.splitlines()
    document = json.loads(last)
    for words in said:
        assert words in "\n".join(told)
    assert document["message"] not in "\n".join(told)
    assert document.get("hint", "-") not in told[-1]


def test_a_wrong_setting_is_no_option_and_names_its_source(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NOGAT_LOG_LEVEL", "loud")

    main(["config", "show", "--lang", "pl"])

    told = capsys.readouterr().err
    assert "ustawienie: log_level" in told
    assert "źródło: NOGAT_LOG_LEVEL" in told


def test_a_notice_is_told_in_the_language_of_the_output() -> None:
    said = notice("info", "no_flooding", "nothing to map", "nie ma czego pokazać")
    envelope = {
        "command": "results export",
        "check": False,
        "status": "ok",
        "result": None,
        "notices": [said],
    }

    assert "nie ma czego pokazać" in render_envelope(envelope, "pl")
    assert "nothing to map" not in render_envelope(envelope, "pl")
    assert "nothing to map" in render_envelope(envelope, "en")


def test_the_notice_of_a_formula_is_told_in_polish() -> None:
    message = "exchange_law: head_m = 9 is outside the applicability"
    entry = {
        "level": "warning",
        "code": "outside_applicability",
        "message": message,
        "details": {"formula": "exchange_law", "variable": "head_m"},
    }
    envelope = {
        "command": "model couple",
        "check": False,
        "status": "ok",
        "result": None,
        "notices": [entry],
    }

    told = render_envelope(envelope, "pl")

    assert "exchange_law: wartości poza zakresem stosowania wzoru" in told
    assert message not in told
