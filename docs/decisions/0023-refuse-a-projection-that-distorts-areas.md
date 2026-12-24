# ADR-0023: Refuse a projection that distorts areas

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0004](0004-own-regular-grid-writer.md) and [ADR-0016](0016-dflowfm-model-files.md) (which CRS a model may have)

## Context

A model took any projected CRS in metres. EPSG:3857 (web maps) is one, and there a square of
100 m by 100 m covers 0.4 ha of southern Poland, not 1 ha. The engines take the metres of the
CRS as metres on the ground, so such a model has 2.5 times the rain, wrong slopes and wrong
areas, and nothing said so.

## Options considered

| Option | Verdict |
|---|---|
| A. Refuse a grid whose areas are more than 1 % off, and say in every result that its areas are those of the projection | Chosen |
| B. Give the true areas beside the model's | Rejected: the engine itself computes on the plane, so the volumes would still be wrong |
| C. A warning | Rejected: no result of such a model can be used |

## Decision

- The areal scale of the projection (PROJ) is taken at the corners, the middles of the sides
  and the centre of the grid. One more than 1 % from 1 is `unsupported`, reason
  `area_distorted`; the hint gives the `gdalwarp` command to EPSG:2180. D-Flow FM models are
  held to the same limit. The limit is the project's own choice: EPSG:2180 is within 0.2 % in
  all of Poland, and a UTM zone within 0.4 % one zone away.
- `grid.area_basis` is `projection` in `hydraulik-model/1` and `hydraulik-results/1`: every
  area is that of the grid. `model build` also gives `area_scale_min` and `area_scale_max`,
  the areas of the grid over the true ones.

## Consequences

- A terrain in EPSG:3857 must be reprojected before `model build`.
- `results read` still reads a run that another program made in such a CRS.

## Errata

None.
