# Land cover to Manning n and curve number

How BDOT10k features become the Manning `n` and the SCS curve number of a model
(`hydraulik.model.landcover`, [ADR-0007](decisions/0007-land-cover-classes.md)), and where every value comes from. The tables are in
`src/hydraulik/_data/landcover/`: `cover_cn.csv` (the curve numbers of the land cover
classes of BDOT10k, a copy of Hydrolog's table, version 1,
[ADR-0022](decisions/0022-one-rule-of-soil-group-and-curve-number.md)), `classes.csv` (the classes with Manning `n`, its source and
the row of `cover_cn.csv` each takes) and `mapping.csv` (which BDOT10k feature is which
class). `--classes-file FILE` replaces values of the classes. **The values are literature values that nobody has
calibrated or reviewed for Polish catchments; review them before a result is used**
([ADR-0021](decisions/0021-formulas-and-reference-corpus.md), step C4).

`model build` uses them through `--landcover-file`, `--hsg-file`, `--default-hsg`, `--classes-file` and
`--building-raise-m` ([ADR-0008](decisions/0008-land-cover-options-of-model-build.md); "In `model build`" below).

## Method

1. The features of the layers in `mapping.csv` are read from the GeoPackage within the
   extent of the grid and painted as classes on a grid of cells of about 1 m (at most ten
   to a cell of the model), in the order of the mapping, so a later row lies over an
   earlier one. Land that no polygon covers is the class `unclassified` (grass values; a
   warning when it is 1 % of the domain or more).
2. Roads (`OT_SKJZ_L`) are lines: those on the ground are buffered by half the width of
   their surface (`SZEROKOSCNAWIERZCHNI`, 5 m when it is missing) and painted with the
   class of their material (`MATERIALNAWIERZCHNI`). Bridges and tunnels
   (`POLOZENIE` other than `na powierzchni gruntu`) and the conventional lines of
   crossings (`CECHAGEOMETRII` = `linia umowna`) are not painted. Footpaths and tracks
   are not painted.
3. Buildings (`OT_BUBD_A`) are a mask over the classes. A roof is impervious (class
   `building`, CN 98 in every group). Its roughness applies only where the buildings are
   raised (`--building-raise-m`, the water then runs off the roof); otherwise the water
   crosses the footprint like any other ground and the `n` of the class under the roof is
   kept.
4. In each cell of the model, Manning `n` is the area-weighted mean of the `n` of the
   classes, and the curve number is the area-weighted mean of the CN of the classes for
   the soil group of the cell (the composite curve number of TR-55, figure 2-3). The soil
   group is the nearest cell of the HSG raster (uint8, 1 A to 4 D, 0 no data), or the
   default group; a cell whose centre lies in a wetland of BDOT10k (`OT_OIMK_A`) is D.

## In `model build`

```sh
hydraulik model build --dem-file ./data/elevation/nmt.tif --dx-m 5 --rain-file ./rain.csv \
    --landcover-file ./data/landcover/1465.gpkg --hsg-file ./data/soil/hsg.tif --default-hsg C \
    --output-dir ./model
```

* `--landcover-file` paints the classes. A domain across the border of counties takes the
  package of each: repeat the option, or give them with commas between. The model gets `sfincs.man` and
  `hydraulik_manning.tif`.
* `--hsg-file` is the raster of soil groups (the nearest cell is taken); `--default-hsg` fills
  the cells it does not cover or, alone, every cell. The soil under a mapped wetland is D
  over both; `infiltration.hsg.wetland_cells` counts it. With either the model gets
  `sfincs.scs` and `hydraulik_curve-number.tif`; with neither infiltration is off.
* `--classes-file FILE` replaces values (a `class` column and any of `manning_n`, `cn_a` to
  `cn_d`; a blank cell keeps the shipped value; comma or semicolon, decimal point or
  comma).
* `--building-raise-m H` raises the cells that are half or more under roofs by `H` metres
  and applies the roughness of a roof there. The default is 0: the buildings are ground
  that the water crosses.
* `hydraulik_manning.tif` and `hydraulik_curve-number.tif` are GeoTIFFs on the grid of
  the model, written beside it to look at (SFINCS does not read them). Versions before
  0.2.0 named them `manning.tif` and `curve_number.tif`; such a file stays in a reused
  directory, and the notice `old_file_name` names it.
* The result has a `landcover` key: the area of every class, the roads that were painted
  or skipped, the attribute values the mapping does not name and the buildings.
  `infiltration.hsg` counts the cells of each soil group.
* `--landcover-file` excludes `--manning-n` and `--manning-file`; `--hsg-file` and `--default-hsg`
  exclude `--curve-number-file` and `--retention-file`; the four other options
  need `--landcover-file`.

