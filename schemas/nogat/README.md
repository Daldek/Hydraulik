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

Do not edit these files; copy them again from the tag of the next standard, then
regenerate `_errors.py` and run the gate.
