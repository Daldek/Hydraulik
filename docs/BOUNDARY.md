# `hydraulik-boundary/1`: the boundaries of a model

The contract by which a model of the sea (Koga) or a person hands boundary conditions
to Hydraulik's engines ([ADR-0013](decisions/0013-hydraulik-boundary-contract.md)). Hydraulik
owns it; the dependency runs one way, from its users to Hydraulik. Producers that keep
their own formats (Hydrolog, Obserwator, Oceanolog) are read by Hydraulik's adapters
(`hydraulik.boundary.adapters`) and never write this file themselves. The engines'
writers (SFINCS's `bnd`, `bzs`, `bca`, `src` and `dis`; D-Flow FM's `.pli` and `.bc`)
take a boundary read from it, never a producer's file.

The reference implementation is `hydraulik.boundary.model` (the rules) and
`hydraulik.boundary.netcdf` (the file). Named by role, not by the dimension of the
model: one contract carries 1D nodes, 2D lines and, later, 3D profiles.

## The file

NetCDF-4 with the CF conventions 1.11, one file per boundary set: any number of
places, one CRS, one kind.

### Global attributes

| Attribute | Required | Content |
|---|---|---|
| `Conventions` | yes | `CF-1.11` |
| `hydraulik_schema` | yes | `hydraulik-boundary/1` |
| `hydraulik_kind` | yes | `timeSeries`, `timeSeriesProfile`, `qh` or `harmonic` |
| `featureType` | for the CF kinds | `timeSeries` or `timeSeriesProfile` |
| `title` | yes (may be empty) | one line on what the boundary is |
| `source` | yes (may be empty) | who made the file from what |
| `history` | yes (may be empty) | what was done, oldest first, one line each; every datum shift is a line |
| `attribution` | yes (may be empty) | the providers' lines (Nogat DEV §20), one per line |
| `terms_notice` | yes (may be empty) | the links to the providers' terms, „Regulamin …: <address>”, one per line |
| `provenance` | yes | JSON (Nogat DAT-7.1): `producer` (`tool`, `version`), `computation` (`command`, `computation_version`, `formula_versions`) where a command made it, `inputs` (each `format`, `name`, `sha256`). Before 0.3.0 `producer` was the name alone, with `version` beside it; a reader takes both |
| `date_created` | no | ISO 8601 UTC |

