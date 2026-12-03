from dataclasses import replace
from math import isfinite
from os import environ

from flask import Flask, redirect, render_template, request, session, url_for
from tea_engine import (
    units,
    UtilityLoad,
    compute_capex,
    compute_opex,
    build_cashflow,
    net_cash_flows,
    compute_economics,
    npv_at_rate,
)
from tea_engine.valve import ValvePower, valve_power
from tea_engine.sizing import counterflow_area
from plant_projects import init_projects
from engineering_views import sizing

app = Flask(__name__)
app.config["LOCAL_PROJECTS"] = environ.get("SAMAVESH_LOCAL_PROJECTS") == "1"
init_projects(app)
app.register_blueprint(sizing)
app.secret_key = "samavesh-psi-lab-2026"

TEAM = [
    "Srikar Nemani",
    "Aaditya Chhiroulha",
    "V. S. Mohammad Aakhib",
    "Sangram Chakraborty",
    "Trishita Chandra",
]

CURRENCY_SYMBOLS = {
    "USD": "$", "EUR": "\u20ac", "GBP": "\u00a3",
    "INR": "\u20b9", "JPY": "\u00a5",
}


class CalculationInputError(ValueError):
    pass


@app.errorhandler(CalculationInputError)
def engineering_input_error(error):
    return {"error": str(error)}, 422


def _num(name, default=None, *, minimum=0, maximum=None):
    raw = request.form.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise CalculationInputError(f"{name}: enter a number.") from None
    if not isfinite(value) or value < minimum or (maximum is not None and value > maximum):
        limit = f" through {maximum}" if maximum is not None else " or greater"
        raise CalculationInputError(f"{name}: enter a finite value from {minimum}{limit}.")
    return value


def _int(name, default=0, *, minimum=0, maximum=None):
    value = _num(name, default, minimum=minimum, maximum=maximum)
    if int(value) != value:
        raise CalculationInputError(f"{name}: enter a whole number.")
    return int(value)


def _pct(name, default=None, *, maximum=None):
    value = _num(name, default, maximum=maximum)
    return None if value is None else value / 100


def _choice(name, default, choices):
    value = request.form.get(name, "").strip() or default
    if value not in choices:
        raise CalculationInputError(f"{name}: select a supported value.")
    return value


def _convert(name, unit_name, default_unit, convert, *, default=None, minimum=0):
    value = _num(name, default, minimum=minimum)
    unit = request.form.get(unit_name, "").strip() or default_unit
    try:
        converted = convert(0 if value is None else value, unit)
    except (KeyError, ValueError):
        raise CalculationInputError(f"{unit_name}: select a supported unit.") from None
    if not isfinite(converted):
        raise CalculationInputError(f"{name}: the converted value is out of range.")
    return None if value is None else converted


def _temperature(name):
    value = _convert(name, "temp_unit", "degC", units.to_kelvin, minimum=float("-inf"))
    if value is not None and value < 0:
        raise CalculationInputError(f"{name}: temperature cannot be below absolute zero.")
    return value


def _pressure(name):
    unit = request.form.get("pressure_unit", "").strip() or "bar"
    minimum = float("-inf") if unit in ("barg", "psig") else 0
    label = f"Submitted {name.replace('_', ' ')} (Pa, from {unit})"
    return label, _convert(name, "pressure_unit", "bar", units.to_pascal, minimum=minimum)


def _load_kw(name, unit_name=None):
    watts = _convert(name, unit_name or name + "_unit", "kW", units.to_watts)
    return None if watts is None else units.watts_to_kw(watts)


def _efficiency(name):
    value = _pct(name, maximum=100)
    if value == 0:
        raise CalculationInputError(f"{name}: efficiency must be greater than 0%.")
    return value


def _utility(name, purchased_kw, prefix="utility"):
    rate = _convert(prefix + "_cost", prefix + "_cost_unit", "$/kWh",
                    units.utility_cost_to_per_kwh)
    baseline_kw = _num(prefix + "_baseline_kw")
    baseline_export_kw = _num(prefix + "_baseline_export_kw")
    if _project_basis() == "greenfield" and (baseline_kw is not None or baseline_export_kw is not None):
        raise CalculationInputError("Select brownfield to supply baseline energy.")
    return UtilityLoad(
        name=name, purchased_kw=purchased_kw, purchase_rate=rate, baseline_kw=baseline_kw,
        recovered_kw=_num(prefix + "_recovered_kw", 0),
        export_kw=_num(prefix + "_export_kw", 0),
        export_rate=_num(prefix + "_export_rate"),
        baseline_export_kw=baseline_export_kw or 0,
    )


