import os
from pathlib import Path
import re
from secrets import token_urlsafe
import time

import pytest

from app import app
from hosted_auth import AuthError, Identity


ALICE = "1a000000-0000-4000-a000-000000000001"
BOB = "1a000000-0000-4000-a000-000000000002"
ADMIN = "1a000000-0000-4000-a000-000000000003"
TEST_PASSWORD = token_urlsafe(20)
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
        "email": f"{name}@example.invalid", "password": TEST_PASSWORD, "project_token": token(client, "/sign-in"),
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
    migration = (Path(__file__).resolve().parents[1] / "deploy" / "supabase.sql").read_text(encoding="utf-8")
    password = token_urlsafe(24)
    with psycopg.connect(dsn, autocommit=True) as connection:
        assert connection.execute("SELECT to_regnamespace('samavesh')").fetchone() == (None,)
        connection.execute(migration)
        connection.execute(sql.SQL("ALTER ROLE samavesh_app LOGIN PASSWORD {}").format(sql.Literal(password)))
        legacy = connection.execute(
            "INSERT INTO samavesh.projects(owner_id, code, specs) VALUES (%s, %s, %s) RETURNING id",
            (ALICE, "Earlier Supabase estimate", '{"project_name":"Earlier Supabase estimate"}'),
        ).fetchone()[0]
        legacy_report = connection.execute(
            "INSERT INTO samavesh.reports(project_id, revision, snapshot) VALUES (%s, 1, %s) RETURNING id",
            (legacy, '{"result":"Earlier report result"}'),
        ).fetchone()[0]

    offline = app.test_client()
    assert offline.post("/calculate-pump", data=PUMP).status_code == 200
    expected = offline.get("/equipment-list").json
    expected_combined = offline.get("/combined-results").get_data(as_text=True)

    monkeypatch.setitem(app.config, "SUPABASE_URL", "https://example.invalid")
    app_dsn = make_conninfo(dsn, user="samavesh_app", password=password)
    monkeypatch.setitem(app.config, "SAMAVESH_POSTGRES_DSN", app_dsn)
    monkeypatch.setitem(app.config, "SAMAVESH_ADMIN_USER_ID", ADMIN)
    users = {"alice@example.invalid": ALICE, "bob@example.invalid": BOB, "admin@example.invalid": ADMIN}

    def authenticate(email, password):
        if email not in users or password != TEST_PASSWORD:
            raise AuthError(400, "invalid_credentials")
        return Identity(users[email], "synthetic-session-" + users[email], int(time.time()) + 3600)

    monkeypatch.setattr("hosted_auth.authenticate", authenticate)
    provider_calls = []
    monkeypatch.setattr("hosted_auth.auth_request",
                        lambda path, **kwargs: provider_calls.append((path, kwargs)))

    guest = app.test_client()
    assert guest.get("/equipment").location == "/sign-in"
    alice, bob, admin = [sign_in(name) for name in ("alice", "bob", "admin")]
    a_id = create(alice, "Alice project")
    b_id = create(bob, "Bob project")
    assert b"Bob project" not in alice.get("/plant-specs").data
    assert b"Earlier Supabase estimate" in alice.get("/plant-specs").data
    assert b"Earlier Supabase estimate" not in bob.get("/plant-specs").data
    assert alice.get(f"/projects/{legacy}/details").status_code == 200
    assert bob.get(f"/projects/{legacy}/details").status_code == 404
    assert b"Earlier report result" in alice.get(f"/projects/{legacy}/reports/{legacy_report}").data
    assert bob.get(f"/projects/{legacy}/reports/{legacy_report}").status_code == 404
    assert bob.post(f"/projects/{a_id}/open", headers=ORIGIN, data={
        "project_token": token(bob, "/plant-specs"),
    }).status_code == 404
    assert alice.post("/calculate-pump", data=PUMP, headers={"Origin": "https://example.invalid"}).status_code == 403
    assert alice.post("/material-balance", data={"feed_name[]": "Feed test", "feed_cost[]": 2},
                      headers=ORIGIN).status_code == 302
    preview = alice.post("/calculate-pump", data=PUMP, headers=ORIGIN)
    assert preview.status_code == 200 and b"Save Equipment" in preview.data
    assert b"added to project equipment" not in preview.data
    assert alice.get("/equipment-list").json == []
    save = PUMP | {"project_token": token(alice, "/plant-specs"), "save_project": a_id,
                   "save_equipment": "yes", "_save_id": "preview-test"}
    assert alice.post("/calculate-pump", data=save | {"save_project": b_id}, headers=ORIGIN).status_code == 409
    assert b"Equipment saved" in alice.post("/calculate-pump", data=save, headers=ORIGIN).data
    assert alice.get("/equipment-list").json == expected
    assert alice.post("/calculate-pump", data=save, headers=ORIGIN).status_code == 200
    assert alice.get("/equipment-list").json == expected
    assert alice.post("/equipment-list/clear", headers=ORIGIN).status_code == 302
    assert alice.post("/equipment-list/add", data=PUMP, headers=ORIGIN).status_code == 302
    assert alice.get("/equipment-list").json[0]["npv"] is None
    report = alice.get("/combined-results")
    assert report.status_code == 200
    assert alice.get("/equipment-list").json == expected
    chart = rb'<script id="tea-data" type="application/json">(.*?)</script>'
    assert re.search(chart, report.data)[1] == re.search(chart, expected_combined.encode())[1]

    with psycopg.connect(dsn, autocommit=True) as connection:
        tables = ("projects", "equipment", "reports", "auth_sessions")
        selects = [sql.SQL("SELECT * FROM {} ORDER BY 1").format(sql.Identifier("samavesh", t)) for t in tables]
        populated = [connection.execute(query).fetchall() for query in selects]
        assert all(populated), "Migration replay must be checked with data in every table."
        for _ in range(2):
            connection.execute(migration)
            assert [connection.execute(query).fetchall() for query in selects] == populated
    with psycopg.connect(app_dsn) as connection:
        for table in tables:
            assert connection.execute("SELECT row_security_active(%s)", (f"samavesh.{table}",)).fetchone() == (True,)
        assert connection.execute(
            "SELECT has_table_privilege(current_user, 'samavesh.auth_sessions', 'UPDATE')"
        ).fetchone() == (False,)

    with alice.session_transaction() as state:
        assert state["active_project"] == a_id
        assert "equipment_list" not in state and "feedstocks" not in state
        assert "auth_session" in state and "account_id" not in state

    history = alice.get(f"/projects/{a_id}/reports")
    link = re.search(rb'href="(/projects/\d+/reports/\d+)"', history.data)[1].decode()
    original_snapshot = alice.get(link).data
    assert b"Clear Equipment List" not in original_snapshot
    assert bob.get(link).status_code == 404
    assert bob.get("/admin/projects").status_code == 403
    assert bob.get(f"/admin{link}").status_code == 403
    assert admin.get(f"/admin{link}").status_code == 200
    assert b"Sign Out" in admin.get("/admin/projects").data
    assert b"Sign Out" in alice.get(link).data
    assert b"Earlier Supabase estimate" in admin.get(f"/admin/projects/{legacy}").data
    assert b"Feed test" in admin.get(f"/admin/projects/{a_id}").data
    assert bob.get("/equipment-list").json == []
    assert b"Bob project" in admin.get(f"/admin/projects/{b_id}").data

    # A new session reloads the saved inputs. Clearing its dashboard keeps the report.
    cookie = alice.get_cookie(app.config["SESSION_COOKIE_NAME"])
    signout = alice.post("/sign-out", data={"project_token": token(alice, "/plant-specs")}, headers=ORIGIN)
    assert signout.status_code == 303 and signout.location == "/sign-in"
    assert provider_calls == [("logout?scope=local", {"access_token": "synthetic-session-" + ALICE})]
    assert alice.get(link).location == "/sign-in"
    replay = app.test_client()
    replay.set_cookie(app.config["SESSION_COOKIE_NAME"], cookie.value)
    assert replay.get(link).location == "/sign-in"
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
    assert re.search(chart, alice.get(link).data)[1] == re.search(chart, original_snapshot)[1]
