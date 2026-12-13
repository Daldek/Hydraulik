# ADR-0021: Formulas and their reference corpus: the corpus first, specs for the settled formulas, the class tables and thresholds unreferenced until the author's values

- Status: accepted (the plan [2026-12-13-hydraulik-0.2.0](../plans/2026-12-13-hydraulik-0.2.0.md),
  approved by the author on 2026-12-13: option A2 with Szkarpawa's corpus helper, the
  answers to Q5 and Q6). Step C1 wrote it; step C2 amends [Corpus mechanics](#corpus-mechanics-c2)
  and step C3 amends [Specs](#specs-c3) (C3a on 2026-12-13; C3b follows).
- Date: 2026-12-13
- Requirements: CMP-1.1, CMP-1.2, CMP-2.1 to CMP-2.9, CMP-3.6, CMP-4.3, CMP-5.1, CMP-6.6,
  CMP-6.9, CMP-7.1, CMP-8.1, CMP-9.3 and ECO-107 of standard 1.9
  (<https://github.com/Daldek/Nogat/blob/std-1.9/standards/COMPUTATIONS.md>); [ADR-0005](0005-coupler.md),
  [ADR-0007](0007-land-cover-classes.md), [ADR-0008](0008-land-cover-options-of-model-build.md)

## Context

Hydraulik's registry entry has `computes: true`, so CMP §1 to §9 bind it, and CMP-9.3
binds every release; standard 1.9 grants a `research` project no deferral. On 2026-12-13
Hydraulik had none of it: every command declared `computation_version` 1 by hand, and
there was no `FormulaSpec`, no `docs/FORMULAS.md`, no copy of `nogat_formulas.py` or
`card-1`, no `formula_versions` and no reference corpus (`CLAUDE.md`, Deviations).

The plan chose option A2, which the author approved on 2026-12-13 („Wszystko wg
rekomendacji”): the corpus first (step C2); then specs, generated tests and
`formula_versions` for the own formulas whose sources are settled (C3); the land-class
tables and the provisional thresholds get specs with status `unreferenced` and the notice
`unreferenced_formula` until the author sets their values (C4). The corpus runs
Szkarpawa's `szkarpawa.testing.corpus` through an adapter of Hydraulik's catalog, and
Szkarpawa is a development dependency pinned by tag (Q6). The engine-bound runs of
`model couple` and one `model run` form a live corpus, run by hand before each release
until the live workflow builds SFINCS (Q5).

Hydrolog and Oceanolog follow CMP already: each formula module declares `SPECS` and
`TIER_B`, `_formulas.py` lists the computations delegated to libraries, and
`scripts/generate_formulas.py` writes `docs/FORMULAS.md` and the cards (Hydrolog
[ADR-0050](https://github.com/Daldek/Hydrolog/blob/develop/docs/decisions/0050-formulas-declared-by-specs.md)).
Oceanolog leaves its general statistics to Statystyk, another Nogat project, and says so
in `_formulas.py`. Hydraulik takes the same layout.

Step C1, recorded here, put every function of `src/hydraulik/` that returns a quantity
into one class (CMP-1.1, CMP-1.2), and checked each constant of an own Tier A formula
against open sources (CMP-2.4). C1 changed no code.

## Options considered

| Option | Verdict |
|---|---|
| A1. All of CMP for every Tier A formula before 0.2.0, the land-class tables included | Rejected: the class values wait for the author ([PROGRESS](../PROGRESS.md#open-questions)), and one of their sources was not available when the values were set (Kalyanapu et al. 2009, [ADR-0007](0007-land-cover-classes.md)) |
| A2. The corpus first, then specs for the settled formulas; the class tables and the provisional thresholds `unreferenced` with their notice until the author's values | Chosen |
| A3. The corpus and the inventory only, and a Nogat issue for a phase-in | Rejected: standard 1.9 grants `research` no deferral, and CMP-9.3 binds every release |
| A4. `computes: false` in the registry | Rejected: Hydraulik computes (the exchange law, the SCS retention, the balances) |
| Corpus by Szkarpawa's `testing.corpus` through an adapter of the catalog | Chosen: one canonical form and one comparison in the ecosystem (ECO-107) |
| Corpus by a runner of Hydraulik's own | Rejected: a second copy of the rules, which would drift |
| Moving Hydraulik onto Szkarpawa | Not now: it would rewrite the catalog and the CLI |

## Decision

1. **A2, in the order of the plan.** C2 builds the reference corpus; C3 writes the specs,
   `docs/FORMULAS.md`, the cards and `formula_versions`; C4 sets the class values and the
   thresholds after the author's answers.
2. **One class per computation.** Every function that returns a quantity is in the
   [inventory](#inventory) with its class; a private helper is covered by the formula that
   calls it (CMP-1.1). A function with parts in two classes is listed with each part, and
   C3 moves each part that gets a spec into a function of its own. Functions that only
   move data are not formulas; the [list of them](#not-formulas) names only those a reader
   could take for one.
3. **Constants.** A constant of an own Tier A formula enters a spec with the open
   confirmation the [constants table](#constants-of-the-own-tier-a-formulas-cmp-24) gives.
   A constant that no open source confirms is the author's value: it joins the list of C4,
   and the CMP-2.4 deviation names it until then. A formula keeps its spec in C3 when only
   such a value lacks a source (the 1 cm branch of the exchange law); a formula whose
   values are all the author's is a C4 item as a whole (the class tables, the per-cell
   values, the thresholds).
4. **`unreferenced` until C4.** The class tables, the per-cell values and the thresholds
   get specs with status `unreferenced`, and their results carry `unreferenced_formula`
   (CMP-5.1), which CMP-9.3 allows; CMP-2.4 and CMP-2.5 stay a deviation for them, and
   for the 1 cm branch, until C4.

### Inventory

Paths are under `src/hydraulik/`. „C3” means a `FormulaSpec`, a `TierBSpec` table or a
`Delegated` entry written in C3; „C4” means a spec with status `unreferenced` in C3 whose
values wait for the author.

| Class | Computation | Functions | In 0.2.0 |
|---|---|---|---|
| Own, Tier A | SCS retention: CN = 25400 / (S + 254) from S in mm; S = 1000 / CN − 10 in inches for `sfincs.scs`; a finite CN below 30 refused, the rest clipped to 1 to 100, a gap taken as 100; the initial abstraction λ = 0.2 written as `sfacinf` | `model/build.py`: `build_inputs` (part: a retention raster); `engines/sfincs/model.py`: `write_model` (part: `sfincs.scs`), `ModelInputs.validate` (the curve numbers), `ModelInputs.initial_abstraction` | spec (C3) |
| Own, Tier A | Exchange between a surface cell and a manhole: the free weir of Rubinato et al. (2017) reduced by Villemonte's factor when the head rises above the rim, capped by the orifice law of the level difference (of the surface depth while the head is below the rim), linear under 1 cm; the spill by the orifice law; perimeter 2√(πA) | `coupling/laws.py`: `exchange_discharge_m3s`, `orifice_discharge_m3s`, `Inlet.perimeter_m` | spec (C3); the 1 cm in C4 |
| Own, Tier A | Under-relaxation of the exchange, `w Q + (1 − w) Q_previous` | `coupling/laws.py`: `relax` | spec (C3) |
| Own, Tier A | The limit to the water a cell holds, `Q ≤ h A / (Δt_c + dtmax)` | `coupling/laws.py`: `limit_to_available_water` | spec (C3) |
| Own, Tier A | The coupling scheme ([ADR-0005](0005-coupler.md)): an explicit exchange each interval; the volume is the discharge used times the time SFINCS advanced; SWMM's flooding is handed back over the next interval (`swmm_flooding`) or spilled by the law (`coordinator`); the limit of a cell shared in proportion by its nodes; an inflow hydrograph taken at the middle of the interval; the outfall volume by the trapezoid rule | `coupling/coupler.py`: `couple` | spec (C3) |
| Own, Tier A (tables) | Manning n and the curve numbers of hydrologic soil groups A to D per land class; BDOT10k feature to class; the checks of a table (n 0.001 to 1, CN 30 to 100, not decreasing from A to D) | `_data/landcover/classes.csv`, `_data/landcover/mapping.csv`; `model/classes.py`: `load_classes`, `load_mapping` | spec `unreferenced` (C3); values in C4 |
| Own, Tier A | Values per cell: the area-weighted mean of the classes' n (with the roofs' n only where buildings are raised) and of their CN for the cell's soil group (the composite CN); classes painted on a grid of about 1 m, at most ten to a side of a cell; roads buffered by half their width, 5 m without one; cells half or more under roofs raised by `--building-raise-m`; the soil groups of the cells (Kartograf's codes 1 for A to 4 for D, 0 no data) and `--default-hsg` | `model/landcover.py`: `build_landcover` (with `_read`, `_roads`, `_paint_rows`, `_paint_tile`, `_shares`, `_tiles`), `subdivision`; `model/build.py`: `_raise_buildings`, `_soil_groups` | spec `unreferenced` (C3); values in C4 |
| Own, Tier A (thresholds) | Coupling diagnostics: more than 20 sign changes of a node's exchange (values under 1e-6 m3/s ignored); the head held for 10 s and a spike 0.05 m above it; a sustained spill of 1 m3 in a spell of at least 10 s (spill above 1e-9 m3/s). Flags: balance residual and gain 1 %; the rain of the map against the precipitation file 1 %; the last depth map 1 s off the end; SWMM's continuity error 5 %; unclassified land from 1 % of the domain | `coupling/diagnostics.py`: `sign_flips`, `window_statistics`, `held_maximum`, `is_numerical_spike`, `sustained_spill`; `coupling/balance.py`: `CoupledBalance.flagged`; `engines/sfincs/results.py`: `SurfaceBalance.flagged`; `operations/couple.py`: `_notices`; `operations/swmm.py`: `_notices`; parts: the flags of `surface_balance` and of `operations/couple.py`: `_document`, the notice of `build_landcover` | spec `unreferenced` (C3); values in C4 |
| Own, Tier B | Units: minutes to seconds, the mm/h of the heaviest step; `qext` in m3/s per cell or in m/s (divided by the cell area); CF time units and D-Flow FM's `Tunit` and `Tzone`; the node area 1.167 m2, SWMM's own SI default. (Mm per step to mm/h and mm to m are parts of `precip_breakpoints` and `surface_balance`, in their rows.) | `data/tables.py`: `RainTable.peak_intensity_mm_h`, `read_hydrograph`; `engines/sfincs/bmi.py`: `SfincsSurface.set_source_m3s`; `boundary/netcdf.py`: `_seconds`; `engines/dflowfm/layout.py`: `seconds_since`, `read_layout`; `coupling/laws.py`: `DEFAULT_NODE_AREA_M2` (the default of `Inlet.area_m2`) | `TierBSpec` (C3) |
| Own, Tier B | Precipitation: each step written from its start to 1 s before its end, a flat end to `tstop`; the depth SFINCS integrates (trapezoids); the length of a run; the rain table, regular from its first step | `engines/sfincs/model.py`: `precip_breakpoints`, `PrecipSeries.depth_mm`; `engines/sfincs/inp.py`: `precip_depth_mm`, `tstop_s`; `data/tables.py`: `rain_table_from_series`, `read_rain_table`, `RainTable.duration_min`, `RainTable.total_mm`; `data/rainfall.py`: `read_hyetograph_document` | `TierBSpec` (C3) |
| Own, Tier B | Hydrographs: linear between the records and zero outside, the volume by trapezoids, the discharge at the middle of a SWMM stride | `data/tables.py`: `Hydrograph.at`, `Hydrograph.volume_m3`; `engines/swmm/run.py`: `run_swmm` (part: the inflow) | `TierBSpec` (C3) |
| Own, Tier B | Time axis of the boundaries: the common span of the series, every instant of a quantity, gaps bridged linearly (counted); UTC seconds; minute 0 of a Hydrolog hydrograph; a daily value at 12:00 UTC; flags to gaps; times from `tref` (SFINCS) or `RefDate` (D-Flow FM, with Z0 as `A0`); the period of a model; the length of a `swmm run`; D-Flow FM's `DtUser` (the largest divisor up to 300 s of both output intervals) and `WaterLevIni` (the mean level of the boundaries at the start) | `boundary/forcing.py`: `common_span`, `time_axis`, `series_on`; `boundary/model.py`: `utc_seconds`, `utc_text`; `boundary/adapters.py`: `from_hydrograph`, `_series_times`, `_series_values`; `engines/sfincs/boundary.py`: `forcing_from_boundaries`; `engines/dflowfm/forcing.py`: `model_period`, `bc_time_unit`, `line_forcing`, `lateral_forcing`, `write_meteo`; `model/build.py`: `model_period`, `Period.tstop_s`; `operations/swmm.py`: `_prepare` (part: the duration); `engines/dflowfm/model.py`: `_user_step_s`, `_initial_level` | `TierBSpec` (C3) |
| Own, Tier B | Datum shifts: Oceanolog's `shift_m` added to every level (or to Z0), the epoch of the reference years | `boundary/model.py`: `shift_datum`; `boundary/adapters.py`: `shift_to_datum`, `_epoch` | `TierBSpec` (C3) |
| Own, Tier B | The grid and its cells: the corner on a multiple of `--dx-m`; the domain is the cells whose centre lies in the polygon; outlet and water-level cells are the edge cells a line touches (a water-level cell needs a regular neighbour); edges by four neighbours; the first elevation raster wins; minimum, mean and maximum over the domain; D-Flow FM's mesh conventions (a refinement level is a halving; a point within 1 mm of an edge is in the face; outline edges within half a cell of a line, which must follow the outline for half its length; `AngLat` at the centre of the bounding box) | `terrain/grid.py`: `grid_for_extent`, `edge_cells`; `engines/sfincs/model.py`: `RegularGrid.cell_of`, `RegularGrid.centre_of`, `next_to`; `model/build.py`: `plan_grid`, `_elevation`, `_statistics`, `_water_level_edge`, `build_inputs` (part: the domain and the outlet); `engines/dflowfm/domain.py`: `RefinementZone.levels`; `engines/dflowfm/mesh.py`: `MeshGeometry.contains`, `MeshGeometry.outline_along`; `engines/dflowfm/model.py`: `_check_places`, `_is_polygon`, `_latitude` | `TierBSpec` (C3) |
| Own, Tier B | PMAXTP: the quantile of a duration and a probability, the curve of one probability, the keys of the table (`t15`, `p50`; a whole probability is an integer) | `data/rainfall.py`: `pmaxtp_depth`, `pmaxtp_curve`, `_quantiles` | `TierBSpec` (C3) |
| Own, Tier B | Balances and depth statistics: the terms and residuals of a coupled run (percent of the water that entered); rain − infiltration − stored (percent of the rain), the rain of the precipitation file (mm to m); the sums over the nodes of a coupled run; maxima and their place, flooded areas at depths (0.1 and 0.3 m by default); station series (depth = max(zs − zb, 0)); stored water, outfall flow, rims, inverts and conduit lengths (the distance of the nodes); a node that flooded at all; the volume SWMM floods out of nodes without a cell; per-node peaks and the mean and largest overshoot; the summaries of a boundary | `coupling/balance.py`: `coupled_balance`; `coupling/coupler.py`: `CouplerResult.intervals`, `CouplerResult.overshoot_s`, `CouplerResult.exchanged_m3`, `CouplerResult.pending_m3`, `CouplerResult.flooded_m3`, `CouplerResult.network_inflow_m3`; `engines/sfincs/results.py`: `surface_balance` (part: the volumes), `depth_statistics`, `MapRun.cell_area_m2`, `Station.max_depth_m`, `Station.time_of_max_s`, `read_stations`; `engines/sfincs/bmi.py`: `SfincsSurface.stored_volume_m3`, `SfincsSurface.area_m2`; `coupling/worker.py`: `summarise`, `_node_summary`; `operations/couple.py`: `_document` (part: the booking); `engines/swmm/run.py`: `SwmmStepper.outfall_flow_m3s`, `SwmmStepper.stored_volume_m3`, `SwmmStepper.rim_m`, `SwmmStepper._node_stats`, `SwmmNodeStats.flooded`; `engines/swmm/inp.py`: `InpJunction.rim_m`; `engines/swmm/network.py`: `Junction.invert_m`, `read_network_table`; `engines/dflowfm/results.py`: `StationSeries.max_water_level_m`, `DflowfmResults.start_s`, `DflowfmResults.end_s`; `boundary/netcdf.py`: `describe_boundary` | `TierBSpec` (C3) |
| Own, Tier B | Conventions of the data read: SFINCS's masks under `huthresh` and gaps as NaN, the last `timemax` frame of `hmax`, `vmax`, `cumprcp` and `cuminf`, `average_dt` of v2.4.1 (the sum, so the log's mean is taken); D-Flow FM's maxima over the frames (NaN-aware) and the speed from `mesh2d_ucx` and `mesh2d_ucy` without `mesh2d_ucmag`; the last continuity error of a SWMM report | `engines/sfincs/results.py`: `read_map` (with `_filled`, `_scalar`, `_average_dt`); `engines/dflowfm/results.py`: `read_results` (with `_read_map`, `_read_his`, `_times`, `_frame`); `engines/swmm/report.py`: `routing_continuity_error_percent` | `TierBSpec` (C3) |
| Own, Tier B | Both coefficients of an inlet multiplied by one factor (no caller in `src/`, tests only) | `coupling/laws.py`: `Inlet.scaled` | `TierBSpec` (C3) |
| Another Nogat project's formula | The design hyetographs: block, triangular, Beta and Euler II of Hydrolog (`block_hyetograph`, `triangular_hyetograph`, `beta_hyetograph`, `euler_ii_hyetograph` of its `docs/FORMULAS.md`), called as a library or read from `hydrolog precip hyetograph --json` | `data/rainfall.py`: `generate_hyetograph` | Hydrolog's versions passed on (C3) |
| Another Nogat project's formula | The hydrologic soil groups of the soil raster: Kartograf's `soil hsg` (SoilGrids, `--depth 0-5cm`), which `terrain download` runs; Kartograf has `computes: true` and no specs yet | `data/kartograf.py`: `KartografCli.run`; `operations/terrain.py`: `download_terrain` | its versions passed on once Kartograf reports them (C3) |
| Delegated library (CMP-1.2) | GDAL through rasterio: resampling (the mean of finer source cells, bilinear otherwise, the nearest cell for codes: Hydraulik's choice of method), rasterising (cell centres for a domain, every touched cell for a line; the classes in `build_landcover`), the bounds of a reprojected raster | `terrain/grid.py`: `resample_raster`, `resample_codes`, `polygon_mask`, `raster_extent`, `write_grid_raster` | `Delegated` (C3) |
| Delegated library (CMP-1.2) | pyproj: CRS transforms and checks (also inside `_latitude`) | `engines/sfincs/boundary.py`: `_model_xy`; `model/build.py`: `_bbox_shape`; `engines/dflowfm/domain.py`: `projected_crs`; `terrain/grid.py`: `model_epsg` | `Delegated` (C3) |
| Delegated library (CMP-1.2) | Shapely and GeoPandas: geometry (buffers, intersections, validity, point in polygon; also inside `build_landcover` and `build_mesh`) | `terrain/grid.py`: `read_layer`, `read_geometry`; `engines/dflowfm/domain.py`: `read_domain`, `read_refinement_zones` | `Delegated` (C3) |
| Delegated library (CMP-1.2) | MeshKernel: the base mesh, refinement by levels on a lattice of samples or by the wave Courant criterion, the bed level by triangulation and the closest sample, the orthogonality of the links, connected parts; with Hydraulik's rules (the faces whose centre lies in the domain stay, the faces a closed loop encloses come back) | `engines/dflowfm/mesh.py`: `build_mesh` (with `_zone_samples`, `_interpolate`, `_max_cos_phi`, `_largest_part`, `_keep_faces`, `_loop_faces`, `_face_polygons`, `_domain_polygon`) | `Delegated` (C3) |
| Delegated library (CMP-1.2) | HYDROLIB-core: the D-Flow FM model files; netCDF4: NetCDF files | the files of `engines/dflowfm/model.py`: `write_model` and of `engines/dflowfm/forcing.py`; NetCDF in `boundary/netcdf.py`, `engines/sfincs/results.py`, `engines/dflowfm/results.py` | `Delegated` (C3) |
| Delegated engine (CMP-1.2) | SFINCS (the recipe's v2.4.1): 2D flow; the SCS infiltration with `sfacinf` 0.2 (the λ convention, CMP-2.3); the level of `msk = 2` cells from the two nearest boundary points; the tide (`astro.f90`); discharge points; the map, `cumprcp` and `cuminf` | `engines/sfincs/run.py`: `run_sfincs`; `engines/sfincs/bmi.py`: `SfincsBmi`, and what `SfincsSurface` reads (`time_s`, `end_s`, `max_step_s`, `bed_m`, `level_m`, `locate`, `advance_to`) ([ADR-0003](0003-engines-are-found-not-bundled.md), [ADR-0019](0019-sfincs-only-own-build.md)) | `Delegated`, live smoke case (C3) |
| Delegated engine (CMP-1.2) | SWMM 5.2 of the pyswmm wheel (pyswmm and swmm-toolkit are its binding): routing (dynamic wave, `EXTRAN` or `SLOT`), flooding, its continuity error | `engines/swmm/run.py`: `SwmmStepper` (`time_s`, `head_m`, `flooding_volume_m3`, `finish` with `_link_stats`), `run_swmm` (part: the run) | `Delegated`, smoke case (C3) |
| Delegated engine (CMP-1.2) | D-Flow FM DIMRset_2027.01: 2D flow, with the orthogonality limit cos φ ≤ 0.5 checked before a run | `engines/dflowfm/run.py`: `run_model`; `engines/dflowfm/mesh.py`: `MAX_COS_PHI` ([ADR-0015](0015-dflowfm-engine-and-recipe.md)) | `Delegated`, live smoke case (C3) |

Results of other tools that Hydraulik reads as files are their producers' formulas, not
Hydraulik's: Hydrolog's node hydrographs (`from_hydrograph`, `read_hydrograph`), the
hyetograph of `hydrolog precip hyetograph --json` (`read_hyetograph_document`), Oceanolog's
harmonics and datum shift (`from_harmonics`, `shift_to_datum`). Obserwator's PMAXTP
quantiles (`fetch_pmaxtp`, `read_pmaxtp_document`) and series (`from_series`) are IMGW-PIB
data. What such a file says of its producer's versions is passed on where the format has a
place for it (C3).

Functions with parts in two classes: `build_inputs` (the SCS conversion; the domain and
the outlet), `write_model` of SFINCS (the SCS conversion; the file layout, no formula),
`surface_balance` and `_document` of `model couple` (the volumes; the flags),
`build_landcover` (the per-cell values; the notice), `run_swmm` (the inflow; the run) and
`_prepare` of `swmm run` (the duration; the options). C3 moves each part that gets a spec
into a function of its own, so that the function of a spec is one formula (CMP-1.1,
CMP-2.1).

Changes to the plan's table:

- **SCS retention.** `ModelInputs.validate` refuses a finite curve number below 30 before
  `write_model` clips, so the clip to 1 to 100 never acts on a finite value; only the gap
  taken as 100 acts. `model/classes.py` refuses a class value outside 30 to 100 as well.
  The initial abstraction λ = 0.2 is Hydraulik's to write (`sfacinf`) and a convention of
  the spec (CMP-2.3).
- **Exchange law.** The published parts are the free weir and the orifice of
  Rubinato et al. (2017). Two parts are Hydraulik's own, from the feasibility test
  (README 3.6), and are assumptions of the spec:
  - the orifice coefficient of the spill, 0.167, also caps the flow from the surface into
    the node; Rubinato et al. give that equation no coefficient;
  - Villemonte's factor replaces their submerged weir (coefficient 0.056).

  The 1 cm of the linear branch has no source and joins C4.
- **Coupling scheme.** `coupler.couple` is a numerical scheme, so it is Tier A (CMP-1.1);
  the plan's table did not list it. The share of a cell's limit between its nodes is part
  of it.
- **Per-cell values.** „Roofs and roads at 98” are entries of the class table (`building`,
  `road_paved`), not code of `model/landcover.py`. The per-cell code is the area
  weighting, the roof mask, the share 0.5, the road width 5 m and the painting grid.
- **Thresholds.** Added: the rain and time checks of `surface_balance` (1 %, 1 s), the noise
  floor of `sign_flips` (1e-6 m3/s), the floor and the minimum spell of `sustained_spill`
  (1e-9 m3/s, 10 s), and the unclassified-land notice (1 %).
- **Units.** No literal 25.4 is in the code: 25400 and 254 are 1000 and 10 times 25.4 inside
  the SCS formula, so mm per inch moves to the units table with that formula (CMP-4.3; the
  reference module has `in`). The node area 1.167 m2 is SWMM's own SI default, not a
  conversion the code makes (the reference module's units table has no ft2 either).
- **Maxima over frames.** Only D-Flow FM's reader takes them; SFINCS's `read_map` takes the
  last `timemax` frame ([PROGRESS](../PROGRESS.md) Next 9.3). The spec states what the code
  does until Next 9.3 is fixed, and that fix is then a corpus event.
- **Tier B, added.** The cell rules of the grid, the D-Flow FM conventions (`DtUser`,
  `WaterLevIni`, `AngLat`, the refinement levels, the mesh checks), the conventions of the
  data read, `describe_boundary`, and `Inlet.scaled`; `window_statistics` (also used by
  the tests only) stays with the diagnostics.
- **Sums (CMP-3.6).** The coupler adds its volumes interval by interval, and
  `CouplerResult`, `precip_depth_mm`, `Hydrograph.volume_m3` and `RainTable.total_mm` use
  `sum`; C3 moves them to `math.fsum` or a pairwise sum.
- **Another project's formula.** Added: Kartograf's soil groups, and the note on the
  results of other tools that Hydraulik reads as files.
- **Delegated.** The resampling method is Hydraulik's choice within a delegated
  computation, and so are the faces MeshKernel's mesh keeps; their `Delegated` entries
  name them.

### Not formulas

Listed only where a reader could take them for formulas:

- `engines/tide.py`: `delft3d_name`, `delft3d_names`: Delft3D's names and aliases of the
  tidal constituents, no quantity.
- The engines' file formats: `engines/sfincs/model.py`: `active_order`, `_per_cell`,
  `ModelInputs.mask`, `render_inp`, `planned_files`; `engines/sfincs/layout.py`:
  `ModelLayout.read`, `ModelLayout.cell_of`, `ModelLayout.active_cells` (the index file,
  checked against the library by `SfincsSurface.locate`); `engines/sfincs/boundary.py`:
  `render_points`, `render_series`, `render_bca`; `engines/swmm/network.py`: `write_inp`;
  `engines/swmm/inp.py`: `patch_options`, `patch_junction_surcharge`.
- Readers and parsers that return what a file holds: `boundary/netcdf.py`:
  `read_boundary_file` (with `_read_series`, `_read_harmonics`); `boundary/adapters.py`:
  `_constituents`, `_number`; `data/tables.py`: `read_station_table`, `_read_columns`;
  `data/rainfall.py`: `_pmaxtp_from`; `engines/swmm/inp.py`: `junctions`, `coordinates`;
  `engines/swmm/network.py`: `Network.exchange_nodes`; `engines/dflowfm/layout.py`:
  `_mdu_values`, `_number`; `engines/dflowfm/forcing.py`: `_polyline`;
  `engines/dflowfm/results.py`: `_coordinate`; `engines/dflowfm/run.py`: `_last_time_s`
  (the time a run reached, from its diagnostics); `engines/sfincs/results.py`:
  `_scalar_attribute`; `model/build.py`: `_first_gap` (the place of a gap, for the error).
- `testing.py`: `boundary_set`, `write_boundary`: toy series for other projects' tests (an
  M2 sine of period 12.4206012 h, a flood wave); fixtures, not results.
- The rounding of `total_mm` (6 decimals) and `peak_intensity_mm_h` (4) in the document of
  `rainfall build` (`operations/rainfall.py`): output formatting.
- `data/kartograf.py`, `engines/detect.py`, `catalog/validate.py` (the option ranges of
  the catalog), `settings.py`: `_tree_size` (the bytes under the models root that
  `config show` reports) and the `operations/` functions not named in the inventory: calls,
  versions, checks of options, the store and orchestration. The protocols `Surface`, `Network` and
  `Inflow` of `coupling/coupler.py` declare methods without a body.
- **Defaults of options.** They are inputs, not constants of a formula, and from C2 on the
  corpus guards them (CMP-2.9): `model build` `recession_min` 60 min, Manning n 0.04, the
  start 2000-01-01 UTC, the writer's `huthresh` 0.05 m, `dtmax` 60 s and `alpha` 0.5;
  `rainfall build` `timestep_min` 5 (Hydrolog's default); `results read --thresholds-m`
  0.1 and 0.3; `swmm run` `recession_min` 10, `routing_step_s` 0.5, `EXTRAN`; the network
  table's roughness 0.013, entry loss 0.5 and exit loss 1.0; `model couple`
  `exchange_interval_s` 1, `relaxation` 1 or 0.1, `rim_tolerance_m` 0.1 and
  `routing_step_s` 0.5 (its node area and coefficients are the law's, in the constants
  table); D-Flow FM's maximum time step of at most 30 s and `DtUser` of at most 300 s.
  Several are open questions of [PROGRESS](../PROGRESS.md#open-questions); `--building-raise-m` (0)
  is a C4 item.

### Constants of the own Tier A formulas (CMP-2.4)

A verdict for each constant, exponent and table entry; the sources are listed under
[Sources](#sources). „Confirmed” means an open primary source, or two independent open
secondary sources, read on 2026-12-13.

| Formula | Constant | Where | Verdict | Sources |
|---|---|---|---|---|
| SCS retention | 25400 | `build_inputs` | Confirmed: 1000 × 25.4; NEH 630-10 eq. 10-13 (p. 10-4) prints CN = 1000 / (10 + S / 25.4) for S in mm, the same expression; 25.4 mm per inch is exact | [NEH-10], [NIST-811] |
| SCS retention | 254 | `build_inputs` | Confirmed: 10 × 25.4, the same equation | [NEH-10], [NIST-811] |
| SCS retention | 1000 | `write_model` | Confirmed: NEH 630-10 eq. 10-12 (p. 10-4), CN = 1000 / (10 + S) with S in inches; TR-55 eq. 2-4 (p. 2-1), S = 1000 / CN − 10 | [NEH-10], [TR-55] |
| SCS retention | 10 | `write_model` | Confirmed: the same equations | [NEH-10], [TR-55] |
| SCS retention | S in inches in `sfincs.scs` | `write_model` | Confirmed, a convention of the engine: SFINCS v2.4.1 `docs/input.rst`, „scsfile: maximum soil moisture storage capacity in inches” | [SFINCS-DOC] |
| SCS retention | 100, the upper bound; a gap taken as 100 | `write_model` | The bound is confirmed: CN 100 is S = 0 (NEH 630-10 table 10-1, p. 10-6, from CN 100, S = 0, to CN 0, S infinite). Taking a gap as 100, so no infiltration, is Hydraulik's convention of gaps (CMP-2.3), stated by the spec and reported by the warning `cn_gaps` | [NEH-10] |
| SCS retention | 1, the lower clip | `write_model` | Not confirmed by an open source. It never acts, since `ModelInputs.validate` refuses a finite CN below 30 first; C3 replaces it with the spec's physical range, CN in (0, 100] (NEH 630-10 table 10-1) | – |
| SCS retention | 30, the least CN accepted | `ModelInputs.validate`, `model/classes.py` | Confirmed as TR-55's floor, not as a refusal: TR-55 table 2-2c, footnote 4 (p. 2-7), „Actual curve number is less than 30; use CN = 30 for runoff computations”. TR-55 (p. 2-11) limits the method to a weighted CN of 40 or more („use another procedure”). C3 sets the applicability bound 40 (a notice, CMP-3.3) and chooses between TR-55's floor and a refusal | [TR-55] |
| SCS retention | λ = 0.2 (`sfacinf`) | `ModelInputs.initial_abstraction`, `render_inp` | Confirmed: NEH 630-10 eq. 10-10 (p. 10-3), Ia = 0.2 S; TR-55 eq. 2-2 (p. 2-1); SFINCS's default (`docs/parameters.rst` of v2.4.1). NEH (p. 10-4): another λ needs another set of curve numbers | [NEH-10], [TR-55], [SFINCS-DOC] |
| Exchange law | 2/3, √(2g), exponent 3/2 of the free weir | `exchange_discharge_m3s` | Confirmed: Rubinato et al. eq. (1) (p. 422), Q = 2/3 C π D (2g)^(1/2) h^(3/2) | [RUB17] |
| Exchange law | C_w = 0.54 | `RUBINATO_WEIR_COEFFICIENT` | Confirmed: Rubinato et al. table 3 (p. 429), eq. (1), scenario S1: 0.540 (0.493 to 0.587 within the experimental error); Itzï's default `free_weir_coeff` is 0.54 | [RUB17], [ITZI] |
| Exchange law | perimeter P = 2√(πA) | `Inlet.perimeter_m` | Confirmed: the length of the weir is the perimeter π D of the circular manhole (Rubinato et al. eq. (1), p. 422); 2√(πA) is π D for a circle of area A, exactly | [RUB17] |
| Exchange law | orifice law C_o A √(2g Δh) | `orifice_discharge_m3s` | Confirmed: Rubinato et al. eq. (3) (p. 422) and eq. (4) (p. 423) | [RUB17] |
| Exchange law | C_o = 0.167 | `RUBINATO_ORIFICE_COEFFICIENT` | Confirmed for the spill: Rubinato et al. table 3 (p. 429), eq. (4), scenario S3: 0.167 (0.160 to 0.174); Itzï's default `orifice_coeff` is 0.167. Its use for the cap of the flow into the node (their eq. (3), which table 3 does not calibrate) is Hydraulik's assumption | [RUB17], [ITZI] |
| Exchange law | Villemonte's factor [1 − (h2/h1)^n]^0.385: the exponent 0.385 | `exchange_discharge_m3s` | Confirmed by two independent secondary sources: Rossman (2017) eq. 6-26 (p. 120; also eq. 6-13, p. 112) and Cassiopée's „Villemonte 1947”. The primary source (Villemonte 1947) could not be reached: the open scan of the USDA Forest Service answered HTTP 403. Applying the factor to a manhole, instead of the submerged weir of Rubinato et al. (eq. (2), 0.056), is Hydraulik's assumption | [SWMM-REF2], [CASSIOPEE], [VIL47] |
| Exchange law | Villemonte's n = 1.5 | `exchange_discharge_m3s` | Confirmed: the exponent of the free weir; Rossman (2017, p. 120) gives 3/2 for transverse rectangular weirs, Cassiopée 1.5 for a rectangular weir | [SWMM-REF2], [CASSIOPEE] |
| Exchange law | g = 9.81 m/s2 | `GRAVITY_M_S2` | Confirmed as a rounding: the conventional standard gravity is 9.806 65 m/s2, exact; 9.81 is 0.034 % above it and raises every discharge by 0.017 %. Rubinato et al. print no value. C3 takes 9.806 65 with its source or keeps 9.81 as a stated rounding (CMP-2.1); the former changes the results of `model couple` | [CODATA], [NIST-811] |
| Exchange law | A = 1.167 m2 | `DEFAULT_NODE_AREA_M2` (the default of `--node-area-m2`, SWMM's `MIN_SURFAREA`) | Confirmed: the SWMM 5.2 user's manual (p. 151, p. 334) gives the default 12.566 ft2 (1.167 m2), the area of a 4 ft manhole (Rossman 2017, p. 50: 12.56 sq ft). 4π ft2 is 1.16745 m2, so 1.167 is SWMM's own rounding (−0.039 %) | [SWMM-UM52], [SWMM-REF2], [NIST-811] |
| Exchange law | 0.01 m, the linear branch | `ORIFICE_LINEAR_BELOW_M` | Not confirmed by an open source: Hydraulik's own regularisation from the feasibility test (README 3.6), which keeps the slope of the orifice law bounded at Δh = 0 (the trap of √ at a bound, CMP-6.6); at Δh = 5 mm it gives 71 % of the √ law. The author's value: C4 | – |
| Relaxation | w and 1 − w | `relax` | No constant: w is the option `--relaxation`. Its defaults, 1 (`swmm_flooding`) and 0.1 (`coordinator`, README 3.9, [ADR-0005](0005-coupler.md)), are defaults of an option | – |
| Limit to the water a cell holds | the window Δt_c + dtmax | `limit_to_available_water`, `couple` | No constant: Hydraulik's construction (SFINCS clips the level at the bed and creates water, extraction note 7), an assumption of the spec | – |
| Coupling scheme | 0.5: the inflow at the middle of an interval, the trapezoid of the outfall flow | `couple` | Exact rules of quadrature (midpoint, trapezoid); no source needed | – |
| Coupling scheme | 1e-9 s, 1e-6 s | `couple` | Numerical tolerances (the end of the loop, SWMM's time against the interval), not constants of the formula | – |
| Class tables | every Manning n and curve number of `classes.csv`, every row of `mapping.csv` | `_data/landcover/` | Not checked in C1: the author sets the values, and C4 transcribes each table twice from its source and compares (CMP-2.5); the curve numbers are compared with Hydrolog's TR-55 table (CMP-6.3) | – |
| Per-cell values | the area-weighted CN | `build_landcover` | For a class of 98 among pervious classes it is the composite CN of TR-55 figure 2-3 (p. 2-10, connected impervious area); C4 | [TR-55] |
| Per-cell values | the area-weighted Manning n; the share 0.5 under roofs; 5 m road width; a painting cell of about 1 m, at most ten to a side | `build_landcover`, `subdivision`, `BUILDING_SHARE`, `DEFAULT_ROAD_WIDTH_M` | Not confirmed by an open source: own choices ([ADR-0007](0007-land-cover-classes.md), [ADR-0008](0008-land-cover-options-of-model-build.md)); C4 | – |
| Thresholds | 20 sign changes, 1e-6 m3/s, 10 s, 0.05 m, 1 m3, 1e-9 m3/s, 1 %, 1 s, 5 %, 1 % unclassified | the thresholds row of the inventory | Not confirmed by an open source: provisional (README 7.1 of the feasibility test, [ADR-0005](0005-coupler.md)); C4 | – |

### What C3 specifies

- **Tier A specs (`FormulaSpec`)**, each with its equation, constants, ranges, conventions,
  assumptions and numerical traps: the SCS retention; the exchange law with its spill
  (the 1 cm declared as provisional); the relaxation; the limit to the available water;
  the coupling scheme.
- **Tier B tables (`TierBSpec`)** of the modules in the inventory's Tier B rows: units and
  `qext`, precipitation, hydrographs, the time axis of the boundaries, datum shifts, the
  grid and its cells, PMAXTP, balances and depth statistics (sums by `math.fsum` or a
  pairwise sum, CMP-3.6), and the conventions of the data read.
- **Specs with status `unreferenced`** and the notice `unreferenced_formula`: the class
  tables, the per-cell values, the thresholds.
- **`Delegated` entries** with their version range and one smoke case: SFINCS, SWMM 5.2,
  D-Flow FM (their smoke cases are live tests), GDAL through rasterio, pyproj, Shapely
  and GeoPandas, MeshKernel, HYDROLIB-core, netCDF4.
- **Versions of other projects**: Hydrolog's hyetographs; Kartograf's soil groups once
  Kartograf reports versions.
- **What the corpus will show**: the spec's ranges in place of the refusal under 30 and
  the clip of the curve number; notices `outside_applicability` where a source states a
  range (TR-55's weighted CN of 40; Rubinato et al. tested the free weir up to a depth of
  0.062 D, p. 426); 9.806 65 in place of 9.81 if C3 takes it; the sums of CMP-3.6. Each
  changes results and raises the `computation_version` of the commands the corpus names.

### What waits for C4

- The Manning n and the curve numbers of the class tables, and the mapping (CMP-2.5).
- The per-cell rules: the area weighting of n and of the curve number (for the latter
  TR-55's composite), the share 0.5 under roofs, the road width 5 m, the painting grid,
  and the default of `--building-raise-m`.
- The thresholds: 20 sign changes, 1e-6 m3/s, the hold of 10 s, the spike of 0.05 m, the
  sustained spill of 1 m3 and its floor of 1e-9 m3/s, the balance 1 %, the rain check 1 %,
  the time check 1 s, SWMM's continuity error 5 %, unclassified land 1 %.
- The 1 cm of the linear branch of the orifice law (added by C1).

## Corpus mechanics (C2)

What C2 built (2026-12-13):

- The adapter is `tests/reference_tool.py` (`TOOL`): it runs a command as
  `hydraulik <command> --json` does (the dispatcher and the envelope) and returns the
  envelope, or the error document the command line writes; every exception becomes that
  error document, so Szkarpawa never meets an exception of Hydraulik. Szkarpawa v0.4.0
  (REL-5.1) is pinned by tag in the `dev` group.
- The canonical form drops `attribution` and `terms_notice` at any depth of `result`
  (so `sources[].attribution` of `terrain download` too) and the `ATTRIBUTION.txt` entry
  of every file list and plan target. CSV tables, GeoTIFFs and the NetCDF files of
  `hydraulik-boundary/1` are identified by `content_sha256`, the digest of their content
  without the lines, in place of `sha256` and `size_bytes`. Every case runs with no
  `HYDRAULIK_*` or `NOGAT_*` variable and an empty settings file, the fake programs of the
  tests as SFINCS and Kartograf (written `$FAKES`), the recorded PMAXTP answer, a fixed
  clock and version, in a copy of its inputs written `$CASE`.
- Four additions beyond the plan, accepted by the coordinator, without which the corpus
  would be neither repeatable nor independent of the machine:
  - the texts of a plan (`hydraulik-plan/1`) meant for a person, its `steps` and each
    blocker's `message` and `hint`, are dropped and the blocker's `reason` stays: a hint
    names the directory of the installed package, and a reworded text is no change of a
    computation (Szkarpawa leaves the notices' texts out for the same reason);
  - `elapsed_s`, the wall time of `model run` and `model couple`, is dropped: it measures
    the machine;
  - a SWMM report (`.rpt`) is identified by the digest of its text without the three lines
    of SWMM's own clock, which no fixed clock of Python reaches (two recordings differed
    there only);
  - a case may set conditions of its own under the option key `$conditions` (environment
    variables of the fake engines, an unset variable, packages Hydraulik then finds
    missing), so the refusals and the engine branches have cases; the key is taken out
    before the command runs.
- 94 cases in `tests/reference/` (about 0.95 MB): `terrain download` 7, `rainfall build`
  15, `boundary build` 14, `boundary read` 6, `model build` 17, `model run` 7,
  `model couple` 6, `results read` 5, `results export` 8, `swmm run` 9. They reach each
  command's sources and shapes, its plan (`--check`) and its refusals.
- Excluded: Szkarpawa's default list (`commands list`, `commands schema`,
  `commands guide`, `config show`), which describes the catalog and the settings, and
  `engines check`, which reports what the machine has and computes nothing. The check
  runs on Linux only (ECO-097).
- The live corpus `tests/reference_live/` (`tests/integration/test_reference_corpus_live.py`,
  marker `live`, skipped without `HYDRAULIK_SFINCS_EXE`) holds 6 cases on the recipe's
  SFINCS v2.4.1: five coupled runs of `model couple` (the bowl whose manhole floods and the
  hydrograph that fills the pipe, each in both modes, and an own SWMM input) and one
  `model run` of the bowl. SFINCS runs on one thread with `qext` in m/s; the build
  directory is written `$SFINCS`, and `runtime_s` and the digests of the files the
  engines write are dropped; the engine's banner (version and build revision) stays in
  each result. It runs by hand before each release (Q5).
- Recording raised no command: every `computation_version` stays 1, recorded on develop
  with S2 and S3.
- The rule is in `CLAUDE.md`: a change of a canonical result raises the command's
  `computation_version` and records it again in the same commit; a dependency update
  whose differences all stay within a relative 1e-12 records again without a raise, in a
  commit that names the dependency.

Decided by the plan (step C2):

- `tests/contract/test_reference_corpus.py` runs `szkarpawa.testing.corpus` through an
  adapter of the catalog (`commands()`, `get_command()`, `run_command()`); Szkarpawa is a
  development dependency pinned by the tag that Hydrolog's pin requires. Recording is
  `uv run python -m tests.contract.test_reference_corpus [<command> …]`.
- The canonical form leaves out the lines of DEV §20 (CMP-2.9): the adapter drops
  `attribution` and `terms_notice` from `result` and the `ATTRIBUTION.txt` entry of
  `files[]`, and replaces the `sha256` and `size_bytes` of a file that holds the lines with
  a digest of its content without them; `date_created` of boundary files runs on a fixed
  clock, the working directory is written `$CASE`, and the check runs on Linux (ECO-097).
- `commands list`, `commands schema`, `commands guide`, `config show` and `engines check`
  are excluded, each with its reason; the coupled runs of `model couple` and one
  `model run` on the recipe's SFINCS v2.4.1 form the live corpus `tests/reference_live/`.
- From C2 on, every change of a canonical result raises the command's
  `computation_version` and records the command again in the same commit; only a
  dependency update whose differences all stay within a relative 1e-12 records again
  without a raise, in a commit that names the dependency.

## Specs (C3)

> C3a (2026-12-13) amended this section with what it wrote; C3b amends it with the
> Tier B tables, the `unreferenced` specs, the `Delegated` entries, the profiles and the
> mutation scores.

Decided by the plan (step C3): `nogat_formulas.py` and `card-1.schema.json` of std-1.9
are copied byte for byte (CMP-8.1); `src/hydraulik/_formulas.py` registers the specs, the
`TierBSpec` tables and the `Delegated` entries; `scripts/generate_formulas.py` writes
`docs/FORMULAS.md` and `formulas/<id>.toml`, and `tests/contract/test_formulas.py` checks
them fresh, the docstrings and the tolerances; the constants move into the specs and the
units table, and the modules lose their equations and their own checks (CMP-2.7,
CMP-3.5); every envelope, and the tags of the GeoTIFFs Hydraulik writes (Q7), carry
`formula_versions`; Hypothesis and mutmut join the development dependencies.

### What C3a wrote

- **Copies (CMP-8.1).** `src/hydraulik/nogat_formulas.py` (std-1.9
  `standards/reference/nogat_formulas.py`) and `schemas/nogat/card-1.schema.json` (std-1.9
  `schemas/formula/card-1.schema.json`), byte for byte from Nogat `99dbb61`. The reference
  module imports NumPy, so only `_formulas.py` and the formula modules import it; the
  catalog, the options of the commands and `import hydraulik` do not.
- **`hydraulik._formulas`, the registry and the glue.** `FORMULA_MODULES` names the
  modules that declare formulas (`model.scs`, `coupling.laws`, `coupling.scheme`), each
  with its `SPECS` and `TIER_B`; `specs()` and `tier_b()` collect them, and `DELEGATED`
  stays empty until C3b. `ERRORS` (`FormulaErrors`, the reference module's `Errors`) turns
  a refusal of `validate` into `InvalidInputError`: code `validation_error`,
  `details.reason` of the standard (`outside_physical_range`, CMP-3.1;
  `precondition_failed`, CMP-3.2; `invalid_type`, `invalid_shape` or `invalid_choice`,
  CMP-4.2), `details.variable` or `details.constraint` and `details.formula`; a result
  that `check_outputs` refuses is `CalculationError` (`calculation_error`, CMP-3.4).
  `checked_inputs` returns the values and the standard's notices as notices of the
  envelope (`notice_of`: `level`, `code`, `message` and the standard's `details`: the
  formula, the variable or constraint, its unit, range, source, value and, for an
  array, the count and the index of the first); `checked_outputs` checks the outputs and
  records the spec's `formula_version`. A formula returns its notices with its result,
  and the caller passes them on to the command's document.
- **`hydraulik._formula_versions`**, a leaf without NumPy, as Szkarpawa's
  `_formula_versions`: `recording()` collects in a context variable what ran inside it,
  `record()` adds a formula, `current()` returns what the blocks around the caller hold,
  and `as_tag()` writes a record as compact sorted JSON.
- **The five Tier A formulas of the inventory, in six specs**, each with its equation,
  constants, ranges, conventions, assumptions, numerical traps and oracle, all at
  `formula_version` 1; `scs_retention`, `scs_curve_number` and `exchange_law` have the
  status `referenced`, the three of the loop `oracle only`. The modules' docstrings lost
  their equations (CMP-2.7) and their own checks (CMP-3.5):

  | Spec | Module, function | Equation and sources |
  |---|---|---|
  | `scs_retention` | `model/scs.py`, `retention_in` | S = 1000 / CN − 10 in inches, as `sfincs.scs` holds it ([NEH-10] eq. 10-12, [TR-55] eq. 2-4, [SFINCS-DOC]); constants `s_scale` 1000, `s_offset` 10 and `initial_abstraction_ratio` 0.2 ([NEH-10] eq. 10-10), which `ModelInputs.initial_abstraction` writes as `sfacinf`; CN physical in (0, 100] ([NEH-10] table 10-1), applicable from 40 ([TR-55] p. 2-11), the precondition `finite_retention` (1000 / CN finite in float64, CN above about 5.6e-306); a gap is S = 0, no infiltration (CMP-2.3) |
  | `scs_curve_number` | `model/scs.py`, `curve_number_from_retention` | CN = 1000 / (10 + S / 25.4) = 25400 / (S + 254), S in mm ([NEH-10] eq. 10-13), built from `s_scale`, `s_offset` and the inch of the units table, so its bits are those of 0.1.0; S physical from 0, applicable up to 381 mm (CN 40, [TR-55] p. 2-11) |
  | `exchange_law` | `coupling/laws.py`, `exchange_discharge_m3s` | the free weir over the rim ([RUB17] eq. (1)), reduced by Villemonte's factor once the head rises above it ([SWMM-REF2] eq. 6-26, [CASSIOPEE]) and capped by the orifice law, and the spill by the orifice law ([RUB17] eqs. (3), (4)); `g` 9.806 65 ([NIST-811]); the defaults `default_node_area` 1.167 m2 ([SWMM-UM52]), `default_weir_coefficient` 0.54 and `default_orifice_coefficient` 0.167 ([RUB17] table 3); `linear_below` 0.01 m (author-provided); the applicability constraint `free_weir_tested_depth`, a depth over the rim of at most `tested_depth_ratio` 0.062 D where water flows into the node ([RUB17] p. 426); an oracle in decimal arithmetic of 50 digits, branch by branch |
  | `exchange_relaxation` | `coupling/laws.py`, `relax` | w Q_new + (1 − w) Q_previous, w physical in (0, 1] ([ADR-0005](0005-coupler.md)); an exact rational oracle |
  | `available_water_limit` | `coupling/laws.py`, `limit_to_available_water` | the inflow of the nodes of one cell limited to the water that stands in it, h A / (Δt_c + dtmax), shared between the nodes in proportion of their inflows; returns the limited discharges and the share ([ADR-0005](0005-coupler.md)); an exact rational oracle |
  | `coupling_interval` | `coupling/scheme.py`, `interval_volumes` | the volumes of one node in one interval of the explicit scheme: V = Q Δt_s, R = s Δt_s, q = V / Δt_c + q_in ([ADR-0005](0005-coupler.md)); the conservation law `network_gets_the_surface_water`; an exact rational oracle |

- **Decisions of C3a.**
  - **g = 9.806 65 m/s2**, the standard acceleration of free fall of [NIST-811], not the
    rounding 9.81: every discharge of the exchange law falls by about 0.017 %, and the
    results of `model couple` change.
  - **The curve number.** Refused only outside its physical range (0, 100]
    (`outside_physical_range`) or below the float64 precondition (`precondition_failed`);
    below 40 it is computed as given, with the notice `outside_applicability`
    ([TR-55] p. 2-11: „When the weighted CN is less than 40, use another procedure”).
    TR-55's 30 (table 2-2c, footnote 4) is not substituted: it is a rule for reading
    runoff from TR-55's tables, not a change of the curve number given. The refusal of
    `ModelInputs.validate` below 30 and the clip to 1 to 100 of `write_model` are gone:
    `ModelInputs.retention_in` replaces `curve_number`, and `write_model` writes the S
    of the spec. A negative retention of `--retention-mm-raster` is `validation_error`
    `outside_physical_range` of `scs_curve_number`, no longer `data_error`
    `invalid_retention`. The class tables keep their own check, 30 to 100
    (`model/classes.py`, C4).
  - **The 1 cm branch** of the orifice law is the trap `singular_at_bound` of CMP-6.6:
    the square root at a level difference of 0 is linear below `linear_below`, so its
    slope stays bounded. Its source is the feasibility test, `access` `author-provided`;
    it stays a CMP-2.4 deviation until C4.
  - **The share of a cell's limit between its nodes** belongs to
    `available_water_limit`, not to the coupling scheme ([erratum 1](#errata)):
    `limit_to_available_water` takes the discharges of all the nodes of a cell.
  - **The coupling scheme is the volume kernel of one interval** (`coupling_interval`).
    The loop, `couple`, applies the conventions the spec states: what SWMM floods out
    of a node in one interval comes back to the cell over the next at the rate
    s = P / Δt_c (`swmm_flooding`), the inflow hydrograph enters at the middle of the
    interval, the outfall volume is booked by the trapezoid; the loop adds the volumes,
    the outfall and the inflows with `math.fsum` (CMP-3.6, the trap `many_small_terms`).
  - **The exchange law's inputs are measured from the rim**: the depth of the cell's
    water over the rim and the head of the node above it. `Inlet` moved to
    `coupling/coupler.py`, its defaults read from `_formula_constants`; `perimeter_m` is
    gone (the law takes the weir length 2√(πA) from A) and `orifice_discharge_m3s` is
    part of the law. `couple` checks the relaxation and the inlet through the specs
    before the first step, and gathers the notices of its formulas into one per formula
    and subject, with the count of the evaluations that gave it and the node and time
    of the first (`CouplerResult.notices`, the notices of `model couple`).
- **`formula_versions` (CMP-2.8).** `run_command` and `check_command`
  (`catalog/dispatch.py`) run each operation inside `recording()` and keep the record in
  `Document.formula_versions`; the envelope carries it right after
  `computation_version`, sorted by the spec's name, and leaves it out when no formula
  ran, as Szkarpawa does. `model couple` records in its worker process and hands the
  record over in `coupling.json`, and the parent records it. `build_model` records around
  the whole build, so library calls get the tags too.
- **The GeoTIFF tag `formula_versions` (Q7).** `terrain/grid.py` `write_grid_raster`,
  the only GeoTIFF writer, writes the record of the operation so far (`current()`) as
  compact JSON, and no tag when it is empty. The tag holds the operation's record, as the
  plan says („carry them”), not only the formulas the raster's values depend on: the
  check rasters of `model build` (`hydraulik_manning.tif`, `hydraulik_curve-number.tif`)
  list `scs_retention` whenever the build has infiltration, though neither depends on
  it, and the rasters of `results export` have no tag, since no spec runs there. The
  author is asked whether to narrow it
  ([PROGRESS](../PROGRESS.md#open-questions)).
- **The generated files (CMP-2.6).** `uv run scripts/generate_formulas.py` writes
  `docs/FORMULAS.md` (with the mutation score of each module from
  `tests/fixtures/formulas/mutation-scores.json`, once C3b writes it),
  `formulas/<name>.toml` (the cards of `card-1`) and `src/hydraulik/_formula_constants.py`
  (the constants of the specs as plain data, for the catalog and `coupling/coupler.py`,
  which must not import NumPy); `--check` fails when one is stale, and
  `tests/contract/test_formulas.py` compares them.
- **Tests.** Hypothesis and mutmut are in the dev group; the marker `formula`; the
  Hypothesis profiles `gate` (the default), `ci` and `nightly`, chosen by
  `HYPOTHESIS_PROFILE` (`tests/conftest.py`). `tests/unit/test_formulas_scs.py` and
  `tests/unit/test_formulas_coupling.py` run the generated range, type and property
  cases, the limits and the reference cases of `tests/fixtures/formulas/`:
  - `scs-cases.json`: [NEH-10] table 10-1, p. 10-6, every row from CN 99 to 5 (CN 100
    and 0 left out), forward for `scs_retention` and read backwards for
    `scs_curve_number` (S from inches to mm by the exact 25.4); six rows (CN 81, 70, 68,
    67, 43, 31) print S cut off instead of rounded, listed as an intermediate rounding.
    For `scs_curve_number` only, its case in mm: [KZGW17] eq. (6.1), p. 88, and
    example 6.1, steps 6 and 7, p. 93 (S 57.66 mm, CN 81.5).
  - `exchange-cases.json`: [USBR-WMM] appendix table A9-2, five cases of the spill and
    five of the orifice cap of `exchange_law` (a submerged orifice, Δh 0.20 to 0.80 ft,
    A 0.25 to 2.0 ft2, C 0.61), with g = 32.2 ft/s2 listed as an intermediate rounding.
- **The corpus (CMP-2.9).** Checked after the merge of C2, the corpus named two commands,
  raised to `computation_version` 2 in the commit that recorded them again:
  - `model build`: the check rasters `hydraulik_manning.tif` and
    `hydraulik_curve-number.tif` carry the tag `formula_versions`, so their
    `content_sha256` changed in the two cases with land cover and soil groups. The
    values of `sfincs.scs` kept their bits, and no case has a curve number below 40;
    the envelope's `formula_versions` is outside the canonical form, so it changed no
    case by itself.
  - `model couple`: its five coupled runs in the live corpus changed with g = 9.806 65
    m/s2, the sums by `math.fsum` and the notice `outside_applicability` of
    `free_weir_tested_depth`, which every one of them now has (the exchanged and
    flooded volumes by 0.005 % to 0.08 %, the balance errors by up to 4 % of their
    value, and the sign flips of the oscillating hydrograph run from 103 to 73). Its
    six cases in `tests/reference/`, plans and refusals, were recorded again unchanged.
  - The other eight computing commands, `model run` among them (in the live corpus too),
    kept their results and their version 1.

### What C3b does

- The `TierBSpec` tables of the inventory's Tier B rows, with the sums of CMP-3.6 in
  `CouplerResult`, `precip_depth_mm`, `Hydrograph.volume_m3` and `RainTable.total_mm`.
- The specs with status `unreferenced` of the class tables, the per-cell values and the
  thresholds, whose results carry `unreferenced_formula` (CMP-5.1).
- The `Delegated` entries with their version ranges and smoke cases (CMP-1.2).
- Hydrolog's versions of the hyetographs passed on into `formula_versions`.
- mutmut and the workflow, nightly and on demand, of the `ci` and `nightly` profiles and
  the mutation run; the mutation scores in `docs/FORMULAS.md` (CMP-6.9, CMP-7.1,
  CMP-8.3).

#### C3b-3: the specs with status `unreferenced` (2026-12-13)

Fifteen specs, all at `formula_version` 1, declare the class tables, the values of the
cells and the thresholds of the inventory. Their constants are the values of 0.2.0, each
with the record that holds it (ADR-0005, ADR-0007, ADR-0008, `docs/LAND_COVER.md`, open)
or README 7.1 of the feasibility test (`author-provided`), marked provisional until C4;
no result changes but for the notices and `formula_versions`. With no reference case and
no oracle their status is `unreferenced`, so `checked_inputs` adds the `info` notice
`unreferenced_formula` (CMP-5.1) and `checked_outputs` records the version:

| Spec | Module, function | Constants | Its notice reaches |
|---|---|---|---|
| `land_class_values` | `model/landcover.py`, `class_values` | the bounds of a table: n 0.001 to 1, CN 30 ([TR-55] table 2-2c, footnote 4) to 100 | `model build` with `--landcover` |
| `bdot10k_land_class` | `model/landcover.py`, `land_class_of` | – (`mapping.csv`) | the same |
| `painting_subdivision` | `model/landcover.py`, `subdivision` | `painting_cell` 1 m, `max_subdivision` 10 | the same |
| `road_buffer` | `model/landcover.py`, `road_buffer_m` | `default_width` 5 m | the same, with a road |
| `landcover_manning_n` | `model/landcover.py`, `cell_manning_n` | – | the same |
| `landcover_curve_number` | `model/landcover.py`, `cell_curve_number` | – ([TR-55] figure 2-3) | the same, with a soil group |
| `building_raise` | `model/landcover.py`, `raised_elevation` | `building_share` 0.5 | the same |
| `unclassified_land` | `model/landcover.py`, `unclassified_land` | `unclassified_limit` 1 % | the same |
| `exchange_oscillation` | `coupling/diagnostics.py`, `exchange_oscillation` | `noise_floor` 1e-6 m3/s, `sign_change_limit` 20 | `model couple` |
| `numerical_spike` | `coupling/diagnostics.py`, `numerical_spike` | `hold` 10 s, `spike_tolerance` 0.05 m | `model couple` |
| `sustained_spill` | `coupling/diagnostics.py`, `sustained_spill` | `spill_floor` 1e-9 m3/s, `min_spell` 10 s, `min_volume` 1 m3, `lone_interval` 1 s | `model couple` |
| `balance_residual` | `flags.py`, `balance_flag` | `residual_limit` 1 % | `model run`, `results read`, `model couple` (a run with rain, not forced at its boundary) |
| `rain_check` | `flags.py`, `rain_flag` | `rain_tolerance` 0.01 | the same, when the precipitation file is known |
| `time_check` | `flags.py`, `time_flag` | `time_tolerance` 1 s | `model run`, `results read`, `model couple` |
| `continuity_check` | `flags.py`, `continuity_flag` | `continuity_limit` 5 % | `swmm run`, `model couple` |

- **The class tables stay data files** (CMP-2.5): `classes.csv` and `mapping.csv` are
  the tables of `land_class_values` and `bdot10k_land_class`, whose inputs are the class
  and the soil group, or the layer and the attribute value (`any` for a layer without
  one). The painter takes every value from them that a `--classes` file does not
  replace (`ClassTable.replaced`); `model/classes.py` keeps its own check of a table and
  reads its bounds from `_formula_constants`, since `model build --check` must not import
  NumPy (C3a: the check stays until C4, reason `invalid_classes_table`).
- **The values of the cells** are computed as before, in the same order of operations:
  the area-weighted n with the roofs where the buildings are raised, the composite CN
  for the soil group of the cell, the buffer of the roads (a width that BDOT10k leaves
  empty, at zero or below is a gap), the painting grid and the raise of the cells half or
  more under roofs, now `_raise_buildings` through `raised_elevation`.
- **The thresholds** moved out of the code that reports them: `BALANCE_WARNING_PERCENT`
  (both), `OSCILLATION_FLIPS`, `CONTINUITY_WARNING_PERCENT`, `DEFAULT_HOLD_S`,
  `DEFAULT_SPIKE_TOLERANCE_M`, `BUILDING_SHARE`, `DEFAULT_ROAD_WIDTH_M`,
  `CoupledBalance.flagged`, `held_maximum`, `is_numerical_spike`, `sign_flips` and the
  job's `hold_s` are gone. The worker computes the three diagnostics inside its
  `recording()`, hands the nodes whose exchange oscillates to the parent in
  `coupling.json` (`exchange_oscillation`) and the notices with the coupler's.
- **Once per run.** A spec evaluated per row of the mapping, per class, per tile or per
  node gives one notice: `merged_notices` of `_formulas.py` keeps the first per formula,
  code and subject. A threshold that is not applied gives none: no road, no soil group, a
  run without rain or forced at its boundary, an unknown precipitation file.
- **Homogeneous by declaration.** The reference module's `spec_problems` asks a
  reference case of a unit-specific spec, which an `unreferenced` one cannot have; each
  spec declares the scaling that holds, or none, where its inputs have no unit (a class, a
  percent) or its verdict compares an input with a constant in its units; the limits
  check each class limit at the bound and the next float beyond.
- **The corpus (CMP-2.9).** The canonical form keeps the level and code of each notice
  and its details, so the notices changed five commands, raised in the commit that
  recorded them again (after the merge of every other C3b slice):
  - `model build` 2 to 3: its three cases with `--landcover` carry seven or eight
    notices (`landcover_curve_number` only with a soil group), and the check rasters
    `hydraulik_manning.tif` and `hydraulik_curve-number.tif` changed their
    `content_sha256` with the tag `formula_versions`; `sfincs.man` and `sfincs.scs` kept
    their bits.
  - `model couple` 2 to 3: the five coupled runs of the live corpus carry the notices of
    `numerical_spike`, `sustained_spill`, `exchange_oscillation`, `balance_residual`,
    `time_check`, `continuity_check` and, in the three runs with rain, `rain_check`. The
    same recording took in C3b-2's `math.fsum` residuals (within the corpus's 1e-12)
    and `network_inflow_m3` written as `0.0`, not `0`. Its six cases in
    `tests/reference/`, plans and refusals, kept their results.
  - `model run` 1 to 2 (its successful run, in both corpora: `balance_residual`,
    `rain_check`, `time_check`), `results read` 1 to 2 (four cases: `balance_residual`,
    `time_check`, and `rain_check` where the expected rain is given) and `swmm run` 1 to
    2 (its four runs: `continuity_check`).

#### C3b-2: the Tier B tables of time, space and balances (2026-12-13)

- **Tables (`TIER_B`, CMP-2.2)**, each module in `FORMULA_MODULES`:
  `boundary/forcing.py` (the common span, the time axis, the gaps bridged and counted);
  `boundary/model.py` (UTC seconds and their text, the datum shift, minute 0 of a
  Hydrolog hydrograph, a daily value at 12:00 UTC, flags to gaps, Oceanolog's shift and
  its epoch, the summary of a boundary); `engines/sfincs/boundary.py` (times from
  `tref`); `model/build.py` (the period and `tstop`, the extent of the grid, the first
  elevation raster wins, minimum, mean and maximum over the domain, the water-level and
  outlet cells); `terrain/grid.py` (the corner on a multiple of `--dx-m`, the edge cells,
  `RegularGrid.cell_of`, `centre_of`, `next_to`); `engines/sfincs/results.py` (the
  conventions of `read_map`, with the last `timemax` frame as today, the volumes of
  `surface_balance`, the depth statistics, the station series, the stored volume of the
  BMI); `coupling/balance.py` (the residuals, the totals and intervals of
  `CouplerResult`, the lost flooding, the summaries of the worker);
  `engines/swmm/report.py` (the continuity error, rims and inverts, the outfall flow, the
  stored volume, the node statistics, the conduit lengths, the length of `swmm run`); the
  D-Flow FM modules `forcing.py` (the period, `RefDate`, Z0 as `A0`), `model.py`
  (`DtUser`, `WaterLevIni`, the places on the mesh, `AngLat`), `domain.py` (a level is a
  halving), `mesh.py` (1 mm of an edge, the outline along a line) and `results.py` (the
  maxima over the frames); `Inlet.scaled` in `coupling/laws.py`.
- **Where a row sits.** A `TIER_B` imports NumPy through the reference module, so the
  rows of the modules that `import hydraulik` loads (`coupling/coupler.py`, the SWMM
  modules, `operations/`) sit in a registered sibling, and so do those of
  `boundary/adapters.py` and `coupling/worker.py`, which import the package or the
  generated constants and would break `scripts/generate_formulas.py` where those are
  missing; `TierBSpec.function` names the function where it is.
- **Constants (CMP-2.2, CMP-4.3).** The daily hour (12 h), `DtUser`'s 300 s, the half
  cell and the half length of a D-Flow FM line, the 1 mm of an edge, the floor 1e-9 m3 of
  the lost flooding and the percent (SI Brochure 5.4.7) are constants of the tables, read
  from there by the code; minutes to seconds and back (`model_period`, the recession in
  the report of `build_inputs`, `swmm run`), hours to seconds (the daily hour) and mm to
  m (`surface_balance`) go through the units table.
  `coupling.balance.lost_flooding_m3` is the booking that was part of `_document` of
  `model couple`.
- **Sums (CMP-3.6).** `math.fsum` in the totals of `CouplerResult`, the three residuals
  of `coupled_balance`, the residual of `surface_balance`, the outfall flow and the stored
  volume of `SwmmStepper` and the mean of `WaterLevIni`; the other sums of these modules
  were NumPy's pairwise sums already. Python's own `sum` of floats is compensated since
  3.12 but not exact: 2^53 + 3 + 3 + 0.1 gives 2^53 + 8, `math.fsum` 2^53 + 6.
#### Tier B of the data (C3b-1, 2026-12-13)

- **The tables (CMP-2.2).** 23 `TierBSpec` rows, each with its definition, convention,
  source and its exact constants, in four modules added to `FORMULA_MODULES` and two of
  C3a's:

  | Module | Rows |
  |---|---|
  | `model/scs.py` | `retention_inch_to_mm` (25.4 mm per inch, the units table) |
  | `coupling/laws.py` | `swmm_node_area` (12.566 ft2, 1.167 m2 in SWMM's SI rounding, 0.036 % under the converted value) |
  | `data/formulas.py` | the rain table: `rain_table_steps`, `hyetograph_document_steps`, `rain_step_seconds`, `rain_duration`, `rain_total`, `rain_peak_intensity`; hydrographs: `hydrograph_minutes_to_seconds`, `hydrograph_interpolation`, `hydrograph_volume`, `swmm_stride_inflow`; PMAXTP: `pmaxtp_quantile`, `pmaxtp_curve`, `pmaxtp_keys` |
  | `engines/sfincs/model.py` | `precip_breakpoints` (with `step_hold` 1 s), `precip_series_depth`, `precip_file_depth`, `run_length` |
  | `engines/sfincs/bmi.py` | `qext_unit` |
  | `engines/dflowfm/layout.py` | `cf_time_units`, `boundary_time_units`, `mdu_times` (`Tunit`, `Tzone`) |

- **Modules that `import hydraulik` loads.** `data/tables.py`, `data/rainfall.py`,
  `engines/sfincs/inp.py` and `engines/swmm/run.py` are loaded by `import hydraulik`,
  which must not load NumPy, and the reference module imports it. Their rows are in a
  module that imports it (`data/formulas.py`, new, and `engines/sfincs/model.py`), as
  Hydrolog keeps its routing formulas in `hydrolog.routing.formulas`, and each row names
  the function it declares. The generator writes the constants of the Tier B rows into
  `_formula_constants.py` beside those of the specs, by the name of the row, and these
  modules read their conversion factors there (`seconds_per_minute`,
  `minutes_per_hour`, `seconds_per_hour`, `middle_of_stride`). The other modules convert
  through the units table (`convert`); no conversion literal is left in the functions of
  the inventory's units, precipitation and hydrograph rows (CMP-4.3).
  `boundary/netcdf.py` reads its CF factors from the units table, and its row is in
  `engines/dflowfm/layout.py` beside the other CF reader, since the generator imports
  the formula modules without the package's `__init__` and `boundary/netcdf.py` imports
  `hydraulik.__version__`. That bare package now has the spec of `src/hydraulik`
  (unexecuted), so a formula module that reads package data on import
  (`attribution.py`, through `engines/sfincs/model.py`) imports under it.
  `_formulas.specs()` takes a module without `SPECS` as one without Tier A formulas.
- **Parts moved into functions of their own (CMP-1.1).** The inflow of a SWMM stride is
  `engines/swmm/run.py` `stride_inflow_m3s` (`run_swmm` calls it); the step of a rain
  table in seconds is `RainTable.step_s` (`model/build.py` calls it in place of
  `step_min * 60`). The minutes of `model/build.py` `model_period` and `_document`
  belong to the time axis of C3b-2.
- **Sums (CMP-3.6).** `RainTable.total_mm`, `Hydrograph.volume_m3` and
  `engines/sfincs/inp.py` `precip_depth_mm` sum by `math.fsum`; `PrecipSeries.depth_mm`
  already used NumPy's pairwise sum. The built-in `sum` they used is compensated since
  Python 3.12 (Neumaier), not correctly rounded: `tests/unit/test_formulas_tier_b_data.py`
  gives each three terms (for the rain table 1, 1e16 and 1e-16 mm) whose built-in sum
  misses by one unit in the last place the exact sum of the same float terms
  (`fractions`, rounded once), which the function now returns. Results change only
  where such a tie is decided by the small terms. The conversions keep the bits of
  0.1.0: each multiplies or divides by the same float as before.
- **Contract test.** `tests/contract/test_formulas.py` checks that the function of each
  Tier B row exists and that the names of the specs and the rows are unique, since they
  key `_formula_constants`.
- **Corpus.** The reference corpus and the live corpus (SFINCS v2.4.1) pass unchanged
  after the merge with C3a and C3b-4: no canonical result moved beyond the corpus's
  1e-12, so no `computation_version` rises.

#### The delegated computations and Hydrolog's versions (C3b-4)

- **`DELEGATED`** in `src/hydraulik/_formulas.py` (CMP-1.2), shown by the generator in
  the section „Delegated computations” of `docs/FORMULAS.md`. Each entry names the
  library or engine, the range Hydraulik declares and the version `uv.lock` holds (with
  the GDAL, PROJ, netCDF-C or SWMM its wheel bundles), one smoke case with a known answer
  and the test that holds it:
  - the engines: SFINCS v2.4.1 of the recipe (the two halves of the chain test's
    catchment infiltrate by the SCS equation of their curve numbers, a live test), SWMM
    of pyswmm (the continuity of the chain network, a run of the real engine without the
    network) and D-Flow FM DIMRset_2027.01 (the volume a discharge boundary lets into a
    closed bay is the river's volume, a live test);
  - the libraries, each with an offline test in `tests/unit/test_delegated.py`: GDAL
    through rasterio (the average resampling of a 2 × 2 block is its mean), pyproj (Web
    Mercator's closed form of IOGP Guidance Note 7-2 and the false easting of EPSG:2180
    on its central meridian), Shapely and GeoPandas (the exact areas of two squares in
    EPSG:2180, their intersection and their union), MeshKernel (the 6 faces, 12 nodes
    and 17 edges of a base mesh of 3 × 2 cells), HYDROLIB-core (an MDU's values read
    back) and netCDF4 (values read back bit for bit, and the fill value).
  A contract test checks that each entry's test exists.
- **Hydrolog's versions.** `rainfall build` runs Hydrolog's hyetographs inside
  Szkarpawa's `recording_formulas` (Hydrolog records its specs' `formula_version`
  through Szkarpawa, a dependency of Hydrolog) and records each again in Hydraulik's
  record under `hydrolog.<spec name>`: `hydrolog.block_hyetograph`,
  `hydrolog.triangular_hyetograph`, `hydrolog.beta_hyetograph`,
  `hydrolog.euler_ii_hyetograph`. The prefix keeps another project's spec apart from
  Hydraulik's own names, which carry none. A hyetograph read from Hydrolog's document
  (`--hyetograph`) is not recorded. `formula_versions` is outside the canonical result,
  so the reference corpus does not change.
- **Kartograf's soil groups** enter nothing: Kartograf reports no versions yet.

#### Mutation testing (C3b-5)

- **mutmut (CMP-7.1).** `[tool.mutmut]` of `pyproject.toml` (mutmut 3) mutates the three
  Tier A modules, `model/scs.py`, `coupling/laws.py` and `coupling/scheme.py`, and runs
  their `formula` tests (`tests/unit/test_formulas_scs.py`,
  `tests/unit/test_formulas_coupling.py`) with the profile `gate`; a run takes about a
  minute. mutmut 3 mutates only the bodies of functions: the specs, their constants and
  ranges included, are checked by their reference cases, oracles and `spec_problems`,
  not by mutants. The oracles of the limits and the residuals of the conservation laws
  are test code that only `assert_limits` and `assert_properties` run, so
  `# pragma: no mutate start` … `end` leaves them out with that reason; the
  preconditions and the applicability constraint, which `validate` runs, are mutated.
- **The first run** (2026-12-13) left 23 of 492 mutants alive. Nine died to new tests: a
  curve number refused for its overflow without NumPy's overflow warning; the bound
  0.062 D of `free_weir_tested_depth` walked over three areas, at the bound and the next
  float64 above it, and no notice where the head reaches the surface; the three bounds
  of `normal_water` (h A and the sum of the inflows at the smallest normal number, and
  water that just suffices) and just below them. Two went with dead code: the
  `divide="ignore"` of `finite_retention`, whose physical range refuses CN = 0 first.
  Twelve are equivalent and their lines carry `# pragma: no mutate` with the reason: a
  bound where both sides give the same number (the spill and the weir at h2 = h1, a dry
  cell, Villemonte's factor at h2 = 0, the two branches of the orifice at 0.01 m within
  an ulp, the share at h A = W ΣQ, a zero discharge times the share), and the notices of
  the three specs that state no applicability range, always empty like the default.
- **The run of the result:** 467 mutants (112, 291 and 64), all killed; 15 annotations
  (2, 11 and 2); a score of 100 % for each module. `scripts/mutation_scores.py` prints
  that summary per module (a timeout counts as killed), exits 1 on a surviving mutant,
  and with `--write` records the scores in `tests/fixtures/formulas/mutation-scores.json`,
  which `docs/FORMULAS.md` shows.
- **The workflow (CMP-6.9).** `.github/workflows/formulas.yml`, nightly (02:00 UTC) and on
  demand, runs the formula tests with the profiles `ci` and `nightly`, then the mutation
  run with its summary, and fails on a surviving mutant; the gate runs none of it.

## Consequences

- The specs of C3 rest on the open sources of the constants table; nothing in it relies on
  a source that could not be opened, except Villemonte (1947), whose two constants two
  independent open sources confirm.
- Until C4, results that depend on the class tables, the per-cell values or the
  thresholds carry `unreferenced_formula`: `model build` with land cover, and the
  commands that report the diagnostics or the balance flags (`model run`, `results read`,
  `swmm run`, `model couple`).
- CMP-2.4 and CMP-2.5 stay a recorded deviation for the C4 items, the 1 cm branch
  included; the CMP deviation of `CLAUDE.md` narrows when C3 merges.
- C3 changes results (the curve-number ranges, the sums and perhaps g), and the corpus of
  C2 names each command whose `computation_version` rises.
- Kartograf's soil groups and the files other tools computed enter `formula_versions` only
  when their producers report versions.

## Sources

Open copies read on 2026-12-13.

- [NEH-10] USDA-NRCS (2004). *National Engineering Handbook, Part 630 Hydrology, Chapter
  10: Estimation of Direct Runoff from Storm Rainfall* (210-VI-NEH, July 2004): eq. 10-10,
  p. 10-3; eqs. 10-11 to 10-13, p. 10-4; table 10-1, p. 10-6.
  <https://www.hydrocad.net/neh/630ch10.pdf>
- [TR-55] USDA-SCS (1986). *Urban Hydrology for Small Watersheds*, Technical Release 55,
  2nd ed. (210-VI-TR-55, June 1986): eqs. 2-2 and 2-4, p. 2-1; table 2-2c and its
  footnote 4, p. 2-7; figure 2-3, p. 2-10; limitations, p. 2-11. Read from
  <http://caee.webhost.utexas.edu/prof/maidment/CE365KSpr15/Docs/TR55Manual.pdf> (the copy
  of <https://www.hydrocad.net/pdf/TR-55%20Manual.pdf> broke off while downloading).
- [RUB17] Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjević, S. and
  Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow
  exchange equations in steady and unsteady flow conditions. *Journal of Hydrology* 552,
  421–432, doi:10.1016/j.jhydrol.2017.06.024: eqs. (1) to (3), p. 422; eq. (4) and the
  manhole of 240 mm at a scale of 1/6, p. 423; the free weir up to a depth of 0.062 D,
  p. 426; table 3, p. 429. <https://publications.aston.ac.uk/id/eprint/47123/>
- [VIL47] Villemonte, J. R. (1947). Submerged-weir discharge studies. *Engineering
  News-Record*, p. 866, 25 December 1947 (as [SWMM-REF2] cites it). Not reached: the scan
  at <https://www.fs.usda.gov/biology/nsaec/fishxing/fplibrary/Villemonte_1947_Submerged_weir_discharge_studies.pdf>
  answered HTTP 403.
- [SWMM-REF2] Rossman, L. A. (2017). *Storm Water Management Model Reference Manual,
  Volume II – Hydraulics*, EPA/600/R-17/111, U.S. EPA: p. 50 (the minimum nodal surface
  area); eq. 6-13, p. 112; eq. 6-26, p. 120.
  <https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100S9AS.TXT>
- [SWMM-UM52] Rossman, L. A. and Simon, M. A. (2022). *Storm Water Management Model User's
  Manual Version 5.2*, EPA/600/R-22/030, U.S. EPA: p. 151 and p. 334 (`MIN_SURFAREA`).
  <https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf>
- [CASSIOPEE] INRAE, UMR G-EAU. *Cassiopée documentation* 4.16.3, „Villemonte 1947”.
  <https://hydraulique.g-eau.fr/cassiopee/4.16.3/assets/docs/en/calculators/structures/villemonte_1947.html>
- [ITZI] Itzï, `docs/conf_file.rst`, the defaults of `[drainage]`: `orifice_coeff` 0.167,
  `free_weir_coeff` 0.54, `submerged_weir_coeff` 0.056.
  <https://github.com/ItziModel/itzi/blob/main/docs/conf_file.rst>
- [SFINCS-DOC] Deltares, SFINCS documentation at the tag v2.4.1: `docs/input.rst` (the
  Curve Number method) and `docs/parameters.rst` (`sfacinf`).
  <https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/input.rst>,
  <https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/parameters.rst>
- [NIST-811] Thompson, A. and Taylor, B. N. (2008). *Guide for the Use of the
  International System of Units (SI)*, NIST Special Publication 811, Appendix B.9: inch
  2.54 E-02 m, square foot 9.290 304 E-02 m2, standard acceleration of free fall
  9.806 65 m/s2, all exact.
  <https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9>
- [CODATA] NIST, CODATA 2022 recommended values: standard acceleration of gravity
  9.806 65 m s-2, exact. <https://physics.nist.gov/cgi-bin/cuu/Value?gn>
- [USBR-WMM] U.S. Department of the Interior, Bureau of Reclamation (2001). *Water
  Measurement Manual: A Water Resources Technical Publication*, 3rd ed. (1997), revised
  reprint 2001: chapter 9, section 5, eq. 9-1b, Q = 0.61 A (2 g Δh)^0.5 in ft units, and
  appendix table A9-2 (added by C3a for the reference cases of `exchange_law`).
  <https://www.usbr.gov/tsc/techreferences/mands/wmm/appendix/A9_2.pdf>
- [KZGW17] KZGW (2017). *Aktualizacja metodyki obliczania przepływów i opadów
  maksymalnych*, załącznik 2 do OPZ (wersja ujednolicona), Stowarzyszenie Hydrologów
  Polskich, Warszawa: wzór (6.1), p. 88, S = 25,4 (1000/CN − 10); przykład 6.1
  (Jasienica), pkt 6–7, p. 93, CN = 81,5, S = 57,66 mm (added by C3a for the reference
  case of `scs_curve_number`; Hydrolog's `scs-cn-cases.json` cites the same).
  <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>

## Errata

**Erratum 1 (2026-12-13, plan `2026-12-13-hydraulik-0.2.0`, step C3a):** the share of a
cell's limit between its nodes is part of `available_water_limit`, not of the coupling
scheme (the [inventory](#inventory) and its „Coupling scheme” change): the limit h A /
(Δt_c + dtmax) is the cell's, so the function that applies it takes the discharges of all
the nodes of the cell and returns them limited with the share. The spec of the scheme,
`coupling_interval`, is the volume kernel of one node in one interval. The inventory's
`orifice_discharge_m3s` and `Inlet.perimeter_m` are parts of `exchange_discharge_m3s`
since C3a, and `Inlet` is in `coupling/coupler.py`.
