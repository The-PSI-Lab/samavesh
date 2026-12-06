"""Project-level screening from explicitly scoped and normalized inputs."""

from math import fsum, isfinite

from .economics import cashflow_payback, compute_economics, npv_at_rate


METHOD_VERSION = "plant-screening-1"
PRODUCT_METHOD_VERSION = "plant-product-revenue-1"
CAPITAL_CATEGORIES = (
    "Installation", "Piping", "Instrumentation and control", "Electrical",
    "Civil and structural", "Buildings", "Utilities and offsites",
    "Installed equipment block", "Engineering and construction", "Freight", "Applicable duties", "Other capital",
)
OPERATING_CATEGORIES = (
    "Raw materials", "Electricity", "Steam", "Fuel", "Cooling water", "Process water",
    "Refrigeration", "Compressed air", "Consumables", "Catalysts and chemicals",
    "Operating labour", "Maintenance", "Waste treatment", "Environmental compliance",
    "Overheads", "Avoided purchases", "Energy export",
)
EQUIPMENT_TYPES = (
    "Pump", "Heat exchanger", "Vessel", "Reactor", "Compressor", "Distillation column",
    "Valve", "Knockout drum", "Dryer", "Adsorber", "Absorber", "Blower", "Fan",
    "Thickener", "Clarifier", "Filter", "Centrifuge", "Mill",
)


def _number(data, key, minimum=0, maximum=None):
    try:
        value = float(data[key])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError(f"{key}: enter a number.") from None
    if not isfinite(value) or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{key}: enter a finite value in the supported range.")
    return value


def _integer(data, key, minimum, maximum):
    value = _number(data, key, minimum, maximum)
    if value != int(value):
        raise ValueError(f"{key}: enter a whole number.")
    return int(value)


def _text(data, key, required=True):
    value = str(data.get(key, "")).strip()
    if (required and not value) or len(value) > 2000:
        raise ValueError(f"{key}: enter a value of at most 2,000 characters.")
    return value


def _choice(data, key, options):
    value = data.get(key)
    if value not in options:
        raise ValueError(f"{key}: select a supported option.")
    return value


def _optional(data, key, maximum=None):
    if data.get(key) in (None, ""):
        return None
    return _number(data, key, maximum=maximum)


def design_basis(data):
    return {
        **{key: _text(data, key) for key in ("name", "location", "product_unit", "basis_notes", "exclusions")},
        "currency": _choice(data, "currency", ("INR", "USD", "EUR", "GBP", "JPY")),
        "year": _integer(data, "year", 1900, 2200),
        "basis": _choice(data, "basis", ("greenfield", "brownfield")),
        "capacity": _number(data, "capacity"),
        "hours": _number(data, "hours", maximum=8784),
        "owner": _text(data, "owner", required=False),
        "description": _text(data, "description", required=False),
        "electricity_tariff": _optional(data, "electricity_tariff"),
        "utility_tariffs": {kind: _optional(data, kind.replace(" ", "_").lower() + "_tariff")
                           for kind in ("Steam","Fuel","Cooling water","Process water","Refrigeration")},
        "operating_days": _optional(data, "operating_days", 366),
        "balance_reference": _text(data, "balance_reference", required=False),
        "data_status": _choice(data, "data_status", ("synthetic", "user supplied")),
    }


