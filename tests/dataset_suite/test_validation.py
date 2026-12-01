"""Dataset-driven verification. Baseline defects are retained as failures."""

import json
import math
from pathlib import Path

import pytest

from conftest import EQUIPMENT, OUTPUT, PLANTS
from plant_projects import database, snapshot
from scripts.validation_checks import Fields, capture, compare, eq_actual, inputs, measurements, references


def register(records, case, suite):
    row = {key: case[key] for key in ("id", "name", "country", "file", "sheet")}
    row.update(suite=suite, status="blocked", notes=[], measurements=[], screens=[], console=[],
               inputs=case.get("fields") or {key: case[key] for key in
                                            ("basis", "equipment", "capital", "operating", "inputs")
                                            if key in case},
               sources=case.get("sources", []))
    records["cases"].append(row)
    if case.get("blocked"):
        row["notes"].append(case["blocked"])
        pytest.skip(case["blocked"])
    return row


def complete(row):
    if any(check["status"] == "fail" for check in row["measurements"]) or row["notes"] or row["console"]:
        row["status"] = "fail"
        pytest.fail("; ".join(row["notes"] + row["console"] +
                             [check["metric"] for check in row["measurements"] if check["status"] == "fail"]))
    row["status"] = "pass" if all(check["status"] == "pass" for check in row["measurements"]) else "blocked"


def fields_for(client, case):
    response = client.get("/analysis/" + case["slug"])
    return Fields(response.get_data(as_text=True)).items


@pytest.mark.parametrize("case", EQUIPMENT, ids=lambda value: value["id"])
def test_equipment_backend(case, records, local_app):
    row = register(records, case, "equipment backend")
    client = local_app.test_client()
    fields = fields_for(client, case)
    data = inputs(case)
    row["form_keys"] = sorted(fields)
    row["mapping"] = [f"{key}: unavailable" for key in data if key not in fields]
    row["mapping"] += [f"{key}: option {value!r} unavailable" for key, value in data.items()
                       if key in fields and fields[key]["kind"] == "select"
                       and str(value) not in fields[key]["options"]]
    row["mapping"] += [f"{key}: required field without dataset value" for key, control in fields.items()
                       if "required" in control and key not in data]
    # Route-level test deliberately retains supplied inputs. Browser restrictions are checked separately.
    response, context = capture(local_app, client, case["route"], data)
    if response.status_code != 200:
        row["notes"].append(f"HTTP {response.status_code}: {response.get_json(silent=True)}")
    else:
        row["measurements"] = measurements(references(case, "equipment"), eq_actual(context))
    complete(row)


def plant_checks(case):
    checks = references(case, "plant")
    for i, row in enumerate(case["cashflow"], 2):
        for key, value in zip(("capital", "working", "revenue", "opex", "depreciation", "tax", "residual", "cash"),
                              row[1:9]):
            checks[f"Year {row[0]} {key}"] = (
                value, "Independent workbook calculation", f"{case['country']} Cashflow!B{i}:I{i}")
    for index, row in enumerate(case["sensitivity"], 2):
        checks[f"Sensitivity {row[0]}%"] = (
            row[4], "Independent workbook calculation", f"{case['country']} Sensitivity!E{index}")
    return checks


def plant_actual(data):
    result = data["calculated"]
    cap, f = result["capex"], result["finance"]
    actual = {"Equipment purchase": sum(line["extended"] for line in result["equipment"]),
              "Additional capital": sum(line["extended"] for line in result["capital"]),
              "Direct capital": result["direct"], **result["boundaries"],
              "Contingency amount": cap["contingency"], "Fixed capital": cap["fci"],
              "Total capital": cap["total"], "Annual production": result["production"],
              "Annual OPEX": result["opex"], "Annual after-tax cash": f["annual"],
              "NPV": f["npv"], "IRR": f["irr"], "Payback": f["payback"],
              "Discounted payback": f["discounted_payback"], "ROI": f["roi"],
              "Break-even": f["break_even"], "Minimum selling price": f["minimum_price"],
              "Cost per unit": result["unit_opex"], "Annual revenue": f["rows"][-1]["revenue"]}
    for row in f["rows"]:
        actual.update({f"Year {row['year']} {key}": row[key] for key in
                       ("capital", "working", "revenue", "opex", "depreciation", "tax", "residual", "cash")})
    actual.update({f"Sensitivity {item['change']}%": item["npv"] for item in f["sensitivity"]})
    return actual


