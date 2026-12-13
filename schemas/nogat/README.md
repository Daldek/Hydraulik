# Copies of the Nogat standard

Verbatim copies (ERR-3, AGI-4.1) of the files below, from the
[Nogat](https://github.com/Daldek/Nogat) repository at commit `cc656e7`, the draft then
called standard 2.1 and published as 1.0 (`std-1.0`). The current standard is `std-1.9`:
its `error_registry.json` (same codes, wider meanings), `result-1.schema.json`
(`computation_version`) and `commands-1.schema.json` (`effects`, `check`, `rest`,
reserved groups) differ from these copies; `error-1.schema.json` is the same. Replace the
copies by those of a tag:

- `error_registry.json` (Nogat `standards/error_registry.json`): error codes, exit
  codes and HTTP statuses. `src/hydraulik/_errors.py` is generated from it with
  `uv run scripts/generate_errors.py`.
- `result-1.schema.json`, `error-1.schema.json`, `commands-1.schema.json` (Nogat
  `schemas/agent/`): the schemas of the result envelope, the error document and the
  command catalog. `tests/contract/` validates Hydraulik's documents against them.

Do not edit these files; copy them again when the standard changes.
