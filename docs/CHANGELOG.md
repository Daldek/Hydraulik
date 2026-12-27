# Changelog

All notable changes to Hydraulik are recorded here. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) and the project
follows [Semantic Versioning](https://semver.org/).

## [0.4.0] - 2026-12-27

### Fixed: the source of files as published

- A model, a run and a map made from sheets that Kartograf only downloaded say „dane przetworzone”. Kartograf 0.18 writes „pliki w
  postaci opublikowanej przez GUGiK, bez zmian” beside such sheets, a line that is true of the sheets alone; `terrain download` keeps it.

### Added: the form of a GeoTIFF is named

- Every GeoTIFF Hydraulik writes holds the id of its form in the tag `hydraulik_schema`, `hydraulik-raster/1` (Nogat DAT-6.4). No value
  changes. The files of `model build` and `results export` have another SHA-256 in the result, so their `computation_version` is 11 and 5.

### Fixed: files of a boundary condition and of the terrain

- A CSV of a series may have a column without a name, which was read as the height system, and empty flags.

### Fixed: `numerical_spike` of `model couple`

- With an exchange interval above 10 s a head of one interval no longer passes for one that held (`formula_version` 2).

### The Polish messages

- More errors say in Polish what to do, as their English hints do; a list is „rozdzielone przecinkami” and no longer „po przecinku”
  (which reads as decimals); one thing has one name: a station, the edge with a given water level, the file of a boundary condition.
- `engine_timeout` in Polish named SFINCS for D-Flow FM too; it says „silnik” and both settings.

### Added: the inputs of `model build` as Kartograf writes them

- `model build --landcover-file` takes several BDOT10k packages, one of each county: a domain across the border of two counties
  could not be covered, since `terrain download` writes a file for each. The result names them in `landcover.paths`.
- An ASC sheet of the terrain without a coordinate system is refused with the way to give it one: `kartograf elevation download
  --prj` writes `<sheet>.prj` beside it, and `--dem-file` takes the sheet then.

### Changed: the present field names are written

- **The present field names of Nogat's data model are written** (DAT §10,
  [ADR-0027](decisions/0027-the-present-field-names-are-written.md)); the old ones are gone
  from the results and the schemas. Read the new field first and the old one of a stored
  result after it:

  | Before | Now | Where |
  |---|---|---|
  | `peak_exchange_m3s`, `peak_return_m3s` | `peak_exchange_m3_per_s`, `peak_return_m3_per_s` | `model couple` |
  | `exchange_m3s`, `spill_m3s` | `exchange_m3_per_s`, `spill_m3_per_s` | the columns of `hydraulik_coupling.csv` |
  | `peak_inflow_m3s`, `peak_flooding_m3s`, `peak_flow_m3s`, `peak_velocity_ms` | `peak_inflow_m3_per_s`, `peak_flooding_m3_per_s`, `peak_flow_m3_per_s`, `peak_velocity_m_per_s` | `swmm run`, `model couple` |
  | `flooding_hours`, `surcharged_hours` | `flooding_h`, `surcharged_h` | `swmm run`, `model couple` |
  | `max_velocity_ms` | `max_velocity_m_per_s` | `results read`, `model run`, `model couple` |
  | `peak_intensity_mm_h` | `peak_intensity_mm_per_h` | `rainfall build`, `model build` |
  | `datum` (`name`, `epoch`) | `vertical_crs`, `vertical_epoch` | `boundary build`, `boundary read`, `model build` |
  | attributes `datum_name`, `datum_epoch` | `vertical_crs`, `vertical_epoch` | the file `hydraulik-boundary/1` |
  | an epoch as a text, `"2000.0"` | a number, `2000.0`; a span of years stays a text, `"1986-2005"` | the same |
  | `provenance.producer`, `provenance.version` | `provenance.producer.tool`, `provenance.producer.version` | the same; `provenance.computation` names the command |

  A system of heights that DAT-5.2 lists is written by its key (`EPSG:9651` for
  `PL-EVRF2007-NH`). The rain table and the table of the stations end their lines with
  CRLF (DAT-6.2). `computation_version` rises for the nine commands that write them; no
  computed value changes.

### Added

- **Cross-sections and output intervals.** `model build --cross-sections-file` takes lines
  with a column `name`; SFINCS writes the discharge through each, `results read`, `model run`
  and `model couple` give its extremes in `cross_sections`, and `results export --variable
  cross_sections` writes the series. `--map-interval-min` and `--maxima-interval-min` write
  maps in between, and `--series-interval-s` sets the time between two values at the
  stations and the cross-sections. An interval shorter than half a minute shortens the
  time step of SFINCS (`dtmax`), which writes once a step at most. The result of `model
  build` has `cross_sections` and `output`.
- **The highest water level** beside the maximum depth: `depth.max_depth_water_level_m` in
  `results read`, `model run` and `model couple` is that of the deepest cell, and `results
  export --variable max_water_level` maps it, in metres above the datum of the terrain.

### Fixed

- `model couple` on a map without the sum of rain (`storecumprcp = 0`) raises `no_rain_output` alone, not also a residual of a balance that
  lacks the rain; the warning that `[SUBCATCHMENTS]` count the rain twice comes only with a model that has rain; the Polish notice of a forced
  boundary names what forces it.
- `terrain download`: the notices of Hydraulik itself (`from_store`, `terrain_in_sheets`) keep their Polish text and are not told as
  Kartograf's. The sheets of 1 m come also after a file of the store proved broken, and `terrain_in_sheets` only when sheets came.
- `commands guide --inject` keeps the mode of the file, which became 0600, and leaves no `.inject-*` file after an error. The refusals of
  `model build` name `water_level_edge_file`; the plan of `results export` of a table names the file it reads.
- `rainfall build` writes times that `model build` reads for every step. With a step such as
  1/3 min they had six digits, and the table was refused as irregular.
- `model couple` warns (`nodes_on_outflow`) of nodes on outflow cells of the model: SFINCS
  keeps those cells dry, so what floods out of such a node leaves the model at once. It
  counted as outflow, and the map stayed dry without a word.
- `model couple` warns (`inflow_ends_above_zero`) when the run goes on after an inflow whose
  last discharge is above 1 % of its peak: nothing enters the network from then on.
- `model couple` warns (`swmm_start_differs`) when your SWMM input brings water of its own and
  starts at another time than a SFINCS model with boundaries: both run from their own start.
- **`model couple` measures the unit of `qext`** of the SFINCS library before the run.
  Without `sfincs.qext_unit` it assumed m3/s, and with SFINCS v2.4.1, the release of the
  recipe, the exchange was wrong by the area of a cell; only the balance showed it. A
  setting that names another unit than the measured one is refused (`qext_unit_mismatch`).
- **A closed terminal left SFINCS running** and its staging directory behind: `hydraulik`
  died of SIGHUP and the engine went on. It now stops the engine and cleans up, as for
  SIGTERM; a command under `nohup` still outlives its terminal.

## [0.3.0] - 2026-12-26

### The grid of the downloaded terrain

- A cutout of Kartograf's store that does not say its grid is downloaded again (`store_grid_unknown`).

### Changed

- **BREAKING: the names that the convention of the command line replaced are gone** (the
  table of `--dem` and `--dem-file` under 0.2.0), on the command line and in Python, with
  `hydraulik.check_engines`. **Migration:** write the present names, which 0.2.0 to 0.2.2
  take too; each use of an old one named the new one there (`deprecated`).
- **Files are read under the old and the present field names** of Nogat's data model
  (DAT §10); nothing is written under a new name yet. A hydrograph has `discharge_m3s` or
  `discharge_m3_per_s`; a series, a shift and a boundary file name the system of heights
  as `vertical_crs` with `vertical_epoch` or as before; a PMAXTP document may have its
  older names of the point. The schemas of the results name both forms, the old ones
  `deprecated`. Two names of one field with different values are refused
  (`names_disagree`), and an epoch may be a number (`2000.0`).
- **Systems of heights are compared by their key** (DAT-5.2): `PL-EVRF2007-NH` is
  `EPSG:9651`, and both spellings of `BSCD2000(…)` are `BSCD2000`.
- **A daily value stands in the middle of its day** (DAT-3.3): a series that declares an
  `interval` is placed there; without one it stays at noon UTC, as before. Where the meaning changed (`periods`),
  each date has the interval of its own period.
- A time without a zone has the reason `time_without_zone` (before `invalid_time`, or
  `invalid_series` in a JSON series); in a CSV series it is read as UTC with the notice
  `assumed_utc` (DAT-3.2).
- **`terrain download` looks into Kartograf's store first** (DAT-9.2,
  [ADR-0026](decisions/0026-the-store-of-kartograf-first.md)): what it has is copied, with
  the notice `from_store`, and only the rest is downloaded.
- A number that is not finite is `null` in every JSON document (DAT-6.3).
- `computation_version` rises for `model build` (8), `model couple` (9), `rainfall build` and
  `swmm run` (5), `boundary build` (4), `boundary read` and `terrain download` (3): each now
  reads what it refused or passed over. The recorded results stay the same.

## [0.2.2] - 2026-12-26

**Who has to act:** those who installed Hydraulik with the extra `swmm` alone, where `swmm run` did not work: install this release and run
it again. With the extra `model`, `sfincs`, `rainfall`, `dflowfm` or `all` it worked. No result changes.

### Fixed

- **`swmm run` works with the extra `swmm` alone.** The extra did not bring NumPy, so a run ended with `ModuleNotFoundError`
  (`internal_error`, exit code 1), with `--inp-file` after SWMM had written its files, and with `--network-file` before it started, also with
  `--check`. The extra installs NumPy now. **Releases 0.2.0 and 0.2.1 are affected.**
- `swmm run --network-file --check` needs no extra: it names the missing `pyswmm` in `blockers`, as with `--inp-file`.
- `swmm run --inp-file` refuses an inflow at a node that the file does not have (`unknown_node`) with `--check` too, and before SWMM starts.
  The plan passed it, and the run left an empty output directory.

## [0.2.1] - 2026-12-26

**Who has to build and run again:** only those with a model whose boundary file another program wrote, or whose terrain has NaN as its
nodata, when 0.2.1 refuses that file. Correct the file first. Every other model and result stays as it is.

