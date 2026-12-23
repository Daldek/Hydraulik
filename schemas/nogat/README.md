# Copies of the Nogat standard

Verbatim copies (ERR-3, AGI-4.1) of the files below, from the
[Nogat](https://github.com/Daldek/Nogat) repository at the tag `std-1.9` (standard 1.9,
Nogat `v0.9.0`, commit `99dbb61`):

- `error_registry.json` (Nogat `standards/error_registry.json`): error codes, exit
  codes and HTTP statuses. `src/hydraulik/_errors.py` is generated from it with
  `uv run scripts/generate_errors.py`.
- `result-1.schema.json`, `error-1.schema.json`, `command-list-1.schema.json`,
  `commands-1.schema.json` (Nogat `schemas/agent/`): the schemas of the result envelope,
  the error document, the summary of the command catalog and the catalog.
  `tests/contract/` validates Hydraulik's documents against them.
- `card-1.schema.json` (Nogat `schemas/formula/`): the schema of a formula card;
  `tests/contract/test_formulas.py` validates `formulas/*.toml` against it.

`src/hydraulik/nogat_formulas.py` is the verbatim copy of the reference module
(Nogat `standards/reference/nogat_formulas.py`, CMP-8.1) at the same tag; the specs of
`docs/FORMULAS.md` are written with it.

`scripts/nogat_interface.py` is the verbatim copy of the reference module
`standards/reference/nogat_interface.py` of Nogat's stage-3 plan branch (commit
`cbc2ece`, SHA-256 `50920a499d5222287a52d93374ecdfe31eb56e7466320b01046c1890ac23121a`):
the readers and the writer of `interface/` (AGI-4.5) that
`scripts/generate_interface.py` uses.

Do not edit these files; copy them again from the tag of the next standard, then
regenerate `_errors.py` and the formula files (`uv run scripts/generate_formulas.py`)
and run the gate.
