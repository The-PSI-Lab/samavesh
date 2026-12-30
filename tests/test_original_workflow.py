import json
import re
import sqlite3

import pytest

from app import app
from tea_engine.equipment_costs import EQUIPMENT, calculate_equipment
from tea_engine.plant import analyze, depreciation


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "PROJECT_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setitem(app.config, "TESTING", True)
    return app.test_client()


def token(client, page):
    response = client.get(page)
    assert response.status_code == 200
    return re.search(rb'name="project_token" value="([^"]+)"', response.data)[1].decode()


def new_project(client, code="TEST"):
    csrf = token(client, "/plant-specs")
    response = client.post("/plant-specs", data=dict(project_token=csrf, project_id=code,
                           user_name="Test", currency="USD", cost_year=2017, cepei=562.1,
                           operating_hours=8000, electricity_tariff=.1))
    assert response.status_code == 302
    with client.session_transaction() as state:
        return dict(project_token=csrf, project_record_id=state["active_project"])


@pytest.mark.parametrize("kind", EQUIPMENT)
def test_original_equipment_forms(client, kind):
    auth = new_project(client)
    template = client.get("/analysis/" + kind)
    assert template.status_code == 200
    assert b"Financial Analysis" in template.data
    endpoint = "/" + EQUIPMENT[kind][2].replace("_", "-")
    payload = auth | dict(tag_id="TEST", cost_basis="installed", installed_cost=200, cost_source="Quote")
    report = client.post(endpoint, data=payload)
    assert report.status_code == 200
    assert b"Net Present Value" not in report.data
    assert b"Installed capital contribution" in report.data
    assert client.post(endpoint, data=payload | {"save_equipment": "yes"}).status_code == 302
    assert b"TEST" in client.get("/net-capex").data
    duplicate = client.post(endpoint, data=payload | {"save_equipment": "yes", "tag_id": "test"})
    assert duplicate.status_code == 400
    assert b"unique within a project" in duplicate.data


@pytest.mark.parametrize("power,power_basis,motor,pump", [
    (10, "electrical", "", ""), (8, "shaft", 80, ""), (6, "hydraulic", 80, 75),
])
def test_electricity_efficiency_exactly_once(power, power_basis, motor, pump):
    specs = dict(currency="USD", operating_hours=8000, electricity_tariff=.1, cost_year=2017)
    inputs = dict(tag_id="P-1", cost_basis="manual", cost_source="Quote", purchase_cost=500,
                  bare_module_factor=3, maintenance_pct=2, quantity=2,
                  power=power, power_unit="kW", power_basis=power_basis, motor_efficiency=motor,
                  equipment_efficiency=pump, utility_cost_unit="$/MWh")
    row = calculate_equipment("pump", inputs, specs, {})
    assert row["installed_cost"] == 3000
    assert row["utilities"][0]["annual_kwh"] == pytest.approx(160000)
    assert row["utility_expenditure"] == pytest.approx(16000)
    assert row["maintenance"] == 60


def test_plant_analysis_and_history(client):
    auth = new_project(client)
    assert client.post("/material-balance", data=auth | {
        "feed_name[]": "Feed", "feed_quantity[]": 80, "feed_cost[]": 1,
        "prod_name[]": "Product", "prod_quantity[]": 100, "prod_cost[]": 2,
    }).status_code == 302
    entry = auth | dict(tag_id="P-1", cost_basis="installed", installed_cost=100, cost_source="Quote",
                        save_equipment="yes")
    assert client.post("/calculate-pump", data=entry).status_code == 302
    assert client.post("/net-capex", data=auth | dict(plant_life=2, discount_rate=10)).status_code == 302
    assert b"108.26" in client.get("/net-capex").data
    downloaded = client.get("/reports/1?download=1")
    assert downloaded.status_code == 200
    assert downloaded.headers["Content-Disposition"].endswith('samavesh-tea-1.html"')
    assert client.post("/equipment/1/remove", data=auth).status_code == 302
    current = client.get("/net-capex")
    assert b"Project inputs changed" in current.data
    assert b"108.26" not in current.data
    assert downloaded.data == client.get("/reports/1?download=1").data


def test_no_payback_irr_or_msp_without_revenue():
    costs = dict(purchase_cost=None, installed_cost=100, utility_expenditure=8,
                 maintenance=0, other_opex=0, avoided_expenditure=0, export_revenue=0)
    result = analyze({"materials": {}}, [{"outputs": costs}], {"plant_life": 2})
    assert not result["purchase_complete"]
    assert all(result[key] is None for key in ("msp", "irr", "payback", "discounted_payback"))
    assert result["npv"] == pytest.approx(-100 - 8 / 1.1 - 8 / 1.1 ** 2)


def test_half_year_depreciation():
    assert depreciation(1000, 5, "declining_150") == pytest.approx([150, 255, 178.5, 166.6, 166.6, 83.3])


