# Using Hydraulik

This guide follows the tasks, in the order of a flood study. The options of every
command are not repeated here: `hydraulik commands schema --command '<group> <verb>'`
lists them with their ranges, defaults, rules and errors, and `hydraulik <group> <verb>
--help` prints the same for a person. Install, settings and the engines Hydraulik looks
for are in the [README](../README.md).

Rules that hold for every command:

- A command that writes has `--check`: it prints the plan (the files it would write,
  the steps, `blockers` for whatever is missing) and writes nothing. Exit 0 with a
  blocker means the plan is fine and the machine is not ready.
- Data goes only to `--output-dir` (a directory) or `--output` (one file). A file that
  exists stops the call, before the first byte is written, unless you give `--force`.
- `--json` prints one `hydraulik-result/1` envelope on stdout; logs go to stderr. On an
  error stdout is empty and the last line of stderr is the `hydraulik-error/1` document,
  with `code`, `details.reason` and a `hint`.
- Human-readable text is Polish unless `--lang en` or `HYDRAULIK_LANG=en`; JSON is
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
hydraulik engines check
hydraulik engines check --require 'model run'
```

The first call lists the SFINCS executable (or Docker image), the SFINCS library,
D-Flow FM (`d-flow-fm`), the Kartograf command and the Python packages found, and for
every command what it still needs. `--require` makes the exit code non-zero when that
command cannot run. Hydraulik does not install engines; see "Engines are external" in
the README and step 9 for D-Flow FM.

## 2. Get the terrain, the land cover and the soil

Kartograf downloads the digital elevation model (DEM, Polish NMT), the BDOT10k land
cover and the hydrologic soil groups of an area. Hydraulik starts it as a program, so
it must be a Kartograf that writes plain files with `--output-dir`.

```bash
hydraulik terrain download --bbox 361500,504000,363000,505500 --crs EPSG:2180 --output-dir ./data --check
```

Without `--check` each product goes to its own sub-directory, `data/elevation`,
`data/landcover` and `data/soil`. The result lists the files with their `sha256`, the
sources with their licences and the attribution to print. A product that fails after
another succeeded gives status `partial`; `--products` selects some of the three. Your
own rasters work as well, so this step is optional. A Kartograf without plain files is
refused, and `engines check --require 'terrain download'` says which one you have.

## 3. Make the design rain

A rain table has the columns `time_min,depth_mm`. Its shape is a Hydrolog hyetograph
type, its depth is yours or the PMAXTP depth of IMGW-PIB. A table made from provider
data has two more columns, `attribution` and `terms_notice`, with the lines the
provider's terms require.

```bash
hydraulik rainfall build --hyetograph-type beta --total-mm 40 --duration-min 120 --output ./rain.csv --check
hydraulik rainfall build --pmaxtp tests/fixtures/rain/pmaxtp_fetch.json --hyetograph-type euler_ii --duration-min 60 --timestep-min 15 --probability-percent 10 --output ./rain.csv --check
```

The second call takes the depth for a 60 minute rain of probability 10 % from the
document of `obserwator pmaxtp fetch --json`; with `--latitude` and `--longitude` instead of
`--pmaxtp` and with Obserwator installed it fetches the depth for a point (that needs the
network). An `euler_ii` storm (ATV-DVWK-A 118) is built from the PMAXTP depths of every
duration at that probability, from the step up to the duration, so it takes no
`--total-mm`; the duration is a whole number of steps for every shape. A PMAXTP depth
brings the lines the PMAXTP terms require (the source with the page of PMAXTP, the mark
of processed data, the monograph, the link to the PMAXTP terms): they are in
`attribution` and `terms_notice` of the result and of the table, and they follow the
rain into the model (`ATTRIBUTION.txt`), the run and every map or table exported from
it. A shape that Hydrolog already computed (`hydrolog precip hyetograph --json`) goes in
with `--hyetograph FILE`, its own `attribution` and `terms_notice` with it.

```sh
hydraulik rainfall build --hyetograph-type euler_ii --latitude 52.23 --longitude 21.01 \
    --probability-percent 10 --duration-min 60 --output ./rain.csv
