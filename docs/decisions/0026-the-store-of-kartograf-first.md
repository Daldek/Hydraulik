# ADR-0026: `terrain download` looks into Kartograf's store first

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0006](0006-kartograf-adapter.md) (every file came from the provider)

## Context

Nogat DAT-9.2: in a deployment a program looks in the store first and asks the provider
only for what is missing there. `terrain download` calls Kartograf with `--output-dir`,
which always downloads: a county of BDOT10k (about 100 MB) came again for every model,
beside a store that had it. ADR-0006 rejected reading the store's layout, since it belongs to
Kartograf.

## Options considered

| Option | Verdict |
|---|---|
| A. Ask Kartograf what its store has (`store list`, `store entries` before) and copy the current version | Chosen: offline, read-only, no path is built by Hydraulik |
| B. Call Kartograf in store mode, then copy | Rejected: Hydraulik would write into the store, which may be a replica |
| C. Kartograf's `--check` in store mode | Rejected: it asks the provider about every file |
| D. Cut the terrain from stored sheets | Rejected: another product than the cut Kartograf makes; the numbers would depend on what the store has |

## Decision

1. The plan of Kartograf (`--output-dir --check`) names the files. Each is looked up by its
   unit in the segment that its recipe names.
2. A file that is there is copied and compared with the SHA-256 of its sidecar; its
   provider's lines go into `ATTRIBUTION.txt`. The notice `from_store` names the version.
3. Of several counties only those the store lacks are downloaded (`--teryt`).
4. No store is no notice. A store that cannot be read, or a file that is not what its
   sidecar says, gives the warning `store_unreadable` and a download.

## Consequences

- The three segments (`nmt/pl_1992_1m_evrf2007`, `landcover/pl_bdot10k_gpkg` and the one
  of the soil groups) are Kartograf's names. If one changes, the files are downloaded as before.
- A terrain or soil raster is found only for the same rectangle.
- The version of the store may be older than the provider's; `kartograf ... --upgrade`
  refreshes it.
