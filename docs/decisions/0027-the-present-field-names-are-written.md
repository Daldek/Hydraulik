# ADR-0027: The present field names are written, and the old option names are gone

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0013](0013-hydraulik-boundary-contract.md) (the attributes of the datum and the
  form of `provenance`), [ADR-0025](0025-command-line-convention.md) (its old names go)

## Context

The readers take the old and the present names of Nogat's data model (DAT §10), and the
schemas have named both. A result that changes its names is computed once more, so the
names should change once.

## Decision

1. Results, tables and boundary files have the present names alone, and the schemas
   describe them alone: the units `_m3_per_s`, `_m_per_s`, `_mm_per_h`, `_h`; `vertical_crs`
   and `vertical_epoch` in place of `datum`. A system that DAT-5.2 lists is written by its
   key. An older boundary file is read for good.
2. `provenance` of a boundary has the form of DAT-7.1: `producer` with `tool` and
   `version`, and the `computation` of the command.
3. A CSV ends its lines with CRLF (DAT-6.2).
4. The names that ADR-0025 replaced are gone, with `old_names` and `REMOVED_IN`.
5. Names inside the code that no document shows (`discharge_m3s` of a formula) stay:
   renaming them would change every spec and mutation score and no result.

## Consequences

`computation_version` rises for nine commands; no computed value changes.
