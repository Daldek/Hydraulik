"""The old names of commands and options, taken until they are removed (AGI-3.20).

The catalog declares them (``old_names`` of a command and of an option) and serialises
none. Whoever calls with one, on the command line or in Python, gets the result of the
current name and the notice ``deprecated`` that names both.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from typing import Any, ParamSpec, TypeVar

from hydraulik.catalog.commands import COMMANDS
from hydraulik.catalog.spec import REMOVED_IN, CommandSpec, flag_of
from hydraulik.documents import Document, notice
from hydraulik.exceptions import InvalidInputError

__all__ = ["current_options", "deprecated", "takes_old_names"]

P = ParamSpec("P")
D = TypeVar("D", bound=Document)


def deprecated(old: str, new: str) -> dict[str, str]:
    """Return the notice of an old name.

    Parameters
    ----------
    old, new : str
        The names as typed: commands or flags.

    Returns
    -------
    dict
        The notice ``deprecated`` (AGI-4.2).

    Examples
    --------
    >>> deprecated("--dem", "--dem-file")["message"]
    "'--dem' is deprecated: use '--dem-file'; version 0.3.0 removes it."
    """
    return notice(
        "warning",
        "deprecated",
        f"'{old}' is deprecated: use '{new}'; version {REMOVED_IN} removes it.",
        f"„{old}” to dawna nazwa „{new}”; usunie ją wersja {REMOVED_IN}.",
    )


def current_options(
    spec: CommandSpec, options: Mapping[str, Any]
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Return the options under their current names and a notice for each old one.

    Parameters
    ----------
    spec : CommandSpec
        The command.
    options : Mapping[str, Any]
        Option values by name; ``None`` counts as not given.

    Returns
    -------
    tuple of (dict, list of dict)
        The options, those of unknown names unchanged, and the notices.

    Raises
    ------
    InvalidInputError
        When an option is given under two of its names (reason ``repeated_option``).
    """
    names = {old: option.name for option in spec.options for old in option.old_names}
    current: dict[str, Any] = {}
    notices = []
    for name, value in options.items():
        new = names.get(name, name)
        if new != name and value is not None:
            notices.append(deprecated(flag_of(name), flag_of(new)))
        if value is not None and current.get(new) is not None:
            old = next(n for n in options if n != new and names.get(n) == new)
            raise InvalidInputError(
                f"{flag_of(old)} and {flag_of(new)} are one option, given twice",
                details={"option": new},
                hint=f"Give {flag_of(new)} once.",
                reason="repeated_option",
            )
        if value is not None or new not in current:
            current[new] = value
    return current, notices


def takes_old_names(command: str) -> Callable[[Callable[P, D]], Callable[P, D]]:
    """Let the public function of ``command`` take the old names of its options.

    Parameters
    ----------
    command : str
        Catalog name of the command.

    Returns
    -------
    callable
        The decorator; the document of a call with an old name carries the notice.
    """
    spec = next(spec for spec in COMMANDS if spec.name == command)

    def decorate(function: Callable[P, D]) -> Callable[P, D]:
        @functools.wraps(function)
        def call(*args: P.args, **kwargs: P.kwargs) -> D:
            options, notices = current_options(spec, kwargs)
            document = function(*args, **options)
            document.notices[:0] = notices
            return document

        return call

    return decorate