def _project_basis():
    return _choice("project_basis", "greenfield", ("greenfield", "brownfield"))


def _electrical_supply(kw):
    basis = _choice("power_basis", "electrical", ("electrical", "shaft"))
    efficiency = _efficiency("drive_efficiency")
    if basis == "electrical":
        if efficiency is not None:
            raise CalculationInputError("Motor efficiency applies only to a shaft power input.")
        return kw
    if kw == 0:
        return 0.0
    if kw is None or efficiency is None:
        return None
    return kw / efficiency


@app.route("/")
def landing():
    return render_template("index.html", team=TEAM)


@app.route("/team")
def team():
    return render_template("team.html", team=TEAM)


@app.route("/plant-specs", methods=["GET", "POST"])
def plant_specs():
    if request.method == "POST":
        session["project_id"] = request.form.get("project_id", "")
        session["user_name"] = request.form.get("user_name", "")
        session["project_desc"] = request.form.get("project_desc", "")
        session["plant_capacity"] = request.form.get("plant_capacity", "")
        session["cepei"] = request.form.get("cepei", "")
        from flask import redirect, url_for
        return redirect(url_for("material_balance"))
    return render_template("plant_specs.html", saved=False)


@app.route("/material-balance", methods=["GET", "POST"])
def material_balance():
    if request.method == "POST":
        feed_names = request.form.getlist("feed_name[]")
        feed_costs = request.form.getlist("feed_cost[]")
        prod_names = request.form.getlist("prod_name[]")
        prod_costs = request.form.getlist("prod_cost[]")
        session["feedstocks"] = list(zip(feed_names, feed_costs))
        session["products"] = list(zip(prod_names, prod_costs))
        from flask import redirect, url_for
        return redirect(url_for("equipment"))
    return render_template("material_balance.html",
                           feedstocks=[], products=[])


@app.route("/equipment")
def equipment():
    return render_template("equipment.html",
                           project_id=session.get("project_id", ""))


@app.route("/analysis/<eq_type>")
def analysis(eq_type):
    template_map = {
        "distillation_column": "analysis_distillation.html",
        "pump": "analysis_pump.html",
        "vessel": "analysis_vessel.html",
        "reactor": "analysis_reactor.html",
        "compressor": "analysis_compressor.html",
        "valve": "analysis_valve.html",
        "kod": "analysis_kod.html",
        "dryer": "analysis_dryer.html",
        "adsorber": "analysis_adsorber.html",
        "absorber": "analysis_absorber.html",
        "blower": "analysis_blower.html",
        "fan": "analysis_fan.html",
        "thickener": "analysis_thickener.html",
        "clarifier": "analysis_clarifier.html",
        "filter": "analysis_filter.html",
        "centrifuge": "analysis_centrifuge.html",
        "mill": "analysis_mill.html",
    }
    tmpl = template_map.get(eq_type, "analysis.html")
    return render_template(tmpl, eq_type=eq_type)


@app.route("/calculate-purchase", methods=["POST"])
def calculate_purchase():
    bm = _num("bare_module_factor", 3.291, minimum=1)
    pc = _num("purchase_cost_manual", 50000)
    result = pc * bm
    if not isfinite(result):
        raise CalculationInputError("The bare-module cost is out of range.")
    return {"purchase_cost": pc, "bare_module_cost": result,
            "message": f"Purchase: ${pc:,.0f} × {bm:.3f} = ${result:,.0f}"}


