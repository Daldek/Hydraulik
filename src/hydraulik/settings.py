"""Settings of Hydraulik: ``nogat.toml``, environment variables and defaults (DEV §18).

A value comes from the first of: a command-line option (passed as ``overrides``),
the environment variable ``HYDRAULIK_<KEY>`` (and ``NOGAT_<KEY>`` for the shared
keys), the table ``[hydraulik]`` of ``nogat.toml`` (and ``[nogat]`` for the shared
keys), the built-in default (DEV-18.1). ``<KEY>`` is the dotted key in capitals with
underscores: ``sfincs.exe`` is ``HYDRAULIK_SFINCS_EXE``. The file is read with
``tomllib``; Hydraulik works without it and without the ``nogat`` package. An empty
variable counts as unset.

Hydraulik keeps no store and no cache, so ``cache_dir`` is not read and it needs no
credentials (DEV-18.4, DEV-19.2). It resolves ``data_dir`` and a models root ``root``
(default ``<data_dir>/models``) that ``config show`` reports as its ``store``; no
command writes there on its own (ADR-0020).
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

import platformdirs

from hydraulik.exceptions import InputDataError, InvalidInputError, NotFoundError

__all__ = [
    "SETTINGS",
    "Setting",
    "SettingSpec",
    "Settings",
    "config_file_path",
    "load_settings",
]

CONFIG_SCHEMA: Final = "hydraulik-config/1"
"""Value of the ``schema`` key of the ``config show`` document."""

DEFAULT_DFLOWFM_IMAGE: Final = "hydraulik/dflowfm:dimrset_2027.01"
"""The image that Hydraulik's recipe builds from the pinned release DIMRset_2027.01."""

Kind = Literal["string", "integer", "number", "path", "directory", "choice"]


@dataclass(frozen=True)
class SettingSpec:
    """Declaration of one setting.

    Attributes
    ----------
    key : str
        Dotted key, as in the ``[hydraulik]`` table of ``nogat.toml``.
    kind : {"string", "integer", "number", "path", "directory", "choice"}
        Type of the value; ``path`` is a string that names a file or program,
        ``directory`` a folder whose leading ``~`` is expanded.
    default : object
        Value when nothing sets it; ``None`` means "not set". The default of
        ``data_dir`` and ``root`` is computed (:func:`_default`).
    shared : bool
        True for a key that ``NOGAT_<KEY>`` and the ``[nogat]`` table also set.
    description : str
        One line for ``config show`` and the documentation.
    choices : tuple of str
        Allowed values of a ``choice`` setting.
    """

    key: str
    kind: Kind
    default: object
    description: str
    shared: bool = False
    choices: tuple[str, ...] = ()

    @property
    def env(self) -> tuple[str, ...]:
        """Tuple of str: environment variables read for this key, in order."""
        suffix = self.key.replace(".", "_").upper()
        names = (f"HYDRAULIK_{suffix}",)
        return (*names, f"NOGAT_{suffix}") if self.shared else names


