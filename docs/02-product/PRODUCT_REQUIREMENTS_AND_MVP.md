# Product requirements and MVP

Document PRD-001 · v0.1 · Proposed for owner and engineering review · 2026-11-29

Propose an engineer-reviewed equipment screening report for an existing Indian plant. Limit the pilot to a quoted exchanger or another single equipment family the reviewer can benchmark. Collect known duty or observed utility changes and scoped quotes. Report a localized capital indication and explicit utility scenarios after the sign and tariff issues are resolved. Defer full simulation, project feasibility, and automated sales until the evidence and controls support them. The first family and buyer are owner decisions.

## Journeys and software requirements

| Requirement | Journey and acceptance |
| --- | --- |
| PR-0001 · Scope intake, FR-0001 | Customer or analyst records project ID, site, equipment service, intended use, capacity, design conditions, units and exclusions. Required values are explicit and invalid values yield field errors. Reviewer identifies any unverified inputs. |
| PR-0002 · Document estimate basis, FR-0002 | Analyst links a permitted quote/cost dataset version, source date, currency, location, tariff and units to a frozen estimate. Entered values and approved calculations reproduce the report totals. |
| PR-0003 · Review and compare, FR-0003 | Analyst can compare approved scenario assumptions, with consumption, savings and maintenance labeled separately. Named reviewer approves the exact revision and can request corrections or record exclusions. |
| PR-0004 · Deliver a report, FR-0004 | Authorized customer receives only the approved revision for the agreed report charge. Revisions are versioned. Payment and approval status can be reconciled before automated delivery. |
| PR-0005 · Operate responsibly, NFR-0001–0003 | Project access is enforced server-side. Exports reproduce versions. Restore is tested and sensitive inputs stay out of logs. Pre-agreed response time and readability targets use measured staging evidence. |

## Product portfolio and release sequencing

Status applies to the pinned prototype. Complexity is relative and subject to discovery. Pilot = initial scoped release. Project = later project economics. Platform = advanced work.

| Module | Status and primary value | Proposed phase, complexity and acceptance |
| --- | --- | --- |
| Project management | Partial session intake for analyst | Pilot · Medium · Durable revision and authorization |
| Plant design basis | Partial form for plant engineer | Pilot · Medium · Conditions, site, utility, sources and scope retained |
| Chemical properties database | Missing for process engineer | Platform · High · Licensed models and reference cases |
| Process flowsheet builder | Missing for process engineer | Platform · High · Versioned connected flowsheet with sample imports |
| Material balance engine | Missing for process engineer | Platform · High · Species closure and recycle convergence cases |
| Energy balance engine | Missing for process engineer | Platform · High · Reference enthalpy and duty closure |
| Unit operation calculations | Partial valve power and entered duties | Project · High · Approved ranges and reference operating points |
| Equipment sizing and selection | Forms only for plant engineer | Project · High · Size/service validation of a supported family |
| Equipment cost estimation | Entered prices/factors for estimator | Pilot · Medium · Scope- and date-matched quote or approved basis |
| CAPEX estimation | Partial equipment-level costs | Pilot · Medium · Explained individual totals and exclusions. Project aggregation later. |
| OPEX estimation | Partial energy/maintenance for plant manager | Pilot · Medium · Carrier and sign validated. Full categories later. |
| Utility engineering | Partial conversions for plant engineer | Project · High · Approved heat/electricity/steam and tariff bases |
| Financial feasibility | Simplified measures for sponsor | Project · High · Tax, timing and cash flow verified for supported use |
| Environmental engineering | Missing for project developer | Platform · High · Qualified emissions and waste methodology |
| Industrial safety and compliance | Missing for plant and reviewer | Platform · High · Specialist-approved jurisdiction and limitations |
| Scenario and sensitivity | Partial single-driver sweeps | Pilot · Medium · Frozen baseline and explicit assumptions |
| Existing plant optimization | Missing optimization engine | Platform · High · Verified baseline and contrast with approved options |
| Project reporting | Browser print demo | Pilot · Medium · Versioned, reproducible evidence and approval |
| Payment and report entitlements | Missing for buyer | Pilot manual reconciliation, automation later · High · Access follows approved version and settlement rules |
| Cost-data administration | Missing for estimator | Pilot · Medium · Scoped versions, rights, freshness and review |
| Engineering formula administration | Missing for reviewer | Pilot controlled registry, tooling later · Medium · Immutable formula identifiers used |
| Engineering review and approval | Simulated professor approval | Pilot · Medium · Named reviewer and immutable record of decisions |
| Enterprise collaboration | Missing for EPC | Platform · High · Verified tenant and role isolation |
| Supplier quotation management | Manual amount input | Project · Medium · Comparable payload and controlled attachments |
| Industrial benchmarking | Missing for analysts | Platform · High · Comparable anonymized data with express permission |

Release dependencies are tracked in the [roadmap](../10-development/ROADMAP_AND_BACKLOG.md). Heat/utility assumptions and cost scope depend on the [engineering registry](../05-engineering/METHODOLOGY_AND_FORMULA_REGISTRY.md) and [India cost intelligence](../06-cost-economics/INDIA_COST_INTELLIGENCE.md).

## Report specification

Put outcome, intended use and review status on the first page. Include project and revision IDs, design basis, equipment specifications, input source/unit summaries, estimate basis/date/currency/location, cost inclusions and exclusions, CAPEX and supported OPEX breakdown, applicable financial results, scenario assumptions and uncertainty. Include formula/dataset version, reviewer and exact status including preliminary or engineer-reviewed. Make limitations legible in print. Reconcile table/chart totals. Page-break tests must keep headings and related sections together. Customer and reviewer verify the delivered version and specialist-approved reliance wording. [Report release gates](../08-quality/QUALITY_AND_RELEASE.md)
