# Project charter and documentation governance

Document GOV-005 · v0.1 · Draft for owner review · 2026-11-29

SAMAVESH is an early Indian chemical plant engineering and economics prototype. Its confirmed objectives are a commercial engineering platform, internal cost estimation and consultancy/feasibility services. Pay per report or project is the primary revenue model. The long-term platform vision includes engineering design, utility, cost, finance, environment and optimization. Prototype boundaries are evidenced in the [repository discovery](../03-audit/REPOSITORY_DISCOVERY.md).

This audit uses the pinned commit to describe implementation, browser observations to describe the live site, the supplied fourth edition for candidate engineering references, and owner decisions for approved scope. Independent reference cases and engineer sign-off govern validation. When these sources diverge, record the discrepancy and its impact. Citation to the textbook alone does not certify a commercial estimate.

Label each material observation verified, observed without independent validation, inferred, partially implemented, missing or defective. Mark future work proposed and explicitly state whether it requires clarification, engineering validation or business approval. Keep the shared evidence register as the locator for current behavior, gap analyses and proposed work.

Use stable identifiers from the business requirement to the development task. Markdown provides the narrative and Mermaid diagrams. YAML documents proposed contracts. The CSV below is the cross-document traceability register. Record a document ID, revision, status, scope, material evidence, assumptions, limitations, risks and approver where applicable. Record any future accepted revisions in the changelog.

| Decision | Status | Impact |
| --- | --- | --- |
| DEC-0001 · India and project/report pricing | Owner confirmed | Governs localization and commercial requirements. |
| DEC-0002 · Audit scope | Owner confirmed | Documentation edits, non-destructive discovery and no deployment. |
| DEC-0003 · Initial scope and buyer | Proposed | Engineer-reviewed equipment-level screening for a plant engineering team. Needs owner validation. |
| DEC-0004 · Estimate class and sign-off | Pending | Approve method, class eligibility and reliance after data and engineering review. |
| DEC-0005 · Target architecture and storage | Proposed | Flask/Jinja plus relational versioned estimates and private artifacts. Requires operational review. |

| Assumption | Impact and validation |
| --- | --- |
| A-01 · Quotations and site tariffs can be obtained with permission | Required to localize the pilot. Confirm against customer/vendor arrangements. |
| A-02 · A reviewer can bound one equipment family | Required to approve the MVP. Determine available data and specialist time. |
| A-03 · Public baseline approximates today's deployed screens | Confirmed for observed screen families only. Get deployment metadata and stage route comparisons. |

| Term | Meaning in these documents |
| --- | --- |
| TEA | Techno-economic analysis. |
| CAPEX, OPEX | Capital expenditure and operating expenditure. |
| FCI, TCI | Fixed capital investment and total capital investment. Reviewed scope must accompany both. |
| CEPCI | Chemical Engineering Plant Cost Index. Existing UI field has no observed route into costing. |
| NPV, IRR | Net present value and internal rate of return. |
| Estimate class | Maturity classification for a defined estimate according to an approved framework and applicable scope. |
| Cost basis | Source, base date, location, currency, price scope and adjustment record. |

See [open questions](OPEN_QUESTIONS.md) for unresolved inputs and [traceability](TRACEABILITY.csv) for requirement mapping.

The owner authorized the documentation-only baseline commit and scoped local Sprint 1 work. DEC-0013 through DEC-0017 record the local engineering and architecture choices for that sprint. The authorization leaves independent engineering approval, commercial rights and publication decisions open. [Sprint methodology](../05-engineering/SPRINT_1_METHODOLOGY.md)
