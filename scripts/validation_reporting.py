"""Generate local review artifacts from the captured pytest evidence."""

from collections import Counter, defaultdict
from html import escape
import json
import os
from pathlib import Path
import shutil
import subprocess


METRIC_HEADER = ["Test ID", "Equipment or plant", "Country", "Suite", "Dataset reference",
                 "Input parameters", "Metric", "Expected", "Actual", "Absolute deviation",
                 "Percentage deviation", "Comparison tolerance", "Evidence", "Status", "Error",
                 "Screenshot", "Recommended corrective action"]


def flat(value):
    return json.dumps(value, ensure_ascii=False, default=str) if isinstance(value, (dict, list)) else value


def detail_rows(rows):
    return [[row["id"], row["name"], row["country"], row["suite"],
             f"{row['file']} · {metric.get('reference', row['sheet'])}", "Input parameters sheet",
             metric.get("metric"), flat(metric.get("expected")), flat(metric.get("actual")),
             metric.get("absolute_deviation"), metric.get("percent_deviation"), metric.get("tolerance"),
             metric.get("evidence", "Workflow or data availability"), metric.get("status", row["status"]),
             "; ".join(row["notes"] + row["console"]), " | ".join(row["screens"]),
             "Review the recorded discrepancy and rerun the case." if row["status"] == "fail" else
             "Supply an eligible reference or input." if row["status"] == "blocked" else ""]
            for row in rows for metric in (row["measurements"] or [{}])]


def defects_for(rows):
    grouped = defaultdict(list)
    for row in rows:
        for message in row["notes"] + row["console"] + row.get("browser_warnings", []) + row.get("mapping", []):
            if "overflow" in message:
                key = ("P2", "Usability", "Report overflows at mobile width", "templates/results.html",
                       "Fit the viewport or confine wide tables to a scrollable region",
                       "Make the report and charts responsive and retest at 390 px.")
            elif "favicon.ico" in message:
                key = ("P3", "Browser asset", "Missing favicon", "templates/",
                       "Site icon loads without an error", "Supply a favicon or an explicit icon link.")
            elif any(word in message for word in ("unavailable", "hidden or disabled", "absent from form")):
                key = ("P1", "Form mapping", "Workbook input unavailable through the form", "templates/analysis*.html",
                       "Workbook input can be entered with a supported option",
                       "Reconcile the app's visible fields and choices with the fixture dictionary.")
            elif "Plotly" in message or "load resource" in message:
                key = ("P2", "Browser asset", "Chart or resource error", "templates/results.html; static/js/main.js",
                       "Report assets and charts load", "Check asset URL and chart initialization.")
            else:
                key = ("P1", "Workflow", "Case did not complete cleanly", "app.py; plant_projects.py; templates/",
                       "Submitted workflow completes", "Inspect the recorded HTTP and browser logs.")
            grouped[key].append((row["name"], row["id"], message))
        for check in row["measurements"]:
            if check["status"] == "fail":
                key = ("P1", "Numerical or report reconciliation", check["metric"], "tea_engine/; templates/",
                       "Match independent reference within recorded tolerance",
                       "Verify arithmetic and display precision against the source before making a fix.")
                grouped[key].append((row["name"], row["id"],
                                     f"expected {check['expected']}; actual {check['actual']}"))
    result = []
    for i, (key, affected) in enumerate(sorted(grouped.items()), 1):
        priority, category, defect, files, expected, correction = key
        result.append([f"QA-{i:02}", priority, category, defect, ", ".join(sorted({x[0] for x in affected})),
                       files, "Run " + ", ".join(sorted({x[1] for x in affected})), expected,
                       " | ".join(dict.fromkeys(f"{x[1]}: {x[2]}" for x in affected))[:8000],
                       "May affect result access, interpretation or release confidence.", correction])
    return result


def input_rows(rows):
    for row in rows:
        if "equipment" in row["suite"]:
            for key, meta in row["inputs"].items():
                yield [row["id"], row["suite"], key, flat(meta["value"]), meta["reference"],
                       meta["evidence"], meta["note"], flat(row["sources"])]
        else:
            for group, value in row["inputs"].items():
                entries = enumerate(value, 2) if isinstance(value, list) else value.items()
                for key, item in entries:
                    yield [row["id"], row["suite"], group, flat(item), str(key), "Synthetic scenario",
                           None, "See source workbook"]


