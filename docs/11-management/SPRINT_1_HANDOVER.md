# Sprint 0 and Sprint 1 handover

MGT-003 · v0.3 · Local implementation and synthetic checks complete · 2026-11-29

Sprint 0 verified and committed 30 documentation files as `b386a06` on `docs/project-discovery`. No unrelated changes were present. `feature/engineering-correctness` was created from that baseline and contains the local Sprint 1 changes for review. The implementation is uncommitted. No push, merge or deployment occurred.

## Correctness changes and comparisons

| Reference | Historical output | Sprint 1 outcome |
| --- | ---: | ---: |
| Exchanger, 80 kW purchased at 2 CU/kWh, 1,000 hours/year, annual maintenance 12,650 CU | +147,350 CU/year operating cash | −172,650 CU/year operating cash |
| Exchanger NPV, five years, 10% discount, 253,000 CU upfront | +305,572.43 CU | −907,479.34 CU |
| Distillation, 120 kW heating and 100 kW cooling | 440,000 CU/year reported savings using one tariff of 2 CU/kWh | 410,000 CU/year purchase expense at separate tariffs of 3 and 0.5 CU/kWh |
| Valve, 28,800 kg/h at 800 kg/m³ and 100 kPa pressure loss | 1,000 kW treated as utility basis at 80% pump efficiency | 1.0 kW hydraulic, 1.25 kW shaft, and 1.5625 kW electrical with a separate 80% motor efficiency |
| Brownfield pump, 100 kW baseline and 20 kW proposal plus baseline and proposal export and maintenance | No explicit baseline comparison | 80,000 kWh avoided, 160,000 CU in avoided purchases, +163,850 CU annual operating cash with export and maintenance differences |

Corrected BUG-0001 and BUG-0002, added guards and 422 responses for invalid calculation-driving inputs (BUG-0003), removed unsupported tariff conversions and accounted for entered auxiliary loads. Greenfield vs brownfield and same-currency inputs are explicit. Verified signed annual cash in the report and chart payload. Undefined metrics and incomplete operating data appear as unavailable. See the [methodology and decisions](../05-engineering/SPRINT_1_METHODOLOGY.md) and [bug/debt register](../03-audit/REPOSITORY_DISCOVERY.md#sprint-1-register-update).

## Verification and remaining scope

In the approved temporary Python 3.11.8 environment, `python -m unittest discover -s tests -v` passed **14 tests**, including 18 corrected route fixtures, 18 shared invalid-input route cases, all 18 equipment forms, and comparisons for financial metrics, units and boundaries. Historical outputs are separately reconciled from the preserved CSV, never used as corrected expected outputs. A Node smoke check exercised actual Flask chart payloads with and without complete operating data. Plotly drawing in a browser, real report printing, production staging, engineering sign-off and commercial cost data remain open. The test environment was reused without new packages or changes to declared dependencies.

Sprint 2 should establish a versioned equipment estimate and source/currency/date basis, assign an independent reviewer, verify report rendering in approved synthetic staging, and prepare the CAPEX/OPEX aggregation acceptance cases for owner review. Plant implementation remains a separate approval. Confirm cost data rights and eligible scope before a paid pilot.

## Changed files

- Application and calculations: `app.py`, `static/js/main.js`, `tea_engine/__init__.py`, `tea_engine/economics.py`, `tea_engine/opex.py`, `tea_engine/units.py`, `tea_engine/valve.py`.
- Templates: `_utility_fields.html`, `results.html`, and all 18 equipment analysis templates in `templates/` (generic exchanger, absorber, adsorber, blower, centrifuge, clarifier, compressor, distillation, dryer, fan, filter, knockout drum, mill, pump, reactor, thickener, valve and vessel).
- Tests: `tests/test_engineering.py`.
- Documentation: `CHANGELOG.md`, `DOCUMENTATION_INDEX.md`, `PLANS.md`, `docs/00-governance/PROJECT_GOVERNANCE.md`, `docs/00-governance/TRACEABILITY.csv`, `docs/03-audit/REPOSITORY_DISCOVERY.md`, `docs/05-engineering/ENERGY_COST_SIGN_ANALYSIS.md`, `docs/05-engineering/METHODOLOGY_AND_FORMULA_REGISTRY.md`, `docs/05-engineering/SPRINT_1_METHODOLOGY.md`, `docs/08-quality/EQUIPMENT_VALIDATION_CASES.md`, `docs/10-development/ROADMAP_AND_BACKLOG.md`, `docs/11-management/HANDOVER.md`, and `docs/11-management/SPRINT_1_HANDOVER.md`.
