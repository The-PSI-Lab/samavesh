
"""Independent Sprint 3 fixtures and isolated end-to-end workflows."""

from math import log10, pi

import pytest

from conftest import EQUIPMENT, OUTPUT, PLANTS
from scripts.validation_checks import inputs
from tea_engine import cost_methods, engineering, plant


COMMON = dict(hours=2000, tariff=.2, currency="USD", input_source="Synthetic independent fixture",
              provenance="User supplied", temperature_unit="degC")
PUMP = COMMON | dict(fluid="Water basis", flow=36, flow_unit="m3/h", density=1000, temperature=20,
                     head_mode="direct", head=30, pump_efficiency=75, motor_efficiency=90)
EXCHANGER = COMMON | dict(hot_fluid="Hot water basis", cold_fluid="Cold water basis", hot_flow=2,
                          cold_flow=2, hot_flow_unit="kg/s", cold_flow_unit="kg/s",
                          hot_density=1000, cold_density=1000, hot_cp=4200, cold_cp=4200,
                          hot_in=100, hot_out=70, cold_in=30, cold_out=60, phase="single phase",
                          closure=1, overall_u=500, fouling="Included in supplied U",
                          arrangement="counterflow", tube_od=25, tube_length=4, tube_count=45,
                          utility_basis="purchased duty")
QUOTE = dict(method="vendor quotation", equipment="Pump", manufacturer="SYNTHETIC QA",
             supplier="SYNTHETIC QA", model="QA case", country="Test only", currency="USD",
             source="Synthetic test record, no actual supplier or offer", source_date="2020-01-01",
             price=1000, capacity=20, capacity_unit="m3/h at matched head", scope="purchase only",
             quality="supplier quotation", rights="local evaluation")
PRICING = dict(estimate_method="vendor quotation", target_year=2020, target_currency="USD", boundary="ISBL")
PRODUCT = dict(line_id="ETOH", name="Ethanol", product_kind="product", unit="L", operating_basis="daily",
               periods=330, capacity=100000, line_utilization=90, saleable_pct=100, price=71.86,
               source="Independent fixture", currency="INR", price_basis="real")


def evidence(records, identifier, case, expected, actual, screens=None):
    passed = actual == pytest.approx(expected, abs=1e-7, rel=1e-10)
    records["checks"].append(dict(id=identifier, case=case, inputs="Sprint 3 independent fixture",
                                  expected=expected, actual=actual, status="pass" if passed else "fail",
                                  evidence="Independent arithmetic", screenshots=screens or []))
    assert passed


@pytest.mark.parametrize(("flow", "unit"), [(36, "m3/h"), (10, "kg/s"), (600, "L/min")])
def test_direct_pump_power_and_npsh(flow, unit, records):
    result = engineering.pump(PUMP | {"flow": flow, "flow_unit": unit, "vapor_pressure": 2.34,
                                     "vessel_pressure": 0, "vessel_pressure_basis": "gauge",
                                     "atmosphere": 101.325, "vessel_level": 1.2, "npsh_loss": .4})
    output = result["outputs"]
    evidence(records, f"pump-direct-{unit}", "Pump", [3 / 1000 * 980.665, 4.358511111111111, 1743.4044444444444,
             (101325 - 2340) / 9806.65 + 1.2 - .4], [output[label] for label in ("Hydraulic power (kW)", "Electrical input (kW)",
            "Annual utility expenditure", "Available NPSH (m)")])
    assert output["Surplus over vendor NPSH (m)"] is None
    assert "vendor required NPSH" in " ".join(result["warnings"])


