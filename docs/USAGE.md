# Using Hydraulik

This guide follows the tasks, in the order of a flood study. The options of every
command are not repeated here: `hydraulik commands schema --command '<group> <verb>'`
lists them with their ranges, defaults, rules and errors, and `hydraulik <group> <verb>
--help` prints the same for a person. See [installation and engines](#installation-and-engines)
below for setup; the [README](../README.md) is a quick start.

Rules that hold for every command:

- A command that writes has `--check`: it prints the plan (the files it would write,
  the steps, `blockers` for whatever is missing) and writes nothing. Exit 0 with a
  blocker means the plan is fine and the machine is not ready.
- Data goes only to `--output-dir` (a directory) or `--output` (one file). A file that
  exists stops the call, before the first byte is written, unless you give `--force`.
- `--json` prints one `hydraulik-result/1` envelope on stdout; logs go to stderr. On an
  error stdout is empty and the last line of stderr is the `hydraulik-error/1` document,
  with `code`, `details.reason` and a `hint`; `details.flag` is the option as you typed
  it. The document is one line.
- An option is given in full and once; a list takes commas, its flag again, or both
  (`--dem-file a.tif,b.tif --dem-file c.tif`). `--json`, `--lang`, `--verbose` (`-v`) and
  `--quiet` (`-q`) stand before the group or after the command.
- A field, a column and an option end in their unit (`peak_exchange_m3_per_s`), and the
  system of heights is `vertical_crs` with `vertical_epoch`. The older names in the files
  of other tools and in older boundary files are read for good.
- The envelope carries the command's `computation_version` and, when a formula of
  [FORMULAS.md](https://github.com/Daldek/Hydraulik/blob/main/docs/FORMULAS.md) gave the
  result, `formula_versions`: the version of each, by its name. The hyetographs of
  `rainfall build` are Hydrolog's formulas, named `hydrolog.<name>` (for example
  `hydrolog.beta_hyetograph`). Every GeoTIFF Hydraulik writes carries the same record in
  its tag `formula_versions`, and names its form in the tag `hydraulik_schema`,
  `hydraulik-raster/1`: one `float32` band in the CRS of the model, -9999 where there is
  no value, the quantity in the tag `variable`. An input outside the
  range a formula's source covers is used, with the notice `outside_applicability`
  naming the formula, the input, the range and the source. A result that depends on a
  value not yet confirmed (the land classes, the values of the cells,
  the thresholds of the balance, the diagnostics and SWMM's continuity error) carries
  the `info` notice `unreferenced_formula`, once per formula.
- Human-readable text, the help too, is Polish unless `--lang en` or `HYDRAULIK_LANG=en`; JSON is
  English always.
- Times in every table are minutes elapsed since the start of the run
  (`time_min`), discharges are `m3/s`, depths `mm`, coordinates metres in the CRS of the
  model. A boundary file (`hydraulik-boundary/1`) is the exception: its times are UTC
  instants.

The examples with `--check` below run as they are in a clone of the repository (the
test fixtures supply the small inputs) and are run by the test suite. The others need
data and engines of your own.

## 1. Check what the machine has

```sh
hydraulik engines list
hydraulik engines list --require 'model run'
```

The first call lists your own SFINCS build (the executable and, beside it, the library
of the coupling), D-Flow FM (`d-flow-fm`), the Kartograf command and the Python
packages found, and for every command what it still needs. `--require` makes
the exit code non-zero when that command cannot run. Hydraulik does not install
engines: when SFINCS is missing, its hint names the recipe that builds it from the GPL
source; see [build SFINCS](#build-sfincs) below.

## 2. Get the terrain, the land cover and the soil

Kartograf downloads the digital elevation model (DEM, Polish NMT), the BDOT10k land
cover and the hydrologic soil groups of an area. Hydraulik starts it as a program, so
it must be a Kartograf that writes plain files with `--output-dir`.

```bash
hydraulik terrain download --bbox 361500,504000,363000,505500 --crs EPSG:2180 --output-dir ./data --check
```

Kartograf's own store comes first: a county, a cut of the terrain or a soil raster of the
same rectangle that it holds is copied from there, checked against its SHA-256, and only
the rest is downloaded. The notice `from_store` names the version. To have a newer one,
refresh the store with Kartograf (`--upgrade`). Hydraulik writes nothing into it. A cut of
the terrain whose sidecar does not say its grid is not taken (`store_grid_unknown`): before
Kartograf 0.15.4 it could be a 5 m terrain on cells of 1 m.

GUGiK cuts out the newest terrain, and in many places that has a grid of 5 m. Kartograf
refuses such a cut; Hydraulik then fetches the newest 1 m edition in sheets, with the warning
`terrain_in_sheets`: whole ASC files with their `.prj`, perhaps of several years. Give each to
`model build --dem-file`, the newest first, and the area with `--bbox` or `--geometry`.

Without `--check` each product goes to its own sub-directory, `data/elevation`,
`data/landcover` and `data/soil`. The result lists the files with their `sha256` and
the sources with their licences. Kartograf writes the lines that GUGiK and SoilGrids
require (G, or GO for sheets as GUGiK publishes them, and SG of Nogat DEV §20) into `ATTRIBUTION.txt` beside the files of each
sub-directory; the result has them in `attribution` and `sources`, and `model build`
carries them into the model. A product that fails after another succeeded gives status
`partial`; `--products` selects some of the three. Your own rasters work as well, so
this step is optional. A Kartograf without plain files is refused, and `engines list
--require 'terrain download'` says which one you have.

## 3. Make the design rain

A rain table has the columns `time_min,depth_mm`. Its shape is a Hydrolog
hyetograph type, and its depth can be supplied directly (`--total-mm`) without
IMGW or a provider-specific licence. Optional provider data add `attribution`
and `terms_notice` columns with the lines their terms require.

```bash
hydraulik rainfall build --hyetograph-type beta --total-mm 60 --duration-min 120 --output ./rain.csv --check
hydraulik rainfall build --pmaxtp-file tests/fixtures/rain/pmaxtp_fetch.json --hyetograph-type euler_ii --duration-min 60 --timestep-min 15 --probability-percent 10 --output ./rain.csv --check
```

The second call optionally takes the depth for a 60 minute rain of probability
10 % from a PMAXTP document. Hydraulik fetches no depth: you get the document of a point
in Poland from [Obserwator](https://github.com/Daldek/Obserwator), version 3.12.1 or
newer (`--method AMP` for the annual maxima), and pass its file on:

```sh
obserwator pmaxtp fetch --latitude 52.23 --longitude 21.01 --json > pmaxtp.json
hydraulik rainfall build --pmaxtp-file ./pmaxtp.json --hyetograph-type beta \
    --probability-percent 10 --duration-min 60 --output ./rain.csv
```

The result names the atlas the depth is of: `depth.edition` (`1996-2025`, the years of
its series) and `depth.fetched_at`. IMGW-PIB replaced the atlas in 2026 and the depths
differ, so say in a report which one you used. A document without an edition gives the
rain with the warning `pmaxtp_edition_unknown`: Obserwator up to 3.12.0 wrote none and
gave the depths of 1986-2015. Carrying a depth over by hand gives you no more rights to
it than its terms do.

An `euler_ii` storm (ATV-DVWK-A 118) is built from the PMAXTP depths of every
duration at that probability, from the step up to the duration, so it takes no
`--total-mm`; the duration is a whole number of steps for every shape. A PMAXTP depth
brings the lines the PMAXTP terms require (the source with the page of PMAXTP, the mark
of processed data, the monograph, the link to the PMAXTP terms): they are in
`attribution` and `terms_notice` of the result and of the table, and they follow the
rain into the model (`ATTRIBUTION.txt`), the run and every map or table exported from
it. A shape that Hydrolog already computed (`hydrolog precip hyetograph --json`) goes in
with `--hyetograph-file FILE`, its own `attribution` and `terms_notice` with it.

```sh
hydraulik rainfall build --hyetograph-file ./hyetograph.json --output ./rain.csv
```

## 4. Prepare the boundaries

A model of a coast, a lagoon or a river mouth is driven at its edge by a water level and
by the discharges of rivers. Hydraulik takes them as `hydraulik-boundary/1`
([BOUNDARY.md](BOUNDARY.md)): a NetCDF file of places (points, or the points of a line)
with UTC series of a closed set of quantities, the water level always above a named
datum with its epoch. A model of the sea (Koga) writes such files itself; `boundary
build` makes one from a producer's file, one place per file:

```bash
hydraulik boundary build --series-file tests/fixtures/boundary/obserwator_sea_level_hourly.csv --name sea --x 501000 --y 601000 --crs EPSG:2180 --datum-name 'BSCD2000(DHHN2016)' --datum-epoch 2000.0 --datum-shift-file tests/fixtures/boundary/oceanolog_sealevel_datum_shift.json --output ./sea.nc --check
hydraulik boundary build --harmonics-file tests/fixtures/boundary/oceanolog_tide_harmonics_envelope.json --name sea --x 501000 --y 601000 --crs EPSG:2180 --datum-epoch 2000.0 --constituents M2,O1 --output ./tide.nc --check
hydraulik boundary build --hydrograph-file tests/fixtures/boundary/hydrolog_node-hydrograph_J2.csv --name river --x 501000 --y 600050 --crs EPSG:2180 --start 2026-01-01T00:00:00Z --output ./river.nc --check
```

- `--series-file` is a sea level or a discharge that `obserwator series export` wrote (CSV or
  JSON). Obserwator's exports name no datum yet, so a sea level needs `--datum-name` and
  `--datum-epoch`: the datum of the gauge in Obserwator's catalog.
- `--harmonics-file` is the result of `oceanolog tide harmonics`: the tide as constituents
  with its mean level, on the datum the document names; `--datum-epoch` gives its epoch.
  Without `--constituents` the significant ones are kept.
- `--hydrograph-file` is a node table of `hydrolog route network`; `--start` is the UTC
  instant of its minute 0.
- Levels on two datums are never mixed. The only way to another datum is `--datum-shift-file`
  with the result of `oceanolog sealevel datum`, and the shift becomes a line of the
  file's `history`.
- The attribution and terms of the input travel in the file and on into the model.

`hydraulik boundary read --boundary-file ./sea.nc` describes a file: its places and
boundaries, datum, period, a summary of each series or the constituents, history and
provenance.

## 5. Build the model

The terrain must be a GeoTIFF in a metric CRS (for Poland EPSG:2180). A CRS that distorts
areas by more than 1 %, such as EPSG:3857 of web maps, is refused, because the model would
get the wrong amount of water; reproject the terrain first (`gdalwarp -t_srs EPSG:2180 -r
bilinear in.tif out.tif`). Every area in a result is that of the grid, in its projection. The grid is
aligned to `--dx-m`; a finer terrain is averaged to it, and the grid has at most 25
million cells. The domain is every cell with elevation, or `--geometry` (a polygon), or
`--bbox` with `--crs`. A cell of the domain without elevation or Manning `n` is an error.

With your own rasters, and a boundary that is closed (all rain stays in the model):

```sh
hydraulik model build --dem-file ./nmt_1m.tif --dx-m 5 --rain-file ./rain.csv \
    --curve-number-file ./cn.tif --output-dir ./model
```

`--manning-n N` or `--manning-file` set the roughness (0.04 without them),
`--curve-number-file` or `--retention-file` switch infiltration on (a gap in the
raster means no infiltration there, and a warning counts the cells; a curve number below
40, or a retention above 381 mm, is used with the notice `outside_applicability`, since
TR-55 asks for another procedure there, and one outside 0 to 100, or a negative
retention, is refused with the reason `outside_physical_range`), `--outlet-file` (lines,
points or polygons) makes the cells it touches on the edge of the domain outflow cells,
`--cross-sections-file` (lines with a column `name`) makes SFINCS write the discharge through
each line. Draw a line from the left bank to the right one, looking downstream, and the flow
of the river is positive. The value is that of the moment, every minute by default; water in a
thin sheet moves in jerks, so to add up its volume take `--series-interval-s 1`. `--map-interval-min` writes the water depth
in between, not only at the start and the end, and `--maxima-interval-min` the maxima of every
interval; the results take the maximum over all. The run must be a whole number of either
interval. A short interval also shortens the time step of SFINCS, which writes once a step at
most, so a run on large cells takes longer.
`--observation-points-file` (CSV `name,x_m,y_m`) makes SFINCS write the water level at
stations, `--recession-min` sets how long the model runs after the rain (60).

To keep your models together, put them under the models root that `hydraulik config
show` reports (`HYDRAULIK_ROOT`, default `<data_dir>/models`). Hydraulik writes there
only when you name it:

```sh
hydraulik model build --dem-file ./nmt_1m.tif --dx-m 5 --rain-file ./rain.csv \
    -o "$(hydraulik config show --json | jq -r .result.store.root)/kamiennik"
```

With the land cover and soil of step 2, Manning `n` and the curve number are made for
you:

```sh
hydraulik model build --dem-file ./data/elevation/nmt.tif --dx-m 5 --rain-file ./rain.csv \
    --landcover-file ./data/landcover/bdot10k.gpkg --hsg-file ./data/soil/hsg.tif \
    --default-hsg C --building-raise-m 3 --output-dir ./model
```

- The features are painted as classes on a grid of about 1 m and averaged into every
  cell. [LAND_COVER.md](LAND_COVER.md) has every value and its source; they are
  literature values that nobody has calibrated for Polish catchments, and `--classes-file`
  replaces any of them from a CSV.
- The soil group is the nearest cell of `--hsg-file`; `--default-hsg` fills the cells it does
  not cover, and the soil under a wetland of BDOT10k is group D. Without a soil group
  infiltration is off. On group A, forest (30) and
  shrubs (30) are below the curve number 40 of TR-55, so a cell mostly under them brings
  the notice `outside_applicability`.
- A roof is ground that the water crosses unless `--building-raise-m` raises the cells
  that are half or more under roofs. A regular grid has no building footprints, so for an
  urban model raise them (3 m is what the checks of this project used); a notice says
  when the option is 0.
- `hydraulik_manning.tif` and `hydraulik_curve-number.tif` are written beside the model,
  and the `landcover` part of the result lists the area of every class: look at both
  before you run. A `manning.tif` or `curve_number.tif` that a version before 0.2.0 left
  in the directory stays there, and the notice `old_file_name` names it.

With a water level, a tide or river discharges from step 4 (and with a rain, or without
one):

```sh
hydraulik model build --dem-file ./bay.tif --dx-m 50 --boundary-file ./sea.nc --boundary-file ./river.nc \
    --water-level-edge-file ./sea_edge.gpkg --datum-name PL-EVRF2007-NH --datum-epoch 2000.0 \
    --output-dir ./model
```

- `--boundary-file` is repeatable. The places of every water-level boundary become the points
  of `sfincs.bnd`, their series `sfincs.bzs`; a tide goes into `sfincs.bca` with
  Delft3D's constituent names (a name SFINCS does not know is refused) and its mean level
  into `sfincs.bzs`. The edge cells that `--water-level-edge-file` touches take that level,
  as `--outlet-file` chooses its cells. A discharge place is a point source (`sfincs.src`,
  `sfincs.dis`) and must lie inside the domain, off its edge.
- `--datum-name` and `--datum-epoch` name the datum of the terrain: every water level
  must be on it, else `datum_mismatch`; shift a level beforehand with `boundary build
  --datum-shift-file`. The water levels are all time series or all a tide; `u`, `v`,
  `salinity` and `temperature` are refused (SFINCS does not take them).
- The model runs over the common span of the time series, or from `--start` to `--end`
  inside it (UTC, ISO 8601); a tide alone needs `--end`, and `--start` unless its day
  may be 2000-01-01. Every time in the model counts from that start (`tref`), and a rain
  starts with it. A gap in a series is bridged in time, and the result counts the values
  filled.
- The water starts at the first level of the nearest boundary point (of a tide, its mean
  level) wherever the sea reaches from the edge over cells below that level; the rest
  starts dry, a polder behind a dike too (`sfincs.rst`, `boundary.initial_level`, notice
  `initial_level`). A dike narrower than a cell is averaged away: look at the grid, or a
  polder fills through it. For another start take `rstfile` out of `sfincs.inp` and set
  `zsini`. A model without a water level starts dry whatever its height.
- A water-level point further from the model than the diagonal of its grid is the warning
  `boundary_points_far`: swapped coordinates, or a gauge of another shore.
- The rotation of the Earth is left out (no `latitude` in `sfincs.inp`): right for a town or
  a valley. In a lagoon or on an open coast of tens of kilometres set `latitude` by hand.
- The result has a `boundary` part with the files, the points, the edge cells, the
  period and the constituents.

The model's `ATTRIBUTION.txt` and the `attribution` and `terms_notice` of the result
hold the lines of Nogat DEV §20 of every input: those of the rain table and the boundary
files, those of the `ATTRIBUTION.txt` beside each other input file (Kartograf leaves one
in every directory of step 2: one G names „NMT, BDOT10k”, SG follows it) and the tags
`attribution` and `terms_notice` of a raster. A raster you derived yourself carries no
lines unless you copy the `ATTRIBUTION.txt` of its source beside it.

## 6. Run SFINCS and read the results

```sh
hydraulik engines list --require 'model run'
hydraulik model run --model-dir ./model --output-dir ./run
hydraulik results read --run-dir ./run --thresholds-m 0.1,0.3,0.5
hydraulik results export --run-dir ./run --variable max_depth --output ./hmax.tif
hydraulik results export --run-dir ./run --variable stations --output ./stations.csv
```

`model run` writes `sfincs_map.nc`, `sfincs_his.nc` (with stations) and `sfincs.log`
only when SFINCS finished and its map can be read. `results read` gives the largest
depth with the highest water level there, the largest velocity, the area flooded deeper
than each threshold, the maximum at each station and the water balance. `results export`
writes `max_depth`, `max_water_level` (above the datum of the terrain, for a cross-section
or a flood line), `max_velocity`, `final_depth` or `infiltration` as a GeoTIFF for QGIS, or the series of the `stations` or `cross_sections` as CSV.
`--output-dir` may be the model directory itself, but not a directory below it, since a
run copies the model directory.

Read the balance first. It is `rain - infiltration - stored = residual`. In a closed
model the residual is the numerical error, and above 1 % of the rain it is flagged
(`flags` in the result); with outflow cells it is the water that left. A model forced at
its boundary (a water level or a point source, `balance.forcing`) exchanges water that
the map does not hold, so its residual is no check and raises no flag.

**The first 50 mm of a rain do not run off.** Water moves out of a cell only when it stands
deeper than SFINCS's wet/dry threshold (`huthresh`), 5 cm in every model that `model
build` writes, and shallower water is not in the map. A rain of 40 mm therefore stays
where it fell, on any slope, and floods nothing (the notice `no_flooding`); of a larger
one each cell keeps the first 50 mm that did not infiltrate. The runoff is too small by
that much, and the depths and flooded areas with it, the more so the lighter the rain: do
not read a dry map as a safe one.

## 7. Run a sewer network on its own

The network table has one row per node, upstream first, and one row with an empty `to`
for the outfall: `name,x_m,y_m,rim_m,depth_m,to,diameter_m`. The inflow is a hydrograph
table, `time_min,discharge_m3_per_s`, applied at one node. The table of one node of
`hydrolog route network --output-dir DIR` (which writes
`hydrolog_node-hydrograph_<id>.csv` for every node of a river network) is read as it is.

```bash
hydraulik swmm run --network-file tests/fixtures/swmm/network_chain.csv --inflow-file tests/fixtures/hydrolog/out/hydrolog_node-hydrograph_OUT.csv --inflow-node J1 --output-dir ./swmm --check
```

Without `--check` it writes `network.inp` and `network.rpt` and reports the water
balance of SWMM, the peaks of every node and conduit and, as a notice, a continuity error
above 5 %. The run lasts until 10 minutes (`--recession-min`) after the hydrograph.
`--inp-file FILE` runs your own SWMM input (SI units, `FLOW_UNITS CMS`) instead of a table;
then `--inflow-file` is optional and the node may be any node of the file.

## 8. Couple the model and the network

This works for the user's own SWMM sewer network, but the coupling is not
offered to others. A network that surcharges returns water to the street.
It needs the shared library of your own SFINCS build, which the recipe installs beside
the executable ([build SFINCS](#build-sfincs); `HYDRAULIK_SFINCS_LIBRARY` names another
build), and `pyswmm`.
The model comes from step 5; the table is as in step 7 and its `x_m`, `y_m`
must lie in the CRS of the model, `rim_m` being the ground.

```sh
hydraulik engines list --require 'model couple'
hydraulik model couple --model-dir ./model --network-file ./network.csv --output-dir ./coupled --check
hydraulik model couple --model-dir ./model --network-file ./network.csv --output-dir ./coupled
```

`--check` says which nodes lie on the domain, which are outside it (they take part in the
network only) and what is missing. Every `--exchange-interval-s` (default 1 s) the nodes
take water from the cell they lie on and hand back what SWMM floods out of a full node.
The volumes are exchanged, not the rates, so the interface adds no mass error.

The unit in which the SFINCS library takes water from outside (`qext`: m/s in v2.4.1, m3/s in
newer builds) is measured on a model of nine cells before the run, which takes about a
second.

Water that comes from outside the model, for example the routed hydrograph of a
catchment that the grid does not cover, enters one node with `--inflow-file FILE
--inflow-node NODE`:

```sh
hydraulik model couple --model-dir ./model --network-file ./network.csv \
    --inflow-file ./OUT.csv --inflow-node J1 --output-dir ./coupled
```

The table is the one of step 7 and its time is elapsed time from the start of the model
run, as in the rain table. It has a term of its own in the balance
(`network_inflow_m3`); a hydrograph that outlasts the run is cut, with a notice. One that ends
before the run is zero from then on; above 1 % of its peak the warning
`inflow_ends_above_zero` says so. Do not
give the rain of the catchment that the hydrograph came from to the surface as well: no
check can see that the water is counted twice.

Your own SWMM input (`--inp-file`) runs from its own `START_DATE` and `START_TIME`, so
the dates of its `[TIMESERIES]` and the patterns of its dry weather flow hold, and for as
long as the model. The water it brings itself (`[INFLOWS]`, `[DWF]`, `[RDII]`,
`[GROUNDWATER]`, `[SUBCATCHMENTS]`) is in `network_inflow_m3` too, and a notice names it;
the runoff of `[SUBCATCHMENTS]` inside the model is a warning, since SFINCS already has
that rain.

How to read the result (`hydraulik-couple/1`):

- `balance` books the water: rain, infiltration, surface, network, outfall, exchange and
  the external inflow. `total_error_percent` is the residual against the water that came
  in; above 1 % a flag says so, and SWMM's own continuity error is a separate notice.
- Per node, `exchanged_m3` is the NET volume from the street into the network (negative
  where the network gave water back to the street). `flooded_m3` is GROSS: a flooding manhole
  takes water back whenever the pipe has room, so it can be several times the net volume.
  Use `exchanged_m3`.
- Notices to act on: `exchange_oscillation` (more than 20 sign changes of one node's
  exchange: shorten `--exchange-interval-s`), `numerical_spike`, `nodes_outside_domain`,
  `nodes_on_outflow` (what floods out of a node on an outflow cell leaves the model at once
  and is not on the map), `flooding_lost` and `continuity_error`. `outside_applicability` of `exchange_law` says
  that water stood deeper over a manhole than the 0.062 of its diameter for which
  Rubinato et al. (2017) tested the free weir; it counts the evaluations and names the
  first node and time.
- `hydraulik_coupling.csv` in the output directory is the exchange of every node and
  interval (a `coupling.csv` of a version before 0.2.0 stays, named by the notice
  `old_file_name`), and `sfincs_map.nc` is read with `results read --run-dir ./coupled` as
  for a run without the network.

The coupled run happens in a process of its own, because SFINCS keeps its state in global
variables. Most options (`--mode`, `--relaxation`, the weir and orifice coefficients of a
manhole, `--surcharge-method`) have defaults for a manhole and are described by `hydraulik
commands schema --command 'model couple'`. The result is a screening: the description of
the inlets is the main uncertainty.

## 9. D-Flow FM from Python

D-Flow FM, Deltares' engine on unstructured meshes, takes the same boundary files. No
command drives it yet; Koga and your scripts call `hydraulik.engines.dflowfm` (the extra
`dflowfm`). Its files are not those of SFINCS, its inputs are: a mesh of a domain
polygon (with islands and refinement zones) and bathymetry samples, the model
definition (`.mdu`), the boundaries (`.pli` and `.bc`, a tide as constituents with its
mean level as `A0`), point sources as laterals or discharges across a line, wind and
pressure fields (`MeteoField`), the initial water level and observation points. On
macOS the mesh library (meshkernel) needs Homebrew's OpenMP runtime, `brew install
libomp`, and must run before pyswmm is imported in the same process (see
[installation and engines](#installation-and-engines)).

```python
import tempfile
from pathlib import Path

import numpy as np

from hydraulik.attribution import Attribution
from hydraulik.boundary.netcdf import read_boundary_file
from hydraulik.engines.dflowfm import DflowfmInputs, write_model
from hydraulik.testing import TOY_CRS, TOY_DATUM, TOY_EXTENT_M, write_boundary

west, south, east, north = TOY_EXTENT_M
x, y = np.meshgrid(
    np.arange(west - 100.0, east + 101.0, 20.0),
    np.arange(south - 100.0, north + 101.0, 20.0),
)
bed = 2.0 - 6.0 * (y - south) / (north - south)  # falls to the sea in the north
with tempfile.TemporaryDirectory() as folder:
    boundary = read_boundary_file(write_boundary(Path(folder) / "bay.nc"))
    model = write_model(
        Path(folder) / "model",
        DflowfmInputs(
            crs=TOY_CRS,
            domain=((west, south), (east, south), (east, north), (west, north)),
            cell_size_m=100.0,
            bathymetry_x_m=x.ravel(),
            bathymetry_y_m=y.ravel(),
            bathymetry_z_m=bed.ravel(),
            bathymetry_datum=TOY_DATUM,
            boundaries=(boundary,),
            discharge_edges={"river": ((500950.0, south), (501050.0, south))},
            initial_water_level_m=0.2,
            courant_time_s=120.0,  # wave-Courant refinement on the samples
            attribution=Attribution(("Bathymetry: soundings of the bay, 2026",)),
            name="bay",
        ),
    )
    print(sorted(model.files.values()), model.mesh.faces)
```

The bathymetry must be on the datum of every water level, as for SFINCS, and the CRS
projected (metres). A water-level line must follow the outline of the mesh; a lone gauge
takes the edge you give in `water_level_edges`. A discharge is a point source in the
cell that holds its place, unless its boundary is one place and you give the line it
enters across in `discharge_edges` (a river at the edge of the domain): then it is the
discharge of the whole line, which D-Flow FM shares among the cells along it; the line
must follow the outline too. `initial_water_level_m` is where the water starts, above
the datum of the bathymetry; left out, it is the mean over the water-level places of
each place's level at the model start (a series interpolated linearly to the start, a
harmonic place its mean level `A0`), and 0 without a water-level boundary. The mesh is
the base cells of `cell_size_m` unless you refine it: `courant_time_s` (none by
default, 120 s is usual) refines it by the wave Courant number of the samples, each cell
halved at most `refinement_levels` times (3). `attribution` takes the lines of the data
that the bathymetry, the domain and the meteo came from; they go to the model's
`ATTRIBUTION.txt` with those of the boundaries. The model runs over the common span of
the series unless `start_s` and `stop_s` say otherwise.

A domain can leave out the land inside its outline (`holes`, the islands) and refine
its mesh in zones you draw (`refinement_zones`). In each `RefinementZone` the base cells
are halved until they are no larger than its `size_m`; where zones overlap the smaller
size wins, and triangles join the finer faces to the coarser ones. The zones replace the
wave-Courant refinement, so leave `courant_time_s` out. A face stays in the mesh when its
centre lies in the domain and on none of its holes: the mesh follows the outline and the
islands to half a face, and an open boundary drawn on the outline meets the edges of the
faces that straddle it. `read_domain` and `read_refinement_zones` read both from vector
files in any CRS (they need the extra `model` too): the domain is one polygon whose
interior rings are the holes, every zone a polygon with its size in the field `size_m`
(`layer=` and `size_field=` name others).

```python
import tempfile
from pathlib import Path

import geopandas
import numpy as np
from shapely import LineString, Point, Polygon

from hydraulik.boundary.model import utc_seconds
from hydraulik.engines.dflowfm import (
    DflowfmInputs,
    read_domain,
    read_refinement_zones,
    write_model,
)
from hydraulik.testing import TOY_CRS

lagoon = Polygon(
    [(500000, 600000), (506000, 600000), (506000, 604000), (500000, 604000)],
    holes=[Point(502000, 602000).buffer(700).exterior.coords],  # an island
)
zones = geopandas.GeoDataFrame(
    {"size_m": [200, 50]},  # a shallow bay and the channel dredged through it
    geometry=[
        Point(504500, 602000).buffer(1500),
        LineString([(503000, 600000), (506000, 603000)]).buffer(300),
    ],
    crs=TOY_CRS,
)
x, y = np.meshgrid(
    np.arange(499500.0, 506501.0, 100.0), np.arange(599500.0, 604501.0, 100.0)
)
with tempfile.TemporaryDirectory() as folder:
    domain_file, zones_file = Path(folder) / "domain.gpkg", Path(folder) / "refine.gpkg"
    geopandas.GeoDataFrame(geometry=[lagoon], crs=TOY_CRS).to_file(domain_file)
    zones.to_file(zones_file)
    outline, holes = read_domain(domain_file, TOY_CRS)
    model = write_model(
        Path(folder) / "model",
        DflowfmInputs(
            crs=TOY_CRS,
            domain=outline,
            holes=holes,
            cell_size_m=400.0,  # the faces outside the zones
            refinement_zones=read_refinement_zones(zones_file, TOY_CRS),
            bathymetry_x_m=x.ravel(),
            bathymetry_y_m=y.ravel(),
            bathymetry_z_m=np.full(x.size, -3.0),
            start_s=utc_seconds("2026-01-01T00:00:00Z"),
            stop_s=utc_seconds("2026-01-02T00:00:00Z"),
            name="lagoon",
        ),
    )
    print(model.mesh.faces, model.mesh.min_cell_size_m, model.mesh.detached_faces)
```

`model.mesh` tells what came out besides the size: `detached_faces` counts the faces
outside the largest connected part (a channel narrower than its faces has cut the domain
apart: refine it), and `closed_loops` the holes or notches of the outline too small to
stay open (MeshKernel and D-Flow FM would make one face of each, so the faces they left
out come back as water). `max_cos_phi` is the worst angle of a link to its edge (its
cosine; 0 is a right angle): D-Flow FM stops on a mesh above 0.5 ("network is not
orthogonal"), so `write_model` refuses one first (`calculation_error`,
`mesh_not_orthogonal`, with the place). The faces on the outline reach up to half a
face over the land, so give bathymetry samples beyond it, but not far: MeshKernel
triangulates every sample, about 2 KB of memory each (1.2 million samples took 2.3 GB),
so leave out those away from the domain.

To run it you need the engine. There is no free image, so Hydraulik ships a recipe that
builds one from the Delft3D sources of `DIMRset_2027.01` (Docker with BuildKit, about
25-35 GB of disk and 3-10 hours): the hint of `hydraulik engines list` names the script,
and `bash <recipe dir>/build-dflowfm.sh --check` prints every step without doing any.
Or set `HYDRAULIK_DFLOWFM_EXE` to a `dflowfm` you built. The container runs as you
(`--user <uid>:<gid>`), or as its root under rootless Docker, whose root is already you;
the detail of `engines list` says `rootless Docker` then. Then:

```py
from hydraulik.engines.detect import detect_dflowfm
from hydraulik.engines.dflowfm import read_results, run_model
from hydraulik.settings import load_settings

settings = load_settings()
status, install = detect_dflowfm(settings)  # install is None: see status.hint
run = run_model(
    install, "./model", "./run", timeout_s=settings.value("dflowfm.timeout_s")
)
results = read_results("./run")  # maxima per face, the series of each station
```

A run counts only when D-Flow FM exits with 0, its `.dia` file has no `** ERROR` or
`** FATAL` line and the map and history files reach the end of the run: D-Flow FM can
exit with 0 after an error.

## 10. When something fails

| You see | Do |
|---|---|
| `validation_error` (2) | read `message` and `details`: the option is named, with its range or the allowed values |
| `not_found` (3) | a path is wrong; paths in the error are as you gave them |
| `conflict` (4), `output_exists` | choose another `--output-dir` or give `--force` |
| `missing_dependency` (6) | `hydraulik engines list` names the engine or extra, and the hint the fix |
| `calculation_error` (13) | an engine run failed; the error carries the end of its log |
| exit 10, `partial` | some items succeeded and some failed; `items` says which |

## Installation and engines

Install Python 3.12 or newer and uv, then the released core CLI:

```sh
uv tool install --python 3.12 'hydraulik @ git+https://github.com/Daldek/Hydraulik@v0.4.0'
hydraulik --version
```

In a Python project:
`uv add 'hydraulik @ git+https://github.com/Daldek/Hydraulik@v0.4.0'`.
Extras: `model` (rasters and
vectors), `sfincs` (read results), `dflowfm` (D-Flow FM model files),
`swmm` (pyswmm), `rainfall` (Hydrolog), `all`.
The `swmm` extra works for local use; Hydraulik does not offer a SWMM service to others.
On macOS, meshkernel (extra `dflowfm`) needs `brew install libomp`; pyswmm's
OpenMP runtime conflicts with meshkernel if pyswmm is imported first in one
process. Write the D-Flow FM model before importing pyswmm, or use separate
processes.

`hydraulik commands list --json` lists the summary of the catalog,
`hydraulik-command-list/1`, inside a `hydraulik-result/1` envelope; `hydraulik
commands schema --command 'config show' --lang en` describes one command
(`hydraulik-commands/1`) and `hydraulik config show --lang en` explains how
settings were resolved. In Python:

```python
import hydraulik

catalog = hydraulik.list_commands().to_dict()
print([command["name"] for command in catalog["commands"]])
```

Every command prints one JSON document with `--json`; logs go to stderr. On
error stdout is empty and the last line of stderr is the error document.
The full workflow starts at [step 1](#1-check-what-the-machine-has); every
writing command has `--check` so you can inspect its plan first.

### Build SFINCS

Hydraulik runs only a SFINCS that you compiled from its GPL-3.0 source; it never uses a
ready-made image or binary, from Deltares or anyone else ([ADR-0019](decisions/0019-sfincs-only-own-build.md)). The package ships
the recipe that builds it on Linux, `build-sfincs.sh`; the hint of `hydraulik engines
list` prints the command with the path of the recipe in your installation. It needs
gfortran, gcc, make, autoconf, automake, libtool, pkg-config, git, curl and the netCDF-C
development files, about 1 GB of disk and a few minutes. On Debian or Ubuntu:

```sh
sudo apt install gfortran gcc make autoconf automake libtool pkg-config git curl libnetcdf-dev
hydraulik engines list --lang en   # the hint of sfincs: bash <recipe>/build-sfincs.sh --prefix DIR
mkdir -p ~/build && cd ~/build      # the sources and the build log go here
bash <recipe>/build-sfincs.sh --prefix ~/opt/sfincs-v2.4.1 --check   # the plan, nothing runs
bash <recipe>/build-sfincs.sh --prefix ~/opt/sfincs-v2.4.1
export HYDRAULIK_SFINCS_EXE=~/opt/sfincs-v2.4.1/bin/sfincs
hydraulik engines list --require 'model run'
hydraulik engines list --require 'model couple'
```

The recipe builds netCDF-Fortran 4.6.1 into the prefix, clones SFINCS v2.4.1 and checks
its commit (`--tag` builds another release), configures it with OpenMP,
`--disable-openacc` and `--enable-shared`, runs `make` with one job and installs
`bin/sfincs` and `lib/libsfincs.so`. `engines list` then finds the executable and, beside
it, the library of `model couple`. Keep the variable in your shell profile, or set
`sfincs.exe` in `nogat.toml`. `NOTES.txt` next to the script has
the details and what the GPL asks of you when you share the build. A SFINCS you compiled
otherwise works the same: name it in `HYDRAULIK_SFINCS_EXE`, with its `libsfincs` in
`<prefix>/lib` or named in `HYDRAULIK_SFINCS_LIBRARY`.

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

### Settings

Settings come from, in order: a command-line option, `HYDRAULIK_<KEY>` (the
shared keys `lang`, `data_dir` and `log_level` also `NOGAT_LANG`, `NOGAT_DATA_DIR`,
`NOGAT_LOG_LEVEL`), the
`[hydraulik]` table of `nogat.toml` in the user configuration folder (or the file in
`NOGAT_CONFIG`; the shared keys also the `[nogat]` table), the default. The key
`sfincs.exe` is the variable `HYDRAULIK_SFINCS_EXE`. `hydraulik config show` lists
every setting with its value, its `source` (`option`, `env`, `file` or `default`) and
the `name` of the variable or the table it came from. Hydraulik needs no credentials and keeps no
store or cache. It reports a models root as `store` of `config show` (`root`,
`source`, `name`, `exists`, `size_bytes`), and no command writes there unless you name
it in `--output-dir` ([build the model](#5-build-the-model)).

| Variable | Meaning | Default |
|---|---|---|
| `NOGAT_CONFIG` | settings file | `nogat.toml` in the user configuration folder |
| `HYDRAULIK_LANG`, `NOGAT_LANG` | language of human-readable output, `pl` or `en` | `pl` |
| `HYDRAULIK_DATA_DIR`, `NOGAT_DATA_DIR` | data folder shared by the Nogat tools (`~` expanded) | the user data folder of `nogat` (`~/.local/share/nogat` on Linux) |
| `HYDRAULIK_ROOT` | models root that `config show` reports (`~` expanded) | `<data_dir>/models` |
| `HYDRAULIK_LOG_LEVEL`, `NOGAT_LOG_LEVEL` | `debug`, `info`, `warning`, `error` | `warning` |
| `HYDRAULIK_SFINCS_EXE` | SFINCS executable that you compiled ([build SFINCS](#build-sfincs)) | `sfincs` on `PATH` |
| `HYDRAULIK_SFINCS_LIBRARY` | `libsfincs` for the coupling | the library beside the executable (`<prefix>/lib`) |
| `HYDRAULIK_SFINCS_QEXT_UNIT` | unit of `qext` in that library, `m3s` or `ms`; another measured unit stops `model couple` | measured |
| `HYDRAULIK_SFINCS_TIMEOUT_S`, `HYDRAULIK_SFINCS_THREADS` | run timeout, OpenMP threads | 7200, all cores |
| `HYDRAULIK_DFLOWFM_EXE` | D-Flow FM executable (`dflowfm`) | `dflowfm` on `PATH` |
| `HYDRAULIK_DFLOWFM_IMAGE` | Docker image used when there is no executable | `hydraulik/dflowfm:dimrset_2027.01` (built by the recipe) |
| `HYDRAULIK_DFLOWFM_TIMEOUT_S`, `HYDRAULIK_DFLOWFM_THREADS` | run timeout, OpenMP threads | 7200, the engine's default |
| `HYDRAULIK_DOCKER_EXE` | Docker command of the D-Flow FM image | `docker` |
| `HYDRAULIK_KARTOGRAF_EXE`, `HYDRAULIK_KARTOGRAF_TIMEOUT_S` | Kartograf command, download timeout | `kartograf` on `PATH`, 3600 |

### Engines are external

Hydraulik never bundles, installs or downloads an engine (ECO-041). It looks for
them and says what is missing:

| Engine | Found through | Licence |
|---|---|---|
| SFINCS executable | `HYDRAULIK_SFINCS_EXE`, `[hydraulik] sfincs.exe`, or `sfincs` on `PATH`: only an executable you compiled from the GPL source, with the recipe shipped in the package (`hydraulik/_data/sfincs/build-sfincs.sh`, [build SFINCS](#build-sfincs)) or otherwise; never an image or a downloaded binary | GPL-3.0 (the source and your build); the recipe is MIT |
| SFINCS shared library (coupling only) | beside the executable (`<prefix>/lib/libsfincs.so`, as the recipe installs it), or `HYDRAULIK_SFINCS_LIBRARY` | GPL-3.0 |
| D-Flow FM | `HYDRAULIK_DFLOWFM_EXE`, `dflowfm` on `PATH`, or the Docker image `HYDRAULIK_DFLOWFM_IMAGE` that you built with the recipe shipped in the package (`hydraulik/_data/dflowfm/build-dflowfm.sh`; Docker with BuildKit, about 25-35 GB of disk and 3-10 h; `--check` prints the plan and runs nothing). Hydraulik is written for the release `DIMRset_2027.01`; another release is found, with a hint | AGPL-3.0-only (D-Flow FM), GPL-3.0 and LGPL-2.1 (other Delft3D parts); the recipe is MIT; the image holds Intel runtimes and Triangle under their own terms, see `NOTES.txt` of the recipe |
| SWMM | the `swmm` extra (`pyswmm`, with `swmm-toolkit`), for the user's own work only; not offered to others | BSD-2-Clause, CC0-1.0 and MIT or Apache-2.0 |
| `hydromt_sfincs` | not used by Hydraulik; install it yourself if you build subgrid models with it | GPL-3.0 |

The D-Flow FM image runs with `--user <uid>:<gid>` of the caller so that the results are
yours; under rootless Docker (`docker info` lists `name=rootless`) the container keeps
its root, which the daemon already maps to you. `engines list` says which it found.

## Capabilities

| Task | CLI | Python function | Writes |
|---|---|---|---|
| List the commands | `commands list` | `hydraulik.list_commands` | nothing |
| Describe one command | `commands schema` | `hydraulik.command_schema` | nothing |
| Render AGENTS.md, llms.txt or the block for another repository | `commands guide` | `hydraulik.render_guide` | `--inject` only |
| Show the settings and their sources | `config show` | `hydraulik.show_config` | nothing |
| Report the engines and packages found, and what each command needs | `engines list` | `hydraulik.list_engines` | nothing |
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
- `hydraulik commands list --json` is the summary of the catalog
  (`hydraulik-command-list/1`); `hydraulik commands schema --command '<group>
  <verb>' --json` is one command with its options, effects, errors and examples.
  No engine, network or credentials are needed. Every result envelope carries
  the command's `computation_version` and, when a formula gave the result, its
  `formula_versions`.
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
  a gauge; Hydraulik uses Hydrolog as a library and reads the files of all three
  (`rainfall build`, `boundary build`). Koga, the model of the Baltic Sea, writes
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

Hydraulik is MIT. You can use your own terrain and rainfall without IMGW or any
non-commercial data licence. If you choose NMT and BDOT10k (land cover, roads)
from GUGiK, they allow free reuse with attribution: the line G, and SG for the soil
groups of SoilGrids, which Kartograf writes beside the files and every model made from
them carries on. Optional PMAXTP data from
IMGW-PIB carries its own terms („Regulamin udostępniania danych projektu PMAXTP”,
<https://klimat.imgw.pl/opady-maksymalne>). Results are written only where you
point `--output-dir` or `--output`. A boundary file carries the lines of its
producers (`attribution`, `terms_notice`), and every model made from it carries
them on.

Every product made from a PMAXTP depth carries, verbatim and in Polish, the source
line with the address of the PMAXTP page, the mark that the data were processed, the
citation of the PMAXTP monograph and the link to the PMAXTP terms: the rain table, the model
directory, the run and every exported map or table (the fields `attribution` and
`terms_notice` of the result, the trailing CSV columns of the same names, the GeoTIFF
tags of the same names, `ATTRIBUTION.txt` in a model or run directory; see
[ADR-0012](https://github.com/Daldek/Hydraulik/blob/main/docs/decisions/0012-provider-attribution.md)).
Keep them with whatever you publish from these files.

## Documentation

- [Walkthrough](#1-check-what-the-machine-has): the tasks of a flood study, command by command
- [CHANGELOG](https://github.com/Daldek/Hydraulik/blob/main/docs/CHANGELOG.md)
- [DECISIONS](https://github.com/Daldek/Hydraulik/blob/main/docs/DECISIONS.md): why the
  tool is built the way it is
- [Land cover to Manning n and curve number](https://github.com/Daldek/Hydraulik/blob/main/docs/LAND_COVER.md):
  the method, every value and its source
- [FORMULAS](https://github.com/Daldek/Hydraulik/blob/main/docs/FORMULAS.md): every
  formula with its equation, constants, ranges and sources (generated from the specs)
- [BOUNDARY](https://github.com/Daldek/Hydraulik/blob/main/docs/BOUNDARY.md): the
  contract `hydraulik-boundary/1`, its kinds, quantities, datums and producers

## Development

See [CLAUDE.md](https://github.com/Daldek/Hydraulik/blob/main/CLAUDE.md). The gate is
`scripts/gate.sh`; contributions follow
[CONTRIBUTING.md](https://github.com/Daldek/Hydraulik/blob/main/CONTRIBUTING.md).

## Status, licence, author

Alpha: release `0.4.0` (tag `v0.4.0`); registry status `research`.
Semantic versioning applies: in 0.y a minor release may break the public interface,
from 1.0.0 only a major one. A tool depends on it by its tag,
`hydraulik @ git+https://github.com/Daldek/Hydraulik@v0.4.0` (Nogat REL-5.1). MIT
licence, see [LICENSE](https://github.com/Daldek/Hydraulik/blob/main/LICENSE).
Author: Piotr de Bever.
