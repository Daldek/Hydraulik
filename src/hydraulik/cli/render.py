"""Human-readable rendering of results and errors (AGI-3.2, AGI-9.2).

Without ``--json`` the CLI prints a plain rendering of the envelope in the language
of ``lang``: headings and status words from the translation resources, the document
as an indented tree. In Polish an error and a notice are told in Polish only: their
English sentences are those of the JSON documents. Colours are never used (AGI-3.6).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

from hydraulik._errors import BY_CODE
from hydraulik._install import install_command
from hydraulik.catalog.commands import COMMANDS
from hydraulik.catalog.spec import TOOL, OptionSpec, flag_of
from hydraulik.cli.messages import (
    DETAILS_PL,
    NOTICES_PL,
    REASONS_PL,
    VALUES_PL,
    text,
)
from hydraulik.documents import Bilingual, Notice

__all__ = ["render_envelope", "render_error"]

Lang = Literal["pl", "en"]

_OF_A_SETTING = ("invalid_setting", "unknown_setting")
"""The reasons whose ``details.option`` is a key of ``nogat.toml``, not a flag."""


def _lines(value: Any, indent: int, lang: Lang) -> list[str]:
    pad = "  " * indent
    if isinstance(value, dict):
        out: list[str] = []
        for key, item in value.items():
            if isinstance(item, dict | list) and item:
                out.append(f"{pad}{key}:")
                out.extend(_lines(item, indent + 1, lang))
            else:
                out.append(f"{pad}{key}: {_scalar(item, lang)}")
        return out
    if isinstance(value, list):
        out = []
        for item in value:
            if isinstance(item, dict):
                inner = _lines(item, indent + 1, lang)
                first, rest = inner[0].lstrip(), inner[1:]
                out.append(f"{pad}- {first}")
                out.extend(rest)
            else:
                out.append(f"{pad}- {_scalar(item, lang)}")
        return out
    return [f"{pad}{_scalar(value, lang)}"]


def _scalar(value: Any, lang: Lang) -> str:
    if value is None:
        return "-"
    if isinstance(value, bool):
        return text("value.true" if value else "value.false", lang)
    if isinstance(value, dict | list):
        return text("value.empty", lang)
    return str(value)


def _polish(value: Any) -> Any:
    """Return a document with what it tells a person in Polish.

    A text with a Polish one (:class:`~hydraulik.documents.Bilingual`) becomes that; a
    failed unit or a blocker carries the ``reason`` or the ``code`` of an error and the
    English ``message`` and ``hint`` of the JSON document.
    """
    if isinstance(value, Bilingual):
        return value.polish
    if isinstance(value, dict):
        shown = {key: _polish(item) for key, item in value.items()}
        code, reason = value.get("code"), value.get("reason")
        if isinstance(value.get("message"), str) and (code in BY_CODE or reason):
            title = BY_CODE[code].title_pl if code in BY_CODE else reason
            shown["message"] = REASONS_PL.get(str(reason), title)
            shown.pop("hint", None)
        return shown
    return [_polish(item) for item in value] if isinstance(value, list) else value


def _polish_notice(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Return a notice with its Polish message.

    A notice of Hydraulik brings the text (:class:`~hydraulik.documents.Notice`); one
    of a formula is told by its code and ``details``.
    """
    if isinstance(entry, Notice):
        return {**entry, "message": entry.polish}
    message = NOTICES_PL[entry["code"]].format(**entry["details"])
    return {**entry, "message": message}


