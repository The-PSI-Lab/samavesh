"""Independent fixture arithmetic. This module never imports SAMAVESH."""

from math import fsum, log


def npv(flows, rate):
    return fsum(value / (1 + rate) ** year for year, value in enumerate(flows))


def root(function, low, high):
    negative_at_left = function(low) < 0
    for _ in range(100):
        middle = (low + high) / 2
        if (function(middle) < 0) == negative_at_left:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def conventional_irr(flows):
    signs = [x > 0 for x in flows if x]
    if sum(a != b for a, b in zip(signs, signs[1:])) != 1:
        return None
    low, high = -.99, 1.0
    while npv(flows, low) * npv(flows, high) > 0 and high < 1e5:
        high *= 2
    return root(lambda rate: npv(flows, rate), low, high) if npv(flows, low) * npv(flows, high) <= 0 else None


def payback(flows, rate=0):
    cumulative = 0
    for year, flow in enumerate(flows):
        current = flow / (1 + rate) ** year
        before = cumulative
        cumulative += current
        if before < 0 <= cumulative:
            return year - 1 - before / current
    return None


POWER = {"W": .001, "kW": 1, "MW": 1000, "hp": .745699872, "Btu/hr": .00029307107}
TARIFF = {"$/kWh": 1, "$/MWh": .001, "$/GJ": .0036}
FLOW = {"m3/h": 1 / 3600, "m3/s": 1, "L/min": 1 / 60000, "gal/min": .003785411784 / 60}
MASS = {"kg/h": 1 / 3600, "kg/s": 1, "lb/h": .45359237 / 3600}
DROP = {"Pa": 1, "kPa": 1000, "MPa": 1e6, "bar": 1e5, "psi": 6894.757293168}


def equipment_reference(case):
    inputs = {key: field["value"] for key, field in case["fields"].items()}

    def load(name, unit_key=None):
        return inputs[name] * POWER[inputs.get(unit_key or name + "_unit") or "kW"]

    slug = case["slug"]
    services = []
    if slug == "valve":
        unit = inputs["flow_rate_unit"]
        rate = FLOW[unit] if unit in FLOW else MASS[unit] / inputs["liquid_density"]
        flow = inputs["flow_rate"] * rate
        hydraulic = flow * DROP[inputs["pressure_drop_unit"]] * inputs["pressure_drop"] / 1000
        shaft = hydraulic * 100 / inputs["pump_efficiency"]
        purchased = shaft * 100 / inputs["motor_efficiency"]
    elif slug == "distillation_column":
        purchased = load("reboiler_duty")
        services.append((load("condenser_duty"), "cooling"))
    elif slug == "thickener" or "power_basis" in inputs:
        purchased = load("rake_power" if slug == "thickener" else "power", "power_unit")
        if inputs["power_basis"] == "shaft":
            purchased *= 100 / inputs["drive_efficiency"]
    elif inputs.get("heat_duty") is not None:
        purchased = load("heat_duty")
    else:
        purchased = inputs["auxiliary_kw"]
    services.append((purchased, "utility"))
    hours = inputs["operating_hours"]
    kwh = sum(kw for kw, _ in services) * hours
    utility = fsum(kw * hours * inputs[prefix + "_cost"]
                   * TARIFF[inputs[prefix + "_cost_unit"]] for kw, prefix in services)
    bare = inputs["purchase_cost"] * inputs["bare_module_factor"]
    fci = bare * (1 + inputs["contingency_pct"] / 100)
    working = fci * inputs["working_capital_pct"] / 100
    tci = fci + working
    maintenance = tci * inputs["maintenance_pct"] / 100
    cost = utility + maintenance
    years, discount = int(inputs["plant_life"]), inputs["discount_rate"] / 100
    flows = [-tci] + [-cost] * years
    result = {
        "Purchased load": kwh / hours if hours else sum(x for x, _ in services),
        "Annual purchased energy": kwh, "Annual purchased utility cost": utility,
        "Bare module cost": bare, "Fixed capital investment": fci, "Working capital": working,
        "Total capital investment": tci, "Annual maintenance": maintenance,
        "Annual operating expenditure": cost, "Annual net cash": -cost, "NPV": npv(flows, discount),
        "IRR": conventional_irr(flows), "Simple payback": payback(flows),
        "Discounted payback": payback(flows, discount), "Cash flow sequence": flows,
    }
    if slug == "heat_exchanger" and inputs.get("sizing_duty_kw"):
        a, b = inputs["hot_in"] - inputs["cold_out"], inputs["hot_out"] - inputs["cold_in"]
        lmtd = a if a == b else (a - b) / log(a / b)
        result["Counterflow LMTD (K)"] = lmtd
        result["Screening area (m²)"] = inputs["sizing_duty_kw"] * 1000 / (inputs["overall_u"] * lmtd)
    if slug == "valve":
        result.update({"Valve hydraulic kW": hydraulic, "Valve shaft kW": shaft})
    for i, change in enumerate(range(-50, 51, 10)):
        multiplier = 1 + change / 100
        result[f"Tariff sensitivity {change}%"] = npv(
            [-tci] + [-(utility * multiplier + maintenance)] * years, discount)
        result[f"Purchase sensitivity {change}%"] = npv(
            [-tci * multiplier] + [-(utility + maintenance * multiplier)] * years, discount)
    for change in range(0, 31, 2):
        result[f"Discount sensitivity {change}%"] = npv(flows, change / 100)
    return result


def plant_extras(case):
    """Independent schedule for any checks whose workbook provenance is the app."""
    finance = case["inputs"]
    discount = finance["discount"] / 100
    usage = finance["utilization"] / 100
    capacity = case["basis"]["capacity"] * usage
    capex_lines = fsum(row["unit_cost"] * row["quantity"] * row["escalation"] *
                      row["fx"] * row.get("location_factor", 1) for row in case["equipment"])
    capex_lines += fsum(row["amount"] for row in case["capital"])
    fci = capex_lines * (1 + finance["contingency"] / 100)
    working = finance["working_capital"]
    annual_opex = fsum(row["rate"] * row["quantity"] * (usage if row["behavior"] == "variable" else 1)
                       for row in case["operating"])
    count = max(1, int(finance["construction"]))
    years = int(finance["years"])

    def flows(price):
        margin = price * capacity - annual_opex
        tax = max(0, margin - finance["depreciable_capital"] / years) * finance["tax"] / 100
        cash = [-fci / count] * count + [margin - tax] * years
        cash[count - 1] -= working
        cash[-1] += working + finance["residual"]
        return cash

    price = finance["product_price"]
    cash = flows(price)
    highest = max(1, price) * 10
    price_npv = lambda candidate: npv(flows(candidate), discount)
    return {"Payback": payback(cash), "Discounted payback": payback(cash, discount),
            "Minimum selling price": root(price_npv, 0, highest) if price_npv(highest) >= 0 else None}
