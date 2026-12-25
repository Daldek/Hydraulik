"""A stand-in for the ``kartograf`` program, run as a script by the tests.

It answers like a Kartograf that implements the data-output convention (Nogat DEV
section 19): ``commands schema`` declares ``output_dir`` with ``path_role: output``,
``--check`` gives a plan whose entries have ``path`` and ``action``, a real call writes
the files and reports ``files[]`` as ``{path, size_bytes, sha256, status}``, a conflict
is an error document on the last line of stderr. The scenario is a JSON object in the
environment variable ``FAKE_KARTOGRAF``:

``plain`` (default true)
    False answers like today's Kartograf, whose ``output_dir`` is the root of a store
    (``path_role: root``) and whose plan option is ``check_updates``.
``log``
    File that gets one JSON line with the arguments of every call.
``errors``
    Command name to ``{code, message, hint, details, exit_code}``: that command ends
    with the error document when it fetches data (not with ``--check``).
``plan_errors``
    The same for the call with ``--check``.
``outcomes``
    Command name to ``partial`` or ``failed``: the call writes the first file only
    (partial) or none (failed) and reports a failed unit.
``hang``
    Command name that sleeps for a minute.
``garbage``
    Command name whose stdout is not JSON.
``crash``
    Command name to an exit code: the call dies without an error document.
``crs_option``
    Name of the option for the CRS of the rectangle: ``bbox_crs`` by default, ``crs``
    in a Kartograf that follows the convention of the command line.
``store``
    Files of the store: ``{segment: {file name: {path, sha256, label, attribution}}}``,
    listed by the command ``store_command`` (``store entries`` by default). Without it
    the fake has no such command, as a Kartograf before 0.9.
``store_error``
    The error document of that command.
``no_check``
    True leaves the ``check`` option out of the schema.
``plan``
    ``none`` makes a plan without per-file actions.
``skipped``
    Command name to a list of ``{id, reason, message}`` reported in ``skipped[]``.
``coarser``
    True refuses ``elevation download --cutout`` as Kartograf 0.15.4 does where the
    newest edition has a grid of 5 m (a failed unit, ``resolution_mismatch``); without
    ``--cutout`` the call writes two sheets.
``no_sheets``
    True leaves the options of sheets out of the schema, as Kartograf before ``--prj``.
``names``
    Command name to the list of file names the call writes (one per call by default).
``payloads``
    Command name to the path of a file whose bytes the call writes, under every name it
    writes, instead of the text that stands for data by default: a real GeoTIFF or
    GeoPackage that the next step of a test can read.
``lines``
    Command name to the lines of Nogat DEV §20 that the call merges into the
    ``ATTRIBUTION.txt`` of its directory once its files are written; :data:`LINES` by
    default, as Kartograf 0.12 writes them, and ``[]`` writes none (a Kartograf before
    0.10.0). The plan lists the file and ``files[]`` reports it, as Kartograf does.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

VERSION = "kartograf 9.9.9-fake"
CRS = ["EPSG:2180", "EPSG:4326", "EPSG:2176", "EPSG:5514"]
EXIT_OF = {"conflict": 4, "source_unavailable": 5, "no_data": 14, "validation_error": 2}
ATTRIBUTION = "ATTRIBUTION.txt"
LINES: dict[str, list[str]] = {
    "elevation download": [
        "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT (wytworzono b.d., "
        "pozyskano 2026-12-12); dane przetworzone"
    ],
    "landcover download": [
        "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, BDOT10k (wytworzono "
        "2025, pozyskano 2026-12-13); dane przetworzone"
    ],
    "soil hsg": [
        "Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 "
        "(https://creativecommons.org/licenses/by/4.0/); dane przetworzone"
    ],
}
"""The lines that Kartograf 0.12 merges into ``ATTRIBUTION.txt`` (its
``kartograf.attribution``, ``source_line`` of the sidecar each file would have): G of
the NMT cutout, whose WCS answer names no year of the data (``b.d.``), with the day of
the download; G of a BDOT10k county package with the year of its ``Last-Modified``;
SG of the soil groups, which has no values."""
_DATED = "pozyskano "
"""What a line naming the day of its download has (G, Z, W): Kartograf plans to
replace an existing ``ATTRIBUTION.txt`` that will get such a line."""


def _option(name: str, kind: str, **extra: Any) -> dict[str, Any]:
    return {
        "name": name,
        "type": kind,
        "required": extra.pop("required", False),
        "description": f"the {name} option of the fake",
        **extra,
    }


def _enum(*values: str) -> list[dict[str, str]]:
    return [{"value": value, "meaning": f"the value {value}"} for value in values]


def _area(crs_option: str) -> list[dict[str, Any]]:
    return [
        _option("bbox", "array", items="number", one_of="area"),
        _option(crs_option, "string", enum=_enum(*CRS)),
        _option("geometry", "string", path_role="input", one_of="area"),
        _option("layer", "string"),
    ]


def _own(command: str, crs_option: str, sheets: bool) -> list[dict[str, Any]]:
    if command == "elevation download":
        of_sheets = [
            _option("sheet_system", "string", enum=_enum("1992", "2000")),
            _option("resolution", "string"),
            _option("prj", "boolean", default=False),
        ]
        return [
            *(of_sheets if sheets else []),
            _option("product", "string", required=True, enum=_enum("nmt", "nmpt")),
            _option("country", "string", enum=_enum("pl", "cz", "auto")),
            *_area(crs_option),
            _option("cutout", "boolean", default=False),
            _option("horizontal_crs", "string", enum=_enum("EPSG:2180", "EPSG:5514")),
            _option("vertical_crs", "string", enum=_enum("EVRF2007", "KRON86")),
        ]
    if command == "landcover download":
        return [
            _option("product", "string", required=True, enum=_enum("bdot10k", "bdoo")),
            _option("teryt", "string", one_of="area"),
            *_area(crs_option),
        ]
    if command == "soil hsg":
        return [
            _option("depth", "string", enum=_enum("0-5cm", "5-15cm")),
            _option("depth_rule", "string", enum=_enum("least-permeable")),
            *_area(crs_option),
        ]
    return []


def _output(plain: bool, no_check: bool) -> list[dict[str, Any]]:
    if not plain:
        return [
            _option("output_dir", "string", required=True, path_role="root"),
            _option("check_updates", "boolean"),
        ]
    options = [
        _option("output_dir", "string", path_role="output", one_of="target"),
        _option("root", "string", path_role="root", one_of="target"),
        _option("force", "boolean"),
    ]
    return options if no_check else [*options, _option("check", "boolean")]


COMMANDS = ("elevation download", "landcover download", "soil hsg")


def _envelope(
    command: str, result: Any, status: str = "ok", *, check: bool = False, **extra: Any
) -> str:
    document = {
        "schema": "kartograf-result/1",
        "tool": "kartograf",
        "version": "9.9.9",
        "command": command,
        "check": check,
        "status": status,
        "result": result,
        **extra,
    }
    return json.dumps(document)


def _fail(error: dict[str, Any], command: str) -> int:
    code = error.get("code", "source_unavailable")
    document = {
        "schema": "kartograf-error/1",
        "code": code,
        "title": code,
        "message": error.get("message", f"the fake failed {command}"),
        "details": error.get("details", {}),
        "exit_code": error.get("exit_code", EXIT_OF.get(code, 1)),
    }
    if error.get("hint"):
        document["hint"] = error["hint"]
    print("Info: progress line of the fake", file=sys.stderr)
    print(json.dumps(document), file=sys.stderr)
    return int(document["exit_code"])


def _value(args: list[str], flag: str) -> str | None:
    prefix = flag + "="
    for arg in args:
        if arg.startswith(prefix):
            return arg[len(prefix) :]
    return None


def _names(command: str, args: list[str], scenario: dict[str, Any]) -> list[str]:
    """The names of the files a call would write, as Kartograf names them."""
    if command in scenario.get("names", {}) and not _value(args, "--teryt"):
        return list(scenario["names"][command])
    area = _value(args, "--bbox") or Path(_value(args, "--geometry") or "area").stem
    area = area.replace(",", "_").replace(".0", "")
    if command == "elevation download" and "--cutout" in args:
        return [f"{area}.tif"]
    if command == "elevation download":
        sheets = ("M-34-43-A-c-1-3", "M-34-43-A-c-1-4")
        return [f"{sheet}.{ext}" for sheet in sheets for ext in ("asc", "prj")]
    if command == "landcover download":
        return [f"{_value(args, '--teryt') or '1465'}.gpkg"]
    return [f"hsg_{area}.tif"]


def _content(name: str) -> bytes:
    return (name * 50).encode("utf-8")


def _payload(command: str, name: str, scenario: dict[str, Any]) -> bytes:
    """The bytes of a file: those of the scenario's payload, else a stand-in text."""
    source = scenario.get("payloads", {}).get(command)
    return Path(source).read_bytes() if source else _content(name)


