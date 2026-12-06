"""Portable project input format. Public exports omit private model definitions."""

from . import plant

FORMAT = "samavesh-inputs-1"


def package(project):
    fields = ("basis", "equipment", "capital", "operating", "materials", "products", "revenue_mode", "finance")
    return {"format": FORMAT, "inputs": {key: project[key] for key in fields if key in project}}


def unpack(document):
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise ValueError("Unknown project input format.")
    data = document["inputs"]
    if not isinstance(data, dict):
        raise ValueError("Inputs must be an object.")
    basis = dict(data["basis"])
    for kind, rate in basis.get("utility_tariffs", {}).items():
        basis[kind.replace(" ", "_").lower() + "_tariff"] = rate
    result = dict(basis=plant.design_basis(basis), finance=None)
    for group, parser in (("equipment",plant.equipment_entry), ("capital",plant.capital_entry),
                          ("operating",plant.operating_entry), ("materials",plant.material_entry)):
        rows = data.get(group, [])
        if not isinstance(rows, list) or len(rows) > 10000:
            raise ValueError("Invalid project schedule.")
        if group == "equipment" and any(row.get("mode") == "correlation" for row in rows):
            raise ValueError("Use a database backup to restore private correlation versions.")
        result[group] = [parser(row) for row in rows]
    if data.get("finance"):
        finance = dict(data["finance"])
        for key in ("contingency","tax","utilization","discount"):
            finance[key] *= 100
        result["finance"] = plant.assumptions(finance)
    if "products" in data:
        result["products"] = [plant.revenue_entry(dict(row, product_kind=row["kind"],
                              line_utilization=row["utilization"]*100, saleable_pct=row["saleable"]*100,
                              recovery_pct=row["recovery"]*100)) for row in data["products"]]
    if "revenue_mode" in data:
        result["revenue_mode"] = plant._choice(data,"revenue_mode",("legacy","products"))
    plant.estimate(result)
    return result
