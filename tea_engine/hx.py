"""Heat-exchanger thermal sizing and costing helpers for SAMAVESH."""
import math

# ---------------------------------------------------------------------------
# Thermal basics
# ---------------------------------------------------------------------------

def lmtd(dT1, dT2):
    """Log-mean temperature difference for a countercurrent exchanger."""
    if dT1 <= 0 or dT2 <= 0:
        raise ValueError("Both terminal temperature differences must be positive.")
    if abs(dT1 - dT2) < 1e-9:
        return dT1
    return (dT1 - dT2) / math.log(dT1 / dT2)


def required_area(q_kw, u_w_m2k, f_factor, dtlm):
    """A = Q / (U * F * dT_lm)  — area in m^2."""
    return q_kw * 1000.0 / (u_w_m2k * f_factor * dtlm)


# Typical overall U values (W/m2/K) used when the user does not supply one.
U_DEFAULT_W_M2K = {
    "Shell and Tube": 800.0,
    "Double Pipe": 700.0,
    "Plate HX": 3000.0,
    "Air Cooler": 60.0,
    "Heater": 500.0,
    "Cooler": 800.0,
}

# Purchase-cost correlation:  C = a * A^b  (A in m^2, C in USD)
# Order-of-magnitude correlation consistent with Towler & Sinnott style
# bare-module pricing for shell-and-tube class exchangers.
COST_CORRELATION = {
    "Shell and Tube": (6000.0, 0.65),
    "Double Pipe": (3500.0, 0.80),
    "Plate HX": (8000.0, 0.70),
    "Air Cooler": (15000.0, 0.60),
    "Heater": (6000.0, 0.65),
    "Cooler": (6000.0, 0.65),
}

MATERIAL_FACTORS = {
    "Carbon Steel": 1.00,
    "SS304": 1.35,
    "SS316": 1.55,
}

HX_SUBTYPES = ["Shell and Tube", "Double Pipe", "Plate HX", "Air Cooler", "Heater", "Cooler"]


def estimate_purchase_cost(area_m2, subtype, material_factor=1.0, pressure_factor=1.0):
    a, b = COST_CORRELATION.get(subtype, COST_CORRELATION["Shell and Tube"])
    area = max(float(area_m2), 0.5)
    return a * (area ** b) * float(material_factor) * float(pressure_factor)


def material_factor(material):
    return MATERIAL_FACTORS.get(material, 1.0)


# ---------------------------------------------------------------------------
# Detailed thermal design (Kern method, simplified)
# ---------------------------------------------------------------------------

def _re_pr(m_dot, rho, cp, mu, k, di, flow_area):
    """Return (Re, Pr, velocity) for flow through `flow_area` (m^2)."""
    v = m_dot / (rho * flow_area)
    re = rho * v * di / mu
    pr = cp * mu / k
    return re, pr, v


def tube_side_h(m_dot, rho, cp, mu, k, d_i, n_tubes, n_passes, tube_length):
    """Dittus-Boelter for tube-side flow. SI units throughout.

    cp: J/kg/K, mu: Pa.s, k: W/m/K
    Returns dict(ht, re, pr, v, dp)."""
    flow_area = (n_tubes / n_passes) * math.pi / 4.0 * d_i ** 2
    re, pr, v = _re_pr(m_dot, rho, cp, mu, k, d_i, flow_area)
    if re < 2300.0:
        # Laminar fallback (Sieder-Tate style)
        nu = 1.86 * (re * pr * d_i / tube_length) ** (1.0 / 3.0)
    else:
        nu = 0.023 * re ** 0.8 * pr ** 0.4
    ht = nu * k / d_i
    # Blasius friction factor for turbulent flow
    f = 0.3164 * re ** -0.25 if re > 0 else 0.0
    dp = 4.0 * f * (tube_length / d_i) * rho * v * v / 2.0 * n_passes
    return {"ht": ht, "re": re, "pr": pr, "v": v, "dp": dp}


def _equivalent_diameter(pitch, d_o, layout):
    """Kern equivalent diameter for the shell-side flow area."""
    if layout.lower().startswith("square"):
        return 4.0 * (pitch ** 2 - math.pi * d_o ** 2 / 4.0) / (math.pi * d_o)
    # 30-degree triangular pitch (default)
    cell = math.sqrt(3.0) / 4.0 * pitch ** 2
    return 4.0 * (cell - math.pi * d_o ** 2 / 8.0) / (math.pi * d_o / 2.0)


def shell_side_h(m_dot, rho, cp, mu, k, d_shell, d_o, pitch, layout,
                 baffle_spacing, tube_length):
    """Kern-method shell-side coefficient (j-factor correlation).

    Returns dict(ho, re, pr, gs, dp)."""
    de = _equivalent_diameter(pitch, d_o, layout)
    clearance = pitch - d_o
    # Cross-flow area at the shell centreline (Kern)
    a_s = d_shell * clearance * baffle_spacing / (pitch * d_shell)
    gs = m_dot / a_s
    re = de * gs / mu
    pr = cp * mu / k
    if re < 10.0:
        jh = 1.2 * re ** -0.318  # creeping / very low Re
    elif re < 100.0:
        jh = 1.2 * re ** -0.318 if re <= 100 else 0.36 * re ** -0.55
    elif re < 1000.0:
        jh = 0.49 * re ** -0.33
    else:
        jh = 0.36 * re ** -0.55
    ho = jh * re * pr ** (1.0 / 3.0) * k / de
    # Drew-Koo-McAdams friction factor for shell side
    fs = 0.007 * (pitch / d_o) ** 0.15 * re ** (-0.3) if re > 0 else 0.0
    n_cross = max(tube_length / (2.0 * baffle_spacing), 1.0)
    dp = 4.0 * fs * gs ** 2 * d_shell * n_cross / (2.0 * rho * de)
    return {"ho": ho, "re": re, "pr": pr, "gs": gs, "dp": dp}


def overall_u(h_o, h_t, d_o, d_i, r_fouling, k_wall):
    """Overall coefficient on the outside-tube-area basis (W/m2/K)."""
    r_wall = d_o * math.log(d_o / d_i) / (2.0 * k_wall)
    inv_u = (1.0 / h_o + r_fouling + r_wall
             + (d_o / d_i) * (r_fouling + 1.0 / h_t))
    return 1.0 / inv_u


def pumping_power(dp_pa, m_dot, rho, eta=0.70):
    """Hydraulic power in kW: P = dP * (m_dot/rho) / eta."""
    if rho <= 0:
        return 0.0
    return dp_pa * (m_dot / rho) / eta / 1000.0
