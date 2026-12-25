"""The command line, generated from the command catalog (AGI-3.1).

The entry point takes the general flags and the two words of the command off the front
of the line (:func:`split_arguments`), finds the command (:func:`find_words`) and gives
the rest to the parser of that command (:func:`parse_options`). Options are flags only,
in full: the kebab-case forms of the catalog names, and beside them the old names of
AGI-3.20. An option of one value is given once, a list with commas, by its flag again or
both. Values are converted from text only as far as the JSON type needs; every range,
enum and exclusion check is the one of
:func:`hydraulik.catalog.validate.validate_options`, so the CLI and the library report
the same errors (AGI-1.2).
"""

from __future__ import annotations

import argparse
import difflib
import re
import shutil
import textwrap
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal, NoReturn

from hydraulik import __version__
from hydraulik.catalog.commands import COMMANDS
from hydraulik.catalog.spec import (
    NO_DEFAULT,
    REMOVED_IN,
    TOOL,
    CommandSpec,
    OptionSpec,
    flag_of,
)
from hydraulik.catalog.validate import refuse_removed
from hydraulik.cli.messages import text
from hydraulik.exceptions import InvalidInputError

__all__ = [
    "GeneralFlags",
    "build_parser",
    "find_words",
    "group_help",
    "old_names_used",
    "options_from",
    "parse_options",
    "root_help",
    "split_arguments",
]

Lang = Literal["pl", "en"]

_SWITCHES: Final = {
    "-h": "help",
    "--help": "help",
    "-V": "version",
    "--version": "version",
    "--json": "json",
    "-v": "verbose",
    "--verbose": "verbose",
    "-q": "quiet",
    "--quiet": "quiet",
}
_NEGATIVE: Final = re.compile(r"-[0-9.]")
_WIDTH: Final = 100
_SCALARS: Final[dict[str, type]] = {"integer": int, "number": float, "string": str}
_EXPECTED: Final = {"integer": "a whole number", "number": "a number"}


@dataclass
class GeneralFlags:
    """The general flags of a command line (AGI-3.10).

    Attributes
    ----------
    help, version, json, verbose, quiet : bool
        Whether the flag was given.
    langs : list of str
        The value of each ``--lang``, in order.
    """

    help: bool = False
    version: bool = False
    json: bool = False
    verbose: bool = False
    quiet: bool = False
    langs: list[str] = field(default_factory=list)


def _usage_error(
    message: str,
    reason: str,
    *,
    flag: str | None = None,
    current: str | None = None,
    hint: str = "Run the command with --help, or `hydraulik commands list`.",
    **details: object,
) -> InvalidInputError:
    """Return the ``validation_error`` of a line.

    ``flag`` is the option as typed and ``current`` the flag of its present name, when
    the typed one is an old name.
    """
    if flag is not None:
        name = (current or flag).lstrip("-").replace("-", "_")
        details = {"option": name, "flag": flag, **details}
    return InvalidInputError(message, details=details, hint=hint, reason=reason)


def _unknown_option(flag: str, where: str, known: Iterable[str]) -> InvalidInputError:
    close = difflib.get_close_matches(flag.replace("_", "-"), list(known), n=1)
    hint = "Options are given in full; run the command with --help."
    if close:
        hint = f"Did you mean {close[0]}? {hint}"
    return _usage_error(
        f"unknown option {flag} of `{where}`", "unknown_option", flag=flag, hint=hint
    )


class _Parser(argparse.ArgumentParser):
    """An argument parser that raises ``validation_error`` instead of exiting.

    Parameters
    ----------
    headline : str
        The sentence before the usage line (AGI-3.7).
    """

    def __init__(self, *args: Any, headline: str = "", **kwargs: Any) -> None:
        kwargs |= {"add_help": False, "allow_abbrev": False, "exit_on_error": False}
        super().__init__(*args, **kwargs)
        self.headline = headline

    def format_help(self) -> str:
        """Return the help, the headline first."""
        return f"{self.headline}\n\n{super().format_help()}"

    def error(self, message: str) -> NoReturn:
        """Raise the usage error."""
        raise _usage_error(f"{self.prog}: {message}", "usage", prog=self.prog)

    def parse_known_args(  # type: ignore[override]
        self,
        args: Sequence[str] | None = None,
        namespace: argparse.Namespace | None = None,
    ) -> tuple[argparse.Namespace, list[str]]:
        """Parse the words; name the option of a value that does not fit."""
        try:
            return super().parse_known_args(args, namespace)
        except argparse.ArgumentError as exc:
            flag = (exc.argument_name or "").rpartition("/")[2]
            if not flag.startswith("-"):
                self.error(exc.message)
            current = _current(self._option_string_actions[flag])
            if exc.message.startswith("invalid"):
                expected = _EXPECTED[
                    "integer" if exc.message.startswith("invalid int") else "number"
                ]
                value = exc.message.partition(": ")[2]
                raise _usage_error(
                    f"{flag}: expected {expected}, got {value}",
                    "wrong_type",
                    flag=flag,
                    current=current,
                    expected=expected,
                ) from None
            if "explicit argument" in exc.message:
                raise _usage_error(
                    f"{flag} takes no value",
                    "wrong_type",
                    flag=flag,
                    current=current,
                    expected="no value",
                ) from None
            raise _usage_error(
                f"{flag} needs a value", "missing_value", flag=flag, current=current
            ) from None


