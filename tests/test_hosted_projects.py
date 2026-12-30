import os
from pathlib import Path
from secrets import token_urlsafe

import pytest

from app import app
from test_original_workflow import new_project, token


ALICE = "1a000000-0000-4000-a000-000000000001"
BOB = "1a000000-0000-4000-a000-000000000002"
ADMIN = "1a000000-0000-4000-a000-000000000003"


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setitem(app.config, "TESTING", True)
    monkeypatch.setitem(app.config, "SUPABASE_URL", "https://example.invalid")
    monkeypatch.setitem(app.config, "SAMAVESH_ADMIN_USER_ID", ADMIN)
    monkeypatch.setattr("hosted_auth.authenticate", lambda email, password: {
        ("alice@example.invalid", "test"): (ALICE, 4102444800),
        ("bob@example.invalid", "test"): (BOB, 4102444800),
        ("admin@example.invalid", "test"): (ADMIN, 4102444800),
    }.get((email, password)))
    return app


def sign_in(app, name):
    client = app.test_client()
    csrf = token(client, "/sign-in")
    response = client.post("/sign-in", data={"project_token": csrf, "email": f"{name}@example.invalid",
                                             "password": "test"})
    assert response.status_code == 303
    return client


def test_hosted_login_and_admin_gate(hosted):
    guest = hosted.test_client()
    assert guest.get("/plant-specs").location == "/sign-in"
    assert guest.get("/admin/projects").location == "/sign-in"
    assert guest.get("/mock-mailbox").status_code == 404
    assert guest.post("/sign-in", data={"email": "alice@example.invalid", "password": "test"}).status_code == 400
    csrf = token(guest, "/sign-in")
    assert guest.post("/sign-in", data={"project_token": csrf, "email": "alice@example.invalid",
                                       "password": "wrong"}).status_code == 401
    alice = sign_in(hosted, "alice")
    for path in ("/admin", "/admin/projects/1", "/admin/projects/1/reports/1?download=1"):
        response = alice.get(path)
        assert response.status_code == 403
        assert response.headers["Cache-Control"] == "private, no-store"
    assert alice.get("/professor/approve/example").status_code == 404
    with alice.session_transaction() as state:
        state["account_expires"] = 1
    assert alice.get("/net-capex").location == "/sign-in"


