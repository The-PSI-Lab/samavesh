# Equipment screening and the platform pathway

PRD-002 · v0.2 · Proposal for founder, reviewers and maintainers · 2026-11-29

Start with a reviewed, single-family screening report as a bounded deliverable. A shell-and-tube exchanger is a candidate because the form and Seider reference both exist and independent energy and cost input checks can be scoped. The textbook is the only confirmed cost reference, and commercial permission to use its cost data and coefficients is unresolved. Proceed with synthetic internal cases now. A customer pilot requires an independently supported price basis with permission, a qualified reviewer and approved reliance terms. The same constraints apply to a quotation-led approach when customer or vendor permission is unavailable.

The report tests willingness to pay for clearly sourced decisions before investing in project-wide engineering. Avoid public accuracy or design claims. Define named scope, versioned cost assumptions, transparent inputs, confidence notes, explicit exclusions and separately disclosed review status. Keep preliminary automated screens and reviewed deliverables distinct. Support return visits by issuing revision comparisons using the original design and quote basis. Track response and review time, revision acceptance, gross margin, repeat requests, permissions and failed data intake before automating sales or extending scope. Current alternatives range from purchased engineering estimates to modeling tools and internal workbooks. Adoption depends on trust, price freshness, liability terms, support burden and fit with established customer workflows.

## Sequencing and reuse

1. **Validation and internal use.** Capture dimensioned inputs, project/site metadata, source and assumption revisions, tariff semantics, evidence, and numeric checks. Use synthetic values while rights are resolved.
2. **Reviewed equipment report.** Use approved methods for a single clearly scoped family and customer type. Pilot pay per report with a stated revision policy, measured delivery margin and human review.
3. **Plant-level estimation.** Extend the same project, quote, utility and calculation line schemas to a scoped bill of equipment and plant CAPEX/OPEX, with scenario and financial reconciliation. Gate on proof of sufficient item and site data, repeat use and validated totals.
4. **Engineering platform.** Introduce supported properties, stream and unit models, mass/energy closure and flowsheets. Reuse estimate/approval provenance, bounds, scenario IDs and known unit definitions. Validate each family and integrate equipment sizing from the source design. Advance environmental and optimization capabilities only after reliable baseline engineering and approved data.

Full simulation at entry would require thermodynamic model selection and data rights, numerical convergence, many independent cases and more engineering support before testing the paying customer's need. Report-first also has a limit. Manual review can mask implementation gaps and become expensive. Keep the core values structured, and revisit expansion once a controlled pilot demonstrates sustainable review effort and project-level demand. The founder approves success thresholds after baseline measurement.

## Module dependencies and commercial importance

This adds engineering/data prerequisites, software integration and principal risk to the [25-module inventory](PRODUCT_REQUIREMENTS_AND_MVP.md#product-portfolio-and-release-sequencing), which carries status, value, audience, phase, effort and acceptance. Core means necessary for a scoped first offer. Expansion means plant economics. Platform means advanced capability.

| Module | Importance | Engineering and data dependency | Software dependency and main risk |
| --- | --- | --- | --- |
| Project management | Core | Site, owner, estimate purpose | Membership and immutable revisions. Cross-tenant data access. |
| Design basis | Core | Capacity, calendar, conditions, boundaries | Typed project schema. Incomplete or incompatible basis. |
| Chemical properties | Platform | Licensed property method, limits, species and states | Versioned data and property services. Extrapolation. |
| Flowsheet builder | Platform | Approved stream and unit definitions | Graph editor/model and serializer. Topology consistency. |
| Material balance | Platform | Species, flow, reaction and split basis | Solver and convergence diagnostics. False closure. |
| Energy balance | Platform | State, enthalpy, utilities and energy boundary | Property service and solver. Missed phase/change terms. |
| Unit operations | Expansion | Family data, operating domain and cases | Pure namespaced model functions. Cross-family misuse. |
| Sizing and selection | Expansion | Service conditions, criteria and manufacturer data | Verified operation model and design revision. False design assurance. |
| Equipment costing | Core | Scope, cost rights and reference adjustment basis | Quote and model registry. Stale or wrong price basis. |
| CAPEX | Core then expansion | Scope inclusion, quantities, install and site factors | Independent line aggregation. Double counting. |
| OPEX | Core then expansion | Purchased vs avoided utility, rates and calendar | Carrier model and schedule. False benefit or omitted load. |
| Utility engineering | Expansion | Metered boundaries, hot/cold services and conversions | Utility network schema and aggregation. Double attribution. |
| Financial feasibility | Expansion | Timing, revenue, CAPEX/OPEX, tax and uncertainty | Finance engine and revision dependencies. Unsupported returns. |
| Environmental engineering | Platform | Inventories, permitted methods and regulation | Specialist model registry. Misapplied jurisdiction. |
| Industrial safety and compliance | Platform | Qualified review and scope boundaries | Content versioning and approval. Reliance on stale guidance. |
| Scenario/sensitivity | Core | Normalized baseline, drivers and admissible ranges | Immutable scenario comparison. Mixing revisions. |
| Plant optimization | Platform | Validated plant model, constraints and baseline | Solver and objective checks. Infeasible or invalid recommendation. |
| Reporting | Core | Complete reviewed evidence and licensed export fields | Template and access-controlled artifacts. Mismatched revisions. |
| Payments and entitlement | Core manually, expansion automated | Approved price/tax/settlement and delivery policy | Idempotent order and entitlement. Wrong access or refunds. |
| Cost-data administration | Core | Rights, origin, date, owner, refresh and provenance | Versioned data and review. Unauthorized redistribution. |
| Formula administration | Core | Source, units, range and signed cases | Version registry and validation gates. Unreviewed method changes. |
| Engineering review | Core | Qualifications, independence and validity scope | Role-separated approvals and replayable history. Wrong revision signed. |
| Enterprise collaboration | Platform | Data boundaries, teams and permitted sharing | Tenant roles and audit. Excess privileges. |
| Supplier quotations | Expansion | Comparable units, terms and permissions | Controlled intake/storage and normalization. Apples-to-oranges scope. |
| Benchmarking | Platform | Licensed comparable observations and uncertainty | Aggregation and access restrictions. Reidentification or unsupported claims. |