def _current(action: argparse.Action) -> str:
    """Return the flag of the present name of an option, also of an old one."""
    flag = action.option_strings[-1]
    return str(getattr(action, "old_names", {}).get(flag, flag))


def _typed(namespace: argparse.Namespace, dest: str, flag: str | None) -> None:
    """Remember the flag that gave the option ``dest``."""
    if not hasattr(namespace, "typed"):
        namespace.typed = {}
    namespace.typed[dest] = flag


class _Switch(argparse.Action):
    """An option without a value, true when given."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        _typed(namespace, self.dest, option_string)
        setattr(namespace, self.dest, True)


class _One(argparse.Action):
    """An option of one value, refused when given again (AGI-3.12)."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        if getattr(namespace, self.dest, None) is not None:
            raise _usage_error(
                f"{option_string} takes one value and is given more than once",
                "repeated_option",
                flag=self.option_strings[-1],
                current=_current(self),
                hint=f"Give {_current(self)} once.",
            )
        _typed(namespace, self.dest, option_string)
        setattr(namespace, self.dest, values)


class _Many(argparse._AppendAction):
    """A list: with commas, by its flag again, or both; the values add up."""

    items: str = "string"

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        _typed(namespace, self.dest, option_string)
        parts = [part.strip() for part in values.split(",") if part.strip()]
        try:
            converted = [_SCALARS[self.items](part) for part in parts]
        except ValueError:
            raise _usage_error(
                f"{option_string}: expected comma-separated {self.items} values, "
                f"got {values!r}",
                "wrong_type",
                flag=self.option_strings[-1],
                current=_current(self),
                expected=f"comma-separated {self.items} values",
            ) from None
        setattr(
            namespace,
            self.dest,
            [*(getattr(namespace, self.dest, None) or ()), *converted],
        )


class _Formatter(argparse.HelpFormatter):
    """Wrap the paragraphs of a text and keep its indented lines as they are."""

    prefix = "usage: "

    def __init__(self, prog: str) -> None:
        super().__init__(
            prog,
            max_help_position=30,
            width=min(shutil.get_terminal_size((_WIDTH, 24)).columns, _WIDTH) - 2,
        )

    def add_usage(
        self,
        usage: str | None,
        actions: Iterable[argparse.Action],
        groups: Iterable[Any],
        prefix: str | None = None,
    ) -> None:
        super().add_usage(usage, actions, groups, self.prefix)

    def _split_lines(self, text: str, width: int) -> list[str]:
        return _wrapped(" ".join(text.split()), width)

    def _fill_text(self, text: str, width: int, indent: str) -> str:
        blocks = []
        for block in text.split("\n\n"):
            lines = block.splitlines()
            if any(line.startswith(" ") for line in lines):
                blocks.append(block)
            else:
                blocks.append("\n".join(_wrapped(" ".join(block.split()), width)))
        return "\n\n".join(blocks)


def _wrapped(paragraph: str, width: int) -> list[str]:
    return textwrap.wrap(
        paragraph, width, break_long_words=False, break_on_hyphens=False
    )


def _formatter(lang: Lang) -> type[argparse.HelpFormatter]:
    return type("Formatter", (_Formatter,), {"prefix": text("help.usage", lang)})


