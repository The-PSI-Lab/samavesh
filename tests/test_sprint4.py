import json
import sqlite3
from pathlib import Path

from tea_engine import plant

import pytest

from app import app
from tea_engine.project_store import migrate


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "LOCAL_PROJECTS", True)
    monkeypatch.setitem(app.config, "PROJECT_DB", tmp_path / "projects.sqlite3")
    return app.test_client(), app.extensions["local_projects_token"]


def test_migrate_old_revision_without_rewriting_it():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE revisions(project,revision,snapshot,created_at,PRIMARY KEY(project,revision))")
    db.execute("INSERT INTO revisions VALUES('alpha',1,'original bytes','2026-01-01')")
    db.commit()
    migrate(db)
    migrate(db)
    assert db.execute("SELECT * FROM project_registry").fetchone() == ("alpha", 0, "2026-01-01")
    assert db.execute("SELECT snapshot FROM revisions").fetchone() == ("original bytes",)


def test_project_lifecycle(workspace):
    client, token = workspace
    project = client.post("/projects/demo", data={"token": token}).location
    def post(group, revision, **fields):
        return client.post(project, data=dict(token=token, group=group, revision=revision, **fields))
    assert post("archive", 1).status_code == 303
    assert post("finance", 2).status_code == 409
    assert post("restore", 1).status_code == 409
    clone = post("duplicate", 2, name="Second plant").location
    assert b"Second plant" in client.get(clone).data
    assert post("restore", 2).status_code == 303
    assert post("delete", 3, confirm="wrong").status_code == 422
    assert post("delete", 3, confirm=project.split("/")[-1]).status_code == 303
    assert client.get(project + "/revisions/1").status_code == 404
    assert client.get(clone).status_code == 200

@pytest.mark.parametrize("family", plant.EQUIPMENT_TYPES)
def test_project_equipment_utility_and_revision(workspace, family):
    client, token = workspace
    pilot = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    basis = dict(pilot["basis"], electricity_tariff=8)
    route = client.post("/projects/", data=dict(basis, token=token)).location
    entry = dict(pilot["equipment"][0], type=family, electrical_kw=2, utility_source="meter", quantity=3)
    def submit(revision, group, payload):
        return client.post(route, data=dict(payload, token=token, group=group, revision=revision))
    assert submit(1, "equipment", entry).status_code == 303
    assert b"48,000.00" in client.get(route).data
    assert submit(2, "equipment", dict(entry, action="add")).status_code == 422
    assert submit(2, "equipment", dict(entry, hours_override=200, tariff_override=4)).status_code == 303
    assert submit(3, "basis", dict(basis, electricity_tariff=9)).status_code == 303
    assert b"4,800.00" in client.get(route).data
    assert b"48,000.00" in client.get(route + "/revisions/2/report").data
    assert submit(4, "equipment", entry).status_code == 303
    assert b"54,000.00" in client.get(route).data


def test_material_period_and_recycle():
    row = {"kind":"Purchased feedstock","line_id":"F","name":"Water","period":"day",
           "quantity":3,"quantity_unit":"t","source":"balance","rate":5}
    purchased = plant.material_entry(row)
    internal = plant.material_entry(dict(row, kind="Recycle", line_id="R"))
    result = plant.material_expenses({"materials":[purchased, internal]}, {"hours":8000,"operating_days":300})
    assert len(result) == 1
    assert result[0]["quantity"] * result[0]["rate"] == 4500


def test_retired_web_routes(workspace):
    client, _ = workspace
    assert client.get("/").location == "/projects/"
    assert client.get("/analysis/pump").status_code == 404
    assert client.post("/calculate-pump").status_code == 404
    assert client.get("/engineering/pump").status_code == 404

