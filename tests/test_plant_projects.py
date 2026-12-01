import copy
import json
import tempfile
import unittest
from pathlib import Path

from app import app
from tea_engine import plant, units
from tea_engine.economics import npv_at_rate
from tea_engine.opex import UtilityLoad, compute_opex
from tea_engine.validation import REQUIRED, compare
from tea_engine.valve import valve_power


FIXTURE = Path(__file__).resolve().parents[1] / "validation" / "synthetic_pilots.json"


class PlantTests(unittest.TestCase):
    def setUp(self):
        self.pilots = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.data = self.pilots["pilot_c"]

    def test_pilots_a_and_b_match_independent_results(self):
        pump = self.pilots["pilot_a"]
        flow = units.flow_rate_to_m3_s(pump["flow_m3_h"], "m3/h")
        power = valve_power(flow, pump["pressure_drop_kpa"] * 1000, pump["pump_efficiency"],
                            pump["motor_efficiency"])
        self.assertAlmostEqual(power.electrical_kw, pump["expected"]["electrical_kw"])
        annual = power.electrical_kw * pump["operating_hours"] * pump["tariff_per_kwh"]
        self.assertAlmostEqual(annual, pump["expected"]["annual_utility_inr"])
        improvement = self.pilots["pilot_b"]
        loads = [UtilityLoad("Electricity", improvement["proposed_kw"], improvement["tariff_per_kwh"],
                             baseline_kw=improvement["baseline_kw"])]
        operating = compute_opex(loads, improvement["hours"], improvement["investment"], 0,
                                 project_basis="brownfield", baseline_maintenance=0)
        self.assertEqual(operating.annual_cash, improvement["expected"]["savings"])
        flows = [-improvement["investment"]] + [operating.annual_cash] * improvement["years"]
        self.assertAlmostEqual(npv_at_rate(improvement["discount"], flows), improvement["expected"]["npv"])

    def test_pilot_c_capital_opex_and_finance_reconcile(self):
        result = plant.estimate(self.data)
        expected = self.pilots["pilot_c_expected"]
        self.assertEqual(result["boundaries"], {"ISBL": 412000, "OSBL": 50000})
        self.assertAlmostEqual(result["capex"]["total"], expected["tci"])
        self.assertAlmostEqual(result["opex"], expected["opex"])
        self.assertAlmostEqual(result["unit_opex"], expected["unit_opex"])
        finance = result["finance"]
        for row, cash in zip(finance["rows"], [-543200] + [150000] * 4 + [185000], strict=True):
            self.assertAlmostEqual(row["cash"], cash)
        self.assertAlmostEqual(finance["npv"], expected["npv"])
        self.assertAlmostEqual(finance["sensitivity"][2]["npv"], finance["npv"])
        self.data["finance"]["product_price"] = finance["minimum_price"]
        self.assertAlmostEqual(plant.estimate(self.data)["finance"]["npv"], 0, places=6)

    def test_packaged_installation_overlap_and_shared_scope_duplicates(self):
        self.data["equipment"][0]["scope"] = "installed package"
        with self.assertRaisesRegex(ValueError, "overlaps"):
            plant.estimate(self.data)
        self.data["equipment"][0]["scope"] = "purchase only"
        self.data["operating"].append(copy.deepcopy(self.data["operating"][1]))
        with self.assertRaisesRegex(ValueError, "scope ID"):
            plant.estimate(self.data)

    def test_source_normalization_requires_provenance(self):
        item = self.data["equipment"][0]
        item.update(source_currency="EUR", source_year=2024, fx=90, escalation=1.1)
        with self.assertRaisesRegex(ValueError, "document the adjustment"):
            plant.estimate(self.data)
        item["adjustment_basis"] = "Synthetic FX 90 INR/EUR and synthetic 2024–2026 index ratio 1.1"
        self.assertAlmostEqual(plant.estimate(self.data)["equipment"][0]["extended"], 19800000)

    def test_utilization_tax_timing_and_brownfield_basis(self):
        self.data["finance"].update(utilization=.5, construction=2, tax=.25, depreciable_capital=100000)
        result = plant.estimate(self.data)
        self.assertEqual(result["production"], 50)
        self.assertEqual(result["opex"], 163500)
        rows = result["finance"]["rows"]
        self.assertAlmostEqual(rows[0]["cash"], -254100)
        self.assertAlmostEqual(rows[1]["cash"], -289100)
        self.assertAlmostEqual(rows[2]["tax"], (200000 - 163500 - 20000) * .25)
        self.assertEqual(rows[-1]["working"], 35000)
        self.data["basis"]["basis"] = "brownfield"
        self.assertIsNone(plant.estimate(self.data)["finance"])
        for line in self.data["operating"]:
            line["baseline_quantity"] = 0
        self.assertEqual(plant.estimate(self.data)["baseline_opex"], 0)
        self.assertIsNone(plant.estimate(self.data)["finance"]["break_even"])


