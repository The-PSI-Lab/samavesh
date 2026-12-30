import copy
import math
import os
import secrets
from types import SimpleNamespace

from flask import Flask, render_template, request, session, url_for, jsonify, redirect
from master_projects import SAVE_CONTROLS, calculate_endpoint, register as register_master_projects
from tea_engine import (
    units,
    hx,
    compute_capex,
    compute_opex,
    build_cashflow,
    net_cash_flows,
    compute_economics,
    npv_at_rate,
)

app = Flask(__name__)
app.secret_key = os.getenv("SAMAVESH_SECRET_KEY") or secrets.token_hex(32)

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


def _num(name, default=0.0):
    raw = request.form.get(name, "")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return float(default)


def _int(name, default=0):
    try:
        return int(float(request.form.get(name, default)))
    except (TypeError, ValueError):
        return int(default)


def _pct(name, default=0.0):
    return _num(name, default) / 100.0


@app.route("/")
def landing():
    return render_template("index.html", team=TEAM)


@app.route("/team")
def team():
    return render_template("team.html", team=TEAM)


@app.route("/plant-specs", methods=["GET", "POST"])
def plant_specs():
    if app.config["SUPABASE_URL"]:
        return hosted_plant_specs()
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
                           feedstocks=session.get("feedstocks", []), products=session.get("products", []))


@app.route("/equipment")
def equipment():
    return render_template("equipment.html",
                           project_id=session.get("project_id", ""))