SETTINGS: Final[tuple[SettingSpec, ...]] = (
    SettingSpec(
        "lang",
        "choice",
        "pl",
        "Language of human-readable output; machine output is always English.",
        shared=True,
        choices=("pl", "en"),
    ),
    SettingSpec(
        "data_dir",
        "directory",
        None,
        "Data folder shared by the Nogat tools; default: the user data folder of "
        "nogat.",
        shared=True,
    ),
    SettingSpec(
        "root",
        "directory",
        None,
        "Models root that config show reports; no command writes there on its own. "
        "Default: <data_dir>/models.",
    ),
    SettingSpec(
        "log_level",
        "choice",
        "warning",
        "Log level of the command line on stderr.",
        shared=True,
        choices=("debug", "info", "warning", "error"),
    ),
    SettingSpec(
        "sfincs.exe",
        "path",
        None,
        "SFINCS executable that you built from its GPL source; found on PATH when "
        "not set.",
    ),
    SettingSpec(
        "sfincs.library",
        "path",
        None,
        "SFINCS shared library (libsfincs) that the coupling loads through the BMI; "
        "found beside the SFINCS executable when not set.",
    ),
    SettingSpec(
        "sfincs.qext_unit",
        "choice",
        None,
        "Unit of qext in the SFINCS library: m3s (main since PR 355) or ms (v2.4.1). "
        "The coupling measures it; when set, another measured unit stops the run.",
        choices=("m3s", "ms"),
    ),
    SettingSpec(
        "sfincs.timeout_s",
        "number",
        7200.0,
        "Seconds one SFINCS run may take before it is stopped.",
    ),
    SettingSpec(
        "sfincs.threads",
        "integer",
        None,
        "OpenMP threads of one SFINCS run (OMP_NUM_THREADS); all cores when not set.",
    ),
    SettingSpec(
        "dflowfm.exe",
        "path",
        None,
        "D-Flow FM executable (dflowfm); found on PATH when not set.",
    ),
    SettingSpec(
        "dflowfm.image",
        "string",
        DEFAULT_DFLOWFM_IMAGE,
        "Docker image that runs D-Flow FM when no executable is found.",
    ),
    SettingSpec(
        "dflowfm.timeout_s",
        "number",
        7200.0,
        "Seconds one D-Flow FM run may take before it is stopped.",
    ),
    SettingSpec(
        "dflowfm.threads",
        "integer",
        None,
        "OpenMP threads of one D-Flow FM run; the engine's default when not set.",
    ),
    SettingSpec(
        "docker.exe",
        "path",
        "docker",
        "Docker command used to run the D-Flow FM image.",
    ),
    SettingSpec(
        "kartograf.exe",
        "path",
        None,
        "Kartograf command; found on PATH when not set.",
    ),
    SettingSpec(
        "kartograf.timeout_s",
        "number",
        3600.0,
        "Seconds one Kartograf download may take.",
    ),
)
"""Every setting of Hydraulik, in the order of ``config show``."""

_BY_KEY: Final = {spec.key: spec for spec in SETTINGS}


@dataclass(frozen=True)
class Setting:
    """A resolved setting: its value and where the value came from.

    Attributes
    ----------
    spec : SettingSpec
        Declaration of the key.
    value : object
        Resolved value; ``None`` when nothing sets it and there is no default.
    source : str
        ``option``, ``env:<NAME>``, ``file:[hydraulik]``, ``file:[nogat]`` or
        ``default``.
    """

    spec: SettingSpec
    value: object
    source: str

    @property
    def origin(self) -> tuple[str, str | None]:
        """Tuple of (str, str or None): ``source`` and ``name`` of ``config show``.

        ``option``, ``env``, ``file`` or ``default``, and the variable or the table
        (``None`` for the others).
        """
        kind, _, name = self.source.partition(":")
        return kind, name or None


class Settings:
    """The resolved settings of one run.

    Parameters
    ----------
    items : Mapping[str, Setting]
        Resolved settings by key.
    config_file : Path
        The settings file that was looked for.
    config_file_source : str
        ``NOGAT_CONFIG``, ``default`` or ``argument``.
    config_file_exists : bool
        Whether ``config_file`` exists.
    """

    def __init__(
        self,
        items: Mapping[str, Setting],
        config_file: Path,
        config_file_source: str,
        config_file_exists: bool,
    ) -> None:
        self._items = dict(items)
        self.config_file = config_file
        self.config_file_source = config_file_source
        self.config_file_exists = config_file_exists

    def __iter__(self) -> Iterator[Setting]:
        """Iterate over the resolved settings in the order of :data:`SETTINGS`."""
        return iter(self._items.values())

    def as_document(self) -> dict[str, Any]:
        """Return the ``hydraulik-config/1`` document that ``config show`` prints.

        Returns
        -------
        dict
            Every key with its value, its ``source`` (``option``, ``env``, ``file`` or
            ``default``) and ``name`` (the variable or the table, else ``None``), the
            settings file that was looked for, the credentials (none) and the store
            (DEV-18.6): the models root ``{root, source, name, exists, size_bytes}``,
            ``source`` ``default``, ``env`` or ``file`` and ``name`` the variable or the
            table (``None`` for the default), ``size_bytes`` ``None`` while the root is
            missing.
        """
        return {
            "schema": CONFIG_SCHEMA,
            "config_file": {
                "path": str(self.config_file),
                "source": self.config_file_source,
                "exists": self.config_file_exists,
            },
            "settings": [
                {
                    "key": item.spec.key,
                    "value": item.value,
                    "source": item.origin[0],
                    "name": item.origin[1],
                    "env": list(item.spec.env),
                    "description": item.spec.description,
                }
                for item in self
            ],
            "credentials": [],
            "store": self._store(),
        }

    def _store(self) -> dict[str, Any]:
        """Return the models root in the form of Kartograf's ``StoreInfo``."""
        item = self._setting("root")
        root = Path(str(item.value))
        source, name = item.origin
        exists = root.is_dir()
        return {
            "root": str(root),
            "source": source,
            "name": name,
            "exists": exists,
            "size_bytes": _tree_size(root) if exists else None,
        }

    def value(self, key: str) -> Any:
        """Return the value of ``key``.

        Parameters
        ----------
        key : str
            Dotted key from :data:`SETTINGS`.

        Returns
        -------
        object
            The resolved value; ``None`` when the key is not set.

        Raises
        ------
        InvalidInputError
            If ``key`` is not a setting of Hydraulik.
        """
        return self._setting(key).value

    def source(self, key: str) -> str:
        """Return where the value of ``key`` came from (see :class:`Setting`)."""
        return self._setting(key).source

    def _setting(self, key: str) -> Setting:
        try:
            return self._items[key]
        except KeyError:
            raise InvalidInputError(
                f"Unknown setting {key!r}",
                details={"option": key, "allowed": sorted(_BY_KEY)},
                reason="unknown_setting",
            ) from None