hydraulik rainfall build --hyetograph ./hyetograph.json --output ./rain.csv
```

## 4. Prepare the boundaries

A model of a coast, a lagoon or a river mouth is driven at its edge by a water level and
by the discharges of rivers. Hydraulik takes them as `hydraulik-boundary/1`
([BOUNDARY.md](BOUNDARY.md)): a NetCDF file of places (points, or the points of a line)
with UTC series of a closed set of quantities, the water level always above a named
datum with its epoch. A model of the sea (Koga) writes such files itself; `boundary
build` makes one from a producer's file, one place per file:

```bash
hydraulik boundary build --series tests/fixtures/boundary/obserwator_sea_level_hourly.csv --name sea --x 501000 --y 601000 --crs EPSG:2180 --datum-name 'BSCD2000(DHHN2016)' --datum-epoch 2000.0 --datum-shift tests/fixtures/boundary/oceanolog_sealevel_datum_shift.json --output ./sea.nc --check
hydraulik boundary build --harmonics tests/fixtures/boundary/oceanolog_tide_harmonics_envelope.json --name sea --x 501000 --y 601000 --crs EPSG:2180 --datum-epoch 2000.0 --constituents M2,O1 --output ./tide.nc --check
hydraulik boundary build --hydrograph tests/fixtures/boundary/hydrolog_node-hydrograph_J2.csv --name river --x 501000 --y 600050 --crs EPSG:2180 --start 2026-01-01T00:00:00Z --output ./river.nc --check
```

- `--series` is a sea level or a discharge that `obserwator series export` wrote (CSV or
  JSON). Obserwator's exports name no datum yet, so a sea level needs `--datum-name` and
  `--datum-epoch`: the datum of the gauge in Obserwator's catalog.
- `--harmonics` is the result of `oceanolog tide harmonics`: the tide as constituents
  with its mean level, on the datum the document names; `--datum-epoch` gives its epoch.
  Without `--constituents` the significant ones are kept.
- `--hydrograph` is a node table of `hydrolog route network`; `--start` is the UTC
  instant of its minute 0.
- Levels on two datums are never mixed. The only way to another datum is `--datum-shift`
  with the result of `oceanolog sealevel datum`, and the shift becomes a line of the
  file's `history`.
- The attribution and terms of the input travel in the file and on into the model.

`hydraulik boundary read --boundary ./sea.nc` describes a file: its places and
boundaries, datum, period, a summary of each series or the constituents, history and
provenance.

## 5. Build the model

The terrain must be a GeoTIFF in a metric CRS (for Poland EPSG:2180). The grid is
aligned to `--dx-m`; a finer terrain is averaged to it, and the grid has at most 25
million cells. The domain is every cell with elevation, or `--geometry` (a polygon), or
`--bbox` with `--crs`. A cell of the domain without elevation or Manning `n` is an error.

With your own rasters, and a boundary that is closed (all rain stays in the model):

```sh
hydraulik model build --dem ./nmt_1m.tif --dx-m 5 --rain ./rain.csv \
    --curve-number-raster ./cn.tif --output-dir ./model
```

`--manning N` or `--manning-raster` set the roughness (0.04 without them),
`--curve-number-raster` or `--retention-mm-raster` switch infiltration on (a gap in the
raster means no infiltration there, and a warning counts the cells), `--outlet` (lines,
points or polygons) makes the cells it touches on the edge of the domain outflow cells,
`--observation-points` (CSV `name,x_m,y_m`) makes SFINCS write the water level at
stations, `--recession-min` sets how long the model runs after the rain (60).

With the land cover and soil of step 2, Manning `n` and the curve number are made for
you:

```sh
hydraulik model build --dem ./data/elevation/nmt.tif --dx-m 5 --rain ./rain.csv \
    --landcover ./data/landcover/bdot10k.gpkg --hsg ./data/soil/hsg.tif \
    --default-hsg C --building-raise-m 3 --output-dir ./model
