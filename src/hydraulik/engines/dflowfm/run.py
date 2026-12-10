"""Running D-Flow FM on a model directory (Koga H0, ADR-0003, DEV-19.1).

The engine is the executable or the Docker image that
:func:`hydraulik.engines.detect.detect_dflowfm` found; it runs ``dflowfm
--autostartstop <name>.mdu`` in a run directory, into which the model is copied when
the run directory is another one (the caller's staging directory, so nothing reaches
the output directory before the run has succeeded).

An exit code of 0 does not prove a run of DIMRset_2027.01: a model that fails to
initialise ends the program normally (``net_main.F90``: ``goto 1234``), and an error
written while the abort threshold is raised ends with 0 too. A run has succeeded only
when the program exited with 0, its diagnostics file ``DFM_OUTPUT_<name>/<name>.dia``
has no line starting with ``** ERROR`` or ``** FATAL`` (the prefixes of
``MessageHandling.F90``), and the map and history files exist with a last time that
reaches ``TStop`` (D-Flow FM writes a last record at the end of each output window).
Otherwise the run raises :class:`~hydraulik.exceptions.EngineError` with the error lines
of the diagnostics.
"""

from __future__ import annotations

import logging
import os
import secrets
import shutil
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np

from hydraulik._optional import require
from hydraulik.engines.detect import DflowfmInstall
from hydraulik.engines.dflowfm.layout import (
    DIA_ERROR_PREFIXES,
    OUTPUT_PREFIX,
    ModelLayout,
    find_mdu,
    read_layout,
    seconds_since,
)
from hydraulik.exceptions import (
    ConflictError,
    EngineError,
    InputDataError,
    InvalidInputError,
)

__all__ = ["LOG_TAIL_LINES", "DflowfmRunInfo", "run_model"]

logger = logging.getLogger(__name__)

LOG_TAIL_LINES: Final = 40
"""Lines of the program output (and of the error lines of the diagnostics) that an
error of the run carries."""

_STOP_GRACE_S: Final = 5.0
_TIME_TOLERANCE_S: Final = 1.0
_WARNING_PREFIX: Final = "** WARNING"


@dataclass(frozen=True)
class DflowfmRunInfo:
    """What a run that succeeded reports.

    Attributes
    ----------
    kind : {"exe", "docker"}
        How D-Flow FM was started.
    returncode : int
        Exit code of the program (0).
    elapsed_s : float
        Wall time of the run [s].
    directory : Path
        The run directory.
    output_dir : Path
        The results folder, ``DFM_OUTPUT_<name>``.
    map_file, his_file, dia_file : Path
        The map, the history and the diagnostics of the run.
    warnings : int
        Lines of the diagnostics that start with ``** WARNING``.
    log_tail : str
        The last lines of the program output.
    """

    kind: str
    returncode: int
    elapsed_s: float
    directory: Path
    output_dir: Path
    map_file: Path
    his_file: Path
    dia_file: Path
    warnings: int
    log_tail: str


def _container_user() -> list[str]:
    """Return ``--user uid:gid`` so that the files of the run belong to the caller."""
    getuid = getattr(os, "getuid", None)
    getgid = getattr(os, "getgid", None)
    if getuid is None or getgid is None:  # Windows: Docker Desktop maps the owner
        return []
    return ["--user", f"{getuid()}:{getgid()}"]


def _command(
    install: DflowfmInstall,
    directory: Path,
    mdu: str,
    threads: int | None,
    container: str,
) -> list[str]:
    """Return the command line that runs D-Flow FM on ``mdu`` in ``directory``."""
    if install.kind == "exe":
        return [*install.command, "--autostartstop", mdu]
    if not install.image:
        raise InvalidInputError(
            "a Docker install of D-Flow FM needs an image",
            details={"option": "dflowfm.image"},
            reason="image_missing",
        )
    command = [*install.command, "run", "--rm", "--name", container, *_container_user()]
    command += ["-v", f"{directory}:/data", "-w", "/data"]
    if threads is not None:
        command += ["-e", f"OMP_NUM_THREADS={threads}"]
    return [*command, install.image, "dflowfm", "--autostartstop", mdu]