@pytest.mark.parametrize("diameter", [100, 200])
def test_system_head_against_independent_darcy(diameter, records):
    viscosity = 200 if diameter == 200 else 1
    data = PUMP | dict(head_mode="system", head_endpoints="pipe", viscosity=viscosity, elevation=5,
                       suction_pressure=110, discharge_pressure=150, suction_pressure_basis="absolute",
                       discharge_pressure_basis="absolute")
    for side, length, k, scale in (("suction", 10, 1, 1), ("discharge", 30, 3, .8)):
        data.update({side + "_diameter": diameter * scale, side + "_length": length,
                     side + "_roughness": .02, side + "_k": k})
    equipment = engineering.pump(data)
    heads, velocity = [], []
    for d, length, k in ((diameter / 1000, 10, 1), (diameter * .0008, 30, 3)):
        v = .04 / (pi * d * d)
        r = 1e6 * v * d / viscosity
        f = 64 / r if r < 2000 else (-2 * log10(.00002 / (3.7 * d) + 5.74 * r**(-.9)))**-2
        velocity.append(v)
        heads.append((f * length / d + k) * v * v / 19.6133)
    target = 5 + 40000 / 9806.65 + (velocity[1]**2 - velocity[0]**2) / 19.6133 + sum(heads)
    evidence(records, f"pump-system-{diameter}", "Pump", target, equipment["outputs"]["Total dynamic head (m)"])
    assert equipment["details"]["Suction regime"] == ("laminar" if diameter == 200 else "turbulent")


def test_pump_boundaries_and_vendor_margin():
    with pytest.raises(ValueError, match="positive"):
        engineering.pump(PUMP | {"pump_efficiency": 0})
    with pytest.raises(ValueError, match="positive"):
        engineering.pump(PUMP | {"density": 0})
    with pytest.raises(ValueError, match="atmospheric pressure"):
        engineering.pump(PUMP | {"vapor_pressure": 2.34, "vessel_pressure": 0,
                                "vessel_pressure_basis": "gauge"})
    result = engineering.pump(PUMP | dict(vapor_pressure=2.34, vessel_pressure=100,
                              vessel_pressure_basis="absolute", vessel_level=0, npsh_loss=0,
                              vendor_npsh=9, vendor_source="Synthetic curve point", npsh_margin=2,
                              motor_factor=1.2, motor_source="Documented test sizing basis"))
    assert "not met" in " ".join(result["warnings"])
    assert result["outputs"]["Minimum motor shaft rating (kW)"] == pytest.approx(4.707192)


def test_exchanger_equal_approaches_and_tube_margin(records):
    calculated = engineering.exchanger(EXCHANGER)
    values = calculated["outputs"]
    expected = [252, 252, 40, 12.6, 41, 45 * pi / 10, (45 * pi / 10 / 12.6 - 1) * 100, 100800]
    evidence(records, "hx-equal-approaches", "Heat exchanger", expected, [values[label] for label in (
        "Hot-side duty (kW)", "Cold-side duty (kW)", "LMTD (K)", "Required outside area (m²)",
        "Preliminary tube count", "Geometric outside area (m²)", "Area margin (%)", "Annual utility expenditure")])
    result = engineering.exchanger(EXCHANGER | dict(cold_flow=3, cold_out=50, arrangement="multipass",
                                    correction=.8, correction_source="Synthetic documented factor",
                                    utility_basis="process recovery"))
    # Approaches are 50 and 40 K. ln(1.25) is approximately 0.22314355131420976.
    assert result["outputs"]["LMTD (K)"] == pytest.approx(10 / .22314355131420976)
    assert result["outputs"]["Required outside area (m²)"] == pytest.approx(252000 / (500 * .8 * 10 / .22314355131420976))
    assert result["outputs"]["Annual utility expenditure"] == 0


@pytest.mark.parametrize(("changed", "message"), [
    (dict(cold_flow=1), "discrepancy"), (dict(cold_in=75, cold_out=105), "terminal"),
    (dict(arrangement="multipass"), "correction"), (dict(arrangement="multipass", correction=1.2), "range"),
    (dict(phase="phase change"), "supported option"), (dict(tube_count=2.5), "whole number"),
])
def test_exchanger_rejects_unsupported_conditions(changed, message):
    with pytest.raises(ValueError, match=message):
        engineering.exchanger(EXCHANGER | changed)