def test_missing_chapter_file_preserves_manual_workflow(client, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "CHAPTER16_DATA", str(tmp_path / "missing.json"))
    auth = new_project(client)
    form = client.get("/analysis/pump").data
    assert b"requires an authorized local coefficient file" in form
    assert b'<option value="chapter16">' not in form
    entry = auth | dict(tag_id="P-1", save_equipment="yes")
    assert client.post("/calculate-pump", data=entry | {"cost_basis": "chapter16"}).status_code == 400
    response = client.post("/calculate-pump", data=entry | {
        "cost_basis": "manual", "purchase_cost": 100, "bare_module_factor": 2, "cost_source": "Test quote",
    })
    assert response.status_code == 302
    assert client.post("/net-capex", data=auth).status_code == 302
    assert client.get("/reports/1?download=1").status_code == 200


def test_original_pump_form_lists_plant_inputs_and_saves_without_new_fields(client):
    csrf = token(client, "/plant-specs")
    assert client.post("/plant-specs", data=dict(
        project_token=csrf, project_id="LIVE", user_name="Test",
    )).status_code == 302
    with client.session_transaction() as state:
        auth = dict(project_token=csrf, project_record_id=state["active_project"])
    response = client.post("/calculate-pump", data=auth | dict(
        purchase_cost=100, bare_module_factor=2, contingency_pct=10,
        discount_rate=12, plant_life=20, currency="USD", save_equipment="yes",
    ))
    assert response.status_code == 302
    capex = client.get("/net-capex").data
    assert b"Net CapEx Calculation" in capex
    assert b'PUMP-' in capex
    assert b'name="discount_rate" value="12.0"' in capex
    assert b"name=\"plant_life\" value=\"20\"" in capex


def test_pump_report_uses_saved_capital_costs_and_calculates_sensitivities(client):
    auth = new_project(client)
    entry = auth | dict(tag_id="P-101", purchase_cost=10000, bare_module_factor=2,
                        power=5, power_unit="kW", maintenance_pct=5)
    preview = client.post("/calculate-pump", data=entry).data
    for text in (b"10,000.00", b"2.000", b"20,000.00", b"40,000.00", b"4,000.00", b"1,000.00"):
        assert text in preview
    assert client.post("/calculate-pump", data=entry | {"save_equipment": "yes"}).status_code == 302
    plant = auth | dict(contingency_pct=18, working_capital_pct=15, discount_rate=10, plant_life=2)
    assert client.post("/net-capex", data=plant).status_code == 302

    with sqlite3.connect(app.config["PROJECT_DB"]) as db:
        snapshot = json.loads(db.execute("SELECT snapshot FROM reports").fetchone()[0])
        result = snapshot["result"]
        charts = snapshot["charts"]
        assert result["installed"] == 20000
        assert result["contingency"] == 3600
        assert result["working"] == pytest.approx(23600 * 15 / 85)
        assert result["maintenance"] == 1000
        assert sum(charts["capex_breakdown"]["values"]) == pytest.approx(result["tci"])
        assert sum(charts["opex_breakdown"]["values"]) == result["opex"]
        sensitivity = charts["npv_sensitivity"]
        center = sensitivity["pct_changes"].index(0)
        assert sensitivity["utility"][center] == pytest.approx(result["npv"])
        assert sensitivity["purchase"][center] == pytest.approx(result["npv"])
        assert sensitivity["utility"][-1] == pytest.approx(result["npv"] - 2000 / 1.1 - 2000 / 1.1**2)
        increased_working = 35400 * 15 / 85
        assert sensitivity["purchase"][-1] == pytest.approx(
            -35400 - increased_working - 5500 / 1.1 + (increased_working - 5500) / 1.1**2
        )
        rates = charts["discount_sensitivity"]
        assert rates["npv"][rates["rates"].index(10)] == pytest.approx(result["npv"])

        # Reports made before charts were stored still open using their saved data.
        del snapshot["charts"]
        db.execute("UPDATE reports SET snapshot=?", (json.dumps(snapshot),))

    report = client.get("/reports/1?download=1")
    assert report.status_code == 200
    for chart in ("capex", "opex", "cashflow", "cumulative", "npv-sens", "discount-sens"):
        assert f'id="chart-{chart}"'.encode() in report.data
    assert b"27,764.71" in report.data


def test_priced_material_requires_explicit_annual_mass(client):
    auth = new_project(client)
    material = auth | {"feed_name[]": "Feed", "feed_cost[]": "2", "feed_quantity[]": ""}
    response = client.post("/material-balance", data=material)
    assert response.status_code == 400
    assert b"Enter annual mass for Feed" in response.data
    assert client.post("/material-balance", data=material | {"feed_quantity[]": "0"}).status_code == 302
