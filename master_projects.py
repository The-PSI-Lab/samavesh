"""Persist the master workflow's inputs and outputs around its existing routes."""

import hmac
from dataclasses import asdict
from urllib.parse import urlsplit
from uuid import uuid4

from flask import (
    abort, g, make_response, redirect, render_template, request, session,
    template_rendered, url_for,
)

from hosted_auth import account_id, is_admin, register_auth
from tea_engine.projects import (
    DuplicateRecord, StorageUnavailable, create_project, database, encode,
    project, project_list, records, schedule, touch,
)


WORKFLOW = "master-dashboard-v1"
SPEC_FIELDS = ("project_id", "user_name", "project_desc", "plant_capacity", "cepei")
MATERIAL_FIELDS = ("feedstocks", "products")
EQUIPMENT_KEY = "equipment_list"
SAVE_CONTROLS = {"project_token", "save_equipment", "save_project"}
STATE_ROUTES = {
    "material_balance", "equipment", "equipment_list", "equipment_list_add",
    "clear_equipment_list", "combined_results", "equipment_edit", "equipment_result",
}


def is_master_project(entry):
    return entry and entry["specs"].get("workflow") == WORKFLOW


def calculate_endpoint(app, endpoint):
    return any(
        rule.rule.startswith("/calculate") and rule.endpoint != "calculate_purchase"
        for rule in app.url_map.iter_rules(endpoint)
    ) if endpoint in app.view_functions else False