def test_cost_worksheet_paths_and_negative_gates(records):
    quote = cost_methods.reference(QUOTE)
    result = cost_methods.build_up(quote, PRICING | dict(installation=200, installation_source="Independent fixture",
                                  contingency=10, contingency_source="10% from scoped direct",
                                  working=50, working_source="Test working capital"))
    evidence(records, "capital-quote", "Vendor quote ledger fixture", 1370, result["total"])
    historical = cost_methods.reference(QUOTE | dict(method="historical reference", quality="historical documented"))
    result = cost_methods.build_up(historical, PRICING | dict(
        estimate_method="capacity scaled reference", target_capacity=80, target_capacity_unit=QUOTE["capacity_unit"],
        range_min=10, range_max=100, exponent=.5, scaling_source="Synthetic comparable equipment rule",
        target_year=2025, base_index=100, target_index=120, index_source="Synthetic same-series index",
        target_currency="INR", fx=80, fx_source="Synthetic example exchange rate"))
    evidence(records, "capital-reference", "Historical scaling, index and FX", 192000, result["total"])
    assert result["entries"][0]["currency"] == "USD"
    for override, reason in (
        (dict(estimate_method="equipment correlation", target_capacity=101, range_min=10, range_max=100), "range"),
        (dict(estimate_method="equipment correlation"), "approved"),
        (dict(estimate_method="external dataset"), "approved"),
        (dict(installation=200, bare_module=2100), "overlap"),
        (dict(target_currency="INR"), "fx"),
    ):
        with pytest.raises(ValueError, match=reason):
            cost_methods.build_up(quote, PRICING | override)
    with pytest.raises(ValueError, match="overlapping"):
        cost_methods.build_up(quote | {"scope": "installed package"}, PRICING | {"installation": 50})
    with pytest.raises(ValueError, match="number"):
        cost_methods.reference(QUOTE | {"price": ""})


def ledger_lines(case):
    name = case["country"]
    currency = case["basis"]["currency"]
    ethanol = 71.86 if name == "India" else .34870710911275593
    ddgs = 18000 if name == "India" else 153
    shared = dict(currency=currency, operating_basis="daily", periods=330, line_utilization=90,
                  saleable_pct=100, source=f"Synthetic workbook {name} Finance price build-up")
    return [PRODUCT | shared | dict(price=ethanol),
            PRODUCT | shared | dict(line_id="DDGS", name="DDGS", product_kind="by-product", unit="t",
                                    capacity=82, price=ddgs)]


@pytest.mark.parametrize("case", PLANTS, ids=lambda case: case["country"])
def test_ethanol_sales_reconcile_blended_baseline_and_sensitivity(case, records):
    base = dict(basis=plant.design_basis(case["basis"]), finance=plant.assumptions(case["inputs"]),
                equipment=[plant.equipment_entry(row) for row in case["equipment"]],
                capital=[plant.capital_entry(row) for row in case["capital"]],
                operating=[plant.operating_entry(row) for row in case["operating"]])
    legacy = plant.estimate(base)
    products = [plant.revenue_entry(row) for row in ledger_lines(case)]
    current = plant.estimate(base | dict(revenue_mode="products", products=products))
    fiscal = current["finance"]
    evidence(records, case["id"] + "-split-revenue", "Ethanol and DDGS",
             [legacy["finance"]["rows"][-1]["revenue"], legacy["finance"]["npv"]],
             [current["total_revenue"], fiscal["npv"]])
    ddgs_delta = current["products"][1]["annual_revenue"] * .1
    # Test-only independent NPV from extracted expenditure, depreciation and appraisal inputs.
    after = 0
    for row in legacy["finance"]["rows"]:
        cash = row["cash"]
        if row["revenue"]:
            increased = row["revenue"] + ddgs_delta
            tax = max(0, increased - row["opex"] - row["depreciation"]) * base["finance"]["tax"]
            cash += ddgs_delta + row["tax"] - tax
        after += cash / (1 + base["finance"]["discount"])**row["year"]
    assert fiscal["product_sensitivity"][1]["values"][3]["npv"] == pytest.approx(after)
    assert fiscal["sensitivity"][2]["npv"] == pytest.approx(legacy["finance"]["npv"])
    repriced = [dict(products[0], price=fiscal["minimum_price"]), products[1]]
    zero_price_case = plant.estimate(base | dict(revenue_mode="products", products=repriced))
    assert abs(zero_price_case["finance"]["npv"]) < .01
    zero = plant.revenue_entry(PRODUCT | dict(name="CO₂", product_kind="CO2", price=0, currency=case["basis"]["currency"]))
    assert plant.estimate(base | dict(revenue_mode="products", products=[zero]))["total_revenue"] == 0
    with pytest.raises(ValueError, match="recovery"):
        plant.revenue_entry(PRODUCT | dict(name="CO₂", product_kind="CO2"))