def equipment_entry(data):
    sizing = _choice(data, "sizing", ("externally calculated", "vendor specified"))
    return {
        **{key: _text(data, key) for key in ("tag", "area", "specification", "material",
                                            "conditions", "source", "scope_notes")},
        "type": _choice(data, "type", EQUIPMENT_TYPES),
        "mode": _choice(data, "mode", ("vendor quotation", "user supplied", "correlation", "historical reference")),
        "scope": _choice(data, "scope", ("purchase only", "installed package")),
        "boundary": _choice(data, "boundary", ("ISBL", "OSBL")),
        "sizing": sizing,
        "subtype": _text(data, "subtype", required=False),
        "service": _text(data, "service", required=False),
        "electrical_kw": _optional(data, "electrical_kw"),
        "thermal_kw": _optional(data,"thermal_kw"),
        "thermal_utility": _choice(data,"thermal_utility",("Steam","Fuel","Cooling water","Process water","Refrigeration")) if data.get("thermal_kw") not in ("",None) else None,
        "thermal_tariff_override": _optional(data,"thermal_tariff_override"),
        "baseline_thermal_kw": _optional(data,"baseline_thermal_kw"),
        "baseline_kw": _optional(data, "baseline_kw"),
        "hours_override": _optional(data, "hours_override", 8784),
        "tariff_override": _optional(data, "tariff_override"),
        "maintenance_purchase_pct": _optional(data,"maintenance_purchase_pct",100),
        "maintenance_per_item": _optional(data, "maintenance_per_item"),
        "utility_source": _text(data, "utility_source", required=False),
        "quantity": _integer(data, "quantity", 1, 100000),
        "unit_cost": _number(data, "unit_cost"),
        "source_year": _integer(data, "source_year", 1900, 2200),
        "source_currency": _choice(data, "source_currency", ("INR", "USD", "EUR", "GBP", "JPY")),
        "source_location": _text(data, "source_location"),
        "escalation": _number(data, "escalation", minimum=0.000000001),
        "fx": _number(data, "fx", minimum=0.000000001),
        "location_factor": _number(data, "location_factor", minimum=0.000000001)
        if data.get("location_factor") not in (None, "") else 1.0,
        "adjustment_basis": _text(data, "adjustment_basis", required=False),
    }


def capital_entry(data):
    return {
        "line_id": _text(data, "line_id"),
        "category": _choice(data, "category", CAPITAL_CATEGORIES),
        "boundary": _choice(data, "boundary", ("ISBL", "OSBL")),
        "tag": _text(data, "tag", required=False),
        "amount": _number(data, "amount"),
        "source": _text(data, "source"),
    }


def operating_entry(data):
    return {
        **{key: _text(data, key, required=key not in ("tag",)) for key in
           ("line_id", "area", "source", "tag", "quantity_unit")},
        "category": _choice(data, "category", OPERATING_CATEGORIES),
        "behavior": _choice(data, "behavior", ("fixed", "variable")),
        "quantity": _number(data, "quantity"),
        "rate": _number(data, "rate"),
        "baseline_quantity": (_number(data, "baseline_quantity")
                              if data.get("baseline_quantity") not in (None, "") else None),
    }


def revenue_entry(data):
    unit_basis = _choice(data, "operating_basis", ("annual", "hourly", "daily"))
    kind = _choice(data, "product_kind", ("product", "by-product", "CO2"))
    name = _text(data, "name")
    normalized = name.casefold().replace("₂", "2").replace(" ", "")
    if kind != "CO2" and normalized in ("co2", "carbondioxide"):
        raise ValueError("Select the CO2 type and enter a documented recovery and sale basis.")
    price = _number(data, "price")
    recovery = 1.0
    recovery_source = ""
    if kind == "CO2" and price:
        recovery = _number(data, "recovery_pct", minimum=0.000001, maximum=100) / 100
        recovery_source = _text(data, "recovery_source")
    if unit_basis == "annual":
        periods = 1.0
        if data.get("periods") not in (None, "") and _number(data, "periods") != 1:
            raise ValueError("Annual capacities use one annual period.")
    else:
        limit = 8784 if unit_basis == "hourly" else 366
        periods = _number(data, "periods", minimum=0.000001, maximum=limit)
    return dict(line_id=_text(data, "line_id"), name=name, kind=kind, unit=_text(data, "unit"),
                operating_basis=unit_basis, periods=periods, capacity=_number(data, "capacity"),
                utilization=_number(data, "line_utilization", maximum=100) / 100,
                saleable=_number(data, "saleable_pct", maximum=100) / 100,
                recovery=recovery, recovery_source=recovery_source, price=price,
                source=_text(data, "source"),
                currency=_choice(data, "currency", ("INR", "USD", "EUR", "GBP", "JPY")),
                price_basis=_choice(data, "price_basis", ("real", "nominal, flat")))


