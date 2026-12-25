"""Command-line interface: ``hydraulik <group> <verb> [options]`` (AGI §3)."""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Sequence
from typing import Any

from hydraulik import __version__
from hydraulik.catalog.dispatch import run_command
from hydraulik.catalog.envelope import build_envelope, exit_code_of
from hydraulik.catalog.spec import REMOVED_IN, TOOL
from hydraulik.cli.messages import text
from hydraulik.cli.parser import (
    find_words,
    group_help,
    old_names_used,
    options_from,
    parse_options,
    root_help,
    split_arguments,
)
from hydraulik.cli.render import Lang, render_envelope, render_error
from hydraulik.exceptions import HydraulikError, InvalidInputError, error_document
from hydraulik.settings import load_settings

__all__ = ["main"]

_LEVELS = {"debug": logging.DEBUG, "info": logging.INFO, "warning": logging.WARNING}


def _utf8() -> None:
    """Make stdout and stderr UTF-8 whatever the console encoding is."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


def _configure_logging(level_name: str, verbose: bool, quiet: bool) -> None:
    """Send logs to stderr; the library never configures handlers (DEV-12.1)."""
    level = (
        logging.DEBUG
        if verbose
        else logging.ERROR
        if quiet
        else _LEVELS.get(level_name, logging.ERROR)
    )
    logging.basicConfig(
        stream=sys.stderr, level=level, format="%(levelname)s %(name)s: %(message)s"
    )


def _warn_old_names(names: list[tuple[str, str]], lang: Lang) -> None:
    """Name the old names of a failed run on stderr (AGI-3.20)."""
    for old, new in names:
        line = text("old_name.line", lang).format(old=old, new=new, version=REMOVED_IN)
        sys.stderr.write(f"{text('level.warning', lang)} (deprecated): {line}\n")


def _fail(exc: BaseException, command: str | None, lang: Lang, as_json: bool) -> int:
    """Print the error (stdout stays empty) and return its exit code (AGI-3.3)."""
    document = error_document(exc, command=command, lang="en")
    if not as_json:
        sys.stderr.write(render_error(document, lang))
    if document["code"] == "internal_error":
        logging.getLogger(__name__).debug("unexpected exception", exc_info=exc)
    sys.stderr.write(_compact(document))
    sys.stderr.flush()
    return int(document["exit_code"])


def _compact(document: dict[str, Any]) -> str:
    """Return a document as one line of JSON."""
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def _peek_lang(args: Sequence[str]) -> Lang:
    """Return the language to report in before the line is parsed.

    A line whose ``--lang`` or settings are wrong is reported in Polish, the default.
    """
    given = [
        args[index + 1] if word == "--lang" else word.partition("=")[2]
        for index, word in enumerate(args)
        if (word == "--lang" and index + 1 < len(args)) or word.startswith("--lang=")
    ]
    if given:
        return "en" if given[-1] == "en" else "pl"
    try:
        return "en" if load_settings().value("lang") == "en" else "pl"
    except HydraulikError:
        return "pl"


def _check_langs(langs: Sequence[str]) -> str | None:
    """Return the value of ``--lang``, given at most once."""
    if len(langs) > 1:
        raise InvalidInputError(
            "--lang takes one value and is given more than once",
            details={"option": "lang", "flag": "--lang"},
            hint="Give --lang once.",
            reason="repeated_option",
        )
    if langs and langs[0] not in ("pl", "en"):
        raise InvalidInputError(
            f"--lang: must be one of pl, en, got {langs[0]!r}",
            details={
                "option": "lang",
                "flag": "--lang",
                "value": langs[0],
                "allowed": ["pl", "en"],
            },
            reason="not_allowed",
        )
    return langs[0] if langs else None


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI.

    Parameters
    ----------
    argv : sequence of str or None, optional
        Arguments after the program name; ``sys.argv[1:]`` when ``None``.

    Returns
    -------
    int
        The exit code of the registry: 0, 10, 11 or 130 for an outcome (ERR §1), the
        code of the error otherwise (ERR §2). ``--help``, ``--version`` and a line
        without a command, which prints the help, give 0.
    """
    _utf8()
    args = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in args
    lang = _peek_lang(args)
    command: str | None = None
    old_names: list[tuple[str, str]] = []
    typed: dict[str, str] = {}
    try:
        flags, words, rest = split_arguments(args)
        spec = find_words(words) if words else None
        if flags.version:
            sys.stdout.write(f"{TOOL} {__version__}\n")
            return 0
        if spec is None:
            _check_langs(flags.langs)
            sys.stdout.write(group_help(words[0], lang) if words else root_help(lang))
            return 0
        command = spec.name
        old_names = old_names_used(spec, words, rest)
        namespace = parse_options(spec, ["--help"] if flags.help else rest, lang)
        chosen = _check_langs([*flags.langs, *getattr(namespace, "lang", ())])
        verbose = flags.verbose or hasattr(namespace, "verbose")
        quiet = flags.quiet or hasattr(namespace, "quiet")
        if verbose and quiet:
            raise InvalidInputError(
                "--verbose and --quiet exclude each other",
                details={"option": "verbose", "options": ["verbose", "quiet"]},
                hint="Give only one of --verbose and --quiet.",
                reason="exclusive_options",
            )
        settings = load_settings({"lang": chosen})
        _configure_logging(settings.value("log_level"), verbose, quiet)
        typed = {
            option.name: namespace.typed[name]
            for option in spec.options
            for name in (option.name, *option.old_names)
            if name in namespace.typed
        }
        options = options_from(namespace, spec)
        document = run_command(" ".join(words), **options)
        envelope: dict[str, Any] = build_envelope(
            command, document, check=bool(options.get("check"))
        )
    except SystemExit as exc:  # --help and --version after the command
        return int(exc.code) if isinstance(exc.code, int) else 0
    except BaseException as exc:  # noqa: BLE001 - every error becomes a document
        if isinstance(exc, HydraulikError) and exc.details.get("option") in typed:
            exc.details.setdefault("flag", typed[str(exc.details["option"])])
        _warn_old_names(old_names, "en" if as_json else lang)
        return _fail(exc, command, lang, as_json)
    if as_json:
        sys.stdout.write(_compact(envelope))
    elif (
        envelope["command"] == "commands guide"
        and not envelope["result"]["injected_into"]
    ):
        sys.stdout.write(envelope["result"]["text"])  # raw, so it can be redirected
    else:
        sys.stdout.write(render_envelope(envelope, lang))
    sys.stdout.flush()
    return exit_code_of(envelope["status"])