def _run_tea(equipment, purchase_default, factor_default, loads, *, material_field,
             material_default="Carbon Steel", secondary_material="N/A", design=None):
    purchase_cost = _num("purchase_cost", purchase_default)
    factor = _num("bare_module_factor", factor_default, minimum=1)
    contingency = _pct("contingency_pct", 18)
    working_capital = _pct("working_capital_pct", 15)
    maintenance = _pct("maintenance_pct", 5)
    plant_life = _int("plant_life", 15, minimum=1, maximum=100)
    rate = _pct("discount_rate", 10)
    hours = _num("operating_hours", 8000, maximum=8784)
    currency = _choice("currency", "USD", CURRENCY_SYMBOLS)
    symbol = CURRENCY_SYMBOLS[currency]
    basis = _project_basis()
    baseline_maintenance = _num("baseline_maintenance")
    if basis == "greenfield" and baseline_maintenance is not None:
        raise CalculationInputError("Select brownfield to supply baseline maintenance.")

    def capital(price):
        result = compute_capex(price, factor, contingency, working_capital)
        if not isfinite(result.tci):
            raise CalculationInputError("Capital cost is out of range.")
        return result

    def operating(utility_loads, tci):
        return compute_opex(utility_loads, hours, tci, maintenance,
                            project_basis=basis, baseline_maintenance=baseline_maintenance)

    capex = capital(purchase_cost)
    try:
        opex = operating(loads, capex.tci)
    except ValueError as error:
        raise CalculationInputError(str(error)) from error
    rows = []
    econ = None
    sensitivity = None
    if opex.annual_cash is not None:
        try:
            rows = build_cashflow(capex.tci, opex.annual_cash, plant_life)
            flows = net_cash_flows(rows)
            econ = compute_economics(flows, capex.tci, opex.annual_cash, rate)
            sensitivity = _build_sensitivity(capex, flows, loads, capital, operating,
                                             purchase_cost, plant_life, rate)
            if any(not isfinite(row.cumulative) for row in rows):
                raise ValueError("Cumulative cash flow is out of range.")
        except ValueError as error:
            raise CalculationInputError(str(error)) from error

    opex_labels = ["Purchased utility", "Export revenue", "Maintenance"]
    opex_values = [
        None if opex.purchased_utility_cost is None else -opex.purchased_utility_cost,
        opex.export_revenue, -opex.maintenance_cost,
    ]
    if basis == "brownfield":
        opex_labels.append("Baseline operating cost")
        opex_values.append(opex.baseline_operating_expenditure)

    chart_data = {
        "currency": symbol,
        "capex_breakdown": {
            "labels": ["Purchase cost", "Installation", "Contingency", "Working capital"],
            "values": [capex.purchase_cost, capex.bare_module_cost - capex.purchase_cost,
                       capex.contingency_cost, capex.working_capital],
        },
        "opex_breakdown": {"labels": opex_labels, "values": opex_values},
        "cashflow": {
            "years": [row.year for row in rows],
            "net": [row.net_cash_flow for row in rows],
            "cumulative": [row.cumulative for row in rows],
        },
        "npv_sensitivity": None if sensitivity is None else sensitivity["npv"],
        "discount_sensitivity": None if sensitivity is None else sensitivity["discount"],
        "irr": None if econ is None else econ.irr,
    }
    return render_template(
        "results.html", symbol=symbol, currency=currency, team=TEAM,
        project_id=session.get("project_id", ""), tag_id=request.form.get("tag_id", "N/A"),
        hx_type=equipment, shell_material=request.form.get(material_field) or material_default,
        tube_material=secondary_material, design=design or {},
        capex=capex, opex=opex, econ=econ, rows=rows, discount_rate=rate,
        illustrative_purchase_cost=not request.form.get("purchase_cost", "").strip(),
        plant_life=plant_life, chart_data=chart_data,
    )