def render_envelope(envelope: dict[str, Any], lang: Lang) -> str:
    """Render a result envelope for a person.

    Parameters
    ----------
    envelope : dict
        The ``hydraulik-result/1`` document.
    lang : {"pl", "en"}
        Language of the headings, the status words and the notices.

    Returns
    -------
    str
        Text ending with a newline.
    """
    header = text("check.header" if envelope["check"] else "result.header", lang)
    status = text(f"status.{envelope['status']}", lang)
    out = [f"{envelope['command']}: {header}, {status}"]
    result = envelope["result"]
    if result is not None:
        body = result if isinstance(result, dict) else {"documents": result}
        shown = {key: value for key, value in body.items() if key != "schema"}
        if lang == "pl":
            shown = _polish(shown)
        out.extend(_lines(shown, 1, lang))
    for key, name in (("items", "items.header"), ("notices", "notices.header")):
        entries = envelope.get(key)
        if entries:
            if lang == "pl":
                told = _polish_notice if key == "notices" else _polish
                entries = [told(entry) for entry in entries]
            out.append(f"{text(name, lang)}:")
            out.extend(_lines(entries, 1, lang))
    return "\n".join(out) + "\n"


def _option(document: Mapping[str, Any]) -> OptionSpec | None:
    """Return the option an error is about, when its command declares it."""
    name = document["details"].get("option")
    for spec in COMMANDS:
        if spec.name == document.get("command"):
            return next((item for item in spec.options if item.name == name), None)
    return None


def _polish_hint(document: Mapping[str, Any], option: OptionSpec | None) -> str:
    """Return what to do about an error: what to install, to give or to read."""
    details = document["details"]
    if extras := details.get("extras") or details.get("extra"):
        names = [extras] if isinstance(extras, str) else extras
        return f"Zainstaluj: {install_command(*names)}"
    if option is not None:
        return f"{option.flag}: {option.pl}"
    command = document.get("command")
    if details.get("reason") == "removed_option":
        return next(
            item.hint_pl
            for spec in COMMANDS
            for item in spec.removed
            if spec.name == command and item.name == details["option"]
        )
    if details.get("reason") in _OF_A_SETTING:
        return f"Popraw albo usuń to ustawienie; wszystkie podaje {TOOL} config show"
    if document["code"] == "validation_error":
        return f"Zobacz: {TOOL} {command} --help" if command else f"Zobacz: {TOOL} -h"
    return ""


def _polish_error(document: Mapping[str, Any]) -> list[str]:
    """Return the lines of an error: the reason, the facts of ``details``, the hint."""
    details = dict(document["details"])
    code = details.pop("reason", None)
    reason = REASONS_PL.get(str(code))
    title = BY_CODE[document["code"]].title_pl
    lines = [f"{text('error.label', 'pl')}: {document['code']}: {reason or title}"]
    option = _option(document)
    name = details.pop("option", None)
    if code in _OF_A_SETTING:
        details = {"setting": name, **details}
    elif name is not None:
        details = {"flag": flag_of(str(name)), **details}
    if code == "exclusive_options":
        details["options"] = [flag_of(name) for name in details.get("options", ())]
        details.pop("group", None)
    if details.get("expected") in VALUES_PL:
        details["expected"] = VALUES_PL[details["expected"]]
    if option is not None and code == "out_of_range":
        details["min"], details["max"] = option.min, option.max
    known = {DETAILS_PL.get(key, key): value for key, value in details.items()}
    lines += _lines({k: v for k, v in known.items() if v is not None}, 1, "pl")
    if hint := _polish_hint(document, option):
        lines.append(f"{text('hint.label', 'pl')}: {hint}")
    return lines


def render_error(document: dict[str, Any], lang: Lang) -> str:
    """Render an error document for a person (stderr, before the JSON line).

    Parameters
    ----------
    document : dict
        The ``hydraulik-error/1`` document (English).
    lang : {"pl", "en"}
        Language of the text.

    Returns
    -------
    str
        The error, in Polish the facts of its ``details``, and the hint; ends with a
        newline.
    """
    if lang == "pl":
        lines = _polish_error(document)
    else:
        lines = [f"{text('error.label', lang)}: {document['code']}: "]
        lines[0] += document["message"]
        if document.get("hint"):
            lines.append(f"{text('hint.label', lang)}: {document['hint']}")
    return "\n".join(lines) + "\n"
