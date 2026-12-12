# SAMAVESH costing and benchmark verification

## Original baseline and workflow

Original revision `590a76bbd6bd726ed7de03780abd89b3ace46905` matches the saved remote-tracking `origin/master` and is the merge base with Sprint 4. The baseline tree contains Flask routes, Jinja templates, static assets and a small TEA library. It has no tracked automated test suite. The original equipment routes accepted typed purchase costs, applied generic installation and plant factors per item, and treated utility use as a financial benefit. Net CAPEX was a placeholder.

The restored application uses the original purchase input for vendor costs and accepts a fully installed cost when that is the source scope. A saved installed cost is used directly. When a purchase cost is used, the original installation-factor field requires a documented factor appropriate to the unit. Chapter 16 Figure 16.13 and Table 16.11 discuss how pressure, fabrication materials and installation scope affect factors. The implemented purchase curves do not estimate site-specific installed cost. Plant cost aggregation follows the order of Chapter 16 Table 16.9 with user-entered additional capital, contingency, and separately identified working capital.

Electricity uses purchased electrical input power, operating hours and tariff. Shaft and hydraulic power use declared efficiencies. Distillation heating and cooling are billed as separate duties. Mass and volume utility tariffs require documented consumption or metered annual cost. Valve pressure-drop cost can be assigned only when it lies outside the supplying pump duty. Purchased utilities, avoided expenditure and export revenue flow to distinct parts of the plant results.

## Chapter 16 coverage

Independent Decimal calculations checked 53 subtype and material cases against purchase and installed costs saved through the original Flask calculation routes. The verification CSV records inputs, source references, normalized units, absolute and relative differences, and status. All differences were below EUR 0.0001 for purchases and EUR 0.0002 for installed values with the supplied verification factor. Regression tests also check boundary acceptance, missing inputs, unit conversion and out-of-range rejection. Coefficients and the independent calculator stay in the local ignored instance folder.

| Original form | Verified method and source | Other cases |
| --- | --- | --- |
| Heat exchanger | Floating head, fixed head, U-tube, kettle vaporizer and double pipe. Eqs. 16.39–16.48 and Table 16.25. | Use vendor cost for unlisted shell and tube materials, lengths, pressures or unsupported exchanger designs. |
| Absorber | Single-diameter tower and tabulated Raschig rings, Pall rings, Intalox saddles or stainless corrugated-sheet structured packing. Eqs. 16.52, 16.57–16.58 and 16.69 and Table 16.27. | Use a vendor or manual cost for other combinations, mixed packing or stepped columns. The shell installation factor excludes installed packing and distribution components. |
| Adsorber | Vertical fixed-bed vessel with initial activated-carbon, silica-gel, molecular-sieve or activated-alumina charge. Eqs. 16.52, 16.54 and 16.56 and Table 16.32. | Use vendor or manual cost for other bed or vessel configurations. The shell installation factor excludes the initial adsorbent charge. Enter media replacement or regeneration costs if applicable. |
| Blower | Turbo centrifugal and straight-lobe rotary. Eqs. 16.31–16.33, with a compression-ratio limit. | Axial, unspecified positive displacement and unsupported materials use vendor or manual cost. |
| Centrifuge | Stainless reciprocating pusher and continuous scroll. Table 16.32. | Use vendor or manual cost for other bowl and drive configurations. |
| Clarifier | Circular steel and circular concrete, using settling area. Table 16.32. | Lamella, rectangular or unsupported materials use vendor or manual cost. |
| Compressor | Centrifugal, reciprocating and screw, with documented material and drive factors. Eqs. 16.35–16.38. | Unlisted materials and configurations use vendor or manual cost. |
| Distillation column | Tower shell, platforms and sieve, valve or bubble-cap trays. Eqs. 16.52, 16.57–16.58 and 16.66–16.68. | Enter a quote for packed or otherwise unsupported columns. Cost separate condensers and reboilers as separate equipment if needed. |
| Dryer | Stainless tray, direct-heat rotary, steam-tube rotary, drum and spray. Table 16.32. | Generic rotary and fluid-bed or flash dryers use vendor or manual cost. |
| Fan | Backward-curved, straight-radial, vane axial and propeller. Eqs. 16.24–16.28 and Table 16.24. | Unspecified fan designs or heads outside tabulated intervals use vendor or manual cost. |
| Filter | Plate-and-frame, pressure leaf, rotary-drum vacuum and rotary pan. Table 16.32. | Vendor or manual cost for unsupported filter constructions and materials. |
| Knockout drum | Empty horizontal or vertical vessel shell and access. Eqs. 16.52–16.56 and Table 16.26. | Additional separation internals require a cost supplied by the user. |
| Mill | Ball, hammer and jet mill. Table 16.32. | Other mill and lining configurations use vendor or manual cost. |
| Pump | Single-stage 3,600 rpm VSC centrifugal or external gear pump with electric motor, and two vacuum options. Eqs. 16.13–16.15 and 16.19–16.22, Tables 16.20–16.22 and 16.30–16.32. | Other centrifugal configurations, plunger, diaphragm and unsupported operating ranges use vendor or manual cost. |
| Reactor | Steel or stainless autoclave with agitator and jacket. Table 16.32. | Generic reactor packages, including the paper's catalyst beds, use vendor or manual cost. |
| Thickener | Carbon steel and concrete, from circular tank settling area. Table 16.32. | Use vendor or manual cost when circular area or construction basis is inapplicable. |
| Valve | No applicable standalone process valve purchase method was found. | Use a vendor or manual cost. Valve trays are column internals. |
| Vessel | Empty horizontal and vertical shells and platforms. Eqs. 16.52–16.56 and Table 16.26. | Spherical and special vessels use vendor or manual cost. |

