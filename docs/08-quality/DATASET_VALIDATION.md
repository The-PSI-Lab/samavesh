# Dataset-driven MVP validation

Application baseline `d545312762d3c4cf0f0121328448d9e11caaeff3` · Local Windows and Chromium · 2026-12-01

## Sprint 3 update

The same full validation command executes independent sizing, costing and product revenue checks alongside the unchanged screening fixtures. See the [Sprint 3 handover](../11-management/SPRINT_3_HANDOVER.md) for the evidence folder, test boundaries, and simulated approval/PDF exercise.

## Sprint 2 update

The same command exercises both India and USA equipment cases at 320, 390, 768, 1024 and 1440 px and checks an offline Plotly fallback. The report includes an equipment viewport sheet and field-role interpretations. The original results below describe the December 1 baseline. [Sprint 2 validation handover](../11-management/SPRINT_2_HANDOVER.md)

## Run from the Git checkout

Place the original workbooks in the ignored `validation_data/` directory under their supplied names. Use the local Python virtual environment, Chrome and the pinned test dependencies in `requirements-validation.txt`. Excel export uses the Codex spreadsheet artifact runtime. Set `SAMAVESH_ARTIFACT_RUNTIME` to the bundled runtime directory if it cannot be located from `pdfinfo.exe` on PATH.

| Scope | PowerShell command |
| --- | --- |
| Complete test and report run | `& '.venv\Scripts\python.exe' -m scripts.run_validation --mode full` |
| Backend, robustness, influence and existing tests | `& '.venv\Scripts\python.exe' -m scripts.run_validation --mode backend` |
| Equipment in Chromium | `& '.venv\Scripts\python.exe' -m scripts.run_validation --mode equipment-browser` |
| Plant projects in Chromium | `& '.venv\Scripts\python.exe' -m scripts.run_validation --mode plant-browser` |
| Rebuild reports from saved evidence | `& '.venv\Scripts\python.exe' -m scripts.run_validation --report-only validation_reports/<run-folder>` |

Each run starts a server on a random loopback port and uses disposable project storage. Reports go into a new run folder by default. Use `--output` to name the folder. Preserve `results.json`, `pytest.xml`, `pytest.log`, `screenshots/` and `downloads/` together. The runner returns pytest's nonzero status when a product assertion fails and still produces the reports. Browser runs require access to the Plotly CDN for chart checks. The original workbooks, test environment and generated evidence stay outside Git.

| Workbook | SHA-256 |
| --- | --- |
| SAMAVESH_Equipment_Validation.xlsx | `73FD92AD5F8B90002D31BAE9B18A69C8BE87090503655F64BE2521CC5B4D2031` |
| SAMAVESH_Ethanol_Plant_Validation.xlsx | `AF342992AEB821BC07646132078C5F20890F70431B6B5E35C334C2255E806315` |

## Evidence and acceptance basis

- The Equipment workbook supplies 18 tabs and 36 country cases. Input mapping uses HTML field keys and accepted options. The plant workbook supplies two 100 KLPD ethanol and DDGS scenarios. The browser submits rendered controls, records console exceptions and captures results at 1,440 px. India equipment and both plant reports have an additional 390 px exercise.
- Expected values use workbook calculations and a separate Python implementation with no application imports. The runner reads formula caches explicitly. It uses independent arithmetic for equipment finance, utilities, sensitivity and unavailable plant reference metrics where the workbook inputs permit it. The USA finance tab leaves payback blank and the summary link returns zero. The cash-flow schedule independently shows no recovery within the project life.
- Raw arithmetic uses absolute tolerance of 0.000001 or relative tolerance of 1e-10. Display rounding allows half of one cent or the corresponding fractional IRR tolerance. Unsupported or unavailable references carry their own evidence status. Physical performance, empirical cost correlations and published input provenance require qualified review and case-specific acceptance bands before industrial sign-off.
- Each plant scenario uses 20 equipment entries, 29 capital entries and 13 operating entries. The tests reconcile saved lines, scope totals, forecast cash flows and sensitivities, reopen and revise each project, and compare the downloaded HTML with the display. The workbook's equivalent selling price blends ethanol and DDGS. Price sensitivity applies to that blend.
- The input influence sweep records one perturbation per field and equipment module on the India base case. A field can legitimately remain inactive because a conditional path is off or an alternate field supplies the engineering input. The matrix retains those observations and workbook roles to drive review of potentially misleading fields.

