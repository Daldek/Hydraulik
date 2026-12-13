# Progress

## Status

Release 0.1.0, the first, was prepared on `chore/release-0.1.0` from `develop` `90add78`
(2026-12-11, Nogat REL-2.1) and released on 2026-12-12 with the author's approval:
`__version__` 0.1.0, the [CHANGELOG](CHANGELOG.md)'s `[0.1.0] - 2026-12-12` from `[Unreleased]`, the
status in the README and the classifier Alpha; `uv.lock` is unchanged, the version being
dynamic. The release branch, with the two default changes of 2026-12-12, was merged into
`develop`, `develop` became the first `main` and the annotated tag `v0.1.0` is on it.

Release 0.2.0 is prepared on `develop` (`0.2.0.dev0`) by the plan
[2026-12-13-hydraulik-0.2.0](plans/2026-12-13-hydraulik-0.2.0.md), approved on 2026-12-13
with every question answered as recommended. P0, S1 to S4, C1, C2 (with a fix of its
inputs) and C3 (C3a, C3b-1 to C3b-5) were merged into `develop` on 2026-12-13; the plan's
Results list each merge and CI run. Left: C4, which waits for the author's class values,
thresholds, the default of `--building-raise-m` and the 1 cm branch, and R, the release,
which is the author's.

