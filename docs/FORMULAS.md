# Formulas of Hydraulik

<!-- Generated from the formula specs by nogat_formulas (CMP-2.6); do not edit. -->

## Tier A

| Formula | Function | Status | Version | Mutation score |
|---|---|---|---|---|
| [Potential maximum retention S of the SCS curve number, in inches](#scs_retention) | `hydraulik.model.scs.retention_in` | referenced | 1 | not measured |
| [SCS curve number of a potential maximum retention S in mm](#scs_curve_number) | `hydraulik.model.scs.curve_number_from_retention` | referenced | 1 | not measured |
| [Discharge between a surface cell and a sewer node: free weir, Villemonte, orifice cap and spill](#exchange_law) | `hydraulik.coupling.laws.exchange_discharge_m3s` | referenced | 1 | not measured |
| [Under-relaxation of the exchange discharge](#exchange_relaxation) | `hydraulik.coupling.laws.relax` | oracle only | 1 | not measured |
| [Inflow of the nodes of a cell limited to the water that stands in it](#available_water_limit) | `hydraulik.coupling.laws.limit_to_available_water` | oracle only | 1 | not measured |
| [Volumes of one node in one interval of the explicit coupling of SFINCS and SWMM](#coupling_interval) | `hydraulik.coupling.scheme.interval_volumes` | oracle only | 1 | not measured |
| [Manning n and SCS curve number of a land class and soil group, from Hydraulik's class table](#land_class_values) | `hydraulik.model.landcover.class_values` | unreferenced | 1 | not measured |
| [Land class of a BDOT10k feature from its layer and attribute value](#bdot10k_land_class) | `hydraulik.model.landcover.land_class_of` | unreferenced | 1 | not measured |
| [Cells of the painting grid of the land cover along a side of a cell of the model](#painting_subdivision) | `hydraulik.model.landcover.subdivision` | unreferenced | 1 | not measured |
| [Distance by which a BDOT10k road line is buffered: half the width of its surface](#road_buffer) | `hydraulik.model.landcover.road_buffer_m` | unreferenced | 1 | not measured |
| [Manning n of a cell of the model: the area-weighted mean of its land classes](#landcover_manning_n) | `hydraulik.model.landcover.cell_manning_n` | unreferenced | 1 | not measured |
| [Curve number of a cell of the model: the composite of its land classes for its soil group](#landcover_curve_number) | `hydraulik.model.landcover.cell_curve_number` | unreferenced | 1 | not measured |
| [Elevation of the cells of the model that lie mostly under roofs, raised by --building-raise-m](#building_raise) | `hydraulik.model.landcover.raised_elevation` | unreferenced | 1 | not measured |
| [Warning that a share of the domain has no BDOT10k polygon](#unclassified_land) | `hydraulik.model.landcover.unclassified_land` | unreferenced | 1 | not measured |
| [Limit cycle of the exchange of a node: too many changes of direction](#exchange_oscillation) | `hydraulik.coupling.diagnostics.exchange_oscillation` | unreferenced | 1 | not measured |
| [Head held at a node for the hold time, and the spikes of SWMM above it](#numerical_spike) | `hydraulik.coupling.diagnostics.numerical_spike` | unreferenced | 1 | not measured |
| [Sustained spill of a node: a spell long and large enough, not a false spill of a head spike](#sustained_spill) | `hydraulik.coupling.diagnostics.sustained_spill` | unreferenced | 1 | not measured |
| [Flag of the residual of a water balance: an error of a closed model, a gain of an open one](#balance_residual) | `hydraulik.flags.balance_flag` | unreferenced | 1 | not measured |
| [Flag of a SFINCS map whose rain differs from the precipitation file](#rain_check) | `hydraulik.flags.rain_flag` | unreferenced | 1 | not measured |
| [Flag of a SFINCS map whose last depth map is not at the end of the run](#time_check) | `hydraulik.flags.time_flag` | unreferenced | 1 | not measured |
| [Notice of a SWMM run whose flow-routing continuity error is too large](#continuity_check) | `hydraulik.flags.continuity_flag` | unreferenced | 1 | not measured |

<a id="scs_retention"></a>
### Potential maximum retention S of the SCS curve number, in inches

`hydraulik.model.scs.retention_in` · family `empirical` · formula_version 1 · status **referenced** · mutation score not measured

$$
S = \frac{1000}{CN} - 10
$$

Plain text: `S = 1000 / CN - 10 [in]; a cell without CN has S = 0`

**Sources**

- USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches (open) <https://www.hydrocad.net/neh/630ch10.pdf>
- USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), eq. 2-4, p. 2-1 (open) <http://caee.webhost.utexas.edu/prof/maidment/CE365KSpr15/Docs/TR55Manual.pdf>
- Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst, the Curve Number method: scsfile, the maximum soil moisture storage capacity in inches; docs/parameters.rst: sfacinf (open) <https://github.com/Deltares/SFINCS/blob/v2.4.1/docs/input.rst>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `curve_number` | $CN$ | - | real_array | (0.0, 100.0]: USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), table 10-1, p. 10-6: from CN 100, S = 0, to CN 0, S infinite | [40.0, 100.0]: USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), chapter 2, limitations, p. 2-11: when the weighted CN is less than 40, use another procedure to determine runoff | [30.0, 98.0]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), the curve numbers model build gives the cells, columns cn_a to cn_d: 30 (forest on soil group A) to 98 (water, roofs and paved roads) |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `finite_retention` | precondition | 1000 / CN is a finite float64: CN above about 5.6e-306 | IEEE 754 binary64, the float64 of NumPy: largest finite number 1.8e308, the quotient 1000 / CN of NEH 630-10 eq. 10-12 |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `s_scale` | $1000$ | 1000.0 | in | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches |
| `s_offset` | $10$ | 10.0 | in | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches |
| `initial_abstraction_ratio` | $\lambda$ | 0.2 | - | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-10, p. 10-3: Ia = 0.2 S; p. 10-4: another ratio needs another set of curve numbers |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `retention_in` | in | real_array | [0.0, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- S in inches, as SFINCS reads its scsfile (SFINCS v2.4.1, docs/input.rst)
- the initial abstraction Ia = lambda S with lambda = 0.2, the ratio the curve numbers of NEH 630 chapter 9 are made for, written as sfacinf; SFINCS applies it
- a cell without a curve number (a gap of the raster or of the soil groups) gets S = 0, as CN 100: no infiltration, all rain runs off; model build reports it with the warning cn_gaps
- the curve number of the antecedent runoff condition II, as the tables give it

**Assumptions**

- SFINCS computes the infiltration of the SCS method from S and lambda (a computation delegated to the engine, CMP-1.2)

**Validation:** none: S is the definition of the curve number (NEH 630-10, eq. 10-12); NEH 630 chapters 9 and 10 report how the curve numbers fit observed runoff

**Notices:** `outside_applicability`

**Numerical traps (CMP-6.6)**

- `singular_at_bound`: 1000 / CN at the excluded bound CN = 0: the range case curve_number-physical_low is refused, and the precondition finite_retention refuses curve_number-physical_low_inside (5e-324)

**Properties (CMP-6.5)**

- units: unit_specific
- monotonic: `curve_number` decreasing
- limit `no_retention`: CN = 100 gives S = 0
- limit `gap_is_no_infiltration`: a cell without a curve number gets S = 0, as CN 100
- limit `exact_rational`: S equals 1000/CN - 10 in exact rational arithmetic for every whole CN from 1 to 100

**Reference cases (CMP-6.1)**

- `tests/fixtures/formulas/scs-cases.json`

**Oracles (CMP-6.2 to CMP-6.4)**

- exact: S = 1000/CN - 10 in exact rational arithmetic (fractions) for every whole CN from 1 to 100 (`tests/unit/test_formulas_scs.py (limit exact_rational)`)

**Tests by class (CMP §6):** reference cases (CMP-6.1); oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="scs_curve_number"></a>
### SCS curve number of a potential maximum retention S in mm

`hydraulik.model.scs.curve_number_from_retention` · family `empirical` · formula_version 1 · status **referenced** · mutation score not measured

$$
CN = \frac{1000}{10 + S / 25.4}
$$

Plain text: `CN = 1000 / (10 + S / 25.4) = 25400 / (S + 254) [S in mm]`

**Sources**

- USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-13, p. 10-4: CN = 1000 / (10 + S / 25.4), S in mm (open) <https://www.hydrocad.net/neh/630ch10.pdf>
- USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches (open) <https://www.hydrocad.net/neh/630ch10.pdf>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `retention_mm` | $S$ | mm | real_array | [0.0, inf), test bound high 25146.0 (the retention of CN 1 by NEH 630-10 eq. 10-13; a larger S is a curve number below 1, which no table gives) | [0.0, 381.0]: USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), chapter 2, limitations, p. 2-11: a weighted CN of 40 or more, S = 25.4 (1000/40 - 10) = 381 mm by NEH 630-10 eq. 10-13 | [5.0, 600.0]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), the curve numbers model build gives the cells, the retention of its curve numbers 98 to 30 by NEH 630-10 eq. 10-13: 5.2 to 592.7 mm |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `s_scale` | $1000$ | 1000.0 | in | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches |
| `s_offset` | $10$ | 10.0 | in | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), eq. 10-12, p. 10-4: CN = 1000 / (10 + S), S in inches |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `curve_number` | - | real_array | (0.0, 100.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- S in mm, the form of NEH 630-10 eq. 10-13: the inch form of eq. 10-12 with the exact 25.4 mm/in of the units table
- a gap of the retention raster stays a gap; the model takes it as a cell without a curve number (scs_retention)

**Assumptions**

None stated.

**Validation:** none: CN is the definition of the retention (NEH 630-10, eq. 10-13)

**Notices:** `outside_applicability`

**Numerical traps (CMP-6.6)**

None applies: the denominator S + 254 mm is at least 254 mm on the physical range, and the formula has no root, logarithm or exponential

**Properties (CMP-6.5)**

- units: unit_specific
- monotonic: `retention_mm` decreasing
- limit `no_retention`: S = 0 gives CN = 100
- limit `exact_rational`: CN equals 25400 / (S + 254) in exact rational arithmetic for S on a grid of quarter mm up to 1000 mm

**Reference cases (CMP-6.1)**

- `tests/fixtures/formulas/scs-cases.json`

**Oracles (CMP-6.2 to CMP-6.4)**

- exact: CN = 25400 / (S + 254) in exact rational arithmetic (fractions) for S on a grid of quarter mm (`tests/unit/test_formulas_scs.py (limit exact_rational)`)

**Tests by class (CMP §6):** reference cases (CMP-6.1); oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5).

<a id="exchange_law"></a>
### Discharge between a surface cell and a sewer node: free weir, Villemonte, orifice cap and spill

`hydraulik.coupling.laws.exchange_discharge_m3s` · family `empirical` · formula_version 1 · status **referenced** · mutation score not measured

$$
Q = \begin{cases} -Q_o(h_2 - h_1) & h_2 \ge h_1 \\ 0 & h_1 \le 0 \\ \min\left(\tfrac{2}{3} C_w P \sqrt{2g}\, h_1^{3/2} K,\ Q_o(h_1 - \max(h_2, 0))\right) & \text{otherwise} \end{cases},\quad K = \left[1 - (h_2/h_1)^{3/2}\right]^{0.385},\quad Q_o(d) = C_o A \sqrt{2g} \begin{cases} \sqrt{d} & d \ge \delta \\ d / \sqrt{\delta} & d < \delta \end{cases},\quad P = 2\sqrt{\pi A}
$$

Plain text: `with the surface depth h1 and the head h2 over the rim of the node, its area A and perimeter P = 2 sqrt(pi A): h2 >= h1: Q = -Q_o(h2 - h1); h1 <= 0: Q = 0; otherwise Q = min(2/3 C_w P sqrt(2 g) h1^(3/2) K, Q_o(h1 - max(h2, 0))) with K = [1 - (h2/h1)^(3/2)]^0.385 if h2 > 0, else K = 1; Q_o(d) = C_o A sqrt(2 g) sqrt(d) for d >= 0.01 m, C_o A sqrt(2 g) d / sqrt(0.01) below`

**Sources**

- Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, eqs. (1), (3) and (4), pp. 422-423: the free weir over the perimeter of the manhole, the orifice of its area (open) <https://publications.aston.ac.uk/id/eprint/47123/>
- Rossman, L. A. (2017). Storm Water Management Model Reference Manual, Volume II - Hydraulics, EPA/600/R-17/111, U.S. EPA, eq. 6-26, p. 120 (also eq. 6-13, p. 112): Villemonte's factor (open) <https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100S9AS.TXT>
- INRAE, UMR G-EAU. Cassiopee documentation 4.16.3, Villemonte 1947: K = [1 - (h2/h1)^n]^0.385, n = 1.5 for a rectangular weir (open) <https://hydraulique.g-eau.fr/cassiopee/4.16.3/assets/docs/en/calculators/structures/villemonte_1947.html>
- Thompson, A. and Taylor, B. N. (2008). Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.9: standard acceleration of free fall, 9.806 65 m/s2, exact (open) <https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `surface_depth_m` | $h_1$ | m | real | [0.0, inf), test bound high 100.0 (a hundred metres of water over a manhole, beyond any urban flood) | unstated | [0.0, 0.5]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl on SFINCS v2.4.1 (the live corpus of model couple): the water stands up to 0.44 m over the rim of the manhole |
| `head_above_rim_m` | $h_2$ | m | real | (-inf, inf), test bound low -100.0 and high 100.0 (a hundred metres of head under or over a rim, beyond any sewer depth or surcharge) | unstated | [-2.0, 0.5]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl: from the invert, 2 m below the rim, to 0.46 m over it in coordinator, where the head is held (0.98 m in a numerical spike) |
| `node_area_m2` | $A$ | m2 | real | (0.0, inf), test bound high 100.0 (a chamber of 100 m2, larger than any manhole) | unstated | [1.0, 2.0]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, 1.167 m2, SWMM's MIN_SURFAREA, in the live runs and the unit tests; up to 2 m2 at the points of the law's decimal oracle |
| `weir_coefficient` | $C_w$ | - | real | [0.0, inf), test bound high 10.0 (ten times the largest coefficient Rubinato et al. calibrated, 0.587 of the free weir) | unstated | [0.493, 0.587]: Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, table 3, p. 429: S1, free weir, 0.493 to 0.587 within the experimental error (0.540 expected, Hydraulik's default) |
| `orifice_coefficient` | $C_o$ | - | real | [0.0, inf), test bound high 10.0 (ten times the largest coefficient of a sharp-edged orifice, 0.61) | unstated | [0.159, 0.174]: Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, table 3, p. 429: S3 and S4, orifice, 0.159 to 0.174 within the experimental error (0.167 expected, Hydraulik's default) |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `free_weir_tested_depth` | applicability | where water flows into the node, its depth over the rim is at most 0.062 D, D = 2 sqrt(A / pi) the diameter of the node | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, section 4.1.1, p. 426: the free weir is shown to be valid up to the depth 0.062 D, the maximum tested |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `g` | $g$ | 9.80665 | m/s2 | Thompson, A. and Taylor, B. N. (2008). Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.9: standard acceleration of free fall, 9.806 65 m/s2, exact |
| `weir_fraction` | $\tfrac{2}{3}$ | 2/3 | - | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, eq. (1), p. 422 |
| `weir_exponent` | $\tfrac{3}{2}$ | 3/2 | - | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, eq. (1), p. 422 |
| `villemonte_n` | $n$ | 3/2 | - | Rossman, L. A. (2017). Storm Water Management Model Reference Manual, Volume II - Hydraulics, EPA/600/R-17/111, U.S. EPA, eq. 6-26, p. 120: n = 3/2 for transverse weirs (Cassiopee: 1.5 for a rectangular weir) |
| `villemonte_exponent` | $0.385$ | 0.385 | - | Rossman, L. A. (2017). Storm Water Management Model Reference Manual, Volume II - Hydraulics, EPA/600/R-17/111, U.S. EPA, eq. 6-26, p. 120, after Villemonte (1947), Engineering News-Record, p. 866, whose scan could not be reached; Cassiopee gives the same exponent |
| `linear_below` | $\delta$ | 0.01 | m | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes, extraction note 3 and README), README 3.6: the orifice law is linear below 1 cm so that its slope stays bounded at a level difference of 0; the author's value, no open source (CMP-2.4 deviation until the author's values) |
| `tested_depth_ratio` | $0.062$ | 0.062 | - | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, section 4.1.1, p. 426: the deepest free weir tested, 0.062 of the diameter of the manhole |
| `default_node_area` | $A$ | 1.167 | m2 | Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA, p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default |
| `default_weir_coefficient` | $C_w$ | 0.54 | - | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, table 3, p. 429: S1, free weir, 0.540 (also Itzi's free_weir_coeff) |
| `default_orifice_coefficient` | $C_o$ | 0.167 | - | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, table 3, p. 429: S3, orifice, 0.167 (also Itzi's orifice_coeff) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `discharge_m3s` | m3/s | real | (-inf, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- SI units: g = 9.806 65 m/s2, the conventional standard gravity (NIST SP 811)
- discharge positive from the surface into the node, negative when the node spills; depth and head measured from the rim of the node, which is the bed of its cell
- Hydraulik's defaults: C_w = 0.54, C_o = 0.167 (Rubinato et al. 2017, a manhole without a lid) and A = 1.167 m2, SWMM's MIN_SURFAREA, which the coupling writes into the SWMM input so that both use the same node

**Assumptions**

- Villemonte's factor reduces the free weir once the head rises above the rim, instead of the submerged weir of Rubinato et al. (eq. (2), coefficient 0.056): Hydraulik's choice, which keeps the law continuous
- the orifice law caps the flow from the surface into the node with the coefficient of the spill; Rubinato et al. give that equation (eq. (3)) no coefficient
- below the rim the water falls freely into the node: the head of the orifice is the surface depth
- the velocity head of the surface flow is neglected, as in Rubinato et al.

**Validation:** Rubinato et al. (2017), table 3, p. 429: R2 of 0.988 of the calibrated free weir (S1) and of 0.998 of the orifice (S3, S4) against their steady measurements on a manhole of 240 mm at a scale of 1/6

**Notices:** `outside_applicability`

**Numerical traps (CMP-6.6)**

- `singular_at_bound`: the square root of the orifice law at a level difference of 0: linear below 1 cm (the constant linear_below), so its slope stays bounded; the limits equal_levels and continuous

**Properties (CMP-6.5)**

- units: unit_specific
- monotonic: `surface_depth_m` increasing, `head_above_rim_m` decreasing, `weir_coefficient` increasing
- limit `dry_cell`: a cell without water over the rim, the head below it, exchanges nothing
- limit `equal_levels`: a head at the level of the surface exchanges nothing
- limit `continuous`: no jump where the head crosses the rim or reaches the surface
- limit `decimal_oracle`: the law equals the same law written in another form in decimal arithmetic of 50 digits, in each of its branches

**Reference cases (CMP-6.1)**

- `tests/fixtures/formulas/exchange-cases.json`

**Oracles (CMP-6.2 to CMP-6.4)**

- algorithm: the law written in another form and evaluated in decimal arithmetic of 50 digits, in each of its branches (`tests/unit/test_formulas_coupling.py (limit decimal_oracle)`)

**Tests by class (CMP §6):** reference cases (CMP-6.1); oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="exchange_relaxation"></a>
### Under-relaxation of the exchange discharge

`hydraulik.coupling.laws.relax` · family `scheme` · formula_version 1 · status **oracle only** · mutation score not measured

$$
Q = w\,Q_{new} + (1 - w)\,Q_{previous}
$$

Plain text: `Q = w Q_new + (1 - w) Q_previous`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes, extraction note 3 and README), README 2.5 and 3.9: the relaxation of the coordinator, 0.1 (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `new_m3s` | $Q_{new}$ | m3/s | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl: up to 0.54 m3/s into the manhole, and the law spills up to 0.16 m3/s in coordinator |
| `previous_m3s` | $Q_{previous}$ | m3/s | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl: up to 0.54 m3/s into the manhole, and the law spills up to 0.16 m3/s in coordinator |
| `weight` | $w$ | - | real | (0.0, 1.0] | unstated | [0.1, 1.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, two ways to spill: 1 in swmm_flooding, 0.1 in coordinator, the defaults of --relaxation |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `relaxed_m3s` | m3/s | real | (-inf, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- w is the option --relaxation; 1 (no relaxation) in swmm_flooding and 0.1 in coordinator unless given
- the volume handed to the other model is that of the relaxed discharge, so the relaxation keeps the water balance (coupling_interval)

**Assumptions**

None stated.

**Validation:** none

**Notices:** none

**Numerical traps (CMP-6.6)**

- `stability_bound`: w = 0 would freeze the exchange and w above 1 over-relax it: the range cases weight-physical_low and weight-physical_high_beyond are refused

**Properties (CMP-6.5)**

- units: homogeneous
- monotonic: `new_m3s` increasing, `previous_m3s` increasing
- scaling `discharge`: inputs times 2^e (`new_m3s` e = 1.0, `previous_m3s` e = 1.0) give outputs times 2^e (`relaxed_m3s` e = 1.0)
- limit `no_relaxation`: w = 1 gives the new discharge
- limit `exact_rational`: the relaxed discharge equals w Q_new + (1 - w) Q_previous in exact rational arithmetic

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

- exact: w Q_new + (1 - w) Q_previous in exact rational arithmetic (fractions) (`tests/unit/test_formulas_coupling.py (limit exact_rational)`)

**Tests by class (CMP §6):** oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="available_water_limit"></a>
### Inflow of the nodes of a cell limited to the water that stands in it

`hydraulik.coupling.laws.limit_to_available_water` · family `scheme` · formula_version 1 · status **oracle only** · mutation score not measured

$$
Q_i' = \begin{cases} s\,Q_i & Q_i > 0 \\ Q_i & \text{otherwise} \end{cases},\quad s = \begin{cases} \min\left(1, \frac{h A}{W \sum_j \max(Q_j, 0)}\right) & h > 0 \\ 0 & h = 0 \end{cases}
$$

Plain text: `Q_i' = s Q_i for Q_i > 0, Q_i' = Q_i otherwise; s = min(1, h A / (W sum_j max(Q_j, 0))) in a wet cell, s = 1 there when no node takes water, s = 0 in a dry cell (h = 0); W = dt_c + dtmax`

**Sources**

- Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, eq. (10), p. 425: a boundary cell cannot lose more water than it holds, the exchange limited to the depth times the area over the time step (open) <https://publications.aston.ac.uk/id/eprint/47123/>
- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `discharge_m3s` | $Q$ | m3/s | real_array | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl: up to 0.54 m3/s into the manhole, and the law spills up to 0.16 m3/s in coordinator |
| `depth_m` | $h$ | m | real | [0.0, inf), test bound high 100.0 (a hundred metres of water, beyond any urban flood) | unstated | [0.0, 0.5]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, the live runs of the bowl on SFINCS v2.4.1 (the live corpus of model couple): the water stands up to 0.44 m over the rim of the manhole |
| `cell_area_m2` | $A$ | m2 | real | (0.0, inf), test bound high 1000000.0 (a cell of 1 km by 1 km, coarser than any model of a town) | unstated | [1.0, 100.0]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2 whose rim is the bed, 2 m deep) and the networks of tests/unit, cells of 1 m to 10 m, the bowl 5 m |
| `window_s` | $W$ | s | real | (0.0, inf), test bound high 86400.0 (a day, longer than any exchange interval) | unstated | [2.0, 60.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop: dt_c of 1 s to 30 s, dtmax at most dt_c in the staged model |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `normal_water` | precondition | in a wet cell, h A is a normal float64 number, and so is the sum of the inflows where the water of the cell limits them: at least 2.2e-308 | IEEE 754 binary64, the float64 of NumPy: smallest normal number 2.2250738585072014e-308, below it a number is subnormal and loses precision, which the share h A / (W sum max(Q, 0)) would carry |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `limited_m3s` | m3/s | real_array | (-inf, inf) | 4 ulp of the bound |
| `share` | - | real | [0.0, 1.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- only water from the surface into the network is limited; a spill is never limited
- the nodes of one cell share one limit in proportion of their inflows (ADR-0005)
- the window W is the exchange interval plus dtmax of SFINCS, the longest interval SFINCS may take before the exchange is set again

**Assumptions**

- SFINCS clips the level at the bed and creates the water it could not remove (extraction note 7), so the coupler never asks a cell for more than it holds over W; Hydraulik's construction

**Validation:** none

**Notices:** none

**Numerical traps (CMP-6.6)**

- `difference_denominator`: the share h A / (W sum max(Q, 0)) when no node takes water: the limit no_inflow (share 1, discharges unchanged), and s = 0 in a dry cell whatever the nodes ask (the limit dry_cell)

**Properties (CMP-6.5)**

- units: homogeneous
- monotonic: `depth_m` increasing, `cell_area_m2` increasing, `window_s` decreasing
- scaling `length`: inputs times 2^e (`discharge_m3s` e = 3.0, `depth_m` e = 1.0, `cell_area_m2` e = 2.0) give outputs times 2^e (`limited_m3s` e = 3.0)
- scaling `time`: inputs times 2^e (`discharge_m3s` e = -1.0, `window_s` e = 1.0) give outputs times 2^e (`limited_m3s` e = -1.0)
- limit `no_inflow`: nodes that only spill keep their discharges, with share 1, in a wet cell
- limit `dry_cell`: a dry cell gives no water: every inflow becomes 0, a spill stays, the share is 0
- limit `exact_rational`: the limited discharges equal h A / W shared in proportion of the inflows in exact rational arithmetic
- conservation `water_of_the_cell`: the nodes of a cell together take at most the water that stands in it over the window, h A / W

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

- exact: h A / W shared in proportion of the inflows in exact rational arithmetic (fractions) (`tests/unit/test_formulas_coupling.py (limit exact_rational)`)

**Tests by class (CMP §6):** oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="coupling_interval"></a>
### Volumes of one node in one interval of the explicit coupling of SFINCS and SWMM

`hydraulik.coupling.scheme.interval_volumes` · family `scheme` · formula_version 1 · status **oracle only** · mutation score not measured

$$
V = Q\,\Delta t_s,\quad R = s\,\Delta t_s,\quad q = Q\,\frac{\Delta t_s}{\Delta t_c} + q_{in}
$$

Plain text: `V = Q dt_s; R = s dt_s; q = Q dt_s / dt_c + q_in; the surface loses V - R, the network gets q dt_c; s = P / dt_c in swmm_flooding (P flooded by SWMM and not yet handed back), s = 0 in coordinator`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop: V = Q (t_new - t_old), SWMM gets V / dt_c; two ways to spill (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), extraction note 3: the explicit scheme that exchanges volumes (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `discharge_m3s` | $Q$ | m3/s | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2) and the networks of tests/unit, the live runs of the bowl on SFINCS v2.4.1 (the live corpus of model couple): up to 0.54 m3/s into the manhole, and the law spills up to 0.16 m3/s in coordinator |
| `spill_m3s` | $s$ | m3/s | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [0.0, 0.8]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2) and the networks of tests/unit, the live runs of the bowl: SWMM's flooding comes back at up to 0.71 m3/s |
| `interval_s` | $\Delta t_c$ | s | real | (0.0, inf), test bound high 86400.0 (a day, longer than any exchange interval) | unstated | [1.0, 30.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Evidence: dt_c of 1 s and 5 s; the catalog of model couple, 30 s halves the exchange of a surcharged network |
| `advanced_s` | $\Delta t_s$ | s | real | (0.0, inf), test bound high 86400.0 (a day, longer than any exchange interval) | unstated | [0.5, 60.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop: SFINCS overshoots the end of the interval by up to one step, dtmax at most dt_c |
| `inflow_m3s` | $q_{in}$ | m3/s | real | [0.0, inf), test bound high 1000.0 (a thousand m3/s into one node, beyond any sewer) | unstated | [0.0, 0.2]: Hydraulik's tests and live runs of model couple: the bowl of ADR-0005 (20 x 20 cells of 5 m, a manhole of 1.167 m2) and the networks of tests/unit, the live runs of the bowl: the hydrograph of hydrolog route network peaks at 0.175 m3/s; the unit tests give 0.01 to 0.11 m3/s |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `finite_volumes` | precondition | V, R and Q dt_s / dt_c + q_in are finite float64 numbers: an interval above about 1e-300 s at the discharges and times of the test ranges | IEEE 754 binary64, the float64 of NumPy: largest finite number 1.8e308, the quotient dt_s / dt_c of the lateral inflow |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `taken_m3` | m3 | real | (-inf, inf) | 4 ulp of the bound |
| `returned_m3` | m3 | real | (-inf, inf) | 4 ulp of the bound |
| `lateral_inflow_m3s` | m3/s | real | (-inf, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- an explicit scheme: each interval the law, the relaxation and the limit set the discharges, SFINCS advances, then SWMM advances in strides of 1 s to the end of the interval
- volumes, not rates, are exchanged: what left the surface in the time SFINCS advanced is what SWMM gets over the interval, so the interface adds no water; what remains is a shift of at most one step of SFINCS
- swmm_flooding: what SWMM floods out of a node in an interval comes back to its cell over the next interval, s = P / dt_c; coordinator: the law spills the node and s = 0
- an inflow from outside enters at its discharge at the middle of the interval (the midpoint rule); the outfalls' volume is booked by the trapezoid rule of SWMM's strides

**Assumptions**

None stated.

**Validation:** none; ADR-0005 reports the water balance of live runs of the bowl on SFINCS v2.4.1: a total error of -0.125 % of the rain at dt_c = 1 s, of which the interface adds none

**Notices:** none

**Numerical traps (CMP-6.6)**

- `many_small_terms`: the loop adds the volumes of every interval of a run (couple): math.fsum, against an exact sum over a long run in tests/unit/test_coupler.py

**Properties (CMP-6.5)**

- units: homogeneous
- monotonic: `discharge_m3s` increasing
- scaling `discharge`: inputs times 2^e (`discharge_m3s` e = 1.0, `spill_m3s` e = 1.0, `inflow_m3s` e = 1.0) give outputs times 2^e (`taken_m3` e = 1.0, `returned_m3` e = 1.0, `lateral_inflow_m3s` e = 1.0)
- scaling `time`: inputs times 2^e (`interval_s` e = 1.0, `advanced_s` e = 1.0) give outputs times 2^e (`taken_m3` e = 1.0, `returned_m3` e = 1.0)
- limit `exact_rational`: the volumes and the lateral inflow equal V = Q dt_s, R = s dt_s and Q dt_s / dt_c + q_in in exact rational arithmetic
- conservation `network_gets_the_surface_water`: over the interval SWMM gets the volume that left the surface, besides the inflow: (q - q_in) dt_c = V
- conservation `surface_loses_the_exchange`: the surface loses what the node took less what came back: (Q - s) dt_s = V - R

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

- exact: V = Q dt_s, R = s dt_s and Q dt_s / dt_c + q_in in exact rational arithmetic (fractions) (`tests/unit/test_formulas_coupling.py (limit exact_rational)`)

**Tests by class (CMP §6):** oracles (CMP-6.2); generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="land_class_values"></a>
### Manning n and SCS curve number of a land class and soil group, from Hydraulik's class table

`hydraulik.model.landcover.class_values` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
(n, CN) = T(\text{class}, \text{HSG})
$$

Plain text: `(n, CN) = T(class, soil group), T the land-class table classes.csv`

**Sources**

- Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), the columns manning_n and cn_a to cn_d, each value with its basis (manning_basis, cn_basis: TR-55 tables 2-2a to 2-2c and 3-1, Kalyanapu et al. 2009, NEH 630 chapter 9); the author's own choice, provisional until he sets it (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/src/hydraulik/_data/landcover/classes.csv>
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the tables ship with the package; a --classes file replaces values and never adds classes (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, The classes, Sources (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `class_name` | $\text{class}$ | - | choice of water, forest, shrub, grass, arable, permanent_crops, barren, built_up_low, built_up_dense, commercial, industrial, road_paved, road_gravel, road_dirt, building, unclassified | – | – | – |
| `soil_group` | $\text{HSG}$ | - | choice of A, B, C, D | – | – | – |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `manning_n_min` |  | 0.001 | s/m^(1/3) | Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until the author's values (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the author's own choice, provisional until he sets it (ADR-0021, C4) |
| `manning_n_max` |  | 1.0 | s/m^(1/3) | Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until the author's values (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the author's own choice, provisional until he sets it (ADR-0021, C4) |
| `curve_number_min` |  | 30.0 | - | USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), table 2-2c, footnote 4, p. 2-7: actual curve number is less than 30; use CN = 30 for runoff computations |
| `curve_number_max` |  | 100.0 | - | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), table 10-1, p. 10-6: CN 100 is S = 0 |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `manning_n` | s/m^(1/3) | real | [0.001, 1.0]: Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until the author's values (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the author's own choice, provisional until he sets it (ADR-0021, C4) | 4 ulp of the bound |
| `curve_number` | - | real | [30.0, 100.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- n for shallow overland flow, several times that of channel and floodplain tables (docs/LAND_COVER.md)
- CN of the antecedent runoff condition II, Ia = 0.2 S, as TR-55 tables them
- a --classes file replaces values of the table; model build takes the shipped value of every value it does not replace
- every table, the shipped one and a --classes file, keeps n from manning_n_min to manning_n_max and CN from curve_number_min to curve_number_max, not decreasing from group A to D (model/classes.py, reason invalid_classes_table)
- the class unclassified, land that no polygon covers, has the values of grass

**Assumptions**

- the values of a class fit Polish land of that class; nobody has reviewed or calibrated them (docs/LAND_COVER.md)

**Validation:** none: literature values for shallow overland flow and TR-55 curve numbers, chosen per class by Hydraulik (ADR-0007), neither reviewed nor calibrated for Polish catchments

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

None applies: a lookup of categorical keys: no numeric class limit and no series

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `no_dimensional_input`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `groups_in_order`: CN does not fall from group A to D in any class

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5).

<a id="bdot10k_land_class"></a>
### Land class of a BDOT10k feature from its layer and attribute value

`hydraulik.model.landcover.land_class_of` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
\text{class} = M(\text{layer}, \text{value})
$$

Plain text: `class = M(layer, value), M the mapping table mapping.csv`

**Sources**

- Hydraulik's mapping of BDOT10k to the land classes, src/hydraulik/_data/landcover/mapping.csv (ADR-0007), a row per layer, attribute value and class, painted in the order of the file; the author's own choice, provisional until he sets it (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/src/hydraulik/_data/landcover/mapping.csv>
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Context: the classification list of GUGiK is the reference; Decision: the rows are painted in order (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, The mapping (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `layer` | $\text{layer}$ | - | choice of OT_PTWP_A, OT_PTLZ_A, OT_PTRK_A, OT_PTTR_A, OT_PTUT_A, OT_PTGN_A, OT_PTSO_A, OT_PTWZ_A, OT_PTZB_A, OT_PTNZ_A, OT_PTKM_A, OT_PTPL_A, OT_SKJZ_L, OT_BUBD_A | – | – | – |
| `value` | $\text{value}$ | - | choice of any, roślinność trawiasta, uprawa na gruntach ornych, pozostała zabudowa, jednorodzinna, wielorodzinna, handlowo-usługowa, przemysłowo-składowa, grunt naturalny, żwir, tłuczeń, * | – | – | – |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `row_in_mapping` | precondition | the mapping has a row of the layer and the value | Hydraulik's mapping of BDOT10k to the land classes, src/hydraulik/_data/landcover/mapping.csv (ADR-0007), a row per layer, attribute value and class, painted in the order of the file; the author's own choice, provisional until he sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `land_class` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- attribute values compare in Unicode NFC, case-folded, runs of white space as one space
- a feature is painted by every row it matches, in the order of the file: a later row lies over an earlier one, the buildings last as a mask of roofs
- a value that no row of its layer names, where the layer has no * row, is not painted and is reported (landcover_unmapped)
- land that no feature covers is the class unclassified

**Assumptions**

None stated.

**Validation:** none: Hydraulik's reading of the BDOT10k classification (ADR-0007), checked against no land survey

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

None applies: a lookup of categorical keys: no numeric class limit and no series

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `no_dimensional_input`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `every_row`: each row of the mapping gives its class

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5).

<a id="painting_subdivision"></a>
### Cells of the painting grid of the land cover along a side of a cell of the model

`hydraulik.model.landcover.subdivision` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
k = \min\left(k_{max}, \max\left(1, \operatorname{round}(dx / c)\right)\right)
$$

Plain text: `k = min(k_max, max(1, round(dx / c))), half to even`

**Sources**

- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Options, A: the classes painted on a grid of about 1 m, the accuracy of BDOT10k (1 to 3 m), and averaged over the area of each cell; the author's own choice, provisional until he sets it (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `dx_m` | $dx$ | m | real | (0.0, inf), test bound high 10000.0 (ten kilometres, coarser than any grid of a flood model) | unstated | [1.0, 100.0]: Hydraulik's reference corpus of model build (tests/reference/model) and ADR-0007, cells of 5 m and 100 m; ADR-0007, Context: the cells of a model are 5 to 25 m |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `painting_cell` | $c$ | 1.0 | m | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Options, A: the classes painted on a grid of about 1 m, the accuracy of BDOT10k (1 to 3 m), and averaged over the area of each cell; the author's own choice, provisional until he sets it (ADR-0021, C4) |
| `max_subdivision` | $k_{max}$ | 10.0 | - | Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: at most ten painting cells to a side of a cell; the author's own choice, provisional until he sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `subdivision` | - | integer | [1.0, 10.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- round half to even (Python's round): a cell of 2.5 m has two painting cells to a side
- the painting cell is dx / k, about the painting cell c, never finer than dx / k_max

**Assumptions**

None stated.

**Validation:** none: the painting cell matches the accuracy of BDOT10k (ADR-0007); a finer grid gives the same shares at that accuracy

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit rounding: dx of 2.5 and 3.5 m, exactly half a painting cell over a whole number, and 10.5 m beyond k_max

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `none_generic`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `rounding`: dx of 2.5 and 3.5 m round half to even (2 and 4), at least one and at most k_max cells

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="road_buffer"></a>
### Distance by which a BDOT10k road line is buffered: half the width of its surface

`hydraulik.model.landcover.road_buffer_m` · family `empirical` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
b = \frac{w}{2}, \quad w = w_0 \text{ without a width}
$$

Plain text: `b = w / 2, w = w_0 where BDOT10k gives no width`

**Sources**

- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: roads on the ground are buffered by half the width of their surface, 5 m where it is missing (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 2 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `surface_width_m` | $w$ | m | real_array | (0.0, inf), test bound high 100.0 (a hundred metres, wider than the surface of any road) | unstated | [2.0, 5.0]: Hydraulik's tests of the land cover (tests/unit/test_landcover.py) and ADR-0007, roads of 2 and 4 m, and the width w_0 that a road without one gets |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `default_width` | $w_0$ | 5.0 | m | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: 5 m where the width is missing; the author's own choice, provisional until he sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `buffer_m` | m | real_array | [0.0, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- a width that BDOT10k leaves empty, writes as zero or negative, or that is no number is a gap
- only roads on the ground are buffered: bridges, tunnels and the conventional lines of crossings are not painted
- the buffer is flat at the ends of a line

**Assumptions**

None stated.

**Validation:** none: the width of the surface is the paved width of BDOT10k; nobody has compared the painted roads with a survey

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

None applies: half a width or of w_0: no denominator, root, logarithm or exponential; a gap takes w_0 (limit gap_takes_the_default)

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `measured_widths`: inputs times 2^e (`surface_width_m` e = 1.0) give outputs times 2^e (`buffer_m` e = 1.0)
- limit `gap_takes_the_default`: a road without a width is buffered by half of w_0

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5).

<a id="landcover_manning_n"></a>
### Manning n of a cell of the model: the area-weighted mean of its land classes

`hydraulik.model.landcover.cell_manning_n` · family `index` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
n = \sum_c s_c\, n_c + r\, n_{roof}
$$

Plain text: `n = sum_c s_c n_c + r n_roof`

**Sources**

- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: Manning n is the area-weighted mean; buildings change n only where they are raised; the author's own choice, provisional until he sets it (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 3 and 4 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `class_share` | $s_c$ | - | real_array | [0.0, 1.0] | unstated | [0.0, 1.0]: Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `roof_share` | $r$ | - | real_array | [0.0, 1.0] | unstated | [0.0, 1.0]: Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `class_manning_n` | $n_c$ | s/m^(1/3) | real_array | (0.0, inf), test bound high 8.0 (ten times the largest n of TR-55 table 3-1 (woods, dense underbrush, 0.80)) | unstated | [0.011, 0.4]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), manning_n: 0.011 (smooth surfaces, roofs, roads) to 0.40 (forest, shrubs) |
| `roof_manning_n` | $n_{roof}$ | s/m^(1/3) | real | (0.0, inf), test bound high 8.0 (ten times the largest n of TR-55 table 3-1 (woods, dense underbrush, 0.80)) | unstated | [0.011, 0.4]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), manning_n: 0.011 (smooth surfaces, roofs, roads) to 0.40 (forest, shrubs) |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `one_value_per_class` | precondition | a row of shares and an n for every class | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `one_share_per_cell` | precondition | a column of shares and a roof share for every cell | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `shares_add_up_to_one` | physical | sum_c s_c + r = 1 in every cell, within 1e-9 | Hydraulik's painter of the land cover, hydraulik.model.landcover, the shares are the painted cells of each class over their number: their sum is one up to the rounding of the quotients, far below 1e-9 |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `manning_n` | s/m^(1/3) | real_array | (0.0, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the roofs count only where the buildings are raised (--building-raise-m above zero): then s_c are the shares free of roofs and r the share under them; otherwise r = 0 and s_c are the shares of the classes under and beside the roofs
- the shares are those of the painting grid (painting_subdivision)

**Assumptions**

- the n of a cell of mixed land is the mean of the n of its classes weighted by their area

**Validation:** none: the area weighting is Hydraulik's choice (ADR-0007), compared with no observed flow

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

None applies: one product per class, at most the classes of the table, with shares that add up to one: no denominator, root or exponential, no gap and no long sum

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `roughness`: inputs times 2^e (`class_manning_n` e = 1.0, `roof_manning_n` e = 1.0) give outputs times 2^e (`manning_n` e = 1.0)
- limit `one_class`: a cell wholly of one class gets its n
- limit `under_a_roof`: a cell wholly under a roof that counts gets the n of the roof

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5).

<a id="landcover_curve_number"></a>
### Curve number of a cell of the model: the composite of its land classes for its soil group

`hydraulik.model.landcover.cell_curve_number` · family `index` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
CN = \sum_c s_c\, CN_c(g)
$$

Plain text: `CN = sum_c s_c CN_c(g), g the soil group of the cell`

**Sources**

- USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), figure 2-3, p. 2-10: the composite CN of pervious and connected impervious area, the impervious part at CN 98 (open) <http://caee.webhost.utexas.edu/prof/maidment/CE365KSpr15/Docs/TR55Manual.pdf>
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the curve number is the area-weighted mean for the soil group of the cell (TR-55 composite curve number); the author's own choice, provisional until he sets it (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 4 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `class_share` | $s_c$ | - | real_array | [0.0, 1.0] | unstated | [0.0, 1.0]: Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `class_curve_number` | $CN_c$ | - | real_array | (0.0, 100.0]: USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), table 10-1, p. 10-6: from CN 100, S = 0, to CN 0, S infinite | unstated | [30.0, 98.0]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), cn_a to cn_d: 30 (forest on group A) to 98 (water, roofs, paved roads) |
| `soil_group` | $g$ | - | real_array | [0.0, 3.0] | unstated | [0.0, 3.0]: Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 4: the soil group of the nearest cell of the HSG raster (1 A to 4 D, 0 no data), or the default group |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `four_soil_groups` | precondition | a curve number for each of the soil groups A to D | USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), figure 2-3, p. 2-10: the composite CN of pervious and connected impervious area, the impervious part at CN 98 |
| `one_row_per_class` | precondition | a row of shares and of curve numbers for every class | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `one_group_per_cell` | precondition | a column of shares and a soil group for every cell | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `whole_soil_groups` | physical | every soil group is a whole number | Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 4: the soil groups A, B, C and D |
| `shares_add_up_to_one` | physical | sum_c s_c = 1 in every cell, within 1e-9 | Hydraulik's painter of the land cover, hydraulik.model.landcover, the shares are the painted cells of each class over their number: their sum is one up to the rounding of the quotients, far below 1e-9 |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `curve_number` | - | real_array | (0.0, 100.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the roofs count at the class building whether or not the buildings are raised: a roof sheds the rain either way
- the soil group of a cell is that of the nearest cell of the HSG raster, or --default-hsg where it has none; a cell without one has no curve number, so no infiltration (scs_retention)
- the shares are those of the painting grid (painting_subdivision)

**Assumptions**

- the curve number of a cell of mixed land is the mean of the curve numbers of its classes weighted by their area, every impervious part connected

**Validation:** none: TR-55 (figure 2-3) composes the CN of a plot from its pervious and impervious parts; its use for the painted classes of a cell is Hydraulik's (ADR-0007), compared with no observed runoff

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `gap_propagation`: limit unknown_group and type case soil_group-nan_element: a gap of the soil group is a gap of the curve number, and of nothing else

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `curve_numbers`: inputs times 2^e (`class_curve_number` e = 1.0) give outputs times 2^e (`curve_number` e = 1.0)
- limit `one_class`: a cell wholly of one class gets its curve number for the soil group of the cell
- limit `unknown_group`: a cell without a soil group has no curve number

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="building_raise"></a>
### Elevation of the cells of the model that lie mostly under roofs, raised by --building-raise-m

`hydraulik.model.landcover.raised_elevation` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
z' = \begin{cases} z + h & r \ge r_b \\ z & r < r_b \end{cases}
$$

Plain text: `z' = z + h where r >= r_b, else z' = z`

**Sources**

- Hydraulik ADR-0008: the land cover enters model build through five options, and roofs are raised only on request, Decision: a cell with half or more of its area under roofs is raised by building_raise_m, whose default is 0 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0008-land-cover-options-of-model-build.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, In model build (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `elevation_m` | $z$ | m | real_array | (-inf, inf), test bound low -11000.0 and high 9000.0 (beyond the Earth's surface: the Challenger Deep about -11000 m, Everest about 8849 m) | unstated | [-2.0, 2500.0]: Główny Urząd Statystyczny, Rocznik Statystyczny Rzeczypospolitej Polskiej, dział Terytorium, the extreme points of Poland: Rysy 2499 m, the depression at Raczki Elbląskie -1.8 m |
| `roof_share` | $r$ | - | real_array | [0.0, 1.0] | unstated | [0.0, 1.0]: Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |
| `raise_m` | $h$ | m | real | [0.0, inf), test bound high 1000.0 (a kilometre, higher than any building a model raises) | unstated | [0.0, 10.0]: Hydraulik ADR-0008: the land cover enters model build through five options, and roofs are raised only on request, Decision: the default raise of 0; docs/USAGE.md: 3 m is what the checks of this project used |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `one_share_per_cell` | precondition | a roof share for every cell | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the share of each class in a cell is the area of its painted cells, from none to the whole cell |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `building_share` | $r_b$ | 0.5 | - | Hydraulik ADR-0008: the land cover enters model build through five options, and roofs are raised only on request, Decision: half or more of its area under roofs; the author's own choice, provisional until he sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `raised_elevation_m` | m | real_array | (-inf, inf) | 4 ulp of the bound |
| `roof_cells` | - | integer | [0.0, inf) | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- a share of exactly r_b counts as under roofs
- the cells mostly under roofs are counted whatever the raise; the elevation changes only for a raise above zero

**Assumptions**

None stated.

**Validation:** none: raising the footprints makes the water run round the buildings, a common choice for regular grids; the share and the height are the author's (ADR-0008), compared with no observed flood

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit half_under_roofs: a share of exactly r_b and the next float below it

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `heights`: inputs times 2^e (`elevation_m` e = 1.0, `raise_m` e = 1.0) give outputs times 2^e (`raised_elevation_m` e = 1.0)
- limit `half_under_roofs`: a cell exactly half under roofs is raised, the next share below is not; a raise of zero leaves every cell and still counts them

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="unclassified_land"></a>
### Warning that a share of the domain has no BDOT10k polygon

`hydraulik.model.landcover.unclassified_land` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
p \ge p_u
$$

Plain text: `landcover_unclassified where p >= p_u, else none`

**Sources**

- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: a warning when it is 1 % of the domain or more (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `unclassified_percent` | $p$ | % | real | [0.0, inf), test bound high 1000.0 (a share of the domain is at most 100 %; the sum of the painted areas may pass it by a rounding) | unstated | [0.0, 100.0]: Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: land that no polygon covers, none where BDOT10k covers the domain, all of it outside Poland |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `unclassified_limit` | $p_u$ | 1.0 | % | Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: 1 % of the domain or more; the author's own choice, provisional until he sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the unclassified land gets the values of grass (land_class_values)

**Assumptions**

None stated.

**Validation:** none: a threshold of the author's for a warning

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit at_the_limit: a share of exactly p_u and the next float below it

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `no_dimensional_input`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `at_the_limit`: a share of exactly p_u warns, the next float below does not

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="exchange_oscillation"></a>
### Limit cycle of the exchange of a node: too many changes of direction

`hydraulik.coupling.diagnostics.exchange_oscillation` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
k = \#\{\operatorname{sign} Q_{i+1} \ne \operatorname{sign} Q_i : |Q| > q_0\} > k_{max}
$$

Plain text: `k = changes of sign of Q among |Q| > q_0; exchange_oscillation where k > k_max`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: a continuity error above 5 %, an oscillation (more than 20 sign changes of the exchange of a node) and a head spike above the head held for 10 s are notices (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `exchange_m3s` | $Q$ | m3/s | real_array | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour, peak_exchange_m3s up to 0.34, peak_return_m3s up to 0.71 m3/s |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `noise_floor` | $q_0$ | 1e-06 | m3/s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until the author sets it (ADR-0021, C4) |
| `sign_change_limit` | $k_{max}$ | 20.0 | - | Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: a continuity error above 5 %, an oscillation (more than 20 sign changes of the exchange of a node) and a head spike above the head held for 10 s are notices |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `sign_flips` | - | integer | [0.0, inf) | 4 ulp of the bound |
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- a value whose magnitude is q_0 or less has no sign and is skipped
- the count compares consecutive values above the floor, whatever lies between

**Assumptions**

None stated.

**Validation:** none: the feasibility test saw limit cycles above the limit (README 3.9, 7.1); the limit is the author's, provisional

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit floor_and_limit: values exactly at q_0, and exactly k_max and k_max + 1 changes
- `gap_propagation`: type case exchange_m3s-nan_element: a gap is refused

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `none_generic`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `floor_and_limit`: zero and values at the floor are no sign; k_max changes are no oscillation, one more is

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="numerical_spike"></a>
### Head held at a node for the hold time, and the spikes of SWMM above it

`hydraulik.coupling.diagnostics.numerical_spike` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
H_T = \max_t \min_{t - T \le s \le t} H(s), \quad \max H - H_T > \Delta H
$$

Plain text: `H_T = max_t min_{t - T <= s <= t} H(s); numerical_spike where max H - H_T > dH`

**Sources**

- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)
- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: a continuity error above 5 %, an oscillation (more than 20 sign changes of the exchange of a node) and a head spike above the head held for 10 s are notices (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `times_s` | $t$ | s | real_array | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any coupled run) | unstated | [1.0, 3600.0]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour, the ends of the intervals, 1 to 3600 s |
| `head_m` | $H$ | m | real_array | (-inf, inf), test bound low -11000.0 and high 9000.0 (beyond the Earth's surface: the Challenger Deep about -11000 m, Everest about 8849 m) | unstated | [-2.0, 2500.0]: Główny Urząd Statystyczny, Rocznik Statystyczny Rzeczypospolitej Polskiej, dział Terytorium, the extreme points of Poland: Rysy 2499 m, the depression at Raczki Elbląskie -1.8 m; a head lies near the ground of its node |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `one_time_per_value` | precondition | a time for every value | Hydraulik's coupler, hydraulik.coupling.coupler, one value per exchange interval, at the end of each interval |
| `increasing_times` | precondition | the times rise from value to value | Hydraulik's coupler, hydraulik.coupling.coupler, one value per exchange interval, at the end of each interval |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `hold` | $T$ | 10.0 | s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: 5 s is too short (a spike lasts 5 to 10 s), 30 s cuts real short peaks by about 20 %, 10 s by 2 to 4 %; provisional until the author sets it (ADR-0021, C4) |
| `spike_tolerance` | $\Delta H$ | 0.05 | m | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until the author sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `held_max_head_m` | m | real | (-inf, inf) | 4 ulp of the bound |
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the hold window is closed: [t - T, t]
- a record shorter than T holds its minimum, the value held for all of it
- the excess of the raw maximum over the held one must exceed dH, not equal it

**Assumptions**

None stated.

**Validation:** none: README 7.1 of the feasibility test chose the hold against one measured peak (2 to 4 % lower at 10 s); the tolerance is the author's

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit spikes_and_plateaus: a plateau exactly T long
- `gap_propagation`: type case head_m-nan_element: a gap is refused

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `heads`: inputs times 2^e (`head_m` e = 1.0) give outputs times 2^e (`held_max_head_m` e = 1.0)
- limit `spikes_and_plateaus`: a one-second spike does not raise the held head and is flagged; a plateau as long as T is held; a record shorter than T holds its minimum

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="sustained_spill"></a>
### Sustained spill of a node: a spell long and large enough, not a false spill of a head spike

`hydraulik.coupling.diagnostics.sustained_spill` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
\exists\ \text{spell}: \Delta t \ge T \wedge V \ge V_0
$$

Plain text: `spells: runs of intervals with q > q_0; sustained where a spell lasts at least T and holds at least V_0`

**Sources**

- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: false spills are 0.01 to 0.10 m3 in 1 to 2 s, the real one of the test 532 m3 in 17 min; the volume threshold is still to be fixed (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `times_s` | $t$ | s | real_array | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any coupled run) | unstated | [1.0, 3600.0]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour, the ends of the intervals, 1 to 3600 s |
| `spill_m3s` | $q$ | m3/s | real_array | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [0.0, 0.8]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour, SWMM's flooding comes back at up to 0.71 m3/s |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `one_time_per_value` | precondition | a time for every value | Hydraulik's coupler, hydraulik.coupling.coupler, one value per exchange interval, at the end of each interval |
| `increasing_times` | precondition | the times rise from value to value | Hydraulik's coupler, hydraulik.coupling.coupler, one value per exchange interval, at the end of each interval |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `spill_floor` | $q_0$ | 1e-09 | m3/s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until the author sets it (ADR-0021, C4) |
| `min_spell` | $T$ | 10.0 | s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the hold time of the head, a spike lasts 5 to 10 s; provisional until the author sets it (ADR-0021, C4) |
| `min_volume` | $V_0$ | 1.0 | m3 | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: false spills of 0.01 to 0.10 m3; the volume threshold is provisional, still to be fixed |
| `lone_interval` | $\Delta t_1$ | 1.0 | s | Hydraulik's coupler, hydraulik.coupling.coupler, the shortest exchange interval, 1 s (--exchange-interval-s): the length given to the interval of a record of one value |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `total_m3` | m3 | real | (-inf, inf) | 4 ulp of the bound |
| `sustained_m3` | m3 | real | [0.0, inf) | 4 ulp of the bound |
| `longest_s` | s | real | [0.0, inf) | 4 ulp of the bound |
| `verdict` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the interval of a value is the time since the value before; the first takes the length of the second, or lone_interval when the record holds one value
- a spell is a run of consecutive intervals with a spill above the floor q_0
- the volume of an interval is its spill times its length; the sums are NumPy's pairwise sums

**Assumptions**

None stated.

**Validation:** none: README 7.1 of the feasibility test set the thresholds against the false spills of EXTRAN and one real spill; provisional

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit spells: a spill exactly at the floor q_0
- `gap_propagation`: type case spill_m3s-nan_element: a gap is refused

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `none_generic`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `spells`: a spill of 12 s is sustained, a false spill of 2 s is not, a long trickle below V_0 is not, a spill at the floor is none

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="balance_residual"></a>
### Flag of the residual of a water balance: an error of a closed model, a gain of an open one

`hydraulik.flags.balance_flag` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
|r| > r_{max}\ \text{(closed)}, \quad r < -r_{max}\ \text{(open)}
$$

Plain text: `balance_residual where closed and |r| > r_max; balance_gain where open and r < -r_max; else none`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the worker: the parent books the water and flags a residual above 1 %; with outflow cells only a gain is an error (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the checks of a run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `residual_percent` | $r$ | % | real | (-inf, inf), test bound low -10000.0 and high 10000.0 (a residual a hundred times the water that entered) | unstated | [-20.0, 20.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Evidence: -0.125 % of a right run, -12.1 % and +19.0 % with the wrong unit of qext |
| `open_boundary` | $\text{open}$ | - | choice of no, yes | – | – | – |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `residual_limit` | $r_{max}$ | 1.0 | % | Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the worker: a residual above 1 %; provisional until the author sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- a run forced at its boundary (water-level cells, discharge points) exchanges water the map does not hold: its residual is no check and is not flagged
- a SFINCS run without rain books no balance and is not flagged
- the residual must exceed r_max, not equal it

**Assumptions**

None stated.

**Validation:** none: a right coupled run closes within 0.3 % (ADR-0005, Evidence); the threshold is the author's

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit at_the_limits: residuals of exactly r_max and -r_max and the next floats beyond

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `no_dimensional_input`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `at_the_limits`: a residual of exactly r_max raises no flag, the next float beyond does; an open model is flagged only for a gain

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="rain_check"></a>
### Flag of a SFINCS map whose rain differs from the precipitation file

`hydraulik.flags.rain_flag` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
\frac{|P - P_f|}{P_f} > d_{max}
$$

Plain text: `d = |P - P_f| / P_f; rain_mismatch where d > d_max`

**Sources**

- Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: the rain of the map against the precipitation file, with the threshold of the balance (open)
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the checks of a run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `rain_m3` | $P$ | m3 | real | [0.0, inf), test bound high 1000000000.0 (a billion m3, 100 mm on 10,000 km2) | unstated | [100.0, 1000.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Evidence: the bowl, 60 mm of rain in 30 min on 20 x 20 cells of 5 m (600 m3), one hour |
| `expected_rain_m3` | $P_f$ | m3 | real | (0.0, inf), test bound high 1000000000.0 (a billion m3, 100 mm on 10,000 km2) | unstated | [100.0, 1000.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Evidence: the bowl, 60 mm of rain in 30 min on 20 x 20 cells of 5 m (600 m3), one hour |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `finite_difference` | precondition | \|P - P_f\| / P_f is a finite float64 | IEEE 754 binary64, the float64 of NumPy: largest finite number 1.8e308, the quotient of the rain check |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `rain_tolerance` | $d_{max}$ | 0.01 | - | Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: 1 % of the file's rain, the threshold of the balance; provisional until the author sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `rain_difference` | - | real | [0.0, inf) | 4 ulp of the bound |
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- checked only when the run had rain, its map holds the accumulated rain and the file's rain is known and above zero
- the difference must exceed d_max of the file's rain, not equal it

**Assumptions**

None stated.

**Validation:** none: SFINCS applies the rain of its file (cumprcp); a difference points at a wrong file or unit; the threshold is the author's

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit at_the_limit: a map rain of exactly (1 + d_max) P_f and the next float beyond

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `volumes`: inputs times 2^e (`rain_m3` e = 1.0, `expected_rain_m3` e = 1.0) give outputs times 2^e (none)
- limit `at_the_limit`: a difference of exactly d_max raises no flag, more does

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="time_check"></a>
### Flag of a SFINCS map whose last depth map is not at the end of the run

`hydraulik.flags.time_flag` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
|t_{map} - t_{end}| > o_{max}
$$

Plain text: `o = |t_map - t_end|; time_mismatch where o > o_max`

**Sources**

- Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: the depth map stored at the end gives the water left on the surface; one taken earlier does not (open)
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the checks of a run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `map_time_s` | $t_{map}$ | s | real | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any run) | unstated | [1800.0, 14400.0]: Hydraulik's model build (hydraulik.model.build), a run of a design rain of 15 to 180 min and the recession of 60 min of --recession-min |
| `end_time_s` | $t_{end}$ | s | real | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any run) | unstated | [1800.0, 14400.0]: Hydraulik's model build (hydraulik.model.build), a run of a design rain of 15 to 180 min and the recession of 60 min of --recession-min |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `time_tolerance` | $o_{max}$ | 1.0 | s | Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: 1 s; provisional until the author sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `time_offset_s` | s | real | [0.0, inf) | 4 ulp of the bound |
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- checked only when the map gives the end of the run
- the distance must exceed o_max, not equal it

**Assumptions**

None stated.

**Validation:** none: a run that ends between two output times keeps its last map earlier; the threshold is the author's

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit at_the_limit: a distance of exactly o_max and the next float beyond

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `times`: inputs times 2^e (`map_time_s` e = 1.0, `end_time_s` e = 1.0) give outputs times 2^e (`time_offset_s` e = 1.0)
- limit `at_the_limit`: a map exactly o_max from the end raises no flag, the next float beyond does

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).

<a id="continuity_check"></a>
### Notice of a SWMM run whose flow-routing continuity error is too large

`hydraulik.flags.continuity_flag` · family `classification` · formula_version 1 · status **unreferenced** · mutation score not measured

$$
|e| > e_{max}
$$

Plain text: `continuity_error where |e| > e_max`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: a continuity error above 5 % is a notice (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (the author's notes), README 7.1: the checks of a run and their thresholds, provisional until the author sets it (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `continuity_error_percent` | $e$ | % | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (ten times all the water of the run) | unstated | [-3.0, 12.0]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json) and ADR-0005, -0.48 to 11.3 % in the live runs; -2.3 % with SLOT (ADR-0005, Evidence) |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `continuity_limit` | $e_{max}$ | 5.0 | % | Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: above 5 %; provisional until the author sets it (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the error of the flow routing, the last continuity error of SWMM's report
- the error must exceed e_max, either sign, not equal it

**Assumptions**

None stated.

**Validation:** none: SWMM reports the error of its own routing; the threshold is the author's

**Notices:** `unreferenced_formula`

**Numerical traps (CMP-6.6)**

- `class_limit`: limit at_the_limit: errors of exactly e_max and -e_max and the next floats beyond

**Properties (CMP-6.5)**

- units: homogeneous
- scaling `no_dimensional_input`: inputs times 2^e (none) give outputs times 2^e (none)
- limit `at_the_limit`: an error of exactly e_max, either sign, gives no notice, the next float beyond does

**Reference cases (CMP-6.1)**

None.

**Oracles (CMP-6.2 to CMP-6.4)**

None.

**Tests by class (CMP §6):** generated ranges and types (CMP-6.5); properties (CMP-6.5); numerical traps (CMP-6.6).
