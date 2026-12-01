# Independent equipment cases and isolated execution

QA-002 · v0.2 · Current behavior reproduced · Engineering approval pending · 2026-11-29

The case history below records the audited prototype. The [Sprint 1 test suite](../../tests/test_engineering.py) uses the proposed values as corrected acceptance fixtures with explicit power boundaries and auxiliary inputs. Its separate characterization test reconciles the archived historical columns. Run `python -m unittest discover -s tests -v` from the checkout in the approved Python 3.11 environment. [Executed results](../11-management/SPRINT_1_HANDOVER.md#verification-and-remaining-scope)

For the engineering reviewer and test maintainer. [The case CSV](EQUIPMENT_VALIDATION_CASES.csv) supplies one synthetic case for each of the 18 analysis POST routes. The [equipment review](../05-engineering/EQUIPMENT_REFERENCE_REVIEW.md) uses the same IDs. The figures exercise unit conversion, form mapping, economics and data flow. They do not benchmark textbook cost correlations, because the routes accept prices and factors without implementing them.

## Common fixture and reference calculation

Every request supplies purchase cost 100,000 currency units (CU), factor 2, contingency 10%, working capital 15%, maintenance 5%, 1,000 operating hours, a tariff of 2 CU/kWh, five operating years and a 10% discount rate. The case overrides are form fields and values. Route defaults for optional presentation fields do not affect the expected figures. The proposed distillation case supplies two different utility tariffs separately. Fixture equipment auxiliary inputs on zero-duty routes are requirements for the proposed plant model.

1. Compute bare-module cost 200,000 CU and contingency 20,000 CU. FCI is 220,000 CU, working capital 33,000 CU and TCI 253,000 CU. Synthetic maintenance is 12,650 CU/year, solely for a controlled comparison.
2. Independently convert each stated quantity. For EQV-06, 36 m³/h is 0.01 m³/s and 100 kPa is 100,000 Pa. Dividing their product by 0.80 yields 1,250 W. EQV-11 uses the fixture's mechanical horsepower definition of 0.745699872 kW/hp.
3. Compute current energy in kWh/year as reported kW × 1,000 and current credited amount as kWh × 2 CU/kWh. Subtract maintenance to obtain current annual cash. Proposed standalone cash is minus the utility expense and maintenance. There is no product revenue or baseline savings in these fixtures.
4. Independently discount five annual cash flows and deduct 253,000 CU at year 0. Compare at full precision with an absolute tolerance of 0.000001 for these synthetic values. Allow 0.005001 CU when comparing to two-decimal CSV outputs. Production tolerances are an engineering decision.

## Execution and evidence

The owner approved installation into a temporary virtual environment outside the checkout. The first sandboxed fetch could not resolve the packages. An isolated PyPI retry installed Flask 3.1.3, NumPy Financial 1.0.0, NumPy 2.4.6, Jinja2 3.1.6, Werkzeug 3.1.9, Click 8.5.1, ItsDangerous 2.2.0, MarkupSafe 3.0.4 and Blinker 1.9.0 under Python 3.11.8. This is the audit inventory. Production dependencies remain unknown. Gunicorn was outside the approved Windows test scope.

| Check | Outcome |
| --- | --- |
| Current equipment request path | **18/18** Flask in-process requests returned HTML 200 and matched CAPEX, duty/power, energy, credited cost, net annual benefit, NPV, six cash-flow rows with upfront investment, and both zero-change sensitivity values. |
| Independent reference calculation | Python Decimal re-derived **18/18** rows for both current and proposed cash-flow arithmetic independently of app outputs. Proposed model remains unimplemented. |
| Financial indicators | **18/18** requests also matched independently calculated IRR and simple/discounted payback. Checked a single-root case by interval search where applicable and discounted recovery by period. The temporary environment passed `pip check`. |
| Valve mass-flow conversion | At density 800 kg/m³, 28,800 kg/h corresponds to 36 m³/h. Reference is 1.25 kW. The existing route returned 1,000 kW because it treats kg/s numerically as m³/s. |
| Invalid efficiency | An explicit zero produced a successful response and zero valve power. Proposed behavior rejects zero, negative and >100% efficiency. |
| Negative power and chart | A −10 kW pump form value was accepted, and negative net benefit was clipped to zero in the chart data. Proposed behavior rejects negative consumption and preserves signed presentation of genuine net effects. |
| Undefined return | A zero-utility case with negative cash flows yielded unavailable IRR and discounted payback. Preserve explicit unavailable results and explain why. |

The commands read the pinned application with bytecode writes disabled and use Flask's in-process client and synthetic fixtures. They make no network calls to the application and leave repository dependency specs and system Python unchanged. The test did not exercise Gunicorn, Render, browser layout, real tariffs, payment, live submissions, or cost-correlation procurement accuracy.

## Proposed isolated environment for future runs

Use a dedicated temporary virtual environment, PyPI or an approved mirror, and an explicit package inventory. Require owner approval for a new installation or package expansion. Prefer the in-process Flask client for route/render assertions and Python Decimal or a reviewer-owned sheet for independent calculations. Inject only synthetic test values. Run through a temporary loopback server only when browser and print verification is authorized. A separate approved Linux/WSL environment can later verify Gunicorn and a matched deployment lock or image. Record Python and package versions, dependency integrity checks, suite inputs and outcomes. Do not run state-changing tests against Render.
