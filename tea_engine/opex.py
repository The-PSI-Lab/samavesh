from dataclasses import dataclass
from math import isfinite
from typing import Optional


@dataclass(frozen=True)
class UtilityLoad:
    name: str
    purchased_kw: Optional[float]
    purchase_rate: Optional[float]
    baseline_kw: Optional[float] = None
    recovered_kw: float = 0.0
    export_kw: float = 0.0
    export_rate: Optional[float] = None
    baseline_export_kw: float = 0.0


@dataclass(frozen=True)
class UtilityResult:
    name: str
    purchased_kwh: Optional[float]
    purchase_rate: Optional[float]
    purchase_cost: Optional[float]
    baseline_kwh: Optional[float]
    avoided_kwh: Optional[float]
    recovered_kwh: float
    export_kwh: float
    export_revenue: Optional[float]
    baseline_export_revenue: Optional[float]
    baseline_purchase_cost: Optional[float]


@dataclass(frozen=True)
class OpexResult:
    project_basis: str
    operating_hours: float
    utilities: list[UtilityResult]
    purchased_utility_cost: Optional[float]
    export_revenue: Optional[float]
    net_utility_expenditure: Optional[float]
    maintenance_cost: float
    operating_expenditure: Optional[float]
    baseline_maintenance_cost: Optional[float]
    baseline_utility_cost: Optional[float]
    baseline_operating_expenditure: Optional[float]
    avoided_utility_cost: Optional[float]
    incremental_operating_cost: Optional[float]
    annual_cash: Optional[float]


def _cost(quantity, rate):
    if quantity == 0:
        return 0.0
    if quantity is None or rate is None:
        return None
    return _finite(quantity * rate)


def _difference(left, right):
    if left is None or right is None:
        return None
    return _finite(left - right)


def _total(values):
    total = 0.0
    for value in values:
        if value is None:
            return None
        total += value
    return _finite(total)


def _finite(value):
    if not isfinite(value):
        raise ValueError("Annual utility or operating cost calculation is out of range.")
    return value


def _annual(load, hours):
    purchased = None if load.purchased_kw is None else _finite(load.purchased_kw * hours)
    baseline = None if load.baseline_kw is None else _finite(load.baseline_kw * hours)
    exported = _finite(load.export_kw * hours)
    return UtilityResult(
        name=load.name,
        purchased_kwh=purchased,
        purchase_rate=load.purchase_rate,
        purchase_cost=_cost(purchased, load.purchase_rate),
        baseline_kwh=baseline,
        avoided_kwh=_difference(baseline, purchased),
        recovered_kwh=_finite(load.recovered_kw * hours),
        export_kwh=exported,
        export_revenue=_cost(exported, load.export_rate),
        baseline_export_revenue=_cost(_finite(load.baseline_export_kw * hours), load.export_rate),
        baseline_purchase_cost=_cost(baseline, load.purchase_rate),
    )


def compute_opex(loads, operating_hours, tci, maintenance_fraction, *,
                 project_basis="greenfield", baseline_maintenance=None):
    """Calculate annual utility and maintenance cash on the selected boundary."""
    utilities = [_annual(load, operating_hours) for load in loads]
    purchases = _total(line.purchase_cost for line in utilities)
    exports = _total(line.export_revenue for line in utilities)
    net_utility = _difference(purchases, exports)
    maintenance = _finite(tci * maintenance_fraction)
    expenditure = _total((net_utility, maintenance))

    baseline_utility = baseline_expenditure = avoided_cost = incremental = None
    cash = _difference(0, expenditure)
    if project_basis == "brownfield":
        baseline_purchases = _total(line.baseline_purchase_cost for line in utilities)
        baseline_exports = _total(line.baseline_export_revenue for line in utilities)
        baseline_utility = _difference(baseline_purchases, baseline_exports)
        baseline_expenditure = _total((baseline_utility, baseline_maintenance))
        avoided_cost = _difference(baseline_purchases, purchases)
        incremental = _difference(expenditure, baseline_expenditure)
        cash = _difference(0, incremental)

    return OpexResult(
        project_basis=project_basis,
        operating_hours=operating_hours,
        utilities=utilities,
        purchased_utility_cost=purchases,
        export_revenue=exports,
        net_utility_expenditure=net_utility,
        maintenance_cost=maintenance,
        operating_expenditure=expenditure,
        baseline_maintenance_cost=baseline_maintenance,
        baseline_utility_cost=baseline_utility,
        baseline_operating_expenditure=baseline_expenditure,
        avoided_utility_cost=avoided_cost,
        incremental_operating_cost=incremental,
        annual_cash=cash,
    )
