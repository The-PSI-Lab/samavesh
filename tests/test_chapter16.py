import os
from pathlib import Path

import pytest

from tea_engine.equipment_costs import calculate_equipment, load_models


@pytest.fixture(scope="module")
def models():
    default = Path(__file__).resolve().parents[1] / "instance" / "chapter16.json"
    local = load_models(os.getenv("SAMAVESH_CHAPTER16_DATA", default))
    if not local:
        pytest.skip("Local Chapter 16 coefficient data is required")
    return local


PROJECT = dict(currency="USD", cost_year=2017, cepei=562.1, operating_hours=8000)
EJECTOR = dict(tag_id="V-1", cost_basis="chapter16", pump_type="Single-Stage Steam-Jet Ejector",
               pump_material="Carbon Steel", bare_module_factor=2.2, suction_torr=150,
               suction_mass_lb_h=480)


def test_ejector_reference_case(models):
    result = calculate_equipment("pump", EJECTOR, PROJECT, models)
    assert result["purchase_cost"] == pytest.approx(3058.516275, abs=.001)
    assert result["installed_cost"] == pytest.approx(6728.735805, abs=.001)
    assert result["metadata"]["target_index"] == 562.1


@pytest.mark.parametrize("flow,accepted", [(49.999, False), (50, True), (350, True), (350.001, False), (1250, False)])
def test_liquid_ring_bounds(models, flow, accepted):
    inputs = EJECTOR | dict(pump_type="Liquid Ring Vacuum Pump", pump_material="SS304",
                           suction_torr=50, suction_acfm=flow)
    if accepted:
        assert calculate_equipment("pump", inputs, PROJECT, models)["purchase_cost"] > 0
    else:
        with pytest.raises(ValueError, match="50 to 350"):
            calculate_equipment("pump", inputs, PROJECT, models)


@pytest.mark.parametrize("change,error", [
    ({"suction_mass_lb_h": ""}, "suction mass"),
    ({"suction_torr": ""}, "suction torr"),
    ({"pump_material": "Carbon Fiber"}, "no verified factor"),
])
def test_missing_or_unsupported_chapter16_input(models, change, error):
    with pytest.raises(ValueError, match=error):
        calculate_equipment("pump", EJECTOR | change, PROJECT, models)


def test_unsupported_category_requires_alternative():
    with pytest.raises(ValueError, match="manual or vendor"):
        calculate_equipment("valve", EJECTOR, PROJECT, {})