### Fixed: files of a boundary condition and of the terrain

- **A `hydraulik-boundary/1` file with a place without a coordinate is refused.** The fill value of NetCDF was taken for the coordinate. So is
  one whose `x` and `y` are in degrees while its CRS is in metres, or the reverse, and one whose `amplitude`, `phase` or `mean_level` have
  their dimensions in another order: with as many stations as constituents the amplitudes changed places. **Releases up to 0.2.0 are
  affected**, with files that other programs wrote only: build and run again a model whose boundary came from such a file, if it is
  refused now. Files that Hydraulik wrote are read as before.
- A `hydraulik-boundary/1` file that cannot be read is always named in the refusal.
- A terrain whose nodata is NaN and that still holds the number of a gap (-9999) is refused as `nodata_undeclared`, as one without a nodata
  value is. Averaged on larger cells it gave pits. Build such a model again after declaring the value.
- A terrain in a metric CRS whose definition writes the unit as `m`, `metres` or `meters` is accepted.
- No `computation_version` changes: what is read gives the numbers it gave.

## [0.2.0] - 2026-12-25

### Fixed: the spill of `model couple`

- **`spill` of a node counts what the node gave the surface.** In the mode `coordinator` it was always 0 and `sustained` false, whatever
  the manhole spilled; 20 s of 0.15 m³/s are 3 m³ now. In `swmm_flooding` the volume took the exchange interval instead of the steps SFINCS
  took, so `total_m3` differed from `returned_m3`. The water exchanged and the balance were right. Release 0.1.0 is affected.
- Water taken back from a cell that got more than SWMM had flooded (SFINCS steps past the end of an interval) is limited to what the cell
  holds, and the rest stays pending. SFINCS keeps a cell at its bed and would create the missing water, which the balance showed as an error.
- `computation_version` 8 of `model couple`.

### The grid of the downloaded terrain

- **`terrain download` gives a terrain of 1 m where the newest edition has 5 m**: Kartograf 0.15.4 refuses the cutout there, which is so in
  about half of the country, and the newest 1 m edition comes in ASC sheets, each with a `.prj`, and the warning `terrain_in_sheets`.
- **A terrain downloaded before may be a 5 m one on cells of 1 m**, with cells of 0 m where two editions meet: the CHANGELOG of Kartograf 0.15.4
  has the command that finds such files.

### Documentation

- USAGE says what the wet/dry threshold of 5 cm does to a rain on the grid: the first 50 mm
  that do not infiltrate stay in their cell, so a rain of 40 mm floods nothing. It said so
  only of „a light rain” of 5 mm. The first example of USAGE and of the README is a rain of
  60 mm: with the 40 mm it had (in 0.1.0 too) the map came out dry on any terrain.

### Added

- The help is in Polish by default and in English with `--lang en`: the texts of every
  command, option and value, with examples last. `commands schema` carries the Polish
  text of each option in `i18n.pl`, and `format: date-time` for `--start` and `--end`.
- `tests/contract/test_cli_convention.py` runs the checks of Nogat's reference module
  `nogat_cli.py` on the program (AGI-3.21).
- The interface snapshot `interface/` (Nogat AGI-4.5): the catalog `catalog.json`, the
  command line `cli.json`, the library `library.json` (`hydraulik.__all__`), the
  settings at their defaults `config.json`, the error codes `errors.json` and
  `calls.json`, the calls of Kartograf's and Hydrolog's programs Hydraulik depends on
  (the `kartograf` commands of `terrain download` with the options it passes, and the
  `hydrolog precip hyetograph` and `route network` whose results it reads);
  `mcp.json`, `openapi.json` and `routes.json` are absent (no MCP or HTTP server).
  `uv run scripts/generate_interface.py` writes it with a copy of Nogat's
  `nogat_interface.py`, and `tests/contract/test_interface_snapshot.py` fails while it
  is stale.
- Every command declares its `computation_version`: `model build` and `model couple` 7,
  `model run`, `results read`, `rainfall build` and `swmm run` 4, `boundary build` 3,
  `terrain download`, `boundary read` and `results export` 2, see Changed and Fixed;
  `commands list`, `commands schema` and every result envelope publish it (Nogat
  AGI-2.2, AGI-4.2, CMP-2.9).
- The recipe that builds SFINCS from its GPL source, `hydraulik/_data/sfincs/build-sfincs.sh`
  with `NOTES.txt` ([ADR-0019](decisions/0019-sfincs-only-own-build.md)): `--prefix DIR` (required), `--tag` (default v2.4.1, commit
  `850d3535`; another tag is resolved with `git ls-remote` when the build starts), `--jobs`
  and `--check`, which prints every step and runs nothing. It checks gfortran, gcc, make,
  the autotools, pkg-config, git, curl and netCDF-C, the free disk and the memory, builds
  netCDF-Fortran 4.6.1 into the prefix, compiles SFINCS with OpenMP, `--disable-openacc`
  and `--enable-shared` (`make` with one job) into `DIR/bin/sfincs` and
  `DIR/lib/libsfincs.so`, checks both, and records the build in `DIR/share/hydraulik/`.
  `hydraulik.engines.detect.sfincs_recipe_dir()` returns its directory and the hint of
  `engines list` names it. You run it; Hydraulik never does.
- Without `sfincs.library`, the SFINCS library of `model couple` is the one beside the
  SFINCS executable (`<prefix>/lib/libsfincs.so`, as `make install` and the recipe lay it
  out; a link to the executable is followed); `engines list` reports it with `via`
  `executable`.
- A contract test holds every `commands schema --command <name> --json` answer and the
  `commands list --json` answer to 20,000 characters, as the CLI prints them, and names
  the command and its size when one is over (Nogat AGI-1.5, DOC-1.7).
- A models root ([ADR-0020](decisions/0020-models-root.md)): the settings `data_dir` (shared: `HYDRAULIK_DATA_DIR`,
  `NOGAT_DATA_DIR`, `[hydraulik] data_dir`, `[nogat] data_dir`, default the user data
  folder of `nogat`) and `root` (`HYDRAULIK_ROOT`, `[hydraulik] root`, default
  `<data_dir>/models`), `~` expanded in both. `config show` reports the root as `store`,
  `{root, source, name, exists, size_bytes}` (`source` `default`, `env` or `file`; `name`
  the variable or the table; `size_bytes` counts a hard-linked file once and is `null`
  while the root is missing), the form `nogat doctor` reads (Nogat DEV-18.2, DEV-18.6,
  DEV-18.7). `hydraulik-config/1` keeps its number: `store` widens from `null` to the
  object. No command writes to the root on its own: `--output-dir` stays required, and
  the usage guide shows `-o "$(hydraulik config show --json | jq -r .result.store.root)/<name>"`.
- `model build` carries on the lines of Nogat DEV §20 of all its inputs: the
  `ATTRIBUTION.txt` beside each path input (every `--dem-file`, `--geometry`,
  `--manning-file`, `--curve-number-file`, `--retention-file`, `--landcover-file`,
  `--hsg-file`, `--outlet-file`, `--water-level-edge-file`, `--observation-points-file`) and the GeoTIFF tags
  `attribution` and `terms_notice` of a raster join those of the rain table and the
  boundary files in the model's `ATTRIBUTION.txt` and result. A model of the data of
  `terrain download` carries G (GUGiK) and SG (ISRIC SoilGrids), and `model run`, `model
  couple` and `results` carry them on (DEV-20.9, DEV-20.10;
  [ADR-0012](decisions/0012-provider-attribution.md), amendment of 2026-12-13). A raster
  you derived without copying its `ATTRIBUTION.txt` carries no lines.
- `hydraulik-terrain/1` has the optional fields `attribution` and `terms_notice`: the
  lines that Kartograf wrote into the `ATTRIBUTION.txt` of each product directory, merged
  (AGI-4.1; the version stays `/1`).
- The reference corpus (Nogat CMP-2.9, ECO-107): `tests/reference/` holds 95 recorded
  cases of the ten commands that compute (`terrain download` 7, `rainfall build` 16,
  `boundary build` 14, `boundary read` 6, `model build` 17, `model run` 7, `model
  couple` 6, `results read` 5, `results export` 8, `swmm run` 9), each with its inputs
  and its canonical result or error, and the gate checks them with Szkarpawa's
  `testing.corpus` through an adapter of the catalog (`tests/reference_tool.py`,
  `tests/contract/test_reference_corpus.py`). The canonical form leaves out the lines of
  DEV §20, the texts of a plan and the wall time; the cases run on the fake engines and a
  fixed clock. From now on a change of a result raises the
  command's `computation_version` and records it again in the same commit. The coupled
  runs of `model couple` and a `model run` on SFINCS v2.4.1 form a live corpus,
  `tests/reference_live/`, run by hand with `pytest -m live`.
- Szkarpawa v0.4.0 is a development dependency, pinned by its tag (REL-5.1), for the
  corpus helper.
- Specs of Hydraulik's own Tier A formulas under Nogat's computation standard
  ([ADR-0021](decisions/0021-formulas-and-reference-corpus.md), Nogat CMP §2 to §5):
  `scs_retention` and `scs_curve_number` (`hydraulik.model.scs`), `exchange_law`,
  `exchange_relaxation` and `available_water_limit` (`hydraulik.coupling.laws`) and
  `coupling_interval` (`hydraulik.coupling.scheme`), each with its equation, constants,
  ranges, sources and oracle. Their checks refuse an input outside its physical range
  (`validation_error`, `details.reason` `outside_physical_range` or
  `precondition_failed`, with `details.formula` and `details.variable` or
  `details.constraint`) and add the `warning` notice `outside_applicability` outside the
  range a source states (for example a free weir deeper than the 0.062 D that Rubinato et
  al. tested; `model couple` reports one notice per formula and subject, with the count).
  The copies `src/hydraulik/nogat_formulas.py` and `schemas/nogat/card-1.schema.json`
  come from the tag `std-1.9` (CMP-8.1).
- `docs/FORMULAS.md`, the catalogue of the formulas, and their cards `formulas/<name>.toml`
  (`card-1`), both generated from the specs by `uv run scripts/generate_formulas.py` with
  `src/hydraulik/_formula_constants.py` (CMP-2.6).
