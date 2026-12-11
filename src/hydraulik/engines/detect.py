"""Finding the external programs (ADR-0003).

Hydraulik never bundles, installs or downloads an engine. It looks where the user
says (the settings of ``config show``), then on ``PATH``, and reports what it found
and what to do when it found nothing. Looking never changes anything: the SFINCS
version is read from the banner that the program prints when it is started in an empty
directory, D-Flow FM is asked ``dflowfm --version`` in an empty directory, and a Docker
image is only inspected, never pulled. For a Docker image, ``docker info`` also tells
whether the daemon runs rootless, which decides the user of the container
(:func:`docker_user_options`).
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

from hydraulik.data.kartograf import KartografCli, plain_output_problem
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
]

DFLOWFM_RELEASE: Final = "DIMRset_2027.01"
"""The Delft3D release Hydraulik's D-Flow FM writer targets and the recipe builds."""
DFLOWFM_COMMIT: Final = "c77c3eb1dde3970919f759cb6e48fbcf60843239"
"""The commit of the tag ``DIMRset_2027.01`` of github.com/Deltares/Delft3D."""

_PROBE_TIMEOUT_S: Final = 15.0
_KARTOGRAF_PROBE: Final = "elevation download"
"""The Kartograf command whose schema tells whether it writes plain files."""
_BANNER = re.compile(r"Build-Revision:\s*\$Rev:\s*(?P<version>[^\n]+)")
_TAG = re.compile(r"sfincs-(?P<version>v[0-9][^\s]*)")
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
        How it was found: ``setting``, ``path``, ``docker`` or ``python``.
    location : str or None
        The executable, the library, the image or the package version.
    version : str or None
        The version the program reports; for D-Flow FM the release it was built from
        (``DIMRset_...``) when it says one, otherwise its kernel version.
    detail : str
        One line on what was looked at.
    hint : str or None
        What to do when it was not found, or when what was found is not the release
        Hydraulik is written for.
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
    """A SFINCS that can run a model directory.

    Attributes
    ----------
    kind : {"exe", "docker"}
        A program on this machine or a container image.
    command : tuple of str
        The program (``exe``) or the Docker command (``docker``).
    image : str or None
        The image of a Docker install.
    version : str or None
        The version it reported.
    rootless : bool
        True when the Docker daemon of a Docker install runs rootless.
    """

    kind: Literal["exe", "docker"]
    command: tuple[str, ...]
    image: str | None = None
    version: str | None = None
    rootless: bool = False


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
        True when the daemon runs rootless (``SfincsInstall.rootless``,
        ``DflowfmInstall.rootless``).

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


def _docker_found(rootless: bool) -> str:
    """Return the start of the detail of an image that the local Docker has."""
    daemon = "rootless Docker" if rootless else "Docker"
    return f"image present in the local {daemon}"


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


def detect_sfincs(settings: Settings) -> tuple[EngineStatus, SfincsInstall | None]:
    """Find a SFINCS that can run a model: a setting, ``PATH`` or a Docker image.

    The first that works wins: ``sfincs.exe``, ``sfincs`` on ``PATH``, then the Docker
    image of ``sfincs.image`` through ``docker.exe``. A ``sfincs.exe`` that names a
    missing file is reported as such and is not replaced by another.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    tuple of (EngineStatus, SfincsInstall or None)
        What was found and how to run it; ``None`` when nothing was found.
    """
    configured = settings.value("sfincs.exe")
    if configured:
        path = shutil.which(str(configured)) or (
            str(configured) if Path(str(configured)).is_file() else None
        )
        if path is None:
            return (
                EngineStatus(
                    "sfincs",
                    False,
                    None,
                    str(configured),
                    None,
                    f"sfincs.exe names a file that does not exist: {configured}",
                    "Fix sfincs.exe (HYDRAULIK_SFINCS_EXE) or unset it.",
                ),
                None,
            )
        version = _sfincs_banner_version(path)
        status = EngineStatus(
            "sfincs", True, "setting", path, version, "executable from sfincs.exe"
        )
        return status, SfincsInstall("exe", (path,), None, version)
    on_path = shutil.which("sfincs")
    if on_path:
        version = _sfincs_banner_version(on_path)
        status = EngineStatus(
            "sfincs", True, "path", on_path, version, "executable on PATH"
        )
        return status, SfincsInstall("exe", (on_path,), None, version)
    return _detect_docker_sfincs(settings)


