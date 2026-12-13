# ADR-0014: SFINCS takes its water level and discharges from `hydraulik-boundary/1`, written by Hydraulik

- Status: accepted (Nogat plan `2026-12-09-koga`, step H0, approved by the author on 2026-12-10)
- Date: 2026-12-10
- Requirements: [ADR-0003](0003-engines-are-found-not-bundled.md), [ADR-0004](0004-own-regular-grid-writer.md), [ADR-0012](0012-provider-attribution.md), [ADR-0013](0013-hydraulik-boundary-contract.md); Nogat plan `2026-12-09-koga`
  Decisions 4 and 5

## Context

Until H0 a SFINCS model of Hydraulik had rain only, a closed boundary or outflow cells,
and every time counted from a fixed reference, 2000-01-01. The pilot of Koga (the
Szczecin Lagoon, its level anchored on a gauge) and the child models of a sea model need
a water level along the open edge of the model and the discharges of rivers, handed over
as `hydraulik-boundary/1` ([ADR-0013](0013-hydraulik-boundary-contract.md)). SFINCS reads a water level from `sfincs.bnd`
(points), `sfincs.bzs` (their series) and `sfincs.bca` (their tidal constituents) on the
cells whose mask is 2, and a discharge from `sfincs.src` and `sfincs.dis` (point
sources). `hydromt_sfincs` writes these files, but it is GPL-3.0 ([ADR-0004](0004-own-regular-grid-writer.md)). The facts
below were read in the sources of SFINCS v2.4.1 (`source/src/`); they have not been
checked on a run yet, because no SFINCS exists on the machine where this was written.

## Options considered

| Option | Verdict |
|---|---|
| A. Hydraulik writes `bnd`, `bzs`, `bca`, `src` and `dis` from a `BoundarySet`; the places of the file are the `bnd` points and SFINCS interpolates them onto the mask-2 cells, which `--water-level-edge` chooses as `--outlet` chooses its cells | Chosen |
| B. `hydromt_sfincs` | Rejected: GPL-3.0 ([ADR-0004](0004-own-regular-grid-writer.md)) |
| C. Hydraulik interpolates the level onto every mask-2 cell and writes one `bnd` point per cell | Rejected: SFINCS already weights the two nearest points of each cell (`sfincs_boundaries.f90` 537-585); the file's own places stay what the model reports |
| D. The mean level of a tide as the `A0` line of `bca` | Rejected: SFINCS v2.4.1 never sets the frequency of `A0` (`astro.f90` 79-92), so the mean level goes into `bzs` |

## Decision

Option A, in `hydraulik.engines.sfincs.boundary` and `model build --boundary` (repeatable):

- **Time.** `tref = tstart` is the start of the model in UTC: the start of the common span
  of the time-series boundaries, `--start`, or 2000-01-01T00:00:00Z when there is
  neither. Every `bzs`, `dis` and `precip` time counts seconds from it. SFINCS keeps
  boundary times and coordinates as 4-byte reals (`sfincs_data.f90` 673-679, 796-806),
  so the times stay small; the phases of `bca` are Greenwich phase lags in UTC and the
  nodal factors are taken at `tref` (`sfincs_boundaries.f90` 443-448).
- **Period.** By default the common span of the time series (from the latest first value
  to the earliest last value over every place and quantity used); `--start` and `--stop`
  choose inside it. The series of several files are put on the union of their instants,
  which reproduces SFINCS's own linear interpolation; gaps inside the period are bridged
  linearly and counted, and a series is never extended beyond its values.
- **Water level.** `--water-level-edge` (a line or polygon) makes the edge cells it
  touches mask 2. Each needs a neighbour of mask 1, because a flux point between two
  boundary cells is inactive (`sfincs_domain.f90` 1838-1856); a corner cell stays a
  regular cell with a notice, and a cell is never both outflow and water level. The
  places of every water-level boundary are the `bnd` points, in file order. A time
  series goes into `bzs`; a tide goes into `bca` (one `[forcing]` block per `bnd` point,
  the same constituents in the same order in every block, as SFINCS fills one name
  table from all blocks, `sfincs_boundaries.f90` 433), with Delft3D's names
  (`hydraulik.engines.tide`), and its mean level Z0, constant, into `bzs`. Unknown names
  are refused before writing: SFINCS would only print an error and run on undefined
  values (`astro.f90` 902-907).
- **Discharge.** A discharge place is a point source (`src`, `dis`). It must lie on a cell
  of mask 1: continuity and rain apply only there (`sfincs_continuity.f90` 114), so water
  given to a boundary cell would be lost.
- **Rules shared with the other engines** (`hydraulik.boundary.forcing`): the datum of the
  terrain, `--datum-name` and `--datum-epoch`, must equal the datum of every water level;
  water levels are all time series or all harmonic; a quantity SFINCS does not take (`u`,
  `v`, `salinity`, `temperature`) is refused, never dropped; places in another CRS are
  moved into the CRS of the model.
- **Rain is optional.** A model needs a rain, a boundary or both. Without rain there is no
  `precipfile` and no `storecumprcp` (SFINCS would write an array it never allocated,
  `sfincs_ncoutput.F90` 514-517), and the infiltration options are refused (SFINCS
  infiltrates rain only, `sfincs_infiltration.f90` 63-145). The rain starts at the model
  start.
- **Balance.** A run with mask-2 cells or a `srcfile` is forced at its boundary: the water
  that crossed it is not in the map, so `results read` and `model couple` list
  `balance.forcing`, raise no `balance_residual` or `balance_gain` flag and say why
  (`boundary_forcing`).
- The attribution and terms of every boundary file go into the model's `ATTRIBUTION.txt`
  ([ADR-0012](0012-provider-attribution.md)).

## Consequences

- A SFINCS model and a D-Flow FM model can be written from the same boundary file; their
  files are not interchangeable, their inputs are (plan Decision 5).
- `ModelInputs` takes a `tref`; the constant `TREF` is gone.
- `hydraulik-model/1` gains `boundary` and `elevation.datum`, and its `rain` may be null;
  `hydraulik-results/1` and `hydraulik-couple/1` gain `balance.forcing`. The versions
  stay `/1`: Hydraulik has not been released and no other project reads these documents
  yet.
- The formats rest on the v2.4.1 sources. `tests/integration/test_boundary_sfincs_live.py`
  runs the toy bay of `hydraulik.testing` on a real SFINCS (`pytest -m live`); it has
  not run yet.