def _lines(command: str, scenario: dict[str, Any]) -> list[str]:
    return list(scenario.get("lines", {}).get(command, LINES[command]))


def attribution_action(directory: Path, lines: Sequence[str]) -> str | None:
    """The action of Kartograf's plan for ``ATTRIBUTION.txt``: ``write``, ``replace``.

    ``None`` without lines, or when the file holds them all and none names a day.
    """
    path = directory / ATTRIBUTION
    if not lines:
        return None
    if not path.exists():
        return "write"
    held = path.read_text(encoding="utf-8").splitlines()
    if all(line in held for line in lines) and not any(_DATED in x for x in lines):
        return None
    return "replace"


def write_lines(directory: Path, lines: Sequence[str]) -> dict[str, Any] | None:
    """Merge ``lines`` into ``ATTRIBUTION.txt`` of ``directory`` and report the file.

    UTF-8, one line per line, each ending in a newline, the lines already there kept
    first; ``None`` when there are no lines or the file holds them all.
    """
    path = directory / ATTRIBUTION
    held = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    merged = list(dict.fromkeys([*held, *lines]))
    if not lines or merged == held:
        return None
    data = "".join(f"{line}\n" for line in merged).encode("utf-8")
    status = "replaced" if path.exists() else "written"
    path.write_bytes(data)
    return {
        "path": str(path),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "status": status,
    }