## The classes

Manning `n` is for shallow overland flow [s/m^(1/3)]: it is the value of the sheet-flow
tables of TR-55 and of Kalyanapu et al. (2009), several times higher than the values of
channel and floodplain tables for the same cover (HEC-RAS: forest 0.10 to 0.20, grass
0.025 to 0.05), which are for flow deeper than 0.3 m. SFINCS has no roughness that depends
on the depth, so the choice moves the timing of the flood; use `--classes-file` to try the
others.

| class | n | CN A | CN B | CN C | CN D | row of `cover_cn.csv` |
|---|---|---|---|---|---|---|
| `water` | 0.035 | 98 | 98 | 98 | 98 | PTWP |
| `forest` | 0.4 | 30 | 55 | 70 | 77 | PTLZ |
| `shrub` | 0.4 | 30 | 58 | 71 | 78 | PTRK |
| `grass` | 0.15 | 30 | 58 | 71 | 78 | PTTR roślinność trawiasta |
| `arable` | 0.06 | 63 | 75 | 83 | 87 | PTTR uprawa na gruntach ornych |
| `permanent_crops` | 0.24 | 30 | 58 | 71 | 78 | PTUT |
| `barren` | 0.011 | 77 | 86 | 91 | 94 | PTWZ |
| `wasteland` | 0.011 | 49 | 69 | 79 | 84 | PTGN |
| `technical` | 0.068 | 49 | 69 | 79 | 84 | PTNZ |
| `built_up_low` | 0.068 | 57 | 72 | 81 | 86 | PTZB jednorodzinna |
| `built_up_dense` | 0.068 | 77 | 85 | 90 | 92 | PTZB wielorodzinna |
| `commercial` | 0.04 | 89 | 92 | 94 | 95 | PTZB handlowo-usługowa |
| `industrial` | 0.068 | 81 | 88 | 91 | 93 | PTZB przemysłowo-składowa |
| `road_strip` | 0.011 | 83 | 89 | 92 | 93 | PTKM |
| `road_paved` | 0.011 | 98 | 98 | 98 | 98 | PTPL masa bitumiczna |
| `road_gravel` | 0.011 | 72 | 82 | 87 | 89 | PTPL żwir |
| `road_dirt` | 0.011 | 72 | 82 | 87 | 89 | PTPL grunt naturalny |
| `building` | 0.011 | 98 | 98 | 98 | 98 | PTPL beton |
| `unclassified` | 0.15 | 30 | 58 | 71 | 78 | PTTR roślinność trawiasta |

## Sources

The curve numbers are Hydrolog's: the table `cover_cn` gives each class of BDOT10k a cover
of USDA-NRCS, *Urban Hydrology for Small Watersheds*, TR-55 (1986), tables 2-2a to 2-2c,
with the reason, and every tool of the ecosystem takes the same number for the same place.
`cover_cn.csv` is a copy of its version 1. Never edit it: a change is made in Hydrolog and
copied here with its version and checksum (`COVER_VERSION`, `COVER_SHA256` in
`hydraulik.model.classes`). The tests compare the copy with that checksum, with the table of
an installed Hydrolog that has it, and every row of the mapping with its cover.

Roofs and roads are painted by Hydraulik alone, so their rows are its own choice: a roof and
a paved road take the row of a paved square (98), a gravel and a dirt road that of an unpaved
one. The other classes take the row of their layer. Manning `n` is Hydraulik's own:

| class | Manning `n` |
|---|---|
| `water` | HEC-RAS 2D manual (Chow 1959): open water 0.025 to 0.05; 0.035 is the typical value of `r.manning` |
| `forest` | TR-55 table 3-1: woods, light underbrush 0.40 (dense underbrush 0.80); Kalyanapu: mixed forest 0.40 |
| `shrub` | Kalyanapu: shrub/scrub 0.40 (TR-55 has no brush row for sheet flow) |
| `grass` | TR-55 table 3-1: short grass prairie 0.15 (dense grasses 0.24, Bermudagrass 0.41) |
| `arable` | TR-55 table 3-1: cultivated soils, residue cover up to 20 % 0.06 (above 20 %: 0.17) |
| `permanent_crops` | TR-55 table 3-1: dense grasses 0.24, the ground cover of an orchard (assigned) |
| `barren` | TR-55 table 3-1: smooth surfaces (bare soil) 0.011; Kalyanapu: barren land 0.011 |
| `wasteland` | as `barren` |
| `technical` | as `industrial` |
| `built_up_low` | Kalyanapu: developed, low intensity (20 to 49 % impervious) 0.068 |
| `built_up_dense` | Kalyanapu: developed, medium intensity (50 to 79 %) 0.068 |
| `commercial` | Kalyanapu: developed, high intensity (80 to 100 %) 0.04 |
| `industrial` | Kalyanapu: developed, medium intensity 0.068 (72 % impervious) |
| `road_strip` | as `road_paved` |
| `road_paved` | TR-55 table 3-1: smooth surfaces (concrete, asphalt, gravel or bare soil) 0.011 |
| `road_gravel` | TR-55 table 3-1: smooth surfaces 0.011 |
| `road_dirt` | TR-55 table 3-1: smooth surfaces 0.011 |
| `building` | TR-55 table 3-1: smooth surfaces 0.011 (used only where buildings are raised) |
| `unclassified` | as `grass` |