A reader takes every line of `attribution` and `terms_notice` on to whatever it makes
from the file (the model's `ATTRIBUTION.txt`, results, exports).

### Places

Dimension `station`, one entry per place.

| Variable | Type | Content |
|---|---|---|
| `station_name(station)` | string | unique name, `cf_role = timeseries_id` |
| `boundary_name(station)` | string | the boundary the place belongs to: the places of one boundary, in file order, are the points of one line; a lone point is a boundary of its own |
| `x(station)`, `y(station)` | double | coordinates in the CRS: `projection_x_coordinate` and `projection_y_coordinate` in metres, or `longitude` and `latitude` for a geographic CRS |
| `crs` | int, scalar | the grid mapping: `epsg_code` (`EPSG:<code>`, the key a reader uses) and the CF attributes of the CRS (`grid_mapping_name`, `crs_wkt`, …) |

### Quantities: a closed vocabulary

| Name | Units | CF standard name | Note |
|---|---|---|---|
| `water_level` | `m` | `water_surface_height_above_reference_datum` | above the datum of the file, which is required |
| `discharge` | `m3 s-1` | `water_volume_transport_in_river_channel` | positive into the model |
| `u`, `v` | `m s-1` | `barotropic_sea_water_x_velocity`, `…_y_velocity` | depth-averaged, along the axes of the CRS |
| `salinity` | `1e-3` | `sea_water_salinity` | depth-averaged |
| `temperature` | `degree_Celsius` | `sea_water_temperature` | depth-averaged |

A variable has the unit of this table (of `x`, `y`, `amplitude`, `phase` and
`mean_level`: the unit named with them). A reader refuses a file whose `units` attribute
says another one and takes other UDUNITS spellings of the same unit (`m3/s`, `metre`).

No other quantity is a quantity of `/1`; a new one is an addition within `/1` that an
older reader refuses by name, never ignores.

### Datum

A water level is always above a named datum with its epoch: the attributes
`vertical_crs` (a key of Nogat DAT-5.2, `EPSG:9651` or `BSCD2000`, or a name outside that
table, `MSL 1986-2005`) and `vertical_epoch` (a decimal year as a number, `2000.0`, or a span of years as a text, `1986-2005`)
of `water_level` (or of `mean_level` of the kind `harmonic`). A reader also takes
`datum_name` and `datum_epoch`, which Hydraulik wrote before 0.3.0. One file has one datum. Two water levels are on the same datum only
when their systems of heights are one (a key of Nogat DAT-5.2 and the older names of it:
`PL-EVRF2007-NH` is `EPSG:9651`) and their epochs are equal (`2000` is `2000.0`); levels on different datums are never
mixed, and a model refuses a boundary whose datum is not the datum of its terrain. The
only way to another datum is an explicit shift, recorded in `history` (in Hydraulik:
`shift_datum`, fed by Oceanolog's `sealevel datum`).

### Time

UTC. `time(time)` is double with CF `units` `<seconds|minutes|hours|days> since <date>`
of the `standard` calendar, the reference without a time zone or in UTC; Hydraulik
writes `seconds since 1970-01-01 00:00:00`. The instants increase strictly. A missing
value is the fill value NaN.

## The kinds

All four are specified in `/1`; a reader that does not handle a kind refuses the whole
file with `missing_dependency` (reason `boundary_kind_unsupported`) and never averages
a profile into a depth-averaged value or reads a part of a file.

### `timeSeries` (implemented)

1D nodes and 2D depth-averaged points along a line. Each quantity is
`<name>(time, station)` with `coordinates = "time station_name x y"` and
`grid_mapping = "crs"`. A place takes the quantities it has a value of; NaN
throughout means it does not take that quantity. Every place has a value of at least
one quantity; at least two instants.

### `harmonic` (implemented)

The water level as harmonic constituents. Dimension `constituent`;
`constituent_name(constituent)` (as the analysis names them, for example UTide's `M2`,
`K1`), `amplitude(station, constituent)` [m], `phase(station, constituent)` [degree],
the Greenwich phase lag in UTC, and `mean_level(station)` [m] (Z0 above the datum, with
`vertical_crs` and `vertical_epoch`). No `time`. An engine writer maps the names to its own
table and refuses a constituent it does not know.

### `timeSeriesProfile` (specified, not read yet)

3D: `featureType = timeSeriesProfile`, a vertical dimension `z` with the variable
`z(z)` or `z(station, z)` and the attribute `hydraulik_vertical`: `z_above_datum` (m
above the datum of the file, `positive = up`), `depth_below_surface` (m, `positive =
down`) or `sigma` (0 at the surface to -1 at the bed). Quantities are
`<name>(time, station, z)`.

### `qh` (specified, not read yet)

A Q(h) relation of a 1D river boundary: dimension `level`, `water_level(station,
level)` (above the datum of the file) and `discharge(station, level)`, the discharge
increasing with the level. No `time`.

## The JSON form

`hydraulik.boundary.netcdf.describe_boundary` gives the metadata of a file (its path, or
the set `read_boundary_file` read from it) and a summary of each series (minimum,
maximum, missing values), not the values: `kind`, `title`, `source`, `crs`,
`vertical_crs`, `vertical_epoch`, `quantities`, `places` (each with its quantities), `boundaries`, `time` (start, end,
steps, step), `series`, `constituents`, `mean_level_m`, `history` and `provenance`.
`hydraulik boundary read` prints it with the attribution and the terms notice.

## Producers

| Producer file | Adapter | Quantity | Notes |
|---|---|---|---|
| Hydrolog `hydrolog-hydrograph-csv` (`hydrolog_node-hydrograph_<id>.csv`) | `from_hydrograph` | `discharge` | `discharge_m3_per_s` (`discharge_m3s` in older tables); elapsed minutes; the caller gives the UTC start and the place |
| Obserwator `obserwator-series-csv`, `obserwator-series-export/1` | `from_series` | `water_level` (`sea_level`), `discharge` (`Q`) | the exports carry no datum (Obserwator v3.9.4): the caller names the gauge's datum and epoch; one that states `vertical_crs` and `vertical_epoch` needs none. A daily value stands in the middle of the `interval` its variable declares, at 12:00 UTC without one. A time without a zone is UTC in a CSV (notice `assumed_utc`) and refused in JSON |
| Oceanolog `oceanolog-tide-harmonics/1` | `from_harmonics` | `water_level`, kind `harmonic` | one analysis; `series_vertical_crs` (`series_datum` before) is the datum, the caller gives its epoch |
| Oceanolog `oceanolog-sealevel-datum/1` | `shift_to_datum` | | an explicit shift of a water level to the datum of the document |