def test_model_scope_switching_and_immutable_revision(workspace):
    from plant_projects import database
    from tea_engine.correlations import install
    client, token = workspace
    pilot = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    route = client.post("/projects/", data=dict(pilot["basis"], token=token)).location
    project = route.split("/")[-1]
    source = dict(library="synthetic",version="1",family="Pump",subtype="test",material="steel",
                  driver="flow",unit="m3/h",currency="INR",year=2026,minimum=2,maximum=10,
                  a=100,b=20,form="linear",source="synthetic arithmetic",reviewer="test operator",
                  limitations="test only",rights="local evaluation")
    with app.app_context(), database() as db:
        install(db,project,source)
        with pytest.raises(sqlite3.IntegrityError):
            install(db,project,source)
    form = dict(pilot["equipment"][0], subtype="test",material="steel", mode="correlation",
                maintenance_purchase_pct=5,correlation_id=1,driver_unit="m3/h",driver_value=4,group="equipment",token=token,revision=1)
    assert client.post(route,data=dict(form, driver_value=11)).status_code == 422
    other = client.post("/projects/demo", data={"token":token}).location
    assert client.post(other, data=form).status_code == 422
    assert client.post(route,data=form).status_code == 303
    assert b"360.00" in client.get(route).data
    assert client.post(route,data=dict(form, revision=2, mode="user supplied",unit_cost=120)).status_code == 303
    assert b"240.00" in client.get(route).data
    with app.app_context(), database() as db:
        from plant_projects import snapshot
        _, before = snapshot(db, project, 2)
        _, after = snapshot(db, project, 3)
    assert before["calculated"]["opex"] == pytest.approx(18)
    assert after["calculated"]["opex"] == pytest.approx(12)

    assert b"360.00" in client.get(route+"/revisions/2/report").data
    finance = dict(group="finance",token=token,revision=3,contingency=0,working_capital=0,
                   depreciable_capital=0,construction=1,years=2,utilization=100,product_price=0,
                   baseline_revenue=0,tax=0,discount=10,residual=0,price_basis="real")
    assert client.post(route,data=finance).status_code == 303
    assert client.post(route,data=dict(form,revision=4)).status_code == 303
    with app.app_context(), database() as db:
        _, manual = snapshot(db,project,4)
        _, model = snapshot(db,project,5)
    with app.app_context(), database() as db:
        install(db, project, dict(source, version="2", b=30))
    assert client.post(route, data=dict(form, revision=5, correlation_id=2)).status_code == 303
    with app.app_context(), database() as reopened:
        _, revised = snapshot(reopened, project, 6)
        assert snapshot(reopened, project, 5)[1] == model
    assert revised["equipment"][0]["correlation"]["version"] == "2"
    for data, capital, upkeep in ((manual,240,12),(model,360,18),(revised,440,22)):
        actual = data["calculated"]
        assert actual["capex"]["total"] == capital
        assert actual["finance"]["npv"] == pytest.approx(-capital-upkeep/1.1-upkeep/1.1**2)


def test_organization_boundaries(workspace, monkeypatch):
    import re
    client, _ = workspace
    monkeypatch.setitem(app.config,"ORGANIZATION_MEMBERS",{"alice":"A","bob":"B","carol":"A"})
    alice = {"REMOTE_USER":"alice"}
    bob = {"REMOTE_USER":"bob"}
    assert client.get("/projects/",headers={"X-Remote-User":"alice"}).status_code == 403
    def get_token(identity):
        page = client.get("/projects/",environ_overrides=identity)
        return re.search(rb'name="token" value="([^"]+)"',page.data)[1].decode()
    token_a, token_b = get_token(alice), get_token(bob)
    carol = {"REMOTE_USER":"carol"}
    assert len({token_a, token_b, get_token(carol)}) == 3
    project = client.post("/projects/demo",data={"token":token_a},environ_overrides=alice).location
    for suffix in ("","/revisions/1","/revisions/1/export","/revisions/1/report"):
        assert client.get(project+suffix,environ_overrides=bob).status_code == 404
    assert client.post(project,data={"token":token_b,"revision":1,"group":"archive"},environ_overrides=bob).status_code == 404
    assert client.get(project,environ_overrides=alice).status_code == 200
    assert client.get(project,environ_overrides=carol).status_code == 200
    assert client.post(project,data={"token":token_a,"revision":1,"group":"archive"},environ_overrides=carol).status_code == 400

@pytest.mark.parametrize("family",plant.EQUIPMENT_TYPES)
def test_brownfield_utility_and_export_project(workspace,family):
    client,token=workspace
    pilot=json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    route=client.post("/projects/",data=dict(pilot["basis"],basis="brownfield",electricity_tariff=2,token=token)).location
    entry=dict(pilot["equipment"][0],type=family,quantity=1,electrical_kw=20,baseline_kw=100,
               utility_source="Externally supplied purchased demand, after recovery")
    assert client.post(route,data=dict(entry,revision=1,group="equipment",token=token)).status_code==303
    export=dict(line_id="power-sales",category="Energy export",behavior="variable",area="Site",
                quantity_unit="kWh",quantity=100,baseline_quantity=0,rate=3,source="Synthetic export agreement")
    assert client.post(route,data=dict(export,revision=2,group="operating",token=token)).status_code==303
    from plant_projects import database,snapshot
    with app.app_context(),database() as db:
        _,data=snapshot(db,route.split("/")[-1])
    r=data["calculated"]
    assert r["opex"]==39700
    assert r["baseline_opex"]==200000
    assert r["baseline_opex"]-r["opex"]==160300

