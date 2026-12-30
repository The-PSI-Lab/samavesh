"""Exercise the original pages in Chromium with a disposable validation database."""

import argparse
import json
import math
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

from reference import benchmark_npv


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = json.loads((Path(__file__).parent / "lundberg-2018.json").read_text(encoding="utf-8"))
FORMS = (
    "heat_exchanger", "absorber", "adsorber", "blower", "centrifuge", "clarifier",
    "compressor", "distillation_column", "dryer", "fan", "filter", "kod", "mill",
    "pump", "reactor", "thickener", "valve", "vessel",
)


class Server:
    def __init__(self, directory, db, log, port=None):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = port or sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.log = log.open("ab")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "flask", "--app", "app", "run", "--host", "127.0.0.1",
             "--port", str(self.port)],
            cwd=directory, env=os.environ | {"SAMAVESH_DB": str(db)}, stdout=self.log, stderr=self.log,
        )
        try:
            for _ in range(80):
                try:
                    with urlopen(self.base, timeout=1) as response:
                        if response.status == 200:
                            return
                except OSError:
                    time.sleep(0.15)
            raise RuntimeError(f"Application did not start. See {log}.")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.process.terminate()
        self.process.wait(timeout=10)
        self.log.close()


def screenshot(page, path):
    page.evaluate("document.fonts.ready")
    page.screenshot(path=path, full_page=True, animations="disabled", timeout=15000)


def reveal(field):
    details = field.locator("xpath=ancestor::details[not(@open)]")
    if details.count():
        details.first.locator(":scope > summary").click()


def enter(page, values):
    for key, value in values.items():
        field = page.locator(f'[name="{key}"]').first
        reveal(field)
        if field.evaluate("(node) => node.tagName") == "SELECT":
            field.select_option(str(value))
        else:
            field.fill(str(value))


def create(page, base, code, *, year=2017, index=562.1, feed_capacity="", tariff=0.10):
    page.goto(base + "/plant-specs")
    enter(page, {"project_id": code, "project_name": code, "user_name": "Validation",
                 "cost_year": year, "cepei": index, "operating_hours": 8000,
                 "electricity_tariff": tariff, "plant_capacity": feed_capacity})
    page.get_by_role("button", name="Save & Proceed").click()
    assert page.url.endswith("/material-balance")


def materials(page, feed, products):
    for prefix, entries, add in (("feed", feed, "+ Add Feedstock"), ("prod", products, "+ Add Product")):
        for index, (name, amount, price) in enumerate(entries):
            if index:
                page.get_by_role("button", name=add, exact=True).click()
            for key, value in (("name", name), ("quantity", amount), ("cost", price)):
                field = page.locator(f'[name="{prefix}_{key}[]"]').nth(index)
                reveal(field)
                field.fill(str(value))
    page.get_by_role("button", name="Save & Start Estimating Equipment Costs").click()
    assert page.url.endswith("/equipment")


def equipment(page, base, kind, values, *, save=True, edit=None, expected_error=None):
    url = base + "/analysis/" + kind
    if edit is not None:
        url += f"?edit={edit}"
    page.goto(url)
    assert page.get_by_role("heading", name="Financial Analysis").is_visible()
    enter(page, values)
    page.get_by_role("button", name="See Results").click()
    if expected_error:
        assert expected_error in page.get_by_role("alert").inner_text()
        return
    assert "Net Present Value" not in page.locator("main").inner_text()
    assert "Installed capital contribution" in page.locator("main").inner_text()
    if kind == "pump" and edit is None:
        page.get_by_role("button", name="PDF / Print").click()
        assert page.get_by_role("heading", name="Print Authorization Required").is_visible()
        page.get_by_role("button", name="Cancel").click()
    if save:
        page.get_by_role("button", name="Save Equipment").click()
        assert page.url.endswith("/equipment")


def analysis(page, base, settings, export=None, check_offline=False):
    page.goto(base + "/net-capex")
    enter(page, settings)
    page.get_by_role("button", name="Calculate Plant TEA and Save Report").click()
    assert page.get_by_role("link", name="View TEA report").is_visible()
    href = page.get_by_role("link", name="View TEA report").get_attribute("href")
    with page.expect_download() as download:
        page.get_by_role("link", name="Download TEA report").click()
    assert download.value.suggested_filename.endswith(".html")
    if export:
        download.value.save_as(export)
    page.get_by_role("link", name="View TEA report").click()
    assert page.get_by_role("heading", name="Plant Techno-economic Analysis").is_visible()
    page.locator("#chart-discount-sens .main-svg").first.wait_for(state="attached")
    assert page.locator(".js-plotly-plot").count() == 6
    if check_offline:
        offline = page.context.new_page()
        try:
            offline.set_content(download.value.path().read_text(encoding="utf-8"))
            offline.locator("#chart-discount-sens .main-svg").first.wait_for(state="attached")
            assert offline.locator(".js-plotly-plot").count() == 6
        finally:
            offline.close()
    return int(href.rsplit("/", 1)[-1])