def config_file_path(environ: Mapping[str, str] | None = None) -> tuple[Path, str]:
    """Return the path of ``nogat.toml`` and how it was chosen.

    Parameters
    ----------
    environ : Mapping[str, str] or None, optional
        Environment to read; the process environment when ``None``.

    Returns
    -------
    tuple of (Path, str)
        ``NOGAT_CONFIG`` and the source ``NOGAT_CONFIG`` when the variable is set,
        else ``nogat.toml`` in the user configuration folder and ``default``.

    Examples
    --------
    >>> path, source = config_file_path({"NOGAT_CONFIG": "x.toml"})
    >>> path.name, source
    ('x.toml', 'NOGAT_CONFIG')
    """
    env = os.environ if environ is None else environ
    explicit = env.get("NOGAT_CONFIG", "")
    if explicit:
        return Path(explicit), "NOGAT_CONFIG"
    return platformdirs.user_config_path("nogat") / "nogat.toml", "default"


def _flatten(table: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Return a nested TOML table as a flat mapping with dotted keys."""
    flat: dict[str, Any] = {}
    for name, value in table.items():
        key = f"{prefix}{name}"
        if isinstance(value, Mapping):
            flat.update(_flatten(value, f"{key}."))
        else:
            flat[key] = value
    return flat


def _read_file(path: Path, explicit: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the flattened ``[hydraulik]`` and ``[nogat]`` tables of the file."""
    if not path.is_file():
        if explicit:
            raise NotFoundError(
                f"Settings file not found: {path}",
                details={"path": str(path)},
                hint="Unset NOGAT_CONFIG or point it to an existing nogat.toml.",
                reason="settings_file_missing",
            )
        return {}, {}
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise InputDataError(
            f"Settings file is not valid TOML: {path}: {exc}",
            details={"path": str(path)},
            hint="Fix the syntax of the file or remove it.",
            reason="invalid_settings_file",
        ) from exc
    tool = document.get("hydraulik", {})
    shared = document.get("nogat", {})
    if not isinstance(tool, Mapping) or not isinstance(shared, Mapping):
        raise InputDataError(
            f"[hydraulik] and [nogat] must be tables: {path}",
            details={"path": str(path)},
            reason="invalid_settings_file",
        )
    return _flatten(tool), _flatten(shared)


def _convert(spec: SettingSpec, raw: object, origin: str) -> object:
    """Return ``raw`` as the type of ``spec`` or raise ``validation_error``."""

    def bad(why: str) -> InvalidInputError:
        return InvalidInputError(
            f"Setting {spec.key} from {origin}: {why}",
            details={
                "option": spec.key,
                "source": origin,
                "value": str(raw),
                **({"allowed": list(spec.choices)} if spec.choices else {}),
            },
            hint=f"Set {spec.key} to a valid value or remove it.",
            reason="invalid_setting",
        )

    if spec.kind in ("string", "path", "directory"):
        if not isinstance(raw, str):
            raise bad("expected text")
        return str(Path(raw).expanduser()) if spec.kind == "directory" else raw
    if spec.kind == "choice":
        text = str(raw).lower()
        if text not in spec.choices:
            raise bad(f"expected one of {', '.join(spec.choices)}")
        return text
    if isinstance(raw, bool):
        raise bad("expected a number")
    try:
        number = float(str(raw)) if spec.kind == "number" else int(str(raw), 10)
    except (TypeError, ValueError):
        raise bad("expected a number") from None
    if number <= 0:
        raise bad("expected a positive number")
    return number


def _default(spec: SettingSpec, resolved: Mapping[str, Setting]) -> object:
    """Return the default of ``spec``; ``root`` follows the resolved ``data_dir``."""
    if spec.key == "data_dir":
        return str(platformdirs.user_data_path("nogat"))
    if spec.key == "root":
        return str(Path(str(resolved["data_dir"].value)) / "models")
    return spec.default


def _tree_size(root: Path) -> int:
    """Return the bytes of the files below ``root``; a hard-linked file counts once."""
    total = 0
    seen: set[tuple[int, int]] = set()
    pending = [root]
    while pending:
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        # On Windows DirEntry.stat() leaves st_nlink, st_ino and
                        # st_dev at 0; only os.stat() reads them there.
                        info = (
                            os.stat(entry.path, follow_symlinks=False)
                            if os.name == "nt"
                            else entry.stat(follow_symlinks=False)
                        )
                        if info.st_nlink > 1:
                            identity = (info.st_dev, info.st_ino)
                            if identity in seen:
                                continue
                            seen.add(identity)
                        total += info.st_size
        except OSError:
            continue  # a directory that vanished or cannot be listed
    return total


def load_settings(
    overrides: Mapping[str, object] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    config_file: Path | None = None,
) -> Settings:
    """Resolve every setting of Hydraulik (DEV-18.1).

    Parameters
    ----------
    overrides : Mapping[str, object] or None, optional
        Values of command-line options by dotted key; ``None`` entries are ignored.
    environ : Mapping[str, str] or None, optional
        Environment to read; the process environment when ``None``.
    config_file : Path or None, optional
        Settings file, which may be absent; by default ``NOGAT_CONFIG`` (which must
        exist) or the file in the user configuration folder of ``nogat``.

    Returns
    -------
    Settings
        The resolved settings with their sources.

    Raises
    ------
    InvalidInputError
        If a value has the wrong type or is not allowed, or a key in the file is
        not a setting of Hydraulik.
    NotFoundError
        If ``NOGAT_CONFIG`` names a file that does not exist.
    InputDataError
        If the settings file is not valid TOML.

    Examples
    --------
    >>> env = {"HYDRAULIK_LANG": "en"}
    >>> settings = load_settings(environ=env, config_file=Path("absent.toml"))
    >>> settings.value("lang"), settings.source("lang")
    ('en', 'env:HYDRAULIK_LANG')
    """
    env = os.environ if environ is None else environ
    if config_file is None:
        path, file_source = config_file_path(env)
        explicit = file_source == "NOGAT_CONFIG"
    else:
        path, file_source, explicit = config_file, "argument", False
    tool_table, shared_table = _read_file(path, explicit)
    unknown = sorted(set(tool_table) - set(_BY_KEY))
    if unknown:
        raise InvalidInputError(
            f"Unknown setting in [hydraulik] of {path}: {', '.join(unknown)}",
            details={
                "option": unknown[0],
                "allowed": sorted(_BY_KEY),
                "path": str(path),
            },
            hint="Remove the key or fix its spelling.",
            reason="unknown_setting",
        )
    given = {k: v for k, v in (overrides or {}).items() if v is not None}
    for key in given:
        if key not in _BY_KEY:
            raise InvalidInputError(
                f"Unknown setting {key!r}",
                details={"option": key, "allowed": sorted(_BY_KEY)},
                reason="unknown_setting",
            )
    items: dict[str, Setting] = {}
    for spec in SETTINGS:
        value: object = _default(spec, items)
        source = "default"
        if spec.key in given:
            value, source = _convert(spec, given[spec.key], "option"), "option"
        else:
            for name in spec.env:
                if env.get(name):
                    value = _convert(spec, env[name], name)
                    source = f"env:{name}"
                    break
            else:
                if spec.key in tool_table:
                    value = _convert(spec, tool_table[spec.key], "[hydraulik]")
                    source = "file:[hydraulik]"
                elif spec.shared and spec.key in shared_table:
                    value = _convert(spec, shared_table[spec.key], "[nogat]")
                    source = "file:[nogat]"
        items[spec.key] = Setting(spec, value, source)
    return Settings(items, path, file_source, path.is_file())