def _stop(
    process: subprocess.Popen[str], install: DflowfmInstall, container: str
) -> None:
    """Stop the program and, for Docker, the container that outlives its client."""
    if install.kind == "docker":
        try:
            subprocess.run(
                [*install.command, "kill", container],
                capture_output=True,
                check=False,
                timeout=_STOP_GRACE_S * 2,
            )
        except (OSError, subprocess.TimeoutExpired):
            logger.warning("could not kill the container %s", container)
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=_STOP_GRACE_S)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def _stage(model: Path, run: Path) -> None:
    """Copy a model into a run directory, without the outputs of earlier runs."""
    run.mkdir(parents=True, exist_ok=True)
    for entry in model.iterdir():
        resolved = entry.resolve()
        if (
            entry.name.startswith(".")
            or entry.name.startswith(OUTPUT_PREFIX)
            or entry.suffix == ".dia"
            or run.is_relative_to(resolved)
        ):
            continue
        if entry.is_dir():
            shutil.copytree(entry, run / entry.name, dirs_exist_ok=True)
        else:
            shutil.copy2(entry, run / entry.name)


def _diagnostics(layout: ModelLayout, since: float) -> tuple[list[str], int]:
    """Return the error lines and the count of warnings of the run's diagnostics.

    The diagnostics start in ``<program>.dia`` of the run directory and move to
    ``<name>.dia`` of the results folder once the MDU is read; files of the run
    directory older than the run are left out.
    """
    files = [layout.dia_file] if layout.dia_file.is_file() else []
    files += [
        path
        for path in sorted(layout.directory.glob("*.dia"))
        if path.stat().st_mtime >= since
    ]
    errors: list[str] = []
    warnings = 0
    seen: set[str] = set()
    for path in files:
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if line.startswith(DIA_ERROR_PREFIXES) and line not in seen:
                seen.add(line)
                errors.append(line)
            elif line.startswith(_WARNING_PREFIX) and path == layout.dia_file:
                warnings += 1
    return errors, warnings


def _last_time_s(path: Path, layout: ModelLayout) -> float | None:
    """Return the last time of a result file [s after RefDate]; ``None`` if none."""
    netcdf4 = require("netCDF4", "dflowfm")
    try:
        with netcdf4.Dataset(path) as dataset:
            variable = dataset.variables.get("time")
            if variable is None or variable.size == 0:
                return None
            factor, epoch = seconds_since(str(variable.units))
            last = float(np.ma.filled(variable[-1], np.nan))
    except (OSError, AttributeError, InputDataError):
        return None
    return epoch + last * factor - layout.refdate_s


