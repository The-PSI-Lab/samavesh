"""Project records and immutable analysis snapshots in SQLite or Postgres."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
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
    return [unpack(row, *fields) for row in cursor]


def unpack(row, *fields):
    result = dict(row)
    for field in fields:
        result[field] = json.loads(result[field])
    for key, value in result.items():
        if isinstance(value, datetime):
            result[key] = value.isoformat(sep=" ", timespec="seconds")
    return result


class DuplicateRecord(Exception):
    pass


class StorageUnavailable(Exception):
    pass


class PostgresQueries:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, parameters=()):
        from psycopg.errors import UniqueViolation

        try:
            return self.connection.execute(statement.replace("?", "%s"), parameters)
        except UniqueViolation:
            raise DuplicateRecord from None


@contextmanager
def postgres_database(dsn, *, write):
    import psycopg
    from psycopg.errors import InsufficientPrivilege, InvalidSchemaName, UndefinedTable
    from psycopg.rows import dict_row

    try:
        with psycopg.connect(dsn, connect_timeout=5, row_factory=dict_row) as connection:
            if not write:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            connection.execute("SET LOCAL search_path TO samavesh, pg_catalog")
            connection.execute("SET LOCAL TIME ZONE 'UTC'")
            yield PostgresQueries(connection)
    except (psycopg.OperationalError, InsufficientPrivilege, InvalidSchemaName, UndefinedTable):
        raise StorageUnavailable from None


@contextmanager
def database(path, *, write=False, dsn=None):
    if dsn:
        with postgres_database(dsn, write=write) as connection:
            yield connection
        return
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


def create_project(connection, code, specs, owner=None):
    if owner is None:
        query = "INSERT INTO projects(code, specs) VALUES (?, ?) RETURNING id"
        params = (code, encode(specs))
    else:
        query = "INSERT INTO projects(code, specs, owner_id) VALUES (?, ?, ?) RETURNING id"
        params = (code, encode(specs), owner)
    return connection.execute(query, params).fetchone()["id"]


def project(connection, project_id, owner=None, *, lock=False):
    query = "SELECT * FROM projects WHERE id = ?"
    parameters = (project_id,)
    if owner is not None:
        query += " AND owner_id = ?"
        parameters += (owner,)
    if lock and isinstance(connection, PostgresQueries):
        query += " FOR UPDATE"
    row = connection.execute(query, parameters).fetchone()
    return unpack(row, "specs", "materials", "assumptions") if row is not None else None


def project_list(connection, owner=None, *, limit=None, offset=0):
    columns = "id, code, specs, revision, modified_at"
    if isinstance(connection, PostgresQueries):
        columns += ", owner_id"
    query = "SELECT " + columns + " FROM projects"
    parameters = ()
    if owner is not None:
        query += " WHERE owner_id = ?"
        parameters = (owner,)
    query += " ORDER BY modified_at DESC, id DESC"
    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        parameters += (limit, offset)
    return records(connection.execute(query, parameters), "specs")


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
