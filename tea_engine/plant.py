"""Plant costs and annual discounted cash flows in one project currency."""

import math

from numpy_financial import irr


ASSUMPTIONS = {
    "additional_capital": ("Additional capital other than contingency and working capital", 0),
    "nondepreciable_capital": ("Nondepreciable capital included above", 0),
    "contingency_pct": ("Contingency (% of installed and additional capital)", 0),
    "working_capital_pct": ("Working capital (% of total capital investment)", 0),
    "plant_utility": ("Additional purchased utilities per year", 0),
    "labor": ("Plant-wide labour per year", 0),
    "plant_maintenance": ("Additional plant maintenance per year", 0),
    "other_opex": ("Other plant operating costs per year", 0),
    "plant_life": ("Operating life (years)", 15),
    "construction_years": ("Construction period (years)", 1),
    "discount_rate": ("Required return (%)", 10),
    "tax_rate": ("Income tax (%)", 0),
    "depreciation_years": ("Depreciation recovery period (years, 0 for none)", 0),
    "startup_months": ("Months with full costs and no sales in first operating year", 0),
    "residual_value": ("After-tax residual value", 0),
}


def number(values, field, default=None, *, minimum=0, maximum=1e30):
    raw = values.get(field)
    if raw in (None, ""):
        raw = default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"Enter a number for {field.replace('_', ' ')}.") from None
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{field.replace('_', ' ').capitalize()} must be between {minimum:g} and {maximum:g}.")
    return value


def integer(values, field, default=None, *, minimum=0, maximum=100):
    value = number(values, field, default, minimum=minimum, maximum=maximum)
    if value != int(value):
        raise ValueError(f"{field.replace('_', ' ').capitalize()} must be a whole number.")
    return int(value)


def settings(values):
    result = {key: number(values, key, default) for key, (_, default) in ASSUMPTIONS.items()}
    for key in ("plant_life", "construction_years", "depreciation_years"):
        result[key] = integer(values, key, ASSUMPTIONS[key][1], minimum=key != "depreciation_years")
    for key in ("discount_rate", "tax_rate", "contingency_pct", "working_capital_pct", "startup_months"):
        limit = {"working_capital_pct": 99.99, "startup_months": 12, "contingency_pct": 1000}.get(key, 100)
        result[key] = number(values, key, ASSUMPTIONS[key][1], maximum=limit)
    method = values.get("depreciation_method", "straight_line")
    if method not in {"straight_line", "declining_150"}:
        raise ValueError("Select a supported depreciation method.")
    result["depreciation_method"] = method
    return result


def depreciation(fixed, years, method):
    if not years:
        return []
    periods = [1.0] * years
    if method == "declining_150":
        periods = [0.5] + [1.0] * (years - 1) + [0.5]
    remaining_value = fixed
    remaining_years = years
    amounts = []
    for period in periods:
        rate = 1 / remaining_years
        if method == "declining_150":
            rate = max(rate, 1.5 / years)
        amount = min(remaining_value, remaining_value * period * rate)
        amounts.append(amount)
        remaining_value -= amount
        remaining_years -= period
    return amounts


def payback(flows):
    total = flows[0]
    for year, flow in enumerate(flows[1:], 1):
        if total < 0 <= total + flow:
            return year - 1 - total / flow
        total += flow
    return None


def capital_totals(installed, inputs):
    direct_capital = installed + inputs["additional_capital"]
    contingency = direct_capital * inputs["contingency_pct"] / 100
    fixed = direct_capital + contingency
    wc_fraction = inputs["working_capital_pct"] / 100
    working = fixed * wc_fraction / (1 - wc_fraction)
    return dict(installed=installed, additional_capital=inputs["additional_capital"],
                contingency=contingency, fixed=fixed, working=working, tci=fixed + working)


