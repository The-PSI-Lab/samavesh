# SAMAVESH

SAMAVESH is a development-stage plant-level techno-economic analysis workspace. It supports local project revisions, equipment schedules, CAPEX and OPEX aggregation, product revenue, discounted cash flow, sensitivity analysis and HTML TEA reports. Equipment sizes and duties come from engineering or vendor inputs. Industrial validation and commercial certification remain open.

## Install and run locally

From the repository root in PowerShell with Python 3.11:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SAMAVESH_LOCAL_PROJECTS = "1"
.\.venv\Scripts\python.exe -m flask --app app migrate
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000. SQLite initializes or migrates under `instance/` by default. To use a separate database, set `SAMAVESH_PROJECT_DB` to its absolute path before running both commands.

Create a project and set its design basis, tariffs and operating hours. Add equipment with an approved correlation or a documented vendor, historical or user-supplied cost. Review the schedule, add site-specific capital and operating costs and enter revenue and financial assumptions. Download the TEA report from the revision you intend to share. Equipment overrides, reports and historical snapshots retain their respective bases.

## Costing coverage

The catalogue covers 18 equipment families. The local Chapter 16 verification baseline has 35 definitions across 11 families. Coefficient files remain in the authorized local workspace. The public checkout accepts operator-approved definitions and supports manual costing. See the [coverage matrix](docs/06-cost-economics/SPRINT4_MODEL_COVERAGE.md).

To configure a cleared Chapter 16 JSON library for new projects, set `SAMAVESH_CHAPTER16_LIBRARY` to its absolute path before launch. For an existing project, run `.venv/Scripts/python.exe -m flask --app app install-correlation-library PROJECT_ID PATH`. See the [Sprint 4 handover](docs/11-management/SPRINT_4_HANDOVER.md) for local organisation setup and model import.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-validation.txt
$env:SAMAVESH_VALIDATION_OUTPUT = "validation_reports/local-check"
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m scripts.sprint4_benchmark --output validation_reports/local-check/benchmark
```

Browser tests use installed Chrome. Supply authorized validation workbooks via `SAMAVESH_VALIDATION_DATA` to run equipment and ethanol dataset cases. Set `SAMAVESH_REQUIRE_VALIDATION_DATA=1` for strict workbook validation. A clean checkout can run synthetic checks without those workbooks. The public aggregate benchmark runs independently of the local Track C vacuum models.

The calculated source-based cresol-to-MCL minimum selling prices at 10,000, 30,000 and 60,000 t/year are USD 2.975, 2.357 and 2.168/kg. The published values are USD 3.521, 2.798 and 2.557/kg. The authors' workbook, larger-scale equipment schedules and USD 1.083 million base-case installed-capital gap are unresolved. See the [benchmark reconciliation](docs/08-quality/SPRINT_4_BENCHMARK.md).

[PLANS.md](PLANS.md) records test results, migration coverage and remaining Sprint 4 work. [Documentation index](DOCUMENTATION_INDEX.md).
