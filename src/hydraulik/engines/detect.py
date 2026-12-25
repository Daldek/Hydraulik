"""Finding the external programs (ADR-0003, ADR-0019).

Hydraulik never bundles, installs or downloads an engine. It looks where the user
says (the settings of ``config show``), then on ``PATH``, and reports what it found
and what to do when it found nothing. SFINCS is only an executable that the user built
from its GPL source, with Hydraulik's recipe (:func:`sfincs_recipe_dir`) or otherwise,
never an image or a binary built by others; the shared library of the coupling is
looked for beside it. Looking never changes anything: the SFINCS version is read from
the banner that the program prints when it is started in an empty directory, D-Flow FM
is asked ``dflowfm --version`` in an empty directory, and its Docker image is only
inspected, never pulled. For that image, ``docker info`` also tells whether the daemon
runs rootless, which decides the user of the container (:func:`docker_user_options`).
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Final, Literal

from hydraulik._install import install_command
from hydraulik.data.kartograf import KartografCli, plain_output_problem
from hydraulik.documents import Bilingual
from hydraulik.exceptions import HydraulikError
from hydraulik.settings import DEFAULT_DFLOWFM_IMAGE, Settings

__all__ = [
    "DFLOWFM_COMMIT",
    "DFLOWFM_RELEASE",
    "DflowfmInstall",
    "EngineStatus",
    "SfincsInstall",
    "detect_dflowfm",
    "detect_kartograf",
    "detect_sfincs",
    "detect_sfincs_library",
    "detect_swmm",
    "dflowfm_recipe_dir",
    "docker_user_options",
    "find_kartograf",
    "inspect_kartograf",
    "sfincs_recipe_dir",
]

DFLOWFM_RELEASE: Final = "DIMRset_2027.01"
"""The Delft3D release Hydraulik's D-Flow FM writer targets and the recipe builds."""
DFLOWFM_COMMIT: Final = "c77c3eb1dde3970919f759cb6e48fbcf60843239"
"""The commit of the tag ``DIMRset_2027.01`` of github.com/Deltares/Delft3D."""

_PROBE_TIMEOUT_S: Final = 15.0
_KARTOGRAF_PROBE: Final = "elevation download"
"""The Kartograf command whose schema tells whether it writes plain files."""
_BANNER = re.compile(r"Build-Revision:\s*\$Rev:\s*(?P<version>[^\n]+)")
_DFLOWFM_VERSION = re.compile(
    r"D-Flow FM Version (?P<version>\d+\.\d+\.\d+(?:\.[^,\s]+)?)"
)
_DFLOWFM_SOURCE = re.compile(r"^Source:\s*(?P<source>\S+)", re.MULTILINE)
_DFLOWFM_LABELS: Final = ("nl.deltares.delft3d.tag", "org.opencontainers.image.version")
"""Image labels that name the release, in the order they are read."""


@dataclass(frozen=True)
class EngineStatus:
    """What was found of one external program.

    Attributes
    ----------
    name : str
        ``sfincs``, ``sfincs-library``, ``d-flow-fm``, ``swmm`` or ``kartograf``.
    found : bool
        True when the program can be used.
    via : str or None
        How it was found: ``setting``, ``path``, ``executable`` (the SFINCS library
        beside the SFINCS executable), ``docker`` (the D-Flow FM image) or ``python``.
    location : str or None
        The executable, the library, the image or the package version.
    version : str or None
        The version the program reports; for D-Flow FM the release it was built from
        (``DIMRset_...``) when it says one, otherwise its kernel version.
    detail : str
        One line on what was looked at, with its Polish text (``Bilingual``).
    hint : str or None
        What to do when it was not found, or when what was found is not the release
        Hydraulik is written for; with its Polish text.
    """

    name: str
    found: bool
    via: str | None
    location: str | None
    version: str | None
    detail: str
    hint: str | None = None


@dataclass(frozen=True)
class SfincsInstall:
    """The SFINCS executable that runs a model directory (ADR-0019).

    Attributes
    ----------
    command : tuple of str
        The program; a command of several words is run as given, so a launcher can be
        part of it.
    version : str or None
        The version it reported.
    """

    command: tuple[str, ...]
    version: str | None = None