def project_revenue(project):
    rows = project.get("products", [])
    if project.get("revenue_mode") != "products":
        return None
    if not rows:
        raise ValueError("Switch to single-product mode before removing the final revenue line.")
    line_ids = set()
    results = []
    for row in rows:
        identity = row["line_id"].casefold()
        if identity in line_ids:
            raise ValueError("Product IDs must be unique.")
        line_ids.add(identity)
        if row["currency"] != project["basis"]["currency"]:
            raise ValueError(f'{row["name"]}: normalize the product price to project currency first.')
        if project.get("finance") and row["price_basis"] != project["finance"]["price_basis"]:
            raise ValueError(f'{row["name"]}: use the project finance price basis.')
        sold = row["capacity"] * row["periods"] * row["utilization"] * row["recovery"] * row["saleable"]
        results.append(dict(row, sold=sold, annual_revenue=sold * row["price"]))
    return results


def assumptions(data):
    fields = ("product_price", "baseline_revenue", "working_capital", "residual", "depreciable_capital")
    return {
        **{key: _number(data, key) for key in fields},
        **{key: _number(data, key, maximum=100) / 100 for key in ("contingency", "tax", "utilization")},
        "startup_months": _optional(data, "startup_months", 12) or 0,
        "depreciation_method": _choice(data, "depreciation_method", ("straight line", "150% DB 5y half-year"))
                               if data.get("depreciation_method") else "straight line",
        "discount": _number(data, "discount") / 100,
        "years": _integer(data, "years", 1, 100),
        "construction": _integer(data, "construction", 0, 20),
        "price_basis": _choice(data, "price_basis", ("real", "nominal, flat")),
    }


def _equipment_value(item, basis):
    needs_fx = item["source_currency"] != basis["currency"]
    needs_escalation = item["source_year"] != basis["year"]
    geography = item.get("location_factor", 1.0)
    if (needs_fx or needs_escalation or geography != 1) and not item["adjustment_basis"]:
        raise ValueError(f'{item["tag"]}: document the adjustment sources and applicability.')
    if (not needs_fx and item["fx"] != 1) or (not needs_escalation and item["escalation"] != 1):
        raise ValueError(f'{item["tag"]}: use unit factors when currency or year matches the estimate.')
    return item["quantity"] * item["unit_cost"] * item["escalation"] * item["fx"] * geography


def equipment_expenses(items, basis):
    rows = []
    for item in items:
        tag = item["tag"]
        power = item.get("electrical_kw")
        if power is not None:
            hours = item.get("hours_override")
            if hours is None:
                hours = basis["hours"]
            rate = item.get("tariff_override")
            if rate is None:
                rate = basis.get("electricity_tariff")
            if rate is None or not item.get("utility_source"):
                raise ValueError(f"{tag}: supply an electricity tariff and consumption source.")
            scale = hours * item["quantity"]
            base = item.get("baseline_kw")
            rows.append(dict(line_id=f"{tag}/electricity", category="Electricity", behavior="variable",
                             area=item["area"], tag=tag, quantity=power * scale, quantity_unit="kWh",
                             rate=rate, baseline_quantity=None if base is None else base * scale,
                             source=item["utility_source"]))
        if item.get("thermal_kw") is not None:
            hours = item.get("hours_override")
            hours = basis["hours"] if hours is None else hours
            kind = item["thermal_utility"]
            rate = item.get("thermal_tariff_override")
            if rate is None:
                rate = basis.get("utility_tariffs", {}).get(kind)
            if rate is None or not item.get("utility_source"):
                raise ValueError(f"{tag}: supply a purchased thermal tariff and utility source.")
            scale = hours * item["quantity"]
            baseline = item.get("baseline_thermal_kw")
            rows.append(dict(line_id=f"{tag}/{kind}",category=kind,behavior="variable",area=item["area"],
                             tag=tag,quantity=item["thermal_kw"]*scale,quantity_unit="kWh thermal",rate=rate,
                             baseline_quantity=None if baseline is None else baseline*scale,source=item["utility_source"]))
        annual = item.get("maintenance_per_item")
        percent = item.get("maintenance_purchase_pct")
        if percent is not None:
            if annual is not None or item["scope"] != "purchase only":
                raise ValueError("Purchase-based maintenance requires a purchase-only scope and no fixed allowance.")
            annual = item["extended"] / item["quantity"] * percent / 100
        if annual is not None:
            rows.append(dict(line_id=f"{tag}/maintenance", category="Maintenance", behavior="fixed",
                             area=item["area"], tag=tag, quantity=item["quantity"], quantity_unit="item",
                             rate=annual, baseline_quantity=None, source=item["source"]))
    return rows