@app.route("/calculate", methods=["POST"])
def calculate():
    duty = _load_kw("heat_duty")
    design = {
        "Purchased thermal duty (kW)": duty,
        "Heat transfer area (m²)": _convert("area", "area_unit", "m2", units.to_m2),
        "Shell inner diameter (m)": _convert("shell_id", "shell_id_unit", "m", units.to_metres),
        "Tube length (m)": _convert("tube_length", "tube_length_unit", "m", units.to_metres),
        "Tube outside diameter (m)": _convert("tube_od", "tube_od_unit", "mm", units.to_metres),
        "Number of tubes": _int("num_tubes"),
        "Design temperature (K)": _temperature("design_temp"),
    }
    pressure_label, design_pressure = _pressure("design_pressure")
    design[pressure_label] = design_pressure
    sizing_fields = ("sizing_duty_kw", "overall_u", "hot_in", "hot_out", "cold_in", "cold_out")
    if any(request.form.get(field, "").strip() for field in sizing_fields):
        inputs = [_num(field, minimum=-273.15 if field in sizing_fields[2:] else 0)
                  for field in sizing_fields]
        if any(value is None for value in inputs):
            raise CalculationInputError("Complete all counterflow area screening inputs.")
        try:
            lmtd, area = counterflow_area(*inputs)
        except ValueError as error:
            raise CalculationInputError(str(error)) from error
        design.update({"Counterflow LMTD (K)": lmtd, "Screening heat-transfer area (m²)": area})
    return _run_tea(request.form.get("hx_type") or "Shell and Tube", 50000, 3.291,
                    [_utility("Purchased heat (or cooling, as entered)", duty)],
                    material_field="shell_material",
                    secondary_material=request.form.get("tube_material") or "Carbon Steel",
                    design=design)


@app.route("/calculate-distillation", methods=["POST"])
def calculate_distillation():
    loads = [
        _utility("Reboiler heating", _load_kw("reboiler_duty")),
        _utility("Condenser cooling", _load_kw("condenser_duty"), "cooling"),
    ]
    design = {
        "Column diameter (m)": _convert("column_diameter", "column_diameter_unit", "m", units.to_metres),
        "Column height (m)": _convert("column_height", "column_height_unit", "m", units.to_metres),
        "Number of stages": _int("num_stages"),
        "Operating temperature (K)": _temperature("operating_temp"),
    }
    pressure_label, operating_pressure = _pressure("operating_pressure")
    design[pressure_label] = operating_pressure
    return _run_tea("Distillation Column", 100000, 4.0, loads,
                    material_field="column_material", design=design)


def _powered_equipment(equipment, price, factor, material_field, *,
                       material_default="Carbon Steel", power_field="power",
                       secondary_material="N/A"):
    entered_kw = _load_kw(power_field, "power_unit")
    if entered_kw and not request.form.get("power_basis", "").strip():
        raise CalculationInputError("Select whether the entered power is electrical input or shaft power.")
    purchased_kw = _electrical_supply(entered_kw)
    return _run_tea(equipment, price, factor, [_utility("Electricity", purchased_kw)],
                    material_field=material_field, material_default=material_default,
                    secondary_material=secondary_material,
                    design={"Entered power (kW)": entered_kw,
                            "Power input basis": _choice("power_basis", "electrical", ("electrical", "shaft")),
                            "Purchased electrical power (kW)": purchased_kw})


@app.route("/calculate-valve", methods=["POST"])
def calculate_valve():
    flow = _num("flow_rate")
    _choice("pressure_drop_unit", "bar", ("Pa", "kPa", "MPa", "bar", "psi"))
    drop = _convert("pressure_drop", "pressure_drop_unit", "bar", units.to_pascal)
    density = _num("liquid_density")
    pump_efficiency = _efficiency("pump_efficiency")
    motor_efficiency = _efficiency("motor_efficiency")
    flow_unit = _choice("flow_rate_unit", "m3/h", units.FLOW_RATE_TO_M3_S.keys() | units.MASS_FLOW_TO_KG_S.keys())
    if density == 0:
        raise CalculationInputError("liquid_density: enter a positive value in kg/m³.")
    if (flow is None) != (drop is None):
        raise CalculationInputError("Enter both liquid flow and valve differential pressure.")
    if flow is not None and any(not request.form.get(field, "").strip()
                                for field in ("flow_rate_unit", "pressure_drop_unit")):
        raise CalculationInputError("Select both liquid flow and differential pressure units.")
    flow_m3_s = None
    power = ValvePower(None, None, None)
    if flow is not None:
        try:
            flow_m3_s = units.flow_rate_to_m3_s(flow, flow_unit, density)
            power = valve_power(flow_m3_s, drop, pump_efficiency, motor_efficiency)
        except ValueError as error:
            raise CalculationInputError(str(error)) from error
    return _run_tea(
        "Valve", 5000, 2.5, [_utility("Attributable pumping electricity", power.electrical_kw)],
        material_field="valve_material", design={
            "Liquid volumetric flow (m³/s)": flow_m3_s,
            "Valve differential pressure (Pa)": drop,
            "Hydraulic power (kW)": power.hydraulic_kw,
            "Pump shaft power (kW)": power.shaft_kw,
            "Electrical input power (kW)": power.electrical_kw,
        },
    )