@dataclass(frozen=True)
class DflowfmInstall:
    """A D-Flow FM that can run a model directory.

    Attributes
    ----------
    kind : {"exe", "docker"}
        A program on this machine or a container image.
    command : tuple of str
        The program (``exe``) or the Docker command (``docker``).
    image : str or None
        The image of a Docker install.
    version : str or None
        The kernel version that ``dflowfm --version`` printed (``1.2.184.<build>``);
        ``None`` for an image, which is only inspected.
    source : str or None
        The release it was built from: the ``Source:`` line of ``dflowfm --version``
        or the label of the image; ``None`` when it does not say. Compare it with
        `DFLOWFM_RELEASE`.
    rootless : bool
        True when the Docker daemon of a Docker install runs rootless.
    """

    kind: Literal["exe", "docker"]
    command: tuple[str, ...]
    image: str | None = None
    version: str | None = None
    source: str | None = None
    rootless: bool = False


def docker_user_options(rootless: bool) -> list[str]:
    """Return the ``docker run`` options that make the files of a run the caller's.

    A rootful daemon on Linux or macOS runs the container as ``--user uid:gid`` of the
    caller. A rootless daemon maps the root of the container to the caller and any
    other uid to a subordinate one that cannot use the mounted directory, so the
    container keeps its root. On Windows there is no uid; Docker Desktop maps the owner.

    Parameters
    ----------
    rootless : bool
        True when the daemon runs rootless (``DflowfmInstall.rootless``).

    Returns
    -------
    list of str
        ``["--user", "<uid>:<gid>"]`` or an empty list.
    """
    if sys.platform == "win32" or rootless:  # the platform first: mypy narrows on it
        return []
    return ["--user", f"{os.getuid()}:{os.getgid()}"]


def _docker_rootless(docker: str) -> bool:
    """Tell whether the daemon of ``docker`` runs rootless; False when it cannot say.

    ``docker info`` lists ``name=rootless`` among the security options of a rootless
    daemon.
    """
    try:
        done = _run([docker, "info", "--format", "{{json .SecurityOptions}}"])
    except (OSError, subprocess.TimeoutExpired):
        return False
    if done.returncode != 0:
        return False
    try:
        options = json.loads(done.stdout.strip() or "null")
    except json.JSONDecodeError:
        return False
    if not isinstance(options, list):
        return False
    return any("name=rootless" in str(option).split(",") for option in options)


def _docker_found(rootless: bool) -> Bilingual:
    """Return the start of the detail of an image that the local Docker has."""
    if rootless:
        return Bilingual(
            "image present in the local rootless Docker",
            "obraz jest w lokalnym Dockerze bez uprawnień administratora (rootless)",
        )
    return Bilingual(
        "image present in the local Docker", "obraz jest w lokalnym Dockerze"
    )


def _missing_file(setting: str, value: object) -> Bilingual:
    """Return the detail of a setting that names a file that does not exist."""
    return Bilingual(
        f"{setting} names a file that does not exist: {value}",
        f"{setting} wskazuje plik, którego nie ma: {value}",
    )


def _fix_setting(setting: str, variable: str) -> Bilingual:
    """Return the hint of a setting that names a file that does not exist."""
    return Bilingual(
        f"Fix {setting} ({variable}) or unset it.",
        f"Popraw {setting} ({variable}) albo usuń to ustawienie.",
    )


def _run(
    command: list[str], cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=_PROBE_TIMEOUT_S,
        check=False,
        encoding="utf-8",
        errors="replace",
    )


def _sfincs_banner_version(executable: str) -> str | None:
    """Return the version printed in the banner of a SFINCS executable, or ``None``."""
    with tempfile.TemporaryDirectory(prefix="hydraulik-probe-") as empty:
        try:
            done = _run([executable], Path(empty))
        except (OSError, subprocess.TimeoutExpired):
            return None
    match = _BANNER.search(done.stdout + done.stderr)
    return match["version"].strip() if match else None


def sfincs_recipe_dir() -> Path:
    """Return the directory of Hydraulik's recipe that builds SFINCS from its source.

    The recipe (``build-sfincs.sh``, ``NOTES.txt``) ships inside the package; the user
    runs it, Hydraulik never does (ADR-0019).

    Returns
    -------
    Path
        The installed directory that holds ``build-sfincs.sh``.
    """
    return Path(str(resources.files("hydraulik").joinpath("_data", "sfincs")))


