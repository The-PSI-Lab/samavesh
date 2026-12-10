"""Opt-in local project workspace backed by immutable SQLite revisions."""

from hashlib import sha256
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import closing, contextmanager
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from flask import Blueprint, abort, current_app, has_request_context, redirect, render_template, request, url_for

from tea_engine import correlations, cost_methods, plant, project_exchange
from tea_engine.equipment_catalogue import SPECIFICATIONS
from tea_engine.project_store import migrate


projects = Blueprint("projects", __name__, url_prefix="/projects")


def init_projects(app):
    app.extensions["local_projects_token"] = secrets.token_hex(32)
    app.register_blueprint(projects)


@projects.before_request
def local_only():
    host = urlsplit("//" + request.host).hostname
    if not current_app.config.get("LOCAL_PROJECTS") or host not in ("localhost", "127.0.0.1", "::1"):
        abort(404)
    try:
        loopback = ip_address(request.remote_addr).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        abort(404)
    organization()
    if request.method == "POST" and not hmac.compare_digest(
        request.form.get("token", "").encode(), token().encode()
    ):
        abort(400, "Reload the local workspace and retry.")


def organization():
    members = current_app.config.get("ORGANIZATION_MEMBERS")
    if members is None:
        return None
    if not has_request_context():
        org = current_app.config.get("CLI_ORGANIZATION")
        if not org or org not in members.values():
            raise ValueError("Select a configured organization for this CLI operation.")
        return org
    # REMOTE_USER is a trusted WSGI server variable, never an HTTP header.
    identity = request.environ.get("REMOTE_USER")
    org = members.get(identity)
    if not org:
        abort(403)
    return org


def token():
    secret = current_app.extensions["local_projects_token"]
    org = organization()
    if org is None:
        return secret
    identity = request.environ["REMOTE_USER"]
    scope = json.dumps([org, identity], separators=(",", ":")).encode()
    return hmac.new(secret.encode(), scope, "sha256").hexdigest()


@contextmanager
def database():
    location = Path(current_app.config.get("PROJECT_DB") or Path(current_app.instance_path) / "projects.sqlite3")
    org = organization()
    if org is not None:
        location = location.parent / (location.name + ".organizations") / (sha256(org.encode()).hexdigest() + ".sqlite3")
    location.parent.mkdir(parents=True, exist_ok=True)
    db_path = str(location.resolve())
    if os.name == "nt" and len(db_path) >= 240 and not db_path.startswith("\\"):
        db_path = "\\\\?\\" + db_path
    with closing(sqlite3.connect(db_path)) as connection, connection:
        migrate(connection)
        yield connection


def snapshot(connection, project, revision=None):
    if revision is not None:
        row = connection.execute(
            "SELECT revision, snapshot FROM revisions WHERE project=? AND revision=?", (project, revision)
        ).fetchone()
    else:
        row = connection.execute(
            "SELECT revision, snapshot FROM revisions WHERE project=? ORDER BY revision DESC LIMIT 1",
            (project,),
        ).fetchone()
    if row is None:
        abort(404)
    return row[0], json.loads(row[1])


@projects.get("/")
def list_projects():
    with database() as connection:
        rows = connection.execute(
            "SELECT r.project, r.snapshot, registry.archived FROM revisions r JOIN project_registry registry ON registry.id=r.project JOIN "
            "(SELECT project, MAX(revision) AS latest FROM revisions GROUP BY project) x "
            "ON r.project=x.project AND r.revision=x.latest ORDER BY r.created_at DESC"
        ).fetchall()
    return render_template("project_list.html", projects=[(key, json.loads(value)["basis"], archived) for key, value, archived in rows],
                           token=token())


@projects.post("/")
def create_project():
    try:
        basis = plant.design_basis(request.form)
    except ValueError as error:
        abort(422, str(error))
    return _insert_project(dict(basis=basis, equipment=[], capital=[], operating=[], finance=None))


@projects.post("/import")
def import_project():
    upload = request.files.get("project_file")
    if upload is None:
        abort(422, "Select a project JSON export.")
    try:
        data = project_exchange.unpack(json.load(upload))
        return _insert_project(data)
    except (KeyError, ValueError, TypeError, ArithmeticError, AttributeError) as error:
        abort(422, f"Invalid project inputs: {error}")


