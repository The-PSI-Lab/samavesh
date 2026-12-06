"""Transactional, additive migrations for the local project database."""

import sqlite3


def migrate(connection):
    connection.execute("PRAGMA foreign_keys=ON")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version > 1:
        raise ValueError("This database requires a newer SAMAVESH release.")
    if version == 1:
        return
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS revisions (project TEXT, revision INTEGER, snapshot TEXT NOT NULL,"
            " created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(project, revision))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS project_registry (id TEXT PRIMARY KEY NOT NULL,"
            " archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),"
            " created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute("INSERT OR IGNORE INTO project_registry(id, created_at)"
                           " SELECT project, min(created_at) FROM revisions GROUP BY project")
        connection.execute("CREATE TRIGGER IF NOT EXISTS register_project BEFORE INSERT ON revisions "
                           "BEGIN INSERT OR IGNORE INTO project_registry(id) VALUES(NEW.project); END")
        connection.execute("CREATE TRIGGER IF NOT EXISTS remove_project AFTER DELETE ON project_registry "
                           "BEGIN DELETE FROM revisions WHERE project=OLD.id; END")
        connection.execute("PRAGMA user_version=1")
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise
