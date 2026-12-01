# Repository discovery and current state

Document AUD-001 · v0.1 · Draft for technical review · 2026-11-29

Scope covers the pinned local source on `master`, which matched the public branch at review. Intended readers are the owner, engineers and developers. See [E-01 through E-06](../00-governance/EVIDENCE_REGISTER.md) for baseline and provenance. The deployment revision is open.

## Repository and architecture

| Area | Observed implementation |
| --- | --- |
| Entry points | `app.py` exports `app` to Gunicorn and has a direct debug-mode development entry point at lines 603–604. `render.yaml` declares a Python web service, free plan and installation from `requirements.txt`. |
| Backend | Flask routes and form handling in `app.py`. A thin public package interface in `tea_engine/__init__.py` exports CAPEX, energy and maintenance economics, cash flow, finance and unit conversion functions. |
| Frontend | Jinja HTML, shared CSS and vanilla JavaScript. Results load Plotly 2.35.2 from its CDN and render six charts from the server-supplied chart payload. |
| Dependencies | Flask ≥3.0, Gunicorn ≥21.2 and NumPy Financial ≥1.0.0. The pinned tree contains no lockfile or explicit Python version. Exact deployed versions and package advisories require an installed inventory. |
| Data and schema | No database or migration files in the pinned tree. Flask session fields carry project ID, name, description, capacity, CEPCI-labelled input and arrays of item/cost pairs. Print requests and mock messages reside in process memory. Calculation result dataclasses exist in memory per request. No durable project state, role model, tenant schema, or result history was found. |
| Quality and delivery | No automated tests, CI workflows, checked-in API specification, license file, project README or repository agent instructions in the pinned tree. These observations apply to this commit. Recent history includes restoration of NumPy Financial, refinement of form fields, and the valve power input update. |

```mermaid
flowchart LR
    Intake[Plant and material forms] --> Session[Flask session]
    Session --> Equipment[Equipment catalog and form]
    Equipment --> Routes[Flask calculation routes]
    Routes --> Units[Unit conversion]
    Routes --> Engine[CAPEX, energy, cash flow and finance]
    Engine --> Results[Jinja results and Plotly charts]
    Results --> Print[Simulated approval and browser print]
    Print --> Memory[Process-local requests and mailbox]
```

## Route and data inventory

| Source location in app.py | Contract and result |
| --- | --- |
| 48–88 | GET `/` and `/team` render public pages. GET/POST `/plant-specs` and `/material-balance` accept forms and redirect on save. GET `/equipment` renders equipment selection. |
| 92–114 | GET `/analysis/<eq_type>` renders one of 17 mapped equipment templates or the generic exchanger form. |
| 117–124 | POST `/calculate-purchase` reads a manual price and factor and returns a JSON price and bare-module total. |
| 126–240 | POST `/calculate` handles the exchanger. `_run_tea` builds parallel outputs for other equipment. Results are returned as HTML. |
| 242–447 | Seventeen equipment-specific POST handlers consume form data and call the shared economics helper. See the equipment matrix below. |
| 450–452 | GET `/net-capex` renders a placeholder. The server supplies no equipment records or estimate totals to it. |
| 455–488 | One-at-a-time purchase and utility-price sensitivity and a discount-rate sweep. |
| 500–600 | Print request and verification accept JSON/form; approval is a GET/POST page and the mock mailbox is JSON. This is simulated approval and browser printing. A commercial payment, entitlement, durable audit trail or account integration was not found. |

## Equipment calculations

Each form collects more descriptive fields than the calculation projection necessarily consumes. Every estimate route accepts an entered purchase price and bare-module factor. No equipment sizing or purchase-price correlation driven by those descriptive inputs was found.

| Equipment and POST suffix | Energy basis used by the estimator | Source |
| --- | --- | --- |
| Heat exchanger · `/calculate` | Entered thermal duty with conversion | app.py 126–220 |
| Distillation · `-distillation` | Sum of entered reboiler and condenser duties in kW | 242–256 |
| Pump · `-pump`, compressor · `-compressor` | Entered shaft power with conversion | 259–268, 291–300 |
| Vessel · `-vessel` | Raw optional duty with zero default. Vessel template supplies no duty input. | 271–278, analysis_vessel.html |
| Reactor · `-reactor`, dryer · `-dryer` | Entered thermal duty with conversion | 281–288, 342–349 |
| Valve · `-valve` | Pump power from flow, pressure drop and assumed efficiency | 303–329 |
| Knockout drum, adsorber, absorber · `-kod`, `-adsorber`, `-absorber` | Zero | 332–339, 352–369 |
| Blower, fan · `-blower`, `-fan` | Entered power with conversion or default kW | 372–393 |
| Thickener, clarifier, filter · `-thickener`, `-clarifier`, `-filter` | Zero. The thickener form collects rake power separately. | 396–423 |
| Centrifuge, mill · `-centrifuge`, `-mill` | Entered power with conversion or default kW | 426–447 |

## Feature inventory and gap

