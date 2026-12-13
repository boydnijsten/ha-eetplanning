"""Large dashboard fixture and shared frontend request checks, without a live HA server."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("model", ROOT / "custom_components/eetplanning/model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def large_dashboard():
    today = "2026-12-13"
    data = model.migrate(model.empty())
    data["recipes"] = {f"r{i}": {"name": f"Recept {i}", "ingredients": ["Rijst"]} for i in range(300)}
    data["products"] = {f"p{i}": {"name": f"Product {i}", "package_size": 500, "unit": "g"} for i in range(500)}
    data = model.change(data, "set_plan", {"entries": [{"date": today, "recipe_id": "r3"}]}, today)
    return model.snapshot(data, today), model.snapshot(data, today, compact=True)


class DashboardTests(unittest.TestCase):
    def test_summary_excludes_catalogs_and_week_ingredients(self):
        full, small = large_dashboard()
        self.assertEqual(full["today"], small["today"])
        self.assertEqual(full["tomorrow"], small["tomorrow"])
        self.assertEqual(full["expiring"], small["expiring"])
        self.assertEqual([x["name"] for x in full["rolling_week"]], [x["name"] for x in small["rolling_week"]])
        self.assertTrue(full["rolling_week"][0]["ingredients"])
        self.assertTrue(all(not {"ingredients", "ingredient_requirements", "stock_items"} & x.keys()
                            for x in small["rolling_week"]))
        self.assertNotIn("recipe_catalog", small)
        self.assertNotIn("products", small)
        self.assertLess(len(json.dumps(small)), 16 * 1024)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for the card cache check")
    def test_dashboard_cards_share_one_request(self):
        subprocess.run(["node", str(ROOT / "tests/dashboard.cjs")], check=True, timeout=15,
                       input=json.dumps(large_dashboard()).encode())
