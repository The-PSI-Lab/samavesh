from dataclasses import dataclass
from math import isfinite
from typing import Optional


@dataclass(frozen=True)
class ValvePower:
    hydraulic_kw: Optional[float]
    shaft_kw: Optional[float]
    electrical_kw: Optional[float]


def valve_power(flow_m3_s, pressure_drop_pa, pump_efficiency=None, motor_efficiency=None):
    """Estimate attributable liquid pumping load from valve pressure loss."""
    for name, value in (("Flow", flow_m3_s), ("Pressure drop", pressure_drop_pa)):
        if not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and nonnegative.")
    for name, value in (("Pump", pump_efficiency), ("Motor", motor_efficiency)):
        if value is not None and not 0 < value <= 1:
            raise ValueError(f"{name} efficiency must be greater than 0% and at most 100%.")

    hydraulic = flow_m3_s * pressure_drop_pa / 1000
    if hydraulic == 0:
        return ValvePower(0.0, 0.0, 0.0)
    if pump_efficiency is None:
        raise ValueError("Enter pump efficiency for a positive valve pumping load.")
    shaft = hydraulic / pump_efficiency
    electrical = None if motor_efficiency is None else shaft / motor_efficiency
    if not isfinite(shaft) or (electrical is not None and not isfinite(electrical)):
        raise ValueError("Calculated valve power is out of range.")
    return ValvePower(hydraulic, shaft, electrical)