- `formula_versions` in the result envelope, right after `computation_version`: the
  `formula_version` of each formula that gave the result, by the name of its spec,
  sorted, and absent when none ran (CMP-2.8); the library's documents carry it as
  `Document.formula_versions`. Every GeoTIFF Hydraulik writes carries the same record of
  its operation in the tag `formula_versions` (compact JSON), unless it is empty.
- `rainfall build` passes on the `formula_version` that Hydrolog reports for each
  hyetograph it runs, in `formula_versions` under `hydrolog.<spec name>` (for example
  `hydrolog.beta_hyetograph`); a hyetograph read from Hydrolog's document is not
  recorded (Nogat CMP-2.8).
- The computations delegated to engines and libraries (Nogat CMP-1.2) in
  `hydraulik._formulas.DELEGATED` and in `docs/FORMULAS.md`: SFINCS v2.4.1, SWMM of
  pyswmm, D-Flow FM DIMRset_2027.01, GDAL through rasterio, pyproj, Shapely and
  GeoPandas, MeshKernel, HYDROLIB-core and netCDF4, each with its version range, the
  locked version and one smoke case with a known answer, held by a test.
- Hypothesis and mutmut in the `dev` group, at the versions of Nogat's release set
  (`hypothesis>=6.170.15`, `mutmut>=3.8.1`), and the pytest marker `formula`.
- The Tier B tables of the units, the rain, the hydrographs and PMAXTP in
  `docs/FORMULAS.md` (Nogat CMP-2.2, [ADR-0021](decisions/0021-formulas-and-reference-corpus.md)): 23 rows with their
  definitions, conventions, sources and exact constants, among them minutes to seconds,
  the mm/h of the heaviest step, 25.4 mm per inch, `qext` in m3/s per cell or m/s, the CF
  time units and D-Flow FM's `Tunit` and `Tzone`, SWMM's node area of 12.566 ft2 given
  as 1.167 m2, the precipitation breakpoints and their flat end, the depth SFINCS
  integrates, the length of a run, the hydrograph between and outside its records, its
  trapezoid volume, the inflow at the middle of a SWMM stride, and the PMAXTP quantile,
  curve and keys. `hydraulik._formula_constants` also holds the constants of the Tier B
  rows; `RainTable.step_s` and `hydraulik.engines.swmm.run.stride_inflow_m3s` are new.
- The Tier B tables (`TIER_B`, Nogat CMP-2.2) of the time axis of the boundaries, the
  datum shifts, the grid and its cells, the balances and depth statistics, the
  conventions of the SFINCS, D-Flow FM and SWMM results read, the D-Flow FM model files
  and `Inlet.scaled`, each row with its definition, convention, source and constants, in
  the section "Tier B" of `docs/FORMULAS.md`
  ([ADR-0021](decisions/0021-formulas-and-reference-corpus.md)).
- Mutation testing of the Tier A formula modules (`model/scs.py`, `coupling/laws.py`,
  `coupling/scheme.py`) with mutmut, outside the gate (Nogat CMP-7.1): `[tool.mutmut]`
  runs their `formula` tests with the Hypothesis profile `gate`, and
  `uv run scripts/mutation_scores.py` summarises a run per module, exits 1 on a
  surviving mutant and, with `--write`, records the scores that `docs/FORMULAS.md` shows
  (100 % for each module). New tests kill the mutants the first run left: the bound of
  the free weir's tested depth, the bounds of the precondition `normal_water`, and a
  curve number refused for its overflow without NumPy's warning; the equivalent ones
  carry `# pragma: no mutate` with the reason. The workflow
  `.github/workflows/formulas.yml`, nightly and on demand, runs the formula tests with
  the profiles `ci` and `nightly` (CMP-6.9) and the mutation run.

### Changed

- The extra `rainfall` requires Hydrolog v0.17.1, before v0.14.0
  ([ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 6). The rain tables of
  `rainfall build` are the same.
- The output for people in Polish is Polish alone: an error gives its reason, the facts of
  its `details` and what to do, a notice its message. They showed the English
  message and hint, which `--json` and the last line of stderr still carry.
- The error of an option typed under its old name has the present name in `details.option`
  (`manning_n`); `details.flag` keeps the flag as typed (`--manning`).
- `log_level` is a shared setting: `NOGAT_LOG_LEVEL` and `log_level` in `[nogat]` of
  `nogat.toml` set it too, after `HYDRAULIK_LOG_LEVEL` and `[hydraulik]` (Nogat AGI-3.18).
- **The command line follows the convention of the ecosystem's tools** (Nogat AGI §3,
  [ADR-0025](decisions/0025-command-line-convention.md)). A path that is a file ends in
  `-file`, a directory in `-dir`, and the period is `--start` and `--end`. **The old
  names go on working until 0.3.0**, on the command line and as arguments in Python: the
  result carries the notice `deprecated`, a failed run says so on stderr, and `--help`
  lists them. An option given under both names is refused (`repeated_option`).

  | Command | Old name | New name |
  |---|---|---|
  | `engines check` | `engines check`, `hydraulik.check_engines` | `engines list`, `hydraulik.list_engines` |
  | `boundary build` | `--hydrograph`, `--series`, `--harmonics`, `--datum-shift` | `--hydrograph-file`, `--series-file`, `--harmonics-file`, `--datum-shift-file` |
  | `boundary read` | `--boundary` | `--boundary-file` |
  | `model build` | `--dem`, `--rain`, `--boundary`, `--water-level-edge`, `--outlet`, `--observation-points`, `--landcover`, `--hsg`, `--classes` | the same with `-file` |
  | `model build` | `--manning-raster`, `--curve-number-raster`, `--retention-mm-raster` | `--manning-file`, `--curve-number-file`, `--retention-file` |
  | `model build` | `--manning`, `--stop` | `--manning-n`, `--end` |
  | `model run`, `model couple` | `--model` | `--model-dir` |
  | `model couple`, `swmm run` | `--network`, `--inp`, `--inflow` | `--network-file`, `--inp-file`, `--inflow-file` |
  | `rainfall build` | `--hyetograph`, `--pmaxtp` | `--hyetograph-file`, `--pmaxtp-file` |
  | `results read`, `results export` | `--run` | `--run-dir` |

  `details.option` of an error is the new name, so `computation_version` rises to 5
  (`model build`, `model couple`), 3 (`rainfall build`, `swmm run`) and 2 (`boundary
  build`); no computed value changes.
- **The command line reads and reports differently** in these points:
  - `--json` prints one line, not an indented document;
  - `hydraulik` and `hydraulik <group>` without a command print the help and exit 0;
  - an option is given in full (`--output-d` is unknown, reason `unknown_option`), and
    one of one value once (`repeated_option`; before, the last one held);
  - the general reason `usage` gives way to `unknown_command`, `unknown_option`,
    `missing_value`, `wrong_type`, `repeated_option`, `exclusive_options` and
    `unexpected_argument`, with `details.option` and, as typed, `details.flag`;
  - `-V`, `-v` and `-q` stand for `--version`, `--verbose` and `--quiet`, and
    `--verbose` with `--quiet` is refused.
- `config show` gives the origin of a setting as `source` (`option`, `env`, `file`,
  `default`) and `name` (the variable or the table, else `null`), as `store` does;
  before, both were in `source` (`env:HYDRAULIK_LANG`) (Nogat DEV-18.6).
- `terrain download` passes the CRS of the rectangle to Kartograf as `--crs` where the
  schema of the installed Kartograf has it, else as `--bbox-crs`.
