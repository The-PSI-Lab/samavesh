"""Connect the original Flask pages to local projects and plant reports."""

import hmac
import os
import sqlite3
from pathlib import Path

from flask import abort, redirect, render_template, request, session, url_for

from tea_engine.equipment_costs import EQUIPMENT, MECHANICAL, calculate_equipment, load_models
from tea_engine.plant import ASSUMPTIONS, aggregate, analyze, integer, number, settings
from tea_engine.projects import database, encode, project, records, schedule, touch


def register(app, currencies):
    app.config.setdefault("PROJECT_DB", os.getenv("SAMAVESH_DB") or str(Path(app.instance_path) / "projects.sqlite3"))
    app.config.setdefault("CHAPTER16_DATA", os.getenv("SAMAVESH_CHAPTER16_DATA") or str(Path(app.instance_path) / "chapter16.json"))

    def db(**kwargs):
        return database(app.config["PROJECT_DB"], **kwargs)

    def selected(connection):
        return project(connection, session.get("active_project"))

    def open_required():
        return redirect(url_for("plant_specs"))

    def csrf():
        token = session.get("project_token")
        if not token or not hmac.compare_digest(request.form.get("project_token", ""), token):
            abort(400, "Reload the project page before submitting.")

    @app.context_processor
    def project_token():
        if "project_token" not in session:
            session["project_token"] = os.urandom(24).hex()
        return {"project_token": session["project_token"]}

    @app.route("/plant-specs", methods=["GET", "POST"])
    def plant_specs():
        error = None
        data = request.form.to_dict()
        if request.method == "POST":
            csrf()
            try:
                for field in ("project_id", "user_name"):
                    if not data.get(field, "").strip() or len(data[field].strip()) > 100:
                        raise ValueError(f"Enter {field.replace('_', ' ')} of up to 100 characters.")
                currency = data.get("currency")
                if currency not in currencies:
                    raise ValueError("Select a project currency.")
                specs = {name: data.get(name, "").strip() for name in (
                    "project_id", "project_name", "user_name", "project_desc", "plant_capacity", "plant_location", "currency"
                )}
                specs["project_name"] = specs["project_name"] or specs["project_id"]
                specs["cepei"] = number(data, "cepei", minimum=0.01) if data.get("cepei") else None
                specs["cost_year"] = integer(data, "cost_year", minimum=1900, maximum=2200)
                specs["operating_hours"] = number(data, "operating_hours", maximum=8784)
                specs["electricity_tariff"] = number(data, "electricity_tariff") if data.get("electricity_tariff") else None
                specs["usd_exchange_rate"] = 1 if currency == "USD" else (
                    number(data, "usd_exchange_rate", minimum=0.00000001) if data.get("usd_exchange_rate") else None
                )
                with db(write=True) as connection:
                    project_id = connection.execute(
                        "INSERT INTO projects(code, specs) VALUES (?, ?)", (specs["project_id"], encode(specs))
                    ).lastrowid
                session["active_project"] = project_id
                return redirect(url_for("material_balance"))
            except sqlite3.IntegrityError:
                error = "That project ID already exists. Open it below or use a different ID."
            except ValueError as exc:
                error = str(exc)
        with db() as connection:
            saved = records(connection.execute("SELECT id, code, specs FROM projects ORDER BY modified_at DESC, id DESC"), "specs")
        return render_template("plant_specs.html", data=data, projects=saved, currencies=currencies, error=error), 400 if error else 200

    @app.post("/projects/<int:project_id>/open")
    def open_project(project_id):
        csrf()
        with db() as connection:
            if project(connection, project_id) is None:
                abort(404)
        session["active_project"] = project_id
        return redirect(url_for("equipment"))

    def material_rows(prefix):
        names = request.form.getlist(prefix + "_name[]")
        costs = request.form.getlist(prefix + "_cost[]")
        rates = request.form.getlist(prefix + "_quantity[]")
        if not len(names) == len(costs) == len(rates):
            raise ValueError("Each material requires a name, price and annual mass.")
        result = []
        for name, price, quantity in zip(names, costs, rates):
            if not any((name.strip(), price, quantity)):
                continue
            if not name.strip():
                raise ValueError("Enter a name for each material or product.")
            result.append(dict(name=name.strip(), price=number({"unit_price": price}, "unit_price"),
                               quantity=number({"annual_mass": quantity}, "annual_mass")))
        return result

    @app.route("/material-balance", methods=["GET", "POST"])
    def material_balance():
        error = None
        with db(write=request.method == "POST") as connection:
            active = selected(connection)
            if not active:
                return open_required()
            materials = active["materials"]
            if request.method == "POST":
                csrf()
                if request.form.get("project_record_id") != str(active["id"]):
                    abort(409, "Reopen the material page for the active project.")
                try:
                    materials = {"feedstocks": material_rows("feed"), "products": material_rows("prod")}
                    if materials != active["materials"]:
                        connection.execute("UPDATE projects SET materials = ? WHERE id = ?", (encode(materials), active["id"]))
                        touch(connection, active["id"])
                    return redirect(url_for("equipment"))
                except ValueError as exc:
                    error = str(exc)
                    materials = {
                        key: [dict(name=name, price=price, quantity=quantity) for name, price, quantity in zip(
                            *(request.form.getlist(f"{prefix}_{field}[]") for field in ("name", "cost", "quantity"))
                        )] for key, prefix in (("feedstocks", "feed"), ("products", "prod"))
                    }
        return render_template("material_balance.html", active=active, error=error, **materials), 400 if error else 200

    @app.get("/equipment")
    def equipment():
        with db() as connection:
            active = selected(connection)
            items = schedule(connection, active["id"]) if active else []
        return render_template("equipment.html", project_id=active["code"] if active else "", items=items, active=active)

    def equipment_form(kind, active, data, models, error=None):
        return render_template(
            EQUIPMENT[kind][1], eq_type=kind, mechanical=kind in MECHANICAL, active=active,
            form_values=data, chapter_available=kind in models, chapter_configured=bool(models), error=error,
        ), 400 if error else 200

    @app.get("/analysis/<eq_type>")
    def analysis(eq_type):
        if eq_type not in EQUIPMENT:
            abort(404)
        models = load_models(app.config["CHAPTER16_DATA"])
        with db() as connection:
            active = selected(connection)
            data = {}
            item_id = request.args.get("edit", type=int)
            if item_id:
                if not active:
                    abort(404)
                item = next((row for row in schedule(connection, active["id"]) if row["id"] == item_id and row["kind"] == eq_type), None)
                if item is None:
                    abort(404)
                data = dict(item["inputs"], item_id=item_id, item_revision=item["revision"])
            elif active:
                data = {"operating_hours": active["specs"]["operating_hours"]}
                if eq_type in MECHANICAL or eq_type == "valve":
                    data["utility_cost"] = active["specs"]["electricity_tariff"]
                    data["utility_cost_unit"] = "$/kWh"
        return equipment_form(eq_type, active, data, models)

    def calculation(kind):
        csrf()
        data = request.form.to_dict()
        save = data.pop("save_equipment", "") == "yes"
        data.pop("project_token", None)
        models = load_models(app.config["CHAPTER16_DATA"])
        with db(write=save) as connection:
            active = selected(connection)
            if not active:
                return open_required()
            if data.get("project_record_id") != str(active["id"]):
                return equipment_form(kind, active, {}, models, "This form belongs to a different project. Re-enter the equipment details.")
            data.pop("project_record_id")
            item_id = data.pop("item_id", "")
            item_revision = data.pop("item_revision", "")
            try:
                data["operating_hours"] = data.get("operating_hours") or active["specs"]["operating_hours"]
                data["currency"] = active["specs"]["currency"]
                output = calculate_equipment(kind, data, active["specs"], models)
                if save:
                    record = (output["tag"], kind, encode(data), encode(output))
                    if item_id:
                        updated = connection.execute(
                            "UPDATE equipment SET tag=?, kind=?, inputs=?, outputs=?, calculated_at=CURRENT_TIMESTAMP, "
                            "revision=revision+1 WHERE project_id=? AND id=? AND kind=? AND revision=?",
                            (*record, active["id"], item_id, kind, item_revision),
                        )
                        if updated.rowcount != 1:
                            abort(409, "The saved record changed. Reopen the equipment before editing.")
                    else:
                        connection.execute(
                            "INSERT INTO equipment(tag, kind, inputs, outputs, project_id) VALUES (?, ?, ?, ?, ?)",
                            (*record, active["id"]),
                        )
                    touch(connection, active["id"])
                    return redirect(url_for("equipment"))
            except sqlite3.IntegrityError:
                return equipment_form(kind, active, dict(data, item_id=item_id, item_revision=item_revision),
                                      models, "Equipment tags must be unique within a project.")
            except ValueError as exc:
                return equipment_form(kind, active, dict(data, item_id=item_id, item_revision=item_revision), models, str(exc))
        return render_template("results.html", project_id=active["code"], record_id=active["id"],
                               data=data, result=output, endpoint=EQUIPMENT[kind][2], item_id=item_id,
                               item_revision=item_revision)

    def calculation_view(kind):
        def submit():
            return calculation(kind)
        return submit

    for kind, (_, _, endpoint) in EQUIPMENT.items():
        route = "/" + endpoint.replace("_", "-")
        if kind == "distillation_column":
            route = "/calculate-distillation"
        app.add_url_rule(route, endpoint, calculation_view(kind), methods=["POST"])

    @app.post("/equipment/<int:item_id>/remove")
    def remove_equipment(item_id):
        csrf()
        with db(write=True) as connection:
            active = selected(connection)
            if not active or request.form.get("project_record_id") != str(active["id"]):
                abort(404)
            deleted = connection.execute("DELETE FROM equipment WHERE id = ? AND project_id = ?", (item_id, active["id"]))
            if deleted.rowcount != 1:
                abort(404)
            touch(connection, active["id"])
        return redirect(url_for("equipment"))

    @app.route("/net-capex", methods=["GET", "POST"])
    def net_capex():
        error = None
        with db(write=request.method == "POST") as connection:
            active = selected(connection)
            if not active:
                return open_required()
            equipment_list = schedule(connection, active["id"])
            assumptions = active["assumptions"]
            reports = records(connection.execute(
                "SELECT id, revision, created_at FROM reports WHERE project_id = ? ORDER BY id DESC", (active["id"],)
            ))
            current = next((row for row in reports if row["revision"] == active["revision"]), None)
            result = None
            if current:
                snapshot = records(connection.execute("SELECT snapshot FROM reports WHERE id = ?", (current["id"],)), "snapshot")[0]["snapshot"]
                result = snapshot["result"]
            if request.method == "POST":
                csrf()
                if request.form.get("project_record_id") != str(active["id"]):
                    abort(409, "Reopen Final Plant Analysis for the active project.")
                try:
                    if not equipment_list:
                        raise ValueError("Save at least one equipment item before generating an analysis.")
                    updated = settings(request.form)
                    result = analyze(active, equipment_list, updated)
                    if updated != assumptions:
                        connection.execute("UPDATE projects SET assumptions = ? WHERE id = ?", (encode(updated), active["id"]))
                        touch(connection, active["id"])
                        active = project(connection, active["id"])
                    snapshot = dict(project=active, equipment=equipment_list, result=result)
                    connection.execute(
                        "INSERT INTO reports(project_id, revision, snapshot) VALUES (?, ?, ?) "
                        "ON CONFLICT(project_id, revision) DO NOTHING",
                        (active["id"], active["revision"], encode(snapshot)),
                    )
                    return redirect(url_for("net_capex"))
                except ValueError as exc:
                    error = str(exc)
                    assumptions = request.form.to_dict()
                    result = None
        totals = aggregate(active, equipment_list, settings(active["assumptions"]))
        return render_template("net_capex.html", active=active, reports=reports, current=current,
                               result=result, totals=totals, items=equipment_list, fields=ASSUMPTIONS,
                               assumptions=assumptions, error=error), 400 if error else 200

    @app.get("/reports/<int:report_id>")
    def plant_report(report_id):
        with db() as connection:
            active = selected(connection)
            if not active:
                abort(404)
            matches = records(connection.execute(
                "SELECT * FROM reports WHERE id = ? AND project_id = ?", (report_id, active["id"])
            ), "snapshot")
            if not matches:
                abort(404)
            report = matches[0]
        html = render_template("plant_report.html", report=report, fields=ASSUMPTIONS, **report["snapshot"])
        if request.args.get("download") == "1":
            return html, 200, {"Content-Disposition": f'attachment; filename="samavesh-tea-{report_id}.html"'}
        return html
