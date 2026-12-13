# ADR-0013: The boundaries of a model travel as `hydraulik-boundary/1`, a CF NetCDF file Hydraulik owns

- Status: accepted (Nogat plan `2026-12-09-koga`, approved by the author on 2026-12-10, Decision 13)
- Date: 2026-12-10
- Requirements: HUB-5.2, DEV-10.6, DEV §20, ECO-085, ECO-101, [ADR-0003](0003-engines-are-found-not-bundled.md), [ADR-0012](0012-provider-attribution.md)

## Context

Koga, the model of the Baltic Sea, hands water levels, discharges and later velocities,
salinity and temperature to the child models that Hydraulik builds (SFINCS today,
D-Flow FM next, XBeach later). Producers already publish their own series: Hydrolog's
hydrograph tables, Obserwator's series exports, Oceanolog's tidal constituents and
datum shifts. Each engine has its own boundary files (SFINCS `bnd`, `bzs`, `bca`,
`src`, `dis`; D-Flow FM `.pli` and `.bc`), which are not interchangeable. A contract
between the model of the sea and the engines is needed, owned by the side every
consumer depends on, so the dependency runs one way (Koga → Hydraulik).

## Decision

- **One contract, named by role:** `hydraulik-boundary/1`, a NetCDF-4 file with the CF
  conventions 1.11 ([`docs/BOUNDARY.md`](../BOUNDARY.md)). Places are points, or the points of a line in
  file order (`boundary_name`), with their CRS (`crs.epsg_code`). Time is UTC.
- **A closed vocabulary:** `water_level`, `discharge`, depth-averaged `u` and `v`,
  `salinity`, `temperature`, each with its units and CF standard name. A quantity
  outside it is refused, never ignored.
- **The datum is part of the value:** a water level carries `datum_name` and
  `datum_epoch`; one file has one datum; two levels are on one datum only when both
  strings are equal; only an explicit shift moves a level to another datum, and the
  shift is a line of `history`. A model refuses a boundary on another datum than its
  terrain's.
- **Four kinds, all specified now, implemented as consumers need them:** `timeSeries`
  (1D nodes, 2D points along a line) and `harmonic` (the water level as constituents,
  amplitude and Greenwich phase lag in UTC, with the mean level Z0) are read and
  written; `timeSeriesProfile` (3D, with an explicit vertical axis: z above the datum,
  depth below the surface or sigma) and `qh` (a Q(h) relation) are specified and refused
  with `missing_dependency` (reason `boundary_kind_unsupported`). A reader never
  averages a profile silently.
- **Attribution and provenance travel with the file:** the providers' lines in the
  global `attribution` and `terms_notice` ([ADR-0012](0012-provider-attribution.md)), the producer and the SHA-256 of
  every input in `provenance`.
- **Producers keep their formats:** Hydraulik's adapters read Hydrolog's
  `hydrolog-hydrograph-csv`, Obserwator's `obserwator-series-csv` and
  `obserwator-series-export/1`, and Oceanolog's `oceanolog-tide-harmonics/1` and
  `oceanolog-sealevel-datum/1`. Only Koga writes the contract natively, with
  `hydraulik.boundary.netcdf.write_boundary_file`.
- **The engines' writers take a `BoundarySet`**, never a producer's file.
- **Dependencies:** numpy, netCDF4 and pyproj (the extras `sfincs` and `model`); MIT
  libraries only.

## Consequences

- Hydraulik becomes a producer of a format another project uses (DEV-10.6): a
  `hydraulik.testing` builder of small valid files is owed to Koga's contract tests, and
  the Nogat registry needs the `provides` entry `hydraulik-boundary/1` (plan step N).
- Obserwator's series exports carry no datum (checked on v3.9.4: the CSV has no datum
  column, the JSON only a prose note), so a water level from Obserwator needs its datum
  named by the caller until Obserwator exports its catalog's `sea_level_datum` (a
  `request` for Obserwator, linked to the plan's step O2).
- SFINCS reads the constituents through its `bca` file with Delft3D's table of 235
  names; UTide names such as `SIG1`, `RHO1`, `PHI1`, `THE1`, `UPS1`, `LDA2`, `GAM2`,
  `ALP2` and `DEL2` map to `SIGMA1`, `RO1`, `FI1`, `THETA1`, `UPSILON1`, `LABDA2`,
  `GAMMA2`, `ALFA2` and `DELTA2`, and names outside the table (`ALP1`, `BET1`, `H1`,
  `2MK5`, …) are refused by the engine writer. SFINCS v2.4.1 leaves the frequency of
  the `A0` line unset, so the mean level goes into `bzs`, not `bca`.
- A version `/2` is needed only for a change an older reader cannot skip (ECO-085).