def _call(command: str, args: list[str], scenario: dict[str, Any]) -> int:
    if command in scenario.get("hang", []):
        time.sleep(60)
    if command in scenario.get("crash", {}):
        print("Traceback: the fake crashed", file=sys.stderr)
        return int(scenario["crash"][command])
    if command in scenario.get("garbage", []):
        print("this is not json")
        return 0
    key = "plan_errors" if "--check" in args else "errors"
    if command in scenario.get(key, {}):
        return _fail(scenario[key][command], command)
    target = _value(args, "--output-dir")
    if target is None:
        print("error: --output-dir is required", file=sys.stderr)
        return 2
    directory = Path(target)
    force = "--force" in args
    check = "--check" in args
    names = _names(command, args, scenario)
    paths = [directory / name for name in names]
    actions = [
        {
            "path": str(path),
            "action": "conflict" if path.exists() and not force else "write",
        }
        for path in paths
    ]
    for entry, path in zip(actions, paths, strict=True):
        if path.exists() and force:
            entry["action"] = "replace"
        if entry["action"] == "conflict":
            entry["reason"] = "output_exists"
    if check:
        if scenario.get("plan") == "none":
            print(_envelope(command, {"schema": "kartograf-plan/1"}, check=True))
            return 0
        placed = [entry for entry in actions if entry["action"] != "conflict"]
        action = attribution_action(directory, _lines(command, scenario))
        if placed and action is not None:
            actions.append({"path": str(directory / ATTRIBUTION), "action": action})
        plan = {"schema": "kartograf-plan/1", "items": actions}
        print(_envelope(command, plan, check=True))
        return 0
    conflicts = [entry["path"] for entry in actions if entry["action"] == "conflict"]
    if conflicts:
        error = {
            "code": "conflict",
            "message": f"{len(conflicts)} output file(s) already exist",
            "details": {"reason": "output_exists", "paths": conflicts},
            "hint": "Use --force to replace them, or choose another --output-dir.",
        }
        return _fail(error, command)
    if scenario.get("coarser") and "--cutout" in args:
        unit = {
            "id": "PL",
            "status": "failed",
            "code": "data_error",
            "reason": "resolution_mismatch",
            "message": "the newest edition has cells of 5 m, not 1 m",
        }
        result = {"schema": "kartograf-download/1", "files": [], "skipped": []}
        print(_envelope(command, result, "failed", items=[unit]))
        return 11
    outcome = scenario.get("outcomes", {}).get(command, "ok")
    skipped = scenario.get("skipped", {}).get(command, [])
    written = (
        paths[:1] if outcome == "partial" else [] if outcome == "failed" else paths
    )
    files: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    directory.mkdir(parents=True, exist_ok=True)
    for path in written:
        data = _payload(command, path.name, scenario)
        status = "replaced" if path.exists() else "written"
        path.write_bytes(data)
        files.append(
            {
                "path": str(path),
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "status": status,
            }
        )
        items.append({"id": path.stem, "status": "ok"})
    attribution = write_lines(directory, _lines(command, scenario)) if written else None
    if attribution is not None:
        files.append(attribution)
    for path in paths[len(written) :] if outcome != "ok" else []:
        items.append(
            {
                "id": path.stem,
                "status": "failed",
                "code": "source_unavailable",
                "reason": "download_failed",
                "message": f"the fake could not fetch {path.name}",
            }
        )
    result = {"schema": "kartograf-download/1", "files": files, "skipped": skipped}
    notices = [
        {"level": "info", "code": "fake_notice", "message": f"fake notice of {command}"}
    ]
    status = outcome if outcome != "ok" else "ok"
    print(_envelope(command, result, status, items=items, notices=notices))
    return {"ok": 0, "partial": 10, "failed": 11}[status]


