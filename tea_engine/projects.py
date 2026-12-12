"""Local project records and immutable analysis snapshots."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL COLLATE NOCASE UNIQUE,
    specs TEXT NOT NULL,
    materials TEXT NOT NULL DEFAULT '{}',
    assumptions TEXT NOT NULL DEFAULT '{}',
    revision INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    modified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    tag TEXT NOT NULL COLLATE NOCASE,
    kind TEXT NOT NULL,
    inputs TEXT NOT NULL,
    outputs TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0,
    calculated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, tag)
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    revision INTEGER NOT NULL,
    snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id, revision)
);
"""


def encode(value):
    return json.dumps(value, allow_nan=False)


def records(cursor, *fields):
    return [
        dict(row) | {field: json.loads(row[field]) for field in fields}
        for row in cursor
    ]


@contextmanager
def database(path, *, write=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        with connection:
            yield connection
    finally:
        connection.close()


def project(connection, project_id):
    rows = records(
        connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)),
        "specs", "materials", "assumptions",
    )
    return next(iter(rows), None)


def schedule(connection, project_id):
    return records(
        connection.execute(
            "SELECT * FROM equipment WHERE project_id = ? ORDER BY id", (project_id,)
        ),
        "inputs", "outputs",
    )


def touch(connection, project_id):
    connection.execute(
        "UPDATE projects SET revision = revision + 1, modified_at = CURRENT_TIMESTAMP WHERE id = ?",
        (project_id,),
    )
