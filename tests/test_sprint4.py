import json
import sqlite3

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