def aggregate(project, equipment, inputs):
    costs = [row["outputs"] for row in equipment]
    purchase_values = [row["purchase_cost"] for row in costs]
    purchase = sum(cost for cost in purchase_values if cost is not None)
    capital = capital_totals(sum(row["installed_cost"] for row in costs), inputs)
    feedstocks = project["materials"].get("feedstocks", [])
    products = project["materials"].get("products", [])
    raw_materials = sum(row["quantity"] * row["price"] for row in feedstocks)
    utility = sum(row["utility_expenditure"] for row in costs) + inputs["plant_utility"]
    maintenance = sum(row["maintenance"] for row in costs) + inputs["plant_maintenance"]
    equipment_other = sum(row["other_opex"] for row in costs)
    operating = raw_materials + utility + maintenance + equipment_other + inputs["labor"] + inputs["other_opex"]
    avoided = sum(row["avoided_expenditure"] for row in costs)
    exported = sum(row["export_revenue"] for row in costs)
    revenue = sum(row["quantity"] * row["price"] for row in products) + exported
    return dict(capital, purchase=purchase, purchase_complete=all(v is not None for v in purchase_values),
                raw_materials=raw_materials, utility=utility, maintenance=maintenance,
                equipment_other=equipment_other, labor=inputs["labor"], other_opex=inputs["other_opex"],
                opex=operating, revenue=revenue, export_revenue=exported, avoided=avoided,
                surplus=revenue + avoided - operating)


def cashflow_model(totals, inputs):
    fixed = totals["fixed"]
    working = totals["working"]
    operating = totals["opex"]
    avoided = totals["avoided"]
    years = inputs["plant_life"]
    construction = inputs["construction_years"]
    discount = inputs["discount_rate"] / 100
    tax_rate = inputs["tax_rate"] / 100
    nondepreciable = number(inputs, "nondepreciable_capital", maximum=inputs["additional_capital"])
    allowances = depreciation(fixed - nondepreciable, inputs["depreciation_years"], inputs["depreciation_method"])
    startup_fraction = 1 - inputs["startup_months"] / 12

    def cashflows(annual_revenue):
        rows = []
        cumulative = 0
        for year in range(construction + years):
            service_year = year - construction
            capital = fixed / construction if service_year < 0 else 0
            working_change = working if service_year == -1 else 0
            working_change -= working if service_year == years - 1 else 0
            sales = annual_revenue * (startup_fraction if service_year == 0 else 1) if service_year >= 0 else 0
            expense = operating if service_year >= 0 else 0
            savings = avoided if service_year >= 0 else 0
            allowance = allowances[service_year] if 0 <= service_year < len(allowances) else 0
            tax = max(sales + savings - expense - allowance, 0) * tax_rate
            residual = inputs["residual_value"] if service_year == years - 1 else 0
            cash = sales + savings - expense - tax - capital - working_change + residual
            cumulative += cash
            rows.append(dict(year=year, revenue=sales, opex=expense, avoided=savings,
                             depreciation=allowance, tax=tax, fixed_capital=capital,
                             working_capital=working_change, residual=residual, cash=cash,
                             discounted=cash / (1 + discount) ** year, cumulative=cumulative))
        return rows

    return cashflows


def net_present_value(rows):
    return sum(row["discounted"] for row in rows)


def analyze(project, equipment, assumptions):
    inputs = settings(assumptions)
    totals = aggregate(project, equipment, inputs)
    revenue = totals["revenue"]
    products = project["materials"].get("products", [])
    cashflows = cashflow_model(totals, inputs)
    rows = cashflows(revenue)
    flows = [row["cash"] for row in rows]
    signs = [value > 0 for value in flows if value]
    unique_sign_change = sum(a != b for a, b in zip(signs, signs[1:])) == 1
    internal_rate = float(irr(flows)) if unique_sign_change else None
    msp = None
    if products and products[0]["quantity"] > 0:
        primary = products[0]
        other_revenue = revenue - primary["quantity"] * primary["price"]

        def value_at_price(price):
            return net_present_value(cashflows(other_revenue + primary["quantity"] * price))

        low, high = 0.0, max(1.0, primary["price"])
        while value_at_price(high) < 0 and high < 1e30:
            high *= 2
        if value_at_price(low) <= 0 <= value_at_price(high):
            for _ in range(100):
                midpoint = (low + high) / 2
                if value_at_price(midpoint) < 0:
                    low = midpoint
                else:
                    high = midpoint
            msp = (low + high) / 2

    return dict(totals, rows=rows, npv=net_present_value(rows),
                irr=internal_rate if internal_rate is not None and math.isfinite(internal_rate) else None,
                payback=payback(flows), discounted_payback=payback([row["discounted"] for row in rows]),
                msp=msp, msp_product=products[0]["name"] if products else None)
