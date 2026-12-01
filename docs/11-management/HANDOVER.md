# Founder and technical handover

Document MGT-001 · v0.2 · Second-stage handover for review · 2026-11-29

This is the discovery handover. The [Sprint 0 and Sprint 1 handover](SPRINT_1_HANDOVER.md) supersedes its Git status and engineering implementation status. Commercial data rights and release approvals remain open.

## Sprint 2 checkpoint

The [Sprint 2 handover](SPRINT_2_HANDOVER.md) records responsive equipment workflow verification, the conditional input audit and the specifications for model development. Use that checkpoint for the current status. Commercial rights and independent industrial engineering validation remain release gates.

## Current MVP verification

The dataset-driven suite verifies the local screening MVP with 36 equipment cases and both synthetic 100 KLPD ethanol scenarios. Independent arithmetic passed for all 38 cases. Both plant projects passed browser entry, revisions and report-download reconciliation. The shared equipment report overflowed in all 18 mobile-width cases. Use the [dataset validation runbook](../08-quality/DATASET_VALIDATION.md) and the local reports for results and defect evidence. The historical discovery findings below describe an earlier revision. Industrial validation, cost-data usage rights and qualified engineering acceptance remain open.

## Founder and business owner

SAMAVESH is an equipment-level TEA prototype with 18 live equipment form pages. It accepts costs and most engineering quantities as inputs. The near-term commercial proposal is a pay-per-report equipment screening study, supported by approved Indian quotes and utility inputs. An existing plant manager or consultant can use a reviewed report to decide whether to commission further engineering. The potential differentiator is visible scope, provenance and local pricing evidence. Buyer demand and margins remain unmeasured. [Business strategy](../01-business/BUSINESS_AND_COMMERCIAL_STRATEGY.md)

Prioritize fixing energy signs and units, securing the approval/data boundary and establishing a controlled, reviewable quote basis. Validate a narrow equipment family with an incremental pilot before bringing in general plant economics, simulations or self-service sales. The founder needs to confirm the buyer and deliverable, reviewer capacity, data rights, intended estimate use and payment model details. [Owner questions](../00-governance/OPEN_QUESTIONS.md)

The second-stage recommendation is an internal, synthetic single-family validation followed by a paid reviewed equipment report only after commercial permissions and data are established. The supplied textbook is the only confirmed reference source. Its commercial data rights and any supplementary cost inputs remain unverified. An exchanger is the proposed pilot family. Design-basis, provenance, utility semantics and review records carry forward to plant estimation and eventual simulation. [Platform pathway](../02-product/PLATFORM_PATHWAY.md) · [Owner decisions and sprint](OWNER_DECISIONS_AND_SPRINT.md)

## Developer and engineering

The primary source is the clean local baseline on `master` at `590a76bbd6bd726ed7de03780abd89b3ace46905`. Flask and Jinja serve the app, Gunicorn is declared for Render, and `tea_engine` handles units, CAPEX, simplified OPEX, cash flow and financial metrics. Sessions hold basic intake. There is no durable project schema. The project has report HTML and simulated print approval, but cost aggregation is a stub. [Repository discovery](../03-audit/REPOSITORY_DISCOVERY.md)

Critical findings are the consumption-as-savings path, density-free valve mass-flow conversion, weak numeric and unit validation, and hardcoded signing material with unauthenticated simulated approval surfaces. The CAPEX formula overlaps conceptually with §§16.3–16.5 of the supplied reference but omits escalation, factor adjustments and plant scope. Operating costs and cash flow are partial. Exact source and code links, cases and review status are in the [engineering registry](../05-engineering/METHODOLOGY_AND_FORMULA_REGISTRY.md). Target architecture preserves the current stack and introduces explicit estimate and version boundaries. [Architecture](../04-architecture/ARCHITECTURE_AND_DATA_DESIGN.md) · [Prioritized backlog](../10-development/ROADMAP_AND_BACKLOG.md)

