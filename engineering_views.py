
"""Explicit sizing views alongside the legacy screening forms."""

from flask import Blueprint, abort, current_app, render_template, request

from tea_engine import engineering, units

sizing = Blueprint("sizing", __name__, url_prefix="/sizing")
FLOW = tuple(units.FLOW_RATE_TO_M3_S) + tuple(units.MASS_FLOW_TO_KG_S)


def fields(*specifications):
    for key, label, *options in specifications:
        yield key, label, options[0] if options else "number"


def piping(side):
    tag = side.capitalize()
    return list(fields(
        (side + "_pressure", tag + " boundary pressure (kPa)"),
        (side + "_pressure_basis", tag + " pressure basis", ("absolute", "gauge")),
        (side + "_diameter", tag + " pipe inside diameter (mm)"),
        (side + "_length", tag + " straight length (m)"),
        (side + "_roughness", tag + " absolute roughness (mm)"),
        (side + "_k", tag + " sum of minor-loss K values"),
    ))


PUMP_FIELDS = (
    ("Process requirements", list(fields(
        ("fluid", "Liquid identification", "text"), ("flow", "Flow"), ("flow_unit", "Flow unit", FLOW),
        ("density", "Density (kg/m³)"), ("temperature", "Fluid temperature (optional)"),
        ("temperature_unit", "Temperature unit", ("degC", "degF", "K")),
        ("head_mode", "Total head path", ("direct", "system")), ("head", "Direct total dynamic head (m)"),
        ("pump_efficiency", "Pump efficiency (%)"), ("motor_efficiency", "Motor efficiency (%)"),
    ))),
    ("System head inputs · system mode only", list(fields(
        ("head_endpoints", "Boundary endpoints (vessels have negligible velocities)", ("vessels", "pipe")),
        ("viscosity", "Dynamic viscosity (mPa·s)"), ("elevation", "Discharge minus suction elevation (m)"),
    )) + piping("suction") + piping("discharge")),
    ("NPSH, gauge pressure and motor selection · as applicable", list(fields(
        ("atmosphere", "Local atmospheric pressure (absolute kPa, required for gauge)"),
        ("vessel_pressure", "Suction vessel pressure (kPa)"),
        ("vessel_pressure_basis", "Suction vessel pressure basis", ("absolute", "gauge")),
        ("vessel_level", "Suction liquid level above pump datum (m, signed)"),
        ("vapor_pressure", "Vapour pressure at operating temperature (absolute kPa)"),
        ("npsh_loss", "Vessel-to-pump suction loss override (m)"),
        ("vendor_npsh", "Vendor required NPSH at operating point (m)"),
        ("vendor_source", "Vendor curve and rated operating point", "text"),
        ("npsh_margin", "Required surplus over vendor NPSH (m)"),
        ("motor_factor", "Documented motor sizing factor, at least 1"),
        ("motor_source", "Motor selection factor source", "text"),
        ("comparison", "Supplied electrical power for comparison (kW)"),
    ))),
)


def stream(side):
    tag = side.capitalize()
    return list(fields(
        (side + "_fluid", tag + " fluid", "text"), (side + "_flow", tag + " flow"),
        (side + "_flow_unit", tag + " flow unit", FLOW), (side + "_density", tag + " density (kg/m³)"),
        (side + "_cp", tag + " specific heat (J/kg·K)"),
        (side + "_in", tag + " inlet temperature"), (side + "_out", tag + " outlet temperature"),
    ))


EXCHANGER_FIELDS = (
    ("Streams and thermal basis", stream("hot") + stream("cold") + list(fields(
        ("temperature_unit", "Temperature unit", ("degC", "degF", "K")),
        ("phase", "Phases in service", ("single phase", "phase change")),
        ("closure", "Accepted duty discrepancy (%) · 0 to 10"),
        ("overall_u", "Supplied overall U on outside tube area (W/m²·K)"),
        ("fouling", "Fouling allowance and whether it is included in U", "text"),
    ))),
    ("Arrangement and tube geometry", list(fields(
        ("arrangement", "Flow arrangement", ("counterflow", "multipass")),
        ("correction", "Supplied LMTD correction factor (multipass)"),
        ("correction_source", "Correction factor source and configuration", "text"),
        ("tube_od", "Tube outside diameter (mm)"), ("tube_length", "Effective tube length (m)"),
        ("tube_count", "Supplied installed tube count (optional)"),
        ("comparison", "Supplied outside area for comparison (m²)"),
        ("operating_conditions", "Operating and design pressures with pressure basis", "text"),
        ("materials", "Shell and tube materials", "text"),
        ("utility_basis", "Thermal utility boundary", ("process recovery", "purchased duty")),
    ))),
)
COMMON_FIELDS = ("Operating cost and provenance", list(fields(
    ("hours", "Annual operating hours"), ("currency", "Currency", ("INR", "USD")),
    ("tariff", "Purchased utility tariff per kWh"),
    ("input_source", "Input reference, test basis or vendor document", "text"),
    ("provenance", "Predominant input provenance", engineering.PROVENANCE),
    ("assumptions", "Assumptions and provenance exceptions by input", "text"),
)))
MODELS = {
    "pump": ("Centrifugal pump", engineering.pump, PUMP_FIELDS),
    "heat_exchanger": ("Shell-and-tube heat exchanger", engineering.exchanger, EXCHANGER_FIELDS),
}


@sizing.route("/<model>", methods=("GET", "POST"))
def calculate(model):
    if model not in MODELS:
        abort(404)
    title, method, groups = MODELS[model]
    result = error = None
    if request.method == "POST":
        try:
            result = method(request.form)
        except (ValueError, ArithmeticError) as exc:
            error = str(exc)
    return render_template(
        "equipment_sizing.html", model=model, title=title, groups=(*groups, COMMON_FIELDS),
        values=request.form, result=result, error=error, local_projects=current_app.config.get("LOCAL_PROJECTS"),
    ), 422 if error else 200
