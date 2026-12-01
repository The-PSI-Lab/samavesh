# Sprint 2 stabilization and engineering readiness

MGT-005 · 2026-12-02

## Validation handover

The local branch `feature/mvp-stabilization` starts at validation commit `5a86aad` and application baseline `d545312`. Original data and comparison evidence are retained under `validation_data/` and `validation_reports/verified-d545312/`. Review the fresh dashboard, spreadsheet, executive summary, logs and screenshots in `validation_reports/sprint2-release/`. The two unmodified workbook hashes match the original evidence.

| Measure | Before | Sprint 2 |
| --- | ---: | ---: |
| Pytest pass / fail | 119 / 18 | 162 / 0 |
| Existing pytest subtests passing | 109 | 109 |
| Dataset workflows pass / fail | 58 / 18 | 76 / 0 |
| Independently reconciled comparisons | 4,788 | 4,788 exactly unchanged |
| Equipment browser viewport observations | 18 mobile checks | 180 at 320, 390, 768, 1024 and 1440 px for both countries |
| Parameter matrix | 609 observations | 609 field roles and interpretations plus 25 conditional scenario results |
| Plant functionality | Both scenarios passed | Both scenarios passed, including saved revisions and HTML downloads |

The before view is `validation_reports/verified-d545312/screenshots/mobile-heat_exchanger-India.png`. The equivalent after view is `validation_reports/sprint2-release/screenshots/heat_exchanger-India-390px.png`. At a 390 px viewport, the earlier report screenshot was 843 px wide and the revised screenshot was 390 px wide. Both countries also have 320, 768 and 1024 px exchanger captures. The offline fixture blocks Plotly and compares numerical results, opens and closes the mailbox by keyboard, and verifies the print media stylesheet. This covers print presentation and dialog access. The end-to-end demo OTP delivery chain was outside the regression.

## The 51 previously inactive observations

| Count | Control and observed reason | New exercise |
| ---: | --- | --- |
| 19 | Utility/cooling recovery fields across 18 modules. Recovery is disclosed and the purchased load already represents net purchases. | 5 kW recovered × 1,000 h produced 5,000 kWh of reported recovery without changing purchases. |
| 19 | Utility/cooling export tariffs. The fixture exported zero energy. | 3 kW × 1,000 h × 4 per kWh gave 12,000 in export revenue for each service. |
| 12 | Hours, purchase tariffs and tariff units for knockout drum, adsorber, filter and vessel. The fixtures had zero purchased load. | Repeated at 10 kW and two schedules. Equivalent per-kWh and per-MWh tariffs produced identical costs. |
| 1 | Valve density. The screened flow was volumetric. | Varying density changed power for fixed mass flow, and left equivalent volumetric inputs unchanged. |

All 51 have an explained path. The matrix distinguishes active engineering, active economics, conditional inputs, external specifications, reporting metadata, validation controls, potentially misleading controls and future model candidates. Several process fields such as pump head, feed/reflux and vessel geometry describe the supplied design and currently carry limited or no report persistence. The field help and report describe that boundary. One-at-a-time results remain evidence for the tested configurations.

## Defect and blocker register

| ID | Severity and status | Evidence or next decision |
| --- | --- | --- |
| S2-01 | P2 · Closed locally | Equipment results had page overflow, fixed-width approval mailbox and two chart columns at mobile width. Tests verify 180 viewports, chart SVG width against its container, and the mailbox at 320 px. The mailbox sits below the report on small screens. |
| S2-02 | P2 · Mitigated | External Plotly load previously gated report rendering. CDN is now optional for viewing numerical results. Interactive plots still require network service. Decide whether reliability warrants a permitted, versioned local bundle. |
| S2-03 | P3 · Closed locally | Shared equipment and plant workspace templates use an existing favicon. Equipment cost and tariffs use the chosen currency label with no implied conversion. Tests check INR and USD on all equipment reports. |
| S2-04 | P2 · Engineering scope gap | Entered flow, geometry and materials mostly lack sizing/price effects. The current basis is labeled. Automated sizing and correlation pricing remain gated on specific subtype models and evidence. |
| S2-05 | Release gate | Independent plant measurements, cost-data rights, qualified engineering approval and agreed tolerance remain unknown. A staging or production-parity check requires separate access and authorization. |
| S2-06 | Verification scope | Chromium and print styles were exercised locally. Real-device browser coverage, PDF output and the full simulated print-approval flow remain open. |

## Recommended Sprint 3

1. Approve a first engineering pilot of single-phase counterflow exchangers and centrifugal pumps. Use vendor quotes and documented external inputs. Implement immutable method provenance, boundaries, independent hand cases and vendor validation before broadening scope. [Equipment model specification](../05-engineering/EQUIPMENT_MODEL_SPECIFICATION.md)
2. Build the cost method registry, audit ledger and guarded vendor/manual path. Confirm commercial rights, an approved cost reviewer, index data and regional adjustments before enabling a textbook correlation. [Chapter 16 specification](../06-cost-economics/CHAPTER_16_COSTING_SPECIFICATION.md)
3. Add versioned ethanol stream, product and utility ledgers, retaining existing finance and a reversible mapping to the legacy case. Solve an integrated process balance after independent plant observations and closure tolerances are agreed. [Ethanol integration specification](../06-cost-economics/ETHANOL_PLANT_INTEGRATION.md)