def snapshot(db, report):
    with sqlite3.connect(db) as connection:
        value = connection.execute("SELECT snapshot FROM reports WHERE id=?", (report,)).fetchone()[0]
    return json.loads(value)


def run(original, out, chrome):
    out.mkdir(parents=True, exist_ok=True)
    db = out / "validation.sqlite3"
    if db.exists():
        raise FileExistsError(f"Choose a fresh output directory. {db} already exists.")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(chrome), headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 960}, accept_downloads=True)
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith("http://127.0.0.1:") else route.abort())
        page = context.new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        baseline = Server(original, db, out / "original.log")
        try:
            with urlopen(baseline.base) as response:
                baseline_home = response.read()
            baseline_panels = {}
            for kind in FORMS:
                page.goto(baseline.base + "/analysis/" + kind)
                baseline_panels[kind] = page.locator(".panel-head h3").all_text_contents()
            for path, label in (("/", "home"), ("/plant-specs", "plant"), ("/equipment", "equipment"), ("/analysis/pump", "pump")):
                page.goto(baseline.base + path)
                screenshot(page, out / f"original-{label}.png")
        finally:
            baseline.close()
        server = Server(ROOT, db, out / "modified.log")
        base = server.base
        try:
            for path, label in (("/", "home"), ("/plant-specs", "plant"), ("/equipment", "equipment")):
                page.goto(base + path)
                screenshot(page, out / f"modified-{label}.png")
            with urlopen(base) as response:
                assert response.read() == baseline_home
            for kind in FORMS:
                page.goto(base + "/analysis/" + kind)
                assert page.locator(".panel-head h3").all_text_contents() == baseline_panels[kind]
            toggle = page.locator("#theme-toggle")
            theme = page.locator("html").get_attribute("data-theme")
            toggle.click()
            other_theme = page.locator("html").get_attribute("data-theme")
            assert theme != other_theme
            page.goto(base + "/net-capex")
            assert page.locator("html").get_attribute("data-theme") == other_theme
            toggle.click()
            create(page, base, "UI-LIFECYCLE")
            materials(page, [("Feed", 500, 1)], [("Product", 500, 20), ("By-product", 100, 2)])
            page.goto(base + "/analysis/pump")
            assert page.locator('[name="cost_basis"]').is_visible()
            assert not page.locator('[name="installed_cost"]').is_visible()
            assert not page.locator('[name="motor_efficiency"]').is_visible()
            page.locator('[name="power_basis"]').select_option("shaft")
            assert page.locator('[name="motor_efficiency"]').is_visible()
            page.locator('[name="power_basis"]').select_option("electrical")
            page.locator("#use-metered-utility").check()
            assert page.locator('[name="metered_utility_cost"]').is_visible()
            page.locator("#use-metered-utility").uncheck()
            screenshot(page, out / "modified-pump.png")
            for kind in FORMS:
                equipment(page, base, kind, dict(tag_id=kind, cost_basis="installed", installed_cost=100, cost_source="Validation quote"))
            equipment(page, base, "pump", dict(tag_id="P2", purchase_cost=100, bare_module_factor=2,
                      cost_source="Validation quote", power=2, power_unit="kW", quantity=2))
            first = analysis(page, base, {}, check_offline=True)
            first_data = snapshot(db, first)
            assert len(first_data["equipment"]) == 19
            assert first_data["result"]["installed"] == 2200
            assert first_data["result"]["utility"] == 3200
            assert first_data["result"]["revenue"] == 10200
            page.screenshot(path=out / "modified-plant-report.png", animations="disabled")
            server.close()
            server = Server(ROOT, db, out / "modified.log", port=server.port)
            context.clear_cookies()
            page.goto(base + "/plant-specs")
            page.get_by_text("Open a saved project", exact=True).click()
            page.get_by_role("button", name="UI-LIFECYCLE · UI-LIFECYCLE").click()
            item = next(item for item in first_data["equipment"] if item["tag"] == "P2")
            equipment(page, base, "pump", {"tag_id": "P2", "quantity": 3}, edit=item["id"])
            page.goto(base + "/net-capex")
            assert "Project inputs changed" in page.locator("main").inner_text()
            second = analysis(page, base, {})
            assert snapshot(db, second)["result"]["installed"] == 2400
            page.goto(base + "/net-capex")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator(f'form[action="/equipment/{item["id"]}/remove"] button').click()
            third = analysis(page, base, {})
            assert snapshot(db, third)["result"]["installed"] == 1800
            assert snapshot(db, first) == first_data

            output = []
            for row in BENCHMARK["cases"]:
                case = dict(zip(BENCHMARK["case_columns"], row))
                capacity = case["feed_t_y"]
                project_quanta = (BENCHMARK["product_stream_19_kmol_h"] * BENCHMARK["mcl_molar_mass_kg_kmol"]
                                  * BENCHMARK["annual_hours"] * capacity / 10000)
                create(page, base, f"LUNDBERG-{capacity}", feed_capacity=f"{capacity} t/y para-cresol",
                       tariff=BENCHMARK["prices"]["electricity_usd_kwh"])
                feed = [(name, case[field] * 1e6 / price, price) for name, field, price in (
                    ("Para-cresol", "para_cresol_m", 1), ("Hydrogen", "hydrogen_m", 1.57),
                    ("Hydrogen peroxide solution", "peroxide_m", 0.8))]
                materials(page, feed, [("Methyl-ε-caprolactone", project_quanta, case["msp_usd_kg"])])
                if capacity == 10000:
                    for tag, kind, purchase, installed in BENCHMARK["base_schedule"]:
                        equipment(page, base, kind, dict(tag_id=tag, cost_basis="installed", purchase_cost=purchase,
                                  installed_cost=installed, cost_source="Supporting Information Table S3 grouped costs"))
                fixed = case["tci_m"] * 950000
                installed = case["installed_m"] * 1e6
                financial = BENCHMARK["financial"] | {"additional_capital": fixed - installed,
                            "plant_utility": sum(case[key] for key in ("steam_m", "cooling_m", "electricity_m")) * 1e6,
                            "other_opex": case["fixed_m"] * 1e6}
                if capacity == 10000:
                    schedule_report = analysis(page, base, financial, out / "lundberg-base-schedule.html")
                    schedule_result = snapshot(db, schedule_report)["result"]
                    assert schedule_result["installed"] == 23916544
                    output.append({"feed_t_y": capacity, "method": "SI S3 equipment schedule", **{
                        k: schedule_result[k] for k in ("installed", "tci", "opex", "msp")
                    }})
                    page.goto(base + "/net-capex")
                    while page.get_by_role("button", name="Remove", exact=True).count():
                        page.once("dialog", lambda dialog: dialog.accept())
                        page.get_by_role("button", name="Remove", exact=True).first.click()
                equipment(page, base, "vessel", dict(tag_id="TABLE-2", equipment_name="Plant aggregate cost input",
                          cost_basis="installed", installed_cost=installed, cost_source="Paper Table 2 plant aggregate"))
                report = analysis(page, base, financial, out / f"lundberg-{capacity}.html")
                result = snapshot(db, report)["result"]
                independent = benchmark_npv(case, fixed, project_quanta, result["msp"])
                assert math.isclose(result["tci"], case["tci_m"] * 1e6, abs_tol=.01)
                assert math.isclose(result["opex"], case["opex_m"] * 1e6, abs_tol=.01)
                assert abs(independent) < .01
                output.append({"feed_t_y": capacity, "method": "Paper Table 2 supplied costs",
                               "production_kg_y": project_quanta, "published_msp": case["msp_usd_kg"],
                               "reference_npv_at_app_msp": independent,
                               **{k: result[k] for k in ("installed", "tci", "opex", "msp")}})

            create(page, base, "LUNDBERG-VACUUM")
            materials(page, [], [])
            equipment(page, base, "pump", dict(tag_id="V-1", cost_basis="chapter16", pump_type="Single-Stage Steam-Jet Ejector",
                      pump_material="Carbon Steel", suction_torr=150, suction_mass_lb_h=480, bare_module_factor=2.2))
            equipment(page, base, "pump", dict(tag_id="V-2", cost_basis="chapter16", pump_type="Liquid Ring Vacuum Pump",
                      pump_material="SS304", suction_torr=50, suction_acfm=1250, bare_module_factor=2.2),
                      expected_error="50 to 350")
            report = analysis(page, base, {})
            result = snapshot(db, report)["result"]
            expected = 3058.52  # Independent Table 16.32 reference case, rounded to cents.
            assert math.isclose(result["purchase"], expected, abs_tol=.01)
            output.append({"feed_t_y": 10000, "method": "Independent Chapter 16 ejector",
                           "purchase": result["purchase"], "installed": result["installed"],
                           "liquid_ring": "Rejected at 1250 ACFM, source limit 350 ACFM"})
            assert not errors, errors
            (out / "benchmark-results.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
        finally:
            server.close()
            browser.close()
    print("Browser acceptance passed: 18 forms, restart, edit, removal, reports and literature cases.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium", type=Path, required=True)
    options = parser.parse_args()
    run(options.original.resolve(), options.output.resolve(), options.chromium.resolve())