## Published-cost reproduction

Lundberg et al., ACS Sustainable Chemistry & Engineering 6 (2018) 15316–15324, DOI [10.1021/acssuschemeng.8b03774](https://doi.org/10.1021/acssuschemeng.8b03774). The comparison targets were checked against the supplied paper's abstract and Tables 1–3. The process flow follows Fig. 2. Supporting Information Tables S1–S4 supply streams, economic assumptions, grouped base equipment costs and some vacuum specifications. The dataset records source locations and preserves published grouped costs as grouped equipment records.

| Feed (t/y) | Installed cost input (2017 USD M) | Calculated TCI (2017 USD M) | Calculated OPEX (2017 USD M/y) | App MSP (USD/kg) | Paper MSP (USD/kg) | Difference |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10,000 | 25.0 | 53.7 | 19.1 | 2.9747 | 3.521 | −15.52% |
| 30,000 | 49.8 | 91.8 | 52.0 | 2.3573 | 2.798 | −15.75% |
| 60,000 | 80.1 | 140.9 | 100.8 | 2.1682 | 2.557 | −15.20% |

Installed cost and additional capital are publication inputs. Additional capital is the published TCI less the working-capital allowance and installed cost. Component operating costs use Table 3, and feedstock masses for the purchased hydrogen and peroxide solution are inferred from rounded spending and Table 1 prices. Table 3 gives combined utility expenses and fixed OPEX, so this comparison cannot separate labour from maintenance or infer steam consumption at each pressure. SI Table S2 supplies 30 operating years, 15% MARR, 35% tax, one construction year, three months of startup with full costs and zero revenue, 5% of TCI for working capital, and 150% declining-balance depreciation over five years. The run assumes the fixed portion of capital is depreciable and uses the half-year convention, no loss credits and terminal working-capital recovery. An independent Decimal DCF calculates residual NPV below USD 0.01 at each application MSP.

Stream 19 contains 9.945 kmol/h of MCL. At 128.171 kg/kmol and 8,000 h/y, this is 10.1973 million kg/y. The two larger cases scale that product amount proportionally because they lack a separate stream table. This preserves the molar-to-mass conversion. Normalizing strictly to 10,000 t/y cresol and the Table S1 molar yield gives about 10.1613 million kg/y instead. The paper's Figure 3 cresol contribution of USD 1.166/kg implies roughly 8.576 million kg/y from USD 10 million of feed spending. The gap remains unresolved without the authors' underlying cash flows and saleable mass calculation.

All 15 grouped base-case records from Table S3 were entered through the original equipment forms. They sum to USD 23.916544 million installed, USD 1.083456 million below the published total. With the same additional capital before working capital, the run gives TCI USD 52.55952 million and MSP USD 2.9531/kg. The four rounded Table 2 block columns sum to USD 26.4 million at the base scale. The larger cases report aggregate costs without itemized equipment sizes or prices.

## Independent Chapter 16 comparison

The C-3 vacuum ejector was checked through the original pump form with 480 lb/h and 150 torr. At the SI's stated 562.1 index the application gives USD 3,058.52 purchase and USD 6,728.74 installed with the publication's 2.2 factor. The [published 2017 annual CEPCI](https://www.chemengonline.com/cepci-updates-january-2018-prelim-and-december-2017-final/?printmode=1) is 567.5. The benchmark preserves 562.1 for the direct SI comparison. The C-5 liquid-ring case at 1,250 ACFM is rejected because the Chapter 16 range ends at 350 ACFM. SI p. S9 also contains an apparent decimal-place error in the printed steam price. Its hourly cost is consistent with approximately USD 0.00814/lb, close to the Table 1 conversion, and inconsistent with USD 0.0814/lb.

A complete independent installed schedule, TCI, annual OPEX, and MSP are unavailable. Several base units lack correlation inputs and the larger equipment schedules are unavailable. Aspen and Chapter 16 also use different equipment scope and methods. Numerical verification and conceptual literature reproduction do not establish operating-plant performance.
