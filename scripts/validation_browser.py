"""Chromium interactions with rendered forms, with no direct browser payload injection."""

from contextlib import contextmanager
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from scripts.validation_checks import chart_actual, scalar


@contextmanager
def browser_session(app):
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch(channel="chrome", headless=True)
            try:
                yield browser, f"http://127.0.0.1:{server.server_port}"
            finally:
                browser.close()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def field_locator(form, name):
    return form.locator(f"[name={json.dumps(name)}]").first


def fill_form(form, data):
    # Inspect each actual control once. Only visible controls on the current form can be filled.
    issues = []
    ordered = sorted(data, key=lambda name: {"project_basis": 0, "mode": 1, "source_currency": 2}.get(name, 3))
    for name in ordered:
        value = data[name]
        if value is None or value == "":
            continue
        field = field_locator(form, name)
        if not field.count():
            issues.append(f"{name}: absent from form")
            continue
        if not field.is_visible():
            details = field.locator('xpath=ancestor::details[not(@open)][1]/summary')
            if details.count() and details.is_visible():
                details.click()
        if not field.is_visible() or not field.is_enabled():
            issues.append(f"{name}: hidden or disabled")
            continue
        info = field.evaluate("(e) => ({tag:e.tagName, type:e.type, choices:"
                              "e.options ? Array.from(e.options, o=>({value:o.value,label:o.label, disabled:o.disabled})) : []})")
        text = str(value)
        if info["tag"] == "SELECT":
            matches = [option for option in info["choices"]
                       if not option["disabled"] and text in (option["value"], option["label"])]
            if len(matches) != 1:
                issues.append(f"{name}: unavailable choice {text!r}")
                continue
            field.select_option(value=matches[0]["value"])
        elif info["type"] == "checkbox":
            if text.lower() not in ("true", "false", "yes", "no", "on", "off", "1", "0"):
                issues.append(f"{name}: unsupported checkbox value {text!r}")
            else:
                field.set_checked(text.lower() in ("true", "yes", "on", "1"))
        elif info["type"] == "number" and not isinstance(value, (bool, int, float)):
            issues.append(f"{name}: workbook value is not numeric")
        else:
            field.fill(text)
    return issues


def required_errors(form):
    return form.evaluate("""(form) => Array.from(form.elements)
      .filter(e=>e.willValidate && !e.validity.valid)
      .map(e=>e.name+': '+e.validationMessage)""")


def screen(page, output, name, *, failure=False):
    path = Path(output) / "screenshots" / f"{name}{'-failure' if failure else ''}.png"
    path.parent.mkdir(exist_ok=True, parents=True)
    page.screenshot(path=str(path), full_page=True, timeout=7000)
    return path.relative_to(output).as_posix()


def read_equipment(page, hours):
    chart = json.loads(page.locator("#tea-data").text_content())
    result = chart_actual(chart)
    rows = {}
    for row in page.locator("tr").all():
        cells = row.locator("th,td").all_text_contents()
        if len(cells) == 2:
            rows[cells[0].strip()] = cells[1].strip()
    names = {
        "NPV": "Net Present Value (NPV)", "Simple payback": "Simple Payback Period",
        "Discounted payback": "Discounted Payback Period", "Annual operating expenditure": "Total operating expenditure",
        "Valve hydraulic kW": "Hydraulic power (kW)", "Valve shaft kW": "Pump shaft power (kW)",
        "Screening area (m²)": "Screening heat-transfer area (m²)",
        "Counterflow LMTD (K)": "Counterflow LMTD (K)",
    }
    for key, label in names.items():
        if label in rows:
            result[key] = scalar(rows[label])
            if result[key] is not None and "payback" in key and "days" in rows[label]:
                result[key] /= 365
    # Actual purchased energy is the visible utility-detail table, two-decimal kWh.
    detail = page.locator("details").filter(has_text="Utility quantities, tariffs and credits")
    if detail.count():
        detail.locator("summary").click()
        lines = detail.locator("tbody tr").all()
        quantities = [scalar(line.locator("td").first.inner_text())
                      for line in lines if line.locator("td").count() == 3]
        if quantities and all(value is not None for value in quantities):
            result["Annual purchased energy"] = sum(quantities)
            result["Purchased load"] = sum(quantities) / hours if hours else None
        detail.locator("summary").click()
    return result


def read_plant(page):
    labels = {"ISBL": "ISBL capital before contingency", "OSBL": "OSBL capital before contingency",
              "Contingency amount": "Contingency", "Fixed capital": "Fixed capital investment",
              "Total capital": "Total capital investment", "Annual OPEX": "Annual operating expenditure",
              "Annual production": "Annual production", "NPV": "Project NPV", "IRR": "Project IRR",
              "ROI": "Undiscounted lifetime ROI", "Break-even": "Operating break-even volume (before tax)",
              "Minimum selling price": "Minimum selling price for nonnegative NPV"}
    pairs = page.locator("dt").evaluate_all("(nodes)=>Object.fromEntries(nodes.map(e=>"
                                            "[e.textContent.trim(),e.nextElementSibling.textContent.trim()]))")
    values = {key: scalar(pairs[label]) for key, label in labels.items() if label in pairs}
    for key in ("IRR", "ROI"):
        if values.get(key) is not None:
            values[key] /= 100
    if "Simple / discounted payback" in pairs:
        left, right = pairs["Simple / discounted payback"].removesuffix(" years").split(" / ")
        values.update(Payback=scalar(left), **{"Discounted payback": scalar(right)})
    cost = next((value for label, value in pairs.items() if label.startswith("Operating cost per ")), None)
    if cost is not None:
        values["Cost per unit"] = scalar(cost)
    for line in page.locator("table tr").all():
        cells = [t.strip() for t in line.locator("th,td").all_text_contents()]
        if len(cells) == 2 and cells[0].endswith("%"):
            values[f"Sensitivity {cells[0]}"] = scalar(cells[1])
        if len(cells) == 10 and cells[0].isdigit():
            for key, cell in zip(("capital", "working", "revenue", "opex", "depreciation",
                                  "tax", "baseline_margin", "residual", "cash"), cells[1:]):
                values[f"Year {cells[0]} {key}"] = scalar(cell)
    return values