def test_project_revenue_revision_and_quote_persistence(local_app):
    from plant_projects import database, snapshot

    client = local_app.test_client()
    token = {"token": local_app.extensions["local_projects_token"]}
    assert client.post("/projects/cost-references", data=QUOTE | token | {"action": "save"}).status_code == 303
    with local_app.app_context(), database() as connection:
        record_id, = connection.execute("SELECT id FROM cost_references").fetchone()
    rendered = client.post("/projects/cost-references", data=PRICING | token | {"action": "estimate", "record_id": record_id})
    assert rendered.status_code == 303
    estimate_page = client.get(rendered.location)
    assert estimate_page.status_code == 200 and b"Total capital investment" in estimate_page.data
    assert client.post("/projects/cost-references", data=PRICING | token |
                       {"action": "estimate", "record_id": record_id}).location == rendered.location
    location = client.post("/projects/demo", data=token).location
    key = location.rsplit("/", 1)[1]
    with local_app.app_context(), database() as connection:
        _, original = snapshot(connection, key)
    product = PRODUCT | {"currency": original["basis"]["currency"], "price_basis": original["finance"]["price_basis"]}
    one = client.post(location, data=product | token | dict(group="products", revision=1))
    assert one.status_code == 303
    two = client.post(location, data=token | dict(group="revenue_mode", mode="products", revision=2))
    assert two.status_code == 303
    assert client.get(location + "/revisions/3/report").status_code == 200
    with local_app.app_context(), database() as connection:
        _, old = snapshot(connection, key, 1)
        _, new = snapshot(connection, key, 3)
    assert old == original
    assert new["calculated"]["total_revenue"] == pytest.approx(2_134_242_000)
    assert b"Product revenue" in client.get(location + "/revisions/3/report").data


@pytest.mark.browser
@pytest.mark.equipment
@pytest.mark.parametrize(("model", "specs"), [("pump", PUMP), ("heat_exchanger", EXCHANGER)])
@pytest.mark.skip(reason="Standalone sizing UI retired in Sprint 4.")
def test_sizing_browser_at_desktop_and_mobile(model, specs, chromium, records):
    from scripts.validation_browser import fill_form, screen

    browser, url = chromium
    with browser.new_context(viewport={"width": 1440, "height": 900}) as context:
        page = context.new_page()
        page.set_default_timeout(8000)
        page.goto(url + "/analysis/" + model)
        page.get_by_role("link", name="Open engineering sizing").click()
        form = page.locator("form")
        assert not fill_form(form, specs)
        form.get_by_role("button", name="Calculate sizing").click()
        page.locator("#sizing-result").wait_for()
        page.get_by_text("Calculation details and provenance").click()
        for width in (1440, 390):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            file = screen(page, OUTPUT, f"engineering-{model}-{width}")
            evidence(records, f"sizing-browser-{model}-{width}", model, width, width, [file])


