# Architecture and data design

Document ARC-001 · v0.1 · Proposed for maintainer and owner review · 2026-11-29

The current Flask/Jinja architecture, route contracts, session fields and engine dependencies are documented in the [repository discovery report](../03-audit/REPOSITORY_DISCOVERY.md). The current engine is synchronous and stateless, while approval state is process-local. A database, installed inventory, worker configuration and production topology were not observed.

## Target structure

```mermaid
flowchart LR
    Buyer[Customer or analyst] --> Web[Flask and Jinja access layer]
    Reviewer[Reviewer] --> Web
    Web --> Estimate[Estimate service and schemas]
    Estimate --> Calc[Pure engineering and finance modules]
    Estimate --> Data[(Project revisions and versioned inputs)]
    Estimate --> Review[Approval and report generation]
    Review --> Archive[(Private report artifacts and audit history)]
    Web --> Payment[Payment provider adapter when approved]
    Payment --> Data
```

ADR-0001 proposes keeping Flask and Jinja and extracting a typed service boundary around the engineering engine. Existing form investment and a modest pilot make this reversible. Evaluate a new stack only if measured requirements exceed controlled deployment options. ADR-0002 proposes a relational store for projects, memberships, approvals, versions and entitlements, with private object storage for approved PDFs and quotes. Evaluate data residency, retention, restore and projected costs before choosing providers. ADR-0003 proposes immutable input, formula and cost-data snapshots for reviewed estimates. Each new revision receives its own review. All ADRs are pending approval.

| Proposed entity | Key fields and ownership |
| --- | --- |
| Organization and membership | Organization ID, account ID, role and active status. Tenant scope derives from verified membership. |
| Project and design revision | Project ID, tenant, location, reference currency, schedule and scope. Versioned design revision stores basis, exclusions, units and intended use. |
| Equipment item | Design revision, item tag and family, attributes, input quantity/unit and approved source links. Unique tag within the revision. |
| Cost datum and formula version | Source rights, location, validity, range, currency and approval. Immutable model version and engine release reference. |
| Estimate and cost line | Design revision, input digest, engine version, frozen data versions, line scope and output units, uncertainty and reconciliation. |
| Review and report | Reviewer role and evidence, immutable decision timestamp, estimate ID, report digest and artifact reference. |
| Order and entitlement | Project, report revision, status, provider reference and idempotency key. Grant only after approved state transition. Audit access and revocation. |

Normalize validated inputs once at the service boundary. Reject unsupported unit families and report field errors without exposing internals. Persist result and version links in one transaction. Make job retries idempotent and scope-check all reads and mutations server-side. Verify semantic role boundaries for customer, analyst, reviewer, data steward and administrator. Separate approval and entitlement. A reviewer approves engineering results and a commercial settlement grants scoped access. Avoid treating a project identifier as authorization.

The existing forms use application-encoded form posts with HTML responses, apart from the price helper and simulated approval JSON. Formalize exact per-family field contracts before implementation. Browser compatibility requires preserving supported routes or explicitly migrating all templates. The proposed YAML contract covers the core pilot entry points for requirements review. [Pilot contract](pilot-api.yaml)
