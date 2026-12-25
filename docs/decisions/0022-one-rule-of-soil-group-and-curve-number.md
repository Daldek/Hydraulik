# ADR-0022: One rule of soil group and curve number, shared with Hydrograf

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0006](0006-kartograf-adapter.md) (the soil layer that `terrain download` fetches),
  [ADR-0007](0007-land-cover-classes.md) (the curve numbers of the classes)

## Context

Hydraulik and Hydrograf gave the same catchment curve numbers up to 6 points apart. They read
another soil depth (0 to 5 cm here, the least permeable layer of 0 to 100 cm there), another
table from BDOT10k to TR-55, and only Hydrograf knew that the soil under a mapped wetland is
wet. NEH 630 chapter 7 (2009, p. 7-1 to 7-4) gives a soil the group of its least permeable
layer within 100 cm, and group D where the water table is within 60 cm.

## Options considered

| Option | Verdict |
|---|---|
| A. Take the curve numbers from Hydrolog's table `cover_cn`, as a copy with its version and checksum; the least permeable layer; wetlands as D | Chosen |
| B. Import the table from Hydrolog when a model is built | Rejected for now: the extra `model` does not install Hydrolog, and the pinned Hydrolog 0.14 has no such table. The tests compare the copy with an installed Hydrolog that has it |
| C. Keep an own table and document the differences | Rejected: one place would keep two curve numbers |

## Decision

1. **Curve numbers.** `cover_cn.csv` is a copy of Hydrolog's table (its ADR-0086), version 1.
   Each class names the row it takes. Three classes are new, because one class held land with
   two covers: `wasteland` (PTGN, PTSO), `technical` (PTNZ other than industrial) and
   `road_strip` (PTKM). Manning `n` does not change. A feature without its kind takes the row
   the table has for that; before, it was not painted.
2. **Soil depth.** `terrain download` asks Kartograf for `soil hsg --depth-rule
   least-permeable`.
3. **Wetlands.** A cell whose centre lies in `OT_OIMK_A` is group D, over the soil raster and
   over `--default-hsg`. The land keeps its class.
4. **Roofs and roads stay Hydraulik's own rule.** They are painted over the plots at 98 (paved)
   although the curve number of a built-up plot already counts its impervious part. A model on
   a grid must know where they are.

## Consequences

- Curve numbers fall on arable land, grass and in housing, and rise under wetlands: a model
  built again has another volume of runoff. `model build` has `computation_version` 4.
- `landcover.table.cover_cn_version` and a tag of `hydraulik_curve-number.tif` name the version.
- A soil raster fetched before still holds the topsoil: fetch it again.
- A cell without a soil group still has no infiltration, with a warning, unless
  `--default-hsg` gives one. Hydrograf takes the nearest group there.

## Errata

- 2026-12-25: Hydrolog is pinned at v0.17.1, which has the table `cover_cn`, version 1, so the
  test compares the copy with it. Option B stays rejected for the other reason: the extra
  `model` does not install Hydrolog.