def _detect_docker_sfincs(
    settings: Settings,
) -> tuple[EngineStatus, SfincsInstall | None]:
    image = str(settings.value("sfincs.image"))
    docker = shutil.which(str(settings.value("docker.exe")))
    install_hint = (
        "Install SFINCS from https://download.deltares.nl/sfincs and set "
        "HYDRAULIK_SFINCS_EXE, or install Docker and pull the image "
        f"(docker pull {image}). Hydraulik never installs or pulls an engine."
    )
    if docker is None:
        return (
            EngineStatus(
                "sfincs",
                False,
                None,
                None,
                None,
                "no sfincs executable and no Docker command were found",
                install_hint,
            ),
            None,
        )
    try:
        done = _run([docker, "image", "inspect", image])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (
            EngineStatus(
                "sfincs",
                False,
                None,
                image,
                None,
                f"docker did not answer: {exc}",
                install_hint,
            ),
            None,
        )
    if done.returncode != 0:
        why = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["no answer"]
        return (
            EngineStatus(
                "sfincs",
                False,
                None,
                image,
                None,
                f"docker has no image {image}: {why[0]}",
                install_hint,
            ),
            None,
        )
    tag = _TAG.search(image)
    version = tag["version"] if tag else None
    rootless = _docker_rootless(docker)
    status = EngineStatus(
        "sfincs", True, "docker", image, version, _docker_found(rootless)
    )
    return status, SfincsInstall("docker", (docker,), image, version, rootless)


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


def _dflowfm_build_hint(image: str) -> str:
    script = shlex.quote(str(dflowfm_recipe_dir() / "build-dflowfm.sh"))
    option = "" if image == DEFAULT_DFLOWFM_IMAGE else f" --image {shlex.quote(image)}"
    return (
        f"Build the image with Hydraulik's recipe: bash {script}{option} (it needs "
        "Docker with BuildKit, about 25-35 GB of disk and 3-10 h; --check shows the "
        "plan without doing anything), or set HYDRAULIK_DFLOWFM_EXE to a dflowfm "
        f"built from {DFLOWFM_RELEASE}. Hydraulik never installs or pulls an engine."
    )


def _dflowfm_release(
    found: str, source: str | None, image: str
) -> tuple[str, str | None]:
    """Return the detail and the hint of a D-Flow FM built from ``source``."""
    if source == DFLOWFM_RELEASE:
        return f"{found}, release {source} (the pinned release)", None
    said = f"release {source}" if source else "release unknown"
    detail = f"{found}, {said}, not the pinned release {DFLOWFM_RELEASE}"
    hint = (
        f"This D-Flow FM is not from {DFLOWFM_RELEASE}, the release Hydraulik is "
        "written for; its results may differ. " + _dflowfm_build_hint(image)
    )
    return detail, hint


def _dflowfm_exe(
    path: str, via: str, found: str, image: str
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
        found += " (dflowfm --version printed no D-Flow FM version)"
    else:
        found += f", D-Flow FM {version}"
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
                    f"dflowfm.exe names a file that does not exist: {configured}",
                    "Fix dflowfm.exe (HYDRAULIK_DFLOWFM_EXE) or unset it.",
                ),
                None,
            )
        return _dflowfm_exe(path, "setting", "executable from dflowfm.exe", image)
    on_path = shutil.which("dflowfm")
    if on_path:
        return _dflowfm_exe(on_path, "path", "executable on PATH", image)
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
                "no dflowfm executable and no Docker command were found",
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
                f"docker did not answer: {exc}",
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
                f"docker has no image {image}: {why[0]}",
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


def detect_sfincs_library(settings: Settings) -> EngineStatus:
    """Find the SFINCS shared library that the coupling loads through the BMI.

    The file is not loaded: loading a library into the process cannot be undone.

    Parameters
    ----------
    settings : Settings
        The resolved settings.

    Returns
    -------
    EngineStatus
        ``found`` when ``sfincs.library`` names an existing file.
    """
    configured = settings.value("sfincs.library")
    hint = (
        "Build SFINCS from its sources with `--enable-shared` and set "
        "HYDRAULIK_SFINCS_LIBRARY to libsfincs (the Docker image has no library). "
        "Set HYDRAULIK_SFINCS_QEXT_UNIT=ms for SFINCS v2.4.1 or older."
    )
    if not configured:
        return EngineStatus(
            "sfincs-library", False, None, None, None, "sfincs.library is not set", hint
        )
    path = Path(str(configured))
    if not path.is_file():
        return EngineStatus(
            "sfincs-library",
            False,
            None,
            str(path),
            None,
            f"sfincs.library names a file that does not exist: {path}",
            hint,
        )
    return EngineStatus(
        "sfincs-library",
        True,
        "setting",
        str(path.resolve()),
        None,
        f"library from sfincs.library, qext unit {settings.value('sfincs.qext_unit')}",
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
            "the Python package pyswmm is not installed",
            "Install it: uv add 'hydraulik[swmm]'",
        )
    version = importlib.metadata.version("pyswmm")
    try:
        toolkit = importlib.metadata.version("swmm-toolkit")
        detail = f"pyswmm {version} with swmm-toolkit {toolkit}"
    except importlib.metadata.PackageNotFoundError:
        detail = f"pyswmm {version}"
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
    hint = "Install Kartograf (github.com/Daldek/Kartograf) or set kartograf.exe."
    if path is None:
        return (
            EngineStatus(
                "kartograf",
                False,
                None,
                str(configured) if configured else None,
                None,
                "the kartograf command was not found",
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
                f"{version or 'kartograf'} runs, but {problem}",
                "Use a Kartograf that implements the data-output convention (Nogat "
                "DEV section 19, `--output-dir` writes plain files); `terrain "
                "download` cannot run without it.",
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
            "command found; --output-dir writes plain files",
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