MATERIAL_KINDS = ("Purchased feedstock", "Internal stream", "Recycle", "Waste")


def material_entry(data):
    kind = _choice(data, "kind", MATERIAL_KINDS)
    return dict(line_id=_text(data, "line_id"), name=_text(data, "name"), kind=kind,
                quantity=_number(data, "quantity"), quantity_unit=_text(data, "quantity_unit"),
                period=_choice(data, "period", ("hour", "day", "year")), source=_text(data, "source"),
                rate=_number(data, "rate") if kind in ("Purchased feedstock", "Waste") else None,
                baseline_quantity=_optional(data, "baseline_quantity"))


def material_expenses(project, basis):
    rows = []
    for item in project.get("materials", []):
        if item["kind"] not in ("Purchased feedstock", "Waste"):
            continue
        factor = {"hour": basis["hours"], "day": basis.get("operating_days"), "year": 1}[item["period"]]
        if factor is None:
            raise ValueError("Enter the operating days for daily material quantities.")
        baseline = item.get("baseline_quantity")
        rows.append(dict(line_id="material/" + item["line_id"],
                         category="Waste treatment" if item["kind"] == "Waste" else "Raw materials",
                         behavior="variable", area=item["name"], tag="", quantity=item["quantity"] * factor,
                         quantity_unit=item["quantity_unit"], rate=item["rate"], source=item["source"],
                         baseline_quantity=None if baseline is None else baseline * factor))
    return rows


