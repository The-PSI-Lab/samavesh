import csv
import json
import re
import unittest
from decimal import Decimal
from pathlib import Path

from flask import template_rendered

from app import app
from tea_engine import units
from tea_engine.economics import compute_economics, npv_at_rate
from tea_engine.valve import valve_power


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "08-quality" / "EQUIPMENT_VALIDATION_CASES.csv"
COMMON = {
    "purchase_cost": 100000, "bare_module_factor": 2, "contingency_pct": 10,
    "working_capital_pct": 15, "maintenance_pct": 5, "plant_life": 5,
    "discount_rate": 10, "operating_hours": 1000, "currency": "INR",
    "utility_cost": 2, "utility_cost_unit": "$/kWh", "power_basis": "electrical",
}
CORRECTED_INPUTS = {
    "EQV-02": {"utility_cost": 3, "cooling_cost": 0.5},
    "EQV-04": {"auxiliary_kw": 0},
    "EQV-06": {"motor_efficiency": 100},
    "EQV-07": {"auxiliary_kw": 0},
    "EQV-09": {"auxiliary_kw": 30},
    "EQV-10": {"auxiliary_kw": 5},
    "EQV-14": {"auxiliary_kw": 2},
    "EQV-15": {"auxiliary_kw": 8},
}
ANNUITY_AT_10_PERCENT = sum(Decimal("1.1") ** -year for year in range(1, 6))


def cases():
    with FIXTURES.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def corrected_form(row):
    overrides = dict(pair.split("=", 1) for pair in row["route_overrides"].split(";") if pair)
    return COMMON | overrides | CORRECTED_INPUTS.get(row["case_id"], {})


class HistoricalCharacterization(unittest.TestCase):
    def test_archived_defective_outputs_reconcile_without_calling_current_routes(self):
        # This checks the historical evidence, not the production expectation.
        for row in cases():
            with self.subTest(case=row["case_id"]):
                credited = Decimal(row["baseline_kw"]) * 1000 * 2
                net = credited - 12650
                self.assertEqual(credited, Decimal(row["baseline_credited_cu_per_year"]))
                self.assertEqual(net, Decimal(row["baseline_net_benefit_cu_per_year"]))
                npv = -253000 + net * ANNUITY_AT_10_PERCENT
                self.assertEqual(npv.quantize(Decimal(".01")), Decimal(row["baseline_npv_cu"]))


