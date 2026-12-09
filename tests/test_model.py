import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("model", Path(__file__).parents[1] / "custom_components/eetplanning/model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.today = "2026-01-31"
        self.data = model.change(model.empty(), "upsert_recipe", {"recipe_id": "demo", "name": "Demo"}, self.today)

    def test_calendar_months(self):
        self.assertEqual(model.quality_date(self.today), "2026-04-30")

    def test_finish_is_atomic_and_once(self):
        self.data = model.change(self.data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        payload = {"date": self.today, "recipe_id": "demo", "rating": 5, "portions": 2}
        result = model.change(self.data, "finish_meal", payload, self.today)
        self.assertEqual(result["recipes"]["demo"]["rating"], 5)
        self.assertEqual(result["freezer"]["meal-"+self.today]["portions"], 2)
        self.assertFalse(self.data["freezer"])
        with self.assertRaises(ValueError):
            model.change(result, "finish_meal", payload, self.today)

    def test_consume_and_expiry(self):
        result = model.change(self.data, "add_freezer", {"recipe_id": "demo", "portions": 2, "batch_id": "batch"}, self.today)
        self.assertEqual(len(model.snapshot(result,"2026-04-16")["expiring"]),1)
        with self.assertRaises(ValueError):
            model.change(result,"consume_freezer",{"batch_id":"batch","portions":3},self.today)
        result = model.change(result,"consume_freezer",{"batch_id":"batch","portions":2},self.today)
        self.assertFalse(result["freezer"])

    def test_plan_rejects_unknown_recipe(self):
        with self.assertRaises(ValueError):
            model.change(self.data,"set_plan",{"entries":[{"date":self.today,"recipe_id":"missing"}]},self.today)

    def test_quality_date_year_boundary(self):
        self.assertEqual(model.quality_date("2026-11-30"),"2027-02-28")


if __name__ == "__main__":
    unittest.main()