| ID | Current status | Product implication |
| --- | --- | --- |
| FEAT-0001 | Project intake and feed/product entry partially implemented. Financial model consumes neither stream data nor saved plant capacity or cost index. | Define a real design basis and estimate version. Require quote basis and location. |
| FEAT-0002 | Equipment catalog and individual results implemented in source. No flowsheet, chemical-property database, mass balance solver or energy balance solver found. | Reuse demonstrably correct form-to-calculation paths in a narrow pilot. |
| FEAT-0003 | Equipment-level CAPEX factors, annual energy/maintenance model, finance and sensitivity implemented in source. | Independent engineering checks and the savings-versus-consumption distinction are release gates. |
| FEAT-0004 | Net CAPEX is a screen stub. No plant equipment aggregation, full OPEX or equipment sizing solver found. | Gate plant-level reporting on a versioned list and reconciled totals. |
| FEAT-0005 | Simulated professor approval and browser print implemented in source. No real identity, payment, project access control, report entitlement or secure report delivery found. | Keep demo data synthetic. Commercial release needs durable workflow controls. |

## Defects, debt and security

| ID | Finding and evidence | Status and proposed disposition |
| --- | --- | --- |
| BUG-0001 | The OPEX engine maps all positive power or duty to savings. Valve pumping load and other consumed power reach this same engine. `tea_engine/opex.py` 27–30 and `app.py` 259–329. | Verified data flow. Critical for financial decision outputs. Separate positive expense from documented avoided cost. |
| BUG-0002 | Valve mass-flow units use multiplier-only conversion to cubic metres per second. Engineering validity requires a density basis. Molar flow displayed elsewhere also needs composition or a defined state. `tea_engine/units.py` 48–78. | Verified mass-flow defect. Validate supported units with independent dimensional cases. |
| BUG-0003 | Direct conversion lookups lack a structured validation response. Numeric parsing silently substitutes defaults for some invalid inputs. No finite/range guard precedes the analysis. `app.py` 29–45, 126–153 and `tea_engine/units.py` 57–93. | Static finding. Require finite values, supported units and valid physical/economic ranges. |
| BUG-0004 | Currency choices change presentation symbols without verifying or converting matching price bases. `app.py` 23–26, 146–150 and `tea_engine/units.py` 37–45. | Verified source behavior. Require a common currency and date, or explicit FX data and rebasing. |
| BUG-0005 | Material balance POST stores only names and cost arrays as zipped tuples. Its GET sends empty lists. `app.py` 71–83. | Verified persistence/display gap and misleading screen name. |
| DEBT-0001 | TEA orchestration is duplicated between exchanger handling and `_run_tea`. Several handlers pass placeholder exchanger-oriented report fields. | Unify the estimate boundary and typed result schema when approved. |
| DEBT-0002 | In-memory approval state and dependency ranges impede reproducibility and reliability across restarts or workers. | Add durable state and a pinned build plan after approval. |
| RISK-0001 | Source contains a hardcoded Flask signing secret. Print approval and mock mail routes lack verified authentication or project authorization. | Defensive static finding. Rotate signing material, restrict demo endpoints, verify sessions and access controls in isolated staging. Production configuration was not verified. |
| RISK-0002 | Chart delivery depends on a third-party script. Inline scripts and production headers, retention, backups and controls are unverified. | Review allowed sources, dependency provenance and production configuration before customer data. |

No application edits were made during the assessment. Review owners are the software maintainer, engineering lead and a security reviewer. See the [evidence register](../00-governance/EVIDENCE_REGISTER.md).

## Sprint 1 register update

| Finding | Sprint disposition |
| --- | --- |
| BUG-0001 · Purchased load credited as savings | Corrected locally. Distinct purchase/export activity and explicit baseline drive signed operating cash and reports. |
| BUG-0002 · Density-free valve flow | Corrected locally for incompressible liquids. Mass flow requires density, and electrical power requires the separate motor/drive efficiency. Compressible service and unrelated descriptive flow fields remain outside this model. |
| BUG-0003 · Invalid units, numeric defaults and ranges | Corrected for calculation-driving fields. Incomplete valid inputs yield unavailable results, and invalid submitted quantities or units yield an actionable 422. Detailed engineering validation of descriptive inputs remains future work. |
| BUG-0004 · Currency display and tariffs | Partially addressed. Inputs specify a common selected currency and unsupported tariff conversions are removed. Source currency/date, FX and procurement provenance remain open. |
| BUG-0005 · Material balance and persistence | Open under the plant design and estimate revision work. |
| DEBT-0001 · Duplicate orchestration and placeholder reports | Shared calculation and equipment-specific report input maps now used. |
| DEBT-0002 · In-memory approval, dependency pinning and production evidence | Open. Regression suite reuses the approved local versions. Durable approval, a deployment dependency snapshot and staging are deferred. |
| RISK-0001–0002 · Prototype report/approval security and commercial reliance | Open. Operational review and validated provenance remain release requirements. |

[Sprint outcomes](../11-management/SPRINT_1_HANDOVER.md)
