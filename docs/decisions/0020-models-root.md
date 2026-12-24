# ADR-0020: Hydraulik reports a models root that no command writes to on its own

- Status: accepted (2026-12-13: option B1, and `hydraulik-config/1` is kept); amends the consequence of
  [ADR-0001](0001-plain-output-only.md) that `config show` reports no store
- Date: 2026-12-13
- Amended by: [ADR-0025](0025-command-line-convention.md) (2026-12-24: `settings[]` has `source` and `name` as `store` does)
- Requirements: [ADR-0001](0001-plain-output-only.md), DEV-18.2, DEV-18.6, DEV-18.7,
  DEV-19.1, DEV-19.11, DEV-19.12, AGI-3.4, ECO-085

## Context

DEV-18.2 gives every Nogat tool's data a place under `data_dir`, and its table names
`<data_dir>/models` for Hydraulik. `nogat doctor` (Nogat `scripts/doctor.py`, std-1.9)
lists that `models` row: it asks `hydraulik config show --json` for the member `store`
(`root`, `source`, `name`) and, when the answer has none, falls back to `HYDRAULIK_ROOT`,
`[hydraulik] root` and `<data_dir>/models` by itself. Until 0.2.0 `config show` printed
`"store": null` and `settings.py` read no `data_dir`, so the doctor showed a row that
Hydraulik knew nothing about (the deviation DEV-18.2, DEV-18.7 in `CLAUDE.md`).
[ADR-0001](0001-plain-output-only.md) keeps every write explicit: `--output-dir` and
`--output`, no `--root`, no marker, no default target.

## Options considered

| Option | Verdict |
|---|---|
| B1. Resolve and report a root (`HYDRAULIK_ROOT`, `[hydraulik] root`, default `<data_dir>/models`); `config show` reports it; writing stays explicit through `--output-dir`, and the usage guide puts a model at `-o <root>/<name>` | Chosen |
| B2. The root is the target when `--output-dir` is not given (`<root>/<name>`) | Rejected: option B of ADR-0001, a hidden place that fills the disk, and it needs a new name option |
| B3. A relative `--output-dir` is resolved under the root | Rejected: a relative path would mean two things |
| B4. A versioned store with a marker and `--root` | Rejected: option D of ADR-0001; no consumer needs versions of a model |

## Decision

Option B1 (`hydraulik.settings`):

- **Two settings.** `data_dir`, a shared key: `HYDRAULIK_DATA_DIR`, `NOGAT_DATA_DIR`,
  `[hydraulik] data_dir`, `[nogat] data_dir`, then `platformdirs.user_data_path("nogat")`.
  `root`: `HYDRAULIK_ROOT`, `[hydraulik] root`, then `<data_dir>/models`. A leading `~` is
  expanded in both. `cache_dir` stays unread. `settings[]` of `config show` lists both
  with Hydraulik's own source strings (`env:HYDRAULIK_ROOT`, `file:[hydraulik]`,
  `default`).
- **`store` of `config show`.** `{root, source, name, exists, size_bytes}`, the form of
  Kartograf's `StoreInfo` (DEV-18.6) and the form `nogat doctor` reads: `source` is
  `default`, `env` or `file`; `name` is the variable (`HYDRAULIK_ROOT`) or the table
  (`[hydraulik]`), `null` for the default; `size_bytes` counts the bytes below the root, a
  hard-linked file once, and is `null` while the root is missing.
- **`hydraulik-config/1` keeps its number.** `store` widens from `null` to the object: a
  new value of an existing field, whose one reader in the registry, `nogat doctor`,
  already takes the object (ECO-085).
- **Nothing writes to the root on its own.** `--output-dir` and `--output` stay required
  (DEV-19.1). There is no `--root` option: AGI-3.4's `--root` belongs to a versioned
  store, and the contract test keeps `root` out of option names. There is no marker file:
  DEV-19.12 markers are for versioned stores.

## Consequences

- The root is no store in the sense of DEV-19.11: Hydraulik writes no marker there and
  does not refuse it as a target, and other tools may write plain files into it.
- [ADR-0001](0001-plain-output-only.md) stays in force for every write: no `--root`, no
  `store init`, no marker, no default target. Only its consequence „`config show` reports
  no store” is replaced: it reports the models root, and still no credentials.
- `nogat doctor` takes the `models` row from Hydraulik; a root outside `data_dir` is its
  deviation `store_outside_data_dir` (DEV-18.7 part 1), as for any other tool.
- `config show` walks the root once to count its bytes; a large root makes the call take
  longer, as Kartograf's does.

## Errata

None.