| Component | State | Note |
|---|---|---|
| Tooling: uv, gate, CI, live workflow, Dependabot | done | `scripts/gate.sh`, `.github/` |
| Extraction note and plan | done | `docs/plans/2026-10-24-sfincs-swmm-*.md`; the plan is approved (delegated, 2026-10-24) |
| Error registry, settings, plain output writer | done | `_errors.py`, `settings.py`, `output.py`; [ADR-0001](decisions/0001-plain-output-only.md); since 0.2.0 the settings `data_dir` and `root` and the models root as `store` of `config show`, which no command writes to on its own ([ADR-0020](decisions/0020-models-root.md)); `nogat doctor` takes its `models` row from Hydraulik |
| Command catalog, envelope, CLI, AGENTS.md, llms.txt, schemas | done | `commands list\|schema\|guide`, `config show` |
| Exchange law, diagnostics, balance (`coupling/`) | done | pure functions from the experiment |
| SWMM network table, INP writer and reader, report parser | done | [ADR-0002](decisions/0002-swmm-network-input.md); runs on the real SWMM in `tests/integration` |
| SWMM run and summary (`engines/swmm/run.py`), rain and hydrograph tables (`data/tables.py`) | done | integration tests on the real SWMM |
| SFINCS regular-grid writer (`engines/sfincs/model.py`) | done | [ADR-0004](decisions/0004-own-regular-grid-writer.md); station names are quoted (SFINCS calls unquoted ones `station_001`) |
| Engine detection (`engines/detect.py`) | done | [ADR-0003](decisions/0003-engines-are-found-not-bundled.md), [ADR-0019](decisions/0019-sfincs-only-own-build.md); used by `engines check`, `model run`, `model couple` and `terrain download`; SFINCS only as the user's own build (the setting or `PATH`), its library beside it or in the setting |
| SFINCS runner, results reader, water balance (`engines/sfincs/{run,inp,results}.py`) | done | the user's executable only ([ADR-0019](decisions/0019-sfincs-only-own-build.md)) |
| SFINCS build recipe (`_data/sfincs/build-sfincs.sh`, `NOTES.txt`) | done | [ADR-0019](decisions/0019-sfincs-only-own-build.md), the author's decision of 2026-12-13 to drop every ready-made image; named by the hint of `engines check`; built v2.4.1 once on this machine (3.5 min, `Build-Revision: v2.4.1 Galibier+`, `libsfincs.so` beside `bin/sfincs`). On that build and on the build of 2026-12-10 (`/data/nmt/engines/sfincs/v2.4.1`) with only `HYDRAULIK_SFINCS_EXE` and `HYDRAULIK_SFINCS_QEXT_UNIT=ms` set, the live tests of `test_sfincs_live.py`, `test_commands_live.py` and `test_couple_live.py` pass (14 each; the coupling takes the library beside the executable). Other tags, macOS and Windows not tried |
| Commands `engines check`, `model run`, `results read`, `results export` | done | live tests pass on SFINCS v2.4.1 and `main` (`-m live` with `HYDRAULIK_SFINCS_EXE`) |
| Command `swmm run` (`operations/swmm.py`) | done | network table or the user's INP, inflow hydrograph; tests on the real SWMM, run through the CLI |
| Command `rainfall build` (`operations/rainfall.py`, `data/rainfall.py`) | done | Hydrolog shapes, PMAXTP from a document or Obserwator, Hydrolog document; only the network call is faked in tests |
| Command `terrain download` (`data/kartograf.py`, `operations/terrain.py`) | done | [ADR-0006](decisions/0006-kartograf-adapter.md); written against the data-output convention, tested with a fake Kartograf; refuses a Kartograf whose `output_dir` is a store root; Kartograf writes plain files since 0.8.0; on 2026-12-13 the live download (`test_terrain_live.py`) passed on Kartograf 0.12.0, and a model of its three products carries G and SG (Next 3) |
| Command `model build`, step one: your own rasters (`terrain/`, `model/`, `operations/build.py`) | done | elevation, Manning, curve number or retention, rain, outlet, stations; live test on SFINCS v2.4.1 and `main` |
| `model build`, step two: land cover (BDOT10k) and soil (HSG) to Manning `n` and the curve number | done | `--landcover`, `--hsg`, `--default-hsg`, `--classes`, `--building-raise-m` (`model/{options,build,classes,landcover}.py`, `operations/build.py`, `_data/landcover/`, [`docs/LAND_COVER.md`](LAND_COVER.md), [ADR-0007](decisions/0007-land-cover-classes.md), [ADR-0008](decisions/0008-land-cover-options-of-model-build.md)); tested on synthetic GeoPackages with hand-computed values; by hand on the real BDOT10k and NMT of Poznan, a square kilometre at 10 m, on SFINCS v2.4.1; the class values need the author's review |
| End-to-end chain test (`tests/integration/test_terrain_to_model.py`) | done | a fake Kartograf delivers a real GeoTIFF, GeoPackage and soil raster; then the real commands `terrain download`, `rainfall build`, `model build` (land cover, soil groups, stations), `model run`, `results export`; the build is in the gate, the run is `live`; on SFINCS v2.4.1 and `main` the infiltration of each half of the catchment is the SCS equation of its curve number (51.4 and 6.0 mm of 100 mm; 286.9 m3 in all, 286.9 expected) and the balance closes (0.002 %) |
| SFINCS BMI wrapper, coupler, command `model couple` (`engines/sfincs/{bmi,layout}.py`, `coupling/{coupler,worker,process}.py`, `operations/couple.py`) | done | [ADR-0005](decisions/0005-coupler.md); the coupled run is a worker process; live tests on the local `libsfincs` of SFINCS v2.4.1 (`ms`) and `main` (`m3s`); a wrong unit is flagged by the balance |
| Hydrolog hand-off: the tables of `hydrolog route network` as the inflow of `swmm run` and `model couple` (`--inflow`, `--inflow-node`) | done | [ADR-0009](decisions/0009-network-inflow-of-model-couple.md); a fixture made by the real command (`tests/fixtures/hydrolog`), tests on the real SWMM, a live test that makes the tables again, and a live coupled run on both local SFINCS builds: 279 m3 fill a 0.15 m pipe until the manhole floods, the street holds 0.44 m, the balance closes (-0.23 %); contract tests against `hydrolog.testing` ([ADR-0010](decisions/0010-producer-testing-modules.md)) run in the gate |
| Producer pins of the `rainfall` extra | done | [ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 4 (2026-12-10): the release tags Hydrolog `v0.14.0` and Obserwator `v3.9.4` in `[tool.uv.sources]` (REL-5.1), ranges `hydrolog>=0.14.0,<0.15` and `obserwator>=3.9.4,<4`; Hydrolog's names since 0.12.0 (`BlockHyetograph`, `TriangularHyetograph`, `BetaHyetograph`, `EulerIIHyetograph`, `precip hyetograph`) and Hydraulik's own `--hyetograph-type`, `--hyetograph`; `euler_ii` from the PMAXTP curve; the Hydrolog fixtures recorded again from v0.14.0 |
| [`docs/USAGE.md`](USAGE.md), the README links, the last review | done | the task guide with offline examples run by `tests/contract/test_docs_examples.py`; README links absolute; no `TODO`, stub or alias left; three definitions without a caller removed; the agent surfaces are English whatever `LANG` is; `--inp` run live on both SFINCS builds; gate on a clean clone |
| Field run on a real catchment (Kamiennik, 37.22 km2, 2026-11-01/02) | done | Next 9: runs 1 to 3 done; run 3 (24 h, p = 1 %) is in Hydrograf production as `sfincs-kamiennik-24h-p1` (the 12 h result removed); compared with Hydrolog and ISOK MZP; eight findings for `model build`, `model run`, `results` and `rainfall build`, none fixed in the code yet |
| Provider attribution (`attribution.py`, every command that writes provider data) | done | [ADR-0012](decisions/0012-provider-attribution.md), Nogat DEV §20 / ECO-060 (2026-11-13), amended by ECO-065: a PMAXTP rain carries PS, PP, the monograph and the terms line RK („Regulamin danych PMAXTP: …”) in the result fields `attribution` and `terms_notice`, the trailing CSV columns, `ATTRIBUTION.txt` of the model, run and network-run directories and the GeoTIFF tags; Hydrolog and Obserwator documents and inflow tables pass their lines on, read without the retired H and N and with the old „Regulamin: …” lines in their new form. Amended by ECO-068 on 2026-12-13 (plan 0.2.0, S3; Next 10): the whole table of DEV §20 of standard 1.9 in `_data/provider_lines.json`, one line for the products, years and days of a row (one G for „NMT, BDOT10k”); `model build` reads the `ATTRIBUTION.txt` beside each input and the GeoTIFF tags, so its models carry the G and SG of `terrain download`, which reports Kartograf's lines. Not in this repository: the Kamiennik run 3 already in Hydrograf production (`sfincs-kamiennik-24h-p1`) was made before this and carries no attribution; Hydrograf shows it |
| Koga H0 (Nogat plan `2026-12-09-koga`): `hydraulik-boundary/1`, its adapters, SFINCS `bnd`/`bzs`/`bca`/`src`/`dis`, the D-Flow FM engine | done, SFINCS boundaries not run | branch `feat/boundary-dflowfm`, merged into `develop` on 2026-12-10, released in 0.1.0. [ADR-0013](decisions/0013-hydraulik-boundary-contract.md) to [ADR-0016](decisions/0016-dflowfm-model-files.md), [`docs/BOUNDARY.md`](BOUNDARY.md). The contract with its adapters and `hydraulik.testing`; `boundary build` and `boundary read`; `model build --boundary`, `--water-level-edge`, `--datum-name`, `--datum-epoch`, `--start`, `--stop` with `--rain` optional, the forced balance in `results read` and `model couple`; D-Flow FM in `engines check` with the recipe in the package; `hydraulik.engines.dflowfm` (`write_model`, `run_model`, `read_results`) in the extra `dflowfm`; one boundary file builds both toy models (`tests/integration/test_boundary_toy_models.py`). The recipe built the D-Flow FM image and `test_dflowfm_live.py` passes on it (2026-12-11); no SFINCS on this machine, so `test_boundary_sfincs_live.py` has never run (Open questions) |
| D-Flow FM mesh of a domain with islands and refinement zones (`engines/dflowfm/{domain,mesh}.py`) | done | [ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md), for variant B of the Szczecin Lagoon trial (2026-12-11); branch `feature/dflowfm-mesh-holes`, merged into `develop` with the author's approval. `DflowfmInputs.holes` and `refinement_zones` (`RefinementZone`), `read_domain` and `read_refinement_zones`; faces stay when their centre lies in the water; `MeshSummary.closed_loops` and `detached_faces`. Unit tests on synthetic lakes; `tests/integration/test_dflowfm_live.py` runs a slanted bay with an island and a refined channel on DIMRset_2027.01 (D-Flow FM opened 38 cells of the sea line, `write_model` counted 40 edges) |
| D-Flow FM gaps found by the Szczecin Lagoon trials ([ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md)) | done | branch `feature/dflowfm-model-gaps` (night work of 2026-12-11, merged into `develop` with the author's approval). Closed loops come back as the faces they enclose and a mesh above cos phi 0.5 is refused (`mesh_not_orthogonal`; on DIMRset_2027.01 the merged face stopped the run, the restored faces ran); `initial_water_level_m` (`WaterLevIni`); `discharge_edges` (`dischargebnd` across a line; live: 445,035 m3 entered in 6 h against 444,988 m3 of the river); `DflowfmInputs.attribution`; `[Lateral]` without `name` (no warning left about the ext); `describe_boundary` takes a path. Not done: a ready-made mesh ([ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md) option E, open question 7) |
| Formulas under Nogat CMP, step C1 of the 0.2.0 plan: the inventory | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md) (2026-12-13): every function that returns a quantity in one class (own Tier A or Tier B, another Nogat project's formula, delegated library or engine), the plan's table corrected (the coupling scheme `coupler.couple` is Tier A, Kartograf's soil groups are another project's formula), and every constant of an own Tier A formula checked against open sources. C3 specifies the SCS retention, the exchange law, the relaxation, the limit to the available water and the coupling scheme; the class tables, the per-cell values, the thresholds and the 1 cm branch of the orifice law wait for C4. The corpus is step C2 and the Tier A specs are step C3a (the next rows) |
| Reference corpus, step C2 of the 0.2.0 plan | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#corpus-mechanics-c2) (2026-12-13): `tests/contract/test_reference_corpus.py` checks 94 cases of the ten computing commands with Szkarpawa v0.4.0 (a dev dependency pinned by tag) through the adapter `tests/reference_tool.py`, whose canonical form leaves out the lines of DEV §20, the texts of plans, `elapsed_s` and SWMM's clock; `engines check` and the framework's commands are excluded. The live corpus `tests/reference_live/` (6 cases: five coupled runs of `model couple` and one `model run` on SFINCS v2.4.1) runs by hand with `pytest -m live` before each release. Every `computation_version` stays 1; from now on a changed canonical result raises it in the same commit |
| Formulas under Nogat CMP, step C3a of the 0.2.0 plan: the Tier A specs | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#specs-c3) (2026-12-13, branch `feat/formula-specs`): the copies `nogat_formulas.py` and `card-1.schema.json` of `std-1.9` (CMP-8.1); `_formulas.py` (the registry, the errors, the notices) and the leaf `_formula_versions.py`; six specs of the five Tier A formulas: `scs_retention`, `scs_curve_number` (`model/scs.py`), `exchange_law`, `exchange_relaxation`, `available_water_limit` (`coupling/laws.py`), `coupling_interval` (`coupling/scheme.py`); g = 9.806 65 m/s2 (NIST); the curve number refused only outside (0, 100], `outside_applicability` below 40 (TR-55 p. 2-11), no substitution of 30; `formula_versions` in the envelope and in the GeoTIFF tag of the same name; `docs/FORMULAS.md`, `formulas/*.toml` and `_formula_constants.py` generated by `scripts/generate_formulas.py`; Hypothesis and mutmut in the dev group; the corpus raised `model build` (the GeoTIFF tag) and `model couple` (g, `math.fsum` and the notice of the free weir in the live corpus) to `computation_version` 2. Left for C3b: the Tier B tables, the `unreferenced` specs, the `Delegated` entries, Hydrolog's versions passed on, mutmut and the nightly workflow; for C4: the class tables, the thresholds and the 1 cm branch |
| Formulas under Nogat CMP, step C3b-4 of the 0.2.0 plan: the delegated computations | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#the-delegated-computations-and-hydrologs-versions-c3b-4) (2026-12-13, branch `feat/formula-delegated`): `DELEGATED` in `_formulas.py` and in `docs/FORMULAS.md` (CMP-1.2): SFINCS v2.4.1 and D-Flow FM DIMRset_2027.01 with their live smoke tests, SWMM of pyswmm with the continuity of the chain network, GDAL through rasterio, pyproj, Shapely and GeoPandas, MeshKernel, HYDROLIB-core and netCDF4 with one offline smoke case each (`tests/unit/test_delegated.py`); `rainfall build` passes on Hydrolog's hyetograph versions as `hydrolog.<spec name>` in `formula_versions`. Kartograf reports no versions yet. |
| Formulas under Nogat CMP, step C3b-1 of the 0.2.0 plan: Tier B of the data | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#tier-b-of-the-data-c3b-1-2026-12-13) (2026-12-13, branch `feat/formula-tier-b-data`): 23 `TierBSpec` rows of the units (minutes to seconds, mm/h, mm per inch, `qext`, CF time units, `Tunit`/`Tzone`, SWMM's node area), the precipitation breakpoints and depths, the rain table, the hydrographs and PMAXTP, in `data/formulas.py` (new), `engines/sfincs/{model,bmi}.py`, `engines/dflowfm/layout.py`, `model/scs.py` and `coupling/laws.py`; their constants in `_formula_constants.py` for the modules `import hydraulik` loads; `math.fsum` in `RainTable.total_mm`, `Hydrograph.volume_m3` and `precip_depth_mm` (CMP-3.6) |
| Formulas under Nogat CMP, step C3b-2 of the 0.2.0 plan: the Tier B tables of time, space and balances | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md), "What C3b does" (2026-12-13, branch `feat/formula-tier-b-grid`): `TIER_B` tables in `boundary/forcing.py`, `boundary/model.py`, `engines/sfincs/{boundary,results}.py`, `model/build.py`, `terrain/grid.py`, `coupling/{balance,laws}.py`, `engines/swmm/report.py` and `engines/dflowfm/{forcing,model,domain,mesh,results}.py`, registered in `FORMULA_MODULES` and shown in `docs/FORMULAS.md`; the conventions' constants in the tables, the conversions through the units table (CMP-4.3); `math.fsum` in the balances, the totals of a coupled run, SWMM's outfall flow and stored volume and D-Flow FM's initial level (CMP-3.6), each with a test. |
| Formulas under Nogat CMP, step C3b-3 of the 0.2.0 plan: the unreferenced specs | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#c3b-3-the-specs-with-status-unreferenced-2026-12-13) (2026-12-13, branch `feat/formula-unreferenced`): fifteen specs with status `unreferenced` at `formula_version` 1, the class tables (`land_class_values`, `bdot10k_land_class`), the values of the cells (`painting_subdivision`, `road_buffer`, `landcover_manning_n`, `landcover_curve_number`, `building_raise`, `unclassified_land`; `model/landcover.py`), the diagnostics (`exchange_oscillation`, `numerical_spike`, `sustained_spill`; `coupling/diagnostics.py`) and the flags (`balance_residual`, `rain_check`, `time_check`, `continuity_check`; `flags.py`), each with its constants at the values of 0.2.0; the results of `model build` with land cover, `model run`, `results read`, `model couple` and `swmm run` carry `unreferenced_formula` once per formula and `formula_versions` lists them; values unchanged. The notices raised `computation_version`: `model build` and `model couple` to 3, `model run`, `results read` and `swmm run` to 2, recorded again with the live corpus. |
| Formulas under Nogat CMP, step C3b-5 of the 0.2.0 plan: mutation testing | done | [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#mutation-testing-c3b-5) (2026-12-13, branch `ci/formula-mutation`): mutmut over `model/scs.py`, `coupling/laws.py` and `coupling/scheme.py` with their `formula` tests and the profile `gate` (`[tool.mutmut]`, about a minute), `scripts/mutation_scores.py` for the summary and the scores; the first run left 23 of 492 mutants: nine killed by new tests, two gone with dead code, twelve equivalent and annotated (`# pragma: no mutate` with the reason). Now 467 mutants, all killed: 100 % per module in `docs/FORMULAS.md`, no unannotated survivor (CMP-9.3). `.github/workflows/formulas.yml`, nightly and on demand: the formula tests with the profiles `ci` and `nightly`, the mutation run; not run on GitHub yet |
| Weekly live workflow for the library tests | planned | Next 6; [ADR-0005](decisions/0005-coupler.md) is written |
| Phase 2 items that need the author | blocked | see Open questions |

## Next

Every new command: declare it in `catalog/commands.py` with its Polish texts, add the
function to `operations/` and to `__all__` (import heavy packages inside the function:
a contract test checks that `import hydraulik` loads none), write the schema in
`src/hydraulik/schemas/`, add the flow to `agent_guide.FLOWS`, the row to the README
Capabilities table, regenerate the guides (`python -m hydraulik commands guide --format
agents > AGENTS.md`, `--format llms > llms.txt`), add the Polish reason texts to
`cli/messages.py`, test with fakes (`tests/synthetic.py`) and, where an engine is
involved, with a `live` test. Option names `path`, `root` and `store` are forbidden (a
contract test). Write source files with the `write` tool or a quoted heredoc, never with
a Python string that holds backslashes.

3. **`terrain download`**: done ([ADR-0006](decisions/0006-kartograf-adapter.md)). Kartograf is started as a program with
   `--output-dir`, one sub-directory per product; the options come from `kartograf
   commands schema`; a Kartograf whose `output_dir` is not `path_role: output` is
   refused (`engine_incompatible`), also by `engines check`. Kartograf writes plain files
   since 0.8.0 (2026-11-16, `--output-dir`), with an `ATTRIBUTION.txt` since 0.10.0. On
   2026-12-13 `engines check` accepted Kartograf 0.12.0 („--output-dir writes plain
   files”) and `terrain download --check` planned the three products on it, each with its
   `ATTRIBUTION.txt`. The same day `pytest -m live tests/integration/test_terrain_live.py`
   passed on Kartograf 0.12.0 (the checkout's `.venv/bin/kartograf` as
   `HYDRAULIK_KARTOGRAF_EXE`, 2.5 min): the NMT and the soil groups of a square
   kilometre of Poznan (362000,504000,363000,505000, EPSG:2180), the plan, the second
   plan's `output_exists` and the refusal; then all three products (BDOT10k `3064.gpkg`)
   and a `model build` whose `ATTRIBUTION.txt` holds „Źródło: Główny Urząd Geodezji i
   Kartografii – GUGiK, NMT, BDOT10k (wytworzono 2026, pozyskano 2026-12-13); dane
   przetworzone” and SG. Kartograf writes `wytworzono b.d.` for the NMT cutout, whose
   WCS answer names no year of the data.
4. **`model build`, step two: wire the land cover in**: done ([ADR-0008](decisions/0008-land-cover-options-of-model-build.md)). The options
   `landcover`, `hsg`, `default_hsg`, `classes` and `building_raise_m` are in
   `BuildOptions`, the catalog (English and Polish texts, rules, an example), the schema
   (`landcover` key, `infiltration.hsg`) and the README; `hydraulik_manning.tif` and
   `hydraulik_curve-number.tif` (named so since 0.2.0, ADR-0008 erratum 1) are written
   beside the model. Checked by hand on the real data of
   the proof of concept (read only: `~/hydraulik-work/poznan_rataje_poc/data`, a 1 km
   square of Poznan at 10 m, group C, 40 mm in 2 h: 1.7 s to build, infiltration 66 %
   of the rain, balance residual -0.003 %; group D, 100 mm in 1 h, buildings raised by
   3 m: 1.6 m deepest, 0.12 km2 deeper than 0.1 m, residual 0.0002 %).
5. **BMI wrapper, coupler, `model couple`**: done, see [ADR-0005](decisions/0005-coupler.md). Live tests: build SFINCS
   v2.4.1 with the recipe `build-sfincs.sh` ([ADR-0019](decisions/0019-sfincs-only-own-build.md); gfortran and netCDF-Fortran,
   `./configure --enable-shared`, plain `make`, extraction note 7), `main` by hand with
   the same flags, and run `pytest -m live` with `HYDRAULIK_SFINCS_EXE` (the
   `libsfincs.so` beside it is found; it finds `libnetcdff` through its run path, no
   `LD_LIBRARY_PATH` is needed) or `HYDRAULIK_SFINCS_LIBRARY`, and
   `HYDRAULIK_SFINCS_QEXT_UNIT` (`ms` for v2.4.1, `m3s` for `main`). Open in
   the coupling: the unit of `qext` is not probed, the balance flags a wrong one; your
   own `--inp` is covered by a live test (the table of the bowl written as a SWMM input
   gives the volumes of the `--network` run within 1 %, SFINCS v2.4.1 and `main`); the
   SWMM clock of your input is set to 2000-01-01, so inflow series dated otherwise are
   lost; Windows and macOS are unchecked.
6. The weekly live workflow for the library tests (it has to build SFINCS with the
   recipe first; nothing pulls an engine, [ADR-0019](decisions/0019-sfincs-only-own-build.md)) and the live run of
   `terrain download` on a Kartograf with plain mode (0.8.0 or later, Next 3).
7. **Hand-off of Hydrolog's `route network` tables, [USAGE](USAGE.md) and the last review**:
   1. Done (commit `test(swmm)`): the tables of `hydrolog route network -o DIR` (checked
      on Hydrolog `feature/routing-network`, 10f8c44, 2026-10-25) are the hydrograph
      table that `swmm run --inflow` reads. The fixture `tests/fixtures/hydrolog` was
      made by the real command; the tests read every table with the peak, time and
      volume that Hydrolog reports and run it through the real SWMM; the live test
      `test_hydrolog_live.py` makes the tables again (`uv run pytest -m live`: the
      `hydrolog` of the environment is the pinned head, and the test runs offline).
   2. Done ([ADR-0009](decisions/0009-network-inflow-of-model-couple.md)): `model couple --inflow FILE --inflow-node NODE`. The loop sums the
      discharge with the exchange of the node in one call, `couple()` takes a mapping
      from node to a series with `at(time_s)`, the worker's job file carries it,
      `coupled_balance` has `network_inflow_m3`, the result has `coupling.inflow`.
      Not built, and a question for the author: SFINCS discharge points (`srcfile`,
      `disfile`) as the place for a hydrograph that enters the surface.
   3. Done ([`docs/USAGE.md`](USAGE.md)): the task flow from `terrain download` to `results export`,
      the land-cover options, `swmm run` with a routed hydrograph and `model couple`;
      `tests/contract/test_docs_examples.py` runs its `bash` blocks (the `--check`
      examples on the fixtures of the repository). The long walkthrough of the README
      moved there.
   4. Done: the last review of the branch. README links absolute; a search for `TODO`,
      `FIXME`, `not wired`, stub, placeholder, deprecated, shim and alias found nothing;
      stale counts none; every Markdown link resolves; `known_groups`, `chain_names` and
      `ExportVariable` had no caller and are gone; `commands list|schema|guide`, `config
      show`, `engines check` and the error document print English with `LANG=pl_PL` and
      no `HYDRAULIK_LANG` (Polish only in `i18n.pl` of the catalog and in human output,
      which defaults to `pl`); the gate passes on a clean clone.
8. **Resolving the pins**: done on 2026-12-10 ([ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 4). The `rainfall` extra
   pins the tags Hydrolog `v0.14.0` and Obserwator `v3.9.4`; the next release of either
   producer is taken by moving the tag and the range together, then `uv lock`, the gate
   and, when the producer changed a format, the fixtures recorded again. Not moved yet:
   Nogat's release set `v0.9.0` (2026-12-13) has Hydrolog `v0.14.2` and Obserwator
   `v3.10.0`, while the pins are still `v0.14.0` and `v3.9.4`. Since the reference corpus
   (2026-12-13, CMP-2.9) a move is a corpus event: run the corpus test on the new pins;
   a command whose result changes gets its `computation_version` raised and is recorded
   again in the same commit, and only differences that are all floats within 1e-12 are
   recorded again without a raise, in a commit that names the producer and the largest
   difference (`rainfall build` reads Hydrolog's hyetographs and Obserwator's PMAXTP).
9. **Findings of the first field run (Kamiennik, 2026-11-01/02).** The catchment of the
   Kamiennik above segment 21911 of Hydrograf (37.22 km2; the dam of the Świerzawa
   reservoir has no bottom outlet in the model, the author's decision), the 5 m NMT from
   Hydrograf, BDOT10k and HSG, a Beta (2, 5) hyetograph, a 5 m grid of 1 491 703 active
   cells (2187 x 1340), SFINCS v2.4.1 in Docker with 2 threads. The work directory is
   `~/hydraulik-work/kamiennik-12h-p1/` (outside the repository). Run 1: 12 h, p = 1 %,
   105 mm, the default `huthresh` 0.05. Run 2: the same with `huthresh` 0.001. Run 3: 24
   h, p = 1 %, 134.5 mm and 12 h after (`tstop` 36 h), hourly maps and seven
   cross-sections, started 2026-11-02 01:03 and finished. Run 3 is published in Hydrograf
   production as `sfincs-kamiennik-24h-p1` (reservoir maximum 281.43 m a.s.l.); the 12 h
   result was removed from Hydrograf. Its comparison with the Hydrolog hydrographs of the
   sections (`compare_sections.py` in the work directory) and with the ISOK flood hazard
   map (MZP) is done: the IoU of the flooded area is 0.55 in the river corridor and 0.94
   at the reservoir; SFINCS levels are about 0.9 m higher, mainly from Manning `n`. Every
   finding below was worked around by hand outside Hydraulik; the fix of each is a proposal.
   Each fix that changes a result is a corpus event: it raises the `computation_version`
   of the commands whose cases change (`model build`, `model run`, `results read`,
   `results export` or `rainfall build`) and records them again in the same commit.
   1. **`huthresh` 0.05 m does not suit rain on the grid.** Run 1 kept the water under 5
      cm where it fell: 1.7 thousand m3 left through the outlet (0.04 % of the rain), the
      deepest cell 2.27 m, 0.57 km2 deeper than 0.1 m, the reservoir station 0.05 m, the
      station below the dam 0.048 m (the threshold itself). Run 2 with 0.001 (edited in
      `sfincs.inp`): 11.6 thousand m3 (0.30 % of the rain, about 1 % of the runoff),
      12.31 m at the dam, 1.92 km2 deeper than 0.1 m (1.16 km2 deeper than 0.3 m against
      0.11), the reservoir 9.13 m deep, level 277.48 m a.s.l. at 18 h, under the spillway
      (279.63). Rain 3.916, infiltration 2.774 and runoff 1.141 million m3 are the same in
      both runs. Run 2 took 4 h 50 min, run 1 50 min. Fix: a `--huthresh-m` option of
      `model build` (the writer already has `SfincsInputs.huthresh_m`), and a default for
      rain models that the author chooses (Open questions).
   2. **No output intervals and no cross-sections in `model build`.** `model/build.py`
      sets `dtout_s` and the writer sets `dtmaxout` to `tstop_s`, and the writer writes no
      `crsfile`. Run 3 needed `dtout = 3600` (hourly `zs` and `h` to look at during the
      run), `dtmaxout = 129600` and `crsfile = sfincs.crs`, all added to `sfincs.inp` by
      hand: K1 to K4 on the Kamiennik, C1 on the Czerwieniec, T2 and T3 on two unnamed
      tributaries. The format, read in `sfincs_crosssections.f90` of v2.4.1: a name line
      (one token, no spaces), `nrows ncols` (`2 2`), then the `x y` rows; the his file
      gets `crosssection_name` and `crosssection_discharge` [m3/s], positive to the left
      of the direction of the line (drawn from the left to the right bank, looking
      downstream, the flow is positive). A 30 min test wrote 16 x 7 values; at 273 min
      of run 3 all seven sections were positive (T3 0.13, T2 0.06, K1 0.034 m3/s). Fix:
      `--dtout-s` and `--dtmaxout-s` (both `tstop` by default) and `--cross-sections`
      (lines from a GeoPackage, the name from a column, checked for spaces and for the
      domain) in `model build`; `results read` and a `results export` variable for the
      discharge of the sections.
   3. **The maxima of the last frame only.** SFINCS v2.4.1 resets `zsmax` and `vmax`
      after each write at `dtmaxout` (`sfincs_output.f90`), so with `dtmaxout < tstop` the
      map holds one `timemax` frame per window, each the maximum of its own window.
      `MapRun` in `engines/sfincs/results.py` reads `hmax`, `vmax`, `cumprcp` and
      `cuminf` from the last frame (`_filled(dataset[name], -1)`), so `results read` and
      `results export --variable max_depth|max_velocity` report the last window, not the
      run. Run 3 kept `dtmaxout = tstop` (one window) to avoid it. Fix: take the maximum
      of `hmax` and `vmax` over the `timemax` frames (NaN-aware, then the domain mask);
      check whether `cumprcp` and `cuminf` are reset too (not checked in the session),
      since the balance reads them; a test on a map with two frames. The Tier B row
      `sfincs_map_read` of `docs/FORMULAS.md` (C3b-2) states the last frame as the code
      does today; the fix changes that row, and its results are a corpus event.
   4. **`--output-dir` inside the model directory fails.** With the model in `<copy>` and
      `--output-dir <copy>/run`, `model run` ended with exit 9 (`io_error`).
      `stage_model` (`operations/_support.py`) skips hidden entries and the staging
      directory only at the top of the model directory, so it copies `run/` together with
      `run/.hydraulik-incoming/<staging>/`, the directory it is copying into: a recursive
      copy. Workaround: separate directories. Fix: leave out the entry that is or contains
      the output directory (resolved paths), or refuse it in the plan with an
      `invalid_input` and a hint; a regression test.
   5. **The grid is half a cell off the NMT.** `terrain/grid.py` (`grid_for_extent`)
      puts the corner on a multiple of `--dx-m` (documented in [USAGE](USAGE.md) and the [CHANGELOG](CHANGELOG.md):
      models of one cell size share their edges). The GUGiK NMT has its corners at x.5
      m, so at 5 m the model grid lies 2.5 m off in x and y and every cell is interpolated
      instead of copied. At the dam the spillway is 279.63 m a.s.l. in the NMT and about
      281.2 m in the terrain of the model; Hydrograf, which draws the result over its own
      NMT grid, shows single points at the edge of the reservoir as dry. Fix: an option
      that takes the origin of the first elevation raster (or `--origin-x-m`,
      `--origin-y-m`) when the cell size is its pixel or a multiple of it; which one is
      the default is the author's decision (an ADR, since it changes a documented rule).
   6. **`rainfall build` knows PMAXTP up to 3 h.** `PMAXTP_DURATIONS_MIN` in
      `data/rainfall.py` is 15 to 180 min, while Obserwator 3.0.0 (`fetch_pmaxtp`)
      documents 16 durations: 5, 10, 15, 30, 45, 60, 90, 120, 180, 360, 720, 1080, 1440,
      2160, 2880 and 4320 min. The 12 h and 24 h depths were taken by hand from the
      PMAXTP points (inverse distance, power 2, the four nearest to the centroid: 105.0
      and 134.5 mm at p = 1 %) and given with `--total-mm`. Fix: take the durations of
      Obserwator; a test for a 24 h depth.
   7. **`results export` has no water level.** Its variables are `max_depth`,
      `max_velocity`, `final_depth`, `infiltration` and `stations`. Hydrograf needed the
      highest water level for its terrain profile and read `zsmax` from `sfincs_map.nc`
      by hand (`zsmax = zb + hmax` exactly, 103 667 wet cells, 2.59 km2, 260.16 to 471.76
      m a.s.l.). Fix: a `max_water_level` variable (`zsmax`, masked under `huthresh` like
      `max_depth`, the maximum over frames of finding 3) in `EXPORT_VARIABLES`, the
      catalog with its Polish text, the schema and the README.
   8. **An interrupted run can leave SFINCS running.** On 2026-11-01 the
      first run was started as a background job of the agent session and that job was
      killed: the container `hydraulik-sfincs-d1930b01` went on without its `hydraulik`
      and was removed with `docker rm -f`. On 2026-11-02 at 01:03 SIGTERM to the
      `hydraulik` of run 3 did stop its container (`hydraulik-sfincs-d8b623c2`), removed
      the staging and wrote `terminated`, so the SIGTERM path works. `_stop` in
      `engines/sfincs/run.py` runs only when Python unwinds (SIGINT, SIGTERM through
      `sigterm_as_error`); a signal that kills the process without that (SIGKILL, or
      SIGHUP, which is not trapped) leaves the daemon's container, `docker run --rm`
      removes it only when it ends. Which signal the session sent was not recorded. Since
      [ADR-0019](decisions/0019-sfincs-only-own-build.md) (2026-12-13) there is no container: SFINCS is a child process of
      `hydraulik`, which such a signal leaves running until it ends. Fix: trap SIGHUP like
      SIGTERM, and record the PID of the child with the staging directory, so that `model
      run` finds the run of a dead `hydraulik` and stops it or reports it in a notice.
10. **G and SG in `model build`**: done ([ADR-0012](decisions/0012-provider-attribution.md) amendment of 2026-12-13, plan
    `2026-12-13-hydraulik-0.2.0` S3, branch `feat/terrain-soil-attribution`). Nogat
    DEV-20.9 and DEV-20.10 (ECO-068) give a product made from GUGiK data the line G and
    one made from SoilGrids the line SG. `hydraulik.attribution` takes the whole table of
    DEV §20 of standard 1.9 from `_data/provider_lines.json` and merges the lines of one
    row with products, years and days into one line, as Kartograf does; `model build`
    reads the `ATTRIBUTION.txt` beside each path input and the GeoTIFF tags of a raster,
    so a model of the data of `terrain download` carries one G („NMT, BDOT10k”) and SG;
    `terrain download` reports Kartograf's lines in `attribution`, `terms_notice` and
    `sources[].attribution`. Tested with fake Kartograf directories laid out as 0.12
    writes them, in the chain test and live on Kartograf 0.12.0 (Next 3).

## Open questions

- Values of the land-class tables ([`docs/LAND_COVER.md`](LAND_COVER.md)), all mine and all to review:
  Manning `n` for shallow overland flow (forest 0.40, shrub 0.40, grass 0.15, arable
  0.06, roads 0.011, built-up 0.04 to 0.068) is several times the floodplain values of
  HEC-RAS; which set do you want as the default? Grass takes the curve number of pasture
  in fair condition (49 69 79 84), not of meadow (30 58 71 78); arable land that of row
  crops in poor condition; forest that of woods in good condition. The built-up classes
  use the TR-55 composite for a whole plot while roofs and roads are painted at 98 on
  top (a few points to the wet side); single-family land is taken as 1/4 acre lots,
  multi-family as 1/8 acre. The developed-land `n` values are Kalyanapu et al. (2009)
  through `r.manning`; the paper was not available. Roads without a width get 5 m,
  bridges and conventional lines are not painted, footpaths are not painted.
- Hydrograf's `core/cn_tables.py` maps the BDOT10k codes against the GUGiK
  classification: PTZB (`zabudowa`, built-up land) gets the meadow curve numbers, PTRK
  (`roślinność krzewiasta`, shrubs) and PTUT (`uprawa trwała`, permanent crops) get
  those of arable land, and PTTR (grass and arable land) is missing. This branch cannot
  change another project: it is a `request` issue for Hydrograf (DEV-17.5).
- `--building-raise-m` is 0 by default: the houses then do not obstruct the water and the
  roof roughness does not apply (a notice says so). A regular-grid SFINCS model has no
  building footprints, and raising the cells that are half or more under roofs is the
  usual way to make the flow go round them. Which default do you want for an urban
  model, and which height (3 m is what I used in the checks)?
- Soil groups come from `soil hsg --depth 0-5cm` (SoilGrids, 250 m); is the top layer
  the depth you want, and is 250 m enough for plots?
- `model build` takes `recession_min` 60 and Manning `n` 0.04 when not given;
  `model couple` takes `rim_tolerance_m` 0.1, an exchange interval of 1 s, relaxation 1
  (`swmm_flooding`) or 0.1 (`coordinator`) and calls more than 20 sign changes of the
  exchange of a node an oscillation. The default `huthresh` of the model writer, 0.05 m,
  keeps water under 5 cm where it fell: a light rain does not run off (the live tests
  use 100 mm). The Kamiennik run settled that `model build` has to expose it (Next 9.1):
  at 0.05 the 12 h rain hardly ran off, at 0.001 it did, and the run took 4 h 50 min
  instead of 50 min. Open: the default of `--huthresh-m` for rain on the grid.
- Grid alignment (Next 9.5): should the grid follow the terrain raster (no half-cell
  interpolation on the GUGiK NMT) by default, or keep the corner on a multiple of
  `--dx-m` so that models of one cell size share their edges?
- English and Polish (AGI-9.2): machine output is English everywhere and Polish exists
  only in the translation resources (`cli/messages.py`, `i18n_pl` of the catalog); the
  new commands follow that and have Polish reason texts. Open: in Polish human output
  the hint and the notices stay English (ECO-042 wants the hint in the language of the
  message); a Polish table for hints and notice codes would close it.
- `rainfall build` names its options after `hydrolog precip hyetograph`
  (`hyetograph_type`, `total_mm`, `duration_min`, `timestep_min`, `alpha`, `beta`,
  `peak_position`) and `obserwator pmaxtp fetch` (`latitude`, `longitude`, `method`), by
  AGI-1.2.
- `hydromt_sfincs` and subgrid: the writer here is regular-grid only ([ADR-0004](decisions/0004-own-regular-grid-writer.md));
  decide whether an optional adapter extra follows.
- Which SFINCS build does the coupling target? The recipe builds v2.4.1, whose `qext`
  is in m/s, while the default `sfincs.qext_unit` is `m3s` (SFINCS `main`): should the
  default follow the recipe, or the unit come from the banner of the executable?
- Provisional thresholds: the sustained-spill volume (1 m3) and the spike tolerance
  (0.05 m, hold time 10 s) are still open in the experiment's README 7.1.
- The orifice law of the exchange is linear under a level difference of 1 cm
  (the constant `linear_below` of the spec `exchange_law`), a choice of the feasibility
  test that no open source confirms
  ([ADR-0021](decisions/0021-formulas-and-reference-corpus.md)): keep 1 cm as your value, or choose another? Until you answer, it waits
  for C4 with the thresholds, a CMP-2.4 deviation.
- The GeoTIFF tag `formula_versions` (step C3a, [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#specs-c3)):
  every GeoTIFF Hydraulik writes carries the versions of all the formulas its operation ran,
  as the envelope does, so the check rasters of `model build` (Manning `n`, the curve
  number) list `scs_retention`, on which their values do not depend. Should the tag hold
  the operation's record, or only the formulas the raster's values depend on?
  Recommendation: the operation's record, as the plan says; it is simpler, and a raster
  that a search finds for a formula it does not depend on does no harm.
- Hydrolog's versions from its document (step C3b-4,
  [ADR-0021](decisions/0021-formulas-and-reference-corpus.md#the-delegated-computations-and-hydrologs-versions-c3b-4)):
  `rainfall build` passes on the versions of the hyetographs it runs, but not those of a
  hyetograph read with `--hyetograph`, although the envelope of `hydrolog precip
  hyetograph --json` carries `formula_versions`. Should they be passed on too (under
  the same `hydrolog.<name>`; a bare `result` has none)? Recommendation: yes, when the
  document is the whole envelope; it is the version of the formula that made the rain.
- Decisions taken in the 0.2.0 steps, for the author to confirm (each is in
  [ADR-0021](decisions/0021-formulas-and-reference-corpus.md) or
  [ADR-0012](decisions/0012-provider-attribution.md)): g is the conventional 9.806 65 m/s2
  (NIST) instead of 9.81, which moves `model couple` by about 0.017 %; a curve number
  under 30 is computed with the notice `outside_applicability` (under 40, TR-55), not
  replaced by 30 as TR-55's footnote does; the canonical form of the corpus also leaves
  out the plan's steps and blocker texts, `elapsed_s` and SWMM's clock lines, and a case
  may carry its own `$conditions`; the coupled node keeps SWMM's 1.167 m2, not the exact
  1.167 42 m2; Hydraulik's own conventions (a daily value at 12:00 UTC, `DtUser` 300 s,
  1 mm from an edge) cite its ADRs as their source; Hydrolog's versions are keyed
  `hydrolog.<spec name>`. Recommendation: keep each. Open as well: merging several OM
  lines into one (DEV §20 merges OM like G; S3 merged only the plan's G, Z, W, MM, RC,
  VZ, GU; recommendation: a small follow-up), the year of the NMT cutout, which Kartograf
  writes `b.d.` (a `request` issue in Kartograf if G should carry it), and a Nogat
  `request` that an `unreferenced` spec may be `unit_specific` without a reference case.
- The Hydrolog hand-off ([ADR-0009](decisions/0009-network-inflow-of-model-couple.md)) has five questions for the author:
  1. Answered by Koga H0 ([ADR-0014](decisions/0014-sfincs-boundaries.md)): a discharge of `hydraulik-boundary/1` enters the
     SFINCS surface at its place (`sfincs.src`, `sfincs.dis`); `boundary build
     --hydrograph` makes such a file from a Hydrolog node table.
  2. `--inflow` takes one node, like `swmm run`; the library takes a mapping. Should the
     option repeat for several nodes?
  3. Do not give the rain of the catchment that the hydrograph came from to the surface
     as well (the usage guide says so): no check can see the water counted twice.
  4. `--exchange-interval-s` stays 1 s. At 5 s a flooding manhole raises the
     `exchange_oscillation` notice (31 sign flips) and the street volume is 1.3 % off
     the 1 s run, but 75 min take 16 s instead of 81 s. Is 5 s acceptable as a
     documented speed option?
  5. Closed by [ADR-0011](decisions/0011-producer-commit-pins.md): the `rainfall` extra pins Hydrolog `2a5ba1ac` (`feature/routing-schematic`)
     and Obserwator `651d4d73` (`feature/obserwator`) by commit, so `route network` and
     `hydrolog.testing` are there and `tests/contract/test_hydrolog_testing.py` runs in the
     gate. Still open: the weekly live workflow (it needs `libsfincs` built with
     `--enable-shared`) that runs `test_hydrolog_live.py`, and the tags that replace the
     commits (Next 8).
- `flooded_m3` of a node in the coupled result is a GROSS volume when a manhole floods
  (2258 m3 for 279 m3 of hydrograph at 5 s: the street returns water whenever the pipe
  has room); the net volume is `exchanged_m3`. [ADR-0009](decisions/0009-network-inflow-of-model-couple.md), the `CoupleDocument` docstring
  and the usage guide say so; decide whether the result should also carry a net volume
  per node under a name that cannot be misread.
- Skipped because they need the author: history rewrite (ADOPTION_PLAN phase 1),
  `main` as default branch, GitHub rulesets, Dependabot security updates and private
  vulnerability reporting (DEV-3.6, DEV-13.6, DEV-13.7), licence and [CLA](CLA.md) text, and
  committing the proof of concept from the worktree (DEV-3.5). Done since: the merge of
  `feature/sfincs-swmm` into `develop` (2026-12-10, plan in
  [docs/plans/2026-10-25-merge-into-develop.md](plans/2026-10-25-merge-into-develop.md))
  and the tag `v0.1.0` (2026-12-12).
- Nogat standard 1.9 (`std-1.9`, audited 2026-12-13): copies, `_errors.py`, the summary
  `commands list`, `computation_version` and non-blocking Windows CI done; the five open
  items of the audit are closed by the 0.2.0 plan: (1) CMP: the corpus (C2), the specs,
  `docs/FORMULAS.md`, `formula_versions`, the delegated computations and mutation testing
  (C3); CMP-2.4 and CMP-2.5 stay a deviation for the class tables, the per-cell values,
  the thresholds and the 1 cm branch until C4; (2) DEV-19.21: Hydraulik's own files are
  renamed (S2), the engine files wait for [Nogat issue #4](https://github.com/Daldek/Nogat/issues/4);
  (3) the models root (S4, [ADR-0020](decisions/0020-models-root.md)); (4) `0.2.0.dev0`
  on `develop`; (5) the result budget (S1, a contract test).
- Koga H0 (2026-12-10), for the author:
  1. Run the two live tests on a machine with the engines: `pytest -m live
     tests/integration/test_boundary_sfincs_live.py` (SFINCS v2.4.1) and
     `tests/integration/test_dflowfm_live.py` (D-Flow FM), and build the D-Flow FM image
     once with the recipe (`build-dflowfm.sh`, 25-35 GB, 3-10 h). Until then the SFINCS
     boundary files and every D-Flow FM file rest on the engines' sources only.
     2026-12-11: `test_dflowfm_live.py` passes on the image built by the recipe, under
     rootless Docker (`fix/rootless-docker-user`, merged into `develop` on 2026-12-11:
     no `--user` there, and the reader takes the EPSG code from the attribute `epsg` of
     the map).
  2. `hydraulik-model/1` now lets `rain` be null and `hydraulik-results/1` and
     `hydraulik-couple/1` gained `balance.forcing`, within `/1`, as `hydraulik-rain/1`
     renamed fields within `/1` before, while Hydraulik was unreleased. Release 0.1.0
     (2026-12-12) published them as `/1`.
  3. Obserwator's series exports name no datum (v3.9.4): a `request` issue for
     Obserwator to export the catalog's `sea_level_datum` (plan step O2) is not filed;
     until then `boundary build --series` needs `--datum-name` and `--datum-epoch`.
  4. The extra `dflowfm` holds xugrid, as the plan names it, but no code imports it yet
     ([ADR-0016](decisions/0016-dflowfm-model-files.md)): use it for UGRID products of Koga or drop it.
  5. D-Flow FM has no command; Koga uses the library. A `model build` for D-Flow FM
     comes when a person needs one.
  6. Nogat registry (plan step N): Hydraulik provides `hydraulik-boundary/1`; its branch
     is `develop` since the merge of `feature/sfincs-swmm`.
  7. `write_model` builds every mesh itself; a mesh file made elsewhere ([ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md), option
     E) is not taken, and [ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md) left it so (2026-12-11): the lagoon scripts that
     replaced `build_mesh` needed holes, which ADR-0017 gave. Say whether Koga needs one.

### Decided

Author's decisions of 2026-11-09 unless noted.

- **SFINCS only as the user's own build** (the author, 2026-12-13: „Hydraulik całkowicie
  odchodzi od gotowych obrazów, będziemy pracować tylko na skompilowanych wersjach
  SFINCS”): [ADR-0019](decisions/0019-sfincs-only-own-build.md). No image, no downloaded binary, no `docker pull` hint; the recipe
  `build-sfincs.sh` ships in the package. It also answers the earlier question whether
  CI may pull `deltares/sfincs-cpu`: no, a live workflow builds SFINCS with the recipe.
- **A models root, never written on its own** (plan `2026-12-13-hydraulik-0.2.0`, answer
  B1, `hydraulik-config/1` kept): [ADR-0020](decisions/0020-models-root.md). `HYDRAULIK_ROOT`, `[hydraulik] root`, default
  `<data_dir>/models`; `config show` reports it as `store`; `--output-dir` stays required,
  no `--root`, no marker.
- **Road data source in the README.** BDOT10k of GUGiK, not OpenStreetMap (Hydraulik
  reads no OpenStreetMap data): done on 2026-11-09 (`d9d8536`).
- **The integration plan and the SWMM coupling.** The coordinator, the author's delegate,
  on 2026-10-24: the plan is approved (`Approved:` line, [ADR-0001](decisions/0001-plain-output-only.md) to [ADR-0004](decisions/0004-own-regular-grid-writer.md) accepted);
  the SWMM coupling stays optional (`SCOPE.md` keeps the 1D sewer out of the MVP): Q1 closed.