@pytest.mark.browser
@pytest.mark.equipment
@pytest.mark.skip(reason="Standalone equipment report and simulated mailbox retired with standalone finance.")
def test_simulated_print_approval_and_pdf(chromium, records):
    from scripts.validation_browser import fill_form, screen

    browser, url = chromium
    case = next(row for row in EQUIPMENT if row["id"] == "heat_exchanger-India")
    with browser.new_context(viewport={"width": 1440, "height": 900}) as context:
        page = context.new_page()
        page.set_default_timeout(8000)
        context.route("https://cdn.plot.ly/**", lambda route: route.abort())
        page.add_init_script("window.print = () => { window.approvedPrintCalled = true; }")
        page.goto(url + "/analysis/" + case["slug"])
        assert not fill_form(page.locator("form.analysis-form"), inputs(case))
        page.get_by_role("button", name="See Results", exact=False).click()
        page.get_by_role("button", name="PDF / Print").click()
        with page.expect_response(lambda response: response.url.endswith("/request-print-otp")) as pending:
            page.get_by_role("button", name="Request Permission OTP").click()
        approval = context.new_page()
        key = pending.value.json()["request_id"]
        approval.goto(url + "/professor/approve/" + key)
        approval.get_by_role("button", name="Approve & Generate OTP").click()
        approval.get_by_text("Approved", exact=True).first.wait_for()
        inbox = page.request.get(url + "/mock-mailbox").json()["emails"]
        otp = next(item["otp"] for item in inbox if item["id"] == key)
        page.locator("#otpInput").fill(otp)
        page.get_by_role("button", name="Verify & Print").click()
        page.wait_for_function("window.approvedPrintCalled === true")
        page.emulate_media(media="print")
        file = screen(page, OUTPUT, "sprint3-authorized-print")
        pdf = OUTPUT / "downloads" / "sprint3-authorized-equipment-report.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        page.pdf(path=str(pdf), format="A4", print_background=True)
        assert pdf.read_bytes().startswith(b"%PDF")
        evidence(records, "authorized-equipment-print", "Local simulated approval and PDF", 1, 1, [file])


@pytest.mark.browser
@pytest.mark.plant
def test_quote_and_product_ledger_via_browser(chromium, records):
    from scripts.validation_browser import fill_form, screen

    browser, url = chromium
    with browser.new_context(viewport={"width": 390, "height": 850}) as context:
        page = context.new_page()
        page.set_default_timeout(8000)
        page.goto(url + "/projects/")
        page.get_by_role("link", name="Equipment cost and quotation register").click()
        quote_form = page.locator("form").filter(has=page.get_by_role("button", name="Save reference"))
        assert not fill_form(quote_form, QUOTE)
        quote_form.get_by_role("button", name="Save reference").click()
        estimate = page.locator("form").filter(has=page.get_by_role("button", name="Calculate capital"))
        assert not fill_form(estimate, PRICING)
        estimate.get_by_role("button", name="Calculate capital").click()
        page.locator("#capital-estimate").wait_for()
        assert page.get_by_text("$1,000.00", exact=True).count()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        quote = screen(page, OUTPUT, "engineering-quote-ledger-390")
        page.goto(url + "/projects/")
        page.get_by_role("button", name="Open a synthetic demo project").click()
        page.get_by_text("Add or update a product revenue line").click()
        form = page.locator("form").filter(has=page.get_by_role("button", name="Save product"))
        currency = form.locator("[name=currency]").input_value()
        assert not fill_form(form, PRODUCT | {"currency": currency})
        form.get_by_role("button", name="Save product").click()
        page.get_by_text("Switch revenue model").click()
        activation = page.locator("form").filter(has=page.get_by_role("button", name="Save revenue model"))
        activation.locator("[name=mode]").select_option("products")
        activation.get_by_role("button", name="Save revenue model").click()
        page.get_by_role("heading", name="Product revenue", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        ledger = screen(page, OUTPUT, "engineering-product-ledger-390")
        evidence(records, "local-cost-product-workflows", "Local register and separate revenue UI", 2, 2, [quote, ledger])
