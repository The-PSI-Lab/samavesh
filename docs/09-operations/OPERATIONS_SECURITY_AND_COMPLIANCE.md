# Operations, security and compliance

Document OPS-001 · v0.1 · Proposed for operations and specialist review · 2026-11-29

Current source declares Render free plan and Gunicorn. Public startup delay was observed. Runtime dependencies are minimum-version ranges and service settings are unverified. Print approval uses process-local state and simulated mail. There is no committed runbook, infrastructure service inventory, CI or recovery evidence. See [repository discovery](../03-audit/REPOSITORY_DISCOVERY.md) and [live audit](../03-audit/LIVE_APPLICATION_AUDIT.md).

## Development and deployment

Use the actual checkout and record its revision and uncommitted changes. The current dependency manifest is `requirements.txt`. In an approved isolated developer environment install it inside a virtual environment, run the configured `gunicorn app:app` on a supported Unix environment and use the Flask development entry point only on a private development loopback. Use synthetic data. Document the Python version and resolved dependency inventory from that environment. No packages or deployment settings were changed during this audit.

Proposed environments are local, isolated staging and production. Build once for staging and production from a recorded runtime/version and reviewed commit. CI should run the [release gates](../08-quality/QUALITY_AND_RELEASE.md), validate dependency provenance, reference tests and release metadata. The operator verifies staging smoke, version and rollback readiness before explicit deployment approval. Deploy only an approved artifact. Verify public liveness and key read paths. When DB migrations are introduced, verify recoverability and mixed-version behavior before release.

## Security, privacy and resilience

| Control | Owner and acceptance |
| --- | --- |
| Identity and authorizations | Maintainer enforces roles and tenant scope on every project, estimate and report. Verify session expiration, cookie attributes, CSRF protections, access on account removal and audit events. Eliminate exposure of simulated customer or approval data. |
| Secret and dependency lifecycle | Operations replaces source-embedded signing material with environment-provided secrets and a documented rotation policy. Record resolved runtime and CDN assets, then review advisories and release updates regularly. |
| Data protection and retention | Data steward classifies project specs, quotes, contacts and payment identifiers. Minimize collection and set approved retention by record type, including exports, backups and logs. Provide access correction, deletion workflow, legal holds and vendor review where applicable. Privacy counsel checks applicable duties and dates. [MeitY DPDP Rules](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digital-Personal-Data-Protection-Rules-2025686cadad39.pdf) |
| Availability and recovery | Operations measures cold start, request latency, calculation failures, queue age after introduction and download errors. Agree SLO, RPO and RTO with the owner. Encrypt backups and restore database and report artifacts to staging. Compare hashes and permissions and record actual recovery times. |
| Incident response | Assign incident lead and contacts. Contain access, preserve minimal evidence, assess scope and obligations, restore verified service and document corrective action. Counsel determines any notices and deadlines. Audit log access and avoid copying confidential data into incident chats. |
| Payment and delivery | Use provider-hosted payment, verified settlement and idempotency. Reconcile amount, currency and expected report before issuing revocable time-bounded access. Define handling of chargebacks, refunds, revisions and approval withdrawal. Use manual report delivery for approved concierge pilots as an interim workflow. |

Specialist review should cover Indian GST and invoices, import and input-credit treatment, privacy obligations, environmental and state permitting, professional qualifications/coverage and contract liability. The estimate product cannot certify design or statutory compliance. Confirm repository/IP ownership, third-party code and assets, engineering reference usage rights and dataset redistribution rights. The pinned repository has no license file. Obtain permission before including proprietary textbook or customer material in public docs. [CBIC](https://cbic-gst.gov.in/gst-goods-services-rates.html) · [PARIVESH](https://cpc.parivesh.nic.in/)
