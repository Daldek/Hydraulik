# Decisions

Architecture decision records (DOC §8). Each ADR is a file in
[`decisions/`](decisions/); this table is the index.

| ID | Title | Status | Date |
|---|---|---|---|
| [ADR-0001](decisions/0001-plain-output-only.md) | Plain output only, Hydraulik has no store | accepted (the store of `config show` amended by [ADR-0020](decisions/0020-models-root.md)) | 2026-10-24 |
| [ADR-0002](decisions/0002-swmm-network-input.md) | SWMM network from a table or from the user's own input file | accepted | 2026-10-24 |
| [ADR-0003](decisions/0003-engines-are-found-not-bundled.md) | Engines are found on the user's machine, never bundled, installed or pulled | accepted (the SFINCS image, its default and the download hint amended by [ADR-0019](decisions/0019-sfincs-only-own-build.md)) | 2026-10-24 |
| [ADR-0004](decisions/0004-own-regular-grid-writer.md) | Write the regular-grid SFINCS model ourselves, without hydromt_sfincs | accepted | 2026-10-24 |
| [ADR-0005](decisions/0005-coupler.md) | Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own | accepted | 2026-10-25 |
| [ADR-0006](decisions/0006-kartograf-adapter.md) | Fetch the data through the Kartograf program and the data-output convention | accepted (the terms of `sources` amended by [ADR-0012](decisions/0012-provider-attribution.md), 2026-12-13) | 2026-10-25 |
| [ADR-0007](decisions/0007-land-cover-classes.md) | Paint BDOT10k classes on a fine grid and average them into each cell | accepted (values provisional) | 2026-10-25 |
| [ADR-0008](decisions/0008-land-cover-options-of-model-build.md) | The land cover enters `model build` through five options, and roofs are raised only on request | accepted (values provisional) | 2026-10-25 |
| [ADR-0009](decisions/0009-network-inflow-of-model-couple.md) | A hydrograph enters one node of the coupled network, and the balance has a term for it | accepted | 2026-10-25 |
| [ADR-0010](decisions/0010-producer-testing-modules.md) | Test against the testing modules of the producers where they build what Hydraulik reads | accepted (the fake of the PMAXTP call removed by [ADR-0024](decisions/0024-pmaxtp-from-a-document-the-user-brings.md)) | 2026-10-25 |
| [ADR-0011](decisions/0011-producer-commit-pins.md) | The `rainfall` extra pins the producers' development heads by commit and declares their development range | accepted (release tags since erratum 4, 2026-12-10; Obserwator removed by [ADR-0024](decisions/0024-pmaxtp-from-a-document-the-user-brings.md)) | 2026-10-25 |
| [ADR-0012](decisions/0012-provider-attribution.md) | The attribution of provider data travels with the data, from the rain table to every export | accepted (amended by Nogat ECO-065, and by ECO-068 for G, SG and the whole table of DEV §20 and by ECO-138 for GO and ZO of files as published; a PMAXTP depth comes only from a document, [ADR-0024](decisions/0024-pmaxtp-from-a-document-the-user-brings.md)) | 2026-11-13 |
| [ADR-0013](decisions/0013-hydraulik-boundary-contract.md) | The boundaries of a model travel as `hydraulik-boundary/1`, a CF NetCDF file Hydraulik owns | accepted | 2026-12-10 |
| [ADR-0014](decisions/0014-sfincs-boundaries.md) | SFINCS takes its water level and discharges from `hydraulik-boundary/1`, written by Hydraulik | accepted | 2026-12-10 |
| [ADR-0015](decisions/0015-dflowfm-engine-and-recipe.md) | D-Flow FM is found as SFINCS is, built by a recipe Hydraulik ships and the user runs, pinned to DIMRset_2027.01 | accepted (the comparison with SFINCS amended by [ADR-0019](decisions/0019-sfincs-only-own-build.md)) | 2026-12-10 |
| [ADR-0016](decisions/0016-dflowfm-model-files.md) | D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from `hydraulik-boundary/1`, run with three checks and read per face | accepted (mesh amended by [ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md); laterals and attribution by [ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md)) | 2026-12-10 |
| [ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md) | A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water | accepted (closed loops amended by [ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md)) | 2026-12-11 |
| [ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md) | A D-Flow FM mesh never merges faces, and a model takes an initial level, a discharge across a line and the attribution of its inputs | accepted | 2026-12-11 |
| [ADR-0019](decisions/0019-sfincs-only-own-build.md) | SFINCS is only the user's own build from the GPL source, made with a recipe Hydraulik ships; no image, no downloaded binary | accepted (the no-image rule amended 2026-12-22 by its Erratum 1: a recipe-built image from GPL sources at the first rented computation, the sources offered with any image given to others) | 2026-12-13 |
| [ADR-0020](decisions/0020-models-root.md) | Hydraulik reports a models root that no command writes to on its own | accepted | 2026-12-13 |
| [ADR-0021](decisions/0021-formulas-and-reference-corpus.md) | Formulas and their reference corpus: the corpus first, specs for the settled formulas, the class tables and thresholds unreferenced until their values are set | accepted (the inventory of step C1, the corpus of step C2; step C3 amends it) | 2026-12-13 |
| [ADR-0022](decisions/0022-one-rule-of-soil-group-and-curve-number.md) | One rule of soil group and curve number, shared with Hydrograf: Hydrolog's table `cover_cn` as a copy with its version, the least permeable layer of 0 to 100 cm, wetlands as group D; roofs and roads painted over the plots stay Hydraulik's own | accepted | 2026-12-24 |
| [ADR-0023](decisions/0023-refuse-a-projection-that-distorts-areas.md) | A grid whose projection distorts areas by more than 1 % (EPSG:3857) is refused, and every result says that its areas are the projection's | accepted | 2026-12-24 |
| [ADR-0024](decisions/0024-pmaxtp-from-a-document-the-user-brings.md) | A PMAXTP depth comes only from a document of Obserwator that the user brings, and the result names the edition of the atlas | accepted | 2026-12-24 |
| [ADR-0025](decisions/0025-command-line-convention.md) | The command line follows Nogat's convention in Hydraulik's own parser; the old names work until 0.3.0, on the command line and in Python | accepted | 2026-12-24 |
| [ADR-0026](decisions/0026-the-store-of-kartograf-first.md) | `terrain download` copies what Kartograf's store has and downloads only the rest | accepted | 2026-12-24 |
| [ADR-0027](decisions/0027-the-present-field-names-are-written.md) | Results, tables and boundary files have the present field names, `provenance` the form of DAT-7.1; the names ADR-0025 replaced are gone | accepted | 2026-12-24 |