## Results and recommended milestone

The baseline produced 119 passing and 18 failing pytest tests, plus 109 passing subtests. All 36 equipment cases and both plant scenarios passed backend comparisons. All 38 browser cases reached their results, and all 4,788 evidence-recorded comparisons passed. The 18 failed browser cases were the equipment results at 390 px. Both plant scenarios passed the browser workflow, mobile-width check and revision/download reconciliation. The parameter matrix records 609 observations. All 19 additional robustness checks passed.

| 100 KLPD scenario | Capital investment | Annual OPEX | NPV | IRR | Simple payback |
| --- | ---: | ---: | ---: | ---: | ---: |
| India | ₹1,400,500,000.00 | ₹2,130,467,188.10 | ₹1,127,374,456.29 | 21.7471% | 4.958 years |
| USA | $33,552,551.74 | $20,113,110.06 | −$73,304,640.04 | Unavailable | Unavailable |

The run's Excel workbook, HTML dashboard and Markdown summary contain the workflow status, metric-level deviations, evidence, per-field influence and prioritized defects. The application and the original workbooks were unchanged. The results establish software verification for the supplied screening scenarios. Commercial data rights, observed independent plant cases, defined empirical tolerances and qualified sign-off are still required.

Prioritize mobile report rendering and repeat the exact baseline tests after an approved fix. Test shared report CSS, the approval mailbox panel, wide tables and chart labels at 390 px. Add approved cross-field tests where an inactive control is intentional. Publish the model boundary for specifications that currently carry metadata only, and review any claimed sizing or cost relationship with the engineering owner before changing it.

## Parameter influence triage

The matrix compares each field's supplied role with the effect observed in one India scenario per equipment module. Use the matrix to decide whether a field should be labeled as an external input, documented as conditional, or backed by an approved new calculation.

| Example | Interpretation and next check |
| --- | --- |
| Recovered utility and export tariff | The purchased utility and export quantities establish the cash boundary. The engine calculates annual recovered energy for disclosure. Export tariff has a financial effect when exported flow is positive. Confirm the recovered-energy display and the nonzero export control together. |
| Valve liquid density | Density applies to mass-flow conversion. The India fixture uses a volumetric input, so its unchanged result is expected. Retain the independent mass-flow case before changing the control. |
| Hours and utility tariff for four equipment cases | Knockout drum, adsorber, filter and vessel do not show a cost change at the fixture's zero purchased load. Confirm behavior with a positive supplied power or duty before classifying these controls as unused. |
| Process specifications such as distillation feed and reflux or knockout drum gas flow | The routes use separately supplied loads or estimates. The fields do not drive a mass or energy balance, design size or price. Make this scope visible beside the fields. Automatic sizing requires a reviewed model and independent physical evidence. |

## Local release boundary

- **P2 · Equipment report layout.** Submit any affected India fixture, set the Chromium viewport to 390 px and compare the document scroll width with the viewport. The confirmed page-wide overflow makes tables and charts harder to read. The shared `templates/results.html` lacks a viewport declaration and uses no-wrap cells, a two-column chart grid and a fixed-width simulated mailbox. Isolate each contribution during an approved fix. Allow wide tables to scroll within their own section, stack charts, and preserve readable values and print layout.
- **P2 · Chart availability.** The browser measures the results DOM and checks chart SVGs after the CDN loads. A short initial harness timeout missed rendered reports in two cases. Review any remaining error with the screenshot and log before treating it as a calculation failure. The report head imports Plotly synchronously, which makes result rendering dependent on the asset response.
