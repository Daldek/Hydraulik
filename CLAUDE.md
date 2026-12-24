# CLAUDE.md

## Project

Hydraulik builds SFINCS flood models from terrain, land cover, design rain and
boundaries (`hydraulik-boundary/1`, a contract it owns: `docs/BOUNDARY.md`), runs the
external SFINCS engine, optionally couples it with an EPA SWMM sewer network, and
writes, runs and reads D-Flow FM 2D models (a library, for Koga). Profile: `tool` (DEV
§1), registry status `research`, `computes: true` (CMP). The copies of Nogat's
standard and their version are in `schemas/nogat/README.md`. Overview: [README.md](README.md).

SFINCS (GPL-3.0, compiled by the user from the source, with the recipe in
`_data/sfincs`; never a ready-made image or binary, ADR-0019), D-Flow FM (AGPL-3.0,
built by the user with the recipe in `_data/dflowfm`), `hydromt_sfincs` (GPL-3.0) and
SWMM are external: Hydraulik is MIT, finds the engines on the user's machine and never
bundles, installs or redistributes them (ECO-041, DEV-13.5). Nothing in this repository
imports `hydromt_sfincs` or `dfm_tools`.

## Critical rules

- Without the maintainer's approval in the session: no merges, tags, releases,
  force-pushes or history rewrites (DEV-3.3). Work on a topic branch from
  `develop`; do not push.
- Change only this repository; a need in another project is a GitHub issue
  labelled `request` in that project (DEV-17.5). Do not edit
  uncommitted files of the main checkout.
- Never bundle, download or `pip install` an engine from the code. Detect it
  (`hydraulik engines list`), and raise `missing_dependency` with the install
  hint when it is absent. SFINCS is only the user's own build (the setting or
  `PATH`, its library beside it); its hint is the recipe, never an image or a
  download (ADR-0019).
- Data is written only through `--output-dir` and `--output` (DEV-19.1) with
  the plain-write rules of `hydraulik.output` (DEV §19). Hydraulik has no store;
  a models root that `config show` reports and that no command writes to on its
  own (ADR-0020).
- Every error is a registry code (`schemas/nogat/error_registry.json`);
  precision goes to `details.reason` (ERR-1). Never invent a code.
- Never edit generated files: `src/hydraulik/_errors.py`
  (`uv run scripts/generate_errors.py`), `src/hydraulik/_formula_constants.py`,
  `docs/FORMULAS.md` and `formulas/*.toml` (`uv run scripts/generate_formulas.py`),
  `AGENTS.md` and `llms.txt` (`hydraulik commands guide`), `interface/`
  (`uv run scripts/generate_interface.py`); a contract test compares each with its
  source.
- Unit tests never touch the network or an engine: use `tests/fixtures/` and the
  fake engines of `tests/`. A test that needs an engine or the network carries
  `@pytest.mark.live` (DEV-10.1) and skips itself when the engine is missing.
- Units are in names: `dx_m`, `discharge_m3s`, `intensity_mm_h` (DEV-8.2).
- No shims, aliases or deprecated paths; migrate every caller (ECO-020). The one
  exception is a renamed command or option: its former name is an `old_names` of the
  catalog until `REMOVED_IN` (`catalog/spec.py`), then both go (ADR-0025).
- `src/hydraulik/_data/landcover/cover_cn.csv` is a copy of Hydrolog's table of curve
  numbers: change it there, then copy it with its version and checksum (ADR-0022).
- Every computing command has a reference corpus (CMP-2.9): `tests/reference/` in the
  gate, `tests/reference_live/` by hand on SFINCS v2.4.1. A change of a canonical
  result raises the command's `computation_version` (`catalog/commands.py`) and records
  the command again in the same commit (`uv run python -m
  tests.contract.test_reference_corpus "<group> <verb>"`); only a dependency update whose
  differences all stay within a relative 1e-12 records again without a raise, in a
  commit that names the dependency and the largest difference. Never record to make a
  failing check pass.

## Environment and commands

```
uv sync --locked --all-extras      # environment in .venv (DEV-6.2, DEV-6.3)
scripts/gate.sh                    # before every commit (DEV-7.6)
uv run pytest                      # tests without live (default)
uv run pytest -m live              # tests that use the real engines
uv run scripts/generate_errors.py  # regenerate src/hydraulik/_errors.py
uv run scripts/generate_formulas.py   # docs/FORMULAS.md, formulas/*.toml, _formula_constants.py
uv run scripts/generate_interface.py  # interface/ (Nogat AGI-4.5); --check fails when stale
uv run mutmut run                  # mutation testing of the Tier A formulas (CMP-7.1), not in the gate
uv run scripts/mutation_scores.py --write   # its summary, exit 1 on a survivor; the scores for FORMULAS.md
uv run hydraulik commands guide --format agents > AGENTS.md   # and llms.txt
uv run python -m tests.contract.test_reference_corpus ["<group> <verb>"]   # record the corpus
```

Engines (settings in `nogat.toml` `[hydraulik]` or environment, see `docs/USAGE.md`):
`HYDRAULIK_SFINCS_EXE` (your own build), `HYDRAULIK_SFINCS_LIBRARY` (shared library
for the coupling; default: beside the executable), `HYDRAULIK_DFLOWFM_EXE`,
`HYDRAULIK_DFLOWFM_IMAGE`, `HYDRAULIK_KARTOGRAF_EXE`.

## Code map