def register(app):
    def csrf():
        expected = session.get("project_token", "")
        received = request.form.get("project_token", "")
        if not expected or not hmac.compare_digest(received.encode(), expected.encode()):
            abort(400, "Reload the page before submitting.")

    register_auth(app, csrf)

    def db(*, write=False):
        return database(None, write=write, dsn=app.config["SAMAVESH_POSTGRES_DSN"])

    @app.errorhandler(StorageUnavailable)
    def storage_unavailable(error):
        app.logger.warning("Project storage is unavailable. Check Supabase connectivity and permissions.")
        return "Project storage is temporarily unavailable.", 503

    @app.context_processor
    def project_links():
        if not app.config["SUPABASE_URL"]:
            return {}
        if "project_token" not in session:
            session["project_token"] = uuid4().hex
        active = g.get("master_project")
        values = {"project_token": session["project_token"], "active_project_id": active["id"] if active else None}
        if active and calculate_endpoint(app, request.endpoint):
            values.update(
                equipment_save_fields={key: value for key, value in request.form.items()
                                       if key not in SAVE_CONTROLS and key != "_save_id"},
                equipment_save_id=request.form.get("_save_id") or uuid4().hex,
                equipment_saved=request.form.get("save_equipment") == "yes",
            )
        return values

    @app.before_request
    def load_project():
        endpoint = request.endpoint
        if not account_id() or endpoint is None:
            return None
        if request.method == "POST" and endpoint not in {"sign_in", "sign_out"}:
            # Existing equipment forms are traditional browser POSTs.
            source = request.headers.get("Origin") or request.referrer or ""
            origin = urlsplit(source)
            if origin.netloc.lower() != request.host.lower():
                abort(403, "Submit this form from SAMAVESH.")
        is_calculation = calculate_endpoint(app, endpoint)
        if endpoint not in STATE_ROUTES and not is_calculation:
            return None
        selected = session.get("active_project")
        if selected is not None:
            with db() as connection:
                active = project(connection, selected, account_id())
                if is_master_project(active):
                    if is_calculation and request.form.get("save_equipment") == "yes":
                        csrf()
                        if request.form.get("save_project") != str(selected):
                            abort(409, "The active project changed. Run the calculation again before saving.")
                    entries = schedule(connection, selected)
                    items = [row["outputs"] | {"form_data": row["inputs"]} for row in entries]
                    session.update({key: active["specs"].get(key, "") for key in SPEC_FIELDS})
                    session.update({key: active["materials"].get(key, []) for key in MATERIAL_FIELDS})
                    session[EQUIPMENT_KEY] = items.copy()
                    g.master_project = active
                    g.original_equipment = encode(items)
                    return None
            session.pop("active_project", None)
        if request.method == "POST" or endpoint in {"material_balance", "combined_results"}:
            return redirect(url_for("plant_specs"), code=303)

    def capture_report(sender, template, context, **extra):
        if (
            template.name == "combined_results.html" and request.endpoint == "combined_results"
            and request.method == "GET" and g.get("master_project")
        ):
            keys = (
                "items", "symbol", "currency", "plant_life", "rate", "msp", "total_tci",
                "total_benefit", "total_purchase", "total_bmc", "total_contingency", "total_fci",
                "total_wc", "bmf", "cont_frac", "wc_frac", "maint_frac", "energy_kwh", "savings",
                "maintenance", "utility_avg", "cf_rows", "chart_data", "project_id",
            )
            g.combined_report = {key: context[key] for key in keys}
            g.combined_report["econ"] = asdict(context["econ"]) if context["econ"] else None

    template_rendered.connect(capture_report, sender=app, weak=False)

    @app.after_request
    def persist_project(response):
        active = g.pop("master_project", None)
        if not active:
            return response
        equipment = [
            {key: value for key, value in item.items() if key != "spec_fields"}
            for item in session.pop(EQUIPMENT_KEY, [])
        ]
        materials = {key: session.pop(key, []) for key in MATERIAL_FIELDS}
        for key in SPEC_FIELDS:
            session.pop(key, None)
        if response.status_code >= 400:
            return response
        if calculate_endpoint(app, request.endpoint) and request.form.get("save_equipment") != "yes":
            return response

        try:
            equipment_changed = encode(equipment) != g.original_equipment
            materials_changed = encode(materials) != encode(
                {key: active["materials"].get(key, []) for key in MATERIAL_FIELDS}
            )
            combined = g.get("combined_report")
            if not (equipment_changed or materials_changed or combined is not None):
                return response
            project_id = active["id"]
            with db(write=True) as connection:
                current = project(connection, project_id, account_id(), lock=True)
                if not is_master_project(current) or current["revision"] != active["revision"]:
                    return make_response("This project changed in another request. Reload and retry.", 409)
                if materials_changed:
                    connection.execute("UPDATE projects SET materials = ? WHERE id = ?", (encode(materials), project_id))
                if equipment_changed:
                    # Master exposes an ordered dashboard with index-based edit links.
                    connection.execute("DELETE FROM equipment WHERE project_id = ?", (project_id,))
                    for position, item in enumerate(equipment, 1):
                        inputs = item.get("form_data") or {}
                        outputs = {key: value for key, value in item.items() if key != "form_data"}
                        connection.execute(
                            "INSERT INTO equipment(project_id, tag, kind, inputs, outputs) VALUES (?, ?, ?, ?, ?)",
                            (project_id, f"dashboard-{position}", item.get("endpoint") or "equipment",
                             encode(inputs), encode(outputs)),
                        )
                revision = active["revision"]
                if equipment_changed or materials_changed:
                    touch(connection, project_id)
                    revision += 1
                if combined is not None:
                    connection.execute(
                        "INSERT INTO reports(project_id, revision, snapshot) VALUES (?, ?, ?) "
                        "ON CONFLICT(project_id, revision) DO NOTHING",
                        (project_id, revision, encode({"workflow": WORKFLOW, "report": combined})),
                    )
        except ValueError:
            return make_response("These values produced a non-finite result. Review the inputs before saving.", 422)
        except StorageUnavailable as error:
            return make_response(storage_unavailable(error))
        return response

    def list_projects(owner):
        with db() as connection:
            return project_list(connection, owner)

    def plant_specs():
        error = None
        if request.method == "POST":
            csrf()
            specs = {key: request.form.get(key, "").strip() for key in SPEC_FIELDS}
            specs["workflow"] = WORKFLOW
            code = specs["project_id"]
            if not 0 < len(code) <= 100 or not 0 < len(specs["user_name"]) <= 100:
                error = "Enter a Project ID and User Name of up to 100 characters."
            else:
                try:
                    with db(write=True) as connection:
                        chosen = create_project(connection, code, specs, account_id())
                    session["active_project"] = chosen
                    return redirect(url_for("material_balance"))
                except DuplicateRecord:
                    error = "That Project ID is already in use for your account. Choose another ID or open it below."
        projects = [entry | {"can_open": bool(is_master_project(entry))} for entry in list_projects(account_id())]
        return render_template("plant_specs.html", projects=projects, error=error), 400 if error else 200

    @app.post("/projects/<int:project_id>/open")
    def open_saved_project(project_id):
        if not account_id():
            abort(404)
        csrf()
        with db() as connection:
            if not is_master_project(project(connection, project_id, account_id())):
                abort(404)
        session["active_project"] = project_id
        return redirect(url_for("equipment"), code=303)

    @app.get("/admin/projects")
    def admin_projects():
        if not is_admin():
            abort(403)
        return render_template("admin_projects.html", projects=list_projects(None))

    @app.get("/admin/projects/<int:project_id>")
    @app.get("/projects/<int:project_id>/details", endpoint="project_details")
    def admin_project(project_id):
        admin_view = request.endpoint == "admin_project"
        if admin_view:
            if not is_admin():
                abort(403)
        elif not account_id():
            abort(404)
        with db() as connection:
            entry = project(connection, project_id, None if admin_view else account_id())
            if not entry:
                abort(404)
            items = schedule(connection, project_id)
            reports = records(connection.execute(
                "SELECT id, revision, created_at FROM reports WHERE project_id = ? ORDER BY revision DESC",
                (project_id,),
            ))
        return render_template("admin_project.html", entry=entry, items=items, reports=reports,
                               admin_view=admin_view, earlier_workflow=not is_master_project(entry))

    @app.get("/projects/<int:project_id>/reports/<int:report_id>")
    @app.get("/admin/projects/<int:project_id>/reports/<int:report_id>",
             endpoint="admin_saved_report", defaults={"admin_view": True})
    def saved_report(project_id, report_id, admin_view=False):
        if admin_view:
            if not is_admin():
                abort(403)
        elif not account_id():
            abort(404)
        with db() as connection:
            owner = None if admin_view else account_id()
            entry = project(connection, project_id, owner)
            if not entry:
                abort(404)
            rows = records(connection.execute(
                "SELECT snapshot FROM reports WHERE project_id = ? AND id = ?", (project_id, report_id)
            ), "snapshot")
            if not rows:
                abort(404)
        snapshot = rows[0]["snapshot"]
        if snapshot.get("workflow") == WORKFLOW:
            return render_template("combined_results.html", readonly_report=True, **snapshot["report"])
        return render_template("previous_report.html", snapshot=snapshot, admin_view=admin_view)

    @app.get("/projects/<int:project_id>/reports")
    def saved_reports(project_id):
        if not account_id():
            abort(404)
        with db() as connection:
            entry = project(connection, project_id, account_id())
            if not entry:
                abort(404)
            reports = records(connection.execute(
                "SELECT id, revision, created_at FROM reports WHERE project_id = ? ORDER BY revision DESC",
                (project_id,),
            ))
        return render_template("saved_reports.html", entry=entry, reports=reports)

    return plant_specs
