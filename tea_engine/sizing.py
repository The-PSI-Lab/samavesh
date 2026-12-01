from math import isfinite, log1p


def counterflow_area(duty_kw, overall_u, hot_in, hot_out, cold_in, cold_out):
    """Steady-state, single-phase counterflow area from an externally defined duty and U."""
    values = (duty_kw, overall_u, hot_in, hot_out, cold_in, cold_out)
    if not all(isfinite(value) for value in values) or duty_kw <= 0 or overall_u <= 0:
        raise ValueError("Enter finite values with positive duty and overall U.")
    if min(hot_in, hot_out, cold_in, cold_out) <= -273.15:
        raise ValueError("Temperatures must be above absolute zero.")
    if hot_in <= hot_out or cold_out <= cold_in:
        raise ValueError("For single-phase screening the hot stream cools and the cold stream warms.")
    low, high = sorted((hot_in - cold_out, hot_out - cold_in))
    if low <= 0:
        raise ValueError("Both counterflow terminal temperature differences must be positive.")
    difference = high - low
    lmtd = difference / log1p(difference / low) if difference else low
    conductance = overall_u * lmtd
    if not isfinite(conductance) or conductance <= 0:
        raise ValueError("Screening temperature difference or conductance is out of range.")
    area = duty_kw * 1000 / conductance
    if not isfinite(area) or area <= 0:
        raise ValueError("Screening area is out of range.")
    return lmtd, area