@unittest.skip("Sprint 4 retired standalone equipment finance and sizing routes; project tests cover active costing.")
class EquipmentAcceptance(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.context = {}

    def capture(self, sender, template, context, **extra):
        self.context = context

    def post(self, route, data):
        self.context = {}
        with template_rendered.connected_to(self.capture, app):
            return self.client.post(route, data=data)

    def test_all_18_equipment_routes_reconcile_corrected_economics(self):
        rows = cases()
        self.assertEqual(18, len({row["post_route"] for row in rows}))
        for row in rows:
            with self.subTest(case=row["case_id"], route=row["post_route"]):
                response = self.post(row["post_route"], corrected_form(row))
                self.assertEqual(200, response.status_code, response.get_data(as_text=True)[:200])
                context = self.context
                capex, opex, econ = (context[key] for key in ("capex", "opex", "econ"))
                self.assertEqual((200000, 220000, 33000, 253000),
                                 (capex.bare_module_cost, capex.fci, capex.working_capital, capex.tci))
                expected_cost = float(row["proposed_gross_utility_cu_per_year"])
                expected_cash = float(row["proposed_net_annual_cash_cu"])
                self.assertAlmostEqual(expected_cost, opex.purchased_utility_cost, places=5)
                self.assertAlmostEqual(expected_cost, opex.net_utility_expenditure, places=5)
                self.assertAlmostEqual(expected_cash, opex.annual_cash, places=5)
                self.assertIsNone(opex.avoided_utility_cost)
                self.assertAlmostEqual(float(row["proposed_npv_cu"]), econ.npv, delta=0.005001)
                self.assertIsNone(econ.irr)
                self.assertIsNone(econ.simple_payback_years)
                self.assertIsNone(econ.discounted_payback_years)

                html = response.get_data(as_text=True)
                self.assertIn(f"-₹{abs(econ.npv):,.2f}", html)
                chart_json = re.search(r'<script id="tea-data"[^>]*>(.*?)</script>', html, re.S)
                chart = json.loads(chart_json.group(1))
                self.assertEqual(context["chart_data"], chart)
                self.assertAlmostEqual(sum(chart["capex_breakdown"]["values"]), capex.tci)
                self.assertAlmostEqual(sum(chart["opex_breakdown"]["values"]), expected_cash, places=5)
                for actual, expected in zip(chart["cashflow"]["net"], [-253000] + [expected_cash] * 5, strict=True):
                    self.assertAlmostEqual(actual, expected, places=5)
                self.assertAlmostEqual(chart["cashflow"]["cumulative"][-1], -253000 + expected_cash * 5, places=5)
                for driver in ("purchase", "utility"):
                    self.assertAlmostEqual(chart["npv_sensitivity"][driver][5], econ.npv)
                if expected_cost:
                    self.assertLess(chart["npv_sensitivity"]["utility"][-1], econ.npv)

    def test_shared_invalid_inputs_are_rejected_on_every_route(self):
        for row in cases():
            with self.subTest(case=row["case_id"]):
                response = self.post(row["post_route"], corrected_form(row) | {"operating_hours": "nan"})
                self.assertEqual(422, response.status_code)
                self.assertIn("operating_hours", response.json["error"])

    def test_forms_and_unrelated_public_views_remain_available(self):
        catalog = self.client.get("/equipment").get_data(as_text=True)
        paths = set(re.findall(r'href="(/analysis/[^"]+)"', catalog))
        self.assertEqual(18, len(paths))
        for path in sorted(paths):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertEqual(200, page.status_code)
                self.assertIn(b'name="project_basis"', page.data)
                self.assertNotIn(b'value="$/lb steam"', page.data)
        for path in ("/", "/team", "/plant-specs", "/material-balance", "/net-capex"):
            with self.subTest(path=path):
                self.assertEqual(200, self.client.get(path).status_code)
        self.assertEqual(200, self.client.post("/calculate-purchase", data={
            "purchase_cost_manual": 200, "bare_module_factor": 2,
        }).status_code)

    def test_brownfield_separates_recovery_export_and_avoided_purchases(self):
        form = COMMON | {
            "project_basis": "brownfield", "power": 20, "power_unit": "kW",
            "utility_baseline_kw": 100, "baseline_maintenance": 15000,
            "utility_recovered_kw": 12, "utility_export_kw": 5,
            "utility_export_rate": 0.5, "utility_baseline_export_kw": 2,
        }
        response = self.post("/calculate-pump", form)
        self.assertEqual(200, response.status_code)
        opex, econ = self.context["opex"], self.context["econ"]
        self.assertEqual((20000, 100000, 80000, 12000, 5000),
                         (opex.utilities[0].purchased_kwh, opex.utilities[0].baseline_kwh,
                          opex.utilities[0].avoided_kwh, opex.utilities[0].recovered_kwh,
                          opex.utilities[0].export_kwh))
        self.assertEqual((40000, 2500, 37500, 214000, -163850, 163850),
                         (opex.purchased_utility_cost, opex.export_revenue, opex.net_utility_expenditure,
                          opex.baseline_operating_expenditure, opex.incremental_operating_cost, opex.annual_cash))
        expected_npv = -253000 + 163850 * ANNUITY_AT_10_PERCENT
        self.assertAlmostEqual(float(expected_npv), econ.npv)
        self.assertAlmostEqual(0, -253000 + sum(163850 / (1 + econ.irr) ** t for t in range(1, 6)), places=7)
        self.assertAlmostEqual(253000 / 163850, econ.simple_payback_years)
        self.assertAlmostEqual(1 + (253000 - 163850 / 1.1) / (163850 / 1.21),
                               econ.discounted_payback_years)
        self.assertGreater(self.context["chart_data"]["npv_sensitivity"]["utility"][-1], econ.npv)
        self.assertIn(b"Annual operating savings", response.data)

    def test_same_baseline_has_no_gain_and_higher_use_is_negative(self):
        form = COMMON | {"project_basis": "brownfield", "power": 20,
                         "utility_baseline_kw": 20, "baseline_maintenance": 12650}
        self.assertEqual(200, self.post("/calculate-pump", form).status_code)
        self.assertEqual(0, self.context["opex"].annual_cash)
        self.assertEqual(-253000, self.context["econ"].npv)
        self.assertEqual(200, self.post("/calculate-pump", form | {"utility_baseline_kw": 10}).status_code)
        self.assertEqual(-20000, self.context["opex"].annual_cash)

    def test_missing_inputs_produce_unavailable_metrics(self):
        for route, overrides in (
            ("/calculate-adsorber", {}),
            ("/calculate-pump", {"power": 20, "utility_cost": ""}),
            ("/calculate-pump", {"power": 20, "power_basis": "shaft"}),
            ("/calculate-pump", {"power": 20, "project_basis": "brownfield"}),
            ("/calculate-pump", {"power": 20, "utility_export_kw": 5}),
            ("/calculate-distillation", {"reboiler_duty": 10, "condenser_duty": 10}),
        ):
            with self.subTest(route=route, inputs=overrides):
                response = self.post(route, COMMON | overrides)
                self.assertEqual(200, response.status_code)
                self.assertIsNone(self.context["econ"])
                self.assertEqual([], self.context["rows"])
                self.assertIn(b"Financial metrics and cash flow are unavailable", response.data)
                self.assertNotIn(b'id="chart-npv-sens"', response.data)

    def test_greenfield_export_is_revenue_even_with_no_purchases(self):
        response = self.post("/calculate-pump", COMMON | {
            "power": 0, "utility_cost": "", "utility_export_kw": 25,
            "utility_export_rate": 2, "utility_recovered_kw": 5,
        })
        self.assertEqual(200, response.status_code)
        self.assertEqual(50000, self.context["opex"].export_revenue)
        self.assertEqual(37350, self.context["opex"].annual_cash)
        self.assertIsNone(self.context["opex"].avoided_utility_cost)

    def test_valve_mass_and_volume_match_with_density_and_efficiencies(self):
        form = COMMON | {"pressure_drop": 100, "pressure_drop_unit": "kPa",
                         "pump_efficiency": 80, "motor_efficiency": 80}
        for overrides in (
            {"flow_rate": 36, "flow_rate_unit": "m3/h"},
            {"flow_rate": 28800, "flow_rate_unit": "kg/h", "liquid_density": 800},
        ):
            with self.subTest(inputs=overrides):
                self.assertEqual(200, self.post("/calculate-valve", form | overrides).status_code)
                design = self.context["design"]
                self.assertAlmostEqual(design["Liquid volumetric flow (m³/s)"], .01)
                self.assertAlmostEqual(design["Hydraulic power (kW)"], 1)
                self.assertAlmostEqual(design["Pump shaft power (kW)"], 1.25)
                self.assertAlmostEqual(design["Electrical input power (kW)"], 1.5625)
                self.assertAlmostEqual(self.context["opex"].purchased_utility_cost, 3125)
        self.assertAlmostEqual(1000 / self.context["design"]["Pump shaft power (kW)"], 800)

    def test_valve_shaft_only_is_visible_without_costing_and_zero_is_explicit(self):
        form = COMMON | {"flow_rate": 36, "flow_rate_unit": "m3/h", "pressure_drop": 1,
                         "pressure_drop_unit": "bar", "pump_efficiency": 80}
        self.assertEqual(200, self.post("/calculate-valve", form).status_code)
        self.assertEqual(1.25, self.context["design"]["Pump shaft power (kW)"])
        self.assertIsNone(self.context["econ"])
        self.assertEqual(200, self.post("/calculate-valve", form | {"pressure_drop": 0}).status_code)
        self.assertEqual(0, self.context["opex"].purchased_utility_cost)

    def test_invalid_units_and_boundaries(self):
        scenarios = [
            ("/calculate-pump", {"power": -1}, "power"),
            ("/calculate-pump", {"power": 1, "power_basis": ""}, "entered power"),
            ("/calculate-pump", {"power": 1, "power_unit": "kg/h"}, "power_unit"),
            ("/calculate-pump", {"utility_cost": 2, "utility_cost_unit": "$/lb steam"}, "utility_cost_unit"),
            ("/calculate-pump", {"plant_life": 1.5}, "plant_life"),
            ("/calculate-pump", {"plant_life": 101}, "plant_life"),
            ("/calculate-pump", {"operating_hours": 8785}, "operating_hours"),
            ("/calculate-pump", {"discount_rate": -100}, "discount_rate"),
            ("/calculate-pump", {"purchase_cost": "1e999"}, "purchase_cost"),
            ("/calculate-pump", {"power": "1e308", "power_unit": "W"}, "out of range"),
            ("/calculate-pump", {"currency": "XYZ"}, "currency"),
            ("/calculate-pump", {"utility_baseline_kw": 20}, "brownfield"),
            ("/calculate-pump", {"power": 10, "power_basis": "shaft", "drive_efficiency": 0}, "drive_efficiency"),
            ("/calculate", {"design_temp": -300}, "absolute zero"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1}, "pump efficiency"),
            ("/calculate-valve", {"flow_rate": 1}, "both liquid flow"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1, "flow_rate_unit": "kg/h"}, "density"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1, "pump_efficiency": 0}, "pump_efficiency"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1, "motor_efficiency": 200}, "motor_efficiency"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1, "pressure_drop_unit": "psia"}, "pressure_drop_unit"),
            ("/calculate-valve", {"flow_rate": 1, "pressure_drop": 1, "flow_rate_unit": ""}, "select both"),
        ]
        for route, overrides, message in scenarios:
            with self.subTest(route=route, inputs=overrides):
                units_for_valve = {"flow_rate_unit": "m3/h", "pressure_drop_unit": "bar"} if route.endswith("valve") else {}
                response = self.post(route, COMMON | units_for_valve | overrides)
                self.assertEqual(422, response.status_code)
                self.assertIn(message.lower(), response.json["error"].lower())

    def test_converted_fields_and_tariffs(self):
        self.assertEqual(200, self.post("/calculate-pump", COMMON | {
            "power": 8, "power_basis": "shaft", "drive_efficiency": 80,
            "utility_cost": 2000, "utility_cost_unit": "$/MWh",
        }).status_code)
        self.assertEqual(20000, self.context["opex"].purchased_utility_cost)
        self.assertEqual(200, self.post("/calculate-filter", COMMON | {
            "filter_area": 100, "area_unit": "ft²", "auxiliary_kw": 0,
        }).status_code)
        self.assertAlmostEqual(self.context["design"]["Filter area (m²)"], 9.290304)

    def test_counterflow_area_is_separate_from_purchased_duty(self):
        data = COMMON | dict(heat_duty=10, sizing_duty_kw=80, overall_u=500,
                             hot_in=120, hot_out=90, cold_in=40, cold_out=70)
        self.assertEqual(200, self.post("/calculate", data).status_code)
        self.assertEqual(50, self.context["design"]["Counterflow LMTD (K)"])
        self.assertAlmostEqual(3.2, self.context["design"]["Screening heat-transfer area (m²)"])
        self.assertEqual(20000, self.context["opex"].purchased_utility_cost)
        self.assertEqual(422, self.post("/calculate", data | {"cold_out": 125}).status_code)
        self.assertEqual(422, self.post("/calculate", data | {"overall_u": ""}).status_code)


