
"""Preliminary steady single-phase sizing. Inputs are normalized explicitly."""

from math import ceil, isfinite, log10, pi

from . import units
from .sizing import counterflow_area

G = 9.80665
PROVENANCE = ("User supplied", "Manufacturer specification", "Calculated", "Estimated", "Assumed", "Default")
APPLICABILITY = {
    "pump": "Steady incompressible Newtonian liquid in full circular pipes. Transition at Re 2,000–4,000 is withheld. No vendor selection or cavitation guarantee.",
    "heat_exchanger": "Steady single-phase sensible streams with constant supplied properties and overall U. No shell-side rating, vibration study or mechanical design.",
}
REFERENCES = {
    "pump": "Seider 4e §14.1 and DOE-HDBK-1012/3-92, Fluid Flow. EPA EPANET 2.2 §12.3 for Darcy friction.",
    "heat_exchanger": "Seider 4e §§12.1–12.3 and DOE-HDBK-1018/1-93 ME-02 Eqs. 2-1 and 2-2.",
}


def number(data, key, *, minimum=0, maximum=None, optional=False):
    raw = data.get(key)
    if optional and raw in ("", None):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{key}: enter a number.") from None
    if not isfinite(value) or (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise ValueError(f"{key}: enter a finite value in the supported range.")
    return value


def positive(data, key, *, maximum=None):
    given = number(data, key, maximum=maximum)
    if not given:
        raise ValueError(f"{key}: enter a positive value.")
    return given


def choice(data, key, options):
    value = data.get(key)
    if value not in options:
        raise ValueError(f"{key}: select a supported option.")
    return value


def description(data, key, optional=False):
    value = str(data.get(key) or "").strip()
    if (not optional and not value) or len(value) > 1000:
        raise ValueError(f"{key}: enter a description of up to 1,000 characters.")
    return value


def flow(data, prefix, density):
    unit = choice(data, prefix + "_unit", units.FLOW_RATE_TO_M3_S.keys() | units.MASS_FLOW_TO_KG_S.keys())
    return units.flow_rate_to_m3_s(positive(data, prefix), unit, density)


def absolute_pressure(data, key, atmosphere=None, optional=False):
    raw = number(data, key, minimum=None, optional=optional)
    if raw is None:
        return None
    mode = choice(data, key + "_basis", ("absolute", "gauge"))
    if mode == "gauge" and atmosphere is None:
        raise ValueError("Enter a local atmospheric pressure for gauge values.")
    pressure = raw * 1000 + (atmosphere if mode == "gauge" else 0)
    if pressure <= 0:
        raise ValueError(f"{key}: absolute pressure must be positive.")
    return pressure


def pipe(data, prefix, volume, density, viscosity):
    diameter = positive(data, prefix + "_diameter") / 1000
    length = number(data, prefix + "_length")
    roughness = number(data, prefix + "_roughness") / 1000
    fittings = number(data, prefix + "_k")
    if roughness / diameter > .05:
        raise ValueError(f"{prefix}: relative roughness above 0.05 is outside this screen.")
    velocity = volume / (pi * diameter**2 / 4)
    reynolds = density * velocity * diameter / viscosity
    if reynolds < 2000:
        factor = 64 / reynolds
        regime = "laminar"
    elif reynolds > 4000:
        factor = .25 / log10(roughness / (3.7 * diameter) + 5.74 / reynolds**.9)**2
        regime = "turbulent"
    else:
        raise ValueError(f"{prefix}: transitional flow at Re={reynolds:.0f} is outside this screen.")
    dynamic = velocity**2 / (2 * G)
    return velocity, reynolds, factor, factor * length / diameter * dynamic, fittings * dynamic, regime


def pump(data):
    mode = choice(data, "head_mode", ("direct", "system"))
    density = positive(data, "density")
    volume = flow(data, "flow", density)
    fluid = description(data, "fluid")
    temperature, = temperatures(data, ("temperature",), optional=True)
    warnings = []
    details = {"Fluid": fluid, "Density (kg/m³)": density}
    if temperature is not None:
        details["Temperature (K)"] = temperature
    atmosphere = number(data, "atmosphere", optional=True)
    atmosphere = atmosphere * 1000 if atmosphere is not None else None
    if atmosphere == 0:
        raise ValueError("Atmospheric pressure must be positive.")
    suction_loss = None
    if mode == "direct":
        head = positive(data, "head")
        details["Supplied total head (m)"] = head
    else:
        viscosity = positive(data, "viscosity") / 1000
        details["Dynamic viscosity (Pa·s)"] = viscosity
        losses = {}
        for prefix in ("suction", "discharge"):
            result = pipe(data, prefix, volume, density, viscosity)
            labels = ("velocity (m/s)", "Reynolds number", "Darcy factor", "pipe loss (m)", "minor loss (m)", "regime")
            details.update({f"{prefix.capitalize()} {label}": value for label, value in zip(labels, result)})
            losses[prefix] = result
        suction_loss = sum(losses["suction"][3:5])
        elevation = number(data, "elevation", minimum=None)
        pressure = (absolute_pressure(data, "discharge_pressure", atmosphere) -
                    absolute_pressure(data, "suction_pressure", atmosphere)) / (density * G)
        velocity_head = 0
        endpoints = choice(data, "head_endpoints", ("vessels", "pipe"))
        if endpoints == "pipe":
            velocity_head = (losses["discharge"][0]**2 - losses["suction"][0]**2) / (2 * G)
        head = elevation + pressure + velocity_head + suction_loss + sum(losses["discharge"][3:5])
        if head <= 0:
            raise ValueError("Calculated total head must be positive for pump selection.")
        details.update({"Static head (m)": elevation, "Pressure head (m)": pressure,
                        "Velocity head difference (m)": velocity_head})
    hydraulic = density * G * volume * head / 1000
    shaft = hydraulic / (positive(data, "pump_efficiency", maximum=100) / 100)
    electrical = shaft / (positive(data, "motor_efficiency", maximum=100) / 100)
    vapor = number(data, "vapor_pressure", optional=True)
    npsha = None
    npsh_inputs = ("vessel_pressure", "vessel_level", "npsh_loss")
    if vapor is not None or any(data.get(key) not in (None, "") for key in npsh_inputs):
        if vapor is None or vapor <= 0:
            raise ValueError("Enter positive vapour pressure in absolute kPa at the pumping temperature.")
        pressure = absolute_pressure(data, "vessel_pressure", atmosphere)
        level = number(data, "vessel_level", minimum=None)
        entered_loss = number(data, "npsh_loss", optional=True)
        loss = entered_loss if entered_loss is not None else (suction_loss if mode == "system" and endpoints == "vessels" else None)
        if loss is None:
            raise ValueError("Enter suction loss between vessel and pump for available NPSH.")
        npsha = (pressure - vapor * 1000) / (density * G) + level - loss
        details["NPSH suction loss (m)"] = loss
        if npsha <= 0:
            warnings.append("Nonpositive available NPSH. Review the suction basis before selection.")
    vendor = number(data, "vendor_npsh", optional=True)
    margin = number(data, "npsh_margin", optional=True)
    surplus = None
    if vendor is not None:
        details["Required NPSH reference"] = description(data, "vendor_source")
        details["Vendor required NPSH (m)"] = vendor
    if margin is not None:
        details["Required surplus (m)"] = margin
    if npsha is None or vendor is None or margin is None:
        warnings.append("NPSH margin assessment requires available NPSH, vendor required NPSH and a specified margin.")
    else:
        surplus = npsha - vendor
        warnings.append("Entered NPSH margin criterion met. Confirm the vendor curve and service conditions."
                        if npsha > 0 and surplus >= margin else "Entered NPSH margin criterion not met.")
    rating_factor = number(data, "motor_factor", minimum=1, optional=True)
    if rating_factor is not None:
        details["Motor selection reference"] = description(data, "motor_source")
        details["Motor selection factor"] = rating_factor
    return report(data, "pump", electrical, {
        "Pump capacity (m³/h)": volume * 3600, "Total dynamic head (m)": head, "Hydraulic power (kW)": hydraulic,
        "Shaft power (kW)": shaft, "Electrical input (kW)": electrical,
        "Minimum motor shaft rating (kW)": shaft * rating_factor if rating_factor is not None else None,
        "Available NPSH (m)": npsha, "Surplus over vendor NPSH (m)": surplus,
        "Pump cost size driver (gpm × √ft)": volume * 60 / .003785411784 * (head / .3048)**.5,
    }, details, warnings, electrical, "Supplied electrical input (kW)")


def temperatures(data, keys, optional=False):
    system = choice(data, "temperature_unit", ("degC", "degF", "K"))
    values = [number(data, key, minimum=None, optional=optional) for key in keys]
    kelvin = [units.to_kelvin(value, system) if value is not None else None for value in values]
    if any(value is not None and (value <= 0 or not isfinite(value)) for value in kelvin):
        raise ValueError("Temperatures must be finite and above absolute zero.")
    return kelvin


def exchanger(data):
    choice(data, "phase", ("single phase",))
    hot_in, hot_out, cold_in, cold_out = temperatures(data, ("hot_in", "hot_out", "cold_in", "cold_out"))
    if hot_in <= hot_out or cold_out <= cold_in:
        raise ValueError("Hot fluid must cool and cold fluid must warm.")
    hot_density, cold_density = (positive(data, side + "_density") for side in ("hot", "cold"))
    hot_mass = flow(data, "hot_flow", hot_density) * hot_density
    cold_mass = flow(data, "cold_flow", cold_density) * cold_density
    hot = hot_mass * positive(data, "hot_cp") * (hot_in - hot_out) / 1000
    cold = cold_mass * positive(data, "cold_cp") * (cold_out - cold_in) / 1000
    mismatch = abs(hot - cold) / max(hot, cold) * 100
    allowed = number(data, "closure", maximum=10)
    if mismatch > allowed:
        raise ValueError(f"Heat balance discrepancy {mismatch:.3f}% exceeds entered {allowed:g}%. Reconcile stream data.")
    arrangement = choice(data, "arrangement", ("counterflow", "multipass"))
    correction = number(data, "correction", maximum=1, optional=True)
    if arrangement == "multipass":
        if correction is None or correction <= 0:
            raise ValueError("Multipass requires a positive documented LMTD correction factor ≤ 1.")
        description(data, "correction_source")
    elif correction not in (None, 1):
        raise ValueError("True counterflow uses a correction factor of 1.")
    factor = 1 if correction is None else correction
    u = positive(data, "overall_u")
    lmtd, area = counterflow_area(max(hot, cold), u * factor, hot_in - 273.15, hot_out - 273.15,
                                  cold_in - 273.15, cold_out - 273.15)
    per_tube = pi * positive(data, "tube_od") / 1000 * positive(data, "tube_length")
    count = ceil(area / per_tube)
    supplied = number(data, "tube_count", maximum=1e9, optional=True)
    if supplied is not None and (not supplied or not supplied.is_integer()):
        raise ValueError("Installed tube count must be a positive whole number.")
    installed = per_tube * (supplied if supplied is not None else count)
    margin = 100 * (installed - area) / area
    warnings = []
    if mismatch > 1e-10:
        warnings.append("The larger accepted stream duty sets the sizing basis. Duties are displayed separately.")
    if margin < 0:
        warnings.append("Supplied geometric area is below the calculated requirement.")
    if supplied is None:
        warnings.append("Geometric area uses the estimated tube count. Verify tube layout and any spare area.")
    utility_basis = choice(data, "utility_basis", ("process recovery", "purchased duty"))
    demand = max(hot, cold) if utility_basis == "purchased duty" else 0
    return report(data, "heat_exchanger", demand, {
        "Hot-side duty (kW)": hot, "Cold-side duty (kW)": cold, "Duty discrepancy (%)": mismatch,
        "Sizing duty (kW)": max(hot, cold), "LMTD (K)": lmtd, "LMTD correction factor": factor,
        "Required outside area (m²)": area, "Preliminary tube count": count, "Geometric outside area (m²)": installed,
        "Area margin (%)": margin, "Purchased thermal load (kW)": demand,
    }, {"Hot fluid": description(data, "hot_fluid"), "Cold fluid": description(data, "cold_fluid"),
        "Hot mass flow (kg/s)": hot_mass, "Cold mass flow (kg/s)": cold_mass,
        "Hot-in/cold-out approach (K)": hot_in - cold_out, "Hot-out/cold-in approach (K)": hot_out - cold_in,
        "Supplied overall U (W/m²·K)": u, "Outside area per tube (m²)": per_tube,
        "Fouling basis": description(data, "fouling"),
        "Material specification": description(data, "materials", optional=True),
        "Pressure specification": description(data, "operating_conditions", optional=True)}, warnings, area, "Supplied outside area (m²)")


def report(data, model, demand, outputs, details, warnings, compared, label):
    hours = number(data, "hours", maximum=8784)
    currency = choice(data, "currency", ("INR", "USD"))
    tariff = number(data, "tariff", optional=True)
    if tariff is None and demand * hours:
        warnings.append("Annual utility expenditure is unavailable until a tariff is supplied.")
    annual = demand * hours
    outputs["Annual purchased utility (kWh)"] = annual
    outputs["Annual utility expenditure"] = annual * tariff if tariff is not None else (0 if annual == 0 else None)
    supplied = number(data, "comparison", optional=True)
    if supplied is not None:
        outputs[label] = supplied
        outputs["Calculated less supplied"] = compared - supplied
    for value in (*outputs.values(), *details.values()):
        if isinstance(value, float) and not isfinite(value):
            raise ValueError("Result exceeded the supported numerical range.")
    return dict(model=model + "-sizing-1", currency=currency, outputs=outputs, details=details, warnings=warnings,
                source=description(data, "input_source"), provenance=choice(data, "provenance", PROVENANCE),
                assumptions=description(data, "assumptions", optional=True), applicability=APPLICABILITY[model],
                reference=REFERENCES[model])
