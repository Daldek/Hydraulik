"""``rainfall build``: a design rain as the rain table that ``model build`` reads."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from hydraulik.attribution import PMAXTP, Attribution
from hydraulik.catalog.old_names import takes_old_names
from hydraulik.data.rainfall import (
    HYETOGRAPH_TYPES,
    Pmaxtp,
    PmaxtpDepth,
    generate_hyetograph,
    pmaxtp_curve,
    pmaxtp_depth,
    read_hyetograph_document,
    read_pmaxtp_document,
)
from hydraulik.data.tables import render_rain_table
from hydraulik.documents import PlanDocument, RainDocument, notice
from hydraulik.exceptions import InvalidInputError
from hydraulik.operations._support import (
    extra_blocker,
    extra_version,
    file_dicts,
    missing_extras,
    require_extras,
)
from hydraulik.output import Writer, plan_file

__all__ = ["build_rainfall"]

DEFAULT_TIMESTEP_MIN: Final = 5.0
"""Length of a step when ``timestep_min`` is not given [min]; Hydrolog's default."""

_DESIGN_ONLY: Final = (
    "hyetograph_type",
    "total_mm",
    "pmaxtp_file",
    "probability_percent",
    "duration_min",
    "timestep_min",
    "alpha",
    "beta",
    "peak_position",
)


def _flag(option: str) -> str:
    return "--" + option.replace("_", "-")


def _refuse(
    option: str, why: str, reason: str, hint: str | None = None
) -> InvalidInputError:
    return InvalidInputError(
        f"{_flag(option)}: {why}",
        details={"option": option},
        hint=hint,
        reason=reason,
    )


def _missing(option: str, hint: str) -> InvalidInputError:
    return _refuse(option, "is required here", "missing_option", hint)


@dataclass(frozen=True)
class _Design:
    """A rain that Hydrolog generates, with the way its depth is found."""

    hyetograph_type: str
    duration_min: float
    timestep_min: float
    total_mm: float | None
    pmaxtp_path: Path | None
    probability_percent: float | None
    parameters: dict[str, float]


def _design(
    *,
    hyetograph_type: str,
    total_mm: float | None,
    pmaxtp_file: str | os.PathLike[str] | None,
    probability_percent: float | None,
    duration_min: float | None,
    timestep_min: float | None,
    alpha: float | None,
    beta: float | None,
    peak_position: float | None,
) -> _Design:
    """Check the options of a generated rain against each other."""
    if total_mm is None and pmaxtp_file is None:
        raise _missing(
            "total_mm",
            "Give the depth: --total-mm, or a PMAXTP document of `obserwator pmaxtp "
            "fetch --json` with --pmaxtp-file.",
        )
    if total_mm is not None and pmaxtp_file is not None:
        raise _refuse(
            "pmaxtp_file",
            "excludes --total-mm: the depth has one source",
            "exclusive_options",
            "Give --total-mm or --pmaxtp-file.",
        )
    if duration_min is None:
        raise _missing("duration_min", "Give the length of the rain in minutes.")
    if total_mm is not None:
        if hyetograph_type == "euler_ii":
            raise _refuse(
                "total_mm",
                "cannot make an euler_ii storm, which is built from the PMAXTP depths "
                "of every duration up to --duration-min",
                "option_not_applicable",
                "Give --pmaxtp-file with --probability-percent; or convert a storm of "
                "`hydrolog precip hyetograph --hyetograph-type euler_ii --json` with "
                "--hyetograph-file.",
            )
        if probability_percent is not None:
            raise _refuse(
                "probability_percent",
                "belongs to a PMAXTP depth, not to --total-mm",
                "option_not_applicable",
            )
    elif probability_percent is None:
        raise _missing(
            "probability_percent",
            "Give the probability of exceedance of the PMAXTP depth [percent], for "
            "example 0.2, 1 or 10.",
        )
    parameters = {
        name: value
        for name, value in (
            ("alpha", alpha),
            ("beta", beta),
            ("peak_position", peak_position),
        )
        if value is not None
    }
    return _Design(
        hyetograph_type,
        float(duration_min),
        DEFAULT_TIMESTEP_MIN if timestep_min is None else float(timestep_min),
        total_mm,
        None if pmaxtp_file is None else Path(pmaxtp_file),
        probability_percent,
        parameters,
    )


def _depth_block(
    design: _Design, pmaxtp: Pmaxtp | None, depth: PmaxtpDepth | None
) -> dict[str, Any]:
    if depth is None or pmaxtp is None:
        assert design.total_mm is not None
        return {"source": "given", "value_mm": design.total_mm}
    return {
        "source": "pmaxtp",
        "via": "document",
        "value_mm": depth.depth_mm,
        "duration_min": depth.duration_min,
        "probability_percent": depth.probability_percent,
        "method": pmaxtp.method,
        "latitude": pmaxtp.latitude,
        "longitude": pmaxtp.longitude,
        "upper_bound_mm": depth.upper_bound_mm,
        "error_mm": depth.error_mm,
        "edition": pmaxtp.edition,
        "fetched_at": pmaxtp.fetched_at,
        "path": str(design.pmaxtp_path),
    }


