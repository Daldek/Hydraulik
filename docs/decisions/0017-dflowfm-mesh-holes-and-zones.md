# ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water

- Status: accepted (variant B of the Szczecin Lagoon trial and the merge of this change,
  approved by the author on 2026-12-11; amends the mesh of [ADR-0016](0016-dflowfm-model-files.md)); closed loops
  amended by [ADR-0018](0018-dflowfm-models-after-the-lagoon-trials.md) on 2026-12-11: their faces are put back, never merged into one
- Date: 2026-12-11
- Requirements: [ADR-0016](0016-dflowfm-model-files.md), DEV-6.5; Nogat plan `2026-12-09-koga` Decision 3

## Context

[ADR-0016](0016-dflowfm-model-files.md) meshes one polygon: MeshKernel's rectangular mesh of the cells wholly inside it,
refined by the wave Courant number of the bathymetry samples. The second Szczecin Lagoon
trial covers the Pomeranian Bay (750 m cells), the lagoons and the Greifswalder Bodden
(about 200 m) and the channels that join them (the Peenestrom, the Świna, the Piast
Canal, the Dziwna and the branches of the lower Oder, 50 to 100 m), around islands
(Usedom, Wolin, the islands of the Oder). The first trial could not say that to
`write_model`: it built its own mesh and replaced `build_mesh`. Three things were missing:

- holes: the land inside the outline;
- sizes by region: a 750 m cell is wider than every channel, so a channel that the base
  mesh misses cannot be refined later;
- an open boundary on a curved outline. A staircase of cells wholly inside the outline
  stays up to a cell away from it: the outline edges within half a 750 m cell of an 88 km
  arc add up to a third of its length, those within half a 100 m cell of a line rising
  0.3 m per metre to 48 % of it, under the half that `write_model` asks of a water-level
  line (`boundary_off_edge`).

## Options considered

| Option | Verdict |
|---|---|
| A. Base cells on the bounding box, refined by levels in zones of a given size, then cut to the faces whose centre lies in the domain and on no hole | Chosen |
| B. As A, cut to the faces wholly inside the domain (the rule of [ADR-0016](0016-dflowfm-model-files.md)) | Rejected: the staircase misses a curved open boundary (above), takes half a cell of water off the outline on average and needs a channel twice as wide to keep a row of faces |
| C. MeshKernel's triangular mesh of the polygon (`mesh2d_make_triangular_mesh_from_polygon`) | Rejected: one size, from the edges of the polygon; no grading from 750 m to 50 m |
| D. Casulli refinement per zone (`mesh2d_casulli_refinement_on_polygon`) | Rejected for now: one level per call and per polygon; nested zones need an order of calls |
| E. Take a mesh file made elsewhere | Deferred: it needs rules for the domain, the meteo extent and `AngLat` that a mesh file does not carry |

## Decision

Option A, in `hydraulik.engines.dflowfm.mesh.build_mesh` and
`hydraulik.engines.dflowfm.domain`:

- `DflowfmInputs.holes` are rings inside the outline; the outline and the holes must make
  a valid polygon (shapely), else `invalid_domain`.
- `DflowfmInputs.refinement_zones` are `RefinementZone(outline, size_m)`. A zone of size
  `s` halves the base cells `ceil(log2(cell_size_m / s))` times, so its faces are at most
  `s`; `s` lies between the base size halved ten times and the base size. MeshKernel
  refines by levels (`REFINEMENT_LEVELS`) on samples whose value is the levels of their
  zone: a lattice at the spacing of the zone's faces and the vertices of its outline at
  that spacing, so every larger face that overlaps the zone holds one. The search radius
  is the whole face, and a face is split while a sample in it asks for more levels, so
  the smaller size wins where zones overlap. Hanging nodes are connected by triangles,
  without smoothing, as for the wave-Courant refinement.
- The zones replace the wave-Courant refinement: zones with `courant_time_s` set are
  refused (`option_not_applicable`), as two criteria on one mesh would leave triangles
  split again.
- The base mesh lies on the bounding box of the outline, from its south-west corner (as
  before); the cells that touch the domain are refined, then the faces whose centre (the
  centroid) lies in the domain and on no hole stay. The mesh reaches up to half a face over
  the land, where the samples give the bed level.
- MeshKernel finds the faces again in the edges that are left and, like D-Flow FM, makes a
  face of every closed loop of up to six edges: a hole that leaves out one or two faces
  comes back as a face (`MeshSummary.closed_loops`). Parts that a passage narrower than
  the faces cuts off stay in the mesh and are counted (`MeshSummary.detached_faces`,
  MeshKernel's `mesh2d_remove_disconnected_regions` on a copy): removing them would hide a
  lagoon cut off by a coarse channel.
- `read_domain` and `read_refinement_zones` read the polygon and the zones from vector
  files with geopandas (the extra `model`), in the CRS of the model; a domain that does
  not join into one polygon is refused (`invalid_domain`).
- shapely joins the extra `dflowfm` (BSD-3-Clause; already in the lock through `model`):
  the cut and the zone samples are vectorised predicates on a prepared polygon.

## Consequences

- The mesh of a polygon whose outline crosses the cells changes: a cell that the outline
  crosses stays when its centre lies inside and goes when it lies outside. The toy bay,
  whose outline follows the cells, has the same mesh as before (330 faces).
- An open boundary on a slanted line opened 38 cells on DIMRset_2027.01, where
  `write_model` counted 40 outline edges within half a cell
  (`tests/integration/test_dflowfm_live.py`); D-Flow FM searches within
  `OpenBoundaryTolerance` = 3 cells.
- A face can lie partly on an island or on the coast; its bed level is that of the
  samples there, so the samples must reach beyond the outline (`bathymetry_gap`
  otherwise, as before).
- A channel stays connected when its zone makes it about 1.5 faces wide on a diagonal, one
  face along the axes; `detached_faces` tells when it did not.
- 130,000 faces in a 40,000-vertex outline with three holes and two zones (750 m, 187.5
  m and 46.875 m) take 7 s to build with 0.2 million bed samples, and 14 s and 2.3 GB
  of memory with 1.2 million: the triangulation of the samples, about 2 KB each, is the
  largest part (2026-12-11, four cores).
