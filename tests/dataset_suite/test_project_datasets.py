"""Replay externally supplied dataset duties and costs through immutable project revisions."""
import json
from pathlib import Path

import pytest
from conftest import EQUIPMENT
from plant_projects import database, snapshot


@pytest.mark.parametrize("case", EQUIPMENT, ids=lambda item:item["id"])
def test_project_dataset_reconciliation(case,local_app):
    fields = {k:v["value"] for k,v in case["fields"].items()}
    expected = {k:v["value"] for k,v in case["expected"].items()}
    template = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    client = local_app.test_client()
    token = local_app.extensions["local_projects_token"]
    basis = dict(template["basis"],name=case["id"],hours=fields["operating_hours"],currency=fields["currency"])
    route = client.post("/projects/",data=dict(basis,token=token)).location
    revision = 1
    def save(group,**values):
        nonlocal revision
        response = client.post(route,data=dict(values,group=group,revision=revision,token=token))
        assert response.status_code == 303,response.data
        revision += 1
    purchase = fields["purchase_cost"]
    installed = purchase * fields["bare_module_factor"]
    fixed = installed*(1+fields["contingency_pct"]/100)
    working = fixed*fields["working_capital_pct"]/100
    item = dict(template["equipment"][0],type=case["name"],quantity=1,tag="EQ",unit_cost=purchase,
                source_currency=basis["currency"],maintenance_per_item=(fixed+working)*fields["maintenance_pct"]/100,
                utility_source=case["sheet"])
    # Original sizing is external to this workflow. Replay the worksheet's supplied normalized duty.
    if case["name"] == "Distillation column":
        item.update(thermal_kw=fields["reboiler_duty"],thermal_utility="Steam",thermal_tariff_override=fields["utility_cost"])
        save("operating",line_id="condenser",category="Cooling water",area="Processing",quantity_unit="kWh",
             quantity=fields["condenser_duty"]*basis["hours"],rate=fields["cooling_cost"],behavior="variable",source=case["sheet"])
    elif case["name"] in ("Heat exchanger","Dryer","Reactor","Vessel","Adsorber"):
        item.update(thermal_kw=expected["Purchased load"],thermal_utility="Steam",thermal_tariff_override=fields["utility_cost"])
    else:
        item.update(electrical_kw=expected["Purchased load"],tariff_override=fields["utility_cost"])
    save("equipment",**item)
    save("capital",line_id="install",tag="EQ",category="Installation",amount=installed-purchase,boundary="ISBL",source=case["sheet"])
    save("finance",contingency=fields["contingency_pct"],working_capital=working,depreciable_capital=0,
         construction=1,years=fields["plant_life"],utilization=100,product_price=0,baseline_revenue=0,
         tax=0,discount=fields["discount_rate"],residual=0,price_basis="real")
    with local_app.app_context(),database() as db:
        _,data=snapshot(db,route.split("/")[-1])
    r=data["calculated"]
    for actual,key in [(r["direct"],"Bare module cost"),(r["capex"]["fci"],"Fixed capital investment"),
                       (r["capex"]["total"],"Total capital investment"),(r["opex"],"Annual operating expenditure")]:
        assert actual == pytest.approx(expected[key])
    rows = r["operating"]
    assert sum(line["extended"] for line in rows if line["category"] == "Maintenance") == pytest.approx(expected["Annual maintenance"])
    assert sum(line["extended"] for line in rows if line["category"] != "Maintenance") == pytest.approx(expected["Annual purchased utility cost"])
    assert r["capex"]["working"] == pytest.approx(expected["Working capital"])
    rate = fields["discount_rate"] / 100
    years = fields["plant_life"]
    expected_npv = -expected["Total capital investment"] - sum(
        expected["Annual operating expenditure"] / (1 + rate)**year for year in range(1, years + 1)
    ) + expected["Working capital"] / (1 + rate)**years
    assert r["finance"]["npv"] == pytest.approx(expected_npv)
    irr = r["finance"]["irr"]
    if expected["Working capital"] <= expected["Annual operating expenditure"]:
        assert irr is None
    else:
        assert irr is not None and -1 < irr < 0
        # Bring all cash flows to the terminal year. Near -100% IRR this avoids
        # subtracting very large, nearly equal present values.
        lower, upper = 0.0, 1.0
        for _ in range(70):
            factor = (lower + upper) / 2
            terminal_value = expected["Working capital"] - (
                expected["Total capital investment"] * factor**years
                + expected["Annual operating expenditure"] * sum(factor**year for year in range(years))
            )
            if terminal_value > 0:
                lower = factor
            else:
                upper = factor
        assert irr == pytest.approx((lower + upper) / 2 - 1, abs=1e-9)
    assert client.get(route+f"/revisions/{revision}/report").status_code == 200

