"""The process that runs one coupled simulation (ADR-0005).

SFINCS keeps its state in global variables and writes to the standard output of its
process, so ``hydraulik model couple`` does not call the library in its own process: it
writes a job file and starts ``python -m hydraulik.coupling.worker JOB`` in the staging
directory. The worker opens SWMM and the SFINCS library, runs the loop of
:mod:`hydraulik.coupling.coupler`, finalises both engines (SFINCS writes its map and its
log, SWMM its report), writes the series of the exchange (``hydraulik_coupling.csv``)
and the summary the parent needs (``coupling.json``, or the error document of what went
wrong), and exits with 0 or 1. The parent reads the files; nothing but its exit code and
those two files crosses the process boundary.
"""

from __future__ import annotations

import csv
import dataclasses
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import numpy as np

from hydraulik._formula_versions import recording
from hydraulik._formulas import merged_notices
from hydraulik.coupling.coupler import (
    CouplerResult,
    CouplerSettings,
    ExchangeNode,
    Inlet,
    NodeResult,
    couple,
)
from hydraulik.coupling.diagnostics import (
    exchange_oscillation,
    numerical_spike,
    sustained_spill,
)
from hydraulik.data.tables import Hydrograph
from hydraulik.exceptions import InputDataError, error_document

__all__ = ["RESULT_NAME", "SERIES_NAME", "CoupleJob", "main", "run_job", "summarise"]

RESULT_NAME: Final = "coupling.json"
"""The summary (or the error) the worker leaves in the job directory."""

SERIES_NAME: Final = "hydraulik_coupling.csv"
"""The series of the exchange, one row per interval and node."""

SERIES_COLUMNS: Final = (
    "time_s",
    "surface_time_s",
    "node",
    "zs_m",
    "head_m",
    "exchange_m3_per_s",
    "spill_m3_per_s",
)


@dataclass(frozen=True)
class CoupleJob:
    """Everything the worker needs, as plain data.

    Attributes
    ----------
    library : str
        The SFINCS shared library.
    qext_unit : {"m3s", "ms"}
        The unit of ``qext`` in that library.
    directory : str
        The model directory: SFINCS runs in it and writes its results into it.
    inp, report, out : str
        The SWMM input and where SWMM writes its report and its binary output.
    nodes : tuple of ExchangeNode
        The nodes that may exchange water.
    settings : CouplerSettings
        The loop.
    inflows : dict of str to Hydrograph
        Discharge that enters a node of the network from outside, node name to its
        series (time from the start of the run).
    """

    library: str
    qext_unit: str
    directory: str
    inp: str
    report: str
    out: str
    nodes: tuple[ExchangeNode, ...]
    settings: CouplerSettings
    inflows: dict[str, Hydrograph] = field(default_factory=dict)

    def to_json(self) -> str:
        """Return the job as JSON text."""
        return json.dumps(dataclasses.asdict(self), indent=2)

    @classmethod
    def read(cls, path: Path) -> CoupleJob:
        """Read a job file written by :meth:`to_json`.

        Raises
        ------
        InputDataError
            If the file is not a job (reason ``invalid_job``).
        """
        try:
            body = json.loads(path.read_text(encoding="utf-8"))
            settings = dict(body.pop("settings"))
            inlet = Inlet(**settings.pop("inlet"))
            nodes = tuple(ExchangeNode(**item) for item in body.pop("nodes"))
            inflows = {
                name: Hydrograph(
                    tuple(float(t) for t in item["times_s"]),
                    tuple(float(q) for q in item["discharge_m3s"]),
                )
                for name, item in body.pop("inflows", {}).items()
            }
            return cls(
                nodes=nodes,
                inflows=inflows,
                settings=CouplerSettings(inlet=inlet, **settings),
                **body,
            )
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise InputDataError(
                f"{path.name} is not a coupling job: {exc}",
                details={"path": str(path)},
                reason="invalid_job",
            ) from exc


def _node_summary(
    node: NodeResult, times: np.ndarray[Any, Any], surface_times: np.ndarray[Any, Any]
) -> tuple[dict[str, Any], str, list[dict[str, Any]]]:
    """Return the volumes and diagnostics of a node, its oscillation and the notices.

    The diagnostics are the specs ``numerical_spike``, ``sustained_spill`` and
    ``exchange_oscillation``; the flag is the last one's.
    """
    head = np.asarray(node.head_m)
    spike = numerical_spike(times, head)
    # what the node gave the surface over the steps SFINCS took: SWMM's flooding, which
    # the net exchange holds too, or in the coordinator's mode the exchange law's spill
    exchange = np.asarray(node.exchange_m3s)
    given = np.maximum(node.spill_m3s, -exchange)
    spill = sustained_spill(surface_times, given)
    oscillation = exchange_oscillation(exchange)
    summary = {
        "name": node.name,
        "cell": node.cell,
        "ground_m": node.ground_m,
        "exchanged_m3": node.exchanged_m3,
        "flooded_m3": node.flooded_m3,
        "returned_m3": node.returned_m3,
        "pending_m3": node.pending_m3,
        "capped_steps": node.capped_steps,
        "peak_exchange_m3_per_s": float(np.max(exchange)),
        "peak_return_m3_per_s": max(float(np.max(given)), 0.0),
        "max_level_m": float(np.max(node.zs_m)),
        "max_head_m": float(head.max()),
        "held_max_head_m": spike.held_max_head_m,
        "numerical_spike": spike.flag == "numerical_spike",
        "sign_flips": oscillation.sign_flips,
        "spill": {
            "total_m3": spill.total_m3,
            "sustained_m3": spill.sustained_m3,
            "sustained": spill.sustained,
            "longest_s": spill.longest_s,
        },
    }
    notices = [*spike.notices, *spill.notices, *oscillation.notices]
    return summary, oscillation.flag, notices