The synthetic exchanger's NPV went from an existing +305,572.43 CU to an independently calculated −907,479.34 CU after treating purchased energy as expense. This was a controlled example with no revenue and no efficiency baseline. Reproduce the corrected sign, cost and charts first, then advance to plant line aggregation and time-phased finance. [Energy defect](../05-engineering/ENERGY_COST_SIGN_ANALYSIS.md) · [Plant CAPEX/OPEX and finance](../06-cost-economics/PLANT_ESTIMATION_REQUIREMENTS.md)

## Project health

| Area | Readiness and evidence |
| --- | --- |
| Source discoverability | Baseline verified. Architecture, routes and traceability available for review. |
| Live availability | Render cold start resolved. Public GET screens verified. Production release identifier and staging behavior open. |
| Engineering | Local results matched independent arithmetic for 18/18 synthetic equipment cases, including NPV, IRR and payback. Reference methods reviewed, textbook cost correlations absent from the routes, proposed model acceptance and qualified sign-off open. |
| Security and operations | Source findings remain open. No production security or recovery test was performed. |
| Commercial | Product and offer hypotheses documented. Paid pilot, margin, compliance and delivery approval open. |

## Review and acceptance checklist

- [ ] Owner confirms first buyer, report scope, commercial model and acceptance criteria.
- [ ] Engineering reviewer approves scope, units, sources, validity and independent cases.
- [ ] Data steward confirms quotation rights, licenses, cost versions and freshness.
- [ ] Maintainer confirms deployment SHA, staging behavior, dependency inventory, security and restore checks.
- [ ] Legal and tax advisers confirm applicable obligations, permissions and intended reliance.
- [ ] Documentation owner reviews links, traceability and limitations, then reviews the final documentation-only diff.

## Verification and change summary

Across both stages, verified local checkout and history, pinned source/routes/templates, public GET navigation, and textbook references and ranges. The second stage used the approved temporary dependencies to run all 18 synthetic local POST cases, including independent comparisons of NPV, IRR and both payback methods and four edge characterizations. It independently checked the proposed plant CAPEX/OPEX and finance fixture arithmetic. Links, CSV traceability and the proposed API YAML were checked. No checked-in test suite was present at the baseline. Staged/deployed POST, auth and payment, Gunicorn parity, mobile/assistive/printing, quote-backed correlation validation and actual commercial performance were outside the executed tests.

The [coverage matrix](../00-governance/DOCUMENTATION_COVERAGE.md) records 46 completed, 3 partial and 2 blocked requirement groups. The [documentation index](../../DOCUMENTATION_INDEX.md) links the full set. The reference PDF stays in the parent workspace. Final Git review shows 30 untracked documentation files and no tracked changes, commit, push, merge or deployment.

### Files added or updated in stage two

| Location | New | Updated |
| --- | --- | --- |
| Root | — | `CHANGELOG.md`, `DOCUMENTATION_INDEX.md`, `PLANS.md` |
| `docs/00-governance` | `DIRECTIVE_FILE_MAP.csv`, `DOCUMENTATION_COVERAGE.md` | `EVIDENCE_REGISTER.md`, `OPEN_QUESTIONS.md`, `PROJECT_GOVERNANCE.md`, `TRACEABILITY.csv` |
| `docs/02-product` | `PLATFORM_PATHWAY.md` | — |
| `docs/03-audit` | — | `LIVE_APPLICATION_AUDIT.md` |
| `docs/05-engineering` | `ENERGY_COST_SIGN_ANALYSIS.md`, `EQUIPMENT_REFERENCE_REVIEW.md` | `METHODOLOGY_AND_FORMULA_REGISTRY.md` |
| `docs/06-cost-economics` | `PLANT_ESTIMATION_REQUIREMENTS.md` | `INDIA_COST_INTELLIGENCE.md` |
| `docs/08-quality` | `EQUIPMENT_VALIDATION_CASES.csv`, `EQUIPMENT_VALIDATION_CASES.md` | `QUALITY_AND_RELEASE.md` |
| `docs/10-development` | — | `ROADMAP_AND_BACKLOG.md` |
| `docs/11-management` | `OWNER_DECISIONS_AND_SPRINT.md` | `HANDOVER.md` |
