"""Chart series for the saved plant report, in the project currency."""

from .plant import capital_totals, cashflow_model, net_present_value, settings


def breakdown(components):
    return dict(labels=list(components), values=list(components.values()))


def report_charts(project, equipment, result):
    inputs = settings(project["assumptions"])
    purchase = installation = quoted_installed = purchase_driver = maintenance_driver = 0
    for item in equipment:
        costs = item["outputs"]
        installed = costs["installed_cost"]
        known_purchase = costs["purchase_cost"]
        if known_purchase is None or known_purchase > installed:
            quoted_installed += installed
        else:
            purchase += known_purchase
            installation += installed - known_purchase

        method = costs["metadata"]
        if method.get("installation_factor") is not None and installed:
            excluded = (method.get("modules_excluded_from_installation_factor") or 0) * costs["quantity"]
            affected_installation = installed - excluded
            purchase_driver += affected_installation
            maintenance_driver += costs["maintenance"] * affected_installation / installed

    capex = breakdown({
        "Purchase cost": purchase,
        "Installation": installation,
        "Other installed equipment": quoted_installed,
        "Contingency": result["contingency"],
        "Working capital": result["working"],
        "Additional plant capital": result["additional_capital"],
    })
    opex = breakdown({
        "Maintenance": result["maintenance"], "Purchased utilities": result["utility"],
        "Raw materials": result["raw_materials"], "Labour": result["labor"],
        "Other equipment costs": result["equipment_other"], "Other plant costs": result["other_opex"],
    })

    def scenario_npv(totals):
        return net_present_value(cashflow_model(totals, inputs)(result["revenue"]))

    changes = list(range(-50, 51, 10))
    utility_values = []
    purchase_values = []
    for change in changes:
        fraction = change / 100
        utility_values.append(scenario_npv(dict(result, opex=result["opex"] + result["utility"] * fraction)))
        capital = capital_totals(result["installed"] + purchase_driver * fraction, inputs)
        purchase_values.append(scenario_npv(result | capital | {"opex": result["opex"] + maintenance_driver * fraction}))

    rows = result["rows"]
    discount = inputs["discount_rate"]
    rates = sorted(set(range(max(30, min(100, int(discount) + 10)) + 1)) | {discount})
    return dict(
        currency=project["specs"]["currency"], capex_breakdown=capex, opex_breakdown=opex,
        cashflow=dict(years=[row["year"] for row in rows], net=[row["cash"] for row in rows],
                      cumulative=[row["cumulative"] for row in rows]),
        npv_sensitivity=dict(pct_changes=changes, utility=utility_values, purchase=purchase_values),
        discount_sensitivity=dict(rates=rates, npv=[
            sum(row["cash"] / (1 + rate / 100) ** row["year"] for row in rows) for rate in rates
        ]),
        irr=result["irr"],
    )
