# Integrated 100 KLPD ethanol plant development specification

PROD-006 · Proposed process and costing integration · 2026-12-02

Sprint 3 implemented the optional plant product ledger and product-specific and total sensitivities. The [implementation handover](../11-management/SPRINT_3_HANDOVER.md) records the verified legacy reconciliation. The linked physical process, schedules and material/energy contracts below remain the next integration step.

## Existing workbook baseline

Both synthetic projects use 100,000 L/day, 330 days/year, 7,920 nameplate operating hours and 90% utilization, yielding 29.7 million L/year in finance. The workbook defines 250 t/day maize at 15% moisture, 153 t/day dry starch, 78.9 t/day neat-ethanol mass equivalent, 82 t/day as-sold DDGS at assumed 10% moisture, about 75.47 t/day CO₂ and 400 t/day fresh process water. Its 413.63 t/day residual groups water, evaporation, effluent and solids into one outlet. This closes total mass arithmetically without supporting unit sizing or an environmental discharge claim. Electricity, steam, burner fuel and cooling-water service are workbook assumptions. Preserve the India and USA cases, their different currency years and all historical financial results as regression fixtures. [Dataset validation runbook](../08-quality/DATASET_VALIDATION.md)

## Process revision and equipment interconnections

| Node | Streams and required behavior |
| --- | --- |
| Grain receipt, cleaning and milling | Track incoming wet grain, starch on dry basis, grain moisture, loss/rejects, grind target, unit availability and standby equipment. Link solids feed and imported enzyme/water to the slurry node. |
| Liquefaction and saccharification | Version starch hydrolysis/conversion, water addition and recycled backset as explicit streams. Balance starch, soluble sugar, water and dry matter. Assign cooking/heating duty, condensate boundary, solids fraction and measured throughput. |
| Fermentation | Track sugar conversion, broth/yeast handling, ethanol, CO₂, biomass and side products. Calculate cooling from evaluated reaction and enthalpy balances. Keep vent/recovery a distinct stream with optional documented handling cost. Use qualified kinetics or observed yields for each feed and operating window. |
| Distillation, rectification and dehydration | Track beer, product cuts and purity, reflux, recycle and whole stillage. Require appropriate vapor/liquid property basis, independently validated duties, temperature/pressure approach limits and molecular-sieve or approved alternative process. Record ethanol loss, optional denaturant as a separate material and storage transfer. |
| Stillage and DDGS | Close water/solids around whole-stillage separation into wet cake and thin stillage. Split thin stillage among backset, purge and evaporation. Combine approved solubles allocation with cake and explicitly account for dryer evaporation, downstream moisture and product storage/sale. |
| Water, energy and wastes | Supply steam/condensate, fuel, electricity, cooling-water circulation and makeup, blowdown, cleaning and process water with distinct metering boundaries. Quantify treatment feeds, dissolved/solid waste, atmospheric releases and treated outlets. Require site-specific approved characterization and disposal/reuse route before computing conditions or costs. |

This boundary is consistent with published dry-grind process descriptions and identifies plant-specific assumptions separately. [NREL corn dry mill flowsheet](https://www.nrel.gov/docs/fy08osti/42467.pdf#page=39) · [USDA ARS co-product recovery study](https://www.ars.usda.gov/research/publications/publication/?seqNo115=235230)

Use immutable process revisions with tagged units, ports and streams. Store component flow, total flow, phase, temperature, pressure, enthalpy, basis/type/source and operating condition. Reject missing ports, mismatched stream direction and incompatible compositions. Balance by component before comparing total mass. Set acceptance tolerances separately for component/range/evidence and energy. Store batch/duty-cycle profiles alongside annual aggregation. Solve designated recycle tear streams to reviewer-approved convergence limits, preserve tear residual and iteration status, and report nonconvergence without passing incomplete balances downstream. Require a purge or other sink for accumulating impurities. Freshwater, once-through discharge and cooling circulation never share the same consumption total.

## Utility, CAPEX and OPEX

- Aggregate heat and electricity by service, time profile and unique meter, normalized through explicit steam state, electrical boundary and fuel/heating-value basis. Convert purchased steam from duty by supply–return enthalpy and track any flash/recovery disjointly. Specify operating load and installed capacity independently. Account for internally recovered heat once by reducing purchased load. For the workbook's purchased-steam case, no separate fuel charge for steam belongs in OPEX. Dryer fuel is separate.
- Feed the installed list from connected, reviewed equipment sizing or external design to the cost ledger. Link each tagged package to its scope, quantity, redundancy and cost method. Prevent overlaps between delivered, installed and factored components. Aggregate ISBL and OSBL, direct/indirect, contingency, startup and working capital using the approved plant basis. Preserve distinct ownership of boiler, offsites and wastewater systems.
- Derive raw material consumption from scheduled net boundary imports, including grain, enzymes, yeast, nutrients and treatment chemicals. Separate fixed labor and maintenance from throughput-dependent charges and periodic replacements. Reconcile no-purchase and outage states. Make water/waste fees traceable and preserve original quantity, price, currency/date and source on each line.
- Validated physical and cost changes create new revisions. The exported report carries each equipment/stream/cost identifier and the version of the basis and property/solver method. Aggregate once per physical cost source. [Plant costing requirements](PLANT_ESTIMATION_REQUIREMENTS.md)

## Product revenue and regression contract

The current input is an equivalent ethanol selling price. At a fixed product ratio and shared schedule with ethanol volume above zero, it equals ethanol unit price plus DDGS revenue divided by ethanol volume. The India input is ₹86.62 per equivalent L and the USA input is about $0.474167 per equivalent L. This reproduces the combined scenario at that basis. It cannot represent changes in product mix, different seasonal or quality schedules, DDGS moisture-adjusted sales, zero-ethanol operation, independent sensitivities, separate duties/FX, or an ethanol-only selling-price threshold.

Proposed product ledger fields are product/grade, saleable quantity, price units and basis, deductions, operating schedule, yield and expected availability, linked production stream, source, currency/date and case. Calculate revenue separately by product and period from saleable quantity × price, then aggregate. Keep coproduct sales separate from disposal costs or avoided purchases. Report ethanol and DDGS sensitivities independently. An ethanol-only minimum selling price holds named coproduct price and volume assumptions constant. Keep the legacy blended-price mode and original persisted finance revisions when the new path is separately approved.

Acceptance cases include these requirements.

1. Reconcile the legacy unchanged NPV, IRR, payback, plant totals, revision logic and downloaded HTML for both countries. With the same fixed ratio and period, explicit product lines reconcile to the blended revenue. Changing only DDGS unit price changes revenue by sold DDGS × price difference.
2. Independently close each material and energy node for a source-backed case and the overall process by component on a named basis. Reject nonconverging recycle, unsupported phase data, negative/overdrawn flow and duplicates. Verify purge, condensate return, solvent/moisture bases, inventory and catalog links.
3. Check that increased dryer evaporation changes fuel and water measured balances once, and that recovered heat reduces purchased utility without an extra revenue credit. Meter and gross/net line totals reconcile against an independent ledger.
4. Verify quoted package scope, purchased spare quantity, startup and offsite allocation. Project cash flow, extract and downloadable report identify the same revision and products.
5. Obtain approved de-identified plant balance and utility data, product yield/moisture and policy evidence, approved costs and qualified process/cost/financial sign-off before commercial readiness.

## Proposed implementation order

Begin with stream/unit contracts and entered independent balances, then a product/utility ledger and reversible mapping into existing finance. Introduce a solver for one bounded operating case only after independent closure evidence. Expand to recycle, property packages and multiple operating schedules after data quality and engineering approval.
