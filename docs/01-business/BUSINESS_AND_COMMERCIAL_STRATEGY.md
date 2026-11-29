# Business and commercial strategy

Document BUS-001 · v0.1 · Proposed for founder review · 2026-11-29

Scope covers India-first positioning, buyer discovery, report offers, monetization and unit economics. Readers are the founder, engineering lead and prospective pilot lead. Owner-confirmed objectives are commercial software, internal estimation, and consultancy or feasibility services. Revenue is pay per project or report. Buyer demand, pricing and conversion remain hypotheses. See [E-09](../00-governance/EVIDENCE_REGISTER.md).

## Buyers, problems and alternatives

| Segment and buyer | Job to be done | Evidence to seek |
| --- | --- | --- |
| Existing plant and plant engineering manager | Compare a replacement or energy improvement before committing engineering time. | Quote and tariff availability, turnaround expectations, who can approve a screening study. Proposed first buyer. |
| Entrepreneur or industrial project developer | Establish a defensible initial budget and identify missing engineering inputs. | Scope maturity and realistic tolerance for a partial estimate. |
| Process engineer or engineering consultant | Recheck assumptions, quote bases and scenario differences for a client. | Repeatability, review requirements and appetite for branded deliverables. |
| EPC estimator | Compare supplier quotations and build scope from equipment-level costs. | Dataset rights, take-off consistency, integration and controls. |
| Investor or financial institution | Assess capital and operating exposure and challenge assumptions. | Independent review and permitted reliance. Defer decision-grade reports until full scope and validation. |
| Academic and research users | Teach or compare methods using reproducible cases. | Licensing and support intensity. Treat as a separate offer. |

Aspen Process Economic Analyzer directly overlaps in conceptual CAPEX, OPEX and cash-flow comparison. CHEMCAD is an adjacent process simulation suite with unit-operation costing. Consultants, EPC estimates, vendor quotes and internal spreadsheets are buyer alternatives. A report-first offer could compete on local quote provenance, turnaround and explicit scope review. Competitive advantage, demand and willingness to pay require interviews and paid pilot evidence. [Aspen Process Economic Analyzer](https://www.aspentech.com/en/products/engineering/aspen-process-economic-analyzer) · [CHEMCAD training material](https://www.chemstations.com/content/CHEMCAD_Essentials_example_book_2021.pdf)

## Report catalogue and pricing hypotheses

Assume prices exclude tax and payment processing is modeled separately. This table proposes offer structures only.

| Offer and buyer | Input, output and customer value | Delivery cost, price and release conditions |
| --- | --- | --- |
| Equipment screening · Plant or consultant | Quote, defined scope and utility usage → item-level installed-cost indication, exclusions and sensitivities for a purchase decision. | Analyst plus review time and cost data. Test fixed per report with revisions separately scoped. Release first after engineering and delivery gates. |
| Plant preliminary estimate · Developer | Scoped equipment list, installation basis and location → concept capital range and missing data list. | Additional reconciliation and quote normalization. Test fixed price by equipment-count band. Requires durable item aggregation and reviewer-approved boundaries. |
| Detailed project cost · EPC or sponsor | Defined quantities, vendor bids and contractor rates → scope-based capital estimate and reconciliation. | Specialist labour and data-intensive. Quote per scope. Requires quantity take-offs, project definition and contract review. |
| Techno-economic feasibility · Sponsor or investor | Design basis, production, utility, cost and finance assumptions → cash flow and risk scenarios. | Review by process and finance specialists. Milestone-priced report. Requires approved plant and finance modules and defined reliance. |
| Equipment sizing and costing · Engineer | Duty, materials and design constraints → reviewed sizing and priced options. | Design review and vendor inputs. Quote by equipment family. Requires a validated sizing model and professional limits. |
| Expansion study · Plant | Existing baseline, tie-ins and operating constraints → incremental costs and shutdown assumptions. | Site engineering and comparison work. Quote per project. Requires customer-approved baseline and scope. |
| OPEX analysis · Plant manager | Metered or calculated utility/feed rates and actual tariffs → cost drivers and options. | Data normalization and energy review. Test fixed scope bands after sign and carrier validation. |
| Scenario comparison · Consultant | Stable baseline and approved alternative inputs → traceable comparison table. | Incremental reviewer time. Charge per materially revised scenario or include a defined allowance. Requires frozen estimate revisions. |
| Engineer-reviewed or consultancy-assisted · Sponsor | Approved inputs plus specialist review → signed scope and report with documented decisions. | Reviewer hours, possible site work and liability review. Price against scope and review effort. Named reviewer and controlled delivery required. |

Before quoting, agree intended use, number of scenarios and revisions, input responsibilities, confidentiality, quote validity, delivery and refund terms. Legal review should determine licensing, IP ownership, confidentiality promises, liability limits and professionals permitted to sign. Credits or prepaid project bundles can be tested for repeat buyers. Enterprise arrangements may cover higher support and data needs. Both preserve a project/report charge basis.

## Driver model and go to market

- Reports per period = active buyers × projects/buyer × reports/project. Net revenue = reports × realized report price less refunds and discounts. Segment by offer.
- Direct delivery cost = payment fee + metered hosting + analyst effort + reviewer effort + support + variable data license + rework. Gross margin = (net revenue − direct delivery costs) ÷ net revenue. Contribution = net revenue less variable costs and attributable selling expense. Prevent double counting support, payment and data costs.
- Acquisition cost = attributable acquisition spend ÷ newly acquired paying buyers. Break-even monthly reports = monthly fixed operating costs ÷ positive contribution per report. Model working cash from payment timing, tax remittance, data expenses, cloud, payroll/review and refunds. Vary report volume, realized price, review hours, rework and quote cost in downside/base/upside cases. No inputs have been measured yet.
- Recruit existing plant teams and consultants through owner-approved relationships. Start with an intake interview and a manually reviewed example. Record input completion, turnaround, review minutes, acceptance with rework, conversion to paid pilot, margin and repeat requests. Move from manual service to product delivery after repeatable data quality and acceptance.

| Business requirement | Outcome and gate |
| --- | --- |
| BR-0001 · Sell scoped report work | Customer and reviewer agree scope and actual intended use. Each report ties to a specific project and revision. |
| BR-0002 · Reuse the workflow internally | Each calculation and quote can be reproduced without rereading source. Restore and review evidence required. |
| BR-0003 · Support consultancy | Review approval, limitations and authorized delivery recorded. |
| BR-0004 · Protect margin and confidentiality | Pilot captures actual cost-to-serve. Commercial terms and source/customer data rights cleared. |

RISK-0003 is reliance on premature estimates. RISK-0004 is nontransferable or stale pricing data. RISK-0005 is unprofitable human review and rework. Owners are the engineering reviewer, data steward and founder respectively. Release requires measured pilot economics, independently checked methods, quote permissions and legal and operational sign-off. [Product pilot scope](../02-product/PRODUCT_REQUIREMENTS_AND_MVP.md) · [Cost strategy](../06-cost-economics/INDIA_COST_INTELLIGENCE.md)
