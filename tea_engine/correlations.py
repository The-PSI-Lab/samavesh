"""Closed-form, versioned correlations. Definitions are installed by the local DB operator."""

import json
from math import exp, isfinite, log
from . import plant
from .cost_methods import CURRENCIES


def definition(raw):
    if not isinstance(raw, dict) or set(raw) - {"c", "methodology", "condition"} != set(("library", "version", "family", "subtype", "material", "driver", "unit",
                        "currency", "year", "minimum", "maximum", "a", "b", "form", "source",
                        "reviewer", "limitations", "rights")):
        raise ValueError("Definition fields must match the documented schema exactly.")
    data = {key: plant._text(raw, key) for key in raw if key != "condition"}
    if "methodology" in raw:
        data["methodology"] = plant._choice(raw, "methodology", ("Chapter 16", "Custom"))
    if "condition" in raw:
        condition = raw["condition"]
        if not isinstance(condition, dict) or set(condition) != {"label", "unit", "minimum", "maximum"}:
            raise ValueError("A condition requires a label, unit and numerical range.")
        data["condition"] = {key: plant._text(condition, key) for key in ("label", "unit")}
        data["condition"].update((key, plant._number(condition, key)) for key in ("minimum", "maximum"))
        if data["condition"]["minimum"] > data["condition"]["maximum"]:
            raise ValueError("Invalid condition range.")
    quadratic = raw["form"] == "log-quadratic"
    if quadratic != ("c" in raw) or ("c" in raw and raw["c"] is None):
        raise ValueError("Supply coefficient c for log-quadratic models only.")
    for key in (("a", "b", "c") if quadratic else ("a", "b")):
        data[key] = float(raw[key])
        if not isfinite(data[key]):
            raise ValueError("Coefficients must be finite.")
    for key in ("minimum", "maximum"):
        data[key] = plant._number(raw, key, minimum=1e-15)
    if data["minimum"] > data["maximum"]:
        raise ValueError("Invalid correlation range.")
    data["year"] = plant._integer(raw, "year", 1900, 2200)
    for key, choices in (("form", ("log-linear", "log-quadratic", "linear")), ("rights", ("local evaluation","commercial approved")),
                         ("currency", CURRENCIES), ("family", plant.EQUIPMENT_TYPES)):
        plant._choice(raw, key, choices)
    return data


def install(db, project, raw):
    model = definition(raw)
    db.execute("INSERT INTO correlation_versions(project,library,version,definition) VALUES(?,?,?,?)",
               (project, model["library"], model["version"], json.dumps(model, allow_nan=False)))


def install_library(db, project, raw):
    """Import an approved collection without replacing an existing version."""
    if not isinstance(raw, list) or not raw or len(raw) > 500:
        raise ValueError("Supply an array of 1 to 500 correlation definitions.")
    if db.execute("SELECT 1 FROM project_registry WHERE id=?", (project,)).fetchone() is None:
        raise ValueError("Project does not exist in this workspace.")
    count = 0
    for entry in raw:
        model = definition(entry)
        existing = db.execute(
            "SELECT definition FROM correlation_versions WHERE project=? AND library=? AND version=?",
            (project, model["library"], model["version"]),
        ).fetchone()
        if existing:
            if json.loads(existing[0]) != model:
                raise ValueError("A correlation version already exists with different contents. Assign a new version.")
            continue
        install(db, project, model)
        count += 1
    return count


def apply(db, project, form):
    row = db.execute("SELECT definition FROM correlation_versions WHERE project=? AND id=?",
                     (project, form.get("correlation_id"))).fetchone()
    if row is None:
        raise ValueError("Choose a correlation version installed for this project.")
    model = json.loads(row[0])
    for field, key in (("type","family"), ("subtype","subtype"), ("material","material"), ("driver_unit","unit")):
        if form.get(field,"").strip().casefold() != model[key].casefold():
            raise ValueError(f"Correlation requires {field} = {model[key]}.")
    value = plant._number(form, "driver_value", minimum=model["minimum"], maximum=model["maximum"])
    condition = model.get("condition")
    observed = None
    if condition:
        observed = plant._number(form, "condition_value", minimum=condition["minimum"], maximum=condition["maximum"])
    if model["form"] == "linear":
        amount = model["a"] + model["b"] * value
    else:
        log_value = log(value)
        amount = exp(model["a"] + model["b"] * log_value + model.get("c", 0) * log_value**2)
    if not isfinite(amount) or amount <= 0:
        raise ValueError("Correlation produced an invalid purchase cost.")
    if form.get("scope") != "purchase only":
        raise ValueError("These models estimate purchase cost only.")
    data = dict(form, unit_cost=amount, source=model["source"], source_year=model["year"],
                source_currency=model["currency"], mode="correlation")
    item = plant.equipment_entry(data)
    item["correlation"] = {key: model[key] for key in ("library","version","driver","unit","reviewer","limitations","rights")}
    item["correlation"].update(id=int(form["correlation_id"]), value=value)
    if condition:
        item["correlation"]["condition"] = dict(condition, value=observed)
    return item
