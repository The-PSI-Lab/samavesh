"""Equipment-level costing, purchased utilities and source limits."""

import json
import math
from pathlib import Path

from . import units
from .plant import integer, number


EQUIPMENT = {
    "heat_exchanger": ("Heat Exchanger", "analysis.html", "calculate"),
    "distillation_column": ("Distillation Column", "analysis_distillation.html", "calculate_distillation"),
    **{kind: (label, f"analysis_{kind}.html", f"calculate_{kind}") for kind, label in (
        ("pump", "Pump"), ("vessel", "Pressure Vessel"), ("reactor", "Reactor"),
        ("compressor", "Compressor"), ("valve", "Valve"), ("kod", "Knockout Drum"),
        ("dryer", "Dryer"), ("adsorber", "Adsorber"), ("absorber", "Absorber"),
        ("blower", "Blower"), ("fan", "Fan"), ("thickener", "Thickener"),
        ("clarifier", "Clarifier"), ("filter", "Filter"), ("centrifuge", "Centrifuge"),
        ("mill", "Mill"),
    )},
}

MECHANICAL = {"pump", "compressor", "blower", "fan", "mill", "centrifuge", "thickener"}
THERMAL = {"heat_exchanger", "reactor", "dryer", "vessel", "distillation_column"}
ENERGY_TARIFFS = {key: units.UTILITY_COST_TO_PER_KWH[key] for key in ("$/kWh", "$/MWh", "$/GJ")}


def converted(values, field, unit_field, conversions, *, default=None):
    value = number(values, field, default)
    unit = values.get(unit_field)
    if value == 0 and not unit:
        return 0
    if unit not in conversions:
        raise ValueError(f"Select a supported unit for {field.replace('_', ' ')}.")
    return value * conversions[unit]


def pressure_psig(values):
    unit = values.get("pressure_unit")
    if unit not in {"psig", "barg", "psia"}:
        raise ValueError("For Chapter 16 pressure, select psig, barg or psia.")
    pressure = converted(values, "design_pressure", "pressure_unit", units.PRESSURE_TO_PA)
    return (pressure - (101325 if unit == "psia" else 0)) / units.PRESSURE_TO_PA["psig"]


def load_models(path):
    if not path or not Path(path).is_file():
        return {}
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def check_range(value, bounds, label):
    low, high = bounds
    if not low - 1e-8 <= value <= high + 1e-8:
        raise ValueError(f"{label} must be within the Chapter 16 range of {low:g} to {high:g}.")


def curve(coefficients, value):
    term = math.log(value)
    return math.exp(sum(coefficient * term ** order for order, coefficient in enumerate(coefficients)))


def electric_hp(values):
    driver = converted(values, "power", "power_unit", units.POWER_TO_W) / units.POWER_TO_W["hp"]
    if values.get("power_basis") in {"shaft", "hydraulic"}:
        driver /= number(values, "motor_efficiency", minimum=0.01, maximum=100) / 100
    if values.get("power_basis") == "hydraulic":
        driver /= number(values, "equipment_efficiency", minimum=0.01, maximum=100) / 100
    return driver


