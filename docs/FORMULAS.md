# Formulas of Hydraulik

<!-- Generated from the formula specs by nogat_formulas (CMP-2.6); do not edit. -->

## Tier A

| Formula | Function | Status | Version | Mutation score |
|---|---|---|---|---|
| [Potential maximum retention S of the SCS curve number, in inches](#scs_retention) | `hydraulik.model.scs.retention_in` | referenced | 1 | 100% |
| [SCS curve number of a potential maximum retention S in mm](#scs_curve_number) | `hydraulik.model.scs.curve_number_from_retention` | referenced | 1 | 100% |
| [Discharge between a surface cell and a sewer node: free weir, Villemonte, orifice cap and spill](#exchange_law) | `hydraulik.coupling.laws.exchange_discharge_m3s` | referenced | 1 | 100% |
| [Under-relaxation of the exchange discharge](#exchange_relaxation) | `hydraulik.coupling.laws.relax` | oracle only | 1 | 100% |
| [Inflow of the nodes of a cell limited to the water that stands in it](#available_water_limit) | `hydraulik.coupling.laws.limit_to_available_water` | oracle only | 1 | 100% |
| [Volumes of one node in one interval of the explicit coupling of SFINCS and SWMM](#coupling_interval) | `hydraulik.coupling.scheme.interval_volumes` | oracle only | 1 | 100% |
| [Manning n and SCS curve number of a land class and soil group, from Hydraulik's class table](#land_class_values) | `hydraulik.model.landcover.class_values` | unreferenced | 2 | not measured |
| [Land class of a BDOT10k feature from its layer and attribute value](#bdot10k_land_class) | `hydraulik.model.landcover.land_class_of` | unreferenced | 2 | not measured |
| [Cells of the painting grid of the land cover along a side of a cell of the model](#painting_subdivision) | `hydraulik.model.landcover.subdivision` | unreferenced | 1 | not measured |
| [Distance by which a BDOT10k road line is buffered: half the width of its surface](#road_buffer) | `hydraulik.model.landcover.road_buffer_m` | unreferenced | 1 | not measured |
| [Manning n of a cell of the model: the area-weighted mean of its land classes](#landcover_manning_n) | `hydraulik.model.landcover.cell_manning_n` | unreferenced | 1 | not measured |
| [Curve number of a cell of the model: the composite of its land classes for its soil group](#landcover_curve_number) | `hydraulik.model.landcover.cell_curve_number` | unreferenced | 1 | not measured |
| [Elevation of the cells of the model that lie mostly under roofs, raised by --building-raise-m](#building_raise) | `hydraulik.model.landcover.raised_elevation` | unreferenced | 1 | not measured |
| [Warning that a share of the domain has no BDOT10k polygon](#unclassified_land) | `hydraulik.model.landcover.unclassified_land` | unreferenced | 1 | not measured |
| [Limit cycle of the exchange of a node: too many changes of direction](#exchange_oscillation) | `hydraulik.coupling.diagnostics.exchange_oscillation` | unreferenced | 1 | not measured |
| [Head held at a node for the hold time, and the spikes of SWMM above it](#numerical_spike) | `hydraulik.coupling.diagnostics.numerical_spike` | unreferenced | 2 | not measured |
| [Sustained spill of a node: a spell long and large enough, not a false spill of a head spike](#sustained_spill) | `hydraulik.coupling.diagnostics.sustained_spill` | unreferenced | 1 | not measured |
| [Flag of the residual of a water balance: an error of a closed model, a gain of an open one](#balance_residual) | `hydraulik.flags.balance_flag` | unreferenced | 1 | not measured |
| [Flag of a SFINCS map whose rain differs from the precipitation file](#rain_check) | `hydraulik.flags.rain_flag` | unreferenced | 1 | not measured |
| [Flag of a SFINCS map whose last depth map is not at the end of the run](#time_check) | `hydraulik.flags.time_flag` | unreferenced | 1 | not measured |
| [Notice of a SWMM run whose flow-routing continuity error is too large](#continuity_check) | `hydraulik.flags.continuity_flag` | unreferenced | 1 | not measured |

<a id="scs_retention"></a>
### Potential maximum retention S of the SCS curve number, in inches

`hydraulik.model.scs.retention_in` · family `empirical` · formula_version 1 · status **referenced** · mutation score 100%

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
| `curve_number` | $CN$ | - | real_array | (0.0, 100.0]: USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), table 10-1, p. 10-6: from CN 100, S = 0, to CN 0, S infinite | [40.0, 100.0]: USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), chapter 2, limitations, p. 2-11: when the weighted CN is less than 40, use another procedure to determine runoff | [30.0, 98.0]: Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), the curve numbers model build gives the cells, the curve numbers of cover_cn.csv the classes take: 30 (forest on soil group A) to 98 (water, roofs and paved roads) |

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

`hydraulik.model.scs.curve_number_from_retention` · family `empirical` · formula_version 1 · status **referenced** · mutation score 100%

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

`hydraulik.coupling.laws.exchange_discharge_m3s` · family `empirical` · formula_version 1 · status **referenced** · mutation score 100%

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
| `linear_below` | $\delta$ | 0.01 | m | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes, README), README 3.6: the orifice law is linear below 1 cm so that its slope stays bounded at a level difference of 0; the project's own value, no open source (CMP-2.4 deviation until the values are set) |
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

`hydraulik.coupling.laws.relax` · family `scheme` · formula_version 1 · status **oracle only** · mutation score 100%

$$
Q = w\,Q_{new} + (1 - w)\,Q_{previous}
$$

Plain text: `Q = w Q_new + (1 - w) Q_previous`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes, README), README 2.5 and 3.9: the relaxation of the coordinator, 0.1 (author-provided)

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

`hydraulik.coupling.laws.limit_to_available_water` · family `scheme` · formula_version 1 · status **oracle only** · mutation score 100%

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

- SFINCS clips the level at the bed and creates the water it could not remove, so the coupler never asks a cell for more than it holds over W; Hydraulik's construction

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

`hydraulik.coupling.scheme.interval_volumes` · family `scheme` · formula_version 1 · status **oracle only** · mutation score 100%

$$
V = Q\,\Delta t_s,\quad R = s\,\Delta t_s,\quad q = Q\,\frac{\Delta t_s}{\Delta t_c} + q_{in}
$$

Plain text: `V = Q dt_s; R = s dt_s; q = Q dt_s / dt_c + q_in; the surface loses V - R, the network gets q dt_c; s = P / dt_c in swmm_flooding (P flooded by SWMM and not yet handed back), s = 0 in coordinator`

**Sources**

- Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the loop: V = Q (t_new - t_old), SWMM gets V / dt_c; two ways to spill (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0005-coupler.md>
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), the explicit scheme that exchanges volumes (author-provided)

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

`hydraulik.model.landcover.class_values` · family `classification` · formula_version 2 · status **unreferenced** · mutation score not measured

$$
(n, CN) = T(\text{class}, \text{HSG})
$$

Plain text: `(n, CN) = T(class, soil group), T the land-class table classes.csv with the curve numbers of cover_cn.csv`

**Sources**

- Hydraulik's land-class table, src/hydraulik/_data/landcover/classes.csv (ADR-0007), the column manning_n with its basis (TR-55 table 3-1, Kalyanapu et al. 2009), the project's own choice, provisional until it is set (ADR-0021, C4); the columns cover_layer and cover_value, the row of cover_cn.csv that gives the curve numbers (open) <https://github.com/Daldek/Hydraulik/blob/develop/src/hydraulik/_data/landcover/classes.csv>
- Hydrolog, the table cover_cn (its ADR-0086): curve numbers of the land cover classes of BDOT10k, from TR-55 (1986), tables 2-2a to 2-2c, version 1, copied as src/hydraulik/_data/landcover/cover_cn.csv (ADR-0022) (open) <https://github.com/Daldek/Hydrolog/blob/develop/docs/decisions/0086-the-cover-table-of-bdot10k-as-shared-data.md>
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the tables ship with the package; a --classes-file file replaces values and never adds classes (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, The classes, Sources (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `class_name` | $\text{class}$ | - | choice of water, forest, shrub, grass, arable, permanent_crops, barren, wasteland, technical, built_up_low, built_up_dense, commercial, industrial, road_strip, road_paved, road_gravel, road_dirt, building, unclassified | – | – | – |
| `soil_group` | $\text{HSG}$ | - | choice of A, B, C, D | – | – | – |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `manning_n_min` |  | 0.001 | s/m^(1/3) | Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until their values are set (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the project's own choice, provisional until it is set (ADR-0021, C4) |
| `manning_n_max` |  | 1.0 | s/m^(1/3) | Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until their values are set (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the project's own choice, provisional until it is set (ADR-0021, C4) |
| `curve_number_min` |  | 30.0 | - | USDA-SCS (1986). Urban Hydrology for Small Watersheds, Technical Release 55, 2nd ed. (210-VI-TR-55, June 1986), table 2-2c, footnote 4, p. 2-7: actual curve number is less than 30; use CN = 30 for runoff computations |
| `curve_number_max` |  | 100.0 | - | USDA-NRCS (2004). National Engineering Handbook, Part 630 Hydrology, Chapter 10: Estimation of Direct Runoff from Storm Rainfall (210-VI-NEH, July 2004), table 10-1, p. 10-6: CN 100 is S = 0 |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `manning_n` | s/m^(1/3) | real | [0.001, 1.0]: Hydraulik ADR-0021: formulas and their reference corpus, the class tables and thresholds unreferenced until their values are set (2026-12-13), Inventory, own Tier A (tables): the checks of a table, n 0.001 to 1 s/m^(1/3); the project's own choice, provisional until it is set (ADR-0021, C4) | 4 ulp of the bound |
| `curve_number` | - | real | [30.0, 100.0] | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- n for shallow overland flow, several times that of channel and floodplain tables (docs/LAND_COVER.md)
- CN of the antecedent runoff condition II, Ia = 0.2 S, as TR-55 tables them
- a --classes-file file replaces values of the table; model build takes the shipped value of every value it does not replace
- every table, the shipped one and a --classes-file file, keeps n from manning_n_min to manning_n_max and CN from curve_number_min to curve_number_max, not decreasing from group A to D (model/classes.py, reason invalid_classes_table)
- the class unclassified, land that no polygon covers, has the values of grass
- roofs and roads are painted over the plots with the curve numbers of a paved or an unpaved square, although the curve number of a built-up plot already counts its impervious part (docs/LAND_COVER.md)

**Assumptions**

- the values of a class fit Polish land of that class; nobody has reviewed or calibrated them (docs/LAND_COVER.md)

**Validation:** none: n are literature values for shallow overland flow, chosen per class by Hydraulik (ADR-0007), and CN those of Hydrolog's table; neither is calibrated for Polish catchments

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

`hydraulik.model.landcover.land_class_of` · family `classification` · formula_version 2 · status **unreferenced** · mutation score not measured

$$
\text{class} = M(\text{layer}, \text{value})
$$

Plain text: `class = M(layer, value), M the mapping table mapping.csv`

**Sources**

- Hydraulik's mapping of BDOT10k to the land classes, src/hydraulik/_data/landcover/mapping.csv (ADR-0007), a row per layer, attribute value and class, painted in the order of the file; the project's own choice, provisional until it is set (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/src/hydraulik/_data/landcover/mapping.csv>
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Context: the classification list of GUGiK is the reference; Decision: the rows are painted in order (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, The mapping (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `layer` | $\text{layer}$ | - | choice of OT_PTWP_A, OT_PTLZ_A, OT_PTRK_A, OT_PTTR_A, OT_PTUT_A, OT_PTGN_A, OT_PTSO_A, OT_PTWZ_A, OT_PTZB_A, OT_PTNZ_A, OT_PTKM_A, OT_PTPL_A, OT_SKJZ_L, OT_BUBD_A | – | – | – |
| `value` | $\text{value}$ | - | choice of any, roślinność trawiasta, uprawa na gruntach ornych, none, pozostała zabudowa, jednorodzinna, wielorodzinna, handlowo-usługowa, przemysłowo-składowa, teren przemysłowo-składowy, teren pod urządzeniami technicznymi lub budowlami, grunt naturalny, żwir, tłuczeń, * | – | – | – |

**Constraints**

| Constraint | Class | Condition | Source |
|---|---|---|---|
| `row_in_mapping` | precondition | the mapping has a row of the layer and the value | Hydraulik's mapping of BDOT10k to the land classes, src/hydraulik/_data/landcover/mapping.csv (ADR-0007), a row per layer, attribute value and class, painted in the order of the file; the project's own choice, provisional until it is set (ADR-0021, C4) |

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

- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Options, A: the classes painted on a grid of about 1 m, the accuracy of BDOT10k (1 to 3 m), and averaged over the area of each cell; the project's own choice, provisional until it is set (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
- Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1 (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/LAND_COVER.md>

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `dx_m` | $dx$ | m | real | (0.0, inf), test bound high 10000.0 (ten kilometres, coarser than any grid of a flood model) | unstated | [1.0, 100.0]: Hydraulik's reference corpus of model build (tests/reference/model) and ADR-0007, cells of 5 m and 100 m; ADR-0007, Context: the cells of a model are 5 to 25 m |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `painting_cell` | $c$ | 1.0 | m | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Options, A: the classes painted on a grid of about 1 m, the accuracy of BDOT10k (1 to 3 m), and averaged over the area of each cell; the project's own choice, provisional until it is set (ADR-0021, C4) |
| `max_subdivision` | $k_{max}$ | 10.0 | - | Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: at most ten painting cells to a side of a cell; the project's own choice, provisional until it is set (ADR-0021, C4) |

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
| `default_width` | $w_0$ | 5.0 | m | Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: 5 m where the width is missing; the project's own choice, provisional until it is set (ADR-0021, C4) |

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

- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: Manning n is the area-weighted mean; buildings change n only where they are raised; the project's own choice, provisional until it is set (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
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
- Hydraulik ADR-0007: paint BDOT10k classes on a fine grid and average them into each cell (2026-10-25), Decision: the curve number is the area-weighted mean for the soil group of the cell (TR-55 composite curve number); the project's own choice, provisional until it is set (ADR-0021, C4) (open) <https://github.com/Daldek/Hydraulik/blob/develop/docs/decisions/0007-land-cover-classes.md>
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
| `building_share` | $r_b$ | 0.5 | - | Hydraulik ADR-0008: the land cover enters model build through five options, and roofs are raised only on request, Decision: half or more of its area under roofs; the project's own choice, provisional until it is set (ADR-0021, C4) |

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

**Validation:** none: raising the footprints makes the water run round the buildings, a common choice for regular grids; the share and the height are the project's own (ADR-0008), compared with no observed flood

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
| `unclassified_limit` | $p_u$ | 1.0 | % | Hydraulik, docs/LAND_COVER.md: land cover to Manning n and curve number, Method, 1: 1 % of the domain or more; the project's own choice, provisional until it is set (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the unclassified land gets the values of grass (land_class_values)

**Assumptions**

None stated.

**Validation:** none: a threshold of the project's own for a warning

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
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `exchange_m3s` | $Q$ | m3/s | real_array | (-inf, inf), test bound low -1000.0 and high 1000.0 (a thousand m3/s through one node, beyond any manhole) | unstated | [-0.5, 0.6]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json): the bowl of ADR-0005, one hour, peak_exchange_m3_per_s up to 0.34, peak_return_m3_per_s up to 0.71 m3/s |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `noise_floor` | $q_0$ | 1e-06 | m3/s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until it is set (ADR-0021, C4) |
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

**Validation:** none: the feasibility test saw limit cycles above the limit (README 3.9, 7.1); the limit is the project's own, provisional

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

`hydraulik.coupling.diagnostics.numerical_spike` · family `classification` · formula_version 2 · status **unreferenced** · mutation score not measured

$$
H_T = \max_t \min_{t - T \le s \le t} H(s), \quad \max H - H_T > \Delta H
$$

Plain text: `H_T = max_t min_{t - T <= s <= t} H(s); numerical_spike where max H - H_T > dH`

**Sources**

- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)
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
| `hold` | $T$ | 10.0 | s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: 5 s is too short (a spike lasts 5 to 10 s), 30 s cuts real short peaks by about 20 %, 10 s by 2 to 4 %; provisional until it is set (ADR-0021, C4) |
| `spike_tolerance` | $\Delta H$ | 0.05 | m | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until it is set (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `held_max_head_m` | m | real | (-inf, inf) | 4 ulp of the bound |
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the hold window is closed: [t - T, t], T at least the longest step of the series: one value does not show how long it held
- a record shorter than T holds its minimum, the value held for all of it
- the excess of the raw maximum over the held one must exceed dH, not equal it

**Assumptions**

None stated.

**Validation:** none: README 7.1 of the feasibility test chose the hold against one measured peak (2 to 4 % lower at 10 s); the tolerance is the project's own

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

- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: false spills are 0.01 to 0.10 m3 in 1 to 2 s, the real one of the test 532 m3 in 17 min; the volume threshold is still to be fixed (author-provided)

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
| `spill_floor` | $q_0$ | 1e-09 | m3/s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the diagnostics of a coupled run and their thresholds, provisional until it is set (ADR-0021, C4) |
| `min_spell` | $T$ | 10.0 | s | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the hold time of the head, a spike lasts 5 to 10 s; provisional until it is set (ADR-0021, C4) |
| `min_volume` | $V_0$ | 1.0 | m3 | Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: false spills of 0.01 to 0.10 m3; the volume threshold is provisional, still to be fixed |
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
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the checks of a run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `residual_percent` | $r$ | % | real | (-inf, inf), test bound low -10000.0 and high 10000.0 (a residual a hundred times the water that entered) | unstated | [-20.0, 20.0]: Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Evidence: -0.125 % of a right run, -12.1 % and +19.0 % with the wrong unit of qext |
| `open_boundary` | $\text{open}$ | - | choice of no, yes | – | – | – |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `residual_limit` | $r_{max}$ | 1.0 | % | Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Decision, the worker: a residual above 1 %; provisional until it is set (ADR-0021, C4) |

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

**Validation:** none: a right coupled run closes within 0.3 % (ADR-0005, Evidence); the threshold is the project's own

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
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the checks of a run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)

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
| `rain_tolerance` | $d_{max}$ | 0.01 | - | Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: 1 % of the file's rain, the threshold of the balance; provisional until it is set (ADR-0021, C4) |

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

**Validation:** none: SFINCS applies the rain of its file (cumprcp); a difference points at a wrong file or unit; the threshold is the project's own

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
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the checks of a run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `map_time_s` | $t_{map}$ | s | real | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any run) | unstated | [1800.0, 14400.0]: Hydraulik's model build (hydraulik.model.build), a run of a design rain of 15 to 180 min and the recession of 60 min of --recession-min |
| `end_time_s` | $t_{end}$ | s | real | [0.0, inf), test bound high 31622400.0 (a year of a leap year, longer than any run) | unstated | [1800.0, 14400.0]: Hydraulik's model build (hydraulik.model.build), a run of a design rain of 15 to 180 min and the recession of 60 min of --recession-min |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `time_tolerance` | $o_{max}$ | 1.0 | s | Hydraulik's reader of SFINCS results, hydraulik.engines.sfincs.results (ADR-0004), surface_balance: 1 s; provisional until it is set (ADR-0021, C4) |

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

**Validation:** none: a run that ends between two output times keeps its last map earlier; the threshold is the project's own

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
- Hydraulik's feasibility test of the coupling of SFINCS and SWMM (unpublished notes), README 7.1: the checks of a run and their thresholds, provisional until it is set (ADR-0021, C4) (author-provided)

**Variables**

| Variable | Symbol | Unit | Kind | Physical range | Applicability | Typical range |
|---|---|---|---|---|---|---|
| `continuity_error_percent` | $e$ | % | real | (-inf, inf), test bound low -1000.0 and high 1000.0 (ten times all the water of the run) | unstated | [-3.0, 12.0]: Hydraulik's live corpus of model couple on SFINCS v2.4.1 (tests/reference_live/model/couple.json) and ADR-0005, -0.48 to 11.3 % in the live runs; -2.3 % with SLOT (ADR-0005, Evidence) |

**Constants**

| Constant | Symbol | Value | Unit | Source |
|---|---|---|---|---|
| `continuity_limit` | $e_{max}$ | 5.0 | % | Hydraulik ADR-0005: couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own (2026-10-25), Consequences: above 5 %; provisional until it is set (ADR-0021, C4) |

**Outputs**

| Output | Unit | Kind | Physical range | Boundary tolerance |
|---|---|---|---|---|
| `flag` | - | choice | – | 4 ulp of the bound |

**Conventions (CMP-2.3)**

- the error of the flow routing, the last continuity error of SWMM's report
- the error must exceed e_max, either sign, not equal it

**Assumptions**

None stated.

**Validation:** none: SWMM reports the error of its own routing; the threshold is the project's own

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

## Tier B

| Formula | Function | Definition | Constants | Convention | Source |
|---|---|---|---|---|---|
| `retention_inch_to_mm` | `hydraulik.model.scs.curve_number_from_retention` | the retention in inches of NEH 630-10 eq. 10-12 in mm: 25.4 mm per inch, so its 1000 and 10 become 25400 and 254 for S in mm (eq. 10-13) | mm_per_inch = 127/5 mm/in (Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile)) | inches to millimetres by the units table (CMP-4.3), exact; no literal 25.4 in the code | Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile) |
| `swmm_node_area` | `hydraulik.coupling.coupler.Inlet.area_m2` | the default area of a node: SWMM's MIN_SURFAREA, 12.566 ft2 (a manhole of 4 ft), which is 1.16742 m2 at 0.3048 m per foot; SWMM's manual gives it in SI units as 1.167 m2, the constant default_node_area of exchange_law | min_surfarea_ft2 = 6283/500 ft2 (Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA, p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default); square_metres_per_square_foot = 145161/1562500 m2/ft2 (Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile)) | the default is SWMM's own SI value, 1.167 m2 (0.036 % under the converted 12.566 ft2), so a coupled node and SWMM's own node have one area; Hydraulik converts no square feet | Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA, p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default |
| `inlet_scaled` | `hydraulik.coupling.coupler.Inlet.scaled` | An inlet with both coefficients of the exchange law, C_w and C_o, multiplied by one factor; the area unchanged. | – | One factor for both coefficients; no caller in Hydraulik's code, the tests vary the coefficients with it. | Rubinato, M., Martins, R., Kesserwani, G., Leandro, J., Djordjevic, S. and Shucksmith, J. (2017). Experimental calibration and validation of sewer/surface flow exchange equations in steady and unsteady flow conditions. Journal of Hydrology 552, 421-432, doi:10.1016/j.jhydrol.2017.06.024, the weir coefficient C_w and the orifice coefficient C_o of the exchange equations |
| `rain_table_steps` | `hydraulik.data.tables.rain_table_from_series` | a rain table is the depth that fell in each step of a regular series: time_min is the end of each step, the first value is the step, the k-th is k times the step within a relative and absolute 1e-9; depths are finite and not negative | – | the first step starts at 0, the shape of a Hydrolog hyetograph (HyetographResult); read_rain_table reads a CSV table through it | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `hyetograph_document_steps` | `hydraulik.data.rainfall.read_hyetograph_document` | the times_min and depths_mm of a hydrolog-precip-hyetograph/1 document (or of its hydrolog-result/1 envelope) as a rain table | – | the depths are Hydrolog's, taken as they are, checked by rain_table_steps: Hydrolog's times are the end of each step | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_step_seconds` | `hydraulik.data.tables.RainTable.step_s` | the step in seconds: 60 times the step in minutes, the timestep of the precipitation breakpoints | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | minutes to seconds by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `rain_duration` | `hydraulik.data.tables.RainTable.duration_min` | the length of the rain: the step times the number of steps, in minutes | – | the rain ends with its last step; the recession after it belongs to the model's period | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_total` | `hydraulik.data.tables.RainTable.total_mm` | the total depth: the sum of the depths of the steps, in mm | – | summed by math.fsum, correctly rounded (CMP-3.6) | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_peak_intensity` | `hydraulik.data.tables.RainTable.peak_intensity_mm_per_h` | the intensity of the heaviest step: its depth times 60 over the step in minutes, in mm/h | minutes_per_hour = 60 min/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | the rain of a step is uniform within it (a block); minutes per hour by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `hydrograph_minutes_to_seconds` | `hydraulik.data.tables.read_hydrograph` | the times of a hydrograph table, elapsed minutes, in seconds: 60 times each; the discharges in m3/s as read, not negative, the times strictly increasing | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | elapsed time from the start of the run, the form of Hydrolog's node hydrographs (hydrolog route network); minutes to seconds by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `hydrograph_interpolation` | `hydraulik.data.tables.Hydrograph.at` | the discharge at an instant: linear between the two records around it, the record itself at a recorded instant, 0 before the first and after the last record | – | no flow outside the record: an inflow starts and ends with its table | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `hydrograph_volume` | `hydraulik.data.tables.Hydrograph.volume_m3` | the volume under the records by the trapezoid rule, the sum of (q0 + q1) / 2 (t1 - t0) over consecutive records, in m3 | – | the discharge is linear between the records, as Hydrograph.at takes it; summed by math.fsum, correctly rounded (CMP-3.6) | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `swmm_stride_inflow` | `hydraulik.engines.swmm.run.stride_inflow_m3s` | the lateral inflow of a node during one SWMM stride: the hydrograph at the middle of the stride, held for the whole stride | middle_of_stride = 1/2 1 (The midpoint rule of quadrature, the value at the middle of an interval times its length integrates a linear function exactly) | the midpoint rule, so a stride inside one linear segment of the hydrograph lets in its volume exactly; run_swmm applies it | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `pmaxtp_quantile` | `hydraulik.data.rainfall.pmaxtp_depth` | the depth of a duration and a probability: the quantile ks of PMAXTP, with its upper bound sg and its error rb where the result has them, in mm | – | the probability is of exceedance, in percent; the duration a whole number of minutes that PMAXTP gives; no interpolation between durations or probabilities (a missing pair is pmaxtp_no_data) | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `pmaxtp_curve` | `hydraulik.data.rainfall.pmaxtp_curve` | the depth-duration curve of one probability: the quantile ks of every duration that has it, shortest first, the input of Euler II | – | the durations PMAXTP gives, none added or interpolated; Hydrolog's EulerIIHyetograph refuses a curve that does not reach from the time step to the duration | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `pmaxtp_keys` | `hydraulik.data.rainfall._quantiles` | the nested tables of PMAXTP by duration and probability, from their text keys: a duration is the first number in its key (t15 and 15.0 are 15 min), a probability too (p50 is 50 %, 0.5 is 0.5 %) | – | a whole probability is an integer key, so 50 and 50.0 are one key; a value that is not a number, a key without a number and a duration that is no whole number of minutes are left out | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `precip_breakpoints` | `hydraulik.engines.sfincs.model.precip_breakpoints` | the depth of each step of a rain table as the intensity breakpoints of sfincs.precip: the depth times 3600 over the step in seconds, in mm/h, written at the start of the step and step_hold (at most half the step) before its end; a zero at the end of the rain, and a zero at tstop (or step_hold after the rain when it lasts to tstop) | step_hold = 1 s (Hydraulik's SFINCS writer, a convention of its own (ADR-0021, Inventory, the Tier B row of precipitation), a block written from its start to this time before its end keeps the volume within half of it times the jump of intensity per change of step); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | SFINCS interpolates the records linearly and extends the last segment, so every series ends flat; the volume of a block is kept within step_hold / 2 times the jump of intensity per change of step; seconds per hour by the units table (CMP-4.3) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `precip_series_depth` | `hydraulik.engines.sfincs.model.PrecipSeries.depth_mm` | the depth SFINCS integrates from the breakpoints: the trapezoids (i0 + i1) / 2 (t1 - t0) over 3600, in mm | seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | linear between the breakpoints, as SFINCS reads them; NumPy's pairwise sum (CMP-3.6) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `precip_file_depth` | `hydraulik.engines.sfincs.inp.precip_depth_mm` | the depth a sfincs.precip file gives: the trapezoids of its records, time in s and intensity in mm/h, over 3600, in mm | seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | linear between the records; nothing past the last one, since the writer ends every series flat; summed by math.fsum, correctly rounded (CMP-3.6); seconds per hour by the units table (CMP-4.3) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `run_length` | `hydraulik.engines.sfincs.inp.tstop_s` | the length of a SFINCS run: tstop minus tstart of sfincs.inp, in seconds | – | both are yyyymmdd HHMMSS on one clock, with no time zone, so the difference has no daylight-saving shift | Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst, tref, tstart and tstop as yyyymmdd HHMMSS; the precipitation file in mm/h against seconds from tref |
| `qext_unit` | `hydraulik.engines.sfincs.bmi.SfincsSurface.set_source_m3s` | the water that enters a cell from outside as SFINCS's qext: the discharge in m3/s per cell (qext_unit m3s), or the discharge over the area of the cell, a rate of depth in m/s (qext_unit ms) | – | SFINCS v2.4.1 adds qext times the time step to the level, so its unit is m/s; main since PR 355 takes m3/s per cell; the library cannot tell, so it is measured (qext_unit_probe); a negative value takes water out | Hydraulik ADR-0005: the coupler, docs/decisions/0005-coupler.md, qext has two units |
| `cf_time_units` | `hydraulik.engines.dflowfm.layout.seconds_since` | CF time units <unit> since <date>[ <time>][ <zone>] as the seconds of a unit and the reference instant in UTC seconds since 1970-01-01: a value v is the instant reference + v times the factor | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | seconds, minutes, hours or days; a zone of +hh:mm is subtracted from the reference, none (or Z, UTC, GMT) is UTC; seconds per unit by the units table (CMP-4.3) | CF Conventions 1.11, section 4.4 Time Coordinate, units of the form <unit> since <reference date and time>, the reference in UTC when it names no time zone; the standard (gregorian) calendar |
| `boundary_time_units` | `hydraulik.boundary.netcdf._seconds` | the time of a hydraulik-boundary/1 file as UTC seconds since 1970-01-01: the reference of its CF units plus each value times the seconds of the unit | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | the reference without a time zone or in UTC and the standard, gregorian or proleptic_gregorian calendar, others refused; a masked value is a gap (NaN); seconds per unit by the units table (CMP-4.3) | Hydraulik, the boundary contract hydraulik-boundary/1, docs/BOUNDARY.md, the time coordinate; CF Conventions 1.11, section 4.4 |
| `mdu_times` | `hydraulik.engines.dflowfm.layout.read_layout` | the times of an MDU as UTC seconds: RefDate (yyyymmdd) at midnight of the zone Tzone hours east of UTC; TStart and TStop as seconds from it, their values times the seconds of Tunit (S, M, H or D) | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | Tunit S and Tzone 0 when absent, as D-Flow FM takes them; the result files count seconds from the same RefDate; seconds per unit by the units table (CMP-4.3) | Deltares, D-Flow Flexible Mesh User Manual (DIMRset_2027.01), the MDU file, [time] RefDate, Tzone, Tunit, TStart, TStop; Hydraulik ADR-0016 (RefDate the UTC day of the start, Tzone = 0) |
| `boundary_common_span` | `hydraulik.boundary.forcing.common_span` | The span every time series of a model covers: from the latest first finite value to the earliest last finite value, over every place and quantity the model uses. | – | UTC seconds since 1970-01-01T00:00:00Z; a value is finite or a gap (NaN); a harmonic boundary has no span; series that do not overlap are refused (no_common_period). | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period, shared by D-Flow FM (ADR-0016) |
| `boundary_time_axis` | `hydraulik.boundary.forcing.time_axis` | The instants a quantity of several files is written at: the start, every instant of a file with that quantity strictly inside the period, and the stop, sorted and each once. | – | Linear interpolation onto the axis gives every series as linear interpolation of its own records does, which is how both engines interpolate in time. | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period, shared by D-Flow FM (ADR-0016) |
| `boundary_gaps_bridged` | `hydraulik.boundary.forcing.series_on` | A series of one place on other instants, interpolated linearly in time between its finite values, and the count of its own values missing (NaN) from the first to the last instant asked. | – | A gap inside the period is bridged and counted; a series is never extended beyond its first or last finite value (out_of_range). | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period, shared by D-Flow FM (ADR-0016) |
| `utc_seconds` | `hydraulik.boundary.model.utc_seconds` | An ISO 8601 date or instant as seconds since 1970-01-01T00:00:00Z. | – | UTC: an instant with an offset is moved to UTC, a date alone is that day's midnight UTC, an instant without a time zone is refused; the proleptic Gregorian calendar without leap seconds (Python's datetime). | IEEE Std 1003.1-2017 (POSIX.1-2017), Base Definitions, section 4.16, Seconds Since the Epoch: from 1970-01-01T00:00:00Z, every day 86400 seconds, no leap seconds |
| `utc_text` | `hydraulik.boundary.model.utc_text` | Seconds since 1970-01-01T00:00:00Z as an ISO 8601 instant that ends in Z. | – | UTC; a fraction of a second is written, to the microsecond, only when there is one. | IEEE Std 1003.1-2017 (POSIX.1-2017), Base Definitions, section 4.16, Seconds Since the Epoch: from 1970-01-01T00:00:00Z, every day 86400 seconds, no leap seconds |
| `datum_shift` | `hydraulik.boundary.model.shift_datum` | A water level moved to another datum: shift_m added to every level, or to the mean level Z0 of harmonics, whose amplitudes and phases stay. | – | Another datum only by an explicit shift, recorded in history with its origin; a set without a water level or a shift that is not finite is refused. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Datum: one datum per file, another datum only by an explicit shift recorded in history |
| `boundary_summary` | `hydraulik.boundary.netcdf.describe_boundary` | The summary of a boundary: its first and last instant, the number of instants and the step when every step equals the first; per quantity the minimum, the maximum and the number of missing values; the amplitudes and phases of harmonics. | – | A missing value is a non-finite one, left out of the minimum and the maximum; a step equals the first within numpy.allclose (rtol 1e-05, atol 1e-08); instants in UTC. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, The JSON form |
| `hydrograph_minute_zero` | `hydraulik.boundary.adapters.from_hydrograph` | The instants of a Hydrolog node hydrograph: the UTC start the caller gives plus the elapsed time of each row. | – | Minute 0 of the hydrograph is the start; the rows keep their values, the discharge in m3/s. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Producers |
| `series_daily_middle` | `hydraulik.boundary.adapters._series_times` | The instants of an Obserwator series: each time as UTC seconds; a daily value in the middle of the interval its variable declares, or at daily_hour of its date without one. | daily_hour = 12.0 h (Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the time axis of the boundaries) | The interval is start (the hour its day begins, in zone), length and label (whether the date is the one it begins or ends on; Nogat DAT-3.3), that of the date's period where periods say that its meaning changed; a series mixing dates and instants, or times that do not increase, is refused; a time without a zone is UTC in a CSV and refused in JSON. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Producers |
| `series_flags_to_gaps` | `hydraulik.boundary.adapters._series_values` | The values of an Obserwator series, NaN where the flag says missing or the cell is empty. | – | The flags value, missing and no_phenomenon; a value accumulated over several periods, an unknown flag or a value that disagrees with its flag is refused, never taken. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Producers |
| `oceanolog_datum_shift` | `hydraulik.boundary.adapters.shift_to_datum` | A water level moved to the datum of an Oceanolog sealevel-datum document: its shift_m added to every level (or to Z0). | – | The boundary must lie on the system of the levels that the document names (series_vertical_crs, or series_datum before); the shift is Oceanolog's result, applied as it is (datum_shift). | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Producers |
| `datum_epoch` | `hydraulik.boundary.adapters._epoch` | The epoch of the datum after a shift: the reference years of the document (first_year, or first_year-last_year) for the rule reference_years, the boundary's own epoch for the rule shift. | – | Years as integers in order; any other rule is refused. | Hydraulik, docs/BOUNDARY.md: hydraulik-boundary/1, Producers |
| `sfincs_boundary_times` | `hydraulik.engines.sfincs.boundary.forcing_from_boundaries` | The series of the SFINCS boundary files: each quantity on its time axis over the period, the time in seconds from tref (the start), gaps bridged and their count summed. | – | tref = tstart, the start of the model in UTC; the mean level of a tide goes into bzs, never as the A0 line of bca (SFINCS v2.4.1 never sets the frequency of A0). | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time; option D rejected |
| `sfincs_model_period` | `hydraulik.model.build.model_period` | The period of a model: the start given, else the start of the common span of the time series, else DEFAULT_START; the stop given, else the end of the span, else the end of the rain plus recession_min (60 min by default), minutes converted to seconds by the units table. | – | UTC seconds; a start rounded up and a stop down to whole seconds; the rain starts with the model and the model must outlast it. | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period |
| `sfincs_initial_level` | `hydraulik.model.build._initial_level` | The water level at the start. With a water-level boundary, per cell (sfincs.rst): the first level of the nearest boundary point (of a tide its mean level) in the cells whose bed is below it and that are joined to a water-level cell (msk = 2) through the faces of such cells; the bed in the others, which start dry. Without one, uniform (zsini): the lowest bed of the domain rounded down to a whole metre when it lies below 0 m, else not written. | – | SFINCS starts each cell at the higher of its bed and this level, and takes 0 m when it is not given. | Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst, Initial water level: zsini, inifile and the restart file; the layout of the restart file in source/src/sfincs_initial_conditions.F90, read_binary_restart_file, flavour 3 |
| `cross_section_line` | `hydraulik.model.build._cross_sections` | The line of a cross-section in sfincs.crs: that of --cross-sections-file in the CRS of the model, moved by 0.13 of a cell east and 0.07 north, and by up to two steps of a float32 more where the rounding of SFINCS would put it back on a centre; it must cross 1 to 1000 faces between active cells. | – | SFINCS sums the discharge of the faces whose two cell centres lie on either side of the line, positive to the left of its direction. A centre on the line counts for the faces on both of its sides; the shift keeps the line off the centres and changes no other face of a line drawn by hand but by chance. | Deltares. SFINCS v2.4.1, the source code, source/src/sfincs_crosssections.f90, read_crs_file and get_discharges_through_crosssections; sfincs_quadtree.F90, find_uv_points_intersected_by_polyline |
| `boundary_points_distance` | `hydraulik.model.build._far_points` | The distance of each water-level point from the rectangle of the grid; the warning boundary_points_far when it is longer than the diagonal of that rectangle. | – | A plausibility check: SFINCS takes the level of the two nearest points whatever their distance. The model is built. | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period |
| `sfincs_run_length` | `hydraulik.model.build.Period.tstop_s` | tstop: the stop minus the start [s]. | – | Seconds from tref, which is the start. | Hydraulik, ADR-0014: SFINCS takes its water level and discharges from hydraulik-boundary/1, written by Hydraulik, Decision: Time and Period |
| `model_grid_extent` | `hydraulik.model.build.plan_grid` | The extent the grid covers: the bounds of --geometry or of --bbox in the model CRS, else the union of the bounds of the elevation rasters; the grid of grid_for_extent on it. | – | The CRS of the model is that of the first elevation raster. | Hydraulik, ADR-0004: Write the regular-grid SFINCS model ourselves, without hydromt_sfincs, Decision |
| `model_elevation_merge` | `hydraulik.model.build._elevation` | The elevation of each cell from the first elevation raster that has a finite value there. | – | The first raster given wins where rasters overlap; a cell without a value stays NaN. | Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the grid and its cells |
| `domain_statistics` | `hydraulik.model.build._statistics` | The minimum, the mean and the maximum of a raster over the finite cells of the domain. | – | Gaps left out; the mean by NumPy's pairwise sum (CMP-3.6). | Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the grid and its cells |
| `water_level_cells` | `hydraulik.model.build._water_level_edge` | The cells with msk = 2: the edge cells of the domain (edge_cells) that the lines of --water-level-edge-file touch, without the outlet cells, and of them only those with a regular neighbour (msk = 1) among their four neighbours. | – | A touched cell is every cell the line passes through (all_touched); SFINCS passes the level of a msk = 2 cell on to a regular neighbour only. | Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the grid and its cells |
| `domain_and_outlet_cells` | `hydraulik.model.build.build_inputs` | Part: the domain is the cells whose centre lies in --geometry or --bbox (or every cell with an elevation without them); the outlet cells (msk = 3) are the edge cells of the domain that the lines of --outlet-file touch. | – | Cell centres for a polygon, every touched cell for a line; a domain cell without an elevation is refused (dem_gaps). | Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the grid and its cells |
| `grid_corner` | `hydraulik.terrain.grid.grid_for_extent` | The grid of cells of dx_m over an extent: the lower-left corner floor(min / dx_m) dx_m, and ceil((max - corner) / dx_m) columns and rows. | – | The corner on a multiple of dx_m, so grids of one cell size share their edges; a ratio within 1e-9 of a whole number counts as whole and the counts are rounded to six decimals before the ceiling. | Hydraulik, ADR-0004: Write the regular-grid SFINCS model ourselves, without hydromt_sfincs, Decision |
| `grid_edge_cells` | `hydraulik.terrain.grid.edge_cells` | The active cells of which one of the four neighbours is not active or lies outside the grid. | – | Neighbours by sides (four), not corners. | Deltares. SFINCS documentation, Input: grid and mask (msk), a regular grid of x0, y0, dx, mmax, nmax; cells exchange water across their four sides |
| `grid_cell_of` | `hydraulik.engines.sfincs.model.RegularGrid.cell_of` | The cell (row, column) of a point: floor((y - y0) / dx) and floor((x - x0) / dx), none outside the grid. | – | Row 0 at the south and column 0 at the west edge; a point on a shared edge belongs to the cell to its north or east. | Deltares. SFINCS documentation, Input: grid and mask (msk), a regular grid of x0, y0, dx, mmax, nmax; cells exchange water across their four sides |
| `grid_centre_of` | `hydraulik.engines.sfincs.model.RegularGrid.centre_of` | The centre of a cell: (x0 + (column + 1/2) dx, y0 + (row + 1/2) dx). | – | Row 0 at the south and column 0 at the west edge. | Deltares. SFINCS documentation, Input: grid and mask (msk), a regular grid of x0, y0, dx, mmax, nmax; cells exchange water across their four sides |
| `grid_next_to` | `hydraulik.engines.sfincs.model.next_to` | The cells with at least one of the given cells among their four neighbours. | – | Neighbours by sides, as SFINCS exchanges water between cells that share a side. | Deltares. SFINCS documentation, Input: grid and mask (msk), a regular grid of x0, y0, dx, mmax, nmax; cells exchange water across their four sides |
| `grid_area_scale` | `hydraulik.terrain.projection.area_scale` | The smallest and the largest areal scale of the projection at the corners, the middles of the sides and the centre of the grid; a grid with one more than 1 % from 1 is refused (AREA_LIMIT, the project's own choice). | – | An area on the grid divided by this scale is the true area; the areas of a model and of its results are those of the projection. | PROJ, proj_factors: areal_scale, the ratio of an area on the projection to the area on the ellipsoid (Snyder, J. P. 1987. Map projections: a working manual. USGS Professional Paper 1395, p. 20-24), proj_factors, areal_scale |
| `sfincs_map_read` | `hydraulik.engines.sfincs.results.read_map` | The arrays of a SFINCS map: the masks (msk > 0 active, 2 water level, 3 outflow), the bed, the depth of the last output frame, hmax and vmax as the maxima over the timemax frames, and cumprcp and cuminf of the last one; average_dt from the Average time step line of sfincs.log, else from the map of SFINCS v2.5.0 or later. | – | Fill values and cells outside the domain as NaN (_filled); hmax is NaN where the depth stayed under huthresh; SFINCS resets hmax and vmax every dtmaxout and lets cumprcp and cuminf go on (numpy.fmax over the frames, so a dry frame hides no value); up to v2.4.1 the map's average_dt is the sum of the steps, so the log's mean is taken. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_surface_balance` | `hydraulik.engines.sfincs.results.surface_balance` | Part, the volumes: rain, infiltration and the water stored at the last frame, each the sum over the active cells of its depth times the cell area; residual = rain - infiltration - stored; in percent of the rain; the rain of the precipitation file, mm converted to m by the units table, times the area of the domain. | percent = 100.0 % per 1 (BIPM (2019). The International System of Units (SI), 9th edition, version 4.01, section 5.4.7: the symbol % (percent) is the number 0.01) | Gaps count as no water (numpy.nansum, a pairwise sum, CMP-3.6); the residual by math.fsum; a run without rain books none and its percent is 0. | Hydraulik, the extraction of SFINCS and SWMM (unpublished notes, 2026-10-24), note 3: the water balance of a run |
| `sfincs_depth_statistics` | `hydraulik.engines.sfincs.results.depth_statistics` | The largest maximum depth, the centre of its cell and its highest water level, the largest maximum velocity, the area where the maximum depth reached each threshold (0.1 and 0.3 m by default) and the area of the domain, cells counted times the cell area. | – | A cell under huthresh counts as dry (depth 0); the first cell of the largest depth in row order; a threshold below huthresh is refused. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_max_water_level` | `hydraulik.engines.sfincs.results.MapRun.max_water_level_m` | The highest water level of a cell: its bed zb plus its maximum depth hmax. | – | Metres above the datum of the terrain; no data where the depth stayed under huthresh. SFINCS makes hmax as zsmax - zb, so this is zsmax. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_cell_area` | `hydraulik.engines.sfincs.results.MapRun.cell_area_m2` | The area of a cell, dx squared. | – | Square cells of a regular grid without rotation. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_station_series` | `hydraulik.engines.sfincs.results.read_stations` | The series of each observation point: its level point_zs and its depth max(zs - zb, 0) with the bed point_zb of its cell. | – | Fill values as NaN; a nameless station takes its 1-based number. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_station_maximum` | `hydraulik.engines.sfincs.results.Station.max_depth_m` | The largest depth of a station's series (max_depth_m) and the first time it occurs (time_of_max_s). | – | Gaps left out (numpy.nanmax, numpy.nanargmax); 0 for an empty series. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_cross_section_series` | `hydraulik.engines.sfincs.results.read_cross_sections` | The discharge through each cross-section at every output time, crosssection_discharge. | – | m3/s, positive to the left of the direction the line is drawn in; a nameless one takes its 1-based number. | Deltares. SFINCS documentation, Output: sfincs_map.nc and sfincs_his.nc, zs, h, zb, hmax, vmax, cumprcp, cuminf, timemax, point_zs, point_zb; depths under huthresh are not written |
| `sfincs_stored_volume` | `hydraulik.engines.sfincs.bmi.SfincsSurface.stored_volume_m3` | The water on the surface of a coupled run now: the sum over the cells of max(zs - zb, 0) times the cell area (SfincsSurface.area_m2, one area for every cell of a regular grid). | – | The levels as the BMI gives them, unmasked; NumPy's pairwise sum (CMP-3.6). | Hydraulik, the extraction of SFINCS and SWMM (unpublished notes, 2026-10-24), note 3: the water balance of a run |
| `coupled_balance` | `hydraulik.coupling.balance.coupled_balance` | The residuals of a coupled run: total = rain + inflow + network_inflow - infiltration - surface - network - outfall_net - sink - pending - lost_flooding; surface side = rain + inflow - infiltration - surface - exchanged - sink; network side = exchanged + network_inflow - pending - network - outfall_net - lost_flooding; the total in percent of the water that entered (rain + inflow + network_inflow + outfall_gross_inflow). | percent = 100.0 % per 1 (BIPM (2019). The International System of Units (SI), 9th edition, version 4.01, section 5.4.7: the symbol % (percent) is the number 0.01) | Volumes in m3; each residual by math.fsum of its terms (CMP-3.6); the percent is 0 when no water entered. | Hydraulik, ADR-0009: A hydrograph enters one node of the coupled network, and the balance has a term for it, Decision: the balance, total = rain + inflow + network_inflow - infiltration - surface - network - outfall - sink - pending - lost, in percent of the water that entered |
| `coupler_totals` | `hydraulik.coupling.coupler.CouplerResult.exchanged_m3` | The totals of a coupled run over its nodes: exchanged_m3, pending_m3 and flooded_m3 the sums of the nodes' volumes, network_inflow_m3 the sum of the volumes given by the inflow hydrographs. | – | math.fsum over the nodes (CMP-3.6). | Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books |
| `coupler_intervals` | `hydraulik.coupling.coupler.CouplerResult.overshoot_s` | The number of exchange intervals that ran (intervals) and how far SFINCS went beyond the end of each (overshoot_s = reached - end). | – | Seconds from the start of the run. | Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books |
| `lost_flooding` | `hydraulik.coupling.balance.lost_flooding_m3` | The water SWMM floods out of nodes without a surface cell: its flooding of all nodes minus what returned to the surface, at least 0; under lost_flooding_floor none. | lost_flooding_floor = 1e-09 m3 (Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books) | In the mode swmm_flooding the flooding of the exchange nodes returns to the surface, in the mode coordinator none does. | Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books |
| `coupling_summary` | `hydraulik.coupling.worker.summarise` | The summary of a coupled run: the number of intervals, the last time SFINCS reached, the mean and the largest overshoot, and the volumes of the run (coupler_totals). | – | The mean by NumPy's pairwise sum (CMP-3.6); 0 without an interval. | Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books |
| `coupling_node_summary` | `hydraulik.coupling.worker._node_summary` | Per node its volumes, the peak exchange, the peak return max(largest spill, -smallest exchange, 0), the highest level of its cell and the highest head of the node. | – | Discharges positive from the surface into the network; the diagnostics of the node are those of hydraulik.coupling.diagnostics. | Hydraulik, ADR-0005: Couple SFINCS and SWMM by exchanging volumes through the BMI, in a process of its own, Decision: the volumes the coupler books |
| `qext_unit_probe` | `hydraulik.coupling.probe.unit_of_gain` | The unit of qext in a SFINCS library: a closed level model of 9 cells of 100 m2 gets qext = 0.001 in one cell for 60 s; a gain of 0.001 m3/s times the time is m3s, 100 times as much is ms. | – | Within 10 percent, for the float32 of qext and the time step; any other gain is refused. | Hydraulik ADR-0005: the coupler, docs/decisions/0005-coupler.md, erratum 1 |
| `swmm_continuity_error` | `hydraulik.engines.swmm.report.routing_continuity_error_percent` | The flow routing continuity error of a SWMM run: the Continuity Error (%) of the table Flow Routing Continuity of its report. | – | The report lists runoff and groundwater before it and the quality of the routing after it, each with an error of its own; none when the run did not finish. | Rossman, L. A. (2015). Storm Water Management Model User's Manual Version 5.1, EPA/600/R-14/413b, U.S. EPA, the Status Report: Runoff Quantity Continuity and Flow Routing Continuity, each with its Continuity Error (%) |
| `swmm_rim` | `hydraulik.engines.swmm.run.SwmmStepper.rim_m` | The rim of a node: its invert plus its full depth (SwmmStepper.rim_m, InpJunction.rim_m); the invert of a network-table junction: its rim minus its depth (Junction.invert_m). | – | Elevations in metres on the datum of the network; SWMM floods a node above its rim plus SurDepth. | Rossman, L. A. (2015). Storm Water Management Model User's Manual Version 5.1, EPA/600/R-14/413b, U.S. EPA, [JUNCTIONS]: Elevation (invert), MaxDepth, SurDepth |
| `swmm_outfall_flow` | `hydraulik.engines.swmm.run.SwmmStepper.outfall_flow_m3s` | The flow out of the network through its outfalls: the flows of the links into the outfalls minus those of the links out of them. | – | Positive leaves the network, a backwater is negative; math.fsum of the link flows (CMP-3.6). | Hydraulik, ADR-0002: SWMM network from a table or from the user's own input file, Decision: the network table |
| `swmm_stored_volume` | `hydraulik.engines.swmm.run.SwmmStepper.stored_volume_m3` | The water in the network now: the volumes of all nodes and of all links. | – | math.fsum of the volumes (CMP-3.6), as SWMM reports them. | Hydraulik, ADR-0002: SWMM network from a table or from the user's own input file, Decision: the network table |
| `swmm_node_statistics` | `hydraulik.engines.swmm.run.SwmmStepper._node_stats` | What SWMM reports of a node: its largest depth, its largest head (the invert plus the largest depth), its peak inflow, its peak flooding rate, its flooded volume and the duration of its flooding; a node flooded when its flooded volume is positive (SwmmNodeStats.flooded). | – | SWMM's statistics as they are; the kind of a node outfall, storage, divider or junction. | Hydraulik, ADR-0002: SWMM network from a table or from the user's own input file, Decision: the network table |
| `swmm_conduit_length` | `hydraulik.engines.swmm.network.read_network_table` | The length of a conduit: the column length_m, else the distance between its two nodes, hypot(dx, dy). | – | Coordinates in the CRS of the SFINCS grid, in metres; the outfall takes rim_m - depth_m as its invert. | Hydraulik, ADR-0002: SWMM network from a table or from the user's own input file, Decision: the network table |
| `swmm_run_length` | `hydraulik.operations.swmm._prepare` | Part, the duration of swmm run on a network table: the last time of the inflow hydrograph plus recession_min (DEFAULT_RECESSION_MIN by default), minutes converted to seconds by the units table, rounded up to a whole second, at least 1 s. | – | Seconds from the start of the run; a SWMM input of the user keeps its own duration. | Hydraulik, ADR-0002: SWMM network from a table or from the user's own input file, Decision: the network table |
| `dflowfm_model_period` | `hydraulik.engines.dflowfm.forcing.model_period` | The period of a D-Flow FM model: the start and the stop given, else the common span of the time series it uses (boundary_common_span). | – | UTC seconds; a start or a stop given must lie in the span; a model without time series needs both. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: write_model, RefDate and the times of .bc and meteo.nc |
| `dflowfm_time_unit` | `hydraulik.engines.dflowfm.forcing.bc_time_unit` | The unit of the time of a .bc file and of meteo.nc: seconds since the midnight of RefDate, +00:00. | – | RefDate is the UTC day of the start and Tzone = 0. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: write_model, RefDate and the times of .bc and meteo.nc |
| `dflowfm_line_forcing` | `hydraulik.engines.dflowfm.forcing.line_forcing` | The .bc block of each point of a boundary line: a time series on the line's time axis in seconds from RefDate, gaps bridged and counted; a tide as an astronomic block with the mean level Z0 as A0. | – | Linear interpolation in time (timeinterpolation linear); A0 is the constant term of the astronomic forcing, amplitude Z0 and phase 0. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: write_model, RefDate and the times of .bc and meteo.nc |
| `dflowfm_lateral_forcing` | `hydraulik.engines.dflowfm.forcing.lateral_forcing` | The lateral_discharge of each point source in m3/s on its time axis, in seconds from RefDate, gaps bridged and counted. | – | A 2D lateral of one coordinate, the counterpart of a SFINCS discharge point; linear interpolation in time. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: write_model, RefDate and the times of .bc and meteo.nc |
| `dflowfm_meteo_times` | `hydraulik.engines.dflowfm.forcing.write_meteo` | The times of the wind and pressure fields of meteo.nc, in seconds from RefDate. | – | CF time with the standard calendar; the fields keep their values (m s-1, Pa), written as float32 with the fill value -999. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: write_model, RefDate and the times of .bc and meteo.nc |
| `dflowfm_user_step` | `hydraulik.engines.dflowfm.model._user_step_s` | DtUser: the largest divisor, up to user_step_max, of the greatest common divisor of the map and the history output intervals (whole seconds). | user_step_max = 300.0 s (Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the time axis: DtUser, the largest divisor up to 300 s of both output intervals) | D-Flow FM writes its output at the end of a user step, so every output time is a multiple of DtUser. | Deltares. D-Flow Flexible Mesh User Manual, Delft3D FM Suite 2D3D, the [time] keywords of the MDU: DtUser, MapInterval, HisInterval |
| `dflowfm_initial_level` | `hydraulik.engines.dflowfm.model._initial_level` | WaterLevIni: the level given, else the mean over the places of the water-level lines of their level at the start (the mean level Z0 of a tide), else 0. | – | Each place once, its gaps bridged; the mean of math.fsum over the places (CMP-3.6); 0 is D-Flow FM's default. | Hydraulik, ADR-0018: A D-Flow FM mesh never merges faces, and a model takes an initial level, a discharge across a line and the attribution of its inputs, Decision: DflowfmInputs.initial_water_level_m is [geometry] WaterLevIni |
| `dflowfm_places_on_mesh` | `hydraulik.engines.dflowfm.model._check_places` | A point source or a station must lie in a face of the mesh (mesh_contains); a boundary line must run along the outline, the outline edges within edge_tolerance of a cell of it adding up to along_outline of its length. | edge_tolerance = 0.5 cell (Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Context: the outline edges within half a cell of a line, under the half of its length that write_model asks of a water-level line); along_outline = 0.5 - (Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Context: the outline edges within half a cell of a line, under the half of its length that write_model asks of a water-level line) | D-Flow FM opens a boundary only where a .pli line meets the outline and would otherwise open nothing without an error. | Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Context: the outline edges within half a cell of a line, under the half of its length that write_model asks of a water-level line |
| `dflowfm_polygon` | `hydraulik.engines.dflowfm.model._is_polygon` | Points are a polygon when they are three or more distinct finite vertices whose shoelace area, half the absolute sum of x_i y_(i+1) - y_i x_(i+1), is positive. | – | Closed or not, in either orientation. | Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Context: the outline edges within half a cell of a line, under the half of its length that write_model asks of a water-level line |
| `dflowfm_latitude` | `hydraulik.engines.dflowfm.model._latitude` | AngLat: the latitude (WGS 84) of the centre of the bounding box of the domain, rounded to four decimals. | – | Coriolis at one latitude for the whole model; the transform is pyproj's (delegated). | Deltares. D-Flow Flexible Mesh User Manual, Delft3D FM Suite 2D3D, the [geometry] keyword AngLat, the latitude for Coriolis |
| `dflowfm_refinement_levels` | `hydraulik.engines.dflowfm.domain.RefinementZone.levels` | The refinement levels of a zone: ceil(log2(cell_size_m / size_m)), at least 0, a level being one halving of the base cell. | – | A ratio within 1e-9 of a power of two takes that power, so a zone of exactly a halved size takes no extra level. | Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Decision: a zone of size s halves the base cells ceil(log2(cell_size_m / s)) times |
| `mesh_contains` | `hydraulik.engines.dflowfm.mesh.MeshGeometry.contains` | A point lies on the mesh when it lies within on_edge of an edge of a face, or inside a face by the parity of the crossings of a ray to the east. | on_edge = 0.001 m (Hydraulik, ADR-0021: the formulas of Hydraulik and their reference corpus, Inventory, the Tier B row of the grid and its cells: a point within 1 mm of an edge is in the face) | A point on an edge counts as in the face, as D-Flow FM's point-in-polygon test (pinpok) counts it. | Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Decision and Consequences: the places and the lines checked against the mesh |
| `mesh_outline_along` | `hydraulik.engines.dflowfm.mesh.MeshGeometry.outline_along` | The outline edges (edges of one face) whose middle lies within a tolerance of a polyline, their number and their total length. | – | The distance to the nearest point of any segment of the line; the lengths summed by NumPy's pairwise sum (CMP-3.6). | Hydraulik, ADR-0017: A D-Flow FM mesh covers a domain with holes, is refined in zones by size and keeps the faces whose centre lies in the water, Decision and Consequences: the places and the lines checked against the mesh |
| `dflowfm_map_maxima` | `hydraulik.engines.dflowfm.results.read_results` | Per face the maxima over the frames of the map of the water level (mesh2d_s1), the depth (mesh2d_waterdepth) and the speed (mesh2d_ucmag, else the hypotenuse of mesh2d_ucx and mesh2d_ucy); the times as UTC seconds from the CF unit of the time variable. | – | NaN-aware maxima (numpy.fmax: a gap never hides a value, a face without any value stays NaN); fill values read as NaN; every frame, one at a time. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: read_results, one frame at a time, per face the highest water level, depth and speed |
| `dflowfm_station_maximum` | `hydraulik.engines.dflowfm.results.StationSeries.max_water_level_m` | The highest water level of a station over the finite values of its series. | – | Gaps left out; NaN when the series has no finite value. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: read_results, one frame at a time, per face the highest water level, depth and speed |
| `dflowfm_output_span` | `hydraulik.engines.dflowfm.results.DflowfmResults.start_s` | The first and the last output time of a run (start_s, end_s): the earlier first and the later last time of the map and the history. | – | UTC seconds. | Hydraulik, ADR-0016: D-Flow FM 2D models are written with HYDROLIB-core and MeshKernel from hydraulik-boundary/1, run with three checks and read per face, Decision: read_results, one frame at a time, per face the highest water level, depth and speed |

## Delegated computations (CMP-1.2)

| Computation | Library | Versions | Smoke case | Test |
|---|---|---|---|---|
| sfincs_flow | SFINCS, the engine Hydraulik finds (ADR-0019): 2D flow, the SCS infiltration with sfacinf 0.2, the msk 2 levels, the tide, discharge points, the map and cumprcp/cuminf (engines.sfincs.run.run_sfincs, engines.sfincs.bmi.SfincsBmi) | v2.4.1 of the recipe build-sfincs.sh (commit 850d3535); a newer build whose qext is in m3/s (coupling.probe) | the chain test's catchment in two halves, CN 79 and CN 98, under one rain: the infiltration of each half is the SCS equation of its curve number within 0.1 mm, and the balance closes within 0.1 percent (live) | `tests/integration/test_terrain_to_model.py::test_the_model_runs_on_sfincs_and_every_half_infiltrates_by_the_scs_equation` |
| swmm_routing | SWMM of the pyswmm wheel (swmm-toolkit): dynamic-wave routing, flooding, the continuity error (engines.swmm.run.SwmmStepper, run_swmm) | pyswmm>=2.0 (2.2.0 locked; swmm-toolkit 0.17.0, SWMM 5.2.4) | 0.05 m3/s for 900 s into the chain network: 45 m3 enter within 1 percent, nothing floods, the continuity error from the totals is SWMM's own within 0.01 percent and below 5 percent | `tests/integration/test_swmm_run.py::test_a_steady_inflow_leaves_by_the_outfall_and_the_water_is_accounted_for` |
| dflowfm_flow | D-Flow FM, the engine Hydraulik finds (ADR-0015): 2D flow on the mesh, its boundaries and water balance (engines.dflowfm.run.run_model) | DIMRset_2027.01 (the image hydraulik/dflowfm:dimrset_2027.01); another release is found with a hint | a river's discharge into a closed bay for 6 h: the volume the boundary lets in is the trapezoidal volume of the river within 1 percent (live) | `tests/integration/test_dflowfm_live.py::test_a_river_across_the_south_coast_fills_a_closed_bay_from_its_initial_level` |
| gdal_raster | GDAL through rasterio: resampling, by Hydraulik's choice the average of finer source cells, bilinear otherwise and the nearest cell for codes; rasterising; the bounds of a reprojected raster (terrain.grid) | rasterio>=1.4 (1.5.2 locked, GDAL 3.12.2 of its wheel) | the average resampling of the 2 x 2 block 1, 2, 3, 6 onto one cell is its mean 3, exactly | `tests/unit/test_delegated.py::test_gdal_averages_a_two_by_two_block_into_its_mean` |
| pyproj_transform | pyproj: CRS transforms and checks (engines.sfincs.boundary, model.build, engines.dflowfm.domain, terrain.grid) | pyproj>=3.6 (3.8.0 locked, PROJ 9.8.1 of its wheel) | 19 E 52 N to EPSG:3857 is the closed form of IOGP Guidance Note 7-2, R lambda and R ln tan(pi/4 + phi/2), and to EPSG:2180 the false easting 500000 m, within 1e-6 m | `tests/unit/test_delegated.py::test_pyproj_gives_the_closed_form_of_web_mercator_and_the_false_easting` |
| shapely_geometry | Shapely and GeoPandas: geometry, buffers, intersections, validity, point in polygon (terrain.grid, engines.dflowfm.domain, model.landcover, engines.dflowfm.mesh) | shapely>=2.0 (2.2.0 locked, GEOS 3.14.1), geopandas>=1.0 (1.2.0 locked) | two 2 m squares of EPSG:2180 overlapping by 1 m: areas 4, intersection 1, union 7, exactly | `tests/unit/test_delegated.py::test_shapely_and_geopandas_give_exact_areas_of_squares_in_epsg_2180` |
| meshkernel_mesh | MeshKernel: the base mesh, refinement, bed levels, orthogonality, connected parts; by Hydraulik's rule the faces whose centre lies in the domain stay and those a closed loop encloses come back (engines.dflowfm.mesh.build_mesh) | meshkernel>=8.4.1,<9 (8.4.1 locked, MeshKernel 8.4.1) | the base mesh of a rectangle of 3 x 2 cells has 6 faces, 12 nodes and 17 edges on its corners | `tests/unit/test_delegated.py::test_meshkernel_makes_the_faces_of_a_rectangle_of_three_by_two_cells` |
| hydrolib_model_files | HYDROLIB-core: the D-Flow FM model files (engines.dflowfm.model, engines.dflowfm.forcing) | hydrolib-core>=1.6.1,<2 (1.6.1 locked) | an MDU written with refdate 20261213, tstop 21600 and uniffrictcoef 0.023 reads back with the same values | `tests/unit/test_delegated.py::test_hydrolib_core_reads_back_the_values_of_an_mdu_it_wrote` |
| netcdf_files | netCDF4: the NetCDF files (boundary.netcdf, engines.sfincs.results, engines.dflowfm.results) | netcdf4>=1.7 (1.7.5.1.post1 locked, netCDF-C 4.10.1 of its wheel) | four float64 values, 0.1 and 1e-300 among them, read back bit for bit, and a masked value as the fill | `tests/unit/test_delegated.py::test_netcdf4_reads_back_the_values_and_the_fill_it_wrote` |

## Mutation scores (CMP-7.1)

| Module | Score |
|---|---|
| `hydraulik.coupling.laws` | 100% |
| `hydraulik.coupling.scheme` | 100% |
| `hydraulik.model.scs` | 100% |