def test_library_import_and_quadratic_source(workspace):
    import math
    from plant_projects import database
    from tea_engine import correlations
    client, token = workspace
    route = client.post("/projects/demo",data={"token":token}).location
    project = route.split("/")[-1]
    model = dict(library="Synthetic filter", version="1", family="Filter", subtype="drum",
                 material="steel",driver="filter area",unit="ft2",currency="INR",year=2026,
                 minimum=10,maximum=800,a=4,b=.5,c=.1,form="log-quadratic",source="Synthetic QA",
                 reviewer="Test",limitations="Arithmetic only",rights="local evaluation")
    sample = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]["equipment"][0]
    form = dict(sample,type="Filter",subtype="drum",material="steel",driver_unit="ft2",driver_value=100,
                scope="purchase only",correlation_id=1)
    with app.app_context(), database() as db:
        assert correlations.install_library(db,project,[model]) == 1
        assert correlations.install_library(db,project,[model]) == 0
        with pytest.raises(ValueError,match="new version"):
            correlations.install_library(db,project,[dict(model,c=.2)])
        expected = math.e**4 * 100**.5 * math.e**(.1*math.log(100)**2)
        assert correlations.apply(db,project,form)["unit_cost"] == pytest.approx(expected)

@pytest.mark.parametrize("change", [
    {"operating_hours":9000},
    {"hours_override":9000},
    {"source_currency":"XYZ"},
    {"unit_cost":""},
    {"electrical_kw":-1},
    {"thermal_kw":-1},
    {"source_currency":"USD","fx":""},
    {"source_currency":"USD","fx":80,"adjustment_basis":""},
    {"source_currency":"INR","fx":80,"adjustment_basis":"unneeded FX"},
])
def test_project_rejects_invalid_purchase_and_operating_inputs(workspace, change):
    client,token=workspace
    pilot=json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    basis = pilot["basis"]
    if "operating_hours" in change:
        assert client.post("/projects/",data=dict(basis, hours=change["operating_hours"],token=token)).status_code==422
        return
    route=client.post("/projects/",data=dict(basis,token=token)).location
    item=dict(pilot["equipment"][0],group="equipment",revision=1,token=token)
    assert client.post(route,data=item | change).status_code==422
    assert client.get(route+"/revisions/2").status_code==404

def test_catalogue_and_conditioned_models(workspace):
    from plant_projects import database, snapshot
    from tea_engine.correlations import install
    from tea_engine.equipment_catalogue import SPECIFICATIONS
    assert set(SPECIFICATIONS) == set(plant.EQUIPMENT_TYPES)
    client, token = workspace
    pilot = json.loads(Path("validation/synthetic_pilots.json").read_text("utf8"))["pilot_c"]
    route = client.post("/projects/", data=dict(pilot["basis"], token=token)).location
    project = route.rsplit("/", 1)[-1]
    model = dict(library="Synthetic fan",version="1",family="Fan",subtype="axial",material="steel",
                 driver="flow",unit="m3/h",currency="INR",year=2026,minimum=2,maximum=10,
                 a=100,b=20,form="linear",source="synthetic arithmetic",reviewer="test operator",
                 limitations="test only",rights="local evaluation",
                 condition={"label":"Head","unit":"in H2O","minimum":0,"maximum":4})
    with app.app_context(), database() as db:
        install(db,project,model)
    form = dict(pilot["equipment"][0], type="Fan",subtype="axial",material="steel", mode="correlation",
                correlation_id=1,driver_unit="m3/h",driver_value=4,group="equipment",token=token,revision=1)
    assert client.post(route,data=form).status_code == 422
    assert client.post(route,data=dict(form,condition_value=4.01)).status_code == 422
    assert client.post(route,data=dict(form,condition_value=4)).status_code == 303
    with app.app_context(), database() as reopened:
        _, historical = snapshot(reopened,project,2)
    item = historical["equipment"][0]
    assert item["unit_cost"] == 180
    assert item["correlation"]["condition"]["value"] == 4