def _add_general(parser: argparse.ArgumentParser, lang: Lang) -> None:
    """Add the general flags, which every level takes (AGI-3.10)."""
    group = parser.add_argument_group(text("help.general", lang))
    group.add_argument("-h", "--help", action="help", help=text("help.help", lang))
    group.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"{TOOL} {__version__}",
        help=text("help.version", lang),
    )
    group.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help=text("help.json", lang),
    )
    group.add_argument(
        "--lang",
        action="append",
        metavar="{pl,en}",
        default=argparse.SUPPRESS,
        help=text("help.lang", lang),
    )
    for short, flag in (("-v", "--verbose"), ("-q", "--quiet")):
        group.add_argument(
            short,
            flag,
            action="store_true",
            default=argparse.SUPPRESS,
            help=text(f"help.{flag[2:]}", lang),
        )


def _metavar(option: OptionSpec) -> str:
    if option.path_role:
        return "PATH"
    if option.type == "array":
        return "S1,S2,..." if option.items in (None, "string") else "N1,N2,..."
    return {"integer": "INT", "number": "NUMBER"}.get(option.type, "TEXT")


def _help(option: OptionSpec, lang: Lang) -> str:
    """Return the text of an option: meaning, unit, values, default."""
    parts = [option.pl if lang == "pl" else option.description]
    if option.unit and f"[{option.unit}]" not in parts[0]:
        parts.append(f"[{option.unit}]")
    if option.enum:
        meanings = option.pl_enum if lang == "pl" else [m for _, m in option.enum]
        values = "; ".join(
            f"{value} = {meaning}"
            for (value, _), meaning in zip(option.enum, meanings, strict=True)
        )
        parts.append(f"{text('help.values', lang)} {values}.")
    if option.required:
        parts.append(text("help.required", lang))
    if option.type != "boolean" and option.default not in (None, NO_DEFAULT):
        parts.append(f"{text('help.default', lang)} {option.default}.")
    return " ".join(parts).replace("%", "%%")


def _add_option(
    group: argparse._ArgumentGroup, option: OptionSpec, lang: Lang, old: str | None
) -> None:
    """Add the flag of an option, or of its old name ``old``, which has no help."""
    flags = [option.flag] if old is None else [flag_of(old)]
    if option.short and old is None:
        flags.insert(0, option.short)
    kwargs: dict[str, Any] = {
        "dest": old or option.name,
        "default": None,
        "help": _help(option, lang) if old is None else argparse.SUPPRESS,
    }
    if option.type == "boolean":
        kwargs |= {"action": _Switch, "nargs": 0}
    elif option.type == "array":
        kwargs |= {"action": _Many, "metavar": _metavar(option)}
    else:
        kwargs |= {
            "action": _One,
            "type": _SCALARS[option.type],
            "metavar": _metavar(option),
        }
    action: Any = group.add_argument(*flags, **kwargs)
    if option.type == "array":
        action.items = option.items or "string"
    # For the readers of the parser (scripts/nogat_interface.py).
    action.unit = option.unit
    action.old_names = {} if old is None else {flag_of(old): option.flag}


def _old_names(specs: Iterable[CommandSpec]) -> list[tuple[str, str]]:
    return [(old, spec.name) for spec in specs for old in spec.old_names]


def _epilog(
    names: Sequence[tuple[str, str]], examples: Iterable[str], lang: Lang
) -> str:
    """Return the old names and, last, the examples (AGI-3.7, AGI-3.20)."""
    blocks = []
    if names:
        lines = [
            "  "
            + text("help.old_name", lang).format(old=old, new=new, version=REMOVED_IN)
            for old, new in names
        ]
        blocks.append("\n".join([text("help.old_names", lang), *lines]))
    blocks.append(
        "\n".join([text("help.examples", lang), *(f"  {call}" for call in examples)])
    )
    return "\n\n".join(blocks)


def _command_kwargs(spec: CommandSpec, lang: Lang) -> dict[str, Any]:
    """Return the texts of the parser of one command."""
    required = [
        f"{option.flag} {_metavar(option)}"
        for option in spec.options
        if option.required
    ]
    usage = " ".join([TOOL, spec.name, *required, text("help.options_word", lang)])
    old = _old_names((spec,)) + [
        (flag_of(name), option.flag)
        for option in spec.options
        for name in option.old_names
    ]
    return {
        "prog": f"{TOOL} {spec.name}",
        "usage": usage.replace("%", "%%"),
        "headline": spec.i18n_pl["summary"] if lang == "pl" else spec.summary,
        "description": (
            spec.i18n_pl["description"] if lang == "pl" else spec.description
        ),
        "epilog": _epilog(old, (example.call for example in spec.examples), lang),
        "formatter_class": _formatter(lang),
    }