def _edition_notices(pmaxtp: Pmaxtp | None) -> list[dict[str, str]]:
    """Return a warning when a PMAXTP document does not say which atlas it is of."""
    if pmaxtp is None or pmaxtp.edition is not None:
        return []
    return [
        notice(
            "warning",
            "pmaxtp_edition_unknown",
            "the PMAXTP document names no edition of the atlas: Obserwator up to "
            "3.12.0 wrote none and gave the depths of 1986-2015, not of the present "
            "atlas; fetch the point again with Obserwator 3.12.1 or newer",
            "dokument PMAXTP nie podaje wydania atlasu: Obserwator do 3.12.0 go nie "
            "zapisywał i dawał wysokości z lat 1986-2015, a nie z obecnego atlasu; "
            "pobierz punkt ponownie w wersji 3.12.1 lub nowszej",
        )
    ]


@takes_old_names("rainfall build")
def build_rainfall(
    *,
    hyetograph_type: str | None = None,
    hyetograph_file: str | os.PathLike[str] | None = None,
    total_mm: float | None = None,
    pmaxtp_file: str | os.PathLike[str] | None = None,
    probability_percent: float | None = None,
    duration_min: float | None = None,
    timestep_min: float | None = None,
    alpha: float | None = None,
    beta: float | None = None,
    peak_position: float | None = None,
    output: str | os.PathLike[str],
    force: bool = False,
    check: bool = False,
) -> RainDocument | PlanDocument:
    """Write a design rain as a rain table (``time_min``, ``depth_mm``).

    Two ways to a rain table. **Design**: a Hydrolog hyetograph shape
    (``hyetograph_type``) with a depth that is given (``total_mm``), or the PMAXTP depth
    of IMGW-PIB for ``duration_min`` and ``probability_percent``, read from a document
    of ``obserwator pmaxtp fetch --json`` that you bring (``pmaxtp_file``); ``euler_ii``
    is built from the PMAXTP depths of every duration at that probability, so it takes
    no ``total_mm``. **Document**: the result of ``hydrolog precip hyetograph --json``
    (``hyetograph_file``), converted as it is. Nothing uses the network (ADR-0024).

    Parameters
    ----------
    hyetograph_type : {"block", "triangular", "beta", "euler_ii"} or None, optional
        The shape, as in ``hydrolog precip hyetograph``. Exactly one of
        ``hyetograph_type`` and ``hyetograph_file``.
    hyetograph_file : path-like or None, optional
        A Hydrolog hyetograph document. It carries its own depth, duration and step, so
        no design option may be given with it.
    total_mm : float or None, optional
        Depth of the rain [mm]. Exactly one of ``total_mm`` and ``pmaxtp_file``.
    pmaxtp_file : path-like or None, optional
        A PMAXTP document of Obserwator (``obserwator-result/1`` or its ``result``).
    probability_percent : float or None, optional
        Probability of exceedance of the PMAXTP depth [percent], one the document has;
        required with ``pmaxtp_file``.
    duration_min : float or None, optional
        Length of the rain [min], a whole number of steps; required for a design. With
        ``pmaxtp_file`` a duration the document has.
    timestep_min : float or None, optional
        Length of a step [min]; 5 when not given. For ``euler_ii`` PMAXTP must have the
        depth of the step's duration.
    alpha, beta : float or None, optional
        Shape of the ``beta`` hyetograph.
    peak_position : float or None, optional
        Position of the peak of ``triangular``, between 0 and 1.
    output : path-like
        The rain table to write (exactly one file).
    force : bool, optional
        Replace the file when it exists.
    check : bool, optional
        Plan without effects.

    Returns
    -------
    RainDocument or PlanDocument
        ``hydraulik-rain/1`` (its ``attribution`` and ``terms_notice`` carry what the
        PMAXTP terms require, also written as the last columns of the table; its
        ``depth`` names the ``edition`` of the atlas, and the notice
        ``pmaxtp_edition_unknown`` says that the document names none), or the
        ``hydraulik-plan/1`` of ``check``.

    Raises
    ------
    InvalidInputError
        If the combination of options is wrong (reasons ``missing_option``,
        ``exclusive_options``, ``option_not_applicable``), a value is not allowed, or
        Hydrolog refuses it (``out_of_range``: among others a duration that is not a
        whole number of steps).
    NotFoundError, InputDataError
        If a document is missing or malformed (``invalid_hyetograph``,
        ``invalid_pmaxtp``).
    NoDataError
        If the PMAXTP document has no depth for the duration and the probability.
    MissingDependencyError
        If Hydrolog is not installed (extra ``rainfall``).
    ConflictError
        If ``output`` exists without ``force`` or lies inside a store.

    Examples
    --------
    >>> build_rainfall(output="rain.csv")
    Traceback (most recent call last):
        ...
    hydraulik.exceptions.InvalidInputError: --hyetograph-type: is required here
    """
    given = {
        "hyetograph_type": hyetograph_type,
        "total_mm": total_mm,
        "pmaxtp_file": pmaxtp_file,
        "probability_percent": probability_percent,
        "duration_min": duration_min,
        "timestep_min": timestep_min,
        "alpha": alpha,
        "beta": beta,
        "peak_position": peak_position,
    }
    if hyetograph_file is not None:
        for name in _DESIGN_ONLY:
            if given[name] is not None:
                raise _refuse(
                    name,
                    "does not apply to a rain read from a hyetograph document",
                    "option_not_applicable",
                    "The document carries its depth, duration and step.",
                )
    elif hyetograph_type is None:
        raise _missing(
            "hyetograph_type",
            "Give the shape (block, triangular, beta, euler_ii) or a Hydrolog "
            "document with --hyetograph-file.",
        )
    elif hyetograph_type not in HYETOGRAPH_TYPES:
        raise InvalidInputError(
            f"{_flag('hyetograph_type')}: must be one of {', '.join(HYETOGRAPH_TYPES)}",
            details={
                "option": "hyetograph_type",
                "value": hyetograph_type,
                "allowed": list(HYETOGRAPH_TYPES),
            },
            reason="not_allowed",
        )
    plan = plan_file(output, force=force)
    name = Path(output).name
    document = (
        None if hyetograph_file is None else read_hyetograph_document(hyetograph_file)
    )
    design = (
        None
        if hyetograph_file is not None or hyetograph_type is None
        else _design(
            hyetograph_type=hyetograph_type,
            total_mm=total_mm,
            pmaxtp_file=pmaxtp_file,
            probability_percent=probability_percent,
            duration_min=duration_min,
            timestep_min=timestep_min,
            alpha=alpha,
            beta=beta,
            peak_position=peak_position,
        )
    )
    packages: list[str] = []
    atlas: Pmaxtp | None = None
    depth: PmaxtpDepth | None = None
    if design is not None:
        packages.append("hydrolog")
        if design.pmaxtp_path is not None and design.probability_percent is not None:
            atlas = read_pmaxtp_document(design.pmaxtp_path)
            depth = pmaxtp_depth(atlas, design.duration_min, design.probability_percent)
    notices = _edition_notices(atlas)
    if check:
        if document is not None:
            steps = [
                f"read the hyetograph {document.table.total_mm:.1f} mm in "
                f"{len(document.table.depth_mm)} steps of "
                f"{document.table.step_min:g} min from {hyetograph_file}"
            ]
        else:
            assert design is not None
            if atlas is not None and depth is not None:
                found = (
                    f"the PMAXTP depth {depth.depth_mm:.1f} mm (edition of the atlas: "
                    f"{atlas.edition or 'not named by the document'})"
                )
            else:
                found = f"{design.total_mm:g} mm"
            steps = [
                f"generate a {design.hyetograph_type} hyetograph of {found} over "
                f"{design.duration_min:g} min in steps of {design.timestep_min:g} min "
                f"with Hydrolog {extra_version('hydrolog') or '(not installed)'}"
            ]
        steps.append(f"write the rain table {name} to {plan.directory}")
        planned = PlanDocument.from_write_plan(
            plan,
            steps=steps,
            blockers=[extra_blocker(item) for item in missing_extras(packages)],
        )
        planned.notices = notices
        return planned
    require_extras(*packages)
    if design is not None:
        total = depth.depth_mm if depth is not None else design.total_mm
        assert total is not None
        curve = (
            pmaxtp_curve(atlas, design.probability_percent)
            if design.hyetograph_type == "euler_ii"
            and atlas is not None
            and design.probability_percent is not None
            else None
        )
        table = generate_hyetograph(
            design.hyetograph_type,
            total,
            design.duration_min,
            design.timestep_min,
            depth_duration_mm=curve,
            **design.parameters,
        )
        kind: str | None = design.hyetograph_type
        parameters: dict[str, Any] = dict(design.parameters)
        if curve is not None:
            parameters["depth_duration_mm"] = {f"{d:g}": mm for d, mm in curve.items()}
        depth_block: dict[str, Any] | None = _depth_block(design, atlas, depth)
        attribution = (
            Attribution()
            if atlas is None
            else Attribution.of(atlas.attribution, PMAXTP)
        )
    else:
        assert document is not None
        table = document.table
        kind, parameters, depth_block = (
            document.hyetograph_type,
            document.parameters,
            None,
        )
        attribution = document.attribution
    with Writer(plan) as writer:
        writer.staged_path(name).write_text(
            render_rain_table(table.step_min, table.depth_mm, attribution),
            encoding="utf-8",
            newline="\n",  # an attribution cell holds newlines; CRLF would enter it
        )
        records = writer.commit()
    result = RainDocument(
        source="design" if design is not None else "hyetograph",
        hyetograph_type=kind,
        parameters=parameters,
        total_mm=round(table.total_mm, 6),
        duration_min=table.duration_min,
        timestep_min=table.step_min,
        n_steps=len(table.depth_mm),
        peak_intensity_mm_h=round(table.peak_intensity_mm_h, 4),
        depth=depth_block,
        files=file_dicts(records),
    )
    result.attribute(attribution)
    result.notices = notices
    return result
