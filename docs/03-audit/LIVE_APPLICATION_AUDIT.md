# Live application and deployment comparison

Document AUD-002 · v0.1 · Partial runtime verification · 2026-11-29

Public browser navigation followed the Render cold-start page. The app loaded on the same URL. The shell DNS error and web fetch failure were tool-specific. No forms were submitted. No accounts, transactions, customer projects or demo approval requests were created.

| Screen | Browser observation | Pinned source comparison |
| --- | --- | --- |
| [Landing](https://samavesh-u3st.onrender.com/) and [team](https://samavesh-u3st.onrender.com/team) | Prototype landing and staff page reachable. Landing advertises sustainability, unified flowsheet, mass/energy and report validation. | Navigation matches E-03. Source inspection did not find a flowsheet engine, environmental model or independent validation workflow behind this positioning. |
| [Plant specifications](https://samavesh-u3st.onrender.com/plant-specs) | Project details and CEPCI control visible. | Template fields match. Form persistence and validation not exercised live. |
| [Material balance](https://samavesh-u3st.onrender.com/material-balance) | Feed and product inputs, cost in USD/kg and add/remove controls. | Source stores names/prices. The UI presents a material balance heading without a calculation backend or component flow inputs. |
| [Equipment](https://samavesh-u3st.onrender.com/equipment) and forms | All 18 catalog links resolved to distinct analysis pages. The valve form shows flow, ΔP and pump efficiency. | Screen inventory matches the pinned catalog. Valve fields are consistent with the remote head. This does not establish the deployed revision or calculation behavior. |
| [Net CAPEX](https://samavesh-u3st.onrender.com/net-capex) | Placeholder text says costs will accumulate. | Matches the source stub. |
| Results, approval, print | Result and print workflows are described in the repository. | Calculation responses, chart rendering, printing, production handling of errors and mock approval were excluded from live submissions. |
| Identity and commercial workflows | Public navigation displayed no registration, login or checkout. | Pinned source contains no identity or checkout integration. Production services outside the observed paths are unknown. |

## UI quality and trust

Some form labels have no explicit programmatic link to the neighboring input, evidenced by the plant intake accessibility tree and templates. Add associated labels, described units and inline errors with focus management. Review keyboard operation, contrast and reading order. The CSS defines several responsive breakpoints and print rules. Mobile behavior, assistive technology conformance and print layout remain unverified. Distinguish inputs, calculated outputs and ignored descriptive fields. Set expectations about cold start and make the prototype scope visible on the landing page, especially before users supply confidential plant data.

Proposed design uses one repeatable step layout with semantic field groups, units adjacent to numeric fields, error summaries, source/date controls and a results template showing current revision and review status. Use readable tabular fallbacks for charts. Proposed flow is intake → quote and utility evidence → scope check → draft estimate → reviewer → approved report. See the [report requirements](../02-product/PRODUCT_REQUIREMENTS_AND_MVP.md).

Remaining live checks need a staging environment approved for synthetic submissions and a deployment revision supplied through Render metadata. Exercise valid/invalid inputs, report access and printing, desktop and mobile layouts and accessibility there. No production defect reproduction or intrusive security testing was attempted.

## Proposed screen specification

| Step | Primary components and states | Acceptance |
| --- | --- | --- |
| Project and design basis | Header with project/revision status, scoped fields, unit selector, evidence link, error summary and save/draft action. | Focus reaches the first error. Data survives a validation correction. Units and field labels remain readable on a narrow viewport. |
| Quote and utility input | Repeating cost lines with quantity, source date, currency and inclusion state. Utility controls identify carrier and standalone/baseline scenario. | A missing rate shows an incomplete state. Explicit zero requires a valid scope rationale. Compare gross base and proposed cost separately. |
| Estimate and review | Reconciled totals, exclusions, table fallbacks, approach/limitations and reviewer comments with version stamp. | An inaccessible or superseded revision has a clear state. Approval freezes inputs and rendering. |
| Report and delivery | Print-ready summary, methodology and scoped tables with aligned amounts and repeated table headers on later pages. | Readable print/mobile output, no clipped signed values and clear current review state. |

Use shared semantic labels, field groups and error summaries across forms. Non-publishing UI and print QA remain open. [Report requirements](../02-product/PRODUCT_REQUIREMENTS_AND_MVP.md#report-specification)
