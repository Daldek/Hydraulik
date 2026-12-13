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

`hydraulik.coupling.laws.relax` · family `scheme` · formula_version 1 · status **oracle only** · mutation score 100%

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

`hydraulik.coupling.scheme.interval_volumes` · family `scheme` · formula_version 1 · status **oracle only** · mutation score 100%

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

## Tier B

| Formula | Function | Definition | Constants | Convention | Source |
|---|---|---|---|---|---|
| `retention_inch_to_mm` | `hydraulik.model.scs.curve_number_from_retention` | the retention in inches of NEH 630-10 eq. 10-12 in mm: 25.4 mm per inch, so its 1000 and 10 become 25400 and 254 for S in mm (eq. 10-13) | mm_per_inch = 127/5 mm/in (Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile)) | inches to millimetres by the units table (CMP-4.3), exact; no literal 25.4 in the code | Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile) |
| `swmm_node_area` | `hydraulik.coupling.coupler.Inlet.area_m2` | the default area of a node: SWMM's MIN_SURFAREA, 12.566 ft2 (a manhole of 4 ft), which is 1.16742 m2 at 0.3048 m per foot; SWMM's manual gives it in SI units as 1.167 m2, the constant default_node_area of exchange_law | min_surfarea_ft2 = 6283/500 ft2 (Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA, p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default); square_metres_per_square_foot = 145161/1562500 m2/ft2 (Thompson, A. and Taylor, B. N. (2008), Guide for the Use of the International System of Units (SI), NIST Special Publication 811, Appendix B.8, factors in bold are exact (international foot, inch, mile)) | the default is SWMM's own SI value, 1.167 m2 (0.036 % under the converted 12.566 ft2), so a coupled node and SWMM's own node have one area; Hydraulik converts no square feet | Rossman, L. A. and Simon, M. A. (2022). Storm Water Management Model User's Manual Version 5.2, EPA/600/R-22/030, U.S. EPA, p. 151 and p. 334: MIN_SURFAREA, 12.566 ft2 (1.167 m2) by default |
| `rain_table_steps` | `hydraulik.data.tables.rain_table_from_series` | a rain table is the depth that fell in each step of a regular series: time_min is the end of each step, the first value is the step, the k-th is k times the step within a relative and absolute 1e-9; depths are finite and not negative | – | the first step starts at 0, the shape of a Hydrolog hyetograph (HyetographResult); read_rain_table reads a CSV table through it | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `hyetograph_document_steps` | `hydraulik.data.rainfall.read_hyetograph_document` | the times_min and depths_mm of a hydrolog-precip-hyetograph/1 document (or of its hydrolog-result/1 envelope) as a rain table | – | the depths are Hydrolog's, taken as they are, checked by rain_table_steps: Hydrolog's times are the end of each step | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_step_seconds` | `hydraulik.data.tables.RainTable.step_s` | the step in seconds: 60 times the step in minutes, the timestep of the precipitation breakpoints | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | minutes to seconds by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `rain_duration` | `hydraulik.data.tables.RainTable.duration_min` | the length of the rain: the step times the number of steps, in minutes | – | the rain ends with its last step; the recession after it belongs to the model's period | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_total` | `hydraulik.data.tables.RainTable.total_mm` | the total depth: the sum of the depths of the steps, in mm | – | summed by math.fsum, correctly rounded (CMP-3.6) | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `rain_peak_intensity` | `hydraulik.data.tables.RainTable.peak_intensity_mm_h` | the intensity of the heaviest step: its depth times 60 over the step in minutes, in mm/h | minutes_per_hour = 60 min/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | the rain of a step is uniform within it (a block); minutes per hour by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `hydrograph_minutes_to_seconds` | `hydraulik.data.tables.read_hydrograph` | the times of a hydrograph table, elapsed minutes, in seconds: 60 times each; the discharges in m3/s as read, not negative, the times strictly increasing | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | elapsed time from the start of the run, the form of Hydrolog's node hydrographs (hydrolog route network); minutes to seconds by the units table (CMP-4.3) | BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI |
| `hydrograph_interpolation` | `hydraulik.data.tables.Hydrograph.at` | the discharge at an instant: linear between the two records around it, the record itself at a recorded instant, 0 before the first and after the last record | – | no flow outside the record: an inflow starts and ends with its table | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `hydrograph_volume` | `hydraulik.data.tables.Hydrograph.volume_m3` | the volume under the records by the trapezoid rule, the sum of (q0 + q1) / 2 (t1 - t0) over consecutive records, in m3 | – | the discharge is linear between the records, as Hydrograph.at takes it; summed by math.fsum, correctly rounded (CMP-3.6) | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `swmm_stride_inflow` | `hydraulik.engines.swmm.run.stride_inflow_m3s` | the lateral inflow of a node during one SWMM stride: the hydrograph at the middle of the stride, held for the whole stride | middle_of_stride = 1/2 1 (The midpoint rule of quadrature, the value at the middle of an interval times its length integrates a linear function exactly) | the midpoint rule, so a stride inside one linear segment of the hydrograph lets in its volume exactly; run_swmm applies it | Hydraulik ADR-0021: formulas and their reference corpus, docs/decisions/0021-formulas-and-reference-corpus.md, Inventory, the Tier B rows of units, precipitation, hydrographs and PMAXTP |
| `pmaxtp_quantile` | `hydraulik.data.rainfall.pmaxtp_depth` | the depth of a duration and a probability: the quantile ks of PMAXTP, with its upper bound sg and its error rb where the result has them, in mm | – | the probability is of exceedance, in percent; the duration a whole number of minutes that PMAXTP gives; no interpolation between durations or probabilities (a missing pair is pmaxtp_no_data) | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `pmaxtp_curve` | `hydraulik.data.rainfall.pmaxtp_curve` | the depth-duration curve of one probability: the quantile ks of every duration that has it, shortest first, the input of Euler II | – | the durations PMAXTP gives, none added or interpolated; Hydrolog's EulerIIHyetograph refuses a curve that does not reach from the time step to the duration | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `pmaxtp_keys` | `hydraulik.data.rainfall._quantiles` | the nested tables of PMAXTP by duration and probability, from their text keys: a duration is the digits of its key (t15 is 15 min), a probability the first number in its key (p50 is 50 %, 0.5 is 0.5 %) | – | a whole probability is an integer key, so 50 and 50.0 are one key; a value that is not a number, or a key without digits, is left out | IMGW-PIB, PMAXTP: maximum precipitation of a given duration and probability of exceedance, as obserwator pmaxtp fetch returns it, the quantiles ks, the upper bound sg and the error rb, by duration in minutes and probability of exceedance in percent |
| `precip_breakpoints` | `hydraulik.engines.sfincs.model.precip_breakpoints` | the depth of each step of a rain table as the intensity breakpoints of sfincs.precip: the depth times 3600 over the step in seconds, in mm/h, written at the start of the step and step_hold (at most half the step) before its end; a zero at the end of the rain, and a zero at tstop (or step_hold after the rain when it lasts to tstop) | step_hold = 1 s (Hydraulik's SFINCS writer, a convention of its own (ADR-0021, Inventory, the Tier B row of precipitation), a block written from its start to this time before its end keeps the volume within half of it times the jump of intensity per change of step); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | SFINCS interpolates the records linearly and extends the last segment, so every series ends flat; the volume of a block is kept within step_hold / 2 times the jump of intensity per change of step; seconds per hour by the units table (CMP-4.3) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, docs/plans/2026-10-24-sfincs-swmm-extraction.md, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `precip_series_depth` | `hydraulik.engines.sfincs.model.PrecipSeries.depth_mm` | the depth SFINCS integrates from the breakpoints: the trapezoids (i0 + i1) / 2 (t1 - t0) over 3600, in mm | seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | linear between the breakpoints, as SFINCS reads them; NumPy's pairwise sum (CMP-3.6) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, docs/plans/2026-10-24-sfincs-swmm-extraction.md, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `precip_file_depth` | `hydraulik.engines.sfincs.inp.precip_depth_mm` | the depth a sfincs.precip file gives: the trapezoids of its records, time in s and intensity in mm/h, over 3600, in mm | seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | linear between the records; nothing past the last one, since the writer ends every series flat; summed by math.fsum, correctly rounded (CMP-3.6); seconds per hour by the units table (CMP-4.3) | Hydraulik, the extraction of SFINCS and SWMM (plan 2026-10-24), checked on SFINCS v2.4.1, docs/plans/2026-10-24-sfincs-swmm-extraction.md, section 4, precipfile: time [s] and intensity [mm/h], linearly interpolated, the last segment extended linearly past the last record |
| `run_length` | `hydraulik.engines.sfincs.inp.tstop_s` | the length of a SFINCS run: tstop minus tstart of sfincs.inp, in seconds | – | both are yyyymmdd HHMMSS on one clock, with no time zone, so the difference has no daylight-saving shift | Deltares, SFINCS documentation at the tag v2.4.1, docs/input.rst, tref, tstart and tstop as yyyymmdd HHMMSS; the precipitation file in mm/h against seconds from tref |
| `qext_unit` | `hydraulik.engines.sfincs.bmi.SfincsSurface.set_source_m3s` | the water that enters a cell from outside as SFINCS's qext: the discharge in m3/s per cell (qext_unit m3s), or the discharge over the area of the cell, a rate of depth in m/s (qext_unit ms) | – | SFINCS v2.4.1 adds qext times the time step to the level, so its unit is m/s; main since PR 355 takes m3/s per cell; the library cannot tell, so the setting sfincs.qext_unit says which; a negative value takes water out | Hydraulik ADR-0005: the coupler, docs/decisions/0005-coupler.md, qext has two units; docs/plans/2026-10-24-sfincs-swmm-extraction.md, section 4 |
| `cf_time_units` | `hydraulik.engines.dflowfm.layout.seconds_since` | CF time units <unit> since <date>[ <time>][ <zone>] as the seconds of a unit and the reference instant in UTC seconds since 1970-01-01: a value v is the instant reference + v times the factor | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | seconds, minutes, hours or days; a zone of +hh:mm is subtracted from the reference, none (or Z, UTC, GMT) is UTC; seconds per unit by the units table (CMP-4.3) | CF Conventions 1.11, section 4.4 Time Coordinate, units of the form <unit> since <reference date and time>, the reference in UTC when it names no time zone; the standard (gregorian) calendar |
| `boundary_time_units` | `hydraulik.boundary.netcdf._seconds` | the time of a hydraulik-boundary/1 file as UTC seconds since 1970-01-01: the reference of its CF units plus each value times the seconds of the unit | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | the reference without a time zone or in UTC and the standard, gregorian or proleptic_gregorian calendar, others refused; a masked value is a gap (NaN); seconds per unit by the units table (CMP-4.3) | Hydraulik, the boundary contract hydraulik-boundary/1, docs/BOUNDARY.md, the time coordinate; CF Conventions 1.11, section 4.4 |
| `mdu_times` | `hydraulik.engines.dflowfm.layout.read_layout` | the times of an MDU as UTC seconds: RefDate (yyyymmdd) at midnight of the zone Tzone hours east of UTC; TStart and TStop as seconds from it, their values times the seconds of Tunit (S, M, H or D) | seconds_per_minute = 60 s/min (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_hour = 3600 s/h (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI); seconds_per_day = 86400 s/d (BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI) | Tunit S and Tzone 0 when absent, as D-Flow FM takes them; the result files count seconds from the same RefDate; seconds per unit by the units table (CMP-4.3) | Deltares, D-Flow Flexible Mesh User Manual (DIMRset_2027.01), the MDU file, [time] RefDate, Tzone, Tunit, TStart, TStop; Hydraulik ADR-0016 (RefDate the UTC day of the start, Tzone = 0) |

## Delegated computations (CMP-1.2)

| Computation | Library | Versions | Smoke case | Test |
|---|---|---|---|---|
| sfincs_flow | SFINCS, the engine Hydraulik finds (ADR-0019): 2D flow, the SCS infiltration with sfacinf 0.2, the msk 2 levels, the tide, discharge points, the map and cumprcp/cuminf (engines.sfincs.run.run_sfincs, engines.sfincs.bmi.SfincsBmi) | v2.4.1 of the recipe build-sfincs.sh (commit 850d3535); a newer build with sfincs.qext_unit m3s | the chain test's catchment in two halves, CN 79 and CN 98, under one rain: the infiltration of each half is the SCS equation of its curve number within 0.1 mm, and the balance closes within 0.1 percent (live) | `tests/integration/test_terrain_to_model.py::test_the_model_runs_on_sfincs_and_every_half_infiltrates_by_the_scs_equation` |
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
