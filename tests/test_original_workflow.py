import re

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
    assert b"Financial Analysis" not in template.data
    endpoint = "/" + EQUIPMENT[kind][2].replace("_", "-")
    payload = auth | dict(tag_id="TEST", cost_basis="installed", installed_cost=200, cost_source="Quote")
    report = client.post(endpoint, data=payload)
    assert report.status_code == 200
    assert b"Net Present Value" not in report.data
    assert b"Installed capital contribution" in report.data
    assert client.post(endpoint, data=payload | {"save_equipment": "yes"}).status_code == 302
    assert EQUIPMENT[kind][0].encode() in client.get("/equipment").data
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