def _add_options(
    parser: argparse.ArgumentParser, spec: CommandSpec, lang: Lang
) -> None:
    if spec.options:
        group = parser.add_argument_group(text("help.options", lang))
        for option in spec.options:
            _add_option(group, option, lang, None)
            for old in option.old_names:
                _add_option(group, option, lang, old)
    _add_general(parser, lang)


def _groups() -> dict[str, list[CommandSpec]]:
    """Return the commands of each group, in the order of the catalog."""
    groups: dict[str, list[CommandSpec]] = {}
    for spec in COMMANDS:
        groups.setdefault(spec.group, []).append(spec)
    return groups


def build_parser(lang: Lang = "pl") -> argparse.ArgumentParser:
    """Build the whole tree ``hydraulik <group> <verb> [options]`` from the catalog.

    The entry point parses with the parser of one command (:func:`parse_options`);
    the tree gives the help of the program and of a group and describes the command
    line to ``scripts/generate_interface.py`` and the tests.

    Parameters
    ----------
    lang : {"pl", "en"}, optional
        Language of the help.

    Returns
    -------
    argparse.ArgumentParser
        A parser whose errors raise :class:`~hydraulik.exceptions.InvalidInputError`.
    """
    root = _Parser(
        prog=TOOL,
        usage=f"{TOOL} {text('help.root_usage', lang)}",
        headline=text("help.program", lang),
        epilog=_epilog(
            (),
            (
                f"{TOOL} commands list",
                f"{TOOL} commands schema --command 'model build'",
                f"{TOOL} engines list --json",
            ),
            lang,
        ),
        formatter_class=_formatter(lang),
    )
    word = text("help.group_word", lang)
    groups = root.add_subparsers(
        dest="group",
        title=text("help.groups", lang),
        metavar=word,
        parser_class=_Parser,
    )
    for name, specs in _groups().items():
        group = groups.add_parser(
            name,
            help=", ".join(spec.verb for spec in specs),
            prog=f"{TOOL} {name}",
            usage=f"{TOOL} {name} {text('help.group_usage', lang)}",
            headline=text("help.group", lang).format(group=name),
            epilog=_epilog(
                _old_names(specs), (spec.examples[0].call for spec in specs), lang
            ),
            formatter_class=_formatter(lang),
        )
        verbs = group.add_subparsers(
            dest="verb",
            title=text("help.verbs", lang),
            metavar=text("help.verb_word", lang),
            parser_class=_Parser,
        )
        for spec in specs:
            kwargs = _command_kwargs(spec, lang)
            _add_options(
                verbs.add_parser(
                    spec.verb, help=kwargs["headline"].replace("%", "%%"), **kwargs
                ),
                spec,
                lang,
            )
        _add_general(group, lang)
    _add_general(root, lang)
    return root


def root_help(lang: Lang) -> str:
    """Return the help of the program."""
    return build_parser(lang).format_help()


def group_help(group: str, lang: Lang) -> str:
    """Return the help of a group."""
    tree = build_parser(lang)
    action: Any = next(a for a in tree._actions if a.dest == "group")
    return str(action.choices[group].format_help())


def split_arguments(
    argv: Sequence[str],
) -> tuple[GeneralFlags, list[str], list[str]]:
    """Take the general flags and the words of the command off the front of a line.

    Parameters
    ----------
    argv : sequence of str
        Arguments after the program name.

    Returns
    -------
    tuple of (GeneralFlags, list of str, list of str)
        The flags before the last word of the command, up to two words, the rest.

    Raises
    ------
    InvalidInputError
        On another option before the command (reason ``unknown_option``), or
        ``--lang`` without a value (``missing_value``).
    """
    flags = GeneralFlags()
    words: list[str] = []
    rest = list(argv)
    while rest and len(words) < 2:
        word = rest.pop(0)
        if word in _SWITCHES:
            setattr(flags, _SWITCHES[word], True)
        elif word == "--lang":
            if not rest:
                raise _usage_error("--lang needs a value", "missing_value", flag=word)
            flags.langs.append(rest.pop(0))
        elif word.startswith("--lang="):
            flags.langs.append(word.partition("=")[2])
        elif word.startswith("-"):
            known = [*_SWITCHES, "--lang"]
            raise _unknown_option(word.partition("=")[0], TOOL, known)
        else:
            words.append(word)
    return flags, words, rest


