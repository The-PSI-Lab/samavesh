# SAMAVESH discovery progress

Document GOV-001 · v0.2 · 2026-11-29 · Second-stage review handover

## Sprint 4 recovery checkpoint, 2026-12-06

Branch feature/plant-tea-platform. Project lifecycle migration (86a31c0), project-only equipment workflow (0770d71), and immutable project-scoped correlation definitions (d9ffc03) are implemented. Current checkpoint adds project input exchange, purchased thermal utilities and three-scale literature reconciliation. The owner's untracked validation ZIP remains untouched.

Reproduce with the checkout virtual environment using python -m scripts.sprint4_benchmark. Local evaluation definitions ejector.json and liquid-ring.json must be present in validation_reports/sprint4. This directory also contains project inputs, downloaded HTML reports, benchmark-results.json and track-C-10000.json. Disposable SQLite only. The two focused test modules tests/test_sprint4.py and tests/test_plant_projects.py passed 32 tests.

Track A takes aggregate installed cost and residual capital from the publication. Component OPEX reconciles at all scales. MSP is 2.975, 2.357 and 2.168 USD/kg versus 3.521, 2.798 and 2.557 published. Investigate saleable kg, startup timing and depreciable scope. Track B yields 23.917 million USD installed from the base schedule versus 25.0 million reported. Larger-scale item costs are unavailable. Track C reproduces the ejector purchase at 3058.52 USD and rejects the liquid-ring driver of 1250 ft3/min above 350. A complete independent plant cost remains unavailable.

Resume with full regression including real Chrome, migration of equipment datasets, source-to-input and sensitivity workbooks, Word/PDF reports, remaining default and library selection workflows, expanded data integrity and operations guidance. Check outstanding requirements against sections 24 and 28. Commercial rights, engineering approval and independent industrial data remain unresolved.

## Sprint 3 engineering sizing and costing · 2026-12-03

The local feature/engineering-costing-foundation branch adds separate pump and exchanger sizing, a local quotation and capital estimate registry, and optional plant product revenue. See the [Sprint 3 handover](docs/11-management/SPRINT_3_HANDOVER.md) for implementation boundaries, evidence and Sprint 4 priorities. Cost data licensing and equipment model empirical approval remain open.

## Sprint 2 stabilization · 2026-12-02