class ProjectRoutes(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        original = {key: app.config.get(key) for key in ("LOCAL_PROJECTS", "PROJECT_DB", "TESTING")}
        app.config.update(LOCAL_PROJECTS=True, PROJECT_DB=Path(self.directory.name) / "test.sqlite3", TESTING=True)
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(app.config.update, original)
        self.client = app.test_client()
        self.token = app.extensions["local_projects_token"]

    def test_demo_edit_history_and_report_use_same_snapshot(self):
        self.assertEqual(self.client.get("/projects/").status_code, 200)
        self.assertEqual(self.client.get("/net-capex").location, "/projects/")
        self.assertEqual(self.client.post("/projects/demo").status_code, 400)
        demo = self.client.post("/projects/demo", data={"token": self.token})
        self.assertEqual(demo.status_code, 303)
        project = demo.location
        current = self.client.get(project)
        self.assertEqual(current.status_code, 200)
        self.assertIn(b"47,150.26", current.data)
        report = self.client.get(project + "/revisions/1/report")
        self.assertIn("attachment;", report.headers["Content-Disposition"])
        self.assertIn(b"47,150.26", report.data)
        self.assertIn(b"Synthetic demonstration", report.data)
        edit = dict(token=self.token, revision=1, group="capital", line_id="new", category="Buildings",
                    boundary="OSBL", amount=1000, source="Synthetic separate scope")
        self.assertEqual(self.client.post(project, data=edit).status_code, 303)
        self.assertEqual(self.client.post(project, data=edit).status_code, 409)
        self.assertNotIn(b"47,150.26", self.client.get(project).data)
        self.assertIn(b"47,150.26", self.client.get(project + "/revisions/1/report").data)

    def test_real_entry_flow_creates_revision_and_accepts_normalized_equipment(self):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))["pilot_c"]
        response = self.client.post("/projects/", data=data["basis"] | {"token": self.token})
        self.assertEqual(response.status_code, 303)
        action = {"token": self.token, "revision": 1, "group": "equipment"}
        self.assertEqual(self.client.post(response.location, data=data["equipment"][0] | action).status_code, 303)
        self.assertIn(b"200,000.00", self.client.get(response.location).data)

    def test_workspace_refuses_external_requests(self):
        self.assertEqual(self.client.get("/projects/", base_url="http://external.example").status_code, 404)
        self.assertEqual(self.client.get("/projects/", environ_overrides={"REMOTE_ADDR": "203.0.113.8"}).status_code, 404)


class ValidationChecks(unittest.TestCase):
    def test_normalized_independence_and_deviations(self):
        record = dict.fromkeys(REQUIRED, "synthetic example")
        record.update(dataset_kind="synthetic", split="validation", metric="utility use",
                      unit="kWh", predicted=105, observed=100)
        self.assertEqual(compare([record])[0]["absolute_percent"], 5)
        self.assertIsNone(compare([record | {"observed": 0}])[0]["absolute_percent"])
        with self.assertRaisesRegex(ValueError, "both splits"):
            compare([record, record | {"split": "calibration"}])
        with self.assertRaisesRegex(ValueError, "Align"):
            compare([record | {"observation_basis": "different year"}])
