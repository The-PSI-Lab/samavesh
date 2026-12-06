"""SAMAVESH local plant economics workspace."""

from os import environ

import click
from flask import Flask, redirect, render_template, url_for

from plant_projects import database, init_projects

app = Flask(__name__)
app.config.update(
    LOCAL_PROJECTS=environ.get("SAMAVESH_LOCAL_PROJECTS", "1") == "1",
    PROJECT_DB=environ.get("SAMAVESH_PROJECT_DB"),
    MAX_CONTENT_LENGTH=4 * 1024 * 1024,
)
init_projects(app)


@app.get("/")
def landing():
    return redirect(url_for("projects.list_projects"))


@app.get("/team")
def team():
    return render_template("team.html")


@app.get("/net-capex")
def net_capex():
    return redirect(url_for("projects.list_projects"))


@app.cli.command("migrate")
def migrate_command():
    """Initialize or upgrade the configured local project database."""
    with database() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
    click.echo(f"Project database schema {version}")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
