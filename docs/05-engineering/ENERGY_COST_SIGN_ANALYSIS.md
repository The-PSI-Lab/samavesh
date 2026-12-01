# Energy consumption and savings defect

ENG-003 · v0.2 · Reproduced in local Flask tests · Correction proposed · 2026-11-29

This is the historical root-cause record. The Sprint 1 working tree implements and tests the correction. [Implemented rules and limitations](SPRINT_1_METHODOLOGY.md)

## Current behavior and root cause

At commit `590a76b`, equipment routes pass thermal duty, shaft/electric power or inferred valve pumping power as `heat_duty_kw`. Distillation adds both thermal duty magnitudes at `app.py:244–246`. At `tea_engine/opex.py:27–30`, the model multiplies that kW by annual hours and a tariff, names the entire result `annual_savings`, and deducts maintenance. It has no utility carrier, consumption flag, measurement boundary or comparison baseline. This calculation could represent a verified avoided-load case when its input is specifically a reduction. In the current routes it is also applied to purchased utility loads, where the financial sign is reversed. Several routes instead force a zero energy value and the thickener ignores its rake-drive input.

`app.py:151–200,223–239,455–488` propagates the calculated benefit to the annual cash flows, finance metrics, utility and purchase-price sensitivity, and OPEX chart. `templates/results.html:103–110` labels the gross amount as savings and `app.py:191,233` clips negative net chart values. A higher utility tariff can falsely improve a standalone purchase case. No approved tariff or operational cost is used in this reproduction.

## Financial impact

Let E be purchased energy per year and p its unit tariff. Holding maintenance and other assumptions constant, crediting consumption overstates cash by 2Ep each year. With period-year start assumptions unchanged and a positive discount rate r, NPV overstatement is 2Ep × Σ(1+r)^−t across operating years. IRR and payback may appear when there is no actual recovery.

| Synthetic reference | Current | Proposed standalone calculation |
| --- | ---: | ---: |
| EQV-01, 80 kW, 1,000 h/year, 2 CU/kWh | 160,000 CU/year reported savings | 160,000 CU/year expense |
| Cash after 12,650 CU/year maintenance | +147,350 CU/year | −172,650 CU/year |
| NPV, five years, 10%, year-zero investment 253,000 CU | +305,572.43 CU | −907,479.34 CU |

At full precision the NPV overstatement rounds to **1,213,051.77 CU**. For EQV-02, 120 kW heat at 3 CU/kWh and 100 kW cooling at 0.5 CU/kWh cost 410,000 CU/year in total. The existing fixture treats the combined 220 kW as a credit of 440,000 CU/year using one tariff. The gap includes both sign and carrier differences. An EQV-06 input-basis error can compound the sign issue because the inspected mass-flow conversion treats kg/s as m³/s without dividing by density.

## Proposed correction and acceptance

- **FORM-0009 · Utility expense**. Store carrier/service, energy boundary (meter, shaft, thermal load or delivered energy), unit, magnitude, timeslice and tariff basis. Compute positive purchased quantities and gross costs per carrier from metered or validated quantities and tariff components. Convert shaft to electrical power only with an approved drive/motor basis. Apply density and pressure-basis checks before hydraulic power calculation. Efficiency must be finite and in (0,1]. Reject incompatible or ambiguous units.
- **FORM-0010 · Baseline variance**. Compare like-for-like baseline and proposal at common normalized production, period, carrier, tariff and boundary. Energy savings are baseline cost less proposal cost. Preserve negative reductions as increased expense. Show gross baseline and proposal alongside variance. Implement missing utility state explicitly. Require a scoped reason for zero and retain unresolved quantity/rate as unknown.
- Standalone annual operating cash includes revenues and allowed offsets less gross expenses. Incremental cash uses revenue and expense differences consistently, with no duplicate avoided-cost credit. Keep signed amounts in tables, charts, DCF, NPV, and sensitivity. A tariff increase raises standalone consumption expense. Savings may increase with tariffs only for a documented purchase reduction. Prevent double attribution of valve loss and metered pump electricity.
- Acceptance covers EQV-01/02/03/06/09/10/13/14/15/18, an equivalent valve mass/volume case at an explicit density, range failures, 100 kWh purchased versus 100 kWh avoided, same-baseline zero benefit, and a higher-tariff directional check. Report and sensitivity totals must reconcile with the calculation used for the cash flow.

These proposed formulas are version 0.2 requirements, subject to independent review of utility conventions, density and tariff evidence. See [case results](../08-quality/EQUIPMENT_VALIDATION_CASES.md) and [plant aggregation requirements](../06-cost-economics/PLANT_ESTIMATION_REQUIREMENTS.md).
