import os
from pathlib import Path
import re
from secrets import token_urlsafe

import pytest

from app import app


ALICE = "1a000000-0000-4000-a000-000000000001"
BOB = "1a000000-0000-4000-a000-000000000002"
ADMIN = "1a000000-0000-4000-a000-000000000003"
ORIGIN = {"Origin": "http://localhost"}
PUMP = {
    "tag_id": "P-101", "mode": "rigorous", "pump_shaft_power": 8, "motor_efficiency": 80,
    "purchase_cost": 10000, "bare_module_factor": 2, "contingency_pct": 0,
    "working_capital_pct": 0, "maintenance_pct": 0, "plant_life": 2, "discount_rate": 10,
    "operating_hours": 8000, "utility_cost": 0.10, "currency": "USD",
    "equipment": "pump", "equip_name": "Pump", "calc_route": "calculate_pump",
}


def test_original_master_pump_result(monkeypatch):
    monkeypatch.setitem(app.config, "SUPABASE_URL", "")
    client = app.test_client()
    assert client.post("/calculate-pump", data=PUMP).status_code == 200
    row = client.get("/equipment-list").json[0]
    # The deployed master uses shaft power as entered and values it as savings.
    assert row["savings"] == 6400
    assert row["tci"] == 20000
    assert row["npv"] == pytest.approx(-20000 + 6400 / 1.1 + 6400 / 1.1 ** 2)


def token(client, page):
    response = client.get(page)
    assert response.status_code == 200
    return re.search(rb'name="project_token" value="([^"]+)"', response.data)[1].decode()


def sign_in(name):
    client = app.test_client()
    response = client.post("/sign-in", headers=ORIGIN, data={
        "email": name, "password": "test", "project_token": token(client, "/sign-in"),
    })
    assert response.status_code == 303
    return client


def create(client, code):
    data = {"project_id": code, "user_name": "Test", "project_token": token(client, "/plant-specs")}
    assert client.post("/plant-specs", data=data, headers=ORIGIN).status_code == 302
    with client.session_transaction() as state:
        return state["active_project"]


def test_postgres_keeps_master_outputs_and_isolates_projects(monkeypatch):
    dsn = os.getenv("SAMAVESH_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Requires a disposable local PostgreSQL database.")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    options = conninfo_to_dict(dsn)
    assert options.get("host") in {"localhost", "127.0.0.1", "::1"} and not options.get("hostaddr")
    migration = Path(__file__).resolve().parents[1] / "deploy" / "supabase.sql"
    password = token_urlsafe(24)
    with psycopg.connect(dsn, autocommit=True) as connection:
        assert connection.execute("SELECT to_regnamespace('samavesh')").fetchone() == (None,)
        connection.execute(migration.read_text(encoding="utf-8"))
        connection.execute(sql.SQL("ALTER ROLE samavesh_app LOGIN PASSWORD {}").format(sql.Literal(password)))
        legacy = connection.execute(
            "INSERT INTO samavesh.projects(owner_id, code, specs) VALUES (%s, %s, %s) RETURNING id",
            (ALICE, "Earlier Supabase estimate", '{"project_name":"Earlier Supabase estimate"}'),
        ).fetchone()[0]

    offline = app.test_client()
    assert offline.post("/calculate-pump", data=PUMP).status_code == 200
    expected = offline.get("/equipment-list").json
    expected_combined = offline.get("/combined-results").get_data(as_text=True)

    monkeypatch.setitem(app.config, "SUPABASE_URL", "https://example.invalid")
    monkeypatch.setitem(app.config, "SAMAVESH_POSTGRES_DSN",
                        make_conninfo(dsn, user="samavesh_app", password=password))
    monkeypatch.setitem(app.config, "SAMAVESH_ADMIN_USER_ID", ADMIN)
    monkeypatch.setattr("hosted_auth.authenticate", lambda name, supplied: {
        ("alice", "test"): (ALICE, 4102444800),
        ("bob", "test"): (BOB, 4102444800),
        ("admin", "test"): (ADMIN, 4102444800),
    }.get((name, supplied)))

    guest = app.test_client()
    assert guest.get("/equipment").location == "/sign-in"
    alice, bob, admin = [sign_in(name) for name in ("alice", "bob", "admin")]
    a_id = create(alice, "Alice project")
    b_id = create(bob, "Bob project")
    assert b"Bob project" not in alice.get("/plant-specs").data
    assert b"Earlier Supabase estimate" not in alice.get("/plant-specs").data
    assert bob.post(f"/projects/{a_id}/open", headers=ORIGIN, data={
        "project_token": token(bob, "/plant-specs"),
    }).status_code == 404
    assert alice.post("/calculate-pump", data=PUMP, headers={"Origin": "https://example.invalid"}).status_code == 403
    assert alice.post("/material-balance", data={"feed_name[]": "Feed test", "feed_cost[]": 2},
                      headers=ORIGIN).status_code == 302
    assert alice.post("/equipment-list/add", data=PUMP, headers=ORIGIN).status_code == 302
    assert alice.get("/equipment-list").json[0]["npv"] is None
    report = alice.get("/combined-results")
    assert report.status_code == 200
    assert alice.get("/equipment-list").json == expected
    chart = rb'<script id="tea-data" type="application/json">(.*?)</script>'
    assert re.search(chart, report.data)[1] == re.search(chart, expected_combined.encode())[1]
    with alice.session_transaction() as state:
        assert state["active_project"] == a_id
        assert "equipment_list" not in state and "feedstocks" not in state

    history = alice.get(f"/projects/{a_id}/reports")
    link = re.search(rb'href="(/projects/\d+/reports/\d+)"', history.data)[1].decode()
    original_snapshot = alice.get(link).data
    assert b"Clear Equipment List" not in original_snapshot
    assert bob.get(link).status_code == 404
    assert bob.get("/admin/projects").status_code == 403
    assert bob.get(f"/admin{link}").status_code == 403
    assert admin.get(f"/admin{link}").status_code == 200
    assert b"Earlier Supabase estimate" in admin.get(f"/admin/projects/{legacy}").data
    assert b"Feed test" in admin.get(f"/admin/projects/{a_id}").data
    assert bob.get("/equipment-list").json == []
    assert b"Bob project" in admin.get(f"/admin/projects/{b_id}").data

    # A new session reloads the saved inputs. Clearing its dashboard keeps the report.
    alice = sign_in("alice")
    assert alice.post(f"/projects/{a_id}/open", headers=ORIGIN, data={
        "project_token": token(alice, "/plant-specs"),
    }).status_code == 303
    assert b"Feed test" in alice.get("/material-balance").data
    assert alice.get("/equipment-list").json == expected
    assert alice.post("/equipment-edit/0", data={"purchase_cost": 12000}, headers=ORIGIN).status_code == 302
    assert alice.get("/equipment-list").json[0]["purchase_cost"] == 12000
    assert alice.post("/equipment-list/clear", headers=ORIGIN).status_code == 302
    assert alice.get("/equipment-list").json == []
    assert alice.get(link).data == original_snapshot