def _sfincs_recipe_command() -> str:
    """Return the command that runs the SFINCS recipe, its script path quoted."""
    script = shlex.quote(str(sfincs_recipe_dir() / "build-sfincs.sh"))
    return f"bash {script} --prefix DIR"


def _sfincs_build_hint() -> Bilingual:
    command = _sfincs_recipe_command()
    return Bilingual(
        "Build SFINCS from its GPL source with Hydraulik's recipe: "
        f"{command} (it needs gfortran, the autotools and the "
        "netCDF-C development files, about 1 GB of disk and a few minutes; --check "
        "shows the plan without doing anything), then set HYDRAULIK_SFINCS_EXE to "
        "DIR/bin/sfincs.",
        "Zbuduj SFINCS ze źródeł (licencja GPL) skryptem Hydraulika: "
        f"{command} (potrzebne są gfortran, narzędzia autotools i pliki "
        "programistyczne netCDF-C, około 1 GB miejsca na dysku i kilka minut; --check "
        "pokazuje plan i niczego nie robi), a potem ustaw HYDRAULIK_SFINCS_EXE na "
        "DIR/bin/sfincs.",
    )


_ON_PATH: Final = Bilingual("executable on PATH", "program znaleziony na PATH")


def _executable(setting: str) -> Bilingual:
    """Return the detail of a program that a setting names."""
    return Bilingual(f"executable from {setting}", f"program wskazany przez {setting}")


def _sfincs_executable(settings: Settings) -> tuple[str | None, str | None]:
    """Return the SFINCS executable and how it was found, without starting it.

    ``sfincs.exe`` first, then ``sfincs`` on ``PATH``. A ``sfincs.exe`` that names a
    missing file gives ``(None, "setting")``: it is never replaced by another.
    """
    configured = settings.value("sfincs.exe")
    if configured:
        path = shutil.which(str(configured)) or (
            str(configured) if Path(str(configured)).is_file() else None
        )
        return path, "setting"
    on_path = shutil.which("sfincs")
    return (on_path, "path") if on_path else (None, None)


def detect_sfincs(settings: Settings) -> tuple[EngineStatus, SfincsInstall | None]:
    """Find the SFINCS executable that you built: a setting, then ``PATH`` (ADR-0019).

    ``sfincs.exe`` first, then ``sfincs`` on ``PATH``; a ``sfincs.exe`` that names a
    missing file is reported as such and is not replaced by another. Nothing else is
    looked at: no image, no download. When there is no executable, the hint names the
    recipe that builds SFINCS from its GPL source (:func:`sfincs_recipe_dir`).

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    tuple of (EngineStatus, SfincsInstall or None)
        What was found and how to run it; ``None`` when nothing was found.
    """
    path, via = _sfincs_executable(settings)
    if path is None and via == "setting":
        configured = settings.value("sfincs.exe")
        return (
            EngineStatus(
                "sfincs",
                False,
                None,
                str(configured),
                None,
                _missing_file("sfincs.exe", configured),
                _fix_setting("sfincs.exe", "HYDRAULIK_SFINCS_EXE"),
            ),
            None,
        )
    if path is None:
        return (
            EngineStatus(
                "sfincs",
                False,
                None,
                None,
                None,
                Bilingual(
                    "sfincs.exe is not set and there is no sfincs on PATH",
                    "sfincs.exe nie jest ustawione, a na PATH nie ma sfincs",
                ),
                _sfincs_build_hint(),
            ),
            None,
        )
    version = _sfincs_banner_version(path)
    detail = _executable("sfincs.exe") if via == "setting" else _ON_PATH
    status = EngineStatus("sfincs", True, via, path, version, detail)
    return status, SfincsInstall((path,), version)


def dflowfm_recipe_dir() -> Path:
    """Return the directory of Hydraulik's recipe that builds the D-Flow FM image.

    The recipe (``build-dflowfm.sh``, ``Dockerfile``, ``NOTES.txt``) ships inside the
    package; the user runs it, Hydraulik never does.

    Returns
    -------
    Path
        The installed directory that holds ``build-dflowfm.sh``.
    """
    return Path(str(resources.files("hydraulik").joinpath("_data", "dflowfm")))


