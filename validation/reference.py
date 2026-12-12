"""Independent arithmetic for the published three-scale inputs."""

from decimal import Decimal


def benchmark_npv(case, fixed_capital, product_kg, price):
    d = lambda value: Decimal(str(value))
    investment = d(fixed_capital)
    working = investment * d(5) / d(95)
    schedule = tuple(map(d, (0.15, 0.255, 0.1785, 0.1666, 0.1666, 0.0833)))
    operating = d(case["opex_m"]) * 1_000_000
    sales = d(product_kg) * d(price)
    value = -investment - working
    for year in range(1, 31):
        income = sales * (d(0.75) if year == 1 else 1) - operating
        deduction = investment * schedule[year - 1] if year <= len(schedule) else 0
        tax = max(income - deduction, 0) * d(0.35)
        flow = income - tax + (working if year == 30 else 0)
        value += flow / d(1.15) ** year
    return float(value)
