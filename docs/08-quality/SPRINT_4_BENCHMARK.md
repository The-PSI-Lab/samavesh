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


## Production basis and capital bridge

Figure 2 labels the C-5 product as stream 19. The purification paragraph on p. 15318 calls the distillate stream 16. Figure 2 and SI Table S1 agree that stream 16 feeds C-5. Stream 19 contains 9.945 kmol/h MCL and 0.010 kmol/h other species, yielding 99.90 mol% MCL. Its MCL component already accounts for recovery and purity. Stream 18 leaves in the bottoms. Streams 8, 22 and 23 are internal recycle and receive no sales credit.

The molar masses from C7H8O and C7H12O2 are 108.140 and 128.171 kg/kmol. Stream 1 supplies 11.600 kmol/h cresol. The saleable molar yield is 9.945/11.600 = 85.733%. At 8,000 hours the product component is 10.1973 million kg/y. Exactly 10,000 t/y of feed at that yield gives 10.1613 million kg/y. Oxygen and hydrogen incorporated into MCL account for the molar-mass ratio. The product mass can therefore exceed the fresh cresol mass.

Multiplying 10 million kg feed by the molar yield alone yields 8.5733 million kg. Figure 3 independently implies 8.5763 million kg from USD 10 million / USD 1.166 per kg. Their agreement supports a denominator hypothesis. Only the authors' economic model can establish whether they applied a molar yield on a mass basis, used a different saleable quantity, or allocated costs differently.

|Feed t/y|Stream-based MSP|Exactly nominal feed MSP|Molar-as-mass diagnostic MSP|Paper MSP|
|---:|---:|---:|---:|---:|
|10000|2.9747|2.9852|3.5382|3.521|
|30000|2.3573|2.3656|2.8038|2.798|
|60000|2.1682|2.1759|2.5789|2.557|

All prices are USD/kg. SI S2 specifies 12 months construction, three months startup with full OPEX and zero sales, 35% tax, 15% return, five-year 150% declining balance and working capital of 5% TCI. Year-zero investment, half-year depreciation, no tax benefit on losses, full fixed-capital depreciation, terminal working capital recovery and year-end discounting are implementation conventions. Raw unrounded Aspen cash flows and depreciation basis remain unavailable.

S3 already includes the vacuum package (USD 236,044 installed). Adding it again would double count. The 15 groups sum to USD 23,916,544, leaving USD 1,083,456 against Table 2. Base block sums in S3 are USD 729,600, 13,039,600, 2,333,000 and 7,814,344 respectively. The largest difference against the published block rows is hydrogenation. Catalyst inventory and offsites require separate evidence before allocation. Table 2 block rows themselves sum to USD 26.4 million. Rounding alone cannot close either gap. Preserve the reported vacuum package for historical costing. The independent liquid-ring fit remains out of domain.

SI p. S9 has a decimal error in the printed 100-psi steam tariff. Main Table 1 gives USD 0.0179/kg, or USD 0.008119/lb. The stated USD 39.072/h at 4,800 lb/h implies USD 0.00814/lb, consistent with rounding of Table 1. The printed USD 0.0814/lb would yield USD 390.72/h. The aggregate benchmark retains the published Table 3 steam expense. This discrepancy cannot justify repricing the full plant or changing saleable production.