- **`rainfall build` names the atlas of a PMAXTP depth.** The result has
  `depth.edition` (`1996-2025`, the years of the atlas's series) and `depth.fetched_at`,
  as Obserwator 3.12.1 writes them into the document of `pmaxtp fetch --json`; the plan
  of `--check` names the edition too. IMGW-PIB replaced the atlas in 2026 and its depths
  differ from those of 1986-2015. A document without an edition is read as before, with
  both fields `null` and the warning `pmaxtp_edition_unknown`. The depths, the rain
  tables and the models of a document do not change. `computation_version` of
  `rainfall build` is 2.
- **The curve numbers are those of Hydrograf** ([ADR-0022](decisions/0022-one-rule-of-soil-group-and-curve-number.md)): `model build --landcover-file` takes
  Hydrolog's table of the land cover classes of BDOT10k, a copy with its version
  (`landcover.table.cover_cn_version`). On soil group B arable land goes from 81 to 75,
  grass 69 to 58, shrubs 56 to 58, orchards 65 to 58, single-family housing 75 to 72, the
  strips of roads and railways (PTKM) 98 to 89, gravel surfaces 85 to 82, unused land and
  dumps 86 to 69 and land under technical devices 88 to 69. The classes `wasteland`,
  `technical` and `road_strip` are new, and `barren` holds pits and spoil heaps only: a
  `--classes-file` file that gave them values is to be checked. Manning `n` does not change. A
  feature without its kind takes the row of its layer; it was not painted before. A layer
  without the whole column (`RODZAJ`, `MATERIALNAWIERZCHNI`), as in a GeoPackage another
  program has written, is painted so too, with the warning `landcover_attribute_missing`
  and an entry of `landcover.unmapped` whose `value` is `null`.
- **The soil under a mapped wetland is group D** (`OT_OIMK_A`), over `--hsg-file` and
  `--default-hsg`; `infiltration.hsg.wetland_cells` and the notice `hsg_wetlands` say how
  many cells.
- **`terrain download` fetches the soil groups of the least permeable layer of 0 to 100 cm**,
  not of the topsoil (0 to 5 cm). Fetch the soil raster again for a new model.
- **BREAKING: a terrain in a projection that distorts areas by more than 1 %, such as
  EPSG:3857, is refused** (`unsupported`, reason `area_distorted`; [ADR-0023](decisions/0023-refuse-a-projection-that-distorts-areas.md)), in `model build`
  and in D-Flow FM models: in Poland such a model had 2.5 times the rain. **Migration:**
  `gdalwarp -t_srs EPSG:2180 -r bilinear in.tif out.tif`. `grid.area_basis` of `model build`
  and of the results says that every area is the projection's; `model build` gives
  `area_scale_min` and `area_scale_max`, the areas of the grid over the true ones.
- Install commands are exact (Nogat REL-5.1): the hint for a missing extra gives the Git
  address with the release tag of the running version, or with the installed commit of a
  development version (`uv sync --all-extras` in a checkout), and `AGENTS.md` names the
  tag. The extra `rainfall` requires Hydrolog by address at the same tag as before, so
  pip installs it too
  ([ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 5).
  `tests/contract/test_install_commands.py` reads every install command.
- [ADR-0019](decisions/0019-sfincs-only-own-build.md) now permits a SFINCS
  image built by a recipe from the GPL sources at the first rented computation,
  not before; anyone given the image must be offered the corresponding GPL
  sources. Container execution is not yet implemented.

- The working documents (progress note, plans) are kept outside the repository and the
  documentation is neutral (Nogat ECO-116, DOC-1.9).
- `develop` carries the development version `0.2.0.dev0` (Nogat REL-1.1).
- The class tables, the values of the cells and the thresholds are Tier A specs with
  the status `unreferenced` until their values are set
  ([ADR-0021](decisions/0021-formulas-and-reference-corpus.md), Nogat CMP-5.1): the
  result of `model build` with `--landcover-file`, of `model run`, `results read` and
  `model couple` (the flags of the balance, the diagnostics of the nodes) and of `swmm
  run` (the continuity error) carries the `info` notice `unreferenced_formula` once per
  formula it depends on, and `formula_versions` lists those formulas. No value changes.
- The notices `unreferenced_formula` change the canonical results of the reference
  corpus (CMP-2.9), so five `computation_version`s rise: `model build` to 3 (its three
  cases with `--landcover-file` carry the notices, and the check rasters
  `hydraulik_manning.tif` and `hydraulik_curve-number.tif` differ in their tag
  `formula_versions`; the values of `sfincs.man` and `sfincs.scs` keep their bits),
  `model couple` to 3 (the five coupled runs of the live corpus carry the notices of the
  diagnostics and the flags), and `model run`, `results read` and `swmm run` to 2 (the
  notices of the balance, rain, time and continuity checks).
- The sums of the balances are exact (`math.fsum`, Nogat CMP-3.6): the totals of a
  coupled run over its nodes, the three residuals of the coupled balance, the residual of
  the surface balance, the outfall flow and the stored volume of the SWMM network and the
  initial level of a D-Flow FM model; a result can differ in its last digits. The
  conversions of minutes, hours and millimetres in the period of a model, the length of
  `swmm run`, the daily value of a series and the rain of the surface balance go through
  the units table of `nogat_formulas` (CMP-4.3), which gives the same numbers.
- **Breaking:** `commands list` returns the summary of the catalog,
  `hydraulik-command-list/1` (per command its name, operation id, summary, `read_only`,
  effects, plan command and computation version), instead of the whole catalog
  `hydraulik-commands/1`, and `hydraulik.list_commands()` returns the new
  `CommandListDocument` (AGI-2.4, AGI-1.5: the answer was 104 kB). Migration: read the
  options, rules, examples and errors of a command with `commands schema --command
  '<group> <verb>'` or `hydraulik.command_schema(name)`.
- The copies in `schemas/nogat/` come from the tag `std-1.9` of Nogat (standard 1.9)
  and include `command-list-1.schema.json`; `hydraulik._errors` is regenerated:
  `STANDARD_VERSION` is `1.9` and `not_found`, `conflict` and `forbidden` have the
  registry's wider meanings, with the same codes (ERR-3, AGI-4.1).
- CI runs the gate on Windows as reported, not blocking (DEV-7.7, ECO-097).
- **Breaking:** Hydraulik runs only a SFINCS that you compiled from the GPL source
  ([ADR-0019](decisions/0019-sfincs-only-own-build.md), decided 2026-12-13): `sfincs.exe` (`HYDRAULIK_SFINCS_EXE`)
  or `sfincs` on `PATH`, never a ready-made image or binary of Deltares or anyone else.
  A missing SFINCS has one hint, the recipe; the download address and `docker pull` are
  gone. `model run` starts the executable itself and the `engine.kind` of
  `hydraulik-run/1` is always `exe`; `SfincsInstall` is `(command, version)` and
  `SfincsRunInfo` is `(returncode, elapsed_s, log_tail)`. Migration: run the command that
  `hydraulik engines list` prints, `bash <recipe>/build-sfincs.sh --prefix
  ~/opt/sfincs-v2.4.1` (a few minutes); set `HYDRAULIK_SFINCS_EXE` (or `sfincs.exe` of
  `nogat.toml`) to `~/opt/sfincs-v2.4.1/bin/sfincs`, where the coupling also finds its
  library, and keep `HYDRAULIK_SFINCS_QEXT_UNIT=ms` for v2.4.1; remove `sfincs.image`
  from `[hydraulik]` of `nogat.toml`, which is now refused as an unknown setting
  (`validation_error`, reason `unknown_setting`), and unset `HYDRAULIK_SFINCS_IMAGE`,
  which is no longer read.
- **Breaking:** Hydraulik's own files carry its name (Nogat DEV-19.21): `model couple`
  writes the exchange of every node as `hydraulik_coupling.csv` instead of `coupling.csv`,
  and `model build` writes its check rasters as `hydraulik_manning.tif` and
  `hydraulik_curve-number.tif` instead of `manning.tif` and `curve_number.tif`
  ([ADR-0008](decisions/0008-land-cover-options-of-model-build.md), erratum 1). The engine files (`sfincs.inp` and the files it names,
  `sfincs_map.nc`, `sfincs_his.nc`, `sfincs.log`, `network.inp`, `network.rpt`) keep
  their names. The writer deletes nothing, so a file of an earlier version stays in a
  reused output directory; the new `info` notice `old_file_name` names it with its new
  name. Migration: read `hydraulik_coupling.csv`, `hydraulik_manning.tif` and
  `hydraulik_curve-number.tif`; an old file in a reused directory is stale, the notice
  names it, and you may delete it.
- The catalog texts of `model build` are shorter: the description says what the command
  does, when to use it and its limits, and points to `docs/USAGE.md` §5 and
  `docs/LAND_COVER.md`; each option is one sentence with its unit; the rules keep what no
  option says. `commands schema --command 'model build' --json` prints about 17,600
  characters instead of 23,064 (AGI-1.5).
- `hydraulik.attribution` takes every line from the whole table of Nogat DEV §20 of
  standard 1.9, copied byte for byte into `hydraulik/_data/provider_lines.json` (24 rows
  and the terms lines RD, RH, RK, RE, RW; DEV-20.4). Merged lines follow the order of the
  table, a line of a provider it does not hold after them; the lines of one row whose
  only values are products, years and days (G, Z, W, MM, RC, VZ, GU) become one line, so
  one G names „NMT, BDOT10k” with the years and days of both; an old CP „Dane ČHMÚ
  zostały przetworzone (…)” becomes the canonical CP, and an L of standards 1.2 to 1.5
  keeps the place of L as it was read.
- `sources[].attribution` of `hydraulik-terrain/1` takes a new value: the product's line
  of DEV §20 (G or SG) as Kartograf wrote it, instead of Hydraulik's own text (ECO-085).
  The notice `attribution` of `terrain download` („plain files carry no licence sidecar
  …”) is gone.
- `model build` computes a curve number below 30 instead of refusing it: the spec
  `scs_retention` refuses only a curve number outside its physical range (0, 100], and
  below 40, where TR-55 (p. 2-11) asks for another procedure, it adds the notice
  `outside_applicability` (`details.variable` `curve_number`, the count of the cells and
  the first value). The curve number is never replaced by 30, nor clipped.
- **Breaking:** a curve number or a retention outside its physical range is
  `validation_error` with `details.reason` `outside_physical_range` (CMP-3.1),
  `details.formula` (`scs_retention`, `scs_curve_number`) and `details.variable`
  (`curve_number`, `retention_mm`). A curve number above 100, or of 0 and below, was
  `validation_error` `out_of_range` with `details.option`; a negative retention of
  `--retention-file` was `data_error` (exit 7) with the reason `invalid_retention`,
  which is gone. The relaxation and the inlet of the coupler are refused the same way
  (the catalog's own option ranges, which `model couple` checks first, are unchanged).
  Migration: match `outside_physical_range` and read the input from `details.variable`
  where you matched `invalid_retention` or `out_of_range` of a curve number; a negative
  retention now exits with 2, not 7.
- The exchange law of `model couple` uses the standard acceleration of free fall,
  g = 9.806 65 m/s2 (NIST SP 811), instead of 9.81: at the same levels every exchanged
  discharge is about 0.017 % smaller, which changes the exchange of a coupled run by
  about as much.
- The coupler adds the volumes of its intervals with `math.fsum` (CMP-3.6).
- `computation_version` 2 for `model build` and `model couple`, whose results the specs
  change (the reference corpus, CMP-2.9). `model build`: the check rasters
  `hydraulik_manning.tif` and `hydraulik_curve-number.tif` of a build from `--landcover-file`
  with soil groups carry the tag `formula_versions`, so their content differs (the values
  of `sfincs.scs` keep their bits). `model couple`: g = 9.806 65 m/s2 and the sums by
  `math.fsum` change every coupled run, and water deeper over a manhole than the free
  weir was tested for adds the notice `outside_applicability`; in the live corpus (all
  five runs have that notice) the exchanged and flooded volumes move by 0.005 % to
  0.08 % and the balance errors by up to 4 % of their value.
- The total depth of a rain table (`total_mm` of `rainfall build` and `model build`),
  the volume of an inflow hydrograph (`swmm run`, `model couple`) and the depth of a
  `sfincs.precip` file (the rain check of `model run` and `model couple`) are correctly
  rounded sums (`math.fsum`, CMP-3.6); a long series can differ from 0.1.0 in its last
  digits.
- `engines list` tells a person who reads Polish in Polish what was found and what to do; the
  JSON document is the same.

### Fixed

- The words of `--default-hsg` of `model build` follow Hydrolog's table of the soil textures
  ([ADR-0088](https://github.com/Daldek/Hydrolog/blob/develop/docs/decisions/0088-loam-silt-loam-and-silt-are-soil-group-c.md)): loam,
  silt loam and silt are group C, sandy loam is B. They named loam and silt loam as B.
- An output directory in Obserwator's data root (`obserwator-data.json`) or in a store of Koga
  (`koga-store.json`) is refused, like one in a store of Kartograf (Nogat DEV-19.12).
- `rainfall build --probability-percent` takes every probability of the PMAXTP document,
  also those below 1 % (0.5, 0.2, 0.1 and less). It took whole numbers only, so the rain of
  a flood of 0.2 % (once in 500 years) had to be typed by hand, without its attribution.
- A run in which no cell reached the wet/dry threshold is a warning (`no_flooding`), which
  names the threshold and the water held under it. It was an `info`, „there is nothing to
  map”: a rain of 60 mm that leaves 30,000 m³ on a steep catchment and nothing at its outlet
  read like a storm without a flood.

These faults gave a wrong result without a word; all of them are in 0.1.0.

- **A terrain below 0 m started under water.** SFINCS fills every cell up to `zsini`, 0 m
  when `sfincs.inp` does not name it, and `model build` did not: a polder at -3 m had 3 m
  of water before the rain. A model without a water level now starts dry (`zsini` below
  the lowest cell); above 0 m its files are the same as before. A model with a water level
  starts at the first level of its boundary where the sea reaches from the edge, and dry
  elsewhere, behind a dike too (`sfincs.rst`, `boundary.initial_level`, notice
  `initial_level`); it started at 0 m. Build a model of a coast again.
- **`results read`, `results export` and `model run` took the maximum depth and velocity of
  the last interval** of a model whose `dtmaxout` is shorter than the run, not of the
  whole run. A model of `model build` has one interval, so its results do not change.
- **The unit, the scale and the offset of a raster were ignored.** `model build` applies
  the scale and the offset of a band, converts an elevation and a retention from the unit
  of length the band declares (notice `unit_converted`), refuses the unit of another
  quantity (`unit_mismatch`) and says when it does not know one (`unit_not_read`). A
  terrain in centimetres was read as metres.
- **Elevation rasters of two systems of heights were joined**, which differ by decimetres.
  `model build` refuses them when their CRS names it (`EPSG:2180+9651`), and a raster in
  another system than `--datum-name` (`datum_mismatch`). It takes a first raster whose CRS
  names its heights, which it refused.
- `model build` warns of a water-level point further from the model than the diagonal of its
  grid (`boundary_points_far`), such as one with swapped coordinates; SFINCS takes the
  nearest points whatever their distance.
- `model build` refuses an elevation raster with the code of a gap that it does not
  declare (`nodata_undeclared`), such as -9999, which became the bed, and a
  `--manning-file` with a cell outside the range of `--manning-n`, 0.001 to 1
  (`out_of_range`), such as a Strickler coefficient.
- **A boundary file in other units than the contract is refused** (`invalid_boundary`): a
  water level with `units = "cm"` was read as metres, a discharge in l/s as m3/s.
- **A table with decimal commas is refused.** In the rain, hydrograph, station and network
  tables and in Obserwator's CSV series `5,1,5` was read as 5 and 1. A network table with
  an optional column under another name (`length`, `length_km` for `length_m`) is refused
  too; it was run on the default.
- **`model couple --inp-file` lost the inflows of your SWMM input that have dates**, since
  it moved the start of the run to 2000-01-01. The input keeps its own start. The water it
  brings itself is in `balance.network_inflow_m3`, with the notice `network_own_inflow`;
  the balance left it out. An input with `[SUBCATCHMENTS]` is a warning
  (`swmm_subcatchments`). `swmm run` names the dry weather flow and the runoff that
  `external_inflow_m3` does not hold (`other_inflow`).
- `model run` and `model couple` refuse an `--output-dir` below the model directory
  (`output_inside_model`): the run copied that directory into itself until the path was
  too long.
- `rainfall build` reads a duration of a PMAXTP document written `15.0` as 15 minutes, not
  150. The times of `hydraulik_coupling.csv` and of the exported station series keep every
  second beyond 1,000,000 s.
  `hydraulik.engines.swmm.report.routing_continuity_error_percent` gives the error of the
  flow routing of a model with pollutants, not that of their quality.
- `docs/USAGE.md` gave the sign of `exchanged_m3` the wrong way round: positive is from the
  surface into the network.
- `computation_version` rises for these: `model build` and `model couple` 7, `model run`,
  `results read`, `rainfall build` and `swmm run` 4, `boundary build` 3, `boundary read` and
  `results export` 2.

### Removed

- **Breaking: Hydraulik no longer fetches a PMAXTP depth**
  ([ADR-0024](decisions/0024-pmaxtp-from-a-document-the-user-brings.md)). `rainfall build`
  has no `--latitude`, `--longitude` and `--method`; each is refused (`validation_error`,
  `details.reason` `removed_option`) with the command that replaces it. The extra
  `rainfall` no longer installs Obserwator, and the command uses no network.
  **Migration:** instead of

  ```sh
  hydraulik rainfall build --latitude 52.23 --longitude 21.01 --probability-percent 10 …
  ```

  run Obserwator 3.12.1 or newer, installed on its own, and pass its document on:

  ```sh
  obserwator pmaxtp fetch --latitude 52.23 --longitude 21.01 --json > pmaxtp.json
  hydraulik rainfall build --pmaxtp-file pmaxtp.json --probability-percent 10 …
  ```

  The depths can change: the former call gave those of 1986-2015. In Python,
  `build_rainfall` has no `latitude`, `longitude` and `method`, and
  `hydraulik.data.rainfall` no `fetch_pmaxtp`, `PMAXTP_METHODS`, `PMAXTP_DURATIONS_MIN`
  and `PMAXTP_PROBABILITIES_PERCENT`: the document says what it has. `depth.via` is
  always `document`.
- The setting `sfincs.image` (`HYDRAULIK_SFINCS_IMAGE`) with its default
  `deltares/sfincs-cpu:sfincs-v2.4.1`, the Docker run of SFINCS and the Docker kind of
  `SfincsInstall` with its `image` and `rootless`. `docker.exe` serves the D-Flow FM image
  only, which you build with its recipe as before.

## [0.1.0] - 2026-12-12

The first release of Hydraulik, an individual release by Nogat REL-2.1: SFINCS models
from terrain, land cover and design rain, their runs and results, the coupling with an
EPA SWMM sewer network, the boundary contract `hydraulik-boundary/1` with its adapters,
and D-Flow FM 2D models of DIMRset_2027.01 written, run and read from Python ([ADR-0001](decisions/0001-plain-output-only.md)
to [ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md)). A tool depends on it by its tag,
`hydraulik @ git+https://github.com/Daldek/Hydraulik@v0.1.0` (REL-5.1).

### Added

- The uv project, the Nogat quality gate, CI and Dependabot workflows, and the
  repository files of standard 2.1.
- The shared Nogat error registry: vendored copies in `schemas/nogat/`, the
  generated `hydraulik._errors`, `HydraulikError` with its subclasses and the
  `hydraulik-error/1` document (ERR-3, ERR-4, DEV-11.1).
- Settings of the user environment: `nogat.toml`, `HYDRAULIK_*` variables, the
  precedence of DEV-18.1 and `.env.example` (DEV-18.1, DEV-18.3).
- The plain-mode output writer: preflight with `--check` plan, conflicts for
  duplicate names, existing files and directories inside a Nogat store, staging
  and atomic replacement, `files[]` records (DEV §19, [ADR-0001](decisions/0001-plain-output-only.md)).
- The command catalog `hydraulik-commands/1` with validation, the five generic
  functions `list_commands`, `command_schema`, `validate_command`,
  `check_command` and `run_command`, the result envelope `hydraulik-result/1`,
  the CLI generated from the catalog (`commands list|schema|guide`,
  `config show`), generated `AGENTS.md` and `llms.txt`, and the schemas of the
  documents (AGI-1.1, AGI-2.1 to AGI-2.4, AGI-3.1 to AGI-3.8, AGI-4.1 to
  AGI-4.4, AGI-7.1, AGI-7.2, AGI-8.1, AGI-8.2).
- The SWMM network table and the SWMM input writer and reader, the exchange law,
  diagnostics and balance of the coupling, the SFINCS regular-grid model writer
  (checked on SFINCS v2.4.1 and main), the detection of the engines, a live test
  that runs a written model on the real SFINCS and the weekly live workflow
  ([ADR-0002](decisions/0002-swmm-network-input.md), [ADR-0003](decisions/0003-engines-are-found-not-bundled.md), [ADR-0004](decisions/0004-own-regular-grid-writer.md)). These are library modules; their commands
  follow.
- Running SFINCS on a model directory (an executable or a Docker image that is
  already present): streamed progress, a timeout that also kills the container, the
  `Error :` line of SFINCS and the end of its log in the error; and reading its
  results: grid and masks, maximum depth and velocity, flooded areas, stations, the
  water balance (rain, infiltration, storage, residual, flags) and GeoTIFF export. The
  live tests pass on SFINCS v2.4.1 and on `main`; [ADR-0004](decisions/0004-own-regular-grid-writer.md) has an erratum on the
  masking of the map (`h` is not masked). These are library modules; their commands
  follow.
- Running a SWMM input through pyswmm in strides of whole seconds (`SwmmStepper`:
  heads, rims, lateral inflows, flooded volumes, the flow through the outfalls, the
  stored volume) and `run_swmm` with inflow hydrographs at nodes; the summary has the
  totals in cubic metres, the statistics of every node and conduit and SWMM's own
  continuity error, which the totals reproduce to 0.01 percent. The rain table and the
  hydrograph table (`time_min`, `depth_mm` and `time_min`, `discharge_m3s`) are read
  and written by `hydraulik.data.tables`.
- The commands `engines check` (the engines and Python packages found, what each
  command needs, `--require` for scripts), `model run` (SFINCS on a copy of the model
  directory in staging; the map, the station file and the log reach `--output-dir` only
  after a successful run; maxima, flooded areas and the water balance in the result),
  `results read` and `results export` (a map as a GeoTIFF in the CRS of the model, or the
  station series as CSV), each with `--check` where it writes, the domain schemas
  `hydraulik-engines/1`, `-run/1`, `-results/1` and `-export/1`, and the optional
  `blockers` of `hydraulik-plan/1` (an engine or an extra that would stop the run). Live
  tests of the four commands pass on SFINCS v2.4.1 and on `main`.
- The command `swmm run` (`hydraulik.run_network`): EPA SWMM through pyswmm on a network
  table or on the user's own SWMM input (SI units), with an inflow hydrograph at one
  node; `network.inp` and `network.rpt` reach `--output-dir` only after SWMM finished;
  the result `hydraulik-swmm/1` has the water balance of SWMM and the peaks of every
  node and conduit, and the notices flag a continuity error above 5 %, flooded nodes
  and an inflow that outlasts the run. `--check` plans it. `engines check` no longer
  lists numpy as a need of `swmm run`.
- The command `rainfall build` (`hydraulik.build_rainfall`): the rain table
  (`time_min,depth_mm`) of a model from a Hydrolog hyetograph shape (`block`,
  `triangular`, `beta`, `euler_ii`, the options of `hydrolog precip hietogram`) with a
  given depth or the PMAXTP depth of IMGW-PIB for a duration and a probability, taken
  from the document of `obserwator pmaxtp fetch` or fetched for a point through
  Obserwator; or the result of `hydrolog precip hietogram --json` converted as it is.
  Hydrolog and Obserwator are used through their public classes, functions and
  documents only. The result `hydraulik-rain/1` says how the depth was found; a PMAXTP
  depth comes with a notice to name IMGW-PIB; `--check` fetches nothing. The rain table
  now has six decimals per step.
- The command `model build` (`hydraulik.build_model`), the first step from your own
  rasters: elevation GeoTIFFs (several, the first sets the CRS and wins) are averaged
  (finer than the grid) or interpolated (coarser) onto a grid of `--dx-m` cells aligned
  to `--dx-m`; the domain is a polygon (`--geometry`, `--layer`), a rectangle (`--bbox`
  with `--crs`, any CRS) or every cell with elevation; Manning `n` is a number, a
  raster or 0.04; the SCS curve number is a raster or comes from the retention `S` in
  mm (`CN = 25400 / (S + 254)`); the rain is the table of `rainfall build`; `--outlet`
  geometries become outflow cells on the edge of the domain; `--observation-points`
  are stations. A cell of the domain without elevation or Manning `n` is an error, a
  gap in the curve numbers a warning, and the notices name the defaults that were
  applied and the closed boundary. The result `hydraulik-model/1` describes the grid
  and every input; `--check` plans the grid and the files. The model ran on SFINCS
  v2.4.1 and on `main` in a live test that checks the orientation of the whole chain
  (water collects at the low edge, the balance closes). `hydraulik.data.tables` reads
  station tables; `FILES` moved from the model writer to `engines.sfincs.inp`.
- The command `model couple` (`hydraulik.couple_model`) and the coupling of SFINCS with
  a SWMM network ([ADR-0005](decisions/0005-coupler.md)): the SFINCS BMI through `ctypes` (`engines.sfincs.bmi`, the
  layout of the active cells from the index file in `engines.sfincs.layout`), the
  exchange loop over two small protocols (`coupling.coupler`: volumes are exchanged,
  the water taken from a cell is limited to what stands there, nodes that share a cell
  share the limit, SWMM's flooding returns to the cell or, in the `coordinator` mode,
  the exchange law spills the node with relaxation), and a worker process
  (`coupling.worker`, `coupling.process`) because SFINCS keeps its state in global
  variables and prints to its standard output. `--network` or your own `--inp`
  (run with a fixed routing step, the clock of the model and the surcharge depth of the
  mode; the copy is `network.inp`). The command refuses before any work when
  `sfincs.library` or pyswmm is missing; `--check` plans it. The result
  `hydraulik-couple/1` books the water (rain, infiltration, surface, network, outfall,
  exchange, pending, lost) and flags a residual above 1 %; notices flag a wrong
  `sfincs.qext_unit` (as a balance that does not close), a continuity error above 5 %,
  an oscillation, a head spike and nodes off the domain. Live tests on the local builds
  of SFINCS v2.4.1 (`ms`) and `main` (`m3s`) pass; a wrong unit is flagged on both.
  `coupled_balance` books infiltration and flooding without a cell; `stage_model` is
  shared with `model run`.
- The command `terrain download` (`hydraulik.download_terrain`, [ADR-0006](decisions/0006-kartograf-adapter.md)): the terrain,
  the BDOT10k land cover and the soil groups of an area, fetched by starting Kartograf
  as a program with `--output-dir` (plain files, one sub-directory per product:
  `elevation` the 1 m NMT as one GeoTIFF in EPSG:2180, `landcover` the BDOT10k county
  GeoPackage, `soil` the HSG GeoTIFF). It is written against the data-output
  convention: the options come from `kartograf commands schema`, an argument is built
  only from a declared option, and a Kartograf whose `output_dir` is a store root
  (`path_role: root`, as in Kartograf 0.8.0.dev0) is refused with `missing_dependency`
  (reason `engine_incompatible`) before anything is fetched; `engines check` reports it
  the same way. The plan of every product is read before the first byte and a conflict
  in any of them fails the call (DEV-19.6); `--check` returns those plans. The result
  `hydraulik-terrain/1` lists `files[]`, `skipped[]`, the per-unit `items[]` (status
  `partial` or `failed` when units fail) and the sources with their licences. Tested
  with a fake Kartograf program; the live test skips until Kartograf ships plain mode.
  `rebuild_error` (exceptions) maps an error document back to its exception class (the
  coupling worker uses it too) and `sigterm_as_error` (output) is shared by the writer.
- The land-cover tables and the painter of `model build` step two ([ADR-0007](decisions/0007-land-cover-classes.md)), as library
  modules: `classes.csv` (16 classes, each with a Manning `n` for shallow overland flow,
  the SCS curve number for the soil groups A to D and the source of every value,
  [`docs/LAND_COVER.md`](LAND_COVER.md)) and `mapping.csv` (BDOT10k layer, attribute and value to class);
  `model.classes` reads them and the `--classes` override (comma or semicolon, decimal
  point or comma; it replaces values, never adds classes), and `model.landcover` paints
  the features on a grid of about 1 m in tiles (polygons, roads as lines buffered by half
  their width, buildings as a mask) and averages `n` and the curve number into every
  cell. `terrain.grid` gains `resample_codes` (nearest cell, for the soil groups) and
  `write_grid_raster`, which `export_geotiff` uses now. The values are literature values
  that have not been reviewed.
- `model build` makes Manning `n` and the SCS curve number from the BDOT10k land cover
  ([ADR-0008](decisions/0008-land-cover-options-of-model-build.md)): `--landcover FILE` paints the classes into `sfincs.man`, `--hsg FILE` (the
  raster of hydrologic soil groups, the nearest cell) and `--default-hsg A|B|C|D` (the
  cells it does not cover, or every cell) make the curve number of `sfincs.scs`,
  `--classes FILE` replaces class values and `--building-raise-m H` raises the cells that
  are half or more under roofs (default 0: the buildings are ground the water crosses).
  `manning.tif` and `curve_number.tif` are written beside the model to look at. The
  combinations are checked before a file is read (`--landcover` excludes `--manning` and
  `--manning-raster`; the soil options exclude the curve-number and retention rasters;
  the other four options need `--landcover`), `--check` reads the class table, and the
  result `hydraulik-model/1` gets the `landcover` key (areas of the classes, roads,
  buildings, attribute values the mapping lacks) and `infiltration.hsg`. Checked on the
  real BDOT10k of Poznań: a square kilometre at 10 m builds in under 2 s and runs on
  SFINCS v2.4.1 with a balance that closes.
- `model couple` takes an inflow hydrograph ([ADR-0009](decisions/0009-network-inflow-of-model-couple.md)): `--inflow FILE --inflow-node
  NODE`, the table of `time_min,discharge_m3s` that `swmm run` reads and that `hydrolog
  route network --output-dir` writes for every node of a river network, for water that
  comes from outside the model, such as a catchment that the grid does not cover. The
  discharge at the middle of each exchange interval is added to the exchange of the node
  in one call (SWMM takes the value as the rate of the node); the node is a junction of
  the table or any node of your input, on the model or not. The balance has a term of
  its own, `network_inflow_m3` (`coupled_balance(network_inflow_m3=...)`), the result
  has `coupling.inflow` (file, node, volume of the table, volume given), and a table
  that outlasts the run is cut with the notice `inflow_cut`. The unit-test fakes, the
  worker on the real SWMM and the command with a fake worker cover it; a live test fills
  a 0.15 m pipe with the 279 m3 of a Hydrolog table until the manhole floods and the
  street holds 0.44 m (-0.23 %, SFINCS v2.4.1 and `main`, and the coordinator mode).
- A fixture made by the real `hydrolog route network` (`tests/fixtures/hydrolog`: the
  network document, the inflows, the five tables and the result without its paths) and
  tests that every table is read with the peak, time and volume that Hydrolog reports
  and runs through `swmm run` on the real SWMM; a live test makes the tables again.
- Contract tests against `hydrolog.testing` (DEV-10.6, [ADR-0010](decisions/0010-producer-testing-modules.md)): the case and the `precip hietogram` envelope that Hydrolog builds equal the recorded fixtures and are read by the readers of Hydraulik; the module runs in the gate.
- [`docs/USAGE.md`](USAGE.md): the tasks of a flood study from `terrain download` to `model couple`,
  with the examples that the offline tests run; the long walkthrough that the README
  held moved there, and the links of the README are absolute (DOC-1.4).
- The attribution that the providers' terms require travels with the data ([ADR-0012](decisions/0012-provider-attribution.md),
  Nogat DEV §20, ECO-060): a rain made from a PMAXTP depth carries the PMAXTP source line
  with the address of the page, the mark of processed data, the citation of the PMAXTP
  monograph and the terms notice (verbatim, Polish; `hydraulik.attribution` holds the
  texts), in the fields `attribution` and `terms_notice` of `hydraulik-rain/1`,
  `-model/1`, `-run/1`, `-results/1`, `-export/1`, `-swmm/1` and `-couple/1` (optional,
  the versions stay `/1`), in the trailing columns `attribution` and `terms_notice` of the
  rain table and of the exported station table, in `ATTRIBUTION.txt` of a model, run or
  network-run directory and in the tags of an exported GeoTIFF. A Hydrolog hyetograph
  document, an Obserwator PMAXTP document and a hydrograph table (`--inflow`) pass their
  own lines on.
  A later write of `ATTRIBUTION.txt` merges into the file already there (Nogat DEV-20.5),
  each line once and in the order of the standard, without `--force`.
- The contract `hydraulik-boundary/1`
  ([ADR-0013](decisions/0013-hydraulik-boundary-contract.md), [`docs/BOUNDARY.md`](BOUNDARY.md)): the boundaries of a model as a CF NetCDF file, places
  (points, or the points of a line) with their CRS, the closed vocabulary
  `water_level`, `discharge`, `u`, `v`, `salinity`, `temperature`, UTC, the datum and
  its epoch on every water level, the providers' lines and the provenance. The kinds
  `timeSeries` and `harmonic` are read and written (`hydraulik.boundary.model`,
  `hydraulik.boundary.netcdf`); `timeSeriesProfile` and `qh` are specified and
  refused with `missing_dependency`. Levels on different datums are never mixed;
  `shift_datum` moves one explicitly and records it in `history`.
- The adapters of the producers' files (`hydraulik.boundary.adapters`): a Hydrolog node
  hydrograph, an Obserwator sea-level or discharge series (CSV or JSON), Oceanolog's tide
  harmonics, and Oceanolog's datum shift; each records the SHA-256 of its input and
  passes the providers' lines on.
- The commands `boundary build` (`hydraulik.build_boundary`) and `boundary read`
  (`hydraulik.read_boundary`): one producer's file as a `hydraulik-boundary/1` file
  (`--hydrograph` with `--start`, `--series` with the gauge's `--datum-name` and
  `--datum-epoch`, `--harmonics` with `--datum-epoch` and `--constituents`), an explicit
  `--datum-shift`, `--check`; the description of a file. The result document
  `hydraulik-boundary/1` (`BoundaryDocument`), the agent flow „Prepare the boundary of a
  model”, Polish texts of the boundary reasons, and `engines check` entries for both
  commands.
- `hydraulik.testing` (DEV-10.6): small valid `hydraulik-boundary/1` files of the kinds
  `timeSeries` and `harmonic`, a toy bay with a sea line and a river, for the contract
  tests of other projects. `hydraulik.engines.tide`: the 235 constituents of Delft3D's
  table that SFINCS and D-Flow FM share, with UTide's names (`SIG1`, `EPS2`, `LDA2`, ...)
  mapped to them and unknown ones refused.
- `model build --boundary` (repeatable, [ADR-0014](decisions/0014-sfincs-boundaries.md)): a water level drives the edge cells
  of `--water-level-edge` (mask 2) through `sfincs.bnd` and `sfincs.bzs`, a tide also
  through `sfincs.bca` (Delft3D's names, the mean level in `sfincs.bzs`); a discharge
  enters at its place through `sfincs.src` and `sfincs.dis`. Also
  `--water-level-edge-layer`, `--datum-name` and `--datum-epoch` (the datum of the
  terrain, which every water level must equal), and `--start` and `--stop` (UTC; by
  default the common span of the time series). Gaps inside the period are bridged in
  time and counted. The result has a `boundary` part and `elevation.datum`. Checked
  against the sources of SFINCS v2.4.1; `tests/integration/test_boundary_sfincs_live.py`
  runs the toy bay on a real SFINCS (`-m live`).
- `results read` and `model couple` list `balance.forcing`: a run with mask-2 cells or a
  `srcfile` raises no `balance_residual` or `balance_gain` flag, and the notice
  `boundary_forcing` says why.
- D-Flow FM in `engines check` ([ADR-0015](decisions/0015-dflowfm-engine-and-recipe.md)): `d-flow-fm` is found through
  `dflowfm.exe` (`HYDRAULIK_DFLOWFM_EXE`), `dflowfm` on `PATH` or an image the local
  Docker already has (`dflowfm.image`, default `hydraulik/dflowfm:dimrset_2027.01`;
  inspected, never pulled); its release (the `Source:` line of `dflowfm --version` or
  the image labels) is compared with the pinned `DIMRset_2027.01` (commit `c77c3eb`).
  The settings `dflowfm.timeout_s` and `dflowfm.threads`. The recipe that builds the
  image from the Delft3D sources ships in the package (`hydraulik/_data/dflowfm`:
  `build-dflowfm.sh`, `Dockerfile`, `NOTES.txt`; MIT): the user runs it (Docker with
  BuildKit, about 25-35 GB, 3-10 h), `--check` prints the plan and runs nothing, and the
  hint of `engines check` names it.
- The extra `dflowfm` (hydrolib-core, meshkernel, xugrid, numpy, netCDF4, pyproj) and the
  library `hydraulik.engines.dflowfm` ([ADR-0016](decisions/0016-dflowfm-model-files.md)): `write_model` writes a D-Flow FM 2D
  model of DIMRset_2027.01 from `hydraulik-boundary/1` (a MeshKernel mesh refined by the
  wave Courant number of the bathymetry samples, the net file with the bed at the nodes
  and its CRS, the ext in format 3.00, a `.pli` and `.bc` per water-level boundary, a
  tide as constituents with its mean level as `A0`, 2D laterals for discharges, wind and
  pressure in `meteo.nc`, observation points); `run_model` runs the found engine and
  needs exit 0, no `** ERROR` or `** FATAL` line in the `.dia` and map and history files
  that reach `TStop`; `read_results` reads the maxima per face and the stations. The
  live test `tests/integration/test_dflowfm_live.py` builds, runs and reads the toy bay.
- A test writes one boundary file and builds both engines' models from it: the same
  places, UTC instants, water levels and discharges reach `sfincs.bnd`, `sfincs.bzs`,
  `sfincs.src`, `sfincs.dis` and the `.pli`, `.bc` and laterals of D-Flow FM.
- D-Flow FM meshes of a domain with islands and refinement zones ([ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md)):
  `DflowfmInputs.holes` leaves out the land inside the outline, and
  `DflowfmInputs.refinement_zones` (`RefinementZone(outline, size_m)`) halves the base
  cells in each zone until they are no larger than its size, the smaller size winning
  where zones overlap and triangles joining the sizes (MeshKernel's refinement by levels
  on a lattice of samples in each zone; zones replace the wave-Courant refinement, so
  `courant_time_s` must be `None`). `read_domain` and `read_refinement_zones` read the
  polygon with its holes and the zones (`size_m`) from vector files in any CRS (with the
  extra `model`). The mesh summary gains `closed_loops` (a hole that leaves out only one or
  two faces comes back as a face) and `detached_faces` (faces outside the largest
  connected part). The extra `dflowfm` takes shapely. A live test runs a bay with a
  slanted sea coast, an island and a refined channel on DIMRset_2027.01: D-Flow FM opened
  38 boundary cells along the sea line where `write_model` counted 40 edges.
- D-Flow FM models take what the Szczecin Lagoon trials set by hand ([ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md)):
  `DflowfmInputs.initial_water_level_m`, the level the water starts at (`WaterLevIni`,
  above the datum of the bathymetry); `DflowfmInputs.discharge_edges`, the line across
  which the discharge of a discharge boundary of one place enters (`dischargebnd`: a
  `.pli` and a `.bc` with a block per point, the discharge of the whole line, which
  D-Flow FM shares among the cells along it) instead of a point source; and
  `DflowfmInputs.attribution`, the lines of the data of the bathymetry, the domain and
  the meteo, which go to `ATTRIBUTION.txt` and `WrittenModel.attribution` with those of
  the boundaries. `MeshSummary.max_cos_phi` is the worst orthogonality of a link. A live
  test fills a closed toy bay through a river line on DIMRset_2027.01: 445,035 m3
  entered in 6 h against 444,988 m3 of the river, and the stations start at the initial
  level.

### Changed

- `DflowfmInputs.courant_time_s` is `None` by default (was 120 s): the wave-Courant
  refinement runs only when a Courant time is given, and `refinement_levels` (still 3)
  has no effect without it. Zones with a Courant time stay refused.
- `DflowfmInputs.initial_water_level_m` is `None` by default (was 0): the water starts
  at the mean over the water-level places of the boundaries of each place's level at the
  start of the model (a series interpolated linearly to the start, a harmonic place its
  mean level `A0`), at 0 without a water-level boundary; a number is taken as before
  (`WaterLevIni`).
- Hydrolog and Obserwator are pinned at the Nogat release set `candidate-2` (Nogat
  `587c909`, `ecosystem.py set apply`): Hydrolog `1ffcd6b` -> `759d7ef`, Obserwator
  `1ee5457` -> `f9f4ee7`. Hydrolog gives open water CN 98 instead of 100 (NEH 630 ch. 9),
  so the shipped `water` class of `model build` takes CN 98 in every soil group and its
  cells keep an SCS storage of about 0.2 inch (5.2 mm) instead of none; `--classes` sets
  the old value back.

- Obserwator is pinned at `1ee5457` of the Nogat release set `candidate-1` (3.0.0.dev0, the
  result and error documents of the standard 1.0); the texts that name the PMAXTP document
  call `obserwator pmaxtp fetch --json`, because the command prints a summary for a person
  without it.

- The `obserwator` source in `[tool.uv.sources]` and the README point to the
  renamed repository `https://github.com/Daldek/Obserwator` (was
  `Daldek/IMGWTools`), the same commit `ea158dc`.

- The `rainfall` extra declares the supported ranges `hydrolog>=1.0.0.dev0,<2` and
  `obserwator>=3.0.0.dev0,<4` (REL-5.6) and pins the producers' development heads by commit in
  `[tool.uv.sources]`: Hydrolog `2eb8bd0c` (`develop`, 1.0.0.dev0) and
  Obserwator `ea158dc6` (`develop`, 3.0.0), the commits of Nogat's release set `candidate-1` (`ecosystem.py set apply`), both on GitHub, instead of the tags
  v0.7.0 and v2.1.1 (REL-5.3, [ADR-0011](decisions/0011-producer-commit-pins.md)). `tests/fixtures/rain/hietogram_euler_ii.json` is recorded
  again from the real command.
- **Breaking:** IMGWTools is called Obserwator (Nogat ECO-057, [ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 3). The
  `rainfall` extra installs `obserwator` instead of `imgwtools` (same repository URL); a point
  is fetched with `obserwator.fetch_pmaxtp` and its `ObserwatorError` subclasses become the
  registry errors as before; `--pmaxtp` is described as the `obserwator-result/1` envelope
  that `obserwator pmaxtp fetch` prints (the reader takes any `*-result/1` envelope or its
  `result`, so its behaviour is unchanged); the writer refuses a directory inside an Obserwator store
  by its marker `obserwator-store.json` instead of `imgw-store.json`; `missing_dependency`
  names the module `obserwator`. The texts of the catalog, the messages and the guides name
  Obserwator; the pip-audit loop of CI skips `obserwator`.

- The notice `pmaxtp_attribution` of `rainfall build` is gone: it pointed at the terms of
  danepubliczne.imgw.pl, not at those of PMAXTP, and reached no file; the fields
  `attribution` and `terms_notice` replace it ([ADR-0012](decisions/0012-provider-attribution.md)).
- The rain and hydrograph tables are read with the CSV quoting rules over the whole file,
  so a quoted cell may hold a line break (the attribution columns of Hydrolog's tables).
- The terms notice only links the providers' terms (Nogat ECO-065, DEV-20.7, [ADR-0012](decisions/0012-provider-attribution.md#amendment-2026-11-13-nogat-eco-065)
  amendment): a PMAXTP product carries „Regulamin danych PMAXTP:
  https://klimat.imgw.pl/opady-maksymalne” in `terms_notice`, and the sentence N on the
  conditions of use of IMGW-PIB data is gone (`IMGW_TERMS_NOTICE` is removed from
  `hydraulik.attribution`). Terms lines are told apart by the form „Regulamin <whose
  terms>: <address>”. Lines that older producers and stored files still hold are read
  without the lines H and N, and their „Regulamin: <address>” lines of DEV-20 as the new
  RD, RH and RK; a later write of `ATTRIBUTION.txt` to a directory whose file holds them
  rewrites it without them, even when it adds no line.
- The `rainfall` extra pins the release tags Hydrolog `v0.14.0` and Obserwator `v3.9.4`
  (REL-5.1, [ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 4) with the ranges `hydrolog>=0.14.0,<0.15` and
  `obserwator>=3.9.4,<4`; a design shape comes from `BlockHyetograph`,
  `TriangularHyetograph`, `BetaHyetograph` and `EulerIIHyetograph`, the names of
  Hydrolog since 0.12.0.
- **Breaking:** the hyetograph is `hyetograph` in every public name (Hydrolog 0.12.0,
  Nogat ECO-101), with no alias: `rainfall build --hyetograph-type` and `--hyetograph`
  (the keywords `hyetograph_type` and `hyetograph` of `build_rainfall`), the field
  `hyetograph_type` and the `source` `hyetograph` of `hydraulik-rain/1`, the reason
  `invalid_hyetograph`, and `HYETOGRAPH_TYPES` and `read_hyetograph_document` of
  `hydraulik.data.rainfall`, which reads `hyetograph_type` of
  `hydrolog-precip-hyetograph/1`. The schema keeps `/1`, no release has carried it.
- **Breaking:** `euler_ii` is the Euler type II storm of ATV-DVWK-A 118, built from a
  depth-duration curve as Hydrolog builds it since 0.9.0: `rainfall build` takes the
  PMAXTP depths of every duration at `--probability-percent` (from `--pmaxtp` or a point),
  the result carries the curve as `parameters.depth_duration_mm`, and `--total-mm` with
  `euler_ii` is refused (`option_not_applicable`); `--peak-position` applies to
  `triangular` only. `generate_hyetograph` takes `depth_duration_mm`, and `pmaxtp_curve`
  gives it from a PMAXTP result.
- **Breaking:** a duration that is not a whole number of steps is refused by Hydrolog
  (`validation_error`, reason `out_of_range`) instead of being cut to whole steps, so the
  notice `duration_truncated` is gone.
- The fixtures of Hydrolog are recorded again from v0.14.0: `route network --output-dir`
  names the table of a node `hydrolog_node-hydrograph_<id>.csv` (the same bytes as the
  `<id>.csv` of the earlier record), and `tests/fixtures/rain/hyetograph_beta.json` (the
  default envelope of `hydrolog.testing`, a Beta storm of 40 mm in 60 min) replaces
  `hietogram_euler_ii.json`.
- `model build --rain` is optional: a model needs a rain, a boundary or both. `tref` and
  `tstart` are the start of the model (the common span of the time-series boundaries,
  `--start`, or 2000-01-01T00:00:00Z without either), and the rain starts with it;
  `ModelInputs` takes `tref` instead of the constant `TREF`. A model without rain has no
  `precipfile` and no `storecumprcp` and refuses the infiltration options;
  `--recession-min` needs `--rain` and goes with neither `--stop` nor a time-series
  boundary. `rain` of `hydraulik-model/1` may be null and has `start`; a run without a
  rain file books no rain and raises no `no_rain_output` flag.
- A D-Flow FM mesh keeps the faces whose centre lies in the domain ([ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md)), no longer
  only the cells wholly inside it, and its base cells cover the bounding box of the
  outline and are refined before the cut. The mesh follows the outline to half a face,
  and a water-level line on a slanted or curved outline meets the faces that straddle it:
  cells wholly inside the outline followed 48 % of a slanted line and a third of an 88 km
  arc within half a cell, so `write_model` refused them (`boundary_off_edge`). An outline
  that is not a valid polygon is refused (`invalid_domain`). The toy bay keeps its mesh.

### Fixed

- The PMAXTP tables keep a fractional probability of the 27 that IMGW-PIB publishes: the key
  `"0.5"` was read as 5 and met `"5"` of the same table ([ADR-0011](decisions/0011-producer-commit-pins.md#errata) erratum 1).
- SFINCS keeps the name of an observation point only when the name is quoted in
  `sfincs.obs`; the writer quotes it (an unquoted name became `station_001`) and refuses
  a name that is empty or holds a quote.
- `rainfall build --latitude` passed `method` to `imgwtools.fetch_pmaxtp` by position;
  IMGWTools (now Obserwator) 3.0.0 made it keyword-only, so the call failed with `TypeError`
  against the real function (the fakes of the tests accepted a positional argument).
- `build-dflowfm.sh` ran into `bad substitution` under the bash 3.2 of macOS when it made
  the default image name; it lowers the tag with `tr`.
- On Windows, the rain table of `rainfall build` had CRLF line ends, so the line breaks
  of its attribution cell read back with a `\r`; it is written with LF, as the other
  tables. `scripts/generate_errors.py` pipes UTF-8 to ruff, not the locale encoding.
- CI: the macOS jobs install Homebrew's `libomp`, which meshkernel (extra `dflowfm`)
  loads; README and [USAGE](USAGE.md) name it as a macOS prerequisite, with the crash of a process
  that imports pyswmm (whose wheel brings an older `libomp`) before its first
  meshkernel call; the tests make that call first on macOS. The dependency audit skips
  every ecosystem package that comes from git (Meteorolog had no hash), as the Nogat
  template does. `mypy` on Windows narrows `os.getuid` and `os.getgid` by `sys.platform`.
- Under rootless Docker, SFINCS and D-Flow FM images ran with `--user <uid>:<gid>`, which
  the daemon maps to a subordinate uid that cannot use the mounted model directory:
  `dflowfm` hung without output until the timeout. Detection asks `docker info` whether
  the daemon is rootless (`name=rootless`), keeps it as `rootless` of `SfincsInstall` and
  `DflowfmInstall` and says so in the detail of `engines check`; a rootless daemon runs
  the container without `--user`, as its root is already the caller. The recipe's run
  convention (`NOTES.txt`) names the exception.
- The D-Flow FM results reader took the EPSG code from the value of
  `projected_coordinate_system`, which a map of DIMRset_2027.01 leaves unwritten, so
  `epsg` was `None` for every real run; it reads the attribute `epsg`. The fake map of the
  tests now writes the variable as D-Flow FM does (found by the first live run).
- `engine.average_dt_s` of `results read` and `model run` was the sum of
  the time steps, about the simulated span (863629 s for a 10-day run whose mean step
  was 4.07 s): SFINCS up to v2.4.1 writes `average_dt` into its maps before dividing by
  the number of steps (fixed upstream in v2.5.0). The reader takes the mean from the
  `Average time step` line of the `sfincs.log` beside the map, falls back on the map's
  `average_dt` only when SFINCS v2.5.0 or later wrote it, and gives null otherwise.
- A hole or a notch of the outline of a D-Flow FM mesh that left out two faces came
  back as one face of both (MeshKernel, like D-Flow FM, makes a face of every closed
  loop of up to six edges): a hexagon of two squares, or a square and a triangle at the
  edge of a refinement zone, whose links are not orthogonal (cos phi 0.548 in variant B
  of the Szczecin Lagoon trial, 0.75 for a triangle and a square), so D-Flow FM stopped
  with "network is not orthogonal". The faces that such a loop encloses are put back as
  they were ([ADR-0018](decisions/0018-dflowfm-models-after-the-lagoon-trials.md), amending [ADR-0017](decisions/0017-dflowfm-mesh-holes-and-zones.md)), and a mesh with a link above cos phi 0.5,
  D-Flow FM's `Cosphiutrsh`, is refused before a file is written (`calculation_error`,
  reason `mesh_not_orthogonal`, with the place of the worst link). On DIMRset_2027.01 the
  merged face stopped the run and the restored faces ran.
- The `[Lateral]` blocks of a D-Flow FM model carried `name`, which DIMRset_2027.01 does
  not read and warned of; they hold only the keys it reads.
- `hydraulik.boundary.netcdf.describe_boundary` failed with `AttributeError` when given
  the path of a file, as [`docs/BOUNDARY.md`](BOUNDARY.md) describes it; it reads the file.