@pytest.mark.browser
def test_all_project_equipment_forms(chromium):
    from scripts.validation_browser import fill_form
    from tea_engine import plant
    browser, url = chromium
    with browser.new_context(viewport={"width":1280,"height":900}) as context:
        page = context.new_page()
        page.goto(url)
        page.get_by_role("button",name="Open a synthetic demo project").click()
        sample=json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]["equipment"][0]
        for index,family in enumerate(plant.EQUIPMENT_TYPES):
            page.locator("#equipment-form summary").click()
            form=page.locator("#equipment-form form")
            form.locator("[name=mode]").select_option("user supplied")
            tag=f"TEST-{index}"
            assert not fill_form(form,dict(sample,type=family,tag=tag))
            form.get_by_role("button",name="Save equipment",exact=True).click()
            page.get_by_role("link",name="Edit "+tag,exact=True).wait_for()
        page.reload()
        assert page.get_by_role("link",name="Edit TEST-",exact=False).count()==18
        project_url = page.url
        page.get_by_role("link", name="Edit TEST-0", exact=True).click()
        form = page.locator("#equipment-form form")
        assert form.locator("[name=quantity]").input_value() == str(sample["quantity"])
        form.locator("[name=quantity]").fill("3")
        form.get_by_role("button", name="Save equipment", exact=True).click()
        page.goto(project_url)
        page.get_by_role("link", name="Edit TEST-0", exact=True).click()
        assert page.locator("#equipment-form [name=quantity]").input_value() == "3"
        page.get_by_text("Remove a line in a new revision", exact=True).click()
        page.get_by_role("button", name="Remove equipment · TEST-0", exact=True).click()
        assert page.get_by_role("link", name="Edit TEST-0", exact=True).count() == 0
        page.goto(project_url)
        assert page.get_by_role("link", name="Edit TEST-", exact=False).count() == 17

        for width in (390, 768, 1280):
            page.set_viewport_size({"width":width,"height":900})
            assert page.locator("main").evaluate("el => el.scrollWidth <= document.documentElement.clientWidth")

@pytest.mark.browser
def test_inherited_control_reset_and_currency_change(chromium, local_app):
    browser, url = chromium
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(url)
        page.get_by_role("button",name="Open a synthetic demo project").click()
        page.wait_for_url("**/projects/*")
        path = "/projects/" + page.url.rsplit("/", 1)[-1]
        data = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]["basis"]
        client = local_app.test_client()
        token = local_app.extensions["local_projects_token"]
        assert client.post(path, data=dict(data, group="basis", revision=1, token=token, electricity_tariff=8)).status_code == 303
        page.reload()
        page.locator("#equipment-form summary").click()
        form = page.locator("#equipment-form form")
        hours = form.locator("[name=hours_override]")
        inherited = hours.input_value()
        assert inherited == "1000"
        hours.fill("250")
        form.get_by_role("button",name="Reset hours_override to project default").click()
        assert hours.input_value() == inherited
        assert form.evaluate("f => !new FormData(f).has('hours_override')")
        tariff = form.locator("[name=tariff_override]")
        assert tariff.input_value() == "8"
        tariff.fill("0")
        assert form.evaluate("f => new FormData(f).get('tariff_override')") == "0"
        form.get_by_role("button",name="Reset tariff_override to project default").click()
        assert tariff.input_value() == "8"
        assert form.evaluate("f => !new FormData(f).has('tariff_override')")
        form.locator("[name=mode]").select_option("user supplied")
        amount = form.locator("[name=unit_cost]")
        amount.fill("500")
        currency = form.locator("[name=source_currency]")
        currency.select_option("INR")
        assert amount.input_value() == "500"
        currency.select_option("USD")
        assert amount.input_value() == ""
        assert form.locator("[name=fx]").input_value() == ""
        form.get_by_role("button",name="Use project currency for a new source amount").click()
        assert currency.input_value() == "INR"
        assert form.locator("[name=fx]").input_value() == "1"

@pytest.mark.browser
def test_model_suggestions_preserve_edited_inputs(chromium, local_app):
    from plant_projects import database
    from tea_engine.correlations import install
    browser, url = chromium
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(url)
        page.get_by_role("button", name="Open a synthetic demo project").click()
        page.wait_for_url("**/projects/*")
        project = page.url.rsplit("/", 1)[-1]
        model = dict(library="Synthetic pump", version="1", family="Pump", subtype="rotary", methodology="Chapter 16",
                     material="steel", driver="Flow", unit="m3/h", currency="INR", year=2026,
                     minimum=1, maximum=40, a=10, b=2, form="linear", source="Synthetic QA",
                     reviewer="Test", limitations="Arithmetic only", rights="local evaluation")
        with local_app.app_context(), database() as db:
            install(db, project, model)
        page.reload()
        page.locator("#equipment-form summary").click()
        form = page.locator("#equipment-form form")
        form.locator("[name=type]").select_option("Pump")
        form.locator("[name=subtype]").fill("rotary")
        form.locator("[name=material]").fill("steel")
        form.locator("[name=material]").blur()
        assert form.locator("[name=correlation_id]").input_value()
        form.locator("[name=subtype]").fill("")
        form.locator("[name=material]").fill("Entered material")
        form.get_by_role("button", name="Fill empty model specification fields").click()
        assert form.locator("[name=subtype]").input_value() == "rotary"
        assert form.locator("[name=driver_unit]").input_value() == "m3/h"
        assert form.locator("[name=material]").input_value() == "Entered material"
        assert form.locator("[name=driver_value]").input_value() == ""