The local \`feature/mvp-stabilization\` branch starts at \`5a86aad\`. All 36 equipment workflows passed at 320, 390, 768, 1024 and 1440 px. Both ethanol scenarios passed revision and report-download checks. All 4,788 numerical comparisons match the original run exactly. Continue with qualified approval and the bounded sizing, costing registry and ethanol integration sequence in the [Sprint 2 handover](docs/11-management/SPRINT_2_HANDOVER.md). Preserve the original workbooks and validation evidence.

## Dataset-driven validation · 2026-12-01

Local branch `test/dataset-validation` contains the validation harness for application baseline `d545312`. The [dataset validation runbook](docs/08-quality/DATASET_VALIDATION.md) records input checksums, commands, evidence scope and the next milestone. Backend comparisons passed for 36 equipment cases and both ethanol projects. Both plant projects also passed the browser workflow and report reconciliation. All 18 equipment reports exercised at 390 px overflowed horizontally. Keep the existing workbooks and generated reports outside Git. Review the local HTML dashboard and the Excel defect register before approving product changes. Independent plant observations, commercial cost-data rights and qualified engineering approval remain open.

## Accelerated MVP · 2026-12-01

Sprint 1 was verified (14 passing tests) and committed locally as `5960fc3`. Development is on `feature/accelerated-mvp`. The existing `.venv` is excluded from the checkpoint.

| Milestone | Dependencies and acceptance |
| --- | --- |
| M1 · OPEX workflow | Retain Sprint 1 calculations, present standalone expense or a baseline/proposal comparison, and disclose tariff, recovery and export detail on demand. Verify all 18 routes. |
| M2 · Equipment and validation basis | Capture permitted quote/manual provenance and externally sized equipment. Gate unsupported correlations. Establish independent validation schema and synthetic Pilots A/B/C alongside implementation. |
| M3 · Project to plant economics | Save and revise a local design basis and tagged equipment, aggregate scoped ISBL/OSBL CAPEX and itemized OPEX, then compute cash flow and export the same estimate. Reconcile independently and test missing or overlapping scope. |
| M4 · Engineering and pilot release | Verify reference rights and coefficients, authorize independent industrial datasets, review scope-specific tolerances and obtain qualified sign-off. Stage deployment only with explicit approval. |

M1–M3 are implemented locally and verified with synthetic inputs. Current scope, status and start instructions are in the [MVP checkpoint](docs/11-management/ACCELERATED_MVP.md). M4 remains gated on authorized independent industrial cases, reviewer, commercial rights and staging. Use the [validation workstream](docs/08-quality/INDUSTRIAL_VALIDATION.md) to collect observations without putting commercial data in Git. Earlier discovery and sprint records follow below.

## Prior engineering checkpoint

Sprint 0 is complete at documentation-only commit `b386a06` on `docs/project-discovery`. Sprint 1 local implementation and synthetic tests are complete on `feature/engineering-correctness`, with changes held uncommitted for review. The 18 corrected equipment cases and the 14-test suite passed. No production action occurred. Commercial rights, engineering reviewer approval, estimate classification and Render revision/staging remain unresolved.

See the [sprint handover](docs/11-management/SPRINT_1_HANDOVER.md), [methodology](docs/05-engineering/SPRINT_1_METHODOLOGY.md) and [backlog](docs/10-development/ROADMAP_AND_BACKLOG.md#sprint-status) for the verification record, remaining work and proposed Sprint 2. The discovery chronology below describes the earlier phase.

| Stage | Status and continuation |
| --- | --- |
| 0 · Access and baseline | Complete. Local checkout `github/samavesh`, clean `master` tracking `origin/master` before editing, SHA `590a76bbd6bd726ed7de03780abd89b3ace46905`. Fourth-edition PDF readable in the parent workspace. |
| 1 · Repository discovery | Complete for this revision. Local tree/history, entry points, modules, dependency declarations, equipment routes, state, bugs and risks inventoried. |
| 2 · Live application | Public audit complete. Landing, team, intake, material, catalog, Net CAPEX and all 18 equipment forms loaded. Deployment SHA and staging-only verification open. |
| 3 · Engineering methodology | All 18 equipment routes traced to candidate book references or a documented gap. All 18 local Flask cases reproduced baseline arithmetic. Correlation validation, rights and engineering sign-off remain open. |
| 4 · Discovery and clarification | Findings and unresolved access/decisions recorded. Checkout location resolved. |
| 5 · Business and commercial | Draft report portfolio, comparison, pricing hypotheses, cost-to-serve and pilot plan complete. Buyer evidence and owner approval open. |
| 6 · Product and MVP | Draft scope, 25-module inventory, requirements and report criteria complete. Pilot equipment family and buyer open. |
| 7 · Architecture | Current source map and proposed service, schema, roles and pilot contract drafted. ADR approval open. |
| 8 · Engineering and costing | Formula registry, India cost intelligence, uncertainty and classification recommendation drafted. Contemporary pricing and engineering approval open. |
| 9 · Quality and operations | Tests, release gates, security, data protection, recovery and delivery drafts complete. Runtime and commercial clearance open. |
| 10 · Development | P0–P3 tasks, dependencies and acceptance criteria drafted. Implementation approval open. |
| 11 · Consistency and traceability | Local Markdown links and anchors, traceability rows, proposed API YAML and documentation-only Git status checked. |
| 12 · Handover | Founder and technical summaries delivered in repository as a draft for review. |

## Second-stage review and continuation

Reviewed the 21 baseline files against the master directive. The [coverage matrix](docs/00-governance/DOCUMENTATION_COVERAGE.md) records all original sections and the follow-up requirements, with a file-level map for all 127 suggested paths. Documented the [energy-sign defect](docs/05-engineering/ENERGY_COST_SIGN_ANALYSIS.md), [plant cost and financial requirements](docs/06-cost-economics/PLANT_ESTIMATION_REQUIREMENTS.md), [equipment cases](docs/08-quality/EQUIPMENT_VALIDATION_CASES.md), and [platform pathway](docs/02-product/PLATFORM_PATHWAY.md). Owner-approved temporary Flask and NumPy Financial installation enabled 18 current route checks and four additional characterizations. Baseline reproduction is not an engineering release decision.

Pending decisions and proposed next work are in the [decision brief](docs/11-management/OWNER_DECISIONS_AND_SPRINT.md). Highest priorities are engineering ownership, commercial usage rights, adoption of a cost-sign/boundary policy and approval of the first development sprint. Render SHA, staging, printing and mobile/accessibility verification remain open without blocking local documentation. Continue independently with synthetic examples, review comments and estimate scope. Keep application work gated on express approval.

Next checkpoint starts with the [owner questions](docs/00-governance/OPEN_QUESTIONS.md). Obtain deployment revision and staging access for form/print checks. Confirm approved engineer, pilot scope, dataset rights and quote basis. Verify the local Git baseline again before resuming, then work from approved tasks. Keep changes to documentation until the owner approves separate implementation.

The draft is on the existing local `master` working tree. The directive recommends `docs/project-discovery` for a future review branch. Branch creation and publication await owner direction.

Proposal decisions are recorded in [governance](docs/00-governance/PROJECT_GOVERNANCE.md). See the [evidence register](docs/00-governance/EVIDENCE_REGISTER.md) and [handover](docs/11-management/HANDOVER.md) for checks, limitations and pending approvals.

### Sprint 4 verification update

The scoped regression suite executed 206 test items. 58 passed, including three real Chrome workflows; 148 legacy web-contract items were intentionally skipped. All 21 executed subtests passed. Evidence is in validation_reports/sprint4/nonbrowser.xml and browser.xml. Both ethanol datasets completed the active project browser workflow. Reproduce with the local virtual environment and "python -m pytest tests". Dataset outputs must be directed to a new SAMAVESH_VALIDATION_OUTPUT directory to preserve historical files.

The [benchmark discrepancy register](docs/08-quality/SPRINT_4_BENCHMARK.md) records the numerical differences and missing evidence. Local workbooks and narrative report are in validation_reports/sprint4. The Chapter 16 library still needs packaging, default selection, additional approved definitions, and coverage review. Production organization isolation and release approval remain open.

## Sprint 4 completion review

See [current handover](docs/11-management/SPRINT_4_HANDOVER.md). Source-based production reconciliation, 36 migrated cases, scoped organization persistence and local Chapter 16 library selection are implemented. Full regression run recorded 95 passes, 148 historical skips and 21 passing subtests. Separate all-family browser test tracked independently. Remaining work includes full assertion-level legacy parity, wider subtype fits, commercial rights and independent industrial evidence.

2026-12-07 checkpoint. f7a98ef preserves the currency/browser correction and 18 brownfield utility comparisons. Existing projects now accept repeatable transactional imports of approved libraries, with conflicting versions rejected. Model selection suggests source-derived specifications only in empty fields. The core accepts log-quadratic methods with the same scope and range validation. Source-based MCL MSP remains unchanged. SI S9 tariff transcription issue documented.

December 7 verification. The combined run passed 116 tests and 21 subtests. 148 historical items remained marked skipped. Ten additional tests, one Chrome suggestion check and nine validation cases, passed in targeted runs. The local 20-definition Chapter 16 library installed successfully, reinstalled with zero changes and passed three direct rotary-drum filter substitutions. Both ethanol browser cases and all 18 equipment family browser saves passed. Current logs and regression dashboard are under validation_reports/sprint4-completion. Remaining gates include the authors' original economic workbook, wider correlation coverage and source permissions, complete assertion-level legacy migration, equipment catalog defaults beyond model suggestions, and production integration of trusted organization identity.

December 10 correlation checkpoint. Six additional bounded fan/blower models are verified locally (26 total). 18 independent numerical checks passed and every added model rejected an out-of-range secondary condition. The 18-family catalogue identifies required external specifications. New equipment can preselect an exact, unique Chapter 16 model by family, subtype and material. Local coefficient library: validation_reports/sprint4/chapter16-dec10-local.json. Chapter 16 gaps still use an explicit vendor, historical or user-supplied basis.

December 10 follow-up. Added nine local dryer and compact/air-cooled exchanger definitions from Table 16.32 (35 total across 11 families) and verified 27 source-equation substitutions. Saved local evidence under validation_reports/sprint4. The project suite verifies a model version switch and reopening of prior revisions, including recalculated purchase cost, maintenance, CAPEX and NPV. Migrated three more numeric assertions across all 36 project dataset cases. Organisation form tokens now bind to the authenticated user within the organisation. Benchmark inputs and outputs were preserved. The authors' worksheet is unavailable and the USD 1.083 million installed-capital gap stays open.

December 10 complete regression: 127 passed, 148 historical skips and 21 passing subtests, including both ethanol scenarios, all 18 equipment form saves, currency/hours/tariff resets and catalogue selection. Log and JUnit results: validation_reports/sprint4-completion/dec10.log and dec10.xml.

## December 12 publishable development checkpoint

A fresh checkout can collect the synthetic suite without private workbooks and run the three-scale aggregate benchmark without its local Chapter 16 files. The strict local suite still requires and uses the workbooks. Added browser checks for editing and removing saved equipment and numerical checks for plant-level NPV and IRR. The NPV expectation includes terminal working-capital recovery. IRR is compared against an independent terminal-value root where the last-year inflow produces a negative IRR.

Retain the 35 source-checked local models across 11 families outside Git until redistribution is cleared. All 18 families support documented vendor, historical or manual costs. The seven-family coverage gaps and 148-entry historical skip inventory remain documented. The authors' calculation workbook, larger-scale equipment schedules, installed-capital gap, commercial rights, independent engineering approval and production identity-provider integration remain open. The source-based benchmark reproduced identically without local correlations.

The authorized publication scope is the feature branch. The remote master includes a separate light/dark-mode commit. It was left on master. The outgoing history audit excludes the already-public base. No newly published blobs in the Sprint history contained restricted file paths, large files, known secret patterns or the checked Chapter 16 fit coefficient signatures. The historical Flask key introduction is already in the public base and the Sprint 4 app removes its use.

December 12 publication verification at 7f7b658: 127 passed, 0 failed, 148 historical skips and 21 passing subtests. Chrome exercised both ethanol projects, equipment defaults and overrides, 18 family saves, editing, removal and reopening, and revision reporting. Exact local evidence: validation_reports/sprint4-publish/qa-final.log and qa-final.xml. The three cresol-to-MCL aggregate comparisons reproduced exactly. The 36 equipment dataset cases passed independently.