def _list_store(command: str, args: list[str], scenario: dict[str, Any]) -> int:
    if "store_error" in scenario:
        return _fail(scenario["store_error"], command)
    segment, unit = _value(args, "--segment"), _value(args, "--units")
    entries = [
        {
            "kind": kind,
            "segment": segment,
            "name": name,
            "path": file["path"],
            "label": file["label"],
            "sidecar": {
                "schema": "kartograf-meta/1",
                "sha256": file["sha256"],
                "license": {"attribution": file["attribution"]},
                **({"extra": file["extra"]} if "extra" in file else {}),
            },
        }
        for name, file in scenario["store"].get(segment, {}).items()
        if Path(name).stem == unit
        for kind in ("version", "link")
    ]
    print(_envelope(command, {"schema": "kartograf-store/1", "entries": entries}))
    return 0


def main(argv: list[str]) -> int:
    """Answer one call the way the scenario says."""
    scenario: dict[str, Any] = json.loads(os.environ.get("FAKE_KARTOGRAF") or "{}")
    if scenario.get("log"):
        with Path(scenario["log"]).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(argv) + "\n")
    if argv == ["--version"]:
        print(scenario.get("version", VERSION))
        return 0
    if argv[:2] == ["commands", "schema"]:
        command = (_value(argv, "--command") or "").strip()
        if command in scenario.get("garbage", []):
            print("this is not json")
            return 0
        lists = scenario.get("store_command", "store entries")
        if command == lists and ("store" in scenario or "store_error" in scenario):
            options = [
                _option("segment", "string", required=True),
                _option("units", "array", items="string"),
                _option("limit", "integer", required=True),
            ]
            result = {"schema": "kartograf-commands/1", "tool": "kartograf"}
            entry = {"name": command, "options": options}
            print(_envelope("commands schema", {**result, "commands": [entry]}))
            return 0
        if command not in COMMANDS:
            print(f"error: unknown command {command!r}", file=sys.stderr)
            return 2
        plain = bool(scenario.get("plain", True))
        options = [
            *_own(
                command,
                str(scenario.get("crs_option", "bbox_crs")),
                not scenario.get("no_sheets"),
            ),
            *_output(plain, bool(scenario.get("no_check", False))),
        ]
        entry = {"name": command, "options": options}
        result = {"schema": "kartograf-commands/1", "tool": "kartograf"}
        print(_envelope("commands schema", {**result, "commands": [entry]}))
        return 0
    command = " ".join(argv[:2])
    if argv[0] == "store":
        return _list_store(command, argv[2:], scenario)
    if command not in COMMANDS:
        print(f"error: unknown command {command!r}", file=sys.stderr)
        return 2
    return _call(command, argv[2:], scenario)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
