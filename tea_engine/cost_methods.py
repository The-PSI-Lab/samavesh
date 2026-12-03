
"""Versioned purchase cost methods and explicit, mutually exclusive capital scope."""

from datetime import date
from math import fsum, isfinite

from .engineering import choice, description, number, positive

VERSION = "cost-registry-1"
METHODS = {
    "vendor quotation": True,
    "user supplied": True,
    "historical reference": True,
    "capacity scaled reference": True,
    "equipment correlation": False,
    "external dataset": False,
}
SCOPES = ("purchase only", "delivered", "installed package")
CURRENCIES = ("INR", "USD", "EUR", "GBP", "JPY")
RIGHTS = ("local evaluation", "commercial approved", "restricted")
QUALITY = ("supplier quotation", "historical documented", "user estimate")


def reference(data):
    method = choice(data, "method", ("vendor quotation", "user supplied", "historical reference"))
    try:
        dated = date.fromisoformat(description(data, "source_date"))
    except ValueError:
        raise ValueError("Enter the source date as YYYY-MM-DD.") from None
    quality = choice(data, "quality", QUALITY)
    expected_quality = {"vendor quotation": "supplier quotation", "historical reference": "historical documented",
                        "user supplied": "user estimate"}[method]
    if quality != expected_quality:
        raise ValueError(f"{method} requires the matching evidence classification: {expected_quality}.")
    required = ("manufacturer", "supplier", "model") if method == "vendor quotation" else ()
    extras = ("manufacturer", "supplier", "model", "material", "conditions", "accessories", "delivery",
              "taxes", "notes")
    return dict(
        method=method, equipment=description(data, "equipment"), country=description(data, "country"),
        currency=choice(data, "currency", CURRENCIES), source=description(data, "source"),
        price=positive(data, "price"), source_date=dated.isoformat(), year=dated.year,
        capacity=positive(data, "capacity"), capacity_unit=description(data, "capacity_unit"),
        scope=choice(data, "scope", SCOPES), quality=quality, rights=choice(data, "rights", RIGHTS),
        verification="User declared evidence. Independent review pending.", version=VERSION,
        limitations="Use only for the stated quantity, duty, date and scope. Commercial use depends on recorded rights.",
        **{key: description(data, key, optional=key not in required) for key in extras},
    )