```
src/hydraulik/
  __init__.py, exceptions.py, _errors.py   public API, errors (generated registry)
  _formulas.py, nogat_formulas.py          formula registry; Nogat's module (CMP-8.1 copy)
  _formula_versions.py                     formula_versions of an operation (leaf, no NumPy)
  settings.py                              nogat.toml, HYDRAULIK_*, config show
  _install.py                              the exact install command of an extra (hints)
  output.py                                plain-mode writer (preflight, staging, files[])
  documents.py                             typed result documents (to_dict, to_json)
  attribution.py                           provider attribution texts and forms (ADR-0012)
  catalog/{spec,commands,validate,envelope,dispatch}.py   the command catalog (AGI §2)
  catalog/old_names.py                     former names, their notice (AGI-3.20)
  cli/{parser,render,messages}.py          argparse CLI generated from the catalog
  agent_guide.py, _data/agents/            AGENTS.md, llms.txt, the block for consumers
  operations/                              functions behind the commands
  boundary/{model,netcdf,adapters,forcing} hydraulik-boundary/1, producers, engine rules
  testing.py                               toy boundary files for other projects (DEV-10.6)
  engines/{detect,tide}                    find the engines; Delft3D's constituent table
  engines/{sfincs,swmm,dflowfm}            write, run and read each engine
  _data/sfincs/, _data/dflowfm/            the recipes that build SFINCS and the D-Flow FM image
  coupling/                                exchange laws, coupler, balance, diagnostics
  coupling/scheme.py                       the coupling scheme of one interval (spec)
  data/                                    Kartograf CLI, Hydrolog rain, PMAXTP documents, field names (DAT)
  data/formulas.py                         Tier B of the rain, hydrographs and PMAXTP
  terrain/, model/                         DEM and land cover to model files
  model/scs.py                             SCS retention and curve number (specs)
  model/landcover.py                       land cover to n and CN (unreferenced specs)
  flags.py                                 thresholds that flag a result (unreferenced)
  schemas/                                 JSON Schemas of the result documents
tests/{unit,integration,contract,fixtures}
tests/reference/, tests/reference_live/   the reference corpus: cases, inputs (CMP-2.9)
tests/reference_tool.py                   the catalog as the tool of szkarpawa.testing.corpus
```

## Documentation map

| Task | Read |
|---|---|
| How the commands are used, task by task | `docs/USAGE.md` (its `bash` blocks are run by `tests/contract/test_docs_examples.py`; keep reference tables out, they come from the catalog) |
| Why a decision was taken | `docs/DECISIONS.md` and `docs/decisions/` |
| Change the boundary contract or an engine's boundary files | `docs/BOUNDARY.md`, ADR-0013 to ADR-0016, `hydraulik.boundary.forcing` (the rules both engines share) |
| Add or change a command | `src/hydraulik/catalog/commands.py` (declare it once), then the function in `operations/` and the tests of `tests/contract/` |
| Change the agent interface | the Nogat standard, AGI §2 to §4 and §7 |

## Session workflow

Start: this file, the progress note, `git status`, `git log --oneline -10`,
the open `request` issues of the repository (DEV-17.1). The progress note and the
plans are kept outside the repository (ECO-116); the host's local agent
configuration says where. Work on a topic branch from `develop` (DEV-3.1). Plan
first for a change of a public interface or of more than one module (DEV-17.4).
End: update the progress note (DEV-17.3) and `docs/CHANGELOG.md` (DOC-7.2), run
the gate.

## Cross-project context

Registry entry: <https://github.com/Daldek/Nogat/blob/develop/ecosystem.yaml>
(Hydraulik). Kartograf is called as a CLI subprocess and Hydrolog as a library, both
optional; Obserwator's documents and series are read as files the user brings
(ADR-0024).

## Deviations

- DEV-3.1: `main` is not yet the default branch on GitHub (a repository setting).
- DEV-3.6, DEV-13.6, DEV-13.7: no ruleset protects `main` and `develop`, and
  Dependabot security updates and private vulnerability reporting are off; GitHub
  settings still to be changed (`SECURITY.md` exists).
- AGI §5, §6: not applicable, the registry declares no MCP server and no REST API.
- DOC-4.2: the command index of AGENTS.md points to `commands schema` for each
  command, not to a page of a generated reference.
- ERR-6, DEV-2.3: human-readable error text is Polish for the common reasons
  (`cli/messages.py`); other messages stay English.
- AGI-8.2: `commands guide --inject` rewrites the named file in place (temporary
  file and `os.replace` in its directory); it is not a DEV §19 write.
- CMP §1 to §9 (`computes: true`): until step C4 of
  ADR-0021, CMP-2.4 and CMP-2.5 do not hold for the
  class tables, the per-cell values, the thresholds and the 1 cm branch of the exchange
  law, whose specs are `unreferenced` until their values are set.
- DEV-19.21: the engine files keep the engines' names (`sfincs.inp` and the files it
  names, `sfincs_map.nc`, `sfincs_his.nc`, `sfincs.log`, `network.inp`, `network.rpt`),
  not `hydraulik_<content>_…`; the exception is asked for in
  [Nogat issue #4](https://github.com/Daldek/Nogat/issues/4).
- REL-2.1, REL-2.3, REL-3.1: no release workflow (`v0.1.0` has no GitHub Release) and
  no CI job that installs the built wheel and runs the contract tests; the
  distribution is `hydraulik`, not `nogat-hydraulik`, until it is on PyPI.
