"""Read-only workbook adapters for the equipment and plant validation schemas."""

from hashlib import sha256
from pathlib import Path
import re

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "validation_data"
FILES = ("SAMAVESH_Equipment_Validation.xlsx", "SAMAVESH_Ethanol_Plant_Validation.xlsx")
SLUGS = {
    "Heat exchanger": "heat_exchanger", "Distillation column": "distillation_column",
    "Knockout drum": "kod",
    **{name.title(): name for name in
       "absorber adsorber blower centrifuge clarifier compressor dryer fan filter mill pump reactor thickener valve vessel".split()},
}
COUNTRIES = ("India", "USA")


def read_pair(path):
    return (load_workbook(path, read_only=True, data_only=True),
            load_workbook(path, read_only=True, data_only=False))


def load_datasets(folder=DATA):
    missing = [str(folder / name) for name in FILES if not (folder / name).is_file()]
    if missing:
        raise FileNotFoundError("Missing source workbooks: " + ", ".join(missing))
    inventory = []
    for name in FILES:
        path = folder / name
        cached, raw = read_pair(path)
        try:
            sheets = []
            for sheet in raw:
                cached_rows = list(cached[sheet.title].values)
                cells = [c for row in sheet.iter_rows() for c in row if c.value is not None]
                formulas = [c for c in cells if c.data_type == "f"]
                missing_cache = [c.coordinate for c in formulas
                                 if cached_rows[c.row - 1][c.column - 1] is None]
                sheets.append(dict(name=sheet.title, nonempty=len(cells), formulas=len(formulas),
                                   uncached=len(missing_cache), missing_cache=missing_cache))
            inventory.append(dict(name=name, sha256=sha256(path.read_bytes()).hexdigest(), sheets=sheets))
            if name == FILES[0]:
                equipment = equipment_cases(cached, raw)
            else:
                plants = list(plant_cases(cached, raw))
        finally:
            cached.close()
            raw.close()
    return equipment, plants, inventory


def equipment_cases(book, raw):
    results = []
    for name, slug in SLUGS.items():
        for country, column in zip(COUNTRIES, (3, 6)):
            case = dict(id=f"{slug}-{country}", name=name, slug=slug, country=country,
                        file=FILES[0], sheet=name, fields={}, expected={}, sources=[])
            if name not in book.sheetnames:
                case["blocked"] = f"Required worksheet '{name}' is absent."
                results.append(case)
                continue
            rows, formulas = list(book[name].values), list(raw[name].values)
            if rows[0][:3] != ("SAMAVESH field label", "HTML field key", "Browser flag"):
                raise ValueError(f"{name}: unrecognized equipment schema")
            footer = False
            checks = False
            for index, row in enumerate(rows[1:], 2):
                if not row:
                    continue
                label, key, flag = row[:3]
                if label == "CASE REFERENCES":
                    footer = True
                    case["sources"].append(row[column])
                elif label == "Source URL":
                    case["sources"].append(row[column])
                elif label == "Test instructions":
                    case["route"] = str(row[9]).removeprefix("POST ")
                elif label == "INDEPENDENT CHECK":
                    checks = True
                elif checks and label:
                    case["expected"][label] = dict(value=row[column], formula=formulas[index - 1][column],
                                                   reference=f"{name}!{'D' if column == 3 else 'G'}{index}",
                                                   unit=row[1])
                elif not footer and key and re.fullmatch(r"[A-Za-z_]\w*", key):
                    if key in case["fields"]:
                        raise ValueError(f"{name}: duplicate input {key}")
                    case["fields"][key] = dict(label=label, value=row[column], flag=flag,
                                               evidence=row[column + 1], note=row[column + 2],
                                               role=row[9], choices=row[10],
                                               reference=f"{name}!{'D' if column == 3 else 'G'}{index}")
            if not case.get("route", "").startswith("/calculate") or not case["fields"] or not case["expected"]:
                case["blocked"] = "Missing route, inputs or check block."
            results.append(case)
    return results


def _table(book, name, key, stop):
    headers, *rows = list(book[name].values)
    columns = headers[:headers.index(stop)] if stop else headers
    entries = [{column: row[i] for i, column in enumerate(columns) if column and row[i] is not None}
               for row in rows if row and row[0]]
    if len(entries) != len({str(row[key]).casefold() for row in entries}):
        raise ValueError(f"{name}: duplicate {key}")
    return entries


def plant_cases(book, raw):
    for country in COUNTRIES:
        name = f"{country} Finance"
        rows, formulas = list(book[name].values), list(raw[name].values)
        inputs = {row[0]: row[1] for row in rows[1:] if str(row[2]).startswith("Enter input")}
        start = next(i for i, row in enumerate(rows) if row[0] == "EXPECTED OUTPUTS")
        checks = {row[0]: dict(value=row[1], formula=formulas[i][1],
                               reference=f"{name}!B{i + 1}", unit=row[2])
                  for i, row in enumerate(rows) if i > start and row[0]}
        yield dict(id=f"ethanol-{country}", name="100 KLPD ethanol plant", country=country,
                   file=FILES[1], sheet=name, inputs=inputs, expected=checks,
                   basis={row[0]: row[1] for row in list(book[f"{country} Basis"].values)[1:] if row[0]},
                   equipment=_table(book, f"{country} Equipment", "tag", "Normalized budget share"),
                   capital=_table(book, f"{country} Capital", "line_id", None),
                   operating=_table(book, f"{country} OPEX", "line_id", "Full load expense"),
                   cashflow=list(book[f"{country} Cashflow"].values)[1:],
                   sensitivity=list(book[f"{country} Sensitivity"].values)[1:],
                   process=list(book["Shared process"].values), sources=list(book["Sources"].values),
                   notes=list(book["START"].values))