def build_up(record, data):
    method = choice(data, "estimate_method", METHODS)
    if method == "equipment correlation":
        driver = number(data, "target_capacity", optional=True)
        lower = number(data, "range_min", optional=True)
        upper = number(data, "range_max", optional=True)
        if None not in (driver, lower, upper) and (lower > upper or not lower <= driver <= upper):
            raise ValueError("Requested driver is outside the stated correlation range. Method activation remains gated.")
    if not METHODS[method]:
        raise ValueError("This method requires verified source data and approved usage rights before activation.")
    if record["rights"] == "restricted":
        raise ValueError("This record is restricted and unavailable for costing.")
    if method != "capacity scaled reference" and method != record["method"]:
        raise ValueError("Select the method matching the declared cost evidence.")
    if method == "capacity scaled reference" and record["method"] != "historical reference":
        raise ValueError("Capacity scaling requires a documented historical reference.")
    currency = choice(data, "target_currency", CURRENCIES)
    year = number(data, "target_year", minimum=1900, maximum=2200)
    if not year.is_integer():
        raise ValueError("Target currency year must be a whole number.")
    entries = [{"label": record["scope"].capitalize() + " reference price",
                "amount": record["price"], "source": record["source"]}]
    price = record["price"]
    if method == "capacity scaled reference":
        capacity = positive(data, "target_capacity")
        lower, upper = positive(data, "range_min"), positive(data, "range_max")
        if not lower <= min(record["capacity"], capacity) <= max(record["capacity"], capacity) <= upper:
            raise ValueError("Base and target capacity must fall within the documented range.")
        if description(data, "target_capacity_unit") != record["capacity_unit"]:
            raise ValueError("Use the same units and design basis for base and target capacity.")
        exponent = positive(data, "exponent")
        source = description(data, "scaling_source")
        scaled = price * (capacity / record["capacity"])**exponent
        entries.append(dict(label="Capacity scaling", amount=scaled - price,
                            source=f"{source} · exponent {exponent:g} · range {lower:g}–{upper:g} {record['capacity_unit']}"))
        price = scaled
    if year != record["year"]:
        series = description(data, "index_source")
        ratio = positive(data, "target_index") / positive(data, "base_index")
        adjusted = price * ratio
        entries.append(dict(label="Index escalation", amount=adjusted - price, source=f"{series} · ratio {ratio:g}"))
        price = adjusted
    elif any(data.get(key) not in ("", None) for key in ("base_index", "target_index")):
        raise ValueError("Do not apply index adjustments within the same currency year.")
    for entry in entries:
        entry["currency"] = record["currency"]
    if currency != record["currency"]:
        fx = positive(data, "fx")
        entries.append(dict(label="FX conversion", amount=None, source=f"{description(data, 'fx_source')} · rate {fx:g}"))
        price *= fx
    elif data.get("fx") not in ("", None) and positive(data, "fx") != 1:
        raise ValueError("Do not apply non-unit FX within the same currency.")
    normalized = price
    entries.append(dict(label="Normalized equipment scope price", amount=price, source=f"{currency} {int(year)}"))

    # Separate additions are amounts in the target basis, not an invented compound factor.
    adjustment_keys = ("material_premium", "pressure_premium", "freight", "duties", "installation", "bare_module")
    adjustments = {key: number(data, key, optional=True) or 0 for key in adjustment_keys}
    if record["scope"] == "installed package" and any(adjustments.values()):
        raise ValueError("An installed package may not receive overlapping equipment adjustments.")
    if record["scope"] == "delivered" and (adjustments["freight"] or adjustments["duties"]):
        raise ValueError("Freight and duties are covered by the declared delivered scope.")
    if adjustments["bare_module"] and (record["scope"] != "purchase only" or
                                       any(adjustments[key] for key in adjustment_keys[:-1])):
        raise ValueError("Use an approved bare-module total or explicit additions, without overlap.")
    if adjustments["bare_module"] and adjustments["bare_module"] < price:
        raise ValueError("Bare-module total must cover the normalized purchase cost.")
    for key, amount in adjustments.items():
        if amount:
            entries.append(dict(label=key.replace("_", " ").capitalize(), amount=amount,
                                source=description(data, key + "_source")))
    delivered = None
    if record["scope"] == "delivered":
        delivered = price
    elif adjustments["freight"] or adjustments["duties"]:
        delivered = fsum((price, *(adjustments[key] for key in adjustment_keys[:4])))
    equipment = adjustments["bare_module"] or fsum((price, *adjustments.values()))
    boundary = choice(data, "boundary", ("ISBL", "OSBL"))
    indirect = number(data, "indirect", optional=True) or 0
    contingency = number(data, "contingency", maximum=100, optional=True) or 0
    working = number(data, "working", optional=True) or 0
    if record["scope"] == "installed package" and indirect:
        description(data, "indirect_exclusion")
    fixed_base = equipment + indirect
    reserve = fixed_base * contingency / 100
    for label, value in (("indirect", indirect), ("contingency", reserve), ("working", working)):
        if value:
            source = description(data, label + "_source")
            if label == "contingency":
                source += f" · {contingency:g}% of direct plus indirect capital"
            entries.append(dict(label=label.capitalize(), amount=value, source=source))
    total = fsum((fixed_base, reserve, working))
    if not isfinite(total):
        raise ValueError("Capital amount exceeds the supported range.")
    for entry in entries:
        entry.setdefault("currency", currency)
    return dict(method=method, version=VERSION, entries=entries, currency=currency, year=int(year),
                normalized=normalized, delivered=delivered, boundary=boundary, direct=equipment, indirect=indirect,
                contingency=reserve, fixed=fixed_base + reserve, working=working, total=total,
                limitation="Single-scope capital estimate. Site totals require reconciled ISBL and OSBL lines.")