def assert_inventory(case, data, row):
    for group, key in (("equipment", "tag"), ("capital", "line_id"), ("operating", "line_id")):
        expected = [item[key] for item in case[group]]
        actual = [item[key] for item in data[group]]
        if sorted(expected) != sorted(actual):
            row["notes"].append(f"{group} inventory mismatch: expected {len(expected)} rows, saved {len(actual)}")
        expected_items = {item[key]: item for item in case[group]}
        if not all(all(compare(value, item.get(field), 1e-8, 1e-12)
                       for field, value in expected_items[item[key]].items())
                   for item in data[group] if item[key] in expected_items):
            row["notes"].append(f"{group}: saved specification, quantity, source or cost differs")


def plant_steps(case):
    for group in ("equipment", "capital", "operating"):
        for entry in case[group]:
            yield group, entry
    yield "finance", case["inputs"]


def saved_project(app, route, revision=None):
    with app.app_context(), database() as connection:
        return snapshot(connection, route.rstrip("/").split("/")[-1], revision)


@pytest.mark.parametrize("case", PLANTS, ids=lambda value: value["id"])
def test_plant_backend(case, records, local_app):
    row = register(records, case, "plant backend")
    client = local_app.test_client()
    token = local_app.extensions["local_projects_token"]
    response = client.post("/projects/", data=case["basis"] | {"token": token})
    assert response.status_code == 303
    route = response.location
    revision = 1
    for group, entry in plant_steps(case):
        payload = entry | dict(token=token, revision=revision, group=group)
        response = client.post(route, data=payload)
        if response.status_code != 303:
            row["notes"].append(f"{group}: HTTP {response.status_code} {response.get_data(as_text=True)[:550]}")
            break
        revision += 1
    _, data = saved_project(local_app, route)
    assert_inventory(case, data, row)
    if data["calculated"]["finance"] is not None:
        row["measurements"] = measurements(plant_checks(case), plant_actual(data))
    complete(row)


def set_listener(page, row):
    page.on("pageerror", lambda error: row["console"].append(f"JavaScript: {error}"))

    def record(message):
        if message.type == "error":
            location = message.location.get("url", "")
            target = "browser_warnings" if location.endswith("/favicon.ico") else "console"
            row.setdefault(target, []).append(f"{location} {message.text}".strip())

    page.on("console", record)