def chapter_cost(kind, values, project, models):
    category = models.get(kind)
    if not category:
        raise ValueError("A Chapter 16 method is unavailable for this form. Enter a documented manual or vendor cost.")
    key = values.get(category["selector"])
    model = category["models"].get(key)
    if not model:
        raise ValueError("This subtype has no applicable Chapter 16 method in the application. Use a manual or vendor cost.")
    basis = model["basis"]
    factors = {}
    if basis in {"shell_tube", "double_pipe"}:
        driver = converted(values, "area", "area_unit", units.AREA_TO_M2) / units.AREA_TO_M2["ft2"]
        material = "|".join(values.get(field, "") for field in ("shell_material", "tube_material"))
        pressure = pressure_psig(values)
        check_range(pressure, [0, model["pressure_limit"]], "Shell-side pressure (psig)")
        base_pressure = model["base_pressure"]
        factors["pressure"] = 1.0
        if pressure > base_pressure:
            factors["pressure"] = sum(coefficient * (pressure / base_pressure) ** order
                                      for order, coefficient in enumerate(model["pressure_curve"]))
        if basis == "shell_tube":
            length = converted(values, "tube_length", "tube_length_unit", units.LENGTH_TO_M) / 0.3048
            matched = next((factor for ft, factor in model["lengths"] if math.isclose(ft, length, rel_tol=1e-6)), None)
            if matched is None:
                raise ValueError("Supported tube lengths are the listed 8, 12, 16 and 20 ft source cases.")
            factors["tube_length"] = matched
    else:
        material = values.get(model.get("material_field", ""), "")
        if basis == "power":
            if values.get("power_basis") not in {"electrical", "shaft"}:
                raise ValueError("Select the supplied power basis.")
            driver = converted(values, "power", "power_unit", units.POWER_TO_W) / units.POWER_TO_W["hp"]
            required_basis = model.get("power_basis", "electrical")
            if values["power_basis"] != required_basis:
                efficiency = number(values, "motor_efficiency", minimum=0.01, maximum=100) / 100
                driver = driver / efficiency if required_basis == "electrical" else driver * efficiency
            if "ratio_limit" in model:
                follow = number(values, "compression_ratio", minimum=1)
                check_range(follow, [1, model["ratio_limit"]], "Absolute discharge-to-inlet pressure ratio")
        elif basis == "filter_area":
            driver = converted(values, "filter_area", "area_unit", units.AREA_TO_M2) / units.AREA_TO_M2["ft2"]
        elif basis == "settling_diameter":
            if kind == "clarifier" and values.get("clarifier_type") != "Circular":
                raise ValueError("The settling area method applies to circular clarifiers.")
            diameter = converted(values, "tank_dia", "dia_unit", units.LENGTH_TO_M) / 0.3048
            driver = math.pi / 4 * diameter ** 2
        elif basis == "mass_rate":
            driver = number(values, model["driver_field"])
        elif basis == "mill_feed":
            driver = converted(values, "capacity", "capacity_unit",
                               {"kg/h": 1 / 907.18474, "tonne/h": 1000 / 907.18474,
                                "lb/hr": 1 / 2000, "lb/day": 1 / 48000})
        elif basis == "autoclave":
            driver = converted(values, "reactor_volume", "volume_unit", {
                "m3": 1000 / 3.785411784, "L": 1 / 3.785411784,
                "ft3": 7.48051948052, "gal": 1,
            })
            pressure = number(values, "design_pressure_psig")
            check_range(pressure, [0, model["pressure_limit"]], "Autoclave design pressure (psig)")
        elif basis == "actual_airflow":
            driver = converted(values, "flow_rate", "flow_unit", {"ACFM": 1, "m3/h": 1 / 1.69901079552})
            head = number(values, "total_head_in_water")
            factors["head"] = 1.0
            if head > 4:
                factor = next((factor for low, high, factor in model["head_factors"] if low <= head <= high), None)
                if factor is None:
                    raise ValueError("No tabulated fan factor covers the supplied total head.")
                factors["head"] = factor
        elif basis in {"centrifugal_pump", "gear_pump"}:
            flow = converted(values, "flow_rate", "flow_rate_unit",
                             {"gpm": 1, "L/min": 1 / 3.785411784, "L/s": 60 / 3.785411784,
                              "m3/h": 1000 / 60 / 3.785411784})
            driver = flow
            if basis == "centrifugal_pump":
                head = converted(values, "head_pressure", "head_unit", {"ft": 1, "m": 1 / 0.3048})
                check_range(flow, model["flow_range"], "Pump flow (US gpm)")
                check_range(head, model["head_range"], "Pump head (ft of fluid)")
                driver *= math.sqrt(head)
            else:
                pressure = number(values, "pump_discharge_psia")
                check_range(pressure, [0, model["max_discharge_psia"]], "Gear pump discharge (psia)")
            if values.get("driver_type") != "Electric Motor":
                raise ValueError("The fitted pump package requires an electric motor.")
            motor_type = values.get("motor_type")
            if motor_type not in model["motor"]["types"]:
                raise ValueError("Select a supported electric motor enclosure and speed.")
            motor_factor, motor_limit = model["motor"]["types"][motor_type]
            motor_hp = electric_hp(values)
            check_range(motor_hp, [1, min(motor_limit, model.get("maximum_motor_hp", motor_limit))], "Consumed motor power (hp)")
            factors["motor_purchase_2013_usd"] = curve(model["motor"]["log_curve"], motor_hp) * motor_factor
        elif basis == "evaporation":
            driver = converted(values, "evap_rate", "evap_unit", {"kg/h": 2.20462262185, "lb/hr": 1.0})
        elif basis in {"ejector", "liquid_ring"}:
            suction = number(values, "suction_torr", minimum=0.01)
            check_range(suction, model["suction_range"], "Absolute suction pressure (torr)")
            if basis == "ejector":
                driver = number(values, "suction_mass_lb_h") / suction
            else:
                driver = number(values, "suction_acfm")
        elif basis == "vessel_weight":
            driver = number(values, "shell_weight_lb")
            diameter_field, diameter_unit = model.get("diameter_fields", ["vessel_diameter", "diameter_unit"])
            diameter = converted(values, diameter_field, diameter_unit, units.LENGTH_TO_M) / 0.3048
            check_range(diameter, model["diameter_range"], "Vessel inside diameter (ft)")
            if model.get("open_bounds") and not model["diameter_range"][0] < diameter < model["diameter_range"][1]:
                raise ValueError("Vessel diameter falls on an excluded Chapter 16 limit.")
            multiplier, diameter_power, *length_power = model["platform"]
            platform = multiplier * diameter ** diameter_power
            if length_power:
                length_field, length_unit = model.get("length_fields", ["vessel_length", "length_unit"])
                length = converted(values, length_field, length_unit, units.LENGTH_TO_M) / 0.3048
                check_range(length, model["length_range"], "Tangent-to-tangent shell length (ft)")
                if model.get("open_bounds") and not model["length_range"][0] < length < model["length_range"][1]:
                    raise ValueError("Shell length falls on an excluded Chapter 16 limit.")
                platform *= length ** length_power[0]
            factors["platform_cost_2013_usd"] = platform
            if "packing" in model:
                packed_height = converted(values, "packing_height", "pack_h_unit", units.LENGTH_TO_M) / 0.3048
                check_range(packed_height, [0.01, length], "Packed height (ft)")
                packing = model["packing"]
                material_name = values.get("packing_material", "")
                size = values.get("packing_size", "") if packing["sized"] else "structured"
                rate = packing["rates"].get(material_name, {}).get(size)
                if rate is None:
                    raise ValueError("Select a tabulated packing material and size.")
                area = math.pi * diameter ** 2 / 4
                distributors = integer(values, "distributor_count", minimum=1)
                factors["packing_installed_2013_usd"] = area * packed_height * rate
                factors["distributors_installed_2013_usd"] = area * distributors * packing["distributor_rate"]
            if "adsorbent_rate" in model:
                if values.get("bed_config") != "Fixed":
                    raise ValueError("This Chapter 16 scope is for fixed-bed adsorbers.")
                volume = converted(values, "bed_vol", "bed_vol_unit",
                                   {"m3": 35.3146667215, "L": .0353146667215, "gal": .133680555556, "ft3": 1})
                if volume <= 0:
                    raise ValueError("Enter the adsorbent bulk volume.")
                factors["initial_media_2013_usd"] = volume * model["adsorbent_rate"]
            if "trays" in model:
                table = model["trays"]
                check_range(diameter, table["diameter_range"], "Tray diameter (ft)")
                count = integer(values, "num_stages", minimum=1, maximum=1000)
                if key not in table["type"] or values.get("tray_material") not in table["material"]:
                    raise ValueError("Select the actual tray type and a supported tray material.")
                steel_offset, steel_linear = table["material"][values["tray_material"]]
                base, per_foot = table["base"]
                quantity_factor = 1 if count >= 20 else table["count"][0] / table["count"][1] ** count
                factors["tray_cost_2013_usd"] = (count * quantity_factor * table["type"][key]
                                                * (steel_offset + steel_linear * diameter)
                                                * base * math.exp(per_foot * diameter))
        else:
            raise ValueError("The local costing definition uses an unknown driver.")
        if "drivers" in model:
            driver_type = values.get("driver_type")
            if driver_type not in model["drivers"]:
                raise ValueError("Select a drive supported by the Chapter 16 method.")
            factors["drive"] = model["drivers"][driver_type]

    check_range(driver, model["range"], model["driver_label"])
    if model.get("open_bounds") and not model["range"][0] < driver < model["range"][1]:
        raise ValueError("Shell weight falls on an excluded Chapter 16 limit.")
    materials = model.get("materials", {"": 1})
    if material not in materials:
        raise ValueError("The selected material has no verified factor for this subtype. Use a vendor or manual cost.")
    material_factor = materials[material]
    if isinstance(material_factor, list):
        offset, exponent = material_factor
        material_factor = offset + (driver / 100) ** exponent
    factors["material"] = material_factor
    if "power_law" in model:
        scale, exponent = model["power_law"]
        base = scale * driver ** exponent
    else:
        base = curve(model["log_curve"], driver)
    add_extras = {"platform_cost_2013_usd", "motor_purchase_2013_usd", "tray_cost_2013_usd"}
    direct_extras = {"packing_installed_2013_usd", "distributors_installed_2013_usd", "initial_media_2013_usd"}
    corrected = base * math.prod(factor for key, factor in factors.items() if key not in add_extras | direct_extras)
    corrected += sum(factors.get(key, 0) for key in add_extras)
    direct = sum(factors.get(key, 0) for key in direct_extras)
    index = number(project, "cepei", minimum=0.01)
    currency = project["currency"]
    rate = 1 if currency == "USD" else number(project, "usd_exchange_rate", minimum=0.00000001)
    factors["cost_index"] = index / 567
    factors["exchange_rate"] = rate
    factor = number(values, "bare_module_factor", minimum=1)
    escalation = factors["cost_index"] * rate
    purchase = (corrected + direct) * escalation
    metadata = dict(reference=model["reference"], version="Seider et al., fourth edition",
                    scope=model.get("scope", "F.o.b. purchase cost"),
                    driver=driver, driver_label=model["driver_label"], factors=factors,
                    base_purchase_cost=base, reference_index=567, reference_year=2013,
                    reference_currency="USD", target_year=project["cost_year"], target_index=index,
                    adjusted_purchase_cost=purchase, installation_factor=factor,
                    modules_excluded_from_installation_factor=direct * escalation if direct else None)
    return purchase, (corrected * factor + direct) * escalation, metadata