LIMITS = [
    ["Evidence scope", "Equipment inputs mix catalog information and assumptions; both ethanol projects are synthetic."],
    ["Workbook formulas", "Uses cached formulas as supplied. Unfilled actual and difference placeholders are never inputs."],
    ["Independent arithmetic", "Independent arithmetic recomputes equipment checks, cash flows and sensitivity, plus plant payback and minimum selling price where needed."],
    ["Rounding", "Raw outputs use 1e-6 absolute and 1e-10 relative. Rendered results allow half the last reported cent and floating-point noise."],
    ["Industrial acceptance", "Published sources cited by the workbook were not revalidated as observed plant results. Empirical bands require engineering review."],
    ["Blended price", "Ethanol and DDGS are combined in the workbook selling price. Sensitivity and minimum selling price use that same basis."],
    ["Influence", "One perturbation per field on the India configuration. No observed effect is local evidence, not proof of non-use."],
]


def generate(output, baseline, pytest_summary):
    data = json.loads((output / "results.json").read_text(encoding="utf-8"))
    rows = data["cases"]
    status = Counter(row["status"] for row in rows)
    counts = Counter(check["status"] for row in rows for check in row["measurements"])
    no_reference = sum(check["evidence"] == "No independent reference"
                       for row in rows for check in row["measurements"])
    grouped = Counter((row["suite"], row["country"], row["status"]) for row in rows)
    source_file = output / "run-source.json"
    source = json.loads(source_file.read_text(encoding="utf-8")) if source_file.exists() else {}
    test_source = None
    if source:
        source_status = "working tree based on" if source["tracked_changes"] else "revision"
        test_source = f"{source['branch']} {source_status} {source['parent_revision'][:12]}"
    headline = [["Original application baseline", baseline], ["Pytest", pytest_summary],
                *([["Test source", test_source]] if test_source else []), ["Dataset workflows", len(rows)],
                ["Executed workflows", status["pass"] + status["fail"]],
                *[[key.capitalize(), status[key]] for key in ("pass", "fail", "blocked")],
                ["Comparisons without independent reference", no_reference],
                *[[f"Metric comparisons {key}", counts[key]] for key in ("pass", "fail", "blocked")],
                ["Parameter observations", len(data["influence"])],
                ["Equipment viewport observations", sum(len(row.get("responsive", [])) for row in rows)],
                *[[f"{suite} · {country} · {label}", count] for (suite, country, label), count in sorted(grouped.items())],
                *[[item["name"], item["sha256"]] for item in data["inventory"]]]
    defects = defects_for(rows)
    for check in data["checks"]:
        if check["status"] == "fail":
            defects.append([check["id"], "P1", "Supplementary validation", check["case"], check["case"],
                            "See pytest log", check["id"], flat(check["expected"]), flat(check["actual"]),
                            "Review failed deterministic case.", "Reproduce the independent verification case."])
    defect_header = ["Defect ID", "Priority", "Category", "Description", "Affected equipment", "Affected source",
                     "Reproduction", "Expected", "Actual", "Impact", "Proposed correction"]
    case_header = ["Test ID", "Equipment or plant", "Country", "Suite", "Status", "Workbook",
                   "Form mapping", "Console errors and warnings", "Screenshots", "Notes"]
    cases = [[r["id"], r["name"], r["country"], r["suite"], r["status"], f"{r['file']} · {r['sheet']}",
              " | ".join(r.get("mapping", [])), " | ".join(r["console"] + r.get("browser_warnings", [])),
              " | ".join(r["screens"]), " | ".join(r["notes"])] for r in rows]
    influence_cols = ("equipment", "field", "label", "expected_role", "evidence", "reference",
                      "before", "after", "observed", "changed", "classification", "interpretation")
    invalid_cols = ("id", "case", "inputs", "expected", "actual", "status", "evidence", "screenshots")
    detail = detail_rows(rows)
    sheets = {
        "Executive summary": [["Measure", "Result"]] + headline,
        "Equipment results": [METRIC_HEADER] + [r for r in detail if "equipment" in r[3]],
        "India results": [METRIC_HEADER] + [r for r in detail if r[2] == "India"],
        "USA results": [METRIC_HEADER] + [r for r in detail if r[2] == "USA"],
        "Ethanol plant results": [METRIC_HEADER] + [r for r in detail if "plant" in r[3]],
        "Engineering parameter influence": [list(influence_cols)] +
        [[flat(item.get(k)) for k in influence_cols] for item in data["influence"]],
        "Browser and usability defects": [case_header] + [r for r in cases if "browser" in r[3]],
        "Equipment viewport checks": [["Test ID", "Country", "Requested width", "Viewport width", "Document width", "Chart columns", "Status"]]
        + [[r["id"], r["country"], entry["viewport"], entry["width"], entry["document"], entry["columns"],
            "pass" if entry["viewport"] == entry["width"] and entry["document"] <= entry["width"]
            and entry["columns"] == (1 if entry["viewport"] <= 768 else 2) else "fail"]
           for r in rows for entry in r.get("responsive", [])],
        "Invalid-input tests": [list(invalid_cols)] + [[flat(item.get(k)) for k in invalid_cols] for item in data["checks"]],
        "Financial reconciliation": [METRIC_HEADER] + [r for r in detail if r[6] and
            any(k in r[6].lower() for k in ("npv", "irr", "payback", "sensitivity", "cash", "capital", "opex"))],
        "Defect register": [defect_header] + defects,
        "Validation limitations": [["Topic", "Limit"]] + LIMITS,
        "Input parameters": [["Test ID", "Suite", "Field", "Input value", "Cell or row", "Evidence", "Notes", "Sources"]]
        + list(input_rows(rows)),
    }
    (output / "report-tables.json").write_text(json.dumps(sheets, ensure_ascii=False), encoding="utf-8")
    dashboard(output, headline, case_header, cases, defect_header, defects, rows, data["checks"])
    lines = ["# SAMAVESH validation", "", f"Application baseline {baseline}.", "", f"Pytest: {pytest_summary}", "",
             f"- Dataset workflows: {len(rows)} total, {status['pass']} passed, {status['fail']} failed, {status['blocked']} blocked.",
             f"- Numerical comparisons: {counts['pass']} passed, {counts['fail']} failed, {counts['blocked']} blocked.",
             f"- Parameter influence observations: {len(data['influence'])}.", "", "## Defects", ""]
    lines += [f"- {record[0]} · {record[1]} · {record[3]} ({record[4]})" for record in defects]
    lines += ["", "These results establish software verification for screening assumptions. Industrial performance and commercial acceptance remain unverified.", "",
              "[Dashboard](dashboard.html) · [Workbook](SAMAVESH_Validation_Report.xlsx) · [Execution log](pytest.log)"]
    if test_source:
        lines.insert(4, f"Test source: {test_source}.")
        lines.insert(5, "")
    (output / "EXECUTIVE_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    export_workbook(output)


def dashboard(output, headline, case_header, cases, defect_header, defects, rows, checks):
    def table(headers, lines):
        head = "".join(f"<th>{escape(str(cell))}</th>" for cell in headers)
        body = "".join("<tr>" + "".join(f"<td>{escape(str(cell)) if cell is not None else '—'}</td>"
                                        for cell in row) + "</tr>" for row in lines)
        return f"<div class='scroll'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"

    links = "".join(f'<li><a href="{escape(path, quote=True)}">{escape(path)}</a></li>'
                    for row in rows for path in row["screens"])
    links += "".join(f'<li><a href="{escape(path, quote=True)}">{escape(path)}</a></li>'
                     for check in checks for path in check.get("screenshots", []))
    content = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>SAMAVESH validation</title>
<style>body{{font:15px/1.5 system-ui;margin:2rem auto;max-width:1150px;padding:0 1rem;color:#172638}}
.scroll{{overflow:auto}} table{{border-collapse:collapse;width:100%}} th,td{{padding:.35rem .65rem;
text-align:left;border-bottom:1px solid #c9d3df}} th{{background:#173a56;color:white}} td{{max-width:55ch;overflow-wrap:anywhere}}
a{{color:#07568b}} details{{margin-block:.8rem}}</style>
<h1>SAMAVESH validation</h1><p>Local software verification on the supplied screening datasets.</p>
<p><a href="SAMAVESH_Validation_Report.xlsx">Excel report</a> ·
<a href="EXECUTIVE_SUMMARY.md">Executive summary</a> · <a href="pytest.log">Execution log</a></p>
{table(["Measure", "Result"], headline)}
<h2>Equipment and country workflow results</h2>{table(case_header[:5]+["Notes"], [row[:5]+[row[9]] for row in cases])}
<h2>Prioritized defect register</h2>{table(defect_header, defects)}
<h2>Limitations</h2>{table(["Topic", "Limit"], LIMITS)}
<details><summary>Screenshots</summary><ul>{links}</ul></details></html>"""
    (output / "dashboard.html").write_text(content, encoding="utf-8")


def export_workbook(output):
    runtime = os.environ.get("SAMAVESH_ARTIFACT_RUNTIME")
    if not runtime and (pdfinfo := shutil.which("pdfinfo.exe")):
        runtime = Path(pdfinfo).parents[4]
    if not runtime:
        raise RuntimeError("Set SAMAVESH_ARTIFACT_RUNTIME to the Codex dependency directory for Excel export.")
    node_root = Path(runtime) / "node"
    script = Path(__file__).with_name("validation_excel.mjs")
    subprocess.run([str(node_root / "bin" / "node.exe"), str(script), str(output),
                    str(node_root / "node_modules")], check=True)