def _dflowfm_build_hint(image: str) -> Bilingual:
    script = shlex.quote(str(dflowfm_recipe_dir() / "build-dflowfm.sh"))
    option = "" if image == DEFAULT_DFLOWFM_IMAGE else f" --image {shlex.quote(image)}"
    return Bilingual(
        f"Build the image with Hydraulik's recipe: bash {script}{option} (it needs "
        "Docker with BuildKit, about 25-35 GB of disk and 3-10 h; --check shows the "
        "plan without doing anything), or set HYDRAULIK_DFLOWFM_EXE to a dflowfm "
        f"built from {DFLOWFM_RELEASE}. Hydraulik never installs or pulls an engine.",
        f"Zbuduj obraz skryptem Hydraulika: bash {script}{option} (potrzebny jest "
        "Docker z BuildKit, około 25-35 GB miejsca na dysku i 3-10 h; --check pokazuje "
        "plan i niczego nie robi) albo ustaw HYDRAULIK_DFLOWFM_EXE na dflowfm "
        f"zbudowany z {DFLOWFM_RELEASE}. Hydraulik sam nie instaluje ani nie pobiera "
        "silników.",
    )


def _dflowfm_release(
    found: Bilingual, source: str | None, image: str
) -> tuple[Bilingual, Bilingual | None]:
    """Return the detail and the hint of a D-Flow FM built from ``source``."""
    if source == DFLOWFM_RELEASE:
        detail = Bilingual(
            f"{found}, release {source} (the pinned release)",
            f"{found.polish}, wydanie {source} (to, dla którego napisano Hydraulika)",
        )
        return detail, None
    said = f"release {source}" if source else "release unknown"
    said_pl = f"wydanie {source}" if source else "nieznane wydanie"
    detail = Bilingual(
        f"{found}, {said}, not the pinned release {DFLOWFM_RELEASE}",
        f"{found.polish}, {said_pl}, a nie {DFLOWFM_RELEASE}",
    )
    build = _dflowfm_build_hint(image)
    hint = Bilingual(
        f"This D-Flow FM is not from {DFLOWFM_RELEASE}, the release Hydraulik is "
        f"written for; its results may differ. {build}",
        f"Ten D-Flow FM nie pochodzi z {DFLOWFM_RELEASE}, wydania, dla którego "
        f"napisano Hydraulika; jego wyniki mogą się różnić. {build.polish}",
    )
    return detail, hint


def _dflowfm_exe(
    path: str, via: str, found: Bilingual, image: str
) -> tuple[EngineStatus, DflowfmInstall]:
    """Ask an executable for its version; it runs in an empty directory."""
    with tempfile.TemporaryDirectory(prefix="hydraulik-probe-") as empty:
        try:
            done = _run([path, "--version"], Path(empty))
            text = done.stdout + done.stderr if done.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            text = ""
    version_match = _DFLOWFM_VERSION.search(text)
    source_match = _DFLOWFM_SOURCE.search(text)
    version = version_match["version"] if version_match else None
    source = source_match["source"] if source_match else None
    if source == "Unknown":
        source = None
    if version is None:
        found = Bilingual(
            f"{found} (dflowfm --version printed no D-Flow FM version)",
            f"{found.polish} (dflowfm --version nie podał wersji D-Flow FM)",
        )
    else:
        found = Bilingual(
            f"{found}, D-Flow FM {version}", f"{found.polish}, D-Flow FM {version}"
        )
    detail, hint = _dflowfm_release(found, source, image)
    status = EngineStatus("d-flow-fm", True, via, path, source or version, detail, hint)
    return status, DflowfmInstall("exe", (path,), None, version, source)