```

- The features are painted as classes on a grid of about 1 m and averaged into every
  cell. [LAND_COVER.md](LAND_COVER.md) has every value and its source; they are
  literature values that nobody has calibrated for Polish catchments, and `--classes`
  replaces any of them from a CSV.
- The soil group is the nearest cell of `--hsg`; `--default-hsg` fills the cells it does
  not cover. Without a soil group infiltration is off.
- A roof is ground that the water crosses unless `--building-raise-m` raises the cells
  that are half or more under roofs. A regular grid has no building footprints, so for an
  urban model raise them (3 m is what the checks of this project used); a notice says
  when the option is 0.
- `manning.tif` and `curve_number.tif` are written beside the model, and the `landcover`
  part of the result lists the area of every class: look at both before you run.

With a water level, a tide or river discharges from step 4 (and with a rain, or without
one):

```sh
hydraulik model build --dem ./bay.tif --dx-m 50 --boundary ./sea.nc --boundary ./river.nc \
    --water-level-edge ./sea_edge.gpkg --datum-name PL-EVRF2007-NH --datum-epoch 2000.0 \
    --output-dir ./model
```

- `--boundary` is repeatable. The places of every water-level boundary become the points
  of `sfincs.bnd`, their series `sfincs.bzs`; a tide goes into `sfincs.bca` with
  Delft3D's constituent names (a name SFINCS does not know is refused) and its mean level
  into `sfincs.bzs`. The edge cells that `--water-level-edge` touches take that level,
  as `--outlet` chooses its cells. A discharge place is a point source (`sfincs.src`,
  `sfincs.dis`) and must lie inside the domain, off its edge.
- `--datum-name` and `--datum-epoch` name the datum of the terrain: every water level
  must be on it, else `datum_mismatch`; shift a level beforehand with `boundary build
  --datum-shift`. The water levels are all time series or all a tide; `u`, `v`,
  `salinity` and `temperature` are refused (SFINCS does not take them).
- The model runs over the common span of the time series, or from `--start` to `--stop`
  inside it (UTC, ISO 8601); a tide alone needs `--stop`, and `--start` unless its day
  may be 2000-01-01. Every time in the model counts from that start (`tref`), and a rain
  starts with it. A gap in a series is bridged in time, and the result counts the values
  filled.
- The result has a `boundary` part with the files, the points, the edge cells, the
  period and the constituents.

## 6. Run SFINCS and read the results

```sh
hydraulik engines check --require 'model run'
hydraulik model run --model ./model --output-dir ./run
hydraulik results read --run ./run --thresholds-m 0.1,0.3,0.5
hydraulik results export --run ./run --variable max_depth --output ./hmax.tif
hydraulik results export --run ./run --variable stations --output ./stations.csv
```

`model run` writes `sfincs_map.nc`, `sfincs_his.nc` (with stations) and `sfincs.log`
only when SFINCS finished and its map can be read. `results read` gives the largest
depth and velocity, the area flooded deeper than each threshold, the maximum at each
station and the water balance. `results export` writes `max_depth`, `max_velocity`,
`final_depth` or `infiltration` as a GeoTIFF for QGIS, or the `stations` series as CSV.

Read the balance first. It is `rain - infiltration - stored = residual`. In a closed
model the residual is the numerical error, and above 1 % of the rain it is flagged
(`flags` in the result); with outflow cells it is the water that left. A model forced at
its boundary (a water level or a point source, `balance.forcing`) exchanges water that
the map does not hold, so its residual is no check and raises no flag. SFINCS keeps no
water under its wet/dry threshold, 5 cm by default: a light rain does not run off, so
test a design storm and not 5 mm.

## 7. Run a sewer network on its own

The network table has one row per node, upstream first, and one row with an empty `to`
for the outfall: `name,x_m,y_m,rim_m,depth_m,to,diameter_m`. The inflow is a hydrograph
table, `time_min,discharge_m3s`, applied at one node. The table of one node of
`hydrolog route network --output-dir DIR` (which writes
`hydrolog_node-hydrograph_<id>.csv` for every node of a river network) is read as it is.

```bash
hydraulik swmm run --network tests/fixtures/swmm/network_chain.csv --inflow tests/fixtures/hydrolog/out/hydrolog_node-hydrograph_OUT.csv --inflow-node J1 --output-dir ./swmm --check
```

Without `--check` it writes `network.inp` and `network.rpt` and reports the water
balance of SWMM, the peaks of every node and conduit and, as a notice, a continuity error
above 5 %. The run lasts until 10 minutes (`--recession-min`) after the hydrograph.
`--inp FILE` runs your own SWMM input (SI units, `FLOW_UNITS CMS`) instead of a table;
then `--inflow` is optional and the node may be any node of the file.

## 8. Couple the model and the network

This is for a sewer that surcharges and returns water to the street. It needs a SFINCS
shared library that you build yourself with `--enable-shared`, named in
`HYDRAULIK_SFINCS_LIBRARY`, and `pyswmm`. The model comes from step 5; the table is as
in step 7 and its `x_m`, `y_m` must lie in the CRS of the model, `rim_m` being the
ground.

```sh
hydraulik engines check --require 'model couple'
hydraulik model couple --model ./model --network ./network.csv --output-dir ./coupled --check
hydraulik model couple --model ./model --network ./network.csv --output-dir ./coupled
```

`--check` says which nodes lie on the domain, which are outside it (they take part in the
network only) and what is missing. Every `--exchange-interval-s` (default 1 s) the nodes
take water from the cell they lie on and hand back what SWMM floods out of a full node.
The volumes are exchanged, not the rates, so the interface adds no mass error.

Set `HYDRAULIK_SFINCS_QEXT_UNIT=ms` for SFINCS v2.4.1 and `m3s` for newer builds: a
wrong unit shows as a balance that does not close.

Water that comes from outside the model, for example the routed hydrograph of a
catchment that the grid does not cover, enters one node with `--inflow FILE
--inflow-node NODE`:

```sh
hydraulik model couple --model ./model --network ./network.csv \
    --inflow ./OUT.csv --inflow-node J1 --output-dir ./coupled