@app.route("/analysis/<eq_type>")
def analysis(eq_type):
    if eq_type == "heat_exchanger":
        return render_template("hx_mode.html")
    if eq_type in ("pump", "valve"):
        return render_template(
            "mode_picker.html",
            eq_title=eq_type.title(),
            pre_url=url_for(f"{eq_type}_preliminary"),
            rig_url=url_for(f"{eq_type}_rigorous"))
    template_map = {
        "distillation_column": "analysis_distillation.html",
        "vessel": "analysis_vessel.html",
        "vessel": "analysis_vessel.html",
        "reactor": "analysis_reactor.html",
        "compressor": "analysis_compressor.html",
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


@app.route("/hx/minimum")
def hx_minimum():
    return render_template("hx_minimum.html", subtypes=hx.HX_SUBTYPES)


@app.route("/hx/maximum")
def hx_maximum():
    return render_template("hx_maximum.html", subtypes=hx.HX_SUBTYPES)


@app.route("/hx/minimum/financial", methods=["POST"])
def hx_minimum_financial():
    return render_template("hx_financial.html",
                           page_title="Heat Exchanger",
                           panel_tag="D",
                           equip_name="Heat Exchanger — " + request.form.get("hx_type", "Shell and Tube"),
                           back_url=url_for("hx_minimum"),
                           calc_route="calculate_hx_minimum")


@app.route("/hx/maximum/financial", methods=["POST"])
def hx_maximum_financial():
    return render_template("hx_financial.html",
                           page_title="Heat Exchanger",
                           panel_tag="D",
                           equip_name="Heat Exchanger — " + request.form.get("hx_type", "Shell and Tube"),
                           back_url=url_for("hx_maximum"),
                           calc_route="calculate_hx_maximum")


@app.route("/pump/preliminary", endpoint="pump_preliminary")
@app.route("/pump/rigorous", endpoint="pump_rigorous")
def pump_mode_form():
    if request.path.endswith("rigorous"):
        return render_template("analysis_pump_rigorous.html")
    return render_template("analysis_pump.html", mode="preliminary")


@app.route("/valve/preliminary", endpoint="valve_preliminary")
@app.route("/valve/rigorous", endpoint="valve_rigorous")
def valve_mode_form():
    if request.path.endswith("rigorous"):
        return render_template("analysis_valve_rigorous.html")
    return render_template("analysis_valve.html", mode="preliminary")


@app.route("/pump/financial", methods=["POST"])
def pump_financial():
    mode = request.form.get("mode", "preliminary")
    return render_template("hx_financial.html",
                           page_title="Pump",
                           panel_tag="D" if mode == "rigorous" else "C",
                           equip_name="Pump",
                           back_url=url_for(f"pump_{mode}"),
                           calc_route="calculate_pump")


@app.route("/valve/financial", methods=["POST"])
def valve_financial():
    mode = request.form.get("mode", "preliminary")
    return render_template("hx_financial.html",
                           page_title="Valve",
                           panel_tag="D" if mode == "rigorous" else "C",
                           equip_name="Valve",
                           back_url=url_for(f"valve_{mode}"),
                           calc_route="calculate_valve",
                           show_pump_efficiency=True)


def _hx_financial():
    currency = request.form.get("currency", "USD")
    return {
        "bare_module_factor": _num("bare_module_factor", 3.291),
        "contingency_fraction": _pct("contingency_pct", 18.0),
        "working_capital_fraction": _pct("working_capital_pct", 15.0),
        "maintenance_fraction": _pct("maintenance_pct", 5.0),
        "plant_life": _int("plant_life", 15),
        "discount_rate": _pct("discount_rate", 10.0),
        "operating_hours": _num("operating_hours", 8000.0),
        "utility_cost_per_kwh": units.utility_cost_to_per_kwh(
            _num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")),
        "currency": currency,
        "symbol": CURRENCY_SYMBOLS.get(currency, "$"),
    }


def _required_purchase_cost():
    cost = _num("purchase_cost", 0.0)
    if cost <= 0:
        raise ValueError("Equipment purchase cost is required.")
    return cost


_FINANCIAL_FIELDS = [
    "purchase_cost", "bare_module_factor", "contingency_pct",
    "working_capital_pct", "maintenance_pct", "plant_life",
    "discount_rate", "operating_hours", "utility_cost",
]


def _financial_error_response(eq_title, panel_tag, calc_route, back_url,
                              show_pump_efficiency=False):
    missing = [k for k in _FINANCIAL_FIELDS
               if not str(request.form.get(k, "")).strip()]
    if not missing:
        return None
    labels = {
        "purchase_cost": "Equipment Purchase Cost",
        "bare_module_factor": "Bare Module Factor",
        "contingency_pct": "Contingency",
        "working_capital_pct": "Working Capital",
        "maintenance_pct": "Maintenance",
        "plant_life": "Plant Life",
        "discount_rate": "Discount Rate",
        "operating_hours": "Operating Hours",
        "utility_cost": "Utility Cost",
    }
    return render_template(
        "hx_financial.html",
        page_title=eq_title,
        panel_tag=panel_tag,
        back_url=back_url,
        calc_route=calc_route,
        equip_name=request.form.get("equip_name", ""),
        show_pump_efficiency=show_pump_efficiency,
        error="Please fill in all Financial Analysis fields: "
              + ", ".join(labels[k] for k in missing) + ".")


@app.route("/calculate-hx-minimum", methods=["POST"])
def calculate_hx_minimum():
    err = _financial_error_response(
        "Heat Exchanger", "D", "calculate_hx_minimum",
        url_for("hx_minimum"))
    if err:
        return err
    try:
        heat_duty_kw = units.watts_to_kw(
            units.to_watts(_num("heat_duty"), request.form.get("heat_duty_unit", "kW")))
        hx_type = request.form.get("hx_type", "Shell and Tube")

        temp_keys = ["hot_in_C", "hot_out_C", "cold_in_C", "cold_out_C"]
        have_temps = all(str(request.form.get(k, "")).strip() for k in temp_keys)

        f_factor = _num("f_factor", 1.0) or 1.0
        u_value = _num("u_value", 0.0)
        if u_value <= 0:
            raise ValueError("Overall heat transfer coefficient U is required.")

        area = units.to_m2(_num("area", 0.0), request.form.get("area_unit", "m2"))
        if area <= 0:
            raise ValueError("Heat transfer area is required.")

        purchase_cost = _required_purchase_cost()

        fin = _hx_financial()
        shell_material = request.form.get("shell_material", "Carbon Steel")
        tube_material = request.form.get("tube_material", "Carbon Steel")

        check_rows = [("Heat duty", f"{heat_duty_kw:,.1f} kW")]
        th_in = 0.0
        if have_temps:
            th_in = _num("hot_in_C") + 273.15
            th_out = _num("hot_out_C") + 273.15
            tc_in = _num("cold_in_C") + 273.15
            tc_out = _num("cold_out_C") + 273.15
            dt1 = th_in - tc_out
            dt2 = th_out - tc_in
            dtlm = hx.lmtd(dt1, dt2)
            a_check = hx.required_area(heat_duty_kw, u_value, f_factor, dtlm)
            check_rows += [
                ("Terminal ΔT (hot-in/cold-out)", f"{dt1 - 273.15:.1f} °C"),
                ("Terminal ΔT (hot-out/cold-in)", f"{dt2 - 273.15:.1f} °C"),
                ("LMTD (countercurrent)", f"{dtlm:.2f} K"),
                ("Correction factor F", f"{f_factor:.3f}"),
                ("Area check Q/(U·F·ΔT_lm)", f"{a_check:,.2f} m²"),
            ]
        check_rows += [
            ("U used", f"{u_value:,.0f} W/m²K"),
            ("Heat transfer area", f"{area:,.2f} m² (user-provided)"),
            ("Purchase cost", "user-provided"),
        ]

        design_checks = {
            "title": "Preliminary Thermal Estimates",
            "rows": check_rows,
            "warnings": [],
        }

        si_dict = {
            "heat_duty_kw": heat_duty_kw, "area_m2": area,
            "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0,
            "num_tubes": 0, "pressure_pa": 0, "temp_k": th_in,
        }
        return _run_tea(
            heat_duty_kw, purchase_cost, fin["bare_module_factor"],
            fin["contingency_fraction"], fin["working_capital_fraction"],
            fin["maintenance_fraction"], fin["plant_life"], fin["discount_rate"],
            fin["operating_hours"], fin["utility_cost_per_kwh"],
            fin["currency"], fin["symbol"], f"Heat Exchanger — {hx_type}",
            shell_material, tube_material, si_dict,
            design_checks=design_checks,
        )
    except (ValueError, ZeroDivisionError) as e:
        return render_template("hx_minimum.html", subtypes=hx.HX_SUBTYPES,
                               error=str(e)), 400


@app.route("/calculate-hx-maximum", methods=["POST"])
def calculate_hx_maximum():
    err = _financial_error_response(
        "Heat Exchanger", "D", "calculate_hx_maximum",
        url_for("hx_maximum"))
    if err:
        return err
    try:
        heat_duty_kw = units.watts_to_kw(
            units.to_watts(_num("heat_duty"), request.form.get("heat_duty_unit", "kW")))
        hx_type = request.form.get("hx_type", "Shell and Tube")

        th_in = _num("hot_in_C") + 273.15
        th_out = _num("hot_out_C") + 273.15
        tc_in = _num("cold_in_C") + 273.15
        tc_out = _num("cold_out_C") + 273.15
        dt1 = th_in - tc_out
        dt2 = th_out - tc_in
        dtlm = hx.lmtd(dt1, dt2)
        f_factor = 1.0

        m_hot = units.mass_flow_to_kg_s(_num("hot_mdot", 0.0), request.form.get("hot_mdot_unit", "kg/h"))
        m_cold = units.mass_flow_to_kg_s(_num("cold_mdot", 0.0), request.form.get("cold_mdot_unit", "kg/h"))

        prop_keys = ["cp_hot", "cp_cold", "rho_hot", "rho_cold",
                     "mu_hot", "mu_cold", "k_hot", "k_cold"]
        have_props = all(str(request.form.get(k, "")).strip() for k in prop_keys)
        props = {
            "hot": {
                "m": m_hot,
                "rho": _num("rho_hot", 1000.0),
                "cp": _num("cp_hot", 4.18) * 1000.0,
                "mu": _num("mu_hot", 1.0) * 0.001,
                "k": _num("k_hot", 0.6),
            },
            "cold": {
                "m": m_cold,
                "rho": _num("rho_cold", 1000.0),
                "cp": _num("cp_cold", 4.18) * 1000.0,
                "mu": _num("mu_cold", 1.0) * 0.001,
                "k": _num("k_cold", 0.6),
            },
        } if have_props else None

        area_m2 = units.to_m2(_num("area", 0.0), request.form.get("area_unit", "m2"))
        shell_id_m = units.to_metres(_num("shell_id", 0.0), request.form.get("shell_id_unit", "m"))
        tube_length_m = units.to_metres(_num("tube_length", 0.0), request.form.get("tube_length_unit", "m"))
        tube_od_m = units.to_metres(_num("tube_od", 0.0), request.form.get("tube_od_unit", "mm"))
        tube_id_m = units.to_metres(_num("tube_id", 0.0), request.form.get("tube_id_unit", "mm"))
        num_tubes = _int("num_tubes")
        n_passes = max(_int("num_passes", 1), 1)
        tube_pitch_m = units.to_metres(_num("tube_pitch", 0.0), request.form.get("tube_pitch_unit", "mm"))
        baffle_spacing_m = units.to_metres(_num("baffle_spacing", 0.0), request.form.get("baffle_spacing_unit", "mm"))
        layout = request.form.get("tube_layout", "Triangular (30°)")
        r_fouling = _num("fouling_resistance", 0.0002)
        k_wall = _num("k_wall", 45.0)
        hot_side = request.form.get("hot_side", "Tube")

        if tube_id_m <= 0 and tube_od_m > 0:
            tube_id_m = tube_od_m * 0.85  # documented default: 1.5 mm wall on typical OD
        if baffle_spacing_m <= 0 and tube_length_m > 0:
            baffle_spacing_m = tube_length_m / 5.0
        if tube_pitch_m <= 0 and tube_od_m > 0:
            tube_pitch_m = tube_od_m * 1.25

        warnings = []
        op_pressure = _num("operating_pressure", 0.0)
        op_temp = _num("operating_temp", 0.0)
        checks_rows = [
            ("Heat duty", f"{heat_duty_kw:,.1f} kW"),
            ("LMTD (countercurrent)", f"{dtlm:.2f} K"),
            ("Hot-side mass flow", f"{m_hot * 3600.0:,.1f} kg/h"),
            ("Cold-side mass flow", f"{m_cold * 3600.0:,.1f} kg/h"),
            ("Operating pressure", f"{op_pressure:,.1f} bar"),
            ("Operating temperature", f"{op_temp:,.1f} °C"),
        ]

        u_override = _num("u_value", 0.0)
        u_overall = None
        h_tube = h_shell = dp_tube = dp_shell = pump_kw = None
        geom_area = 0.0

        if (hx_type == "Shell and Tube" and have_props
                and all(v > 0 for v in (
                    shell_id_m, tube_length_m, tube_od_m, tube_id_m,
                    num_tubes, tube_pitch_m, baffle_spacing_m))
                and m_hot > 0 and m_cold > 0):
            tube = props["hot"] if hot_side == "Tube" else props["cold"]
            shell = props["cold"] if hot_side == "Tube" else props["hot"]

            ts = hx.tube_side_h(tube["m"], tube["rho"], tube["cp"], tube["mu"], tube["k"],
                                tube_id_m, num_tubes, n_passes, tube_length_m)
            ss = hx.shell_side_h(shell["m"], shell["rho"], shell["cp"], shell["mu"], shell["k"],
                                 shell_id_m, tube_od_m, tube_pitch_m, layout,
                                 baffle_spacing_m, tube_length_m)
            u_overall = hx.overall_u(ss["ho"], ts["ht"], tube_od_m, tube_id_m,
                                     r_fouling, k_wall)
            h_tube, h_shell = ts["ht"], ss["ho"]
            dp_tube, dp_shell = ts["dp"], ss["dp"]
            pump_kw = (hx.pumping_power(dp_tube, tube["m"], tube["rho"])
                       + hx.pumping_power(dp_shell, shell["m"], shell["rho"]))

            geom_area = math.pi * tube_od_m * tube_length_m * num_tubes
            if u_override <= 0:
                u_effective = u_overall
            else:
                u_effective = u_override
                warnings.append("User-supplied overall U overrides the Kern-method value.")
            a_req = hx.required_area(heat_duty_kw, u_effective, f_factor, dtlm)
            if area_m2 <= 0:
                area_m2 = a_req
            checks_rows += [
                ("Method", "Kern (tube-side Dittus-Boelter, shell-side j-factor)"),
                ("Tube-side h", f"{ts['ht']:,.0f} W/m²K  (Re {ts['re']:,.0f})"),
                ("Shell-side h", f"{ss['ho']:,.0f} W/m²K  (Re {ss['re']:,.0f})"),
                ("Overall U (calculated)", f"{u_overall:,.0f} W/m²K"),
                ("U used for sizing", f"{u_effective:,.0f} W/m²K"),
                ("Area required", f"{a_req:,.2f} m²"),
                ("Area provided by geometry", f"{geom_area:,.2f} m²"),
                ("Area utilization", f"{a_req / geom_area * 100.0:.0f}%" if geom_area > 0 else "n/a"),
                ("ΔP tube side", f"{dp_tube / 1e3:,.1f} kPa"),
                ("ΔP shell side", f"{dp_shell / 1e3:,.1f} kPa"),
                ("Pumping power", f"{pump_kw:,.1f} kW"),
            ]
            if geom_area > 0 and a_req > geom_area:
                warnings.append("Required area exceeds geometric area — consider more tubes or longer tubes.")
        else:
            u_effective = u_override if u_override > 0 else hx.U_DEFAULT_W_M2K.get(hx_type, 800.0)
            if area_m2 <= 0:
                area_m2 = hx.required_area(heat_duty_kw, u_effective, f_factor, dtlm)
            checks_rows += [
                ("Method", "Reference-U sizing (detailed Kern method applies to Shell & Tube)"),
                ("Overall U used", f"{u_effective:,.0f} W/m²K"),
                ("Required area", f"{area_m2:,.2f} m²"),
            ]
            warnings.append("Detailed tube/shell-side coefficients need a Shell & Tube geometry, both stream flow rates, and all fluid properties.")

        purchase_cost = _required_purchase_cost()
        checks_rows.append(("Purchase cost", "user-provided"))

        pressure_pa = units.to_pascal(_num("design_pressure", 0.0), request.form.get("pressure_unit", "bar"))
        temp_k = units.to_kelvin(_num("design_temp", 0.0), request.form.get("temp_unit", "degC")) if _num("design_temp", 0.0) else th_in

        fin = _hx_financial()
        shell_material = request.form.get("shell_material", "Carbon Steel")
        tube_material = request.form.get("tube_material", "Carbon Steel")
        design_checks = {"title": "Thermal Design Checks", "rows": checks_rows, "warnings": warnings}

        si_dict = {
            "heat_duty_kw": heat_duty_kw, "area_m2": area_m2,
            "shell_id_m": shell_id_m, "tube_length_m": tube_length_m,
            "tube_od_m": tube_od_m, "num_tubes": num_tubes,
            "pressure_pa": pressure_pa, "temp_k": temp_k,
        }
        return _run_tea(
            heat_duty_kw, purchase_cost, fin["bare_module_factor"],
            fin["contingency_fraction"], fin["working_capital_fraction"],
            fin["maintenance_fraction"], fin["plant_life"], fin["discount_rate"],
            fin["operating_hours"], fin["utility_cost_per_kwh"],
            fin["currency"], fin["symbol"], f"Heat Exchanger — {hx_type}",
            shell_material, tube_material, si_dict,
            design_checks=design_checks,
        )
    except (ValueError, ZeroDivisionError) as e:
        return render_template("hx_maximum.html", subtypes=hx.HX_SUBTYPES,
                               error=str(e)), 400


@app.route("/calculate-purchase", methods=["POST"])
def calculate_purchase():
    bm = _num("bare_module_factor", 3.291)
    pc = _num("purchase_cost_manual", 50000)
    result = pc * bm
    return {"purchase_cost": pc, "bare_module_cost": result,
            "message": f"Purchase: ${pc:,.0f} \u00d7 {bm:.3f} = ${result:,.0f}"}


@app.route("/calculate", methods=["POST"])
def calculate():
    heat_duty_w = units.to_watts(_num("heat_duty"), request.form.get("heat_duty_unit", "kW"))
    heat_duty_kw = units.watts_to_kw(heat_duty_w)
    area_m2 = units.to_m2(_num("area"), request.form.get("area_unit", "m2"))
    shell_id_m = units.to_metres(_num("shell_id"), request.form.get("shell_id_unit", "m"))
    tube_length_m = units.to_metres(_num("tube_length"), request.form.get("tube_length_unit", "m"))
    tube_od_m = units.to_metres(_num("tube_od"), request.form.get("tube_od_unit", "mm"))
    pressure_pa = units.to_pascal(_num("design_pressure"), request.form.get("pressure_unit", "bar"))
    temp_k = units.to_kelvin(_num("design_temp"), request.form.get("temp_unit", "degC"))
    num_tubes = _int("num_tubes")

    purchase_cost = _num("purchase_cost", 50000)
    bare_module_factor = _num("bare_module_factor", 3.291)
    contingency_fraction = _pct("contingency_pct", 18.0)
    working_capital_fraction = _pct("working_capital_pct", 15.0)
    maintenance_fraction = _pct("maintenance_pct", 5.0)
    plant_life = _int("plant_life", 15)
    discount_rate = _pct("discount_rate", 10.0)
    operating_hours = _num("operating_hours", 8000.0)
    utility_cost_per_kwh = units.utility_cost_to_per_kwh(
        _num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")
    )

    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")

    capex = compute_capex(
        purchase_cost, bare_module_factor,
        contingency_fraction, working_capital_fraction,
    )

    opex = compute_opex(
        heat_duty_kw, operating_hours, utility_cost_per_kwh,
        capex.tci, maintenance_fraction,
    )

    rows = build_cashflow(capex.tci, opex.net_annual_benefit, plant_life)
    flows = net_cash_flows(rows)
    econ = compute_economics(flows, capex.tci, opex.net_annual_benefit, discount_rate)

    _track_equipment(request.form.get("tag_id"),
                     request.form.get("hx_type", "Shell and Tube"),
                     purchase_cost, capex, opex, econ, plant_life,
                     discount_rate, currency, symbol, flows,
                     form_data=request.form)

    sensitivity = _build_sensitivity(
        capex=capex, opex=opex, plant_life=plant_life,
        discount_rate=discount_rate, purchase_cost=purchase_cost,
        bare_module_factor=bare_module_factor,
        contingency_fraction=contingency_fraction,
        working_capital_fraction=working_capital_fraction,
        maintenance_fraction=maintenance_fraction,
        annual_energy_kwh=opex.annual_energy_kwh,
        utility_cost_per_kwh=utility_cost_per_kwh,
    )

    chart_data = {
        "currency": symbol,
        "capex_breakdown": {
            "labels": ["Purchase cost", "Installation", "Contingency", "Working capital"],
            "values": [
                capex.purchase_cost,
                capex.bare_module_cost - capex.purchase_cost,
                capex.contingency_cost,
                capex.working_capital,
            ],
        },
        "opex_breakdown": {
            "labels": ["Maintenance", "Net annual benefit"],
            "values": [opex.maintenance_cost, max(opex.net_annual_benefit, 0.0)],
        },
        "cashflow": {
            "years": [r.year for r in rows],
            "net": [r.net_cash_flow for r in rows],
            "cumulative": [r.cumulative for r in rows],
        },
        "npv_sensitivity": sensitivity["npv"],
        "discount_sensitivity": sensitivity["discount"],
        "irr": econ.irr,
    }

    return render_template(
        "results.html",
        symbol=symbol, currency=currency,
        team=TEAM,
        project_id=session.get("project_id", ""),
        tag_id=request.form.get("tag_id", "N/A"),
        hx_type=request.form.get("hx_type", "Shell and Tube"),
        shell_material=request.form.get("shell_material", "Carbon Steel"),
        tube_material=request.form.get("tube_material", "Carbon Steel"),
        si={
            "heat_duty_kw": heat_duty_kw, "area_m2": area_m2,
            "shell_id_m": shell_id_m, "tube_length_m": tube_length_m,
            "tube_od_m": tube_od_m, "num_tubes": num_tubes,
            "pressure_pa": pressure_pa, "temp_k": temp_k,
        },
        capex=capex, opex=opex, econ=econ, rows=rows,
        plant_life=plant_life, chart_data=chart_data,
    )


def _track_equipment(equip_tag, name, purchase_cost, capex, opex, econ,
                     plant_life, discount_rate, currency, symbol, flows,
                     form_data=None):
    equip_tag = equip_tag or "—"
    form_data = {key: value for key, value in (form_data or {}).items() if key not in SAVE_CONTROLS}
    equip_list = session.setdefault("equipment_list", [])
    if equip_tag != "—":
        equip_list[:] = [e for e in equip_list
                         if not (e["tag"] == equip_tag and e["name"] == name)]
    elif form_data.get("_save_id"):
        equip_list[:] = [e for e in equip_list
                         if (e.get("form_data") or {}).get("_save_id") != form_data["_save_id"]]
    equip_list.append({
        "tag": equip_tag,
        "name": name,
        "purchase_cost": purchase_cost,
        "tci": capex.tci,
        "annual_benefit": opex.net_annual_benefit if opex else None,
        "npv": econ.npv if econ else None,
        "irr": econ.irr if econ else None,
        "payback": econ.simple_payback_years if econ else None,
        "discounted_payback": econ.discounted_payback_years if econ else None,
        "plant_life": plant_life,
        "discount_rate": discount_rate,
        "symbol": symbol,
        "currency": currency,
        "flows": flows or [],
        "form_data": form_data,
        "endpoint": form_data.get("calc_route") or request.endpoint,
        "bmc": capex.bare_module_cost,
        "contingency_cost": capex.contingency_cost,
        "working_capital": capex.working_capital,
        "fci": capex.fci,
        "energy_kwh": opex.annual_energy_kwh if opex else None,
        "savings": opex.annual_savings if opex else None,
        "maintenance_cost": opex.maintenance_cost if opex else None,
        "utility_per_kwh": opex.utility_cost_per_kwh if opex else None,
    })
    session.modified = True


def _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, contingency_fraction, working_capital_fraction, maintenance_fraction, plant_life, discount_rate, operating_hours, utility_cost_per_kwh, currency, symbol, hx_type, shell_material, tube_material, si_dict, design_checks=None):
    capex = compute_capex(purchase_cost, bare_module_factor, contingency_fraction, working_capital_fraction)
    opex = compute_opex(heat_duty_kw, operating_hours, utility_cost_per_kwh, capex.tci, maintenance_fraction)
    rows = build_cashflow(capex.tci, opex.net_annual_benefit, plant_life)
    flows = net_cash_flows(rows)
    econ = compute_economics(flows, capex.tci, opex.net_annual_benefit, discount_rate)
    _track_equipment(request.form.get("tag_id"), hx_type, purchase_cost, capex, opex,
                     econ, plant_life, discount_rate, currency, symbol, flows,
                     form_data=request.form)
    sensitivity = _build_sensitivity(capex, opex, plant_life, discount_rate, purchase_cost, bare_module_factor, contingency_fraction, working_capital_fraction, maintenance_fraction, opex.annual_energy_kwh, utility_cost_per_kwh)
    chart_data = {
        "currency": symbol,
        "capex_breakdown": {"labels": ["Purchase cost", "Installation", "Contingency", "Working capital"], "values": [capex.purchase_cost, capex.bare_module_cost - capex.purchase_cost, capex.contingency_cost, capex.working_capital]},
        "opex_breakdown": {"labels": ["Maintenance", "Net annual benefit"], "values": [opex.maintenance_cost, max(opex.net_annual_benefit, 0.0)]},
        "cashflow": {"years": [r.year for r in rows], "net": [r.net_cash_flow for r in rows], "cumulative": [r.cumulative for r in rows]},
        "npv_sensitivity": sensitivity["npv"],
        "discount_sensitivity": sensitivity["discount"],
        "irr": econ.irr,
    }
    return render_template("results.html", symbol=symbol, currency=currency, team=TEAM, project_id=session.get("project_id", ""), tag_id=request.form.get("tag_id", "N/A"), hx_type=hx_type, shell_material=shell_material, tube_material=tube_material, si=si_dict, capex=capex, opex=opex, econ=econ, rows=rows, plant_life=plant_life, chart_data=chart_data, design_checks=design_checks, msp=None)


@app.route("/calculate-distillation", methods=["POST"])
def calculate_distillation():
    reboiler_kw = units.watts_to_kw(units.to_watts(_num("reboiler_duty"), request.form.get("reboiler_duty_unit", "kW")))
    condenser_kw = units.watts_to_kw(units.to_watts(_num("condenser_duty"), request.form.get("condenser_duty_unit", "kW")))
    heat_duty_kw = reboiler_kw + condenser_kw
    column_diameter_m = units.to_metres(_num("column_diameter"), request.form.get("column_diameter_unit", "m"))
    column_height_m = units.to_metres(_num("column_height"), request.form.get("column_height_unit", "m"))
    num_stages = _int("num_stages")
    pressure_pa = units.to_pascal(_num("operating_pressure"), request.form.get("pressure_unit", "bar"))
    temp_k = units.to_kelvin(_num("operating_temp"), request.form.get("temp_unit", "degC"))
    purchase_cost = _num("purchase_cost", 100000)
    bare_module_factor = _num("bare_module_factor", 4.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Distillation Column", request.form.get("column_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": column_diameter_m, "tube_length_m": column_height_m, "tube_od_m": 0, "num_tubes": num_stages, "pressure_pa": pressure_pa, "temp_k": temp_k})


@app.route("/calculate-pump", methods=["POST"])
def calculate_pump():
    err = _financial_error_response(
        "Pump", "C", "calculate_pump",
        url_for(f"pump_{request.form.get('mode', 'preliminary')}"))
    if err:
        return err
    power_kw = _num("pump_shaft_power") or _num("motor_rated_power") \
        or units.watts_to_kw(units.to_watts(_num("power"), request.form.get("power_unit", "kW")))
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 25000)
    bare_module_factor = _num("bare_module_factor", 3.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Pump", request.form.get("pump_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-vessel", methods=["POST"])
def calculate_vessel():
    heat_duty_kw = _num("heat_duty", 0)
    purchase_cost = _num("purchase_cost", 50000)
    bare_module_factor = _num("bare_module_factor", 3.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Pressure Vessel", request.form.get("vessel_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-reactor", methods=["POST"])
def calculate_reactor():
    heat_duty_kw = units.watts_to_kw(units.to_watts(_num("heat_duty"), request.form.get("heat_duty_unit", "kW")))
    purchase_cost = _num("purchase_cost", 150000)
    bare_module_factor = _num("bare_module_factor", 4.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Reactor", request.form.get("reactor_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-compressor", methods=["POST"])
def calculate_compressor():
    power_w = units.to_watts(_num("power"), request.form.get("power_unit", "kW"))
    power_kw = units.watts_to_kw(power_w)
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 80000)
    bare_module_factor = _num("bare_module_factor", 3.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Compressor", request.form.get("compressor_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-valve", methods=["POST"])
def calculate_valve():
    err = _financial_error_response(
        "Valve", "C", "calculate_valve",
        url_for(f"valve_{request.form.get('mode', 'preliminary')}"),
        show_pump_efficiency=True)
    if err:
        return err
    # Calculate valve OPEX based on flow rate, pressure drop, and pump efficiency
    flow_rate = _num("normal_flow_rate") or _num("flow_rate", 0)
    flow_rate_unit = (request.form.get("normal_flow_unit")
                      or request.form.get("flow_rate_unit", "m3/h"))
    p_in = _num("inlet_pressure", 0)
    p_out = _num("outlet_pressure", 0)
    if p_in or p_out:
        pressure_drop = abs(p_in - p_out)
        pressure_drop_unit = "bar"
    else:
        pressure_drop = _num("pressure_drop", 0)
        pressure_drop_unit = request.form.get("pressure_drop_unit", "bar")
    pump_efficiency = _pct("pump_efficiency", 75.0)  # Default 75% efficiency
    
    # Convert to SI units
    flow_rate_m3_s = units.flow_rate_to_m3_s(flow_rate, flow_rate_unit) if flow_rate else 0
    pressure_drop_pa = units.to_pascal(pressure_drop, pressure_drop_unit) if pressure_drop else 0
    
    # Calculate pump power required (P = Q * ΔP / η)
    # Power in Watts = flow_rate (m³/s) * pressure_drop (Pa) / efficiency
    pump_power_w = 0
    if flow_rate_m3_s > 0 and pressure_drop_pa > 0 and pump_efficiency > 0:
        pump_power_w = (flow_rate_m3_s * pressure_drop_pa) / pump_efficiency
    
    # Convert to kW
    heat_duty_kw = units.watts_to_kw(pump_power_w)
    
    purchase_cost = _num("purchase_cost", 5000)
    bare_module_factor = _num("bare_module_factor", 2.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Valve", request.form.get("valve_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": pressure_drop_pa, "temp_k": 0})


@app.route("/calculate-kod", methods=["POST"])
def calculate_kod():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 30000)
    bare_module_factor = _num("bare_module_factor", 3.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Knock Out Drum", request.form.get("vessel_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-dryer", methods=["POST"])
def calculate_dryer():
    heat_duty_kw = units.watts_to_kw(units.to_watts(_num("heat_duty"), request.form.get("heat_duty_unit", "kW")))
    purchase_cost = _num("purchase_cost", 60000)
    bare_module_factor = _num("bare_module_factor", 3.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Dryer", request.form.get("dryer_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-adsorber", methods=["POST"])
def calculate_adsorber():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 60000)
    bare_module_factor = _num("bare_module_factor", 3.2)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Adsorber", request.form.get("adsorber_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-absorber", methods=["POST"])
def calculate_absorber():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 80000)
    bare_module_factor = _num("bare_module_factor", 3.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Absorber", request.form.get("absorber_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-blower", methods=["POST"])
def calculate_blower():
    power_w = units.to_watts(_num("power"), request.form.get("power_unit", "kW"))
    power_kw = units.watts_to_kw(power_w)
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 35000)
    bare_module_factor = _num("bare_module_factor", 2.8)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Blower", request.form.get("blower_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-fan", methods=["POST"])
def calculate_fan():
    power_w = units.to_watts(_num("power"), request.form.get("power_unit", "kW"))
    power_kw = units.watts_to_kw(power_w)
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 15000)
    bare_module_factor = _num("bare_module_factor", 2.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Fan", request.form.get("fan_material", "Carbon Steel"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-thickener", methods=["POST"])
def calculate_thickener():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 50000)
    bare_module_factor = _num("bare_module_factor", 2.8)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Thickener", request.form.get("thickener_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-clarifier", methods=["POST"])
def calculate_clarifier():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 55000)
    bare_module_factor = _num("bare_module_factor", 2.8)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Clarifier", request.form.get("clarifier_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-filter", methods=["POST"])
def calculate_filter():
    heat_duty_kw = 0
    purchase_cost = _num("purchase_cost", 35000)
    bare_module_factor = _num("bare_module_factor", 2.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Filter", request.form.get("filter_material", "Carbon Steel"), "N/A", {"heat_duty_kw": 0, "area_m2": _num("filter_area"), "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-centrifuge", methods=["POST"])
def calculate_centrifuge():
    power_w = units.to_watts(_num("power"), request.form.get("power_unit", "kW"))
    power_kw = units.watts_to_kw(power_w)
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 60000)
    bare_module_factor = _num("bare_module_factor", 3.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Centrifuge", request.form.get("centrifuge_material", "SS304"), "N/A", {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/calculate-mill", methods=["POST"])
def calculate_mill():
    power_w = units.to_watts(_num("power"), request.form.get("power_unit", "kW"))
    power_kw = units.watts_to_kw(power_w)
    heat_duty_kw = power_kw
    purchase_cost = _num("purchase_cost", 75000)
    bare_module_factor = _num("bare_module_factor", 3.5)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    return _run_tea(heat_duty_kw, purchase_cost, bare_module_factor, _pct("contingency_pct", 18.0), _pct("working_capital_pct", 15.0), _pct("maintenance_pct", 5.0), _int("plant_life", 15), _pct("discount_rate", 10.0), _num("operating_hours", 8000.0), units.utility_cost_to_per_kwh(_num("utility_cost"), request.form.get("utility_cost_unit", "$/kWh")), currency, symbol, "Mill", request.form.get("lining_material", "Carbon Steel"), request.form.get("mill_type", "Ball Mill"), {"heat_duty_kw": heat_duty_kw, "area_m2": 0, "shell_id_m": 0, "tube_length_m": 0, "tube_od_m": 0, "num_tubes": 0, "pressure_pa": 0, "temp_k": 0})


@app.route("/net-capex")
def net_capex():
    return render_template("net_capex.html")


def _build_sensitivity(capex, opex, plant_life, discount_rate,
                       purchase_cost, bare_module_factor,
                       contingency_fraction, working_capital_fraction,
                       maintenance_fraction, annual_energy_kwh,
                       utility_cost_per_kwh):
    pct_changes = list(range(-50, 51, 10))
    utility_line, purchase_line = [], []

    for pct in pct_changes:
        m = 1.0 + pct / 100.0

        savings = annual_energy_kwh * (utility_cost_per_kwh * m)
        net_benefit = savings - opex.maintenance_cost
        rows = build_cashflow(capex.tci, net_benefit, plant_life)
        utility_line.append(npv_at_rate(discount_rate, net_cash_flows(rows)))

        c = compute_capex(purchase_cost * m, bare_module_factor,
                          contingency_fraction, working_capital_fraction)
        net_benefit_p = opex.annual_savings - c.tci * maintenance_fraction
        rows_p = build_cashflow(c.tci, net_benefit_p, plant_life)
        purchase_line.append(npv_at_rate(discount_rate, net_cash_flows(rows_p)))

    base_flows = net_cash_flows(build_cashflow(capex.tci, opex.net_annual_benefit, plant_life))
    rate_axis = [r / 100.0 for r in range(0, 31, 2)]
    npv_curve = [npv_at_rate(r, base_flows) for r in rate_axis]

    return {
        "npv": {
            "pct_changes": pct_changes,
            "utility": utility_line,
            "purchase": purchase_line,
        },
        "discount": {
            "rates": [r * 100.0 for r in rate_axis],
            "npv": npv_curve,
        },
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


@app.route("/equipment-list")
def equipment_list():
    items = session.get("equipment_list", [])
    out = []
    for e in items:
        row = {k: v for k, v in e.items() if k not in ("flows", "form_data")}
        for k in ("npv", "tci", "purchase_cost", "annual_benefit"):
            v = row.get(k)
            if isinstance(v, float) and not math.isfinite(v):
                row[k] = None
        out.append(row)
    return jsonify(out)


@app.route("/equipment-list/add", methods=["POST"])
def equipment_list_add():
    calc_route = request.form.get("calc_route", "")
    eq = request.form.get("equipment", "")
    mode = request.form.get("mode", "preliminary")
    if calc_route.startswith("calculate_hx"):
        eq = "heat_exchanger"
        back_url = url_for("hx_minimum" if "minimum" in calc_route
                           else "hx_maximum")
        panel_tag = "C"
    elif eq in ("pump", "valve"):
        back_url = url_for(f"{eq}_{mode}")
        panel_tag = "D"
    else:
        eq = "equipment"
        back_url = url_for("equipment")
        panel_tag = "D"
    title = (request.form.get("equip_name")
             or eq.replace("_", " ").title())
    err = _financial_error_response(
        title, panel_tag, calc_route, back_url,
        show_pump_efficiency=(calc_route == "calculate_valve"))
    if err:
        return err

    equip_tag = request.form.get("tag_id") or "—"
    name = request.form.get("equip_name") or "Equipment"
    purchase_cost = _num("purchase_cost")
    bare_module_factor = _num("bare_module_factor", 3.0)
    contingency_fraction = _pct("contingency_pct", 18.0)
    working_capital_fraction = _pct("working_capital_pct", 15.0)
    currency = request.form.get("currency", "USD")
    symbol = CURRENCY_SYMBOLS.get(currency, "$")
    capex = compute_capex(purchase_cost, bare_module_factor,
                          contingency_fraction, working_capital_fraction)

    equip_list = session.setdefault("equipment_list", [])
    if equip_tag != "—":
        equip_list[:] = [e for e in equip_list
                         if not (e["tag"] == equip_tag and e["name"] == name)]
    equip_list.append({
        "tag": equip_tag,
        "name": name,
        "purchase_cost": purchase_cost,
        "tci": capex.tci,
        "annual_benefit": None,
        "npv": None,
        "irr": None,
        "payback": None,
        "discounted_payback": None,
        "plant_life": None,
        "discount_rate": None,
        "symbol": symbol,
        "currency": currency,
        "flows": [],
        "form_data": {key: value for key, value in request.form.items() if key not in SAVE_CONTROLS},
        "endpoint": request.form.get("calc_route"),
        "bmc": capex.bare_module_cost,
        "contingency_cost": capex.contingency_cost,
        "working_capital": capex.working_capital,
        "fci": capex.fci,
        "energy_kwh": None,
        "savings": None,
        "maintenance_cost": None,
        "utility_per_kwh": None,
    })
    session.modified = True
    return redirect(url_for("equipment"))


@app.route("/equipment-list/clear", methods=["POST"])
def clear_equipment_list():
    session.pop("equipment_list", None)
    session.modified = True
    return redirect(url_for("equipment"))


_FIN_FORM_KEYS = {
    "equipment", "mode", "equip_name", "calc_route", "tag_id",
    "purchase_cost", "bare_module_factor", "contingency_pct",
    "working_capital_pct", "utility_cost", "utility_cost_unit",
    "operating_hours", "maintenance_pct", "discount_rate", "plant_life",
    "currency", "pump_efficiency", "_edit_index", "_save_id",
}


def _spec_fields(form_data):
    fd = form_data or {}
    rows = []
    for k, v in fd.items():
        if k in _FIN_FORM_KEYS or k.endswith("_unit"):
            continue
        if not str(v).strip():
            continue
        unit = fd.get(k + "_unit", "")
        label = k.replace("_", " ").title()
        rows.append((label, f"{v} {unit}".strip()))
    return rows


def _hydrate_pending(items):
    """Run stored form_data through each entry's calc endpoint so pending
    (dashboard-only) entries get full economics. Mutates items in place."""
    changed = False
    for idx, e in enumerate(items):
        if e.get("flows"):
            continue
        endpoint = e.get("endpoint") or (e.get("form_data") or {}).get("calc_route")
        if not endpoint or not calculate_endpoint(app, endpoint):
            continue
        try:
            with app.test_request_context(url_for(endpoint), method="POST",
                                          data=e.get("form_data") or {}) as ctx:
                ctx.session.update(dict(session))
                ctx.session["equipment_list"] = [copy.deepcopy(e)]
                app.view_functions[endpoint]()
            new_list = ctx.session.get("equipment_list") or []
            if new_list:
                items[idx] = new_list[-1]
                changed = True
        except Exception:
            continue
    return changed


@app.route("/combined-results")
def combined_results():
    raw_items = session.get("equipment_list", [])
    if not raw_items:
        return redirect(url_for("equipment"))
    items = [dict(e) for e in raw_items]
    if _hydrate_pending(items):
        session["equipment_list"] = items
        session.modified = True
    for e in items:
        e["spec_fields"] = _spec_fields(e.get("form_data"))

    max_len = max(len(e.get("flows") or []) for e in items)
    total_flows = []
    for i in range(max_len):
        total = 0.0
        for e in items:
            fl = e.get("flows") or []
            if i < len(fl):
                total += fl[i]
        total_flows.append(total)

    def s(key):
        return sum(e.get(key) or 0.0 for e in items)

    total_purchase = s("purchase_cost")
    total_bmc = s("bmc")
    total_contingency = s("contingency_cost")
    total_fci = s("fci")
    total_wc = s("working_capital")
    total_tci = s("tci")
    total_benefit = s("annual_benefit")
    energy_kwh = s("energy_kwh")
    savings = s("savings")
    maintenance = s("maintenance_cost")
    plant_life = max([e.get("plant_life") or 0 for e in items] + [0])

    bmf = total_bmc / total_purchase if total_purchase else 0.0
    cont_frac = total_contingency / total_bmc if total_bmc else 0.0
    wc_frac = total_wc / total_fci if total_fci else 0.0
    maint_frac = maintenance / total_tci if total_tci else 0.0
    utility_avg = savings / energy_kwh if energy_kwh else 0.0

    max_year = max([len(e.get("flows") or []) - 1 for e in items] + [0])
    cf_rows = []
    cum = 0.0
    for y in range(max_year + 1):
        inv = -total_tci if y == 0 else 0.0
        ben = 0.0
        if y > 0:
            for e in items:
                life = e.get("plant_life") or 0
                if e.get("annual_benefit") is not None and y <= life:
                    ben += e["annual_benefit"]
        net = inv + ben
        cum += net
        cf_rows.append({"year": y, "investment": inv, "benefit": ben,
                        "net": net, "cumulative": cum})

    rate = items[0].get("discount_rate") or 0.10
    econ = (compute_economics(total_flows, total_tci, total_benefit, rate)
            if max_len else None)
    symbol = items[0].get("symbol", "$")
    currency = items[0].get("currency", "USD")

    cumulative = []
    run = 0.0
    for f in total_flows:
        run += f
        cumulative.append(run)

    sensitivity = None
    if econ:
        cap = SimpleNamespace(tci=total_tci)
        ope = SimpleNamespace(
            maintenance_cost=maintenance, annual_savings=savings,
            net_annual_benefit=total_benefit, annual_energy_kwh=energy_kwh,
            utility_cost_per_kwh=utility_avg)
        sensitivity = _build_sensitivity(
            capex=cap, opex=ope, plant_life=plant_life,
            discount_rate=rate, purchase_cost=total_purchase,
            bare_module_factor=bmf, contingency_fraction=cont_frac,
            working_capital_fraction=wc_frac,
            maintenance_fraction=maint_frac,
            annual_energy_kwh=energy_kwh,
            utility_cost_per_kwh=utility_avg)

    chart_data = {
        "currency": symbol,
        "capex_breakdown": {
            "labels": ["Purchase cost", "Installation", "Contingency", "Working capital"],
            "values": [total_purchase, total_bmc - total_purchase,
                       total_contingency, total_wc],
        },
        "opex_breakdown": {
            "labels": ["Maintenance", "Net annual benefit"],
            "values": [maintenance, max(total_benefit, 0.0)],
        },
        "cashflow": {
            "years": list(range(len(total_flows))),
            "net": total_flows,
            "cumulative": cumulative,
        },
        "npv_sensitivity": sensitivity["npv"] if sensitivity else None,
        "discount_sensitivity": sensitivity["discount"] if sensitivity else None,
        "irr": econ.irr if econ else None,
    }

    return render_template(
        "combined_results.html",
        items=items, econ=econ, symbol=symbol, currency=currency,
        plant_life=plant_life, rate=rate, msp=None,
        total_tci=total_tci, total_benefit=total_benefit,
        total_purchase=total_purchase, total_bmc=total_bmc,
        total_contingency=total_contingency, total_fci=total_fci,
        total_wc=total_wc,
        bmf=bmf, cont_frac=cont_frac, wc_frac=wc_frac, maint_frac=maint_frac,
        energy_kwh=energy_kwh, savings=savings, maintenance=maintenance,
        utility_avg=utility_avg,
        cf_rows=cf_rows, chart_data=chart_data,
        team=TEAM, project_id=session.get("project_id", ""))


_EDIT_META_KEYS = {"equipment", "mode", "equip_name", "calc_route", "_save_id"}


@app.route("/equipment-edit/<int:i>", methods=["GET", "POST"])
def equipment_edit(i):
    items = session.get("equipment_list", [])
    if i < 0 or i >= len(items):
        return redirect(url_for("equipment"))
    entry = items[i]
    stored = entry.get("form_data") or {}

    if request.method == "GET":
        fields = [(k, v) for k, v in stored.items() if k not in _EDIT_META_KEYS]
        meta = {k: stored.get(k, "") for k in _EDIT_META_KEYS}
        return render_template("equipment_edit.html", entry=entry, index=i,
                               fields=fields, meta=meta, error=None)

    updated = dict(stored)
    for k, v in request.form.items():
        if k not in {"_edit_index", "project_token"}:
            updated[k] = v
    fields = [(k, v) for k, v in updated.items() if k not in _EDIT_META_KEYS]
    meta = {k: updated.get(k, "") for k in _EDIT_META_KEYS}

    endpoint = entry.get("endpoint") or updated.get("calc_route")
    if not endpoint or not calculate_endpoint(app, endpoint):
        return render_template("equipment_edit.html", entry=entry, index=i,
                               fields=fields, meta=meta,
                               error="Cannot recalculate this equipment type."), 400

    try:
        with app.test_request_context(url_for(endpoint), method="POST",
                                      data=updated) as ctx:
            ctx.session.update(dict(session))
            app.view_functions[endpoint]()
        session["equipment_list"] = ctx.session.get(
            "equipment_list", session.get("equipment_list", []))
        session.modified = True
        return redirect(url_for("combined_results"))
    except Exception as e:
        return render_template("equipment_edit.html", entry=entry, index=i,
                               fields=fields, meta=meta, error=str(e)), 400


@app.route("/equipment-result/<int:i>")
def equipment_result(i):
    items = session.get("equipment_list", [])
    if i < 0 or i >= len(items):
        return redirect(url_for("equipment"))
    entry = items[i]
    form_data = entry.get("form_data") or {}
    endpoint = entry.get("endpoint") or form_data.get("calc_route")
    if not endpoint or not calculate_endpoint(app, endpoint):
        return redirect(url_for("equipment_edit", i=i))
    try:
        with app.test_request_context(url_for(endpoint), method="POST",
                                      data=form_data) as ctx:
            ctx.session.update(dict(session))
            ctx.session["equipment_list"] = copy.deepcopy(
                session.get("equipment_list", []))
            return app.view_functions[endpoint]()
    except Exception:
        return redirect(url_for("equipment_edit", i=i))


hosted_plant_specs = register_master_projects(app)


if __name__ == "__main__":
    app.run(debug=True, port=5000)