def calculate_equipment(kind, values, project, models):
    label = EQUIPMENT[kind][0]
    tag = values.get("tag_id", "").strip()
    if not tag or len(tag) > 100:
        raise ValueError("Enter an equipment tag of up to 100 characters.")
    quantity = integer(values, "quantity", 1, minimum=1, maximum=100000)
    basis = values.get("cost_basis", "manual")
    if basis == "chapter16":
        purchase, installed, metadata = chapter_cost(kind, values, project, models)
    elif basis in {"manual", "installed"}:
        source = values.get("cost_source", "").strip()
        if not source:
            raise ValueError("Identify the quote, publication or estimate used for the manual cost.")
        purchase = number(values, "purchase_cost") if basis == "manual" or values.get("purchase_cost") else None
        factor = number(values, "bare_module_factor", minimum=1) if basis == "manual" else None
        installed = purchase * factor if basis == "manual" else number(values, "installed_cost")
        metadata = dict(reference=source, version="User-supplied project cost basis",
                        scope="Quoted/published installed cost" if factor is None else "Purchase cost × user-supplied installation factor",
                        installation_factor=factor, adjusted_purchase_cost=purchase,
                        target_year=project["cost_year"], target_index=project.get("cepei"))
    else:
        raise ValueError("Select a costing basis.")

    hours = number(values, "operating_hours", project["operating_hours"], maximum=8784)
    mode = values.get("energy_mode", "purchased")
    if mode not in {"purchased", "avoided", "export", "included"}:
        raise ValueError("Select how to account for utility costs.")
    utility = []
    if kind in MECHANICAL:
        power_field = "rake_power" if kind == "thickener" else "power"
        power = converted(values, power_field, "power_unit", units.POWER_TO_W, default=0) / 1000
        power_basis = values.get("power_basis", "electrical")
        if power_basis not in ({"electrical", "shaft", "hydraulic"} if kind == "pump" else {"electrical", "shaft"}):
            raise ValueError("Select a supported power basis.")
        if power and power_basis in {"shaft", "hydraulic"}:
            power /= number(values, "motor_efficiency", minimum=0.01, maximum=100) / 100
            if power_basis == "hydraulic":
                power /= number(values, "equipment_efficiency", minimum=0.01, maximum=100) / 100
        driven_by_turbine = values.get("driver_type") in {"Steam Turbine", "Gas Turbine"}
        if power and driven_by_turbine and mode != "included":
            raise ValueError("Include turbine fuel or steam under other annual costs and mark power as accounted for elsewhere.")
        utility.append(("Electricity", power, "utility_cost", "utility_cost_unit"))
    elif kind in THERMAL:
        fields = ("reboiler_duty", "condenser_duty") if kind == "distillation_column" else ("heat_duty",)
        for field in fields:
            if kind == "vessel" and not values.get("heat_duty_unit"):
                values = dict(values, heat_duty_unit="kW")
            power = converted(values, field, field + "_unit", units.POWER_TO_W, default=0) / 1000
            utility.append((
                {"reboiler_duty": "Reboiler thermal duty", "condenser_duty": "Condenser thermal duty"}.get(
                    field, values.get("utility_type") or "Thermal duty"
                ),
                power, "cooling_tariff" if field == "condenser_duty" else "utility_cost",
                "cooling_tariff_unit" if field == "condenser_duty" else "utility_cost_unit",
            ))
    elif kind == "valve" and values.get("allocate_valve_loss") == "yes":
        volumetric = {key: units.FLOW_RATE_TO_M3_S[key] for key in ("m3/h", "L/min", "gal/min")}
        flow = converted(values, "flow_rate", "flow_rate_unit", volumetric)
        drop = converted(values, "pressure_drop", "pressure_drop_unit", units.PRESSURE_TO_PA)
        efficiency = number(values, "pump_efficiency", minimum=0.01, maximum=100) / 100
        motor = number(values, "motor_efficiency", minimum=0.01, maximum=100) / 100
        utility.append(("Incremental pump electricity", flow * drop / efficiency / motor / 1000,
                        "utility_cost", "utility_cost_unit"))

    utilities = []
    for utility_name, power, tariff_field, unit_field in utility:
        if not power:
            continue
        default_rate = project.get("electricity_tariff") if utility_name.endswith("lectricity") else None
        tariff = number(values, tariff_field, default_rate) if mode != "included" else 0
        tariff_unit = (values.get(unit_field) or "$/kWh") if values.get(tariff_field) else "$/kWh"
        if tariff_unit not in ENERGY_TARIFFS:
            raise ValueError("Use an energy-denominated utility tariff or enter metered annual expenditure.")
        consumption = power * hours * quantity
        utilities.append(dict(name=utility_name, power_kw=power, annual_kwh=consumption, tariff=tariff,
                              tariff_unit=tariff_unit, annual_value=consumption * tariff * ENERGY_TARIFFS[tariff_unit]))
    energy_amount = sum(row["annual_value"] for row in utilities)
    maintenance_pct = number(values, "maintenance_pct", 0, maximum=100)
    maintenance = installed * quantity * maintenance_pct / 100
    purchased = energy_amount if mode == "purchased" else 0
    purchased += quantity * number(values, "metered_utility_cost", 0)
    other = quantity * number(values, "other_equipment_opex", 0)
    warnings = []
    if basis == "chapter16":
        warnings.append("Installation uses the supplied factor. Verify its scope for the specific material and pressure.")
    if purchase is None:
        warnings.append("Purchase cost is unavailable for this installed-cost record.")
    if kind == "valve" and values.get("allocate_valve_loss") != "yes":
        warnings.append("Valve pressure loss is excluded from utilities. It is normally included in the supplying pump duty.")
    return dict(tag=tag, label=label, quantity=quantity, currency=project["currency"],
                purchase_cost=None if purchase is None else purchase * quantity, installed_cost=installed * quantity,
                utilities=utilities, operating_hours=hours, energy_mode=mode, maintenance_pct=maintenance_pct,
                utility_expenditure=purchased, maintenance=maintenance, other_opex=other,
                total_opex=purchased + maintenance + other,
                avoided_expenditure=energy_amount if mode == "avoided" else 0,
                export_revenue=energy_amount if mode == "export" else 0,
                cost_basis=basis, metadata=metadata, warnings=warnings)
