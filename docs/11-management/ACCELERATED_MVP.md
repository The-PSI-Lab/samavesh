# Accelerated MVP checkpoint

MGT-004 · v0.1 · 2026-12-01 · Local screening MVP

## Run locally

From the checkout with the existing virtual environment:

```powershell
$env:SAMAVESH_LOCAL_PROJECTS = "1"
& ".venv\Scripts\python.exe" -m flask --app app run --host 127.0.0.1 --port 5000
```

Open `http://127.0.0.1:5000/projects/` or follow the equipment page's existing Net CAPEX link. Use **Open a synthetic demo project** to exercise the complete workflow. SQLite is stored in the ignored Flask instance directory. Each edit saves a new revision with inputs, calculated results and method version. The report is a self-contained HTML download with a cash-flow and sensitivity chart. It can be printed to PDF using the browser. The project workspace is opt-in and local-only. It has no multi-user permission, retention or formal approval workflow.

## Minimum equipment-to-plant workflow

1. Set a project, currency/year, location, capacity, hours, basis and balance reference.
2. Enter equipment tags, areas, scoped costs, sizing provenance and quantity. Use vendor or independently calculated dimensions. Pick quoted or user-supplied cost and state whether installation is included.
3. Add nonoverlapping ISBL/OSBL capital and unique annual operating cost lines. Use separate purchase and export lines and record shared services once. Approved users supply any index ratios, FX or geographic adjustments with documentation. The model applies those factors and contains no market data or India factor.
4. Enter financial assumptions and review totals before downloading that revision. Capital draws are equal during construction, working capital is entered separately, charged before operation and recovered at closure, and depreciation is straight-line over operating life. Tax applies only to positive taxable operating margin, and specified residual is after tax. The model uses an unlevered, real or flat nominal cash-flow basis with a single operating level. Negative or ambiguous return metrics are shown as applicable or unavailable. The minimum selling price solves for zero NPV under the assumed operating profile.

Estimate scope is explicit, so omitted line items remain the preparer's review responsibility. Unique IDs protect against repeated IDs and tagged line items overlapping an installed package. Duplicate physical scope under different IDs cannot be inferred. Unlike an integrated simulator, annual cost quantities and phase/site details are supplied by the preparer. User-supplied factors are not verified FX or index feeds.

## Sizing and costing sequence

| Priority | Next supported scope | Gate |
| --- | --- | --- |
| 1 · Pumps and heat exchangers | Confirm pump measured duty/efficiencies and use the new single-phase counterflow area screen where applicable. Preserve external equipment sizing and price provenance. | Pump curves, NPSH and service approval, or exchanger U, temperatures and duty supplied by a reviewer. |
| 2 · Vessels and compressors | Use external mechanical design and verified vendor packages as initial price basis. | Approved mechanical code, service, construction/driver and size ranges. |
| 3 · Reactors and distillation | Record externally established duties, internals, design pressure/temperature, geometry and cost scope. | Approved kinetics, phase behavior, safeguards and internals/utility basis before automatic design methods. |
| 4 · Remaining families | Reuse the same project, source and validation structure for external/vendor sizing. | Family-specific engineering reference, validity ranges, coefficients and independent case data. |

The exchanger area screen uses the two positive terminal differences for true counterflow and `A = Q / (U × LMTD)`, with design duty and U supplied independently. Equal differences use their common value. It excludes phase change, multipass correction and mechanical design. Design duty is separate from purchased energy. [DOE Mechanical Science Handbook, ME-02 equations 2-1 and 2-2](https://www.energy.gov/documents/doe-hdbk-1018-93vol1#page=75)

The supplied fourth-edition Seider purchase-cost methods, historical base year and applicability limits were mapped in the [equipment reference review](../05-engineering/EQUIPMENT_REFERENCE_REVIEW.md). Proprietary coefficients and automatic reference pricing stay gated until rights, applicable units and ranges, and independent measurements are established. Use owner-authorized vendor or user costs in the meantime. Capacity scaling remains gated on a documented family-specific model.

## Decisions and verification

Owner and qualified engineers need to approve a pilot data package and permitted-use terms, assigned reviewer, family-specific tolerances and suitability claims, and an authorized staging route. Document the first supported correlation and estimate class separately after ownership and engineering approval. Approve any later production release explicitly.

All 24 automated tests passed, covering equipment routes and synthetic Pilots A/B/C, project revision and report consistency, input validation, cost overlap and the financial cash schedule. A loopback HTTP smoke check passed with an isolated temporary database. A desktop browser check opened the synthetic project and its summary, verified the brownfield input toggle, and submitted a greenfield equipment calculation to verify the simplified operating-cost table. Download reconciliation was checked in Flask. Mobile layout and print verification remain release checks. No external spend or production work took place. [Industrial validation plan](../08-quality/INDUSTRIAL_VALIDATION.md)