```

The table is the one of step 7 and its time is elapsed time from the start of the model
run, as in the rain table. It has a term of its own in the balance
(`network_inflow_m3`); a hydrograph that outlasts the run is cut, with a notice. Do not
give the rain of the catchment that the hydrograph came from to the surface as well: no
check can see that the water is counted twice.

How to read the result (`hydraulik-couple/1`):

- `balance` books the water: rain, infiltration, surface, network, outfall, exchange and
  the external inflow. `total_error_percent` is the residual against the water that came
  in; above 1 % a flag says so, and SWMM's own continuity error is a separate notice.
- Per node, `exchanged_m3` is the NET volume from the network to the street (negative
  where the street gave water to the network). `flooded_m3` is GROSS: a flooding manhole
  takes water back whenever the pipe has room, so it can be several times the net volume.
  Use `exchanged_m3`.
- Notices to act on: `exchange_oscillation` (more than 20 sign changes of one node's
  exchange: shorten `--exchange-interval-s`), `numerical_spike`, `nodes_outside_domain`,
  `flooding_lost` and `continuity_error`.
- `coupling.csv` in the output directory is the exchange of every node and interval, and
  `sfincs_map.nc` is read with `results read --run ./coupled` as for a run without the
  network.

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
libomp`, and must run before pyswmm is imported in the same process (README,
"Install").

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
25-35 GB of disk and 3-10 hours): the hint of `hydraulik engines check` names the script,
and `bash <recipe dir>/build-dflowfm.sh --check` prints every step without doing any.
Or set `HYDRAULIK_DFLOWFM_EXE` to a `dflowfm` you built. The container runs as you
(`--user <uid>:<gid>`), or as its root under rootless Docker, whose root is already you;
the detail of `engines check` says `rootless Docker` then. Then:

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
| `missing_dependency` (6) | `hydraulik engines check` names the engine or extra, and the hint the fix |
| `calculation_error` (13) | an engine run failed; the error carries the end of its log |
| exit 10, `partial` | some items succeeded and some failed; `items` says which |
