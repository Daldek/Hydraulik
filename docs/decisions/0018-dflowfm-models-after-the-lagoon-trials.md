# ADR-0018: A D-Flow FM mesh never merges faces, and a model takes an initial level, a discharge across a line and the attribution of its inputs

- Status: accepted (the gaps that the D-Flow FM models of the Szczecin Lagoon trials
  found on 2026-12-11; the night work and its merge into `develop` approved by the author
  on 2026-12-11); amends [ADR-0016](0016-dflowfm-model-files.md) (laterals, the attribution) and [ADR-0017](0017-dflowfm-mesh-holes-and-zones.md) (closed loops)
- Date: 2026-12-11
- Requirements: [ADR-0012](0012-provider-attribution.md), [ADR-0013](0013-hydraulik-boundary-contract.md), [ADR-0016](0016-dflowfm-model-files.md), [ADR-0017](0017-dflowfm-mesh-holes-and-zones.md), DEV §20

## Context

The two D-Flow FM models of the Szczecin Lagoon (the first trial and variant B, built
with `write_model` of `develop` `bb871e8` and run on DIMRset_2027.01) needed five
workarounds in their build scripts:

- Holes that left out two faces came back, as [ADR-0017](0017-dflowfm-mesh-holes-and-zones.md) says, as one face: a hexagon of
  two squares, or a square and a triangle where a refinement zone meets coarser cells.
  The links of such a face are not orthogonal (MeshKernel's cos phi 0.548 in variant B;
  0.75 for a triangle and a square), and D-Flow FM stops with "network is not
  orthogonal" when a link exceeds its `Cosphiutrsh`, 0.5 (`cosphiunetcheck.f90`). The
  script found such loops and filled their holes before `write_model`.
- The inputs had no initial water level; `WaterLevIni` was set in the MDU afterwards.
- A river entering at the edge of the domain could only be a point source in the cell
  inside its inflow line (a 2D lateral), not a discharge across the line.
- The attribution of the bathymetry, the domain and the meteo did not reach the
  model's `ATTRIBUTION.txt`, which was rewritten afterwards.
- Every `[Lateral]` block carried `name`, which DIMRset_2027.01 does not read
  (`init_lateral_forcings` reads `id`, `locationType` or `type`, `applyTransport`, the
  location and `discharge` or `flow`) and warns of.

## Options considered

| Option | Verdict |
|---|---|
| A. Closed loops: put back the faces that a loop encloses, then check every link against `Cosphiutrsh` and refuse a mesh that fails | Chosen |
| B. Closed loops: leave out a face next to the loop so that it opens | Rejected: it takes water away, where the loop is water either way |
| C. Closed loops: only refuse them and let the caller fill the holes | Rejected: the caller cannot see the mesh before it is built |
| D. A discharge line from every discharge boundary of two or more places | Rejected: D-Flow FM takes the value of each point as the discharge of the whole line, which a file of several discharge places does not say it is |
| E. A discharge line for a discharge boundary of one place given its line (`discharge_edges`), as a lone gauge is given its edge | Chosen |
| F. Attribution on each input (`MeteoField`, the bathymetry, the domain) | Rejected for now: one list of lines on the inputs says the same, and the caller knows the sources |

## Decision

- `build_mesh` finds the closed loops as before: the faces of the cut mesh beyond the
  kept ones. The faces left out whose centre lies in a loop are put back, so a loop is
  never one face of several; `MeshSummary.closed_loops` counts the loops. Then
  MeshKernel's orthogonality of every edge is compared with D-Flow FM's limit
  (`MAX_COS_PHI` = 0.5, the default `Cosphiutrsh`, which the MDU does not change): a mesh
  with a link above it is refused with `calculation_error`, reason
  `mesh_not_orthogonal`, the number of such links and the place of the worst one.
  `MeshSummary.max_cos_phi` is the largest cos phi of the mesh.
- `DflowfmInputs.initial_water_level_m` is `[geometry] WaterLevIni`, above the datum of
  the bathymetry. Amended on 2026-12-12 (approved by the author before v0.1.0): its
  default is `None`, the mean over the water-level places of the boundaries of each
  place's level at the model start (a series interpolated linearly to the start, a
  harmonic place its `A0`), and 0 (D-Flow FM's default) only without a water-level
  boundary, so a model whose sea stands far from the datum does not start with a wave.
- `DflowfmInputs.discharge_edges` maps a discharge boundary of one place to a polyline on
  the outline of the mesh: its discharge enters across the line as `dischargebnd`, a
  `.pli` with a `.bc` block per point that each hold the series of the place. D-Flow FM
  takes the value at the line as its whole discharge and shares it among the boundary
  cells by their conveyance (`setau.f90`). The line must follow the outline as a
  water-level line must (`boundary_off_edge`); an edge for a boundary that is not a
  discharge boundary of one place is `option_not_applicable`. Every other discharge
  place stays a point source.
- `DflowfmInputs.attribution` is merged before the attribution of the boundaries into
  `ATTRIBUTION.txt` and `WrittenModel.attribution` ([ADR-0012](0012-provider-attribution.md)).
- A `[Lateral]` block holds only keys that DIMRset_2027.01 reads: no `name`.
- Not done: `write_model` still builds every mesh itself; a mesh made elsewhere
  ([ADR-0017](0017-dflowfm-mesh-holes-and-zones.md), option E) needs rules for the domain, the meteo extent and `AngLat` that a
  mesh file does not carry, and no caller has asked for it since.

## Consequences

- A hole of two faces is water as before, now as its two faces. On DIMRset_2027.01 a
  closed basin with a hole over a triangle and a square ran; the same mesh with the
  merged face (`develop` `bb871e8`) stopped with "network is not orthogonal".
- A live test fills a closed toy bay from a river line across its south coast:
  D-Flow FM opened the 2 cells that `write_model` counted, 445,035 m3 entered in 6 h
  against 444,988 m3 of the river's discharge, and every station started at the
  initial level.
- The model's MDU still holds the three deprecated and four unknown keys that
  HYDROLIB-core 1.6.1 writes and does not let go; D-Flow FM warns of them.
