# ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from `hydraulik-boundary/1`, run with three checks and read per face

- Status: accepted (Nogat plan `2026-12-09-koga`, step H0 and Decision 3, approved by the
  author on 2026-12-10); the mesh is amended by [ADR-0017](0017-dflowfm-mesh-holes-and-zones.md) (holes, refinement zones, the
  faces whose centre lies in the domain), the laterals, the discharge lines and the
  attribution of the inputs by [ADR-0018](0018-dflowfm-models-after-the-lagoon-trials.md) on 2026-12-11; on 2026-12-12 (approved by the
  author before v0.1.0) the wave-Courant refinement became optional: it runs only with
  `courant_time_s`, whose default is `None`
- Date: 2026-12-10
- Requirements: [ADR-0003](0003-engines-are-found-not-bundled.md), [ADR-0012](0012-provider-attribution.md), [ADR-0013](0013-hydraulik-boundary-contract.md), [ADR-0015](0015-dflowfm-engine-and-recipe.md), ECO-041, DEV-19.1; Nogat plan
  `2026-12-09-koga` Decisions 3, 5 and 13

## Context

Koga and Hydraulik's child models need D-Flow FM 2D models of DIMRset_2027.01 ([ADR-0015](0015-dflowfm-engine-and-recipe.md)):
a mesh made from bathymetry samples, the model definition (`.mdu`), the external forcing
(`.ext`), the boundaries (`.pli`, `.bc`), wind and pressure fields, and the reading of the
map and history files. Deltares' `dfm_tools` does this, but it is GPL, and a GPL import
would make Hydraulik GPL (plan Decision 3). The MIT libraries are HYDROLIB-core 1.6.1
(the model files), MeshKernel 8.4.1 (MIT bindings; its wheel bundles the LGPL-2.1
MeshKernel library and GCC's `libgomp`, loaded dynamically) and xugrid 0.15.3. The facts
below were read in the sources of DIMRset_2027.01 (`src/engines_gpl/dflowfm/...` and
`src/utils_lgpl/...`); no D-Flow FM has run them yet.

## Options considered

| Option | Verdict |
|---|---|
| A. Hydraulik's own writer on HYDROLIB-core and MeshKernel, in the extra `dflowfm`, as a library (`hydraulik.engines.dflowfm`) | Chosen |
| B. `dfm_tools` | Rejected: GPL (plan Decision 3) |
| C. Write every file by hand | Rejected: HYDROLIB-core is Deltares' own MIT reader and writer of these formats and keeps them in step with the engine |
| D. A command (`model build --engine d-flow-fm`) now | Deferred: Koga calls Hydraulik as a library (plan F0); a command comes when a person needs one |

## Decision

Option A, a library of three functions in the extra `dflowfm` (hydrolib-core, meshkernel,
xugrid, numpy, netCDF4, pyproj); `import hydraulik` loads none of it:

- **`write_model(directory, DflowfmInputs)`.**
  - The mesh is a MeshKernel rectangular mesh of the domain polygon (cells wholly inside
    it), refined by the wave Courant number of the bathymetry samples when
    `courant_time_s` is given (amended 2026-12-12; before, 120 s by default)
    (`WAVE_COURANT`, hanging nodes connected, no smoothing); after every change the mesh
    is set again (`mesh2d_set(mesh2d_get())`), else MeshKernel 8.4.1 interpolates for an
    uncompacted node list. The bed is interpolated by triangulation at the nodes, holes
    take the closest sample, and a hole left is an error.
  - The net file is written by HYDROLIB-core (NETCDF3), with `mesh2d_node_z`
    (`standard_name altitude`, `BedLevType = 3`). HYDROLIB-core rewrites the file at each
    save and writes no CRS, so `projected_coordinate_system` is added afterwards: D-Flow
    FM looks for it first and takes the EPSG code from its value; every code but 4326 is
    Cartesian (`coordinate_reference_system.F90`, `unstruc_netcdf.f90` 10921-10925). A
    geographic CRS is refused in H0.
  - The ext is the new format, version 3.00 (an engine refuses a higher major version).
    Each water-level boundary is a `.pli` and a `.bc`: a line of two or more places is
    its own polyline, in file order; a lone gauge takes the edge the caller gives, every
    point of it with the gauge's series. A line must follow the mesh outline, or D-Flow FM
    would silently open nothing; else `boundary_off_edge`. A time series is a block per
    point; a tide is an `astronomic` block per point with Delft3D's names
    (`hydraulik.engines.tide`) and its mean level as `A0`, which the engine treats as a
    constant term (`ec_astro.f90` 560-562, 100-105).
  - A discharge place is a 2D lateral (`locationType = 2d`, one coordinate,
    `lateral_discharge` in `laterals.bc`), the counterpart of a SFINCS point source
    (`fm_external_forcings_init.f90` 713-841).
  - Wind and pressure are CF NetCDF on a regular grid in the model CRS (`meteo.nc`), read
    by `[Spatial]` blocks `windx`, `windy` and `airpressure` (lowercase, linear in space
    and time); the engine finds them by their standard names (`ec_support.f90`).
  - `RefDate` is the UTC day of the start, `Tzone = 0`; times in `.bc` and `meteo.nc` are
    seconds since that midnight. The period, the datum rule, the kinds and the refused
    quantities are the rules of `hydraulik.boundary.forcing`, shared with SFINCS
    ([ADR-0014](0014-sfincs-boundaries.md)).
  - The observation points are an `.xyn` file, and the attribution of the boundaries goes
    into `ATTRIBUTION.txt` ([ADR-0012](0012-provider-attribution.md)).
- **`run_model(install, model, run_dir)`** runs `dflowfm --autostartstop <name>.mdu` (an
  executable, or `docker run --rm --user uid:gid -v <dir>:/data -w /data <image>`) in a run
  directory, the model copied into it. A zero exit code is no proof: DIMRset_2027.01 ends
  normally after a failed initialisation (`net_main.F90` 372, 431-439) and logs obsolete
  keywords as errors with exit 0 (`deprecation.F90` 272-280). A run succeeds only when the
  exit code is 0, the `.dia` file (`DFM_OUTPUT_<name>/<name>.dia`) has no line starting
  `** ERROR` or `** FATAL` (`MessageHandling.F90` 141-145), and the map and history files
  reach `TStop`. Otherwise `calculation_error` with the `.dia` lines.
- **`read_results(directory)`** reads the map with netCDF4 one frame at a time (memory
  stays bounded) and gives per face the highest water level, depth and speed, and the
  water level of each station of the history file.

## Consequences

- HYDROLIB-core 1.6.1 always writes three MDU keys that 2027.01 marks deprecated
  (`sigmaGrowthFactor`, `vertAdvTypSal`, `vertAdvTypTem`); D-Flow FM logs warnings for
  them. Obsolete keys are never written, and a test guards it.
- xugrid is in the extra, as the plan names it, but Hydraulik's code does not import it
  yet: the reader takes the map with netCDF4 one frame at a time, which keeps the memory
  of a long run bounded. Use it for UGRID products of the results, or drop it.
- The bed level is reachable only through a private attribute of HYDROLIB-core 1.6.1
  (`Network._mesh2d`); a new HYDROLIB-core is checked before the pin moves.
- `tests/integration/test_dflowfm_live.py` builds, runs and reads the toy bay of
  `hydraulik.testing` on a found engine (`pytest -m live`); it has not run yet.