@projects.get("/<project>/revisions/<int:revision>/export")
def export_project(project, revision):
    with database() as connection:
        _, data = snapshot(connection, project, revision)
    return json.dumps(project_exchange.package(data), allow_nan=False, indent=2), 200, {
        "Content-Type": "application/json", "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="project-{project}-r{revision}.json"'
    }


@projects.post("/demo")
def demo_project():
    example = Path(__file__).parent / "validation" / "synthetic_pilots.json"
    data = json.loads(example.read_text(encoding="utf-8"))["pilot_c"]
    plant.estimate(data)
    return _insert_project(data)


def _insert_project(data):
    key = uuid4().hex
    data["method_version"] = "plant-tea-4.1"
    data["calculated"] = plant.estimate(data)
    with database() as connection:
        connection.execute("INSERT INTO revisions(project, revision, snapshot) VALUES (?,1,?)",
                           (key, json.dumps(data, allow_nan=False)))
        library = current_app.config.get("CHAPTER16_LIBRARY")
        if library:
            correlations.install_library(connection, key, json.loads(Path(library).read_text(encoding="utf8")))
    return redirect(url_for("projects.detail", project=key), code=303)


def _render(project, revision, data, *, historical=False, report=False, archived=False):
    result = data["calculated"]
    if report:
        html = render_template("plant_report.html", project=project, data=data, result=result,
                               revision=revision, symbol=data["basis"]["currency"] + " ")
        return html, 200, {"Content-Disposition": f'attachment; filename="samavesh-{project}-r{revision}.html"',
                           "Cache-Control": "no-store"}
    with database() as conn:
        models = [(key, json.loads(raw)) for key, raw in conn.execute(
            "SELECT id,definition FROM correlation_versions WHERE project=? ORDER BY library,version", (project,))]
    return render_template(
        "project_detail.html", project=project, revision=revision, data=data, result=result,
        models=models, catalogue=SPECIFICATIONS, selected_equipment=next((e for e in data["equipment"] if e["tag"] == request.args.get("edit")), {}),
        equipment_types=plant.EQUIPMENT_TYPES, capital_categories=plant.CAPITAL_CATEGORIES,
        operating_categories=plant.OPERATING_CATEGORIES, token=token(), archived=archived, historical=historical,
        symbol=data["basis"]["currency"] + " ",
    )


COST_ADJUSTMENTS = (
    ("target_capacity", "Target capacity (scale methods)", "number"),
    ("target_capacity_unit", "Target capacity units and basis", "text"),
    ("range_min", "Documented minimum capacity", "number"),
    ("range_max", "Documented maximum capacity", "number"),
    ("exponent", "Documented scale exponent", "number"),
    ("scaling_source", "Scale exponent and domain source", "text"),
    ("base_index", "Source-year index", "number"), ("target_index", "Target-year index", "number"),
    ("index_source", "Same-series index reference", "text"),
    ("fx", "Target currency per source currency", "number"), ("fx_source", "FX date and source", "text"),
    *(field for key, label in (
        ("material_premium", "Material correction amount"), ("pressure_premium", "Pressure correction amount"),
        ("freight", "Delivery cost addition"), ("duties", "Nonrecoverable taxes and duties"),
        ("installation", "Explicit installation cost"),
        ("bare_module", "Approved total bare-module cost"), ("indirect", "Separate indirect capital"),
        ("contingency", "Contingency (%)"), ("working", "Working capital"),
    ) for field in ((key, label, "number"), (key + "_source", label + " basis", "text"))),
    ("indirect_exclusion", "Explain exclusion from installed package scope", "text"),
)


def cost_tables(connection):
    connection.execute("CREATE TABLE IF NOT EXISTS cost_references (id TEXT PRIMARY KEY, record TEXT NOT NULL)")
    connection.execute("CREATE TABLE IF NOT EXISTS cost_estimates (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)")


