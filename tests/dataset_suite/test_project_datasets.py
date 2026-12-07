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
    assert r["finance"]["npv"] < 0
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

@pytest.mark.browser
def test_inherited_control_reset_and_currency_change(chromium):
    browser, url = chromium
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(url)
        page.get_by_role("button",name="Open a synthetic demo project").click()
        page.locator("#equipment-form summary").click()
        form = page.locator("#equipment-form form")
        hours = form.locator("[name=hours_override]")
        inherited = hours.input_value()
        assert inherited == "1000"
        hours.fill("250")
        form.get_by_role("button",name="Reset hours_override to project default").click()
        assert hours.input_value() == inherited
        assert form.evaluate("f => !new FormData(f).has('hours_override')")
        form.locator("[name=mode]").select_option("user supplied")
        amount = form.locator("[name=unit_cost]")
        amount.fill("500")
        currency = form.locator("[name=source_currency]")
        currency.select_option("INR")
        assert amount.input_value() == "500"
        currency.select_option("USD")
        assert amount.input_value() == ""
        assert form.locator("[name=fx]").input_value() == ""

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
        model = dict(library="Synthetic pump", version="1", family="Pump", subtype="rotary",
                     material="steel", driver="Flow", unit="m3/h", currency="INR", year=2026,
                     minimum=1, maximum=40, a=10, b=2, form="linear", source="Synthetic QA",
                     reviewer="Test", limitations="Arithmetic only", rights="local evaluation")
        with local_app.app_context(), database() as db:
            install(db, project, model)
        page.reload()
        page.locator("#equipment-form summary").click()
        form = page.locator("#equipment-form form")
        form.locator("[name=type]").select_option("Pump")
        form.locator("[name=correlation_id]").select_option(label=form.locator("[name=correlation_id] option").nth(1).inner_text())
        form.locator("[name=material]").fill("Entered material")
        form.get_by_role("button", name="Fill empty model specification fields").click()
        assert form.locator("[name=subtype]").input_value() == "rotary"
        assert form.locator("[name=driver_unit]").input_value() == "m3/h"
        assert form.locator("[name=material]").input_value() == "Entered material"
        assert form.locator("[name=driver_value]").input_value() == ""