Kalyanapu, Burian and McPherson (2009), *Effect of land use-based surface roughness on
hydrologic model output*, Journal of Spatial Hydrology 9(2): 51-71, table 2. The paper
could not be opened; its values are those of the NLCD table in the GRASS GIS add-on
`r.manning` (`NLCD_KALYANAPU`), which cites it. The Manning values of TR-55 are those of
Engman (1986) for flow about 0.1 ft deep. The HEC-RAS values are from the *HEC-RAS
Mapper User's Manual*, "Published Manning's n Values" (adapted from Chow 1959).

## The mapping

BDOT10k classification of the land cover (`pokrycie terenu`, GUGiK) and the class it
becomes; an attribute is compared case-insensitively.

| layer | attribute = value | class |
|---|---|---|
| `OT_PTWP_A` (woda powierzchniowa) | any | `water` |
| `OT_PTLZ_A` (teren leśny i zadrzewiony) | any | `forest` |
| `OT_PTRK_A` (roślinność krzewiasta) | any | `shrub` |
| `OT_PTTR_A` (roślinność trawiasta i uprawa rolna) | `RODZAJ` = roślinność trawiasta | `grass` |
| | `RODZAJ` = uprawa na gruntach ornych, or none | `arable` |
| `OT_PTUT_A` (uprawa trwała) | any | `permanent_crops` |
| `OT_PTGN_A`, `OT_PTSO_A` (grunt nieużytkowany, składowisko odpadów) | any | `wasteland` |
| `OT_PTWZ_A` (wyrobisko i zwałowisko) | any | `barren` |
| `OT_PTZB_A` (zabudowa) | `RODZAJ` = jednorodzinna, pozostała zabudowa, or none | `built_up_low` |
| | `RODZAJ` = wielorodzinna | `built_up_dense` |
| | `RODZAJ` = handlowo-usługowa | `commercial` |
| | `RODZAJ` = przemysłowo-składowa | `industrial` |
| `OT_PTNZ_A` (pozostały teren niezabudowany) | `RODZAJ` = teren przemysłowo-składowy | `industrial` |
| | `RODZAJ` = teren pod urządzeniami technicznymi lub budowlami, or none | `technical` |
| `OT_PTKM_A` (teren pod drogami kołowymi, szynowymi i lotniskowymi) | any | `road_strip` |
| `OT_PTPL_A` (plac), `OT_SKJZ_L` (jezdnia) | `MATERIALNAWIERZCHNI` = grunt naturalny | `road_dirt` |
| | = żwir, tłuczeń | `road_gravel` |
| | any other (asphalt, concrete, slabs, paving blocks, sett) | `road_paved` |
| `OT_BUBD_A` (budynek) | any | `building` |

"None" is a feature without the attribute. A value the mapping does not name (a change of
the classification) is not painted and is reported in `unmapped` and in a warning. A layer
without the column itself, as when another program renamed it (GUGiK's names are in
capitals), is painted as if no feature had its kind: `unmapped` has the layer with the value
`null` and the count of its features, and the warning `landcover_attribute_missing` names the
column and the class taken.

## What this does not do

* The curve numbers of the built-up classes are composite values for whole plots (TR-55
  counts 98 for the impervious share and open space for the rest), while roofs and mapped
  roads are painted at 98 on top: in dense blocks the impervious share is counted twice,
  a few curve-number points to the wet side. This is Hydraulik's own rule, for a grid
  that must know where the roofs and streets are; Hydrograf, which has one curve number
  per catchment, takes the composite value alone.
* The industrial and recreation complexes of BDOT10k (`OT_KUPG_A`, `OT_KUSK_A`,
  `OT_KUKO_A`), which `cover_cn` also lists, are not painted: the land under them keeps
  the class of its own polygon.
* The soil group comes from a 250 m raster (SoilGrids): it does not follow plots.
* Roughness is one value per class: no dependence on the season or on the depth.
* Land cover outside Poland (ZABAGED, CORINE) is not mapped.