@app.route("/calculate-pump", methods=["POST"])
def calculate_pump():
    return _powered_equipment("Pump", 25000, 3, "pump_material")


@app.route("/calculate-vessel", methods=["POST"])
def calculate_vessel():
    duty = _num("auxiliary_kw")
    if duty is None:
        duty = _load_kw("heat_duty")
    load = _utility("Purchased thermal utility", duty)
    return _run_tea("Pressure Vessel", 50000, 3, [load], material_field="vessel_material")


@app.route("/calculate-reactor", methods=["POST"])
def calculate_reactor():
    load = _utility("Purchased heat", _load_kw("heat_duty"))
    return _run_tea("Reactor", 150000, 4, [load], material_field="reactor_material")


@app.route("/calculate-compressor", methods=["POST"])
def calculate_compressor():
    return _powered_equipment("Compressor", 80000, 3.5, "compressor_material")


@app.route("/calculate-kod", methods=["POST"])
def calculate_kod():
    load = _utility("Purchased auxiliary utility", _num("auxiliary_kw"))
    return _run_tea("Knock Out Drum", 30000, 3, [load], material_field="vessel_material")


@app.route("/calculate-dryer", methods=["POST"])
def calculate_dryer():
    load = _utility("Purchased heat", _load_kw("heat_duty"))
    return _run_tea("Dryer", 60000, 3.5, [load], material_field="dryer_material")


@app.route("/calculate-adsorber", methods=["POST"])
def calculate_adsorber():
    load = _utility("Regeneration heat", _num("auxiliary_kw"))
    return _run_tea("Adsorber", 60000, 3.2, [load], material_field="adsorber_material")


@app.route("/calculate-absorber", methods=["POST"])
def calculate_absorber():
    load = _utility("Circulation electricity", _num("auxiliary_kw"))
    return _run_tea("Absorber", 80000, 3.5, [load], material_field="absorber_material")


@app.route("/calculate-blower", methods=["POST"])
def calculate_blower():
    return _powered_equipment("Blower", 35000, 2.8, "blower_material")


@app.route("/calculate-fan", methods=["POST"])
def calculate_fan():
    return _powered_equipment("Fan", 15000, 2.5, "fan_material")


@app.route("/calculate-thickener", methods=["POST"])
def calculate_thickener():
    return _powered_equipment("Thickener", 50000, 2.8, "thickener_material", power_field="rake_power")


@app.route("/calculate-clarifier", methods=["POST"])
def calculate_clarifier():
    load = _utility("Drive electricity", _num("auxiliary_kw"))
    return _run_tea("Clarifier", 55000, 2.8, [load], material_field="clarifier_material")


@app.route("/calculate-filter", methods=["POST"])
def calculate_filter():
    load = _utility("Vacuum-pump electricity", _num("auxiliary_kw"))
    return _run_tea("Filter", 35000, 2.5, [load], material_field="filter_material",
                    design={"Filter area (m²)": _convert("filter_area", "area_unit", "m2", units.to_m2)})


@app.route("/calculate-centrifuge", methods=["POST"])
def calculate_centrifuge():
    return _powered_equipment("Centrifuge", 60000, 3, "centrifuge_material", material_default="SS304")


@app.route("/calculate-mill", methods=["POST"])
def calculate_mill():
    return _powered_equipment("Mill", 75000, 3.5, "lining_material",
                              secondary_material=request.form.get("mill_type") or "Ball Mill")


@app.route("/net-capex")
def net_capex():
    if app.config["LOCAL_PROJECTS"]:
        return redirect(url_for("projects.list_projects"))
    return render_template("net_capex.html")