def find_words(words: Sequence[str]) -> CommandSpec | None:
    """Return the command of the words; ``None`` for the word of a group alone.

    Parameters
    ----------
    words : sequence of str
        One or two words; two may be an old name of a command.

    Returns
    -------
    CommandSpec or None
        The command.

    Raises
    ------
    InvalidInputError
        If there is no such group or command (reason ``unknown_command``).
    """
    groups = _groups()
    name = " ".join(words)
    if words[0] in groups:
        if len(words) == 1:
            return None
        for spec in groups[words[0]]:
            if name == spec.name or name in spec.old_names:
                return spec
    allowed = (
        [spec.name for spec in groups[words[0]]] if words[0] in groups else list(groups)
    )
    wrong = name if words[0] in groups else words[0]
    close = difflib.get_close_matches(wrong, allowed, n=3)
    hint = "Run `hydraulik commands list` to see the commands."
    if close:
        hint = f"Did you mean: {', '.join(close)}? {hint}"
    raise InvalidInputError(
        f"Unknown command {wrong!r}",
        details={"command": wrong, "allowed": allowed},
        hint=hint,
        reason="unknown_command",
    )


def old_names_used(
    spec: CommandSpec, words: Sequence[str], rest: Sequence[str]
) -> list[tuple[str, str]]:
    """Return each old name a line uses, with the name to use, as typed (AGI-3.20)."""
    name = " ".join(words)
    found = [] if name == spec.name else [(name, spec.name)]
    flags = {
        flag_of(old): option.flag for option in spec.options for old in option.old_names
    }
    typed = dict.fromkeys(word.partition("=")[0] for word in rest)
    return found + [(flag, flags[flag]) for flag in typed if flag in flags]


def _joined(rest: Sequence[str], flags: set[str]) -> Iterator[str]:
    """Join ``--flag -1,2`` to ``--flag=-1,2``, which argparse reads as a value."""
    words = iter(rest)
    for word in words:
        if word in flags and (value := next(words, None)) is not None:
            if _NEGATIVE.match(value):
                yield f"{word}={value}"
            else:
                yield word
                yield value
        else:
            yield word


def parse_options(
    spec: CommandSpec, rest: Sequence[str], lang: Lang
) -> argparse.Namespace:
    """Parse what follows the words of a command.

    Parameters
    ----------
    spec : CommandSpec
        The command.
    rest : sequence of str
        The arguments after its words.
    lang : {"pl", "en"}
        Language of the help that ``--help`` prints.

    Returns
    -------
    argparse.Namespace
        The options given (:func:`options_from`), the general flags and ``typed``, the
        flag of each option as it was typed.

    Raises
    ------
    InvalidInputError
        On an option the command does not have (reason ``unknown_option``) or no longer
        has (``removed_option``), one without its value (``missing_value``), one of one
        value given twice (``repeated_option``), a value of another type
        (``wrong_type``) or a word that belongs to no option (``unexpected_argument``).
    SystemExit
        After ``--help`` and ``--version``.
    """
    parser = _Parser(**_command_kwargs(spec, lang))
    _add_options(parser, spec, lang)
    valued = {
        flag
        for action in parser._actions
        if action.nargs != 0
        for flag in action.option_strings
    }
    namespace, unknown = parser.parse_known_args(list(_joined(rest, valued)))
    if not hasattr(namespace, "typed"):
        namespace.typed = {}
    if unknown:
        flag = unknown[0].partition("=")[0]
        if not flag.startswith("-"):
            raise _usage_error(
                f"unexpected argument {unknown[0]!r} of `{spec.name}`",
                "unexpected_argument",
                hint="Every value follows the flag of its option; see --help.",
                value=unknown[0],
            )
        refuse_removed(spec, flag[2:].replace("-", "_"))
        raise _unknown_option(
            flag, spec.name, [f for f in parser._option_string_actions if f[1] == "-"]
        )
    return namespace


def options_from(namespace: argparse.Namespace, spec: CommandSpec) -> dict[str, Any]:
    """Return the options of ``spec`` that were given on the command line.

    Parameters
    ----------
    namespace : argparse.Namespace
        The parsed command line.
    spec : CommandSpec
        The command that was parsed.

    Returns
    -------
    dict
        Option name to value, only for options that were given; an option given under
        an old name keeps it.
    """
    names = (
        name for option in spec.options for name in (option.name, *option.old_names)
    )
    return {
        name: value
        for name in names
        if (value := getattr(namespace, name, None)) is not None
    }
