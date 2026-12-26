"""``swmm run``: run a SWMM sewer network with an inflow hydrograph (ADR-0002)."""

from __future__ import annotations

import dataclasses
import math
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal

from hydraulik._formula_constants import CONSTANTS
from hydraulik.attribution import (
    ATTRIBUTION_NAME,
    Attribution,
    read_csv_attribution,
)
from hydraulik.catalog.old_names import takes_old_names
from hydraulik.data.tables import Hydrograph, read_hydrograph
from hydraulik.documents import PlanDocument, SwmmDocument, notice
from hydraulik.engines.swmm import inp as inp_module
from hydraulik.engines.swmm.network import (
    Network,
    SwmmSettings,
    read_network_table,
    write_inp,
)
from hydraulik.engines.swmm.run import SwmmSummary, run_swmm
from hydraulik.exceptions import InvalidInputError, NotFoundError
from hydraulik.operations._support import (
    attribution_names,
    extra_blocker,
    extra_version,
    file_dicts,
    missing_extras,
    require_extras,
    unknown_inflow_node,
    write_attribution,
)
from hydraulik.output import Writer, plan_directory

__all__ = ["run_network"]

INP_NAME: Final = "network.inp"
REPORT_NAME: Final = "network.rpt"
OUTPUT_NAMES: Final = (INP_NAME, REPORT_NAME)
"""Files of a run, in plan order; SWMM's binary output stays in staging."""

DEFAULT_RECESSION_MIN: Final = 10.0
"""Minutes the run of a network table lasts after the inflow ends."""

Surcharge = Literal["EXTRAN", "SLOT"]


@dataclass(frozen=True)
class _Job:
    """Everything a run needs, read and checked before anything is written."""

    kind: Literal["network", "inp"]
    path: Path
    text: str
    network: Network | None
    inflow_path: Path | None
    inflow_node: str | None
    hydrograph: Hydrograph | None
    duration_s: int | None
    settings: SwmmSettings | None


def _refuse(
    option: str, why: str, reason: str, hint: str | None = None
) -> InvalidInputError:
    return InvalidInputError(
        f"--{option.replace('_', '-')}: {why}",
        details={"option": option},
        hint=hint,
        reason=reason,
    )


def _prepare(
    *,
    network_file: str | os.PathLike[str] | None,
    inp_file: str | os.PathLike[str] | None,
    inflow_file: str | os.PathLike[str] | None,
    inflow_node: str | None,
    recession_min: float | None,
    routing_step_s: float | None,
    surcharge_method: Surcharge | None,
) -> _Job:
    """Read the sources and check the combination of options."""
    if (network_file is None) == (inp_file is None):
        raise InvalidInputError(
            "give exactly one of --network-file and --inp-file",
            details={"option": "network_file" if network_file is None else "inp_file"},
            hint="--network-file is a network table, --inp-file your own SWMM input.",
            reason="missing_option" if network_file is None else "exclusive_options",
        )
    if (inflow_file is None) != (inflow_node is None):
        raise _refuse(
            "inflow_node" if inflow_node is None else "inflow_file",
            "--inflow-file and --inflow-node go together",
            "missing_option",
            "The hydrograph enters at one node: name it with --inflow-node.",
        )
    if network_file is not None and inflow_file is None:
        raise _refuse(
            "inflow_file",
            "a network table has no inflow of its own",
            "inflow_required",
            "Give --inflow-file (a hydrograph table) and --inflow-node.",
        )
    table_only = {
        "recession_min": recession_min,
        "routing_step_s": routing_step_s,
        "surcharge_method": surcharge_method,
    }
    if inp_file is not None:
        for name, value in table_only.items():
            if value is not None:
                raise _refuse(
                    name,
                    "applies to a network table; your SWMM input keeps its own",
                    "option_not_applicable",
                    "Set it in the SWMM input file.",
                )
    hydrograph = read_hydrograph(Path(inflow_file)) if inflow_file is not None else None
    chosen = network_file if network_file is not None else inp_file
    assert chosen is not None  # exactly one of the two was given
    source = Path(chosen)
    if not source.is_file():
        raise NotFoundError(
            f"SWMM source not found: {source}",
            details={"path": str(source)},
            reason="path_missing",
        )
    if inp_file is not None:
        text = source.read_text(encoding="utf-8", errors="replace")
        inp_module.require_metric(text)
        if inflow_node is not None and inflow_node not in (
            nodes := inp_module.node_names(text)
        ):
            raise unknown_inflow_node(inflow_node, nodes, junctions_only=False)
        return _Job(
            "inp",
            source,
            text,
            None,
            None if inflow_file is None else Path(inflow_file),
            inflow_node,
            hydrograph,
            None,
            None,
        )
    assert (
        hydrograph is not None and inflow_file is not None and inflow_node is not None
    )
    table = read_network_table(source)
    if inflow_node not in {j.name for j in table.junctions}:
        raise unknown_inflow_node(
            inflow_node, [j.name for j in table.junctions], junctions_only=True
        )
    recession = DEFAULT_RECESSION_MIN if recession_min is None else recession_min
    # without NumPy: a plan is made before the extra ``swmm`` is installed too
    per_minute = CONSTANTS["hydrograph_minutes_to_seconds"]["seconds_per_minute"]
    end_s = hydrograph.times_s[-1] + recession * per_minute
    duration_s = max(1, math.ceil(end_s))
    settings = SwmmSettings(
        float(duration_s),
        routing_step_s=0.5 if routing_step_s is None else routing_step_s,
        surcharge_method="EXTRAN" if surcharge_method is None else surcharge_method,
    )
    return _Job(
        "network",
        source,
        write_inp(table, settings),
        table,
        Path(inflow_file),
        inflow_node,
        hydrograph,
        duration_s,
        settings,
    )


