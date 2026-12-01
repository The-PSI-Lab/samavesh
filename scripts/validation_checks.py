"""Check application outputs and retain evidence for the validation reports."""

from html.parser import HTMLParser
from math import isclose, fsum
import re

from flask import template_rendered

from scripts.validation_reference import equipment_reference, plant_extras


def scalar(text):
    text = str(text).strip().replace("−", "-")
    if not text or text.startswith("N/A"):
        return None
    number = re.search(r"[\d,]+(?:\.\d+)?", text)
    if not number:
        return text
    return float(number[0].replace(",", "")) * (-1 if text.startswith("-") else 1)


def inputs(case):
    return {name: meta["value"] for name, meta in case["fields"].items() if meta["value"] is not None}


class Fields(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.items = {}
        self.active_select = None
        self.option = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        pairs = dict(attrs)
        if tag in ("input", "select", "textarea") and pairs.get("name"):
            self.items[pairs["name"]] = dict(kind=pairs.get("type", tag), options=[], **pairs)
        if tag == "select":
            self.active_select = pairs.get("name")
        if tag == "option" and self.active_select:
            self.option = [pairs.get("value"), "", "disabled" in pairs]

    def handle_data(self, data):
        if self.option is not None:
            self.option[1] += data

    def handle_endtag(self, tag):
        if tag in ("option", "select") and self.option is not None:
            value, label, disabled = self.option
            actual = value if value is not None else label.strip()
            if actual and not disabled:
                self.items[self.active_select]["options"].append(actual)
            self.option = None
        if tag == "select":
            self.active_select = None


def capture(app, client, route, data):
    context = {}

    def save(sender, template, context_data=None, **kwargs):
        context.update(kwargs.get("context", context_data))

    with template_rendered.connected_to(save, app):
        response = client.post(route, data=data)
    return response, context


def eq_actual(context):
    capex, opex, econ = (context[key] for key in ("capex", "opex", "econ"))
    result = chart_actual(context["chart_data"], opex.operating_hours)
    result.update({
        "Annual purchased energy": fsum(line.purchased_kwh for line in opex.utilities)
        if all(line.purchased_kwh is not None for line in opex.utilities) else None,
        "Annual operating expenditure": opex.operating_expenditure,
        "Simple payback": econ.simple_payback_years if econ else None,
        "Discounted payback": econ.discounted_payback_years if econ else None,
        "Annual net cash": opex.annual_cash,
    })
    result["Purchased load"] = (result["Annual purchased energy"] / opex.operating_hours
                                if opex.operating_hours and result["Annual purchased energy"] is not None
                                else None)
    design = context.get("design", {})
    for actual, label in (("Valve hydraulic kW", "Hydraulic power (kW)"),
                          ("Valve shaft kW", "Pump shaft power (kW)"),
                          ("Screening area (m²)", "Screening heat-transfer area (m²)"),
                          ("Counterflow LMTD (K)", "Counterflow LMTD (K)")):
        if label in design:
            result[actual] = design[label]
    return result


def chart_actual(chart, hours=None):
    purchase, installation, contingency, working = chart["capex_breakdown"]["values"]
    opex = dict(zip(chart["opex_breakdown"]["labels"], chart["opex_breakdown"]["values"]))
    sensitivity, discount = chart["npv_sensitivity"], chart["discount_sensitivity"]
    flows = chart["cashflow"]["net"]
    utility, maintenance = opex["Purchased utility"], opex["Maintenance"]
    result = {"Bare module cost": purchase + installation,
              "Fixed capital investment": purchase + installation + contingency,
              "Working capital": working, "Total capital investment": fsum((purchase, installation, contingency, working)),
              "Annual purchased utility cost": -utility if utility is not None else None,
              "Annual maintenance": -maintenance, "IRR": chart["irr"],
              "Annual net cash": flows[1] if len(flows) > 1 else None, "Cash flow sequence": flows,
              "NPV": sensitivity["utility"][5] if sensitivity else None}
    if sensitivity:
        for key, label in (("utility", "Tariff"), ("purchase", "Purchase")):
            result.update({f"{label} sensitivity {change}%": value for change, value
                           in zip(sensitivity["pct_changes"], sensitivity[key])})
        result.update({f"Discount sensitivity {change}%": value
                       for change, value in zip(discount["rates"], discount["npv"])})
    return result


def references(case, kind):
    independent = equipment_reference(case) if kind == "equipment" else plant_extras(case)
    checks = {}
    for metric, data in case["expected"].items():
        value = data["value"]
        if metric in independent and (value is None or "app engine reference" in str(data.get("unit", ""))):
            checks[metric] = (independent[metric], "Independent calculation", data["reference"])
        elif value is None:
            checks[metric] = (None, "No independent reference", data["reference"])
        else:
            if isinstance(value, str) and value.startswith("N/A"):
                value = None
            checks[metric] = (value, "Independent workbook calculation", data["reference"])
    checks.update({key: (value, "Independent calculation", "Recomputed from source inputs")
                   for key, value in independent.items() if key not in checks})
    return checks


def compare(expected, actual, abs_tol, rel_tol):
    if isinstance(expected, list) and isinstance(actual, list):
        return len(expected) == len(actual) and all(compare(x, y, abs_tol, rel_tol)
                                                   for x, y in zip(expected, actual))
    if type(expected) in (float, int) and type(actual) in (float, int):
        return isclose(actual, expected, abs_tol=abs_tol, rel_tol=rel_tol)
    return expected == actual


def measurements(checks, actual, *, displayed=False):
    results = []
    for metric, (expected, evidence, source) in checks.items():
        value = actual.get(metric)
        tol = (0.005001 if displayed else 0.000001)
        if displayed and metric == "IRR":
            tol = .000051
        if metric not in actual or evidence == "No independent reference":
            status = "blocked"
        else:
            status = "pass" if compare(expected, value, tol, 1e-10) else "fail"
        numeric = type(expected) in (float, int) and type(value) in (float, int)
        difference = abs(expected - value) if numeric else None
        results.append(dict(metric=metric, expected=expected, actual=value, evidence=evidence, reference=source,
                            tolerance=f"abs {tol:g} + rel 1e-10", status=status,
                            absolute_deviation=difference,
                            percent_deviation=difference / abs(expected) * 100 if numeric and expected else None))
    return results