def render_cost_references(connection, *, error=None, snapshot=None, estimate_id=None):
    records = [(key, json.loads(value)) for key, value in connection.execute(
        "SELECT id, record FROM cost_references ORDER BY rowid DESC")]
    estimates = connection.execute("SELECT id, snapshot FROM cost_estimates ORDER BY rowid DESC").fetchall()
    summaries = [(key, item["reference"]["equipment"], item["result"]["method"])
                 for key, item in ((key, json.loads(value)) for key, value in estimates)]
    return render_template(
        "cost_references.html", records=records, estimates=summaries,
        result=snapshot["result"] if snapshot else None, selected=snapshot["reference"] if snapshot else None,
        estimate_id=estimate_id, error=error, token=token(), equipment_types=plant.EQUIPMENT_TYPES,
        currencies=cost_methods.CURRENCIES, scopes=cost_methods.SCOPES,
        quality=cost_methods.QUALITY, rights=cost_methods.RIGHTS,
        methods=tuple(cost_methods.METHODS), adjustments=COST_ADJUSTMENTS,
    ), 422 if error else 200


@projects.route("/cost-references", methods=("GET", "POST"))
def cost_references():
    with database() as connection:
        cost_tables(connection)
        if request.method == "GET":
            return render_cost_references(connection)
        form = request.form
        try:
            if form.get("action") == "save":
                selected = cost_methods.reference(form)
                if selected["equipment"] not in plant.EQUIPMENT_TYPES:
                    raise ValueError("Select a supported equipment type.")
                connection.execute("INSERT INTO cost_references VALUES (?, ?)",
                                   (uuid4().hex, json.dumps(selected, allow_nan=False)))
                return redirect(url_for("projects.cost_references"), code=303)
            if form.get("action") != "estimate":
                abort(400)
            source_id = form.get("record_id")
            found = connection.execute("SELECT record FROM cost_references WHERE id=?", (source_id,)).fetchone()
            if found is None:
                abort(404)
            selected = json.loads(found[0])
            result = cost_methods.build_up(selected, form)
            keys = ("estimate_method", "target_currency", "target_year", "boundary", *(key for key, *_ in COST_ADJUSTMENTS))
            snapshot = dict(reference_id=source_id, reference=selected, result=result,
                            supplied={key: form[key] for key in keys if form.get(key) not in ("", None)})
            serialized = json.dumps(snapshot, allow_nan=False, sort_keys=True)
            estimate_id = sha256(serialized.encode()).hexdigest()
            connection.execute("INSERT OR IGNORE INTO cost_estimates VALUES (?, ?)", (estimate_id, serialized))
            return redirect(url_for("projects.cost_estimate", estimate_id=estimate_id), code=303)
        except (ValueError, ArithmeticError) as exc:
            return render_cost_references(connection, error=str(exc))


@projects.get("/cost-references/<estimate_id>")
def cost_estimate(estimate_id):
    with database() as connection:
        cost_tables(connection)
        found = connection.execute("SELECT snapshot FROM cost_estimates WHERE id=?", (estimate_id,)).fetchone()
        if found is None:
            abort(404)
        return render_cost_references(connection, snapshot=json.loads(found[0]), estimate_id=estimate_id)


@projects.get("/<project>")
def detail(project):
    with database() as connection:
        revision, data = snapshot(connection, project)
        archived = connection.execute("SELECT archived FROM project_registry WHERE id=?", (project,)).fetchone()[0]
    return _render(project, revision, data, archived=bool(archived))


@projects.get("/<project>/revisions/<int:revision>")
def historical_detail(project, revision):
    with database() as connection:
        _, data = snapshot(connection, project, revision)
    return _render(project, revision, data, historical=True)


@projects.get("/<project>/revisions/<int:revision>/report")
def report(project, revision):
    with database() as connection:
        _, data = snapshot(connection, project, revision)
    return _render(project, revision, data, report=True)


_LINES = {"materials": ("line_id", plant.material_entry), "equipment": ("tag", plant.equipment_entry),
          "capital": ("line_id", plant.capital_entry),
          "operating": ("line_id", plant.operating_entry),
          "products": ("line_id", plant.revenue_entry)}