@pytest.mark.browser
@pytest.mark.equipment
@pytest.mark.parametrize("case", EQUIPMENT, ids=lambda value: value["id"])
def test_equipment_browser(case, records, chromium):
    from scripts.validation_browser import fill_form, read_equipment, required_errors, screen
    row = register(records, case, "equipment browser")
    browser, url = chromium
    context = browser.new_context(viewport={"width": 1440, "height": 980})
    page = context.new_page()
    set_listener(page, row)
    try:
        page.goto(url + "/analysis/" + case["slug"], wait_until="domcontentloaded")
        form = page.locator("form.analysis-form")
        row["form_keys"] = form.locator("[name]").evaluate_all("(nodes)=>nodes.map(e=>e.name)")
        row["notes"].extend(fill_form(form, inputs(case)))
        row["notes"].extend(required_errors(form))
        if not any("required" in note.lower() or "Please fill" in note for note in row["notes"]):
            response = None
            try:
                with page.expect_response(lambda r: r.request.method == "POST", timeout=4500) as pending:
                    form.get_by_role("button", name="See Results", exact=False).click()
                response = pending.value
            except Exception as error:
                row["notes"].append(f"Browser could not submit: {error}")
            if response and response.status == 200:
                # A parser-blocking chart CDN request can delay the results document after POST.
                page.locator("#tea-data").wait_for(state="attached", timeout=30000)
                actual = read_equipment(page, inputs(case).get("operating_hours", 8000))
                row["measurements"] = measurements(references(case, "equipment"), actual, displayed=True)
                chart_nodes = page.locator(".chart-box > div[id]")
                chart_ids = chart_nodes.evaluate_all("(nodes) => nodes.map(node => node.id)")
                if chart_ids:
                    try:
                        page.wait_for_function(
                            "(ids) => ids.every(id => document.getElementById(id).querySelector('.main-svg'))",
                            arg=chart_ids, timeout=8000,
                        )
                    except Exception:
                        missing = [chart_id for chart_id in chart_ids if not page.locator(
                            f"#{chart_id} .main-svg"
                        ).count()]
                        row["notes"].append(f"Plotly charts did not render: {', '.join(missing)}")
                row["screens"].append(screen(page, OUTPUT, "equipment-" + case["id"]))
                if case["country"] == "India":
                    page.set_viewport_size({"width": 390, "height": 844})
                    row["screens"].append(screen(page, OUTPUT, "mobile-" + case["id"]))
                    if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                        row["notes"].append("Horizontal overflow at 390px.")
            elif response:
                row["notes"].append(f"Result returned HTTP {response.status}: {response.text()[:350]}")
    except Exception as error:
        row["notes"].append(str(error))
    finally:
        if row["notes"] or row["console"] or any(item["status"] == "fail" for item in row["measurements"]):
            row["screens"].append(screen(page, OUTPUT, "equipment-" + case["id"], failure=True))
        context.close()
    complete(row)


