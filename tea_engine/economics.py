"""
economics.py
============
Time-value-of-money measures, computed from the net cash flow list.

    NPV  : Cash at year 0 is undiscounted.
    IRR  : numpy_financial.irr(cash_flows), when the cash flows have one sign
           change and the solver finds a finite result.
    Simple Payback   : TCI / annual operating cash, limited to project life.
    Discounted Payback : first year the discounted cumulative cash flow turns
           non-negative, linearly interpolated within the year. None if it
           never recovers inside the plant life.

Bad economics (net benefit <= 0) do not raise. They return None so the web
layer can print "N/A" instead of crashing or showing a misleading number.
"""

from dataclasses import dataclass
from math import isfinite
from typing import List, Optional

import numpy_financial as npf
from numpy.linalg import LinAlgError


@dataclass
class EconomicsResult:
    discount_rate: float
    npv: float
    irr: Optional[float]
    simple_payback_years: Optional[float]
    discounted_payback_years: Optional[float]


def npv_at_rate(rate, cash_flows: List[float]) -> float:
    """NPV for an arbitrary rate. Used for the sensitivity sweeps too."""
    if not isfinite(rate) or rate <= -1 or not cash_flows:
        raise ValueError("NPV needs cash flows and a finite discount rate above −100%.")
    discount_factor = 1 / (1 + rate)
    # Use inverse powers so large positive rates do not overflow the divisor.
    try:
        value = sum(cf * discount_factor ** year for year, cf in enumerate(cash_flows))
    except OverflowError:
        raise ValueError("Discounted cash flow is out of range.") from None
    if not isfinite(value):
        raise ValueError("Discounted cash flow is out of range.")
    return value


def _safe_irr(cash_flows: List[float]) -> Optional[float]:
    signs = [flow > 0 for flow in cash_flows if flow]
    if sum(a != b for a, b in zip(signs, signs[1:])) != 1:
        return None
    try:
        value = npf.irr(cash_flows)
    except (ValueError, ArithmeticError, LinAlgError):
        return None
    if value is None or not isfinite(value) or value <= -1:
        return None
    return float(value)


def _simple_payback(tci, net_annual_benefit, operating_years) -> Optional[float]:
    if tci <= 0 or net_annual_benefit <= 0:
        return None
    years = tci / net_annual_benefit
    return years if years <= operating_years else None


def cashflow_payback(cash_flows: List[float], rate) -> Optional[float]:
    """Year at which discounted cumulative cash flow first reaches zero."""
    if next((flow for flow in cash_flows if flow), 0) >= 0:
        return None
    cumulative = 0.0
    discount_factor = 1 / (1 + rate)
    previous_cumulative = 0.0
    for year, cf in enumerate(cash_flows):
        discounted = cf * discount_factor ** year
        previous_cumulative = cumulative
        cumulative += discounted
        if year > 0 and previous_cumulative < 0 <= cumulative:
            # interpolate inside this year using the discounted flow
            year_flow = discounted
            if year_flow == 0:
                return float(year)
            fraction = -previous_cumulative / year_flow
            return (year - 1) + fraction
    return None  # never pays back within the analysed horizon


def compute_economics(cash_flows: List[float],
                      tci,
                      net_annual_benefit,
                      discount_rate) -> EconomicsResult:
    discount_rate = float(discount_rate)
    tci = float(tci)
    net_annual_benefit = float(net_annual_benefit)

    return EconomicsResult(
        discount_rate=discount_rate,
        npv=npv_at_rate(discount_rate, cash_flows),
        irr=_safe_irr(cash_flows),
        simple_payback_years=_simple_payback(tci, net_annual_benefit, len(cash_flows) - 1),
        discounted_payback_years=cashflow_payback(cash_flows, discount_rate),
    )
