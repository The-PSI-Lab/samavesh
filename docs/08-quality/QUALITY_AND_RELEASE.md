# Test strategy, engineering review and release gates

Document QA-001 · v0.1 · Proposed for reviewer approval · 2026-11-29

The pinned tree has no checked-in test suite or CI workflow. The [second-stage local tests](EQUIPMENT_VALIDATION_CASES.md) characterized all 18 calculation routes using Flask, independently checked current and proposed fixture arithmetic, and reproduced selected defects. Browser GET navigation confirmed the public screens in the [live audit](../03-audit/LIVE_APPLICATION_AUDIT.md). Staging, live POST, load, restore, accessibility, end-to-end financial validation and independent professional sign-off remain open.

| Layer | Cases and acceptance |
| --- | --- |
| Units and engineering | TEST-0001–0005 from the [registry](../05-engineering/METHODOLOGY_AND_FORMULA_REGISTRY.md). Cover all supported families, incompatible units, physically invalid ranges, consumption versus avoided cost and separate tariff bases. Reviewer signs dimensional basis and limits. |
| Financial | TEST-0006–0008. Check year zero, no payback, unavailable IRR, negative outcomes, ranges and formulas against independently derived values. Confirm zero-change sensitivity equals the baseline. Reconcile signs and cents after rounding policy. |
| API and UI | TEST-0009. Through Flask test client in isolated staging, exercise all supported request fields and error responses. Browser viewport and keyboard checks cover labels, focus, horizontal overflow, table fallbacks, print and download. |
| Security and data | TEST-0010. With synthetic users, prove tenant and role isolation and report authorization. Verify metadata handling, expired links, non-sensitive error content, retention actions and restore. |
| Delivery and payment | TEST-0011. Use provider sandbox only. Check duplicated/out-of-order events, amount/currency verification, refund and revocation, and immutable report revision delivery. |

Pin the runtime and build before introducing CI. Run unit, contract and template checks on each reviewed change, lightweight static checks for dependencies and secret leakage, and staging smoke/restore checks before release. Keep independent calculations and licensed values in an approved access-controlled reference set. Define tolerances per method and obtain reviewer sign-off on any difference.

| Release gate | Evidence and approver |
| --- | --- |
| Engineering validity | Approved method, provenance, equations, units, computed validity range, assumptions, signed independent comparison and passing test cases. Engineering lead. |
| Estimate provenance | Approved currency/date/location, scoped quotes, documented rights, uncertainties and any approved class. Estimator and data owner. |
| Report fidelity | Required report sections, traceable versions, human review status and verified export. Reviewer and customer delivery lead. |
| Safe operations | Working authentication/authorization, secrets rotation, no exposed demo routes, successful restore, controlled data handling and response plan. Maintainer and security reviewer. |
| Commercial acceptance | Approved terms and reliance boundaries, payment reconciliation, rights to data and report contents, actual pilot economics and owner sign-off. Founder and advisers. |

For each release, record the commit, dependency snapshot, cases run, results, open issues, reviewer and exact report version. Defects affecting correctness, confidentiality or payment block commercial use. An exception requires recorded scope, owner, expiry and approver.