def summarise(result: CouplerResult, swmm: dict[str, Any]) -> dict[str, Any]:
    """Return the summary the parent reads: volumes, SWMM's totals, node diagnostics.

    Parameters
    ----------
    result : CouplerResult
        The run of the loop.
    swmm : dict
        The summary of SWMM's finished run (``dataclasses.asdict`` of
        :class:`~hydraulik.engines.swmm.run.SwmmSummary`).

    Returns
    -------
    dict
        JSON-compatible; the keys are those of ``coupling.json``: the nodes whose
        exchange oscillates (``exchange_oscillation``) and the notices of the formulas
        of the run (``notices``), one per formula of the diagnostics, among them.
    """
    times = np.asarray(result.times_s)
    surface_times = np.asarray(result.surface_times_s)
    overshoot = np.asarray(result.overshoot_s)
    nodes: list[dict[str, Any]] = []
    swinging: list[str] = []
    diagnostics: list[dict[str, Any]] = []
    for node in result.nodes:
        summary, flag, notices = _node_summary(node, times, surface_times)
        nodes.append(summary)
        if flag == "exchange_oscillation":
            swinging.append(node.name)
        diagnostics.extend(notices)
    return {
        "intervals": result.intervals,
        "surface_time_s": result.surface_times_s[-1] if result.surface_times_s else 0.0,
        "overshoot_s": {
            "mean": float(overshoot.mean()) if overshoot.size else 0.0,
            "max": float(overshoot.max()) if overshoot.size else 0.0,
        },
        "network_inflow_m3": result.network_inflow_m3,
        "inflows_m3": dict(result.inflows_m3),
        "lateral_m3": result.lateral_m3,
        "outfall_net_m3": result.outfall_net_m3,
        "outfall_gross_inflow_m3": result.outfall_gross_inflow_m3,
        "surface_final_m3": result.surface_final_m3,
        "network_final_m3": result.network_final_m3,
        "exchanged_m3": result.exchanged_m3,
        "pending_m3": result.pending_m3,
        "flooded_m3": result.flooded_m3,
        "outside": list(result.outside),
        "nodes": nodes,
        "exchange_oscillation": swinging,
        "swmm": swmm,
        "notices": [*result.notices, *merged_notices(diagnostics)],
    }


def write_series(path: Path, result: CouplerResult) -> None:
    """Write the series of the exchange as CSV, one row per interval and node."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(SERIES_COLUMNS)
        for index, (time_s, surface_s) in enumerate(
            zip(result.times_s, result.surface_times_s, strict=True)
        ):
            for node in result.nodes:
                writer.writerow(
                    [
                        f"{time_s:.12g}",
                        f"{surface_s:.3f}",
                        node.name,
                        f"{node.zs_m[index]:.5f}",
                        f"{node.head_m[index]:.5f}",
                        f"{node.exchange_m3s[index]:.8f}",
                        f"{node.spill_m3s[index]:.8f}",
                    ]
                )


def run_job(job: CoupleJob, *, surface: Any = None) -> dict[str, Any]:
    """Run the coupled simulation of a job and write its files.

    SFINCS runs in ``job.directory`` (the process changes into it while the model is
    open); its map and log, SWMM's report and ``hydraulik_coupling.csv`` are there
    afterwards.

    Parameters
    ----------
    job : CoupleJob
        What to run.
    surface : Surface or None, optional
        A surface model to use instead of the SFINCS library (tests); it is not
        finalised here.

    Returns
    -------
    dict
        The summary (see :func:`summarise`) and ``formula_versions``, the version
        of each formula the loop and the diagnostics used (Nogat CMP-2.8), which the
        parent records.

    Raises
    ------
    HydraulikError
        Whatever SWMM, SFINCS or the loop raise.
    """
    from hydraulik.engines.swmm.run import SwmmStepper

    directory = Path(job.directory)
    with (
        recording() as used,
        SwmmStepper(job.inp, job.report, job.out, stride_s=1) as stepper,
    ):
        if surface is not None:
            result = couple(surface, stepper, job.nodes, job.settings, job.inflows)
        else:
            from hydraulik.engines.sfincs.bmi import SfincsSurface

            with SfincsSurface(
                job.library,
                directory,
                qext_unit=job.qext_unit,  # type: ignore[arg-type]
            ) as sfincs:
                result = couple(sfincs, stepper, job.nodes, job.settings, job.inflows)
                sfincs.finalize()  # writes the map and the log before SWMM's report
        summary = summarise(result, dataclasses.asdict(stepper.finish()))
    write_series(directory / SERIES_NAME, result)
    return {**summary, "formula_versions": dict(sorted(used.items()))}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the job named on the command line and leave ``coupling.json`` beside it.

    Parameters
    ----------
    argv : sequence of str or None, optional
        The job file; ``sys.argv[1:]`` when ``None``.

    Returns
    -------
    int
        0 when the run finished, 1 when it failed (the error document is in the file).
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        sys.stderr.write("usage: python -m hydraulik.coupling.worker JOB.json\n")
        return 2
    job_path = Path(args[0]).resolve()
    result_path = job_path.parent / RESULT_NAME
    try:
        job = CoupleJob.read(job_path)
        result_path = Path(job.directory) / RESULT_NAME
        body: dict[str, Any] = {"status": "ok", **run_job(job)}
        code = 0
    except BaseException as exc:  # noqa: BLE001 - every failure goes to the parent
        body = {"status": "error", "error": error_document(exc)}
        code = 1
    result_path.write_text(json.dumps(body), encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