def estimate(project):
    basis, fiscal = project["basis"], project.get("finance")
    products = project_revenue(project)
    items = {item["tag"].casefold(): item for item in project["equipment"]}
    if len(items) != len(project["equipment"]):
        raise ValueError("Equipment tags must be unique.")
    equipment = [dict(item, extended=_equipment_value(item, basis)) for item in items.values()]
    for line in project["capital"]:
        tag = line["tag"].casefold()
        if tag and (tag not in items or items[tag]["boundary"] != line["boundary"]):
            raise ValueError(f'{line["line_id"]}: use a known equipment tag in the same boundary.')
        if line["category"] == "Installation" and not tag:
            raise ValueError("Installation must name the equipment tag it covers.")
        if tag and items[tag]["scope"] == "installed package":
            raise ValueError(f'{tag}: a separate tagged capital line overlaps the installed package.')

    derived = equipment_expenses(equipment, basis) + material_expenses(project, basis)
    operating_inputs = project["operating"] + derived
    for group in ("capital", "operating"):
        keys = [line["line_id"].casefold() for line in (operating_inputs if group == "operating" else project[group])]
        if len(set(keys)) != len(keys):
            raise ValueError(f"Use each {group} scope ID once.")
    if equipment and any(c["category"] == "Installed equipment block" for c in project["capital"]):
        raise ValueError("Use itemized equipment or aggregate installed blocks in a given estimate.")
    capital = [dict(line, extended=line["amount"]) for line in project["capital"]]
    boundaries = {key: fsum(line["extended"] for line in equipment + capital if line["boundary"] == key)
                  for key in ("ISBL", "OSBL")}
    direct = fsum(boundaries.values())
    operating = []
    brownfield = basis["basis"] == "brownfield"
    for line in operating_inputs:
        tag = line["tag"].casefold()
        if tag and (tag not in items or line["area"] != items[tag]["area"]):
            raise ValueError(f'{line["line_id"]}: use a known OPEX equipment tag in the same area.')
        if line["category"] == "Avoided purchases":
            raise ValueError("Record reduced purchased quantities instead of an avoided-purchase credit.")
        if not brownfield and line["baseline_quantity"] is not None:
            raise ValueError(f'{line["line_id"]}: baseline quantities require brownfield mode.')
        multiplier = fiscal["utilization"] if fiscal and line["behavior"] == "variable" else 1
        sign = -1 if line["category"] == "Energy export" else 1
        baseline_qty = line["baseline_quantity"]
        operating.append(dict(line, extended=sign * line["quantity"] * line["rate"] * multiplier,
                              baseline=None if baseline_qty is None else sign * baseline_qty * line["rate"] * multiplier))

    annual_opex = fsum(line["extended"] for line in operating) if operating else None
    baseline_opex = None
    if brownfield and operating and all(line["baseline"] is not None for line in operating):
        baseline_opex = fsum(line["baseline"] for line in operating)
    production = basis["capacity"] * (fiscal["utilization"] if fiscal else 1)
    breakdown = {
        key: {value: fsum(line["extended"] for line in operating if line[key] == value)
              for value in sorted({line[key] for line in operating if line[key]})}
        for key in ("category", "area", "behavior", "tag")
    }
    result = dict(equipment=equipment, capital=capital, boundaries=boundaries, direct=direct,
                  operating=operating, opex=annual_opex, baseline_opex=baseline_opex,
                  production=production, unit_opex=annual_opex / production
                  if production and annual_opex is not None else None,
                  operating_breakdown=breakdown,
                  capex=None, finance=None)
    if fiscal and (equipment or capital):
        fci = direct * (1 + fiscal["contingency"])
        if fiscal["depreciable_capital"] > fci:
            raise ValueError("Depreciable capital cannot exceed fixed capital investment.")
        result["capex"] = dict(contingency=fci - direct, fci=fci, working=fiscal["working_capital"],
                               total=fci + fiscal["working_capital"])
        if not brownfield and fiscal["baseline_revenue"]:
            raise ValueError("Baseline revenue requires brownfield mode.")
        if (equipment or any(c["category"] == "Installed equipment block" for c in capital)) and operating and (not brownfield or baseline_opex is not None):
            result["finance"] = _financial(fiscal, fci, production, operating, baseline_opex, products)
    if products is not None:
        result["products"] = products
        result["total_revenue"] = fsum(line["annual_revenue"] for line in products)
    _check_result(result)
    return result


def _check_result(value):
    if isinstance(value, dict):
        for child in value.values():
            _check_result(child)
    elif isinstance(value, list):
        for child in value:
            _check_result(child)
    elif isinstance(value, float) and not isfinite(value):
        raise ValueError("The project result exceeded the supported range.")