def _build_sensitivity(capex, base_flows, loads, capital, operating, purchase_cost, plant_life, rate):
    changes = list(range(-50, 51, 10))
    utility_line, purchase_line = [], []

    for percent in changes:
        multiplier = 1 + percent / 100
        # Scale the common purchase tariff in both scenarios. Export rates stay fixed.
        scaled = [replace(load, purchase_rate=load.purchase_rate * multiplier)
                  if load.purchase_rate is not None else load for load in loads]
        opex = operating(scaled, capex.tci)
        flows = net_cash_flows(build_cashflow(capex.tci, opex.annual_cash, plant_life))
        utility_line.append(npv_at_rate(rate, flows))

        adjusted = capital(purchase_cost * multiplier)
        opex = operating(loads, adjusted.tci)
        flows = net_cash_flows(build_cashflow(adjusted.tci, opex.annual_cash, plant_life))
        purchase_line.append(npv_at_rate(rate, flows))

    rates = list(range(0, 31, 2))
    return {
        "npv": {"pct_changes": changes, "utility": utility_line, "purchase": purchase_line},
        "discount": {"rates": rates, "npv": [npv_at_rate(r / 100, base_flows) for r in rates]},
    }


import uuid
import random
from datetime import datetime

# In-memory storage for simulated email flow and print OTP requests
print_requests = {}
simulated_emails = []

@app.route("/request-print-otp", methods=["POST"])
def request_print_otp():
    project_id = None
    if request.is_json:
        project_id = request.json.get("project_id")
    else:
        project_id = request.form.get("project_id")
        
    if not project_id:
        project_id = session.get("project_id") or "N/A"
    
    request_id = str(uuid.uuid4())[:8]
    # Generate 6-digit OTP
    otp = f"{random.randint(100000, 999999)}"
    
    print_requests[request_id] = {
        "project_id": project_id,
        "otp": otp,
        "status": "pending",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    
    # Simulate email content
    email_body = f"""Dear Prof. Sudip Das,

A request has been initiated to print/export the economic assessment report for:
- Project ID: {project_id}
- Request Time: {print_requests[request_id]['created_at']}

Please review and approve this request to generate the required One-Time Password (OTP) for printing:
http://127.0.0.1:5000/professor/approve/{request_id}

Best regards,
S.A.M.A.V.E.S.H. Notification System"""

    email_entry = {
        "id": request_id,
        "to": "sudip@che.iitkgp.ac.in",
        "subject": f"Print Permission Request - Project {project_id}",
        "body": email_body,
        "timestamp": datetime.now().strftime("%I:%M:%S %p"),
        "approved": False,
        "otp": None
    }
    simulated_emails.append(email_entry)
    
    # Also log to terminal
    print("\n" + "="*60)
    print(f"SIMULATED EMAIL SENT TO: {email_entry['to']}")
    print(f"SUBJECT: {email_entry['subject']}")
    print(f"BODY:\n{email_entry['body']}")
    print("="*60 + "\n")
    
    return {"success": True, "request_id": request_id}

@app.route("/professor/approve/<request_id>", methods=["GET", "POST"])
def professor_approve(request_id):
    req = print_requests.get(request_id)
    if not req:
        return "Request not found", 404
        
    if request.method == "POST":
        req["status"] = "approved"
        # Find corresponding email entry to update its state
        for email in simulated_emails:
            if email["id"] == request_id:
                email["approved"] = True
                email["otp"] = req["otp"]
                break
        return render_template("professor_approve.html", req=req, approved=True, request_id=request_id)
        
    return render_template("professor_approve.html", req=req, approved=False, request_id=request_id)

@app.route("/verify-print-otp", methods=["POST"])
def verify_print_otp():
    data = None
    if request.is_json:
        data = request.get_json()
    else:
        data = request.form
        
    request_id = data.get("request_id")
    user_otp = data.get("otp")
    
    req = print_requests.get(request_id)
    if not req:
        return {"success": False, "message": "No active print request found. Please request a new OTP."}
        
    if req["status"] != "approved":
        return {"success": False, "message": "This request has not been approved by Prof. Sudip Das yet."}
        
    if req["otp"] == user_otp:
        # OTP is correct, let's mark it as used and return success
        req["status"] = "used"
        return {"success": True}
    else:
        return {"success": False, "message": "Invalid One-Time Password. Please check and try again."}

@app.route("/mock-mailbox", methods=["GET"])
def mock_mailbox():
    return {"emails": simulated_emails}


if __name__ == "__main__":
    app.run(debug=True, port=5000)

