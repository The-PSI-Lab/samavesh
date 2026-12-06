# Methyl-caprolactone benchmark reconciliation

2017 USD. Capacity is annual para-cresol feed. Track A takes published installed cost as input. Track B sums the equipment groups in SI Table S3.

|Track|Feed t/y|Installed USD M|TCI USD M|OPEX USD M/y|Calculated MSP USD/kg|Published MSP|Difference USD/kg|Difference %|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|A|10,000|25.000|53.700|19.100|2.9747|3.521|-0.5463|-15.52|
|B|10,000|23.917|52.617|19.100|2.9544|3.521|-0.5666|-16.09|
|A|30,000|49.800|91.800|52.000|2.3573|2.798|-0.4407|-15.75|
|A|60,000|80.100|140.900|100.800|2.1682|2.557|-0.3888|-15.20|

## Discrepancies

1. The four rounded base-case installed blocks in Table 2 sum to USD 26.4 million. The published total is USD 25.0 million. The USD 1.4 million gap exceeds rounding of four values to the nearest USD 0.1 million.
2. The 15 Table S3 grouped costs sum to USD 23.916544 million installed. No balancing item was invented. Comparable item schedules for the larger scales are unavailable.
3. Table S1 stream 19 at 9.945 kmol/h, 128.17 kg/kmol and 8,000 h/y yields 10.197 million kg/y. Figure 3 allocates USD 1.166/kg to cresol. Dividing USD 10 million feed expense by that contribution gives 8.576 million kg/y as a diagnostic denominator. The authors' underlying workbook is needed to determine their allocation and saleable mass basis.
4. An independent cash-flow calculation returned NPV within USD 0.01 of zero at every calculated MSP. It shares the implementation assumptions of full fixed-capital depreciation, half-year convention, year-end cash flows and zero residual. This checks the solver only.
5. Track C produced USD 3,058.52 for the base-case ejector. The other vacuum unit requires 1,250 ft3/min, outside the 50–350 ft3/min Chapter 16 range. No whole-plant independent cost is available. Larger-scale vacuum drivers were not reported.

Source: Lundberg et al., DOI 10.1021/acssuschemeng.8b03774, Tables 1–3, Figure 3, Supporting Information S1–S4; Seider et al., fourth edition, Table 16.32, p. 485.