class UnitsAndFinance(unittest.TestCase):
    def test_dimension_and_si_reference_cases(self):
        self.assertAlmostEqual(0.01, units.flow_rate_to_m3_s(28800, "kg/h", 800))
        self.assertAlmostEqual(0.001, units.flow_rate_to_m3_s(60, "L/min"))
        self.assertAlmostEqual(0.003785411784 / 60, units.flow_rate_to_m3_s(1, "gal/min"))
        self.assertAlmostEqual(1000, units.to_pascal(1, "kPa"))
        self.assertAlmostEqual(273.15, units.to_kelvin(32, "degF"))
        self.assertAlmostEqual(7.2, units.utility_cost_to_per_kwh(2000, "$/GJ"))
        with self.assertRaises(ValueError):
            units.flow_rate_to_m3_s(10, "lb/h")
        with self.assertRaises(ValueError):
            valve_power(.01, 100000, 1.01)

    def test_undefined_metrics_and_zero_irr(self):
        result = compute_economics([-100, 100], 100, 100, 0)
        self.assertEqual((0, 0, 1, 1), (result.npv, result.irr, result.simple_payback_years,
                                         result.discounted_payback_years))
        self.assertIsNone(compute_economics([-100, 230, -132], 100, 230, .10).irr)
        self.assertIsNone(compute_economics([0, 100], 0, 100, .10).simple_payback_years)
        self.assertIsNone(compute_economics([-100, 50], 100, 50, .10).simple_payback_years)
        self.assertIsNone(compute_economics([-100, -20], 100, -20, .10).discounted_payback_years)
        for rate in (float("nan"), float("inf"), -1):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                npv_at_rate(rate, [-100, 50])


if __name__ == "__main__":
    unittest.main()