def detect_dflowfm(settings: Settings) -> tuple[EngineStatus, DflowfmInstall | None]:
    """Find a D-Flow FM that can run a model: a setting, ``PATH`` or a Docker image.

    The first that works wins: ``dflowfm.exe``, ``dflowfm`` on ``PATH``, then the
    image of ``dflowfm.image`` that the local Docker already has (``docker image
    inspect``; nothing is pulled). A ``dflowfm.exe`` that names a missing file is
    reported as such and is not replaced by another. The kernel version (1.2.184) is
    the same in several releases, so the release is read from the ``Source:`` line of
    ``dflowfm --version`` or from the image labels and compared with
    `DFLOWFM_RELEASE`; another or an unknown release is found, with a hint.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    tuple of (EngineStatus, DflowfmInstall or None)
        What was found and how to run it; ``None`` when nothing was found.
    """
    image = str(settings.value("dflowfm.image"))
    configured = settings.value("dflowfm.exe")
    if configured:
        path = shutil.which(str(configured)) or (
            str(configured) if Path(str(configured)).is_file() else None
        )
        if path is None:
            return (
                EngineStatus(
                    "d-flow-fm",
                    False,
                    None,
                    str(configured),
                    None,
                    _missing_file("dflowfm.exe", configured),
                    _fix_setting("dflowfm.exe", "HYDRAULIK_DFLOWFM_EXE"),
                ),
                None,
            )
        return _dflowfm_exe(path, "setting", _executable("dflowfm.exe"), image)
    on_path = shutil.which("dflowfm")
    if on_path:
        return _dflowfm_exe(on_path, "path", _ON_PATH, image)
    return _detect_docker_dflowfm(settings, image)