@projects.post("/<project>")
def revise(project):
    form = request.form
    try:
        with database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            revision, data = snapshot(connection, project)
            if str(revision) != form.get("revision"):
                abort(409, "Open the latest project revision before making another edit.")
            archived = connection.execute("SELECT archived FROM project_registry WHERE id=?", (project,)).fetchone()[0]
            group = form.get("group")
            if group == "duplicate":
                data["basis"]["name"] = plant._text(form, "name")
                data.pop("archived", None)
                key = uuid4().hex
                connection.execute("INSERT INTO revisions(project,revision,snapshot) VALUES(?,1,?)",
                                   (key, json.dumps(data, allow_nan=False)))
                models = connection.execute("SELECT id,library,version,definition FROM correlation_versions WHERE project=?", (project,)).fetchall()
                ids = {}
                for old, library, version, definition in models:
                    cursor = connection.execute("INSERT INTO correlation_versions(project,library,version,definition) VALUES(?,?,?,?)",
                                                (key, library, version, definition))
                    ids[old] = cursor.lastrowid
                for item in data["equipment"]:
                    if item.get("correlation"):
                        item["correlation"]["id"] = ids[item["correlation"]["id"]]
                data["calculated"] = plant.estimate(data)
                connection.execute("UPDATE revisions SET snapshot=? WHERE project=? AND revision=1",
                                   (json.dumps(data, allow_nan=False), key))
                return redirect(url_for("projects.detail", project=key), code=303)
            if group == "delete":
                if form.get("confirm") != project:
                    abort(422, "Enter the project ID to confirm permanent deletion.")
                connection.execute("DELETE FROM project_registry WHERE id=?", (project,))
                return redirect(url_for("projects.list_projects"), code=303)
            if group in ("archive", "restore"):
                connection.execute("UPDATE project_registry SET archived=? WHERE id=?", (group == "archive", project))
                data["archived"] = group == "archive"
                connection.execute("INSERT INTO revisions(project,revision,snapshot) VALUES(?,?,?)",
                                   (project, revision + 1, json.dumps(data, allow_nan=False)))
                return redirect(url_for("projects.detail", project=project), code=303)
            if archived:
                abort(409, "Restore this archived project before editing.")
            if group == "basis":
                updated = plant.design_basis(form)
                if updated["currency"] != data["basis"]["currency"] and any(
                    data.get(key) for key in ("equipment", "materials", "capital", "operating", "products", "finance")
                ):
                    raise ValueError("Create a project in the new reporting currency before entering monetary lines.")
                data["basis"] = updated
            elif group == "finance":
                data["finance"] = plant.assumptions(form)
            elif group == "revenue_mode":
                mode = form.get("mode")
                if mode not in ("legacy", "products"):
                    abort(400)
                if mode == "products" and not data.get("products"):
                    raise ValueError("Add at least one product before selecting the product ledger.")
                data["revenue_mode"] = mode
            elif group == "duplicate_equipment":
                original = next((e for e in data["equipment"] if e["tag"] == form.get("original_tag")), None)
                if original is None:
                    abort(404)
                data["equipment"].append(dict(original, tag=plant._text(form, "tag")))
            elif group in _LINES:
                key, parser = _LINES[group]
                if form.get("action") == "remove":
                    selected = form.get(key, "").strip().casefold()
                else:
                    if group == "equipment" and form.get("mode") == "correlation":
                        entry = correlations.apply(connection, project, form)
                    else:
                        entry = parser(form)
                    selected = entry[key].casefold()
                if group == "equipment" and form.get("action") == "add" and any(
                    line[key].casefold() == selected for line in data[group]
                ):
                    raise ValueError("Choose a unique equipment tag or edit the existing item.")
                if group == "equipment" and form.get("action") == "edit" and form.get("original_tag", "").casefold() != selected:
                    raise ValueError("Preserve the tag on edit. Duplicate the item to use another tag.")
                data[group] = [line for line in data.get(group, []) if line[key].casefold() != selected]
                if form.get("action") != "remove":
                    data[group].append(entry)
            else:
                abort(400)
            data["method_version"] = "plant-tea-4.1"
            data["calculated"] = plant.estimate(data)
            connection.execute("INSERT INTO revisions(project, revision, snapshot) VALUES (?,?,?)",
                               (project, revision + 1, json.dumps(data, allow_nan=False)))
    except ValueError as error:
        abort(422, str(error))
    except ArithmeticError:
        abort(422, "Reduce input magnitudes. The calculation exceeded the supported range.")
    return redirect(url_for("projects.detail", project=project), code=303)