def _financial(fiscal, fci, production, operating, baseline_opex, products=None):
    years, discount = fiscal["years"], fiscal["discount"]
    draws = max(1, fiscal["construction"])
    working = fiscal["working_capital"]
    invested = fci + working
    fractions = [1 / years] * years
    if fiscal.get("depreciation_method") == "150% DB 5y half-year":
        remaining = 1.0
        fractions = []
        for life_remaining, duration in ((5, .5), (4.5, 1), (3.5, 1), (2.5, 1), (1.5, 1), (.5, .5)):
            share = min(remaining, max(.3 * remaining, remaining / life_remaining) * duration)
            fractions.append(share)
            remaining -= share
    expense = fsum(line["extended"] for line in operating)
    baseline_margin = fiscal["baseline_revenue"] - (baseline_opex or 0)

    def schedule(revenue):
        margin = revenue - expense - baseline_margin
        annual = margin - max(0, margin - fiscal["depreciable_capital"] * fractions[0]) * fiscal["tax"]
        rows = [{"year": year, "capital": -fci / draws,
                 "working": -working if year == draws - 1 else 0,
                 "revenue": 0, "opex": 0, "depreciation": 0, "tax": 0,
                 "baseline_margin": 0, "residual": 0} for year in range(draws)]
        for year in range(draws, draws + years):
            terminal = year == draws + years - 1
            index = year - draws
            actual_revenue = revenue * (1 - fiscal.get("startup_months", 0) / 12) if index == 0 else revenue
            depreciation = fiscal["depreciable_capital"] * (fractions[index] if index < len(fractions) else 0)
            tax = max(0, actual_revenue - expense - baseline_margin - depreciation) * fiscal["tax"]
            rows.append(dict(year=year, capital=0, working=working if terminal else 0,
                             revenue=actual_revenue, opex=expense, depreciation=depreciation, tax=tax,
                             baseline_margin=baseline_margin,
                             residual=fiscal["residual"] if terminal else 0))
        for row in rows:
            row["cash"] = fsum((row["capital"], row["working"], row["revenue"], -row["opex"],
                               -row["tax"], -row["baseline_margin"], row["residual"]))
        return rows, annual

    def revenue_npv(revenue):
        rows, _ = schedule(revenue)
        return npv_at_rate(discount, [row["cash"] for row in rows])

    price = fiscal["product_price"]
    revenue = price * production if products is None else fsum(line["annual_revenue"] for line in products)
    rows, annual = schedule(revenue)
    flows = [row["cash"] for row in rows]
    economics = compute_economics(flows, invested, annual, discount)
    fixed = fsum(line["extended"] for line in operating if line["behavior"] == "fixed")
    variable = expense - fixed
    contribution = price - variable / production if production and products is None else None
    break_even = (max(0, fixed) / contribution if baseline_opex is None and
                  contribution is not None and contribution > 0 else None)
    minimum_price = None
    main_products = [row for row in (products or []) if row["kind"] == "product"]
    sale_volume = production if products is None else (main_products[0]["sold"] if len(main_products) == 1 else 0)
    other_revenue = revenue - main_products[0]["annual_revenue"] if products is not None and len(main_products) == 1 else 0
    if sale_volume:
        if revenue_npv(other_revenue) >= 0:
            minimum_price = 0.0
        else:
            lower, upper = 0.0, max(1.0, price)
            for _ in range(160):
                if revenue_npv(upper * sale_volume + other_revenue) >= 0:
                    break
                upper *= 2
            else:
                upper = None
            if upper is not None:
                for _ in range(80):
                    middle = lower + (upper - lower) / 2
                    if revenue_npv(middle * sale_volume + other_revenue) < 0:
                        lower = middle
                    else:
                        upper = middle
                minimum_price = upper
    result = dict(rows=rows, annual=annual, npv=economics.npv, irr=economics.irr,
                payback=cashflow_payback(flows, 0), discounted_payback=economics.discounted_payback_years,
                roi=fsum(flows) / invested if invested else None, break_even=break_even,
                minimum_price=minimum_price,
                sensitivity=[dict(change=change, npv=revenue_npv(
                    (price * (1 + change / 100)) * production if products is None else revenue * (1 + change / 100)
                )) for change in (-20, -10, 0, 10, 20)])
    if products is not None:
        result["product_sensitivity"] = [
            dict(name=line["name"], line_id=line["line_id"],
                 values=[dict(change=change, npv=revenue_npv(revenue + line["annual_revenue"] * change / 100))
                         for change in (-20, -10, 0, 10, 20)]) for line in products
        ]
    return result