def _detect_docker_dflowfm(
    settings: Settings, image: str
) -> tuple[EngineStatus, DflowfmInstall | None]:
    docker = shutil.which(str(settings.value("docker.exe")))
    hint = _dflowfm_build_hint(image)
    if docker is None:
        return (
            EngineStatus(
                "d-flow-fm",
                False,
                None,
                None,
                None,
                Bilingual(
                    "no dflowfm executable and no Docker command were found",
                    "nie znaleziono ani programu dflowfm, ani polecenia docker",
                ),
                hint,
            ),
            None,
        )
    try:
        done = _run(
            [docker, "image", "inspect", "--format", "{{json .Config.Labels}}", image]
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (
            EngineStatus(
                "d-flow-fm",
                False,
                None,
                image,
                None,
                Bilingual(
                    f"docker did not answer: {exc}", f"docker nie odpowiedział: {exc}"
                ),
                hint,
            ),
            None,
        )
    if done.returncode != 0:
        why = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no answer"]
        return (
            EngineStatus(
                "d-flow-fm",
                False,
                None,
                image,
                None,
                Bilingual(
                    f"docker has no image {image}: {why[0]}",
                    f"docker nie ma obrazu {image}: {why[0]}",
                ),
                hint,
            ),
            None,
        )
    try:
        labels = json.loads(done.stdout.strip() or "null")
    except json.JSONDecodeError:
        labels = None
    if not isinstance(labels, dict):
        labels = {}
    source = next(
        (str(labels[key]) for key in _DFLOWFM_LABELS if labels.get(key)), None
    )
    rootless = _docker_rootless(docker)
    detail, release_hint = _dflowfm_release(_docker_found(rootless), source, image)
    status = EngineStatus(
        "d-flow-fm", True, "docker", image, source, detail, release_hint
    )
    return status, DflowfmInstall("docker", (docker,), image, None, source, rootless)


def _library_name() -> str:
    """Return the file name of the SFINCS shared library on this platform."""
    if sys.platform == "win32":
        return "sfincs.dll"
    if sys.platform == "darwin":
        return "libsfincs.dylib"
    return "libsfincs.so"


def _library_places(executable: str) -> tuple[Path, Path]:
    """Return where the library of the build of ``executable`` lies.

    ``make install`` puts the program in ``<prefix>/bin`` and the library in
    ``<prefix>/lib``; a build that keeps both in one directory has it beside the
    program. A link to the program counts as the program it points to.
    """
    folder = Path(executable).resolve().parent
    name = _library_name()
    return folder.parent / "lib" / name, folder / name


def _library_hint() -> Bilingual:
    command, library = _sfincs_recipe_command(), _library_name()
    return Bilingual(
        f"Build SFINCS with Hydraulik's recipe: {command} puts "
        f"{library} in DIR/lib beside DIR/bin/sfincs, where it is found when "
        "HYDRAULIK_SFINCS_EXE names DIR/bin/sfincs; or name your own build of the "
        "library in HYDRAULIK_SFINCS_LIBRARY. Set HYDRAULIK_SFINCS_QEXT_UNIT=ms for "
        "SFINCS v2.4.1 or older.",
        f"Zbuduj SFINCS skryptem Hydraulika: {command} umieszcza {library} w DIR/lib "
        "obok DIR/bin/sfincs, gdzie Hydraulik ją znajdzie, gdy HYDRAULIK_SFINCS_EXE "
        "wskazuje DIR/bin/sfincs; albo wskaż własną bibliotekę w "
        "HYDRAULIK_SFINCS_LIBRARY. Dla SFINCS v2.4.1 i starszych ustaw "
        "HYDRAULIK_SFINCS_QEXT_UNIT=ms.",
    )


def detect_sfincs_library(settings: Settings) -> EngineStatus:
    """Find the SFINCS shared library that the coupling loads through the BMI.

    ``sfincs.library`` when it is set; otherwise the library of the build that the
    SFINCS executable of :func:`detect_sfincs` belongs to: ``<prefix>/lib`` beside
    ``<prefix>/bin/sfincs``, as Hydraulik's recipe installs them, or the directory of
    the program (ADR-0019). The file is not loaded: loading a library into the process
    cannot be undone.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    EngineStatus
        ``found`` when ``sfincs.library`` names an existing file or, without it, when
        the build of the SFINCS executable has the library.
    """
    unit = settings.value("sfincs.qext_unit")
    configured = settings.value("sfincs.library")
    if configured:
        path = Path(str(configured))
        if not path.is_file():
            return EngineStatus(
                "sfincs-library",
                False,
                None,
                str(path),
                None,
                _missing_file("sfincs.library", path),
                _library_hint(),
            )
        return EngineStatus(
            "sfincs-library",
            True,
            "setting",
            str(path.resolve()),
            None,
            Bilingual(
                f"library from sfincs.library, qext unit {unit}",
                f"biblioteka wskazana przez sfincs.library, jednostka qext {unit}",
            ),
        )
    executable, _ = _sfincs_executable(settings)
    if executable is None:
        return EngineStatus(
            "sfincs-library",
            False,
            None,
            None,
            None,
            Bilingual(
                "sfincs.library is not set and there is no SFINCS executable to look "
                "beside",
                "sfincs.library nie jest ustawione i nie ma programu SFINCS, obok "
                "którego można jej szukać",
            ),
            _library_hint(),
        )
    places = _library_places(executable)
    library = next((place for place in places if place.is_file()), None)
    if library is None:
        return EngineStatus(
            "sfincs-library",
            False,
            None,
            None,
            None,
            Bilingual(
                f"sfincs.library is not set and the build of {executable} has no "
                f"{places[0].name} ({places[0].parent} or {places[1].parent})",
                f"sfincs.library nie jest ustawione, a przy {executable} nie ma "
                f"{places[0].name} ({places[0].parent} ani {places[1].parent})",
            ),
            _library_hint(),
        )
    return EngineStatus(
        "sfincs-library",
        True,
        "executable",
        str(library),
        None,
        Bilingual(
            f"library beside the SFINCS executable {executable}, qext unit {unit}",
            f"biblioteka obok programu SFINCS {executable}, jednostka qext {unit}",
        ),
    )


def detect_swmm() -> EngineStatus:
    """Find SWMM: the ``pyswmm`` package, which carries the engine in ``swmm-toolkit``.

    Returns
    -------
    EngineStatus
        ``found`` when ``pyswmm`` can be imported; the version is the one of the
        package.
    """
    if importlib.util.find_spec("pyswmm") is None:
        return EngineStatus(
            "swmm",
            False,
            None,
            None,
            None,
            Bilingual(
                "the Python package pyswmm is not installed",
                "pakiet Pythona pyswmm nie jest zainstalowany",
            ),
            Bilingual(
                f"Install it: {install_command('swmm')}",
                f"Zainstaluj go: {install_command('swmm')}",
            ),
        )
    version = importlib.metadata.version("pyswmm")
    try:
        toolkit = importlib.metadata.version("swmm-toolkit")
        detail = Bilingual(
            f"pyswmm {version} with swmm-toolkit {toolkit}",
            f"pyswmm {version} z swmm-toolkit {toolkit}",
        )
    except importlib.metadata.PackageNotFoundError:
        detail = Bilingual(f"pyswmm {version}", f"pyswmm {version}")
    return EngineStatus("swmm", True, "python", "pyswmm", version, detail)


def find_kartograf(settings: Settings) -> tuple[EngineStatus, tuple[str, ...] | None]:
    """Find the Kartograf command that downloads terrain and land cover.

    A Kartograf counts as found only when it writes plain files: its schema of
    ``elevation download`` must declare ``output_dir`` with ``path_role: output``
    (DEV-19.1). A Kartograf without the data-output convention has ``output_dir`` as
    the root of a versioned store, and ``--output-dir`` would write a store into the
    directory of the user, so it is reported as unusable and says why.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    tuple of (EngineStatus, tuple of str or None)
        What was found and the command that runs it; ``None`` when nothing usable was
        found. A status that is not ``found`` and has a ``via`` is a Kartograf that
        runs but cannot write plain files.
    """
    configured = settings.value("kartograf.exe")
    path = shutil.which(str(configured or "kartograf")) or (
        str(configured) if configured and Path(str(configured)).is_file() else None
    )
    hint = Bilingual(
        "Install Kartograf (github.com/Daldek/Kartograf) or set kartograf.exe.",
        "Zainstaluj Kartografa (github.com/Daldek/Kartograf) albo ustaw kartograf.exe.",
    )
    if path is None:
        return (
            EngineStatus(
                "kartograf",
                False,
                None,
                str(configured) if configured else None,
                None,
                Bilingual(
                    "the kartograf command was not found",
                    "nie znaleziono polecenia kartograf",
                ),
                hint,
            ),
            None,
        )
    via = "setting" if configured else "path"
    return inspect_kartograf(
        (path,),
        via,
        timeout_s=float(settings.value("kartograf.timeout_s")),
    )


def inspect_kartograf(
    words: tuple[str, ...], via: str, *, timeout_s: float
) -> tuple[EngineStatus, tuple[str, ...] | None]:
    """Look at a Kartograf command: its version and whether it writes plain files.

    Parameters
    ----------
    words : tuple of str
        The command that runs Kartograf; its first word is the program.
    via : str
        How the command was found (``setting`` or ``path``).
    timeout_s : float
        Seconds a call of Kartograf that fetches data may take (for the command that
        is returned).

    Returns
    -------
    tuple of (EngineStatus, tuple of str or None)
        ``found`` and ``words`` when ``commands schema --command "elevation
        download"`` declares ``output_dir`` with ``path_role: output``; otherwise a
        status that says why not and ``None``.
    """
    cli = KartografCli(words, timeout_s=timeout_s, probe_timeout_s=_PROBE_TIMEOUT_S)
    version = cli.version()
    try:
        problem = plain_output_problem(cli.schema(_KARTOGRAF_PROBE))
    except HydraulikError as exc:
        problem = str(exc)
    if problem is not None:
        return (
            EngineStatus(
                "kartograf",
                False,
                via,
                words[0],
                version,
                Bilingual(
                    f"{version or 'kartograf'} runs, but {problem}",
                    f"{version or 'kartograf'} działa, ale: {problem}",
                ),
                Bilingual(
                    "Use a Kartograf that implements the data-output convention (Nogat "
                    "DEV section 19, `--output-dir` writes plain files); `terrain "
                    "download` cannot run without it.",
                    "Użyj Kartografa, którego `--output-dir` zapisuje zwykłe pliki "
                    "(Nogat DEV, rozdział 19); bez niego `terrain download` nie "
                    "działa.",
                ),
            ),
            None,
        )
    return (
        EngineStatus(
            "kartograf",
            True,
            via,
            words[0],
            version,
            Bilingual(
                "command found; --output-dir writes plain files",
                "polecenie znalezione; --output-dir zapisuje zwykłe pliki",
            ),
        ),
        words,
    )


def detect_kartograf(settings: Settings) -> EngineStatus:
    """Report the Kartograf that ``terrain download`` would use.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    EngineStatus
        ``found`` when ``kartograf.exe`` or ``kartograf`` on ``PATH`` runs and writes
        plain files (:func:`find_kartograf`); the version is the one ``kartograf
        --version`` prints.
    """
    return find_kartograf(settings)[0]