def test_postgres_workflow_and_cross_account_admin(hosted, monkeypatch):
    dsn = os.getenv("SAMAVESH_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Requires a disposable local Postgres database.")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    assert conninfo_to_dict(dsn).get("host") in {"127.0.0.1", "localhost", "::1"}
    migration = Path(__file__).resolve().parents[1] / "deploy" / "supabase.sql"
    schema_sql = migration.read_text(encoding="utf-8")
    role_password = token_urlsafe(24)
    with psycopg.connect(dsn, autocommit=True) as conn:
        assert conn.execute("SELECT to_regnamespace('samavesh')").fetchone() == (None,)
        conn.execute(schema_sql)
        conn.execute(sql.SQL("ALTER ROLE samavesh_app LOGIN PASSWORD {}").format(sql.Literal(role_password)))
    app_dsn = make_conninfo(dsn, user="samavesh_app", password=role_password)
    monkeypatch.setitem(hosted.config, "SAMAVESH_POSTGRES_DSN", app_dsn)

    alice = sign_in(hosted, "alice")
    bob = sign_in(hosted, "bob")
    admin = sign_in(hosted, "admin")
    a = new_project(alice, "Alice private plant")
    duplicate = alice.post("/plant-specs", data={"project_token": a["project_token"],
                           "project_id": "ALICE PRIVATE PLANT", "user_name": "Test"})
    assert duplicate.status_code == 400
    b = new_project(bob, "Bob private plant")
    assert new_project(bob, "Alice private plant")["project_record_id"] != a["project_record_id"]
    alice_id = a["project_record_id"]
    bob_id = b["project_record_id"]
    assert b"Bob private plant" not in alice.get("/plant-specs").data
    assert alice.post(f"/projects/{bob_id}/open", data=a).status_code == 404

    assert alice.post("/material-balance", data=a | {
        "feed_name[]": "Test feed", "feed_cost[]": 1, "feed_quantity[]": 100,
    }).status_code == 302
    pump = a | {"tag_id": "P-101", "cost_basis": "installed", "installed_cost": 1234,
                "cost_source": "Test quote", "save_equipment": "yes"}
    assert alice.post("/calculate-pump", data=pump).status_code == 302
    assert alice.post("/calculate-pump", data=pump | {"tag_id": "p-101"}).status_code == 400
    assert alice.post("/net-capex", data=a | {"plant_life": 5, "discount_rate": 10}).status_code == 302
    with psycopg.connect(dsn) as conn:
        report_id = conn.execute("SELECT id FROM samavesh.reports WHERE project_id = %s", (alice_id,)).fetchone()[0]
        item_id = conn.execute("SELECT id FROM samavesh.equipment WHERE project_id = %s", (alice_id,)).fetchone()[0]
    old_report = alice.get(f"/reports/{report_id}").data
    with psycopg.connect(dsn, autocommit=True) as conn:
        for role in ("anon", "authenticated"):
            if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone() is None:
                conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
        conn.execute("GRANT USAGE ON SCHEMA samavesh TO PUBLIC, anon, authenticated")
        conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA samavesh TO PUBLIC, anon, authenticated")
        conn.execute("GRANT DELETE ON samavesh.projects TO samavesh_app")
        conn.execute("GRANT UPDATE, DELETE ON samavesh.reports TO samavesh_app")
        conn.execute(schema_sql)
        conn.execute(schema_sql)
        for role in ("anon", "authenticated"):
            conn.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(role)))
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT id FROM samavesh.projects")
            conn.execute("RESET ROLE")
    with psycopg.connect(app_dsn, autocommit=True) as conn:
        for table in ("projects", "equipment", "reports"):
            assert conn.execute("SELECT row_security_active(%s)", (f"samavesh.{table}",)).fetchone() == (True,)
        for statement in (
            "DELETE FROM samavesh.projects",
            "UPDATE samavesh.reports SET revision = 0",
            "DELETE FROM samavesh.reports",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(statement)
    assert alice.get(f"/reports/{report_id}").data == old_report
    assert b"P-101" in alice.get("/net-capex").data
    assert bob.get(f"/reports/{report_id}?download=1").status_code == 404
    assert bob.get(f"/analysis/pump?edit={item_id}").status_code == 404
    assert bob.post(f"/equipment/{item_id}/remove",
                    data=b | {"project_record_id": alice_id}).status_code == 404
    bob_csrf = token(bob, "/plant-specs")
    assert bob.post(f"/projects/{alice_id}/open", data={"project_token": bob_csrf}).status_code == 404

    listing = admin.get("/admin/projects")
    assert b"Alice private plant" in listing.data and b"Bob private plant" in listing.data
    detail = admin.get(f"/admin/projects/{alice_id}")
    assert all(value in detail.data for value in (b"Test feed", b"P-101", b"1234", b"Saved plant reports"))
    assert admin.get(f"/admin/projects/{alice_id}/reports/{report_id}").status_code == 200
    assert admin.get(f"/admin/projects/{bob_id}/reports/{report_id}").status_code == 404
    assert admin.post(f"/admin/projects/{alice_id}", data={}).status_code == 405
    assert admin.post(f"/projects/{alice_id}/open",
                      data={"project_token": token(admin, "/plant-specs")}).status_code == 404
    assert alice.post("/sign-out", data=a).status_code == 303
    assert alice.get(f"/reports/{report_id}").location == "/sign-in"
    alice = sign_in(hosted, "alice")
    assert alice.post(f"/projects/{alice_id}/open",
                      data={"project_token": token(alice, "/plant-specs")}).status_code == 302
    assert alice.get(f"/reports/{report_id}").status_code == 200
    a["project_token"] = token(alice, "/plant-specs")
    assert alice.post("/calculate-pump", data=pump | a | {
        "item_id": item_id, "item_revision": 0, "installed_cost": 2468,
    }).status_code == 302
    assert b"2468" in admin.get(f"/admin/projects/{alice_id}").data
    assert alice.post(f"/equipment/{item_id}/remove", data=a).status_code == 302
    assert b"P-101" not in admin.get(f"/admin/projects/{alice_id}").data
    assert alice.get(f"/reports/{report_id}").data == old_report