def run_model(
    install: DflowfmInstall,
    model: str | Path,
    run_dir: str | Path | None = None,
    *,
    timeout_s: float,
    threads: int | None = None,
    name: str | None = None,
) -> DflowfmRunInfo:
    """Run D-Flow FM on a model and check that the run reached its end.

    Parameters
    ----------
    install : DflowfmInstall
        The engine: an executable or a Docker image (``detect_dflowfm``).
    model : str or Path
        The model directory with the MDU.
    run_dir : str or Path or None, optional
        Where the run happens; the model is copied into it (without hidden entries,
        earlier results and diagnostics) when it is another directory. ``None`` runs
        in the model directory.
    timeout_s : float
        Seconds the run may take; the program (and the container) is stopped after
        that and the run fails.
    threads : int or None, optional
        OpenMP threads (``OMP_NUM_THREADS``); the engine's default when ``None``.
    name : str or None, optional
        The model, when the directory holds several MDU files.

    Returns
    -------
    DflowfmRunInfo
        The exit code, the wall time, the result files and the end of the output.

    Raises
    ------
    NotFoundError, InvalidInputError
        If the model has no MDU (``mdu_missing``) or several (``ambiguous_model``),
        or a Docker install has no image (``image_missing``).
    ConflictError
        If the run directory holds the results of an earlier run (reason
        ``previous_run``).
    EngineError
        If the program cannot be started (``engine_unavailable``), exceeds
        ``timeout_s`` (``engine_timeout``), exits with a non-zero code or writes an
        error into its diagnostics (``engine_failed``), leaves out the map or the
        history (``output_missing``) or stops before ``TStop`` (``run_incomplete``).
        ``details.dia_errors`` holds the error lines of the diagnostics and
        ``details.log_tail`` the end of the output.
    KeyboardInterrupt, TerminatedError
        Re-raised after the program was stopped.
    """
    source = Path(model).resolve()
    mdu = find_mdu(source, name)
    folder = source if run_dir is None else Path(run_dir).resolve()
    if folder != source:
        _stage(source, folder)
    layout = read_layout(folder, mdu.stem)
    if layout.output_dir.exists():
        raise ConflictError(
            f"{layout.output_dir} holds the results of an earlier run",
            details={"path": str(layout.output_dir)},
            hint="Remove it, or run in an empty directory.",
            reason="previous_run",
        )
    container = f"hydraulik-dflowfm-{secrets.token_hex(4)}"
    command = _command(install, folder, layout.mdu.name, threads, container)
    environment = dict(os.environ)
    if threads is not None:
        environment["OMP_NUM_THREADS"] = str(threads)
    logger.info("running D-Flow FM (%s) on %s in %s", install.kind, mdu.name, folder)
    wall_start = time.time() - 1.0
    started = time.monotonic()
    try:
        process = subprocess.Popen(  # noqa: S603 - the program is the detected engine
            command,
            cwd=folder,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
    except OSError as exc:
        raise EngineError(
            f"D-Flow FM could not be started: {exc}",
            details={"command": command[:1], "kind": install.kind},
            hint="Check `hydraulik engines check` and the permissions of the program.",
            reason="engine_unavailable",
        ) from exc
    tail: deque[str] = deque(maxlen=LOG_TAIL_LINES)

    def pump() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            tail.append(line.rstrip("\r\n"))

    reader = threading.Thread(target=pump, name="dflowfm-output", daemon=True)
    reader.start()
    try:
        returncode = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        _stop(process, install, container)
        reader.join(_STOP_GRACE_S)
        raise EngineError(
            f"D-Flow FM did not finish within {timeout_s:g} s and was stopped",
            details={"timeout_s": timeout_s, "log_tail": "\n".join(tail)},
            hint="Raise dflowfm.timeout_s (HYDRAULIK_DFLOWFM_TIMEOUT_S) or coarsen "
            "the mesh.",
            reason="engine_timeout",
        ) from None
    except BaseException:
        _stop(process, install, container)
        raise
    reader.join(_STOP_GRACE_S)
    elapsed = time.monotonic() - started
    log_tail = "\n".join(tail)
    errors, warnings = _diagnostics(layout, wall_start)

    def failure(message: str, reason: str, **details: object) -> EngineError:
        return EngineError(
            message,
            details={
                "returncode": returncode,
                "kind": install.kind,
                "dia_errors": errors[:LOG_TAIL_LINES],
                "log_tail": log_tail,
                **details,
            },
            hint=f"Read details.dia_errors; {layout.dia_file.name} in the results "
            "folder has all of the diagnostics.",
            reason=reason,
        )

    if returncode != 0:
        raise failure(
            _message(errors) or f"D-Flow FM exited with code {returncode}",
            "engine_failed",
        )
    if errors:
        raise failure(
            f"D-Flow FM exited with 0 but reported an error: {_message(errors)}",
            "engine_failed",
        )
    missing = [p.name for p in (layout.map_file, layout.his_file) if not p.is_file()]
    if missing:
        raise failure(
            f"D-Flow FM wrote no {' and no '.join(missing)}",
            "output_missing",
            missing=missing,
        )
    reached = {
        p.name: _last_time_s(p, layout) for p in (layout.map_file, layout.his_file)
    }
    short = {
        file: value
        for file, value in reached.items()
        if value is None or value < layout.tstop_s - _TIME_TOLERANCE_S
    }
    if short:
        raise failure(
            f"D-Flow FM stopped before TStop = {layout.tstop_s:g} s: "
            + ", ".join(
                f"{file} ends at {'no time' if value is None else f'{value:g} s'}"
                for file, value in short.items()
            ),
            "run_incomplete",
            tstop_s=layout.tstop_s,
            last_time_s=short,
        )
    return DflowfmRunInfo(
        kind=install.kind,
        returncode=returncode,
        elapsed_s=elapsed,
        directory=folder,
        output_dir=layout.output_dir,
        map_file=layout.map_file,
        his_file=layout.his_file,
        dia_file=layout.dia_file,
        warnings=warnings,
        log_tail=log_tail,
    )


def _message(errors: list[str]) -> str:
    """Return the text of the first error line, without its prefix."""
    if not errors:
        return ""
    return errors[0].split(":", 1)[-1].strip() or errors[0]
