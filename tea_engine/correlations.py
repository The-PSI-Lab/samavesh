"""Closed-form, versioned correlations. Definitions are installed by the local DB operator."""

import json
from math import exp, isfinite, log
from . import plant
from .cost_methods import CURRENCIES


def definition(raw):
    if set(raw) != set(("library", "version", "family", "subtype", "material", "driver", "unit",
                        "currency", "year", "minimum", "maximum", "a", "b", "form", "source",
                        "reviewer", "limitations", "rights")):
        raise ValueError("Definition fields must match the documented schema exactly.")
    data = {key: plant._text(raw, key) for key in raw}
    for key in ("a", "b"):
        data[key] = float(raw[key])
        if not isfinite(data[key]):
            raise ValueError("Coefficients must be finite.")
    for key in ("minimum", "maximum"):
        data[key] = plant._number(raw, key, minimum=1e-15)
    if data["minimum"] > data["maximum"]:
        raise ValueError("Invalid correlation range.")
    data["year"] = plant._integer(raw, "year", 1900, 2200)
    for key, choices in (("form", ("log-linear", "linear")), ("rights", ("local evaluation","commercial approved")),
                         ("currency", CURRENCIES), ("family", plant.EQUIPMENT_TYPES)):
        plant._choice(raw, key, choices)
    return data


def install(db, project, raw):
    model = definition(raw)
    db.execute("INSERT INTO correlation_versions(project,library,version,definition) VALUES(?,?,?,?)",
               (project, model["library"], model["version"], json.dumps(model, allow_nan=False)))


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
    amount = (exp(model["a"] + model["b"] * log(value)) if model["form"] == "log-linear"
              else model["a"] + model["b"] * value)
    if not isfinite(amount) or amount <= 0:
        raise ValueError("Correlation produced an invalid purchase cost.")
    if form.get("scope") != "purchase only":
        raise ValueError("These models estimate purchase cost only.")
    data = dict(form, unit_cost=amount, source=model["source"], source_year=model["year"],
                source_currency=model["currency"], mode="correlation")
    item = plant.equipment_entry(data)
    item["correlation"] = {key: model[key] for key in ("library","version","driver","unit","reviewer","limitations","rights")}
    item["correlation"].update(id=int(form["correlation_id"]), value=value)
    return item
