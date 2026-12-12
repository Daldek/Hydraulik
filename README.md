# Hydraulik: SFINCS and D-Flow FM models, their boundaries and a SWMM sewer coupling

`Hydraulik` builds 2D flood models for the SFINCS engine from terrain, land
cover, design rainfall and boundaries (a water level, a tide, river discharges),
runs the external engine and reads its results, and can couple SFINCS with an EPA
SWMM sewer network through the SFINCS BMI. It writes, runs and reads D-Flow FM 2D
models from the same boundaries, and owns their contract, `hydraulik-boundary/1`.
It is a command-line tool and a Python library for hydrologists and for AI agents;
it belongs to the Nogat ecosystem of Polish and Czech geodata and hydrology tools.

## When to use

- Screen pluvial (rain-on-grid) flooding of a catchment or an urban area on a
  regular grid, from a digital elevation model (DEM, Polish NMT), BDOT10k land
  cover and a design hyetograph.
- Drive a model of a coast, a lagoon or a river mouth with a sea level or a tide
  and river discharges: Obserwator's series, Oceanolog's tide and datum shift,
  Hydrolog's hydrographs or a sea model such as Koga, as `hydraulik-boundary/1`
  files ([BOUNDARY](https://github.com/Daldek/Hydraulik/blob/main/docs/BOUNDARY.md)).
- Write a D-Flow FM 2D model (a mesh of a domain with islands, refined in zones you
  draw or by the bathymetry, boundaries, wind and pressure) from Python, run it on an
  engine you built and read its maxima.
- Check how a sewer network that surcharges returns water to the street, by
  coupling a SWMM model to the SFINCS surface model.

## When not to use

- Operational forecasts or the design of structures: the results are a
  screening, not a calibrated model.
- Fluvial flooding that needs river bathymetry, or SFINCS subgrid and quadtree
  models: this version writes regular-grid models only.
- D-Flow FM models in 3D or in longitude and latitude, or boundaries of velocity,
  salinity or temperature: this version writes 2D models in a projected CRS, driven
  by water levels and discharges.
- Downloading geodata (use Kartograf), design rainfall depths (use Obserwator),
  hydrographs and hyetograph shapes (use Hydrolog).
- Sewer design or network editing (use SWMM, QGIS or PCSWMM).

## Install

```
uv tool install git+https://github.com/Daldek/Hydraulik          # CLI
uv add git+https://github.com/Daldek/Hydraulik                   # library
```

Python 3.12 or newer. Extras: `model` (rasters and vectors), `sfincs` (read
results), `dflowfm` (D-Flow FM model files: hydrolib-core, meshkernel, shapely,
xugrid), `swmm` (pyswmm), `rainfall` (Hydrolog and Obserwator), `all`.

On macOS, meshkernel (extra `dflowfm`) needs Homebrew's OpenMP runtime: `brew
install libomp`. pyswmm (extra `swmm`) brings an older OpenMP runtime of its own:
a Python process that imports pyswmm before its first meshkernel call crashes
(segmentation fault) at that call. Write the D-Flow FM model before you import
pyswmm, or use separate processes.

### Settings

Settings come from, in order: a command-line option, `HYDRAULIK_<KEY>` (the
shared key `lang` also `NOGAT_LANG`), the `[hydraulik]` table of `nogat.toml` in
the user configuration folder (or the file in `NOGAT_CONFIG`), the default. The
key `sfincs.exe` is the variable `HYDRAULIK_SFINCS_EXE`. `hydraulik config show`
lists every setting with its value and source. Hydraulik needs no credentials and
keeps no store or cache.

| Variable | Meaning | Default |
|---|---|---|
| `NOGAT_CONFIG` | settings file | `nogat.toml` in the user configuration folder |
| `HYDRAULIK_LANG`, `NOGAT_LANG` | language of human-readable output, `pl` or `en` | `pl` |
| `HYDRAULIK_LOG_LEVEL` | `debug`, `info`, `warning`, `error` | `warning` |
| `HYDRAULIK_SFINCS_EXE` | SFINCS executable | `sfincs` on `PATH` |
| `HYDRAULIK_SFINCS_IMAGE` | Docker image used when there is no executable | `deltares/sfincs-cpu:sfincs-v2.4.1` |
| `HYDRAULIK_SFINCS_LIBRARY` | `libsfincs` for the coupling | none |
| `HYDRAULIK_SFINCS_QEXT_UNIT` | unit of `qext` in that library, `m3s` or `ms` | `m3s` |
| `HYDRAULIK_SFINCS_TIMEOUT_S`, `HYDRAULIK_SFINCS_THREADS` | run timeout, OpenMP threads | 7200, all cores |
| `HYDRAULIK_DFLOWFM_EXE` | D-Flow FM executable (`dflowfm`) | `dflowfm` on `PATH` |
| `HYDRAULIK_DFLOWFM_IMAGE` | Docker image used when there is no executable | `hydraulik/dflowfm:dimrset_2027.01` (built by the recipe) |
| `HYDRAULIK_DFLOWFM_TIMEOUT_S`, `HYDRAULIK_DFLOWFM_THREADS` | run timeout, OpenMP threads | 7200, the engine's default |
| `HYDRAULIK_DOCKER_EXE` | Docker command | `docker` |
| `HYDRAULIK_KARTOGRAF_EXE`, `HYDRAULIK_KARTOGRAF_TIMEOUT_S` | Kartograf command, download timeout | `kartograf` on `PATH`, 3600 |

### Engines are external

Hydraulik never bundles, installs or downloads an engine (ECO-041). It looks for
them and says what is missing:

| Engine | Found through | Licence |
|---|---|---|
| SFINCS executable | `HYDRAULIK_SFINCS_EXE`, `[hydraulik] sfincs_exe`, `sfincs` on `PATH`, or the Docker image `HYDRAULIK_SFINCS_IMAGE` | source GPL-3.0; executables and the `deltares/sfincs-cpu` image Deltares Freeware (no redistribution) |
| SFINCS shared library (coupling only) | `HYDRAULIK_SFINCS_LIBRARY`, built by you from the SFINCS sources with `--enable-shared` | as above |
| D-Flow FM | `HYDRAULIK_DFLOWFM_EXE`, `dflowfm` on `PATH`, or the Docker image `HYDRAULIK_DFLOWFM_IMAGE` that you built with the recipe shipped in the package (`hydraulik/_data/dflowfm/build-dflowfm.sh`; Docker with BuildKit, about 25-35 GB of disk and 3-10 h; `--check` prints the plan and runs nothing). Hydraulik is written for the release `DIMRset_2027.01`; another release is found, with a hint | AGPL-3.0-only (D-Flow FM), GPL-3.0 and LGPL-2.1 (other Delft3D parts); the recipe is MIT; the image holds Intel runtimes and Triangle under their own terms, see `NOTES.txt` of the recipe |
| SWMM | the `swmm` extra (`pyswmm`, with `swmm-toolkit`) | BSD-2-Clause, CC0-1.0 and MIT or Apache-2.0 |
| `hydromt_sfincs` | not used by Hydraulik; install it yourself if you build subgrid models with it | GPL-3.0 |

A Docker image runs with `--user <uid>:<gid>` of the caller so that the results are
yours; under rootless Docker (`docker info` lists `name=rootless`) the container keeps
its root, which the daemon already maps to you. `engines check` says which it found.

## Quick start

```bash
hydraulik commands list --json
hydraulik commands schema --command 'config show' --lang en
hydraulik config show --lang en
```

The first call prints the command catalog `hydraulik-commands/1` inside the result
envelope `hydraulik-result/1`; the others describe one command and show how every
setting was resolved. In Python:

```python
import hydraulik

catalog = hydraulik.list_commands().to_dict()
print([command["name"] for command in catalog["commands"]])
```

Every command prints one JSON document with `--json`; logs go to stderr. On an
error stdout is empty and the last line of stderr is the error document.

The whole flow of a flood study is in [USAGE](https://github.com/Daldek/Hydraulik/blob/main/docs/USAGE.md):
terrain, land cover and soil from Kartograf (`terrain download`), a design rain
(`rainfall build`), the boundaries from a producer's files (`boundary build`), the
model (`model build`), the run and its results (`model run`, `results read`, `results
export`), a sewer network on its own (`swmm run`) and its coupling with the model
(`model couple`), including water that enters the network from outside the model, such
as a hydrograph routed by Hydrolog; then D-Flow FM from Python. Every writing command
has `--check`; run it first.

## Capabilities

| Task | CLI | Python function | Writes |
|---|---|---|---|
| List the commands | `commands list` | `hydraulik.list_commands` | nothing |
| Describe one command | `commands schema` | `hydraulik.command_schema` | nothing |
| Render AGENTS.md, llms.txt or the block for another repository | `commands guide` | `hydraulik.render_guide` | `--inject` only |
| Show the settings and their sources | `config show` | `hydraulik.show_config` | nothing |
| Report the engines and packages found, and what each command needs | `engines check` | `hydraulik.check_engines` | nothing |
| Fetch the terrain, land cover and soil groups of an area (Kartograf) | `terrain download` | `hydraulik.download_terrain` | `--output-dir` |
| Write a SFINCS model directory from terrain, rain or boundaries (water levels, tides, discharges), land cover and rasters | `model build` | `hydraulik.build_model` | `--output-dir` |
| Run SFINCS on a model directory, read its maxima and water balance | `model run` | `hydraulik.run_model` | `--output-dir` |
| Read the maxima, flooded areas and water balance of a run | `results read` | `hydraulik.read_results` | nothing |
| Write a map as a GeoTIFF or the station series as a CSV table | `results export` | `hydraulik.export_results` | `--output` |
| Write a design rain as a rain table (Hydrolog shape, PMAXTP depth) | `rainfall build` | `hydraulik.build_rainfall` | `--output` |
| Write a producer's sea level, tide or discharge as a boundary file (`hydraulik-boundary/1`) | `boundary build` | `hydraulik.build_boundary` | `--output` |
| Describe a boundary file: places, datum, time, series | `boundary read` | `hydraulik.read_boundary` | nothing |
| Run a SWMM sewer network with an inflow hydrograph, read its peaks | `swmm run` | `hydraulik.run_network` | `--output-dir` |
| Run SFINCS and a SWMM network together, book the water they exchange | `model couple` | `hydraulik.couple_model` | `--output-dir` |

Generic drivers for any command: `hydraulik.validate_command`,
`hydraulik.check_command`, `hydraulik.run_command`.

## For AI agents

- [llms.txt](https://raw.githubusercontent.com/Daldek/Hydraulik/main/llms.txt) and
  [AGENTS.md](https://raw.githubusercontent.com/Daldek/Hydraulik/main/AGENTS.md)
  are generated by `hydraulik commands guide --format llms|agents`.
- `hydraulik commands list --json` is the catalog; `hydraulik commands schema
  --command '<group> <verb>' --json` is one command with its options, effects,
  errors and examples. No engine, network or credentials are needed.
- Results are `hydraulik-result/1` envelopes, errors `hydraulik-error/1`.
- Every command that writes has `--check`, which prints the plan and writes
  nothing; data goes only to `--output-dir` or `--output`, and existing files are
  replaced only with `--force`.

## Related tools

- [Kartograf](https://github.com/Daldek/Kartograf) downloads the terrain and land
  cover that a model is built from; Hydraulik calls it as a program.
- [Obserwator](https://github.com/Daldek/Obserwator) gives design rainfall depths
  (PMAXTP) and gauge series, [Hydrolog](https://github.com/Daldek/Hydrolog) the
  hyetograph shapes and routed hydrographs, Oceanolog the tide and the datum shifts of
  a gauge; Hydraulik uses the first two as libraries and reads the files of all three
  (`boundary build`). Koga, the model of the Baltic Sea, writes
  `hydraulik-boundary/1` itself and runs on Hydraulik's engines.
- Prefer HydroMT-SFINCS (GPL-3.0) for SFINCS models with subgrid tables or
  quadtree grids, and PCSWMM or D-Flow FM 1D2D when the 1D and 2D models must be
  solved implicitly in one engine.

## Errors and exit codes

Codes come from the shared registry
([ERROR_REGISTRY](https://github.com/Daldek/Nogat/blob/develop/standards/ERROR_REGISTRY.md));
`details.reason` says more. Exit 0 is `ok`, 10 `partial`, 11 `failed`, 130
`cancelled`.

| Code | Exit | Typical cause and fix |
|---|---|---|
| `validation_error` | 2 | an option is unknown, mistyped or out of range; the error names it and lists the allowed values |
| `not_found` | 3 | a file or directory does not exist; check the path |
| `conflict` | 4 | an output exists (`output_exists`): use `--force` or another `--output-dir` |
| `missing_dependency` | 6 | an engine or an extra is not installed; the hint names the fix |
| `calculation_error` | 13 | an engine run failed; the error carries the end of its log |

## Data and licensing

Hydraulik is MIT. Data keeps its own terms: NMT and BDOT10k (land cover, roads)
from GUGiK (free reuse with attribution), PMAXTP from IMGW-PIB under the
„Regulamin udostępniania danych projektu PMAXTP”
(<https://klimat.imgw.pl/opady-maksymalne>). Results are written only where you point
`--output-dir` or `--output`. A boundary file carries the lines of its producers
(`attribution`, `terms_notice`), and every model made from it carries them on.

Every product made from a PMAXTP depth carries, verbatim and in Polish, the source
line with the address of the PMAXTP page, the mark that the data were processed, the
citation of the PMAXTP monograph and the link to the PMAXTP terms: the rain table, the model
directory, the run and every exported map or table (the fields `attribution` and
`terms_notice` of the result, the trailing CSV columns of the same names, the GeoTIFF
tags of the same names, `ATTRIBUTION.txt` in a model or run directory; see
[ADR-0012](https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0012-provider-attribution.md)).
Keep them with whatever you publish from these files.

## Documentation

- [USAGE](https://github.com/Daldek/Hydraulik/blob/main/docs/USAGE.md): the tasks of a
  flood study, command by command
- [CHANGELOG](https://github.com/Daldek/Hydraulik/blob/main/docs/CHANGELOG.md)
- [DECISIONS](https://github.com/Daldek/Hydraulik/blob/main/docs/DECISIONS.md): why the
  tool is built the way it is
- [Land cover to Manning n and curve number](https://github.com/Daldek/Hydraulik/blob/main/docs/LAND_COVER.md):
  the method, every value and its source
- [BOUNDARY](https://github.com/Daldek/Hydraulik/blob/main/docs/BOUNDARY.md): the
  contract `hydraulik-boundary/1`, its kinds, quantities, datums and producers
- [Extraction note](https://github.com/Daldek/Hydraulik/blob/main/docs/plans/2026-10-24-sfincs-swmm-extraction.md):
  what the earlier SFINCS and SWMM work decided, built and found
- [Plan](https://github.com/Daldek/Hydraulik/blob/main/docs/plans/2026-10-24-sfincs-swmm-integration.md)

## Development

See [CLAUDE.md](https://github.com/Daldek/Hydraulik/blob/main/CLAUDE.md). The gate is
`scripts/gate.sh`; contributions follow
[CONTRIBUTING.md](https://github.com/Daldek/Hydraulik/blob/main/CONTRIBUTING.md).

## Status, licence, author

Alpha: release `0.1.0` (tag `v0.1.0`), the first; registry status `research`.
Semantic versioning applies: in 0.y a minor release may break the public interface,
from 1.0.0 only a major one. A tool depends on it by its tag,
`hydraulik @ git+https://github.com/Daldek/Hydraulik@v0.1.0` (Nogat REL-5.1). MIT
licence, see [LICENSE](https://github.com/Daldek/Hydraulik/blob/main/LICENSE).
Author: Piotr de Bever.