def _notices(job: _Job, summary: SwmmSummary) -> list[dict[str, Any]]:
    from hydraulik.flags import CONTINUITY, continuity_flag

    found: list[dict[str, Any]] = []
    error = summary.continuity_error_percent
    continuity = continuity_flag(error)
    if continuity.flag == "continuity_error":
        found.append(
            notice(
                "warning",
                "continuity_error",
                f"SWMM's flow routing continuity error is {error:.2f} %, above "
                f"{CONTINUITY.constant('continuity_limit'):g} %: read {REPORT_NAME} "
                "before using the result",
                f"błąd ciągłości przepływu w SWMM to {error:.2f} %, powyżej "
                f"{CONTINUITY.constant('continuity_limit'):g} %: przeczytaj "
                f"{REPORT_NAME}, zanim użyjesz wyniku",
            )
        )
    flooded = [node for node in summary.nodes if node.flooded]
    if flooded:
        worst = max(flooded, key=lambda node: node.flooding_volume_m3)
        found.append(
            notice(
                "info",
                "flooding",
                f"{len(flooded)} node(s) flooded, {summary.flooding_m3:.1f} m3 left "
                f"the network; the most at {worst.name} "
                f"({worst.flooding_volume_m3:.1f} m3)",
                f"liczba węzłów z wypływem: {len(flooded)}; z sieci wypłynęło "
                f"{summary.flooding_m3:.1f} m3, najwięcej w węźle {worst.name} "
                f"({worst.flooding_volume_m3:.1f} m3)",
            )
        )
    if summary.other_inflow_m3 > 0.0:
        sections = ", ".join(
            f"[{name}]"
            for name in inp_module.own_inflows(job.text)
            if name != "INFLOWS"
        )
        found.append(
            notice(
                "info",
                "other_inflow",
                f"{summary.other_inflow_m3:.1f} m3 more entered the network by "
                f"{sections} of the SWMM input: external_inflow_m3 does not hold them",
                f"z sekcji {sections} pliku SWMM do sieci wpłynęło jeszcze "
                f"{summary.other_inflow_m3:.1f} m3: external_inflow_m3 ich nie "
                "obejmuje",
            )
        )
    hydrograph = job.hydrograph
    if hydrograph is not None and hydrograph.times_s[-1] > summary.duration_s:
        found.append(
            notice(
                "warning",
                "inflow_cut",
                f"the hydrograph lasts {hydrograph.times_s[-1]:g} s but the run "
                f"{summary.duration_s:g} s: the rest of it did not enter the network",
                f"hydrogram trwa {hydrograph.times_s[-1]:g} s, a przebieg "
                f"{summary.duration_s:g} s: reszta nie wpłynęła do sieci",
            )
        )
    found.extend(continuity.notices)  # unreferenced_formula of continuity_check
    return found