@pytest.mark.browser
@pytest.mark.plant
@pytest.mark.parametrize("case", PLANTS, ids=lambda value: value["id"])
def test_plant_browser(case, records, chromium, local_app):
    from scripts.validation_browser import fill_form, read_plant, required_errors, screen
    row = register(records, case, "plant browser")
    browser, url = chromium
    context = browser.new_context(viewport={"width": 1440, "height": 980}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(5000)
    set_listener(page, row)

    def submit(form, data, name):
        errors = fill_form(form, data) + required_errors(form)
        assert not errors, f"{name}: {errors}"
        with page.expect_navigation(wait_until="domcontentloaded") as navigation:
            form.locator("button").first.click()
        assert navigation.value.status == 200, f"{name}: HTTP {navigation.value.status} {page.locator('body').inner_text()[:500]}"

    try:
        page.goto(url + "/projects/")
        submit(page.locator("form.project-form"), case["basis"], "create project")
        project_url = page.url
        for group, entry in plant_steps(case):
            form = page.locator("form.project-form").filter(has=page.locator(f'input[name="group"][value="{group}"]'))
            details = form.locator("xpath=parent::details")
            if details.get_attribute("open") is None:
                details.locator("summary").click()
            supplied = dict(entry)
            if group == "finance" and case["basis"]["basis"] == "greenfield" and supplied.get("baseline_revenue") == 0:
                del supplied["baseline_revenue"]  # Browser's own default is a hidden zero.
            submit(form, supplied, f"{group} {entry.get('tag', entry.get('line_id', ''))}")
        revision, data = saved_project(local_app, project_url)
        assert_inventory(case, data, row)
        actual = read_plant(page)
        display_checks = {key: answer for key, answer in plant_checks(case).items() if key in actual}
        row["measurements"] = measurements(display_checks, actual, displayed=True)
        row["measurements"] += measurements(plant_checks(case), plant_actual(data))
        row["screens"].append(screen(page, OUTPUT, "plant-" + case["id"]))
        page.set_viewport_size({"width": 390, "height": 844})
        row["screens"].append(screen(page, OUTPUT, "mobile-" + case["id"]))
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            row["notes"].append("Horizontal overflow at 390px.")
        page.set_viewport_size({"width": 1440, "height": 980})
        with page.expect_download() as download:
            page.get_by_role("link", name="Download report").click()
        report_path = OUTPUT / "downloads" / f"{case['id']}-revision-{revision}.html"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        download.value.save_as(str(report_path))
        with context.expect_page() as opened:
            page.evaluate("window.open('about:blank')")
        downloaded = opened.value
        downloaded.set_content(report_path.read_text(encoding="utf-8"))
        assert read_plant(downloaded) == actual, "Downloaded report differs from the screen values"
        downloaded.close()
        page.goto(project_url)
        assert read_plant(page) == actual, "Reloaded project differs"
        basis = page.locator("form.project-form").filter(has=page.locator('input[name="group"][value="basis"]'))
        basis.locator("xpath=parent::details/summary").click()
        submit(basis, {"name": case["basis"]["name"] + " · QA revision"}, "revise project basis")
        assert read_plant(page) == actual, "Name-only revision changed estimate"
        page.get_by_role("link", name="Previous revision").click()
        assert read_plant(page) == actual, "Previous revision estimate changed"
    except Exception as error:
        row["notes"].append(str(error))
        row["screens"].append(screen(page, OUTPUT, "plant-" + case["id"], failure=True))
    finally:
        context.close()
    complete(row)


def perturb(control, value, name):
    if control["kind"] == "select":
        return next((option for option in control["options"] if option != value), None)
    if control["kind"] == "number":
        if value is None:
            return 0
        whole = control.get("step") == "1"
        number = value + 1 if whole or not value else value * 1.05
        if control.get("max"):
            limit = float(control["max"])
            if number > limit:
                number = value - (1 if whole else max(.01, abs(value) * .05))
        if name.endswith("efficiency") and number > 100:
            return value * .95
        return number
    if control["kind"] in ("text", "textarea"):
        return f"{value or ''} QA".strip()
    if control["kind"] == "checkbox":
        return "off" if value else "on"
    return None


@pytest.mark.parametrize("case", [case for case in EQUIPMENT if case["country"] == "India"], ids=lambda c: c["slug"])
def test_parameter_influence(case, records, local_app):
    if case.get("blocked"):
        pytest.skip(case["blocked"])
    client = local_app.test_client()
    fields = fields_for(client, case)
    supplied = inputs(case)
    response, before = capture(local_app, client, case["route"], supplied)
    assert response.status_code == 200
    base = eq_actual(before)
    expected = case["fields"]
    for name in sorted(fields.keys() | expected.keys()):
        meta, control = expected.get(name, {}), fields.get(name, {})
        value = supplied.get(name)
        alternative = perturb(control, value, name) if control else None
        row = dict(equipment=case["name"], field=name, label=meta.get("label"), expected_role=meta.get("role"),
                   evidence=meta.get("evidence"), reference=meta.get("reference"), before=value, after=alternative)
        if alternative is None or alternative == value:
            row["observed"] = "Unavailable for independent perturbation"
        else:
            response, after = capture(local_app, client, case["route"], supplied | {name: alternative})
            if response.status_code != 200:
                row["observed"] = "Validation or conditional input"
                row["changed"] = f"HTTP {response.status_code}: {response.get_json(silent=True)}"
            else:
                result = eq_actual(after)
                primary = sorted(key for key in result.keys() | base.keys() if "sensitivity" not in key and
                                 not compare(base.get(key), result.get(key), 1e-6, 1e-10))
                presentation = [key for key in ("currency", "design", "hx_type", "tag_id",
                                                "shell_material", "tube_material")
                                if before.get(key) != after.get(key)]
                row["observed"] = ("Calculation changes" if primary else
                                   "Display or metadata" if presentation else "No observed effect")
                row["changed"] = ", ".join(primary + presentation)
        records["influence"].append(row)


ROBUSTNESS = [
    ("empty-duty", "/calculate", {"heat_duty": ""}, 200, "Financial metrics and cash flow are unavailable"),
    ("negative-duty", "/calculate", {"heat_duty": -1}, 422, "heat_duty"),
    ("zero-hours", "/calculate", {"operating_hours": 0}, 200, "Total operating expenditure"),
    ("excessive-hours", "/calculate", {"operating_hours": 9000}, 422, "operating_hours"),
    ("zero-discount", "/calculate", {"discount_rate": 0}, 200, "0.0%"),
    ("invalid-temperature", "/calculate", {"design_temp": -300}, 422, "absolute zero"),
    ("inconsistent-unit", "/calculate", {"heat_duty_unit": "kg/h"}, 422, "heat_duty_unit"),
    ("invalid-currency", "/calculate", {"currency": "XYZ"}, 422, "currency"),
    ("missing-cost", "/calculate", {"purchase_cost": ""}, 200, "Illustrative equipment price"),
    ("INR-format", "/calculate", {"currency": "INR"}, 200, "₹"),
    ("USD-format", "/calculate", {"currency": "USD"}, 200, "$"),
    ("zero-flow", "/calculate-valve", {"flow_rate": 0, "pressure_drop": 100}, 200, "Hydraulic power"),
    ("zero-drop", "/calculate-valve", {"flow_rate": 36, "pressure_drop": 0}, 200, "Hydraulic power"),
    ("zero-efficiency", "/calculate-valve", {"flow_rate": 36, "pressure_drop": 100,
                                            "pump_efficiency": 0}, 422, "pump_efficiency"),
    ("over-efficiency", "/calculate-valve", {"flow_rate": 36, "pressure_drop": 100,
                                            "motor_efficiency": 101}, 422, "motor_efficiency"),
    ("brownfield-required", "/calculate", {"project_basis": "brownfield"}, 200,
     "Financial metrics and cash flow are unavailable"),
    ("brownfield-savings", "/calculate", {"project_basis": "brownfield", "utility_baseline_kw": 100,
                                         "baseline_maintenance": 10000}, 200, "Annual operating savings"),
    ("recovery-and-export", "/calculate", {"utility_recovered_kw": 5, "utility_export_kw": 3,
                                          "utility_export_rate": 2}, 200, "Revenue"),
]


@pytest.mark.parametrize(("name", "route", "changes", "status", "phrase"), ROBUSTNESS,
                         ids=[item[0] for item in ROBUSTNESS])
def test_robustness(name, route, changes, status, phrase, records, local_app):
    baseline = {"heat_duty": 20, "operating_hours": 1000, "utility_cost": 2, "purchase_cost": 10000,
                "flow_rate_unit": "m3/h", "pressure_drop_unit": "kPa",
                "pump_efficiency": 80, "motor_efficiency": 90}
    response = local_app.test_client().post(route, data=baseline | changes)
    received = response.get_data(as_text=True)
    condition = response.status_code == status and phrase in received
    records["checks"].append(dict(id=name, case=route, expected=f"{status}, {phrase}", actual=response.status_code,
                                  status="pass" if condition else "fail", inputs=changes,
                                  evidence="Synthetic scenario"))
    assert condition


def test_duplicate_equipment_tag_creates_one_line_in_latest_revision(records, local_app):
    client = local_app.test_client()
    token = local_app.extensions["local_projects_token"]
    case = PLANTS[0]
    route = client.post("/projects/", data=case["basis"] | {"token": token}).location
    first = case["equipment"][0]
    revision_form = {"token": token, "group": "equipment"}
    one = client.post(route, data=first | revision_form | {"revision": 1})
    two = client.post(route, data=first | revision_form | {"revision": 2, "tag": first["tag"].lower(),
                                                          "quantity": first["quantity"] + 1})
    _, latest = saved_project(local_app, route)
    _, history = saved_project(local_app, route, 2)
    condition = (one.status_code == two.status_code == 303 and len(latest["equipment"]) == 1
                 and latest["equipment"][0]["quantity"] == first["quantity"] + 1
                 and history["equipment"][0]["quantity"] == first["quantity"])
    records["checks"].append(dict(id="duplicate-tag", case="plant revision", evidence="Synthetic scenario",
                                  inputs=first["tag"], expected="One updated line; prior revision preserved",
                                  actual=f"{len(latest['equipment'])} current equipment rows",
                                  status="pass" if condition else "fail"))
    assert condition