@takes_old_names("swmm run")
def run_network(
    *,
    network_file: str | os.PathLike[str] | None = None,
    inp_file: str | os.PathLike[str] | None = None,
    inflow_file: str | os.PathLike[str] | None = None,
    inflow_node: str | None = None,
    recession_min: float | None = None,
    routing_step_s: float | None = None,
    surcharge_method: Surcharge | None = None,
    output_dir: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> SwmmDocument | PlanDocument:
    """Run a SWMM sewer network and write its input and report to ``output_dir``.

    The source is a network table (one row per node, :mod:`hydraulik.engines.swmm`
    renders it for SWMM 5.2 in SI units) or your own SWMM input in SI units. An inflow
    hydrograph enters at one node. The run happens in staging; ``network.inp`` and
    ``network.rpt`` reach ``output_dir`` only after SWMM finished.

    Parameters
    ----------
    network_file : path-like or None, optional
        Network table (CSV). Exactly one of ``network_file`` and ``inp_file``.
    inp_file : path-like or None, optional
        A SWMM input file with ``FLOW_UNITS CMS``. It is run where it is (relative
        file references keep working) and copied to ``network.inp``.
    inflow_file : path-like or None, optional
        Hydrograph table (``time_min``, ``discharge_m3s``) applied as the lateral
        inflow of ``inflow_node``. Required with ``network_file``.
    inflow_node : str or None, optional
        The node that receives the inflow. Required with ``inflow_file``.
    recession_min : float or None, optional
        Network table only: minutes the run lasts after the last time of the
        hydrograph; 10 when not given.
    routing_step_s : float or None, optional
        Network table only: SWMM's fixed routing step [s]; 0.5 when not given.
    surcharge_method : {"EXTRAN", "SLOT"} or None, optional
        Network table only: how SWMM treats pressurised flow; ``EXTRAN`` when not
        given (``SLOT`` loses water in sustained pressurised flow, ADR-0002).
    output_dir : path-like
        Directory for ``network.inp`` and ``network.rpt``; created when missing.
    force : bool, optional
        Replace files that exist.
    check : bool, optional
        Plan without effects.

    Returns
    -------
    SwmmDocument or PlanDocument
        ``hydraulik-swmm/1`` with the totals and the peaks of every node and conduit,
        or the ``hydraulik-plan/1`` of ``check``. The notices carry a continuity error
        above 5 %, flooded nodes, an inflow that is longer than the run and the water
        that a SWMM input brings beside its external inflow (dry weather flow,
        runoff). When the
        inflow table carries an attribution, the document has its lines and
        ``ATTRIBUTION.txt`` is written beside the report.

    Raises
    ------
    InvalidInputError
        If the combination of options is wrong (reasons ``missing_option``,
        ``exclusive_options``, ``inflow_required``, ``option_not_applicable``) or the
        inflow node is not in the network (``unknown_node``).
    NotFoundError
        If a source file does not exist.
    InputDataError
        If a table is malformed or SWMM rejects the input (``invalid_inp``).
    UnsupportedError
        If the SWMM input is not in SI units.
    MissingDependencyError
        If pyswmm is not installed (extra ``swmm``).
    ConflictError
        If an output exists without ``force``, or the directory is inside a store.

    Examples
    --------
    >>> run_network(inp_file="no-such.inp", output_dir="out")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.NotFoundError: SWMM source not found: no-such.inp
    """
    job = _prepare(
        network_file=network_file,
        inp_file=inp_file,
        inflow_file=inflow_file,
        inflow_node=inflow_node,
        recession_min=recession_min,
        routing_step_s=routing_step_s,
        surcharge_method=surcharge_method,
    )
    attribution = (
        Attribution()
        if job.inflow_path is None
        else read_csv_attribution(job.inflow_path)
    )
    names = OUTPUT_NAMES + attribution_names(attribution, output_dir)
    plan = plan_directory(output_dir, names, force=force, merged=(ATTRIBUTION_NAME,))
    version = extra_version("pyswmm")
    if check:
        generated = job.kind == "network"
        steps = [
            f"read the {'network table' if generated else 'SWMM input'} {job.path}",
            (
                f"write {INP_NAME} (SWMM 5.2, SI units, {job.duration_s} s)"
                if generated
                else f"copy {job.path} to {INP_NAME}"
            ),
        ]
        if job.hydrograph is not None:
            steps.append(
                f"apply {job.inflow_path} ({job.hydrograph.volume_m3:.1f} m3) as the "
                f"inflow of {job.inflow_node}"
            )
        steps += [
            f"run SWMM through pyswmm {version or '(not installed)'} in strides of 1 s",
            f"write {REPORT_NAME}, read the totals and the peaks of every node",
            f"move {', '.join(names)} into {plan.directory}",
        ]
        return PlanDocument.from_write_plan(
            plan,
            steps=steps,
            blockers=[extra_blocker(name) for name in missing_extras(("pyswmm",))],
        )
    require_extras("pyswmm")
    inflows = (
        {job.inflow_node: job.hydrograph}
        if job.hydrograph is not None and job.inflow_node is not None
        else None
    )
    with Writer(plan) as writer:
        staged_inp = writer.staged_path(INP_NAME)
        if job.kind == "network":
            staged_inp.write_text(job.text, encoding="utf-8")
            run_path = staged_inp
        else:
            shutil.copyfile(job.path, staged_inp)
            run_path = job.path
        summary = run_swmm(
            run_path,
            writer.staged_path(REPORT_NAME),
            writer.staging / "network.out",
            inflows=inflows,
        )
        write_attribution(writer, attribution)
        records = writer.commit()
    source: dict[str, Any] = {"kind": job.kind, "path": str(job.path)}
    if job.hydrograph is not None:
        source["inflow"] = {
            "path": str(job.inflow_path),
            "node": job.inflow_node,
            "volume_m3": job.hydrograph.volume_m3,
            "duration_s": job.hydrograph.times_s[-1],
        }
    document = SwmmDocument(
        engine={
            "name": "pyswmm",
            "version": version,
            "toolkit": extra_version("swmm-toolkit"),
        },
        source=source,
        duration_s=summary.duration_s,
        totals={
            "external_inflow_m3": summary.external_inflow_m3,
            "outflow_m3": summary.outflow_m3,
            "flooding_m3": summary.flooding_m3,
            "final_storage_m3": summary.final_storage_m3,
            "continuity_error_percent": summary.continuity_error_percent,
        },
        nodes=[dataclasses.asdict(node) for node in summary.nodes],
        conduits=[dataclasses.asdict(link) for link in summary.links],
        files=file_dicts(records),
    )
    document.attribute(attribution)
    document.notices.extend(_notices(job, summary))
    return document
