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

    def test_preferences_preserve_legacy_keys_and_reject_unknown_writes_atomically(self):
        legacy = {"old_key": {"keep": [1]}, "shopping_format": 1}
        self.data["preferences"] = legacy.copy()
        updated = model.change(self.data, "set_preferences", {"preferences": {"shopping_favorites": []}}, self.today)
        self.assertEqual(updated["preferences"], {**legacy, "shopping_favorites": []})
        for patch in ({"shopping_format": "lijst", "old_key": {}}, {"shopping_favorits": ["Melk"]}):
            with self.assertRaisesRegex(ValueError, "Onbekende voorkeur.*assistant_notes.*shopping_favorites"):
                model.change(self.data, "set_preferences", {"preferences": patch}, self.today)
        self.assertEqual(self.data["preferences"], legacy)

    def test_assistant_notes_utf8_byte_limit_and_copy(self):
        # The compact JSON wrapper {"a":""} costs eight bytes, each é costs two.
        notes = {"a": "é" * 10236}
        payload = {"preferences": {"assistant_notes": notes}}
        result = model.change(self.data, "set_preferences", payload, self.today)
        notes["a"] += "!"
        self.assertEqual(len(result["preferences"]["assistant_notes"]["a"]), 10236)
        with self.assertRaisesRegex(ValueError, "20 KiB"):
            model.change(self.data, "set_preferences", payload, self.today)
        for invalid in ({"a": float("nan")}, {"a": {1, 2}}, ["test"]):
            with self.assertRaisesRegex(ValueError, "assistant_notes"):
                model.change(self.data, "set_preferences", {"preferences": {"assistant_notes": invalid}}, self.today)

    def test_rolling_week_starts_today_and_crosses_month(self):
        data = model.change(self.data, "set_plan", {"entries": [{"date": "2026-02-02", "recipe_id": "demo"}]}, self.today)
        view = model.snapshot(data, self.today)
        self.assertEqual([x["date"] for x in view["rolling_week"]], ["2026-01-31", "2026-02-01", "2026-02-02", "2026-02-03", "2026-02-04", "2026-02-05", "2026-02-06"])
        self.assertEqual(view["rolling_week"][2]["name"], "Demo")
        self.assertIsNone(view["rolling_week"][-1]["name"])
        self.assertEqual(view["week"][0]["date"], "2026-01-26")
        self.assertEqual(model.snapshot(data, "2026-02-01")["rolling_week"][0]["date"], "2026-02-01")

    def test_finish_meal_substitutions_atomic_and_no_double_deduction(self):
        data = self.data
        for name in ("Pommes", "Rosti", "Cordon"):
            data = model.change(data, "set_stock", {"name": name, "quantity": 600, "unit": "g"}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo", "stock_amounts": {"Pommes": 300}, "thaw_items": ["Cordon"], "thaw_stock": {"Cordon": {"name": "Cordon", "amount": 200}}}]}, self.today)
        task = {"date": self.today, "recipe_id": "demo", "kind": "thaw_items", "item": "Cordon", "done": True}
        data = model.change(data, "set_prep_task", task, self.today)
        self.assertEqual(data["stock"]["Cordon"]["quantity"], 400)
        self.assertEqual(model.change(data, "set_prep_task", task, self.today)["stock"]["Cordon"]["quantity"], 400)
        restored = model.change(data, "set_prep_task", {**task, "done": False}, self.today)
        self.assertEqual(restored["stock"]["Cordon"]["quantity"], 600)
        payload = {"date": self.today, "recipe_id": "demo", "rating": 5, "portions": 1}
        with self.assertRaises(ValueError):
            model.change(data, "finish_meal", {**payload, "stock_usage": [{"name": "Rosti", "amount": 150}, {"name": "Cordon", "amount": 200}]}, self.today)
        self.assertEqual(data["stock"]["Rosti"]["quantity"], 600)
        self.assertFalse(data["history"])
        result = model.change(data, "finish_meal", {**payload, "stock_usage": [{"name": "Pommes", "amount": 150}, {"name": "Rosti", "amount": 150}]}, self.today)
        self.assertEqual(result["stock"]["Pommes"]["quantity"], 450)
        self.assertEqual(result["stock"]["Rosti"]["quantity"], 450)
        self.assertEqual(result["stock"]["Cordon"]["quantity"], 400)
        self.assertEqual(result["freezer"]["meal-"+self.today]["portions"], 1)

    def test_swap_plan_keeps_tasks_shopping_and_stock(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 100, "unit": "g"}, self.today)
        later = "2026-02-02"
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "label": "Elsewhere"}, {"date": later, "recipe_id": "demo", "thaw_items": ["Take pasta"], "stock_amounts": {"Pasta": 200}, "shopping_items": ["Tomatoes"]}]}, self.today)
        before = model.snapshot(data, self.today)
        self.assertEqual(before["rolling_week"][2]["stock_shortages"][0]["required"], 200)
        payload = {"first_date": self.today, "second_date": later, "expected_first": before["today"]["plan_identity"], "expected_second": before["rolling_week"][2]["plan_identity"]}
        result = model.change(data, "swap_plan", payload, self.today)
        self.assertEqual(result["stock"], data["stock"])
        self.assertEqual(result["plan"][self.today], data["plan"][later])
        self.assertEqual(result["plan"][later], data["plan"][self.today])
        view = model.snapshot(result, self.today)["today"]
        self.assertEqual(view["shopping_items"], ["Tomatoes"])
        self.assertEqual(view["stock_shortages"][0]["quantity"], 100)
        with self.assertRaises(ValueError):
            model.change(result, "swap_plan", payload, self.today)
        result = model.change(result, "set_prep_task", {"date": self.today, "recipe_id": "demo", "kind": "thaw_items", "item": "Take pasta", "done": True}, self.today)
        with self.assertRaises(ValueError):
            model.change(result, "swap_plan", {"first_date": self.today, "second_date": later}, self.today)

    def test_swap_to_empty_day(self):
        later = "2026-02-01"
        data = model.change(self.data, "set_plan", {"entries": [{"date": later, "recipe_id": "demo"}]}, self.today)
        result = model.change(data, "swap_plan", {"first_date": self.today, "second_date": later}, self.today)
        self.assertNotIn(later, result["plan"])
        self.assertEqual(result["plan"][self.today]["recipe_id"], "demo")

    def test_central_categories_and_store_profiles(self):
        data = model.change(self.data, "upsert_category", {"category_id": "dairy", "name": "Dairy", "color": "#123456"}, self.today)
        data = model.change(data, "upsert_category", {"category_id": "breakfast", "name": "Breakfast"}, self.today)
        data = model.change(data, "upsert_product", {"product_id": "eggs", "name": "Eggs", "category_id": "dairy"}, self.today)
        data = model.change(data, "upsert_store_profile", {"profile_id": "shop", "name": "Shop", "category_order": ["breakfast", "dairy"], "overrides": {"product:eggs": {"category_id": "breakfast", "position": 1000000}}}, self.today)
        home = data["category_order"][:]
        self.assertEqual(data["products"]["eggs"]["category_id"], "dairy")
        self.assertEqual(data["store_profiles"]["shop"]["overrides"]["product:eggs"]["category_id"], "breakfast")
        self.assertEqual(data["category_order"], home)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_category", {"name": "dAIRY"}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_store_profile", {"profile_id": "shop", "category_order": ["dairy", "dairy"]}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "delete_category", {"category_id": "dairy"}, self.today)
        renamed = model.change(data, "upsert_category", {"category_id": "dairy", "name": "New Dairy"}, self.today)
        self.assertEqual(renamed["products"]["eggs"]["category_id"], "dairy")
        self.assertEqual(renamed["products"]["eggs"]["category"], "New Dairy")
        deleted = model.change(renamed, "delete_category", {"category_id": "dairy", "replacement_category_id": "breakfast"}, self.today)
        self.assertEqual(deleted["products"]["eggs"]["category_id"], "breakfast")
        self.assertNotIn("dairy", deleted["store_profiles"]["shop"]["category_order"])
        self.assertEqual(model.migrate(deleted), deleted)

    def test_store_migration_eggs(self):
        data = model.empty()
        route = ["Fruit", "Vlees", "Kaas", "Brood", "Ontbijt & beleg", "Houdbare zuivel",
                 "Pasta, rijst & wereldkeuken", "Blik", "Kruiden", "Zuivel & boter",
                 "Dranken", "Huishouden", "Snacks", "Diepvries"]
        home = ["Dranken", "Ontbijt & beleg", "Houdbare zuivel"]
        home += [name for name in route if name not in home]
        data["preferences"].update(shopping_category_order=route, home_category_order=home,
                                   shopping_route_notes={"store": "Buurtwinkel", "layout": "Voorin"})
        data["stock"] = {"Eieren": {"category": "Houdbare zuivel", "quantity": 6, "unit": "stuks"}}
        data["products"]["egg"] = {"name": "Eieren", "category": "Houdbare zuivel", "stock_name": "Eieren",
                                   "image_url": "https://example.com/photo.png"}
        migrated = model.migrate(data)
        categories = migrated["categories"]
        profile = migrated["store_profiles"][migrated["default_store_profile"]]
        self.assertEqual(len(categories), 14)
        self.assertEqual(profile["name"], "Buurtwinkel")
        self.assertEqual(profile["notes"], data["preferences"]["shopping_route_notes"])
        self.assertEqual([categories[k]["name"] for k in profile["category_order"]], route)
        self.assertEqual([categories[k]["name"] for k in migrated["category_order"]], home)
        self.assertEqual(profile["overrides"], {})
        egg = migrated["products"]["egg"]
        self.assertEqual(egg["category_id"], profile["category_order"][5])
        self.assertEqual(egg["category_id"], migrated["stock"]["Eieren"]["category_id"])
        self.assertEqual(egg["image_url"], data["products"]["egg"]["image_url"])
        self.assertEqual(migrated["stock"]["Eieren"]["quantity"], 6)
        self.assertEqual(migrated["preferences"], data["preferences"])
        self.assertEqual(model.migrate(migrated), migrated)

    def test_partial_home_order_and_unnamed_route(self):
        data = model.empty()
        data["preferences"].update(shopping_category_order=["Fruit", "Brood", "fruit"],
                                   home_category_order=["Voorraad", "voorraad", None, "", "Alle", "Onbekend"])
        migrated = model.migrate(data)
        profile = migrated["store_profiles"][migrated["default_store_profile"]]
        self.assertEqual(profile["name"], "Winkel")
        names = {k: v["name"] for k, v in migrated["categories"].items()}
        self.assertEqual([names[k] for k in profile["category_order"]], ["Fruit", "Brood"])
        self.assertEqual([names[k] for k in migrated["category_order"]], ["Voorraad", "Brood", "Fruit"])


    def test_library_product_image_url(self):
        image = "https://www.jumbo.com/dam-images/example.png"
        data = model.change(self.data, "upsert_product", {"product_id": "photo", "name": "Example", "image_url": image}, self.today)
        self.assertEqual(data["products"]["photo"]["image_url"], image)
        self.assertEqual(model.snapshot(data, self.today)["products"]["photo"]["image_url"], image)
        updated = model.change(data, "upsert_product", {"product_id": "photo", "name": "Renamed"}, self.today)
        self.assertEqual(updated["products"]["photo"]["image_url"], image)
        for invalid in ("http://example.com/image.png", "javascript:alert(1)", "https://user:pass@example.com/image.png"):
            with self.assertRaises(ValueError):
                model.change(data, "upsert_product", {"product_id": "photo", "image_url": invalid}, self.today)
        cleared = model.change(data, "upsert_product", {"product_id": "photo", "image_url": None}, self.today)
        self.assertIsNone(cleared["products"]["photo"]["image_url"])

    def test_delete_library_product_keeps_stock(self):
        data = model.change(self.data, "set_stock", {"name": "Salad", "quantity": 2, "unit": "bakje", "brand": "Brand"}, self.today)
        legacy = next(iter(data["products"]))
        data = model.change(data, "upsert_product", {"product_id": "variant", "name": "Other", "stock_name": "Salad", "receipt_aliases": ["Other"]}, self.today)
        result = model.change(data, "delete_product", {"product_id": legacy}, self.today)
        self.assertNotIn(legacy, result["products"])
        self.assertEqual(result["stock"]["Salad"]["quantity"], 2)
        self.assertEqual(result["products"]["variant"]["stock_name"], "Salad")
        self.assertIsNone(result["stock"]["Salad"]["brand"])
        self.assertEqual(model.migrate(result), result)

    def test_delete_stock_unlinks_products_and_prevents_old_undo(self):
        data = model.change(self.data, "set_stock", {"name": "Salad", "quantity": 2, "unit": "bakje", "brand": "Brand"}, self.today)
        data = model.change(data, "set_preferences", {"preferences": {"standard_pantry": ["Salad"], "shopping_favorites": ["Salad"]}}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "ingredients": ["Salad"], "stock_items": ["Salad"], "stock_amounts": {"Salad": 1}}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Salad", "steps": -1, "undo_id": "old"}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "delete_stock", {"name": "Salad"}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "delete_stock", {"name": "Salad", "confirm": True, "expected_quantity": 2}, self.today)
        result = model.change(data, "delete_stock", {"name": "Salad", "confirm": True, "expected_quantity": 1}, self.today)
        self.assertNotIn("Salad", model.stock_names(result))
        self.assertEqual(result["recipes"]["demo"]["ingredients"], ["Salad"])
        self.assertEqual(result["recipes"]["demo"]["stock_items"], [])
        self.assertEqual(result["recipes"]["demo"]["stock_amounts"], {})
        self.assertIsNone(next(iter(result["products"].values()))["stock_name"])
        with self.assertRaises(ValueError):
            model.change(result, "undo_inventory", {"undo_id": "old"}, self.today)

    def test_delete_stock_blocks_active_meal_withdrawal(self):
        data = model.change(self.data, "set_stock", {"name": "Salad", "quantity": 2}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "stock_items": ["Salad"]}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        data = model.change(data, "record_stock_use", {"date": self.today, "recipe_id": "demo", "name": "Salad", "mode": "use"}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "delete_stock", {"name": "Salad", "confirm": True}, self.today)
        self.assertEqual(data["stock"]["Salad"]["quantity"], 1)

    def test_storage_locations_and_count_conflict(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 3, "unit": "pak", "storage_location": "Kelder"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Pasta"]["storage_location"], "Kelder")
        result = model.change(data, "set_stock", {"name": "Pasta", "quantity": 0, "expected_quantity": 3, "expected_unit": "pak"}, self.today)
        self.assertEqual(result["stock"]["Pasta"]["storage_location"], "Kelder")
        self.assertEqual(result["stock"]["Pasta"]["quantity"], 0)
        with self.assertRaises(ValueError):
            model.change(result, "set_stock", {"name": "Pasta", "quantity": 2, "expected_quantity": 3}, self.today)
        with self.assertRaises(ValueError):
            model.change(result, "set_stock", {"name": "Pasta", "storage_location": "Other"}, self.today)
        result = model.change(result, "set_stock", {"name": "Pasta", "storage_location": None}, self.today)
        self.assertIsNone(result["stock"]["Pasta"]["storage_location"])

    def test_recipe_details_history_instructions_and_freezer(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "ingredients": ["Pasta"], "instructions": ["Cook pasta", "Serve"]}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        data = model.change(data, "finish_meal", {"date": self.today, "recipe_id": "demo", "rating": 5, "portions": 2}, self.today)
        detail = model.recipe_details(data, "demo")
        self.assertEqual(detail["instructions"], ["Cook pasta", "Serve"])
        self.assertEqual(detail["times_registered"], 1)
        self.assertEqual(detail["history"][0]["rating"], 5)
        self.assertEqual(detail["last_registered"], self.today)
        self.assertEqual(detail["freezer_portions"], 2)
        self.assertEqual(model.snapshot(data, self.today)["recipe_catalog"][0]["recipe_id"], "demo")
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "instructions": "invalid"}, self.today)
        with self.assertRaises(ValueError):
            model.recipe_details(data, "missing")

    def test_freezer_batch_note_and_legacy_migration(self):
        data = model.change(self.data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        data = model.change(data, "finish_meal", {"date": self.today, "recipe_id": "demo", "portions": 2, "freezer_note": "Without sausage"}, self.today)
        key = "meal-" + self.today
        self.assertEqual(model.snapshot(data, self.today)["freezer"][0]["note"], "Without sausage")
        data = model.change(data, "set_freezer_note", {"batch_id": key, "note": "Add sausage separately"}, self.today)
        self.assertEqual(data["freezer"][key]["portions"], 2)
        self.assertEqual(data["freezer"][key]["note"], "Add sausage separately")
        self.assertNotIn("note", data["history"][self.today])
        data = model.change(data, "set_freezer_note", {"batch_id": key, "note": None}, self.today)
        self.assertNotIn("note", data["freezer"][key])
        data["preferences"]["freezer_batch_notes"] = {key: "Without sausage"}
        migrated = model.migrate(data)
        self.assertEqual(migrated["freezer"][key]["note"], "Without sausage")
        self.assertEqual(migrated, model.migrate(migrated))

    def test_schedule_recipe_requires_explicit_replace_and_preserves_started(self):
        data = model.change(self.data, "set_plan", {"entries": [{"date": self.today, "label": "Elsewhere"}]}, self.today)
        expected = model.snapshot(data, self.today)["schedule"][self.today]["plan_identity"]
        payload = {"date": self.today, "recipe_id": "demo", "expected": expected}
        with self.assertRaises(ValueError):
            model.change(data, "schedule_recipe", payload, self.today)
        result = model.change(data, "schedule_recipe", {**payload, "replace": True}, self.today)
        self.assertEqual(result["plan"][self.today]["recipe_id"], "demo")
        self.assertEqual(result.get("stock", {}), data.get("stock", {}))
        with self.assertRaises(ValueError):
            model.change(result, "schedule_recipe", {**payload, "replace": True}, self.today)
        result = model.change(result, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo", "pantry_items": ["Pasta"]}]}, self.today)
        result = model.change(result, "set_prep_task", {"date": self.today, "recipe_id": "demo", "kind": "pantry_items", "item": "Pasta", "done": True}, self.today)
        result = model.change(result, "upsert_recipe", {"recipe_id": "other", "name": "Other"}, self.today)
        with self.assertRaises(ValueError):
            model.change(result, "schedule_recipe", {"date": self.today, "recipe_id": "other", "expected": {"recipe_id": "demo", "label": None}, "replace": True}, self.today)

    def test_structured_recipe_ingredients(self):
        rows = [{"name": "Pasta", "quantity": 200, "unit": "g"}, {"name": "Salt", "quantity": None, "scale": False}]
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "base_servings": 2, "ingredient_amounts": rows}, self.today)
        detail = model.recipe_details(data, "demo")
        self.assertEqual(detail["base_servings"], 2)
        self.assertEqual(detail["ingredients"], ["200 g Pasta", "Salt"])
        self.assertEqual(detail["ingredient_amounts"][0]["quantity"], 200)
        self.assertFalse(detail["ingredient_amounts"][1]["scale"])
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "ingredients": ["Other"]}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "base_servings": None}, self.today)
        result = model.change(data, "upsert_recipe", {"recipe_id": "demo", "rating": 4}, self.today)
        self.assertEqual(model.recipe_details(result, "demo")["ingredient_amounts"], detail["ingredient_amounts"])

    def test_ingredient_product_links_independent_of_stock(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 300, "unit": "g"}, self.today)
        for key in ("fresh", "alternative"):
            data = model.change(data, "upsert_product", {"product_id": key, "name": key}, self.today)
        rows = [{"name": "Fresh", "quantity": 200, "unit": "g", "product_id": "fresh", "alternative_product_ids": ["alternative", "alternative", "fresh"]},
                {"name": "Pasta", "quantity": 100, "unit": "g", "stock_name": "Pasta", "product_id": "alternative"}]
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "base_servings": 2, "ingredient_amounts": rows}, self.today)
        detail = model.recipe_details(data, "demo")
        self.assertIsNone(detail["ingredient_amounts"][0]["stock_name"])
        self.assertEqual(detail["ingredient_amounts"][0]["product_id"], "fresh")
        self.assertEqual(detail["ingredient_amounts"][0]["alternative_product_ids"], ["alternative"])
        self.assertEqual(detail["ingredient_amounts"][1]["stock_name"], "Pasta")
        self.assertEqual(model.ingredient_requirements(data["recipes"]["demo"], {"servings": 4})[0]["product_id"], "fresh")
        self.assertEqual(data["stock"]["Pasta"]["quantity"], 300)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "ingredient_amounts": [{"name": "x", "product_id": "unknown"}]}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "ingredient_amounts": [{"name": "x", "alternative_product_ids": ["unknown"]}]}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "ingredient_amounts": [{"name": "x", "alternative_product_ids": "fresh"}]}, self.today)
        deleted = model.change(data, "delete_product", {"product_id": "alternative"}, self.today)
        self.assertEqual(deleted["recipes"]["demo"]["ingredient_amounts"][0]["alternative_product_ids"], [])
        self.assertIsNone(deleted["recipes"]["demo"]["ingredient_amounts"][1]["product_id"])
        self.assertEqual(deleted["recipes"]["demo"]["ingredient_amounts"][1]["stock_name"], "Pasta")
        self.assertEqual(deleted["recipes"]["demo"]["ingredient_amounts"][1]["quantity"], 100)
        removed_stock = model.change(data, "delete_stock", {"name": "Pasta", "confirm": True}, self.today)
        self.assertEqual(removed_stock["recipes"]["demo"]["ingredient_amounts"][1]["product_id"], "alternative")
        self.assertIsNone(removed_stock["recipes"]["demo"]["ingredient_amounts"][1]["stock_name"])
        updated = model.change(data, "upsert_recipe", {"recipe_id": "demo", "rating": 5}, self.today)
        self.assertEqual(updated["recipes"]["demo"]["ingredient_amounts"], data["recipes"]["demo"]["ingredient_amounts"])

    def test_planned_portions_scale_linked_ingredients_and_preserve_overrides(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 300, "unit": "g"}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "base_servings": 2, "ingredient_amounts": [{"name": "Pasta", "quantity": 0.2, "unit": "kg", "stock_name": "Pasta"}, {"name": "Oil", "quantity": 1, "unit": "el", "scale": False}]}, self.today)
        data = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": None, "servings": 2, "planned_freezer_portions": 2}, self.today)
        view = model.snapshot(data, self.today)["today"]
        self.assertEqual(view["total_portions"], 4)
        self.assertEqual(view["ingredient_requirements"][0]["quantity"], 0.4)
        self.assertEqual(view["ingredient_requirements"][1]["quantity"], 1)
        self.assertEqual(view["stock_items"][0]["suggested_amount"], 400)
        self.assertEqual(view["stock_shortages"][0]["required"], 400)
        self.assertEqual(data["stock"]["Pasta"]["quantity"], 300)
        changed = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": view["plan_identity"], "expected_portions": {"servings": 2, "planned_freezer_portions": 2}, "servings": 2, "planned_freezer_portions": 0}, self.today)
        self.assertEqual(model.snapshot(changed, self.today)["today"]["stock_items"][0]["suggested_amount"], 200)
        with self.assertRaises(ValueError):
            model.change(changed, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": view["plan_identity"], "expected_portions": {"servings": 2, "planned_freezer_portions": 2}, "servings": 3}, self.today)
        overridden = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo", "stock_amounts": {"Pasta": 250}}]}, self.today)
        self.assertEqual(model.snapshot(overridden, self.today)["today"]["stock_items"][0]["suggested_amount"], 250)
        finished = model.change(overridden, "finish_meal", {"date": self.today, "recipe_id": "demo", "stock_usage": [{"name": "Pasta", "amount": 250}]}, self.today)
        self.assertEqual(finished["history"][self.today]["portions_frozen"], 2)
        self.assertEqual(finished["stock"]["Pasta"]["quantity"], 50)

    def test_replenishment_minimum_packages_and_unknown(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 100, "minimum": 500, "target_quantity": 2000, "package_size": 350, "package_unit": "zak", "unit": "g"}, self.today)
        self.assertEqual(model.replenishment_need(data, "Pasta"), {"packages": 2, "package_unit": "zak", "quantity": 700.0, "unit": "g"})
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 500}, self.today)
        self.assertIsNone(model.replenishment_need(data, "Pasta"))
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": None}, self.today)
        self.assertIsNone(model.replenishment_need(data, "Pasta"))

    def test_replenishment_add_update_remove_and_restart(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 100, "minimum": 500, "package_size": 350, "unit": "g"}, self.today)
        ledger, action = model.replenishment_step(data, [])
        self.assertEqual(action[0], "add_item")
        self.assertEqual(action[1]["item"], "Pasta")
        self.assertIn("2 ×", action[1]["description"])
        data["replenishment_ledger"] = ledger
        item = {"uid": "a", "summary": "Pasta", "description": action[1]["description"], "status": "needs_action"}
        ledger, action = model.replenishment_step(data, [item])
        self.assertIsNone(action)
        self.assertEqual(ledger["Pasta"]["uid"], "a")
        data["replenishment_ledger"] = ledger
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 200}, self.today)
        ledger, action = model.replenishment_step(data, [item])
        self.assertEqual(action[0], "update_item")
        self.assertIn("1 ×", action[1]["description"])
        self.assertEqual(action[1]["item"], "a")
        data["replenishment_ledger"] = ledger
        item["description"] = action[1]["description"]
        ledger, action = model.replenishment_step(data, [item])
        self.assertIsNone(action)
        data["replenishment_ledger"] = ledger
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 500}, self.today)
        ledger, action = model.replenishment_step(data, [item])
        self.assertEqual(action, ("remove_item", {"item": "a"}))
        data["replenishment_ledger"] = ledger
        ledger, action = model.replenishment_step(data, [])
        self.assertIsNone(action)
        self.assertNotIn("Pasta", ledger)

    def test_replenishment_respects_manual_items_and_edits(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 0, "minimum": 2}, self.today)
        manual = {"uid": "m", "summary": "Pasta – chosen brand", "description": "Buy three", "status": "needs_action"}
        ledger, action = model.replenishment_step(data, [manual])
        self.assertIsNone(action)
        self.assertEqual(ledger["Pasta"]["mode"], "manual")
        data["replenishment_ledger"] = ledger
        self.assertIsNone(model.replenishment_step(data, [])[1])
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 2}, self.today)
        data["replenishment_ledger"], action = model.replenishment_step(data, [manual])
        self.assertIsNone(action)
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 0}, self.today)
        ledger, action = model.replenishment_step(data, [])
        data["replenishment_ledger"] = ledger
        item = {"uid": "a", "summary": "Pasta", "description": action[1]["description"], "status": "needs_action"}
        data["replenishment_ledger"], action = model.replenishment_step(data, [item])
        self.assertIsNone(action)
        for edited in (dict(item, summary="Special pasta"), dict(item, description="Buy extra"), dict(item, status="completed"), dict(item, due_date="2026-02-01")):
            ledger, action = model.replenishment_step(data, [edited])
            self.assertIsNone(action)
            self.assertEqual(ledger["Pasta"]["mode"], "manual")
        ledger, action = model.replenishment_step(data, [])
        self.assertIsNone(action)
        self.assertEqual(ledger["Pasta"]["mode"], "manual")
        ledger, action = model.replenishment_step(data, [item, manual])
        self.assertEqual(action, ("remove_item", {"item": "a"}))
        data["replenishment_ledger"] = ledger
        ledger, action = model.replenishment_step(data, [manual])
        self.assertIsNone(action)
        self.assertEqual(ledger["Pasta"]["mode"], "manual")

    def test_replenishment_unknown_keeps_owned_and_rename_updates(self):
        data = model.change(self.data, "set_stock", {"name": "Pasta", "quantity": 0, "minimum": 1}, self.today)
        data["replenishment_ledger"], action = model.replenishment_step(data, [])
        item = {"uid": "a", "summary": "Pasta", "description": action[1]["description"], "status": "needs_action"}
        data["replenishment_ledger"], action = model.replenishment_step(data, [item])
        self.assertIsNone(action)
        unknown = model.change(data, "set_stock", {"name": "Pasta", "quantity": None}, self.today)
        ledger, action = model.replenishment_step(unknown, [item])
        self.assertIsNone(action)
        self.assertEqual(ledger["Pasta"]["mode"], "owned")
        renamed = model.change(data, "set_stock", {"name": "Pasta", "new_name": "Penne"}, self.today)
        ledger, action = model.replenishment_step(renamed, [item])
        self.assertEqual(action[0], "update_item")
        self.assertEqual(action[1]["rename"], "Penne")
        self.assertEqual(action[1]["item"], "a")

    def test_freezer_reservations_and_single_withdrawal(self):
        data = model.change(self.data, "add_freezer", {"recipe_id": "demo", "portions": 3, "batch_id": "b", "note": "No sausage"}, self.today)
        data = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": None, "servings": 2, "from_freezer": True}, self.today)
        view = model.snapshot(data, self.today)
        self.assertEqual(view["freezer"][0]["available_portions"], 1)
        self.assertEqual(view["today"]["freezer_allocations"][0]["note"], "No sausage")
        self.assertFalse(view["today"]["stock_items"])
        with self.assertRaises(ValueError):
            model.change(data, "consume_freezer", {"batch_id": "b", "portions": 2}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "schedule_recipe", {"date": "2026-02-01", "recipe_id": "demo", "expected": None, "servings": 2, "from_freezer": True}, self.today)
        taken = model.change(data, "take_planned_freezer", {"date": self.today, "recipe_id": "demo"}, self.today)
        self.assertEqual(taken["freezer"]["b"]["portions"], 1)
        taken = model.change(taken, "take_planned_freezer", {"date": self.today, "recipe_id": "demo"}, self.today)
        done = model.change(taken, "finish_meal", {"date": self.today, "recipe_id": "demo"}, self.today)
        self.assertEqual(done["freezer"]["b"]["portions"], 1)
        self.assertEqual(done["history"][self.today]["freezer_portions_used"], 2)

    def test_freezer_plan_replacement_releases_reservation(self):
        data = model.change(self.data, "add_freezer", {"recipe_id": "demo", "portions": 2, "batch_id": "b"}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo", "servings": 2, "from_freezer": True}]}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["freezer"][0]["available_portions"], 0)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo", "servings": 2, "from_freezer": False}]}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["freezer"][0]["available_portions"], 2)

    def test_frozen_meal_additional_ingredients_only(self):
        data = model.change(self.data, "set_stock", {"name": "Kale", "quantity": 600, "unit": "g"}, self.today)
        data = model.change(data, "set_stock", {"name": "Sausage", "quantity": 1, "unit": "stuk"}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "stock_amounts": {"Kale": 300, "Sausage": 1}}, self.today)
        data = model.change(data, "add_freezer", {"recipe_id": "demo", "portions": 2, "batch_id": "b", "note": "No sausage"}, self.today)
        data = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": None, "servings": 2, "from_freezer": True}, self.today)
        view = model.snapshot(data, self.today)["today"]
        self.assertFalse(view["stock_items"])
        data = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": view["plan_identity"], "stock_amounts": {"Sausage": 1}, "expected_stock_amounts": {}}, self.today)
        view = model.snapshot(data, self.today)["today"]
        self.assertEqual([(x["name"], x["suggested_amount"]) for x in view["stock_items"]], [("Sausage", 1)])
        self.assertEqual(data["stock"]["Sausage"]["quantity"], 1)
        data = model.change(data, "take_planned_freezer", {"date": self.today, "recipe_id": "demo"}, self.today)
        data = model.change(data, "finish_meal", {"date": self.today, "recipe_id": "demo", "stock_usage": [{"name": "Sausage", "amount": 1}]}, self.today)
        self.assertEqual(data["stock"]["Kale"]["quantity"], 600)
        self.assertEqual(data["stock"]["Sausage"]["quantity"], 0)
        self.assertNotIn("b", data["freezer"])

    def test_recipe_catalog_time_history_and_freezer_summary(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "preparation_minutes": 35}, self.today)
        data = model.change(data, "add_freezer", {"recipe_id": "demo", "portions": 3, "batch_id": "b"}, self.today)
        data = model.change(data, "schedule_recipe", {"date": self.today, "recipe_id": "demo", "expected": None, "servings": 2, "from_freezer": True}, self.today)
        row = model.snapshot(data, self.today)["recipe_catalog"][0]
        self.assertEqual(row["preparation_minutes"], 35)
        self.assertEqual(row["freezer_available"], 1)
        self.assertEqual(row["freezer_portions"], 3)
        self.assertIsNone(row["last_registered"])
        self.assertEqual(model.recipe_details(data, "demo")["preparation_minutes"], 35)
        data = model.change(data, "finish_meal", {"date": self.today, "recipe_id": "demo"}, self.today)
        row = model.snapshot(data, self.today)["recipe_catalog"][0]
        self.assertEqual(row["last_registered"], self.today)
        self.assertEqual(row["times_registered"], 1)
        self.assertEqual(row["freezer_available"], 1)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "preparation_minutes": None}, self.today)
        self.assertIsNone(model.snapshot(data, self.today)["recipe_catalog"][0]["preparation_minutes"])
        with self.assertRaises(ValueError):
            model.change(data, "upsert_recipe", {"recipe_id": "demo", "preparation_minutes": 0}, self.today)

    def test_recent_recipe_frequency_rolling_calendar_months(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "unused", "name": "Unused"}, self.today)
        dates = ["2025-07-30", "2025-07-31", "2025-10-30", "2025-10-31",
                 "2025-12-30", "2025-12-31", "2026-01-31", "2026-02-01"]
        data["history"] = {when: {"recipe_id": "demo", "rating": None} for when in dates}
        catalog = {row["recipe_id"]: row for row in model.snapshot(data, self.today)["recipe_catalog"]}
        self.assertEqual(catalog["demo"]["eaten_recently"], {"1": 2, "3": 4, "6": 6})
        self.assertEqual(catalog["demo"]["last_registered"], self.today)
        self.assertEqual(catalog["unused"]["eaten_recently"], {"1": 0, "3": 0, "6": 0})
        self.assertEqual(model.months_ago(model.date(2026, 3, 31), 1), model.date(2026, 2, 28))
        self.assertEqual(model.months_ago(model.date(2024, 3, 31), 1), model.date(2024, 2, 29))
        self.assertEqual(model.snapshot(data, "2026-02-01")["recipe_catalog"][0]["eaten_recently"], {"1": 2, "3": 4, "6": 6})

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

    def test_external_meal_needs_no_registration(self):
        data = model.change(self.data, "set_plan", {"entries": [{"date": self.today, "label": "Eating elsewhere"}]}, self.today)
        self.assertFalse(model.snapshot(data, self.today, True)["today"]["requires_registration"])
        with self.assertRaises(ValueError):
            model.change(data, "finish_meal", {"date": self.today, "recipe_id": None}, self.today)

    def test_recipe_url_optional_and_safe(self):
        payload = {"recipe_id": "demo", "recipe_url": "https://example.com/recipe"}
        data = model.change(self.data, "upsert_recipe", payload, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["today"]["recipe_url"], payload["recipe_url"])
        self.assertTrue(model.snapshot(data, self.today)["today"]["requires_registration"])
        for url in ("javascript:alert(1)", "file:///etc/passwd", "https://user:pass@example.com", "https://", "https://exa mple.com"):
            with self.assertRaises(ValueError):
                model.change(data, "upsert_recipe", {"recipe_id": "demo", "recipe_url": url}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "recipe_url": None}, self.today)
        self.assertIsNone(model.snapshot(data, self.today)["today"]["recipe_url"])

    def test_prep_tasks_and_stock(self):
        plan = {"date": self.today, "recipe_id": "demo", "thaw_items": ["Chicken"], "pantry_items": ["Rice"]}
        data = model.change(self.data, "set_plan", {"entries": [plan]}, self.today)
        payload = {"date": self.today, "recipe_id": "demo", "kind": "pantry_items", "item": "Rice", "done": True}
        data = model.change(data, "set_prep_task", payload, self.today)
        data = model.change(data, "set_plan", {"entries": [plan]}, self.today)
        tasks = model.snapshot(data, self.today)["today"]["prep"]
        self.assertEqual([x["done"] for x in tasks], [False, True])
        data = model.change(data, "set_prep_task", {**payload, "done": False}, self.today)
        self.assertFalse(model.snapshot(data, self.today)["today"]["prep"][1]["done"])
        data = model.change(data, "set_stock", {"name": "Rice", "quantity": 2, "unit": "pack"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 2)
        with self.assertRaises(ValueError):
            model.change(data, "set_stock", {"name": "Rice", "status": "bad"}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "label": "Elsewhere"}]}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["today"]["prep"], [])

    def test_quantity_and_recording(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "stock_items": ["Rice"]}, self.today)
        data = model.change(data, "set_stock", {"name": "Rice", "quantity": 3, "unit": "pack", "minimum": 1}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        payload = {"date": self.today, "recipe_id": "demo", "name": "Rice", "mode": "use"}
        data = model.change(data, "record_stock_use", payload, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 2)
        with self.assertRaises(ValueError):
            model.change(data, "record_stock_use", payload, self.today)
        data = model.change(data, "adjust_stock", {"name": "Rice", "delta": 2}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 4)
        with self.assertRaises(ValueError):
            model.change(data, "adjust_stock", {"name": "Rice", "delta": -5}, self.today)

    def test_empty_and_legacy_stock(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "stock_items": ["Rice"]}, self.today)
        data["stock"] = {"Rice": "stocked", "Pasta": "out"}
        self.assertIsNone(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"])
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Pasta"]["quantity"], 0)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        data = model.change(data, "record_stock_use", {"date": self.today, "recipe_id": "demo", "name": "Rice", "mode": "empty"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 0)

    def test_stock_category_preserved(self):
        data = model.change(self.data, "set_stock", {"name": "Rice", "quantity": 3, "category": "Dry"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Rice", "delta": -1}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["category"], "Dry")
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 2)
        # New articles are no longer categorized by keyword; the client supplies the category.
        data = model.change(data, "set_stock", {"name": "Pasta", "quantity": 1}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Pasta"]["category"], "Overig")

    def test_undo_freezer_last_portion(self):
        data = model.change(self.data, "add_freezer", {"recipe_id": "demo", "portions": 1, "batch_id": "b"}, self.today)
        original = data["freezer"]["b"].copy()
        data = model.change(data, "consume_freezer", {"batch_id": "b", "undo_id": "a"}, self.today)
        self.assertNotIn("b", data["freezer"])
        data = model.change(data, "undo_inventory", {"undo_id": "a"}, self.today)
        self.assertEqual(data["freezer"]["b"], original)
        with self.assertRaises(ValueError):
            model.change(data, "undo_inventory", {"undo_id": "a"}, self.today)

    def test_undo_stock_conflict(self):
        data = model.change(self.data, "set_stock", {"name": "Rice", "quantity": 3}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Rice", "delta": -1, "undo_id": "a"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Rice", "delta": -1, "undo_id": "b"}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "undo_inventory", {"undo_id": "a"}, self.today)
        data = model.change(data, "undo_inventory", {"undo_id": "b"}, self.today)
        data = model.change(data, "undo_inventory", {"undo_id": "a"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 3)

    def test_undo_meal_empty(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "demo", "stock_items": ["Rice"]}, self.today)
        data = model.change(data, "set_stock", {"name": "Rice", "quantity": 4}, self.today)
        data = model.change(data, "set_plan", {"entries": [{"date": self.today, "recipe_id": "demo"}]}, self.today)
        data = model.change(data, "record_stock_use", {"date": self.today, "recipe_id": "demo", "name": "Rice", "mode": "empty", "undo_id": "a"}, self.today)
        data = model.change(data, "undo_inventory", {"undo_id": "a"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Rice"]["quantity"], 4)
        self.assertFalse(model.snapshot(data, self.today)["today"]["stock_items"][0]["recorded"])

    def test_fractional_stock_and_pack_price(self):
        data = model.change(self.data, "set_stock", {"name": "Potatoes", "quantity": 3, "unit": "kg", "step": 0.5, "package_size": 1, "package_price": 2, "comparison_unit": "kg"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Potatoes", "steps": -1, "undo_id": "tap"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Potatoes"]["quantity"], 2.5)
        data = model.change(data, "undo_inventory", {"undo_id": "tap"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Potatoes"]["quantity"], 3)
        data = model.change(data, "set_stock", {"name": "Cola", "quantity": 2, "unit": "bottle", "step": 1, "package_size": 6, "package_price": 9, "comparison_size": 1.5, "comparison_unit": "liter"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Cola", "packages": 1}, self.today)
        record = model.snapshot(data, self.today)["stock"]["Cola"]
        self.assertEqual(record["quantity"], 8)
        self.assertEqual(record["unit_price"], 1)

    def test_portions_and_reference_packages(self):
        data = model.change(self.data, "set_stock", {"name": "Pommes", "quantity": 1200, "unit": "g", "step": 150, "portion_size": 150, "package_size": 600, "package_unit": "zak", "package_price": 2.4, "comparison_unit": "kg", "comparison_size": 0.001, "display_mode": "portions"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Pommes", "portions": -1, "undo_id": "serving"}, self.today)
        view = model.snapshot(data, self.today)["stock"]["Pommes"]
        self.assertEqual(view["quantity"], 1050)
        self.assertEqual(view["portions_available"], 7)
        self.assertEqual(view["package_equivalent"], 1.75)
        self.assertEqual(view["comparison_quantity"], 1.05)
        self.assertEqual(view["portions_per_package"], 4)
        self.assertEqual(view["price_per_portion"], 0.6)
        self.assertEqual(view["unit_price"], 4)
        data = model.change(data, "undo_inventory", {"undo_id": "serving"}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Pommes"]["quantity"], 1200)
        data = model.change(data, "set_stock", {"name": "Pommes", "portion_size": None}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Pommes"]["display_mode"], "stock")

    def test_portion_defaults_and_validation(self):
        data = model.change(self.data, "set_stock", {"name": "Rice", "quantity": 0.5}, self.today)
        self.assertIsNone(model.snapshot(data, self.today)["stock"]["Rice"]["portions_available"])
        for size in (0, -1):
            with self.assertRaises(ValueError):
                model.change(data, "set_stock", {"name": "Rice", "portion_size": size}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "adjust_stock", {"name": "Rice", "portions": -1}, self.today)

    def test_product_metadata(self):
        data = model.change(self.data, "set_stock", {"name": "Pommes", "quantity": 1200, "brand": "Example", "product_text": "Pommes duchesse 600 g", "product_url": "https://example.com/product", "ean": "0123456789012"}, self.today)
        data = model.change(data, "adjust_stock", {"name": "Pommes", "delta": -150}, self.today)
        view = model.snapshot(data, self.today)["stock"]["Pommes"]
        self.assertEqual(view["ean"], "0123456789012")
        self.assertEqual(view["brand"], "Example")
        self.assertEqual(view["product_text"], "Pommes duchesse 600 g")
        self.assertEqual(view["product_url"], "https://example.com/product")
        for payload in ({"ean": "123"}, {"product_url": "javascript:alert(1)"}):
            with self.assertRaises(ValueError):
                model.change(data, "set_stock", {"name": "Pommes", **payload}, self.today)
        data = model.change(data, "set_stock", {"name": "Pommes", "ean": None, "product_url": None}, self.today)
        self.assertIsNone(model.snapshot(data, self.today)["stock"]["Pommes"]["ean"])

    def test_library_migration_preserves_inventory_and_preferences(self):
        old = {"recipes": {"x": {"name": "X"}}, "plan": {}, "freezer": {}, "history": {},
               "stock": {"Eiersalade": {"quantity": 2, "unit": "bakje", "brand": "Johma", "product_text": "Eisalade 175 g", "package_size": 1},
                         "Other": {"quantity": 3, "unit": "bakje", "comparison_group": "Eiersalade"},
                         "Nutrilon 1": {"quantity": 1, "minimum": 1, "unit": "doos"}},
               "preferences": {"receipt_product_reference": {"Ei": {"name": "Eiersalade", "price": 3.19}, "Fresh": {"name": "Broccoli", "size": "1 stuk"}, "Skip": {"name": "X"}, "Ambiguous": {"name": "Other"}},
                               "receipt_exclusions": ["Skip"], "receipt_unresolved": {"Ambiguous": "check"}, "stock_policy": {"method": "Nutrilon 1 altijd minimaal 1 reservedoos, niet automatisch verlagen."}}}
        data = model.migrate(old)
        self.assertEqual(model.migrate(data), data)
        self.assertEqual(data["preferences"], old["preferences"])
        self.assertEqual(data["recipes"], old["recipes"])
        for name in ("Eiersalade", "Other"):
            # Original values stay; the migration only pins the category older versions derived.
            record = data["stock"][name]
            self.assertEqual({k: record[k] for k in old["stock"][name]}, old["stock"][name])
            self.assertEqual(set(record) - set(old["stock"][name]), {"category", "category_id"})
        self.assertTrue(data["stock"]["Nutrilon 1"]["minimum_locked"])
        self.assertEqual(len(data["products"]), 2)
        linked = next(p for p in data["products"].values() if p["stock_name"] == "Eiersalade")
        self.assertEqual(linked["receipt_aliases"], ["Ei"])
        self.assertIsNone(linked["package_price"])
        self.assertEqual(linked["receipt_reference_price"], 3.19)
        self.assertEqual(next(p for p in data["products"].values() if p["name"] == "Broccoli")["stock_name"], None)

    def test_product_library_independent_and_linking(self):
        data = model.change(self.data, "set_stock", {"name": "Salad", "quantity": 2, "unit": "bakje", "minimum": 1, "target_quantity": 3, "minimum_locked": True}, self.today)
        for key in ("a", "b"):
            data = model.change(data, "upsert_product", {"product_id": key, "name": key, "stock_name": "Salad", "receipt_aliases": ["Salad"]}, self.today)
        self.assertEqual(model.snapshot(data, self.today)["stock"]["Salad"]["product_ids"], ["a", "b"])
        self.assertEqual(data["stock"]["Salad"]["quantity"], 2)
        data = model.change(data, "set_stock", {"name": "Salad", "minimum": 0}, self.today)
        self.assertTrue(data["stock"]["Salad"]["minimum_locked"])
        self.assertEqual(data["stock"]["Salad"]["target_quantity"], 3)
        data = model.change(data, "upsert_product", {"product_id": "c", "name": "Broccoli", "unit": "stuk", "package_size": 1}, self.today)
        data = model.change(data, "add_product_to_stock", {"product_id": "c", "stock_name": "Broccoli"}, self.today)
        self.assertIsNone(data["stock"]["Broccoli"]["quantity"])
        self.assertEqual(data["products"]["c"]["stock_quantity_per_package"], 1)
        data = model.change(data, "add_product_to_stock", {"product_id": "c", "stock_name": "Salad"}, self.today)
        self.assertEqual(data["stock"]["Salad"]["quantity"], 2)
        self.assertIsNone(data["products"]["c"]["stock_quantity_per_package"])

    def test_explicit_rename_updates_links_without_merging(self):
        data = model.change(self.data, "set_stock", {"name": "Brand salad", "quantity": 2, "unit": "bakje", "brand": "Brand"}, self.today)
        data = model.change(data, "upsert_recipe", {"recipe_id": "demo", "stock_items": ["Brand salad"]}, self.today)
        data = model.change(data, "set_stock", {"name": "Brand salad", "new_name": "Salad"}, self.today)
        self.assertNotIn("Brand salad", data["stock"])
        self.assertEqual(data["stock"]["Salad"]["quantity"], 2)
        self.assertEqual(data["recipes"]["demo"]["stock_items"], ["Salad"])
        product_id = next(iter(data["products"]))
        self.assertEqual(data["products"][product_id]["stock_name"], "Salad")
        data = model.change(data, "set_stock", {"name": "Salad", "brand": "Other"}, self.today)
        self.assertEqual(data["products"][product_id]["brand"], "Other")
        data = model.change(data, "set_stock", {"name": "Another", "quantity": 3}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "set_stock", {"name": "Salad", "new_name": "Another"}, self.today)
        data = model.change(data, "set_stock", {"name": "Salad", "unit": "g"}, self.today)
        self.assertIsNone(data["products"][product_id]["stock_quantity_per_package"])


class ReplenishmentListTests(unittest.TestCase):
    DEFAULT = "todo.eetplanning_boodschappen"

    def test_existing_install_keeps_ledger_on_default_list(self):
        data = {"replenishment_ledger": {"Melk": {"mode": "owned", "uid": "1", "token": "t", "expected": "x"}}}
        self.assertIs(model.use_replenishment_list(data, self.DEFAULT, self.DEFAULT), data)

    def test_switching_list_starts_fresh_ledger_without_touching_original(self):
        data = {"replenishment_ledger": {"Melk": {"mode": "manual"}}, "stock": {"Melk": {}}}
        updated = model.use_replenishment_list(data, "todo.boodschappen", self.DEFAULT)
        self.assertEqual(updated["replenishment_ledger"], {})
        self.assertEqual(updated["replenishment_list"], "todo.boodschappen")
        self.assertEqual(updated["stock"], data["stock"])
        self.assertEqual(data["replenishment_ledger"], {"Melk": {"mode": "manual"}})
        self.assertIs(model.use_replenishment_list(updated, "todo.boodschappen", self.DEFAULT), updated)
        back = model.use_replenishment_list(updated, self.DEFAULT, self.DEFAULT)
        self.assertEqual((back["replenishment_ledger"], back["replenishment_list"]), ({}, self.DEFAULT))

    def test_ledger_list_survives_changes(self):
        data = model.use_replenishment_list(model.migrate(model.empty()), "todo.boodschappen", self.DEFAULT)
        data = model.change(data, "set_preferences", {"preferences": {"shopping_favorites": ["Melk"]}}, "2026-01-31")
        self.assertEqual(data["replenishment_list"], "todo.boodschappen")


class DescribeChangeTests(unittest.TestCase):
    def test_summary_lists_keys_per_section_and_leaves_input_alone(self):
        before = model.migrate(model.empty())
        after = model.change(before, "upsert_recipe", {"recipe_id": "soep", "name": "Soep"}, "2026-01-31")
        summary = model.describe_change(before, after)
        self.assertEqual(summary["recipes"], {"added": ["soep"], "removed": [], "changed": []})
        self.assertNotIn("soep", before["recipes"])
        changed = model.change(after, "upsert_recipe", {"recipe_id": "soep", "name": "Tomatensoep"}, "2026-01-31")
        self.assertEqual(model.describe_change(after, changed)["recipes"]["changed"], ["soep"])

    def test_no_changes_and_skipped_sections(self):
        data = {"recipes": {}, "undo_log": {"a": 1}}
        self.assertEqual(model.describe_change(data, {"recipes": {}, "undo_log": {"b": 2}}), {})

    def test_non_dict_sections_show_before_and_after(self):
        self.assertEqual(model.describe_change({"x": [1]}, {"x": [1, 2]}), {"x": {"before": [1], "after": [1, 2]}})


class ValidationMessageTests(unittest.TestCase):
    def setUp(self):
        self.today = "2026-01-31"
        self.data = model.change(model.migrate(model.empty()), "upsert_recipe",
                                 {"recipe_id": "testrecept", "name": "Testrecept", "notes": "Notitie"}, self.today)

    def test_recipe_notes_can_be_cleared_with_null(self):
        data = model.change(self.data, "upsert_recipe", {"recipe_id": "testrecept", "notes": None}, self.today)
        self.assertEqual(data["recipes"]["testrecept"]["notes"], "")

    def test_schedule_recipe_without_expected_explains_itself(self):
        with self.assertRaisesRegex(ValueError, "expected"):
            model.change(self.data, "schedule_recipe", {"date": self.today, "recipe_id": "testrecept"}, self.today)


class StorageLocationTests(unittest.TestCase):
    today = "2026-01-31"

    def legacy(self):
        data = model.migrate(model.empty())
        for key in ("storage_locations", "storage_location_order", "location_schema"):
            data.pop(key)
        data["stock"] = {
            "Pasta": {"quantity": 2, "unit": "pak", "storage_location": "Kelder"},
            "Melk": {"quantity": 1, "unit": "pak", "storage_location": "koelkast"},
            "Bier": {"quantity": 6, "unit": "fles", "storage_location": "Schuur"},
            "Zout": {"quantity": 1, "unit": "pot", "category": "Kruiden"},
        }
        return data

    def test_migration_keeps_layout_and_unknown_names(self):
        data = model.migrate(self.legacy())
        self.assertEqual(model.migrate(data), data)
        names = [loc["name"] for loc in model.location_records(data)]
        self.assertEqual(names, ["Kelder", "Keuken", "Koelkast", "Vriezer", "Schuur"])
        stock = data["stock"]
        self.assertEqual((stock["Pasta"]["storage_location"], stock["Pasta"]["storage_location_id"]), ("Kelder", "loc-kelder"))
        self.assertEqual(stock["Melk"]["storage_location"], "Koelkast")
        self.assertEqual(stock["Bier"]["storage_location"], "Schuur")
        self.assertNotIn("storage_location_id", stock["Zout"])
        self.assertEqual(stock["Zout"]["category"], "Kruiden")
        self.assertEqual(stock["Pasta"]["category"], "Droge voorraad")  # pinned from the old keyword rule
        self.assertEqual(stock["Pasta"]["quantity"], 2)

    def test_set_stock_by_name_or_id_and_rejects_unknown(self):
        data = model.migrate(self.legacy())
        data = model.change(data, "set_stock", {"name": "Zout", "storage_location": "keuken"}, self.today)
        self.assertEqual(data["stock"]["Zout"]["storage_location_id"], "loc-keuken")
        data = model.change(data, "set_stock", {"name": "Zout", "storage_location_id": "loc-vriezer"}, self.today)
        self.assertEqual(data["stock"]["Zout"]["storage_location"], "Vriezer")
        data = model.change(data, "adjust_stock", {"name": "Zout", "delta": 1}, self.today)
        self.assertEqual(data["stock"]["Zout"]["storage_location_id"], "loc-vriezer")
        data = model.change(data, "set_stock", {"name": "Zout", "storage_location": None}, self.today)
        self.assertIsNone(data["stock"]["Zout"]["storage_location_id"])
        for payload in ({"storage_location": "Zolder"}, {"storage_location_id": "loc-x"}):
            with self.assertRaises(ValueError):
                model.change(data, "set_stock", {"name": "Zout", **payload}, self.today)

    def test_upsert_rename_order_and_delete(self):
        data = model.migrate(self.legacy())
        data = model.change(data, "upsert_storage_location", {"location_id": "loc-kelder", "name": "Voorraadkelder"}, self.today)
        self.assertEqual(data["stock"]["Pasta"]["storage_location"], "Voorraadkelder")
        data = model.change(data, "upsert_storage_location", {"name": "Zolder", "icon": "mdi:home-roof"}, self.today)
        new = [loc for loc in model.location_records(data) if loc["name"] == "Zolder"][0]
        self.assertEqual(new["icon"], "home-roof")
        for payload in ({"name": "zolder"}, {"name": "Alle"}, {"name": "X", "icon": "bad icon"}):
            with self.assertRaises(ValueError):
                model.change(data, "upsert_storage_location", payload, self.today)
        order = [loc["id"] for loc in model.location_records(data)][::-1]
        data = model.change(data, "set_storage_location_order", {"location_order": order}, self.today)
        self.assertEqual([loc["id"] for loc in model.location_records(data)], order)
        with self.assertRaises(ValueError):
            model.change(data, "set_storage_location_order", {"location_order": order[1:]}, self.today)
        with self.assertRaises(ValueError):
            model.change(data, "delete_storage_location", {"location_id": "loc-kelder"}, self.today)
        moved = model.change(data, "delete_storage_location", {"location_id": "loc-kelder", "replacement_location_id": "loc-keuken"}, self.today)
        self.assertEqual(moved["stock"]["Pasta"]["storage_location"], "Keuken")
        cleared = model.change(data, "delete_storage_location", {"location_id": "loc-kelder", "replacement_location_id": None}, self.today)
        self.assertIsNone(cleared["stock"]["Pasta"]["storage_location"])
        self.assertEqual(cleared["stock"]["Pasta"]["quantity"], 2)
        unused = model.change(data, "delete_storage_location", {"location_id": new["id"]}, self.today)
        self.assertNotIn(new["id"], unused["storage_locations"])

    def test_snapshot_lists_names_and_records(self):
        view = model.snapshot(model.migrate(self.legacy()), self.today)
        self.assertEqual(view["storage_locations"][:4], ["Kelder", "Keuken", "Koelkast", "Vriezer"])
        self.assertEqual(view["storage_location_records"][0], {"id": "loc-kelder", "name": "Kelder", "icon": "stairs-down"})
        self.assertIsNone(view["meal_registration_from"])


class RegistrationTimeTests(unittest.TestCase):
    def test_no_time_means_always_due(self):
        data = model.migrate(model.empty())
        self.assertIsNone(model.registration_time(data))
        self.assertTrue(model.registration_due(data, 0, 0))
        self.assertIsNone(model.snapshot(data, "2026-01-31")["meal_registration_from"])

    def test_time_setting_and_validation(self):
        data = model.change(model.migrate(model.empty()), "set_preferences",
                            {"preferences": {"meal_registration_from": "17:45"}}, "2026-01-31")
        self.assertEqual(model.registration_time(data), (17, 45))
        self.assertFalse(model.registration_due(data, 17, 44))
        self.assertTrue(model.registration_due(data, 17, 45))
        self.assertEqual(model.snapshot(data, "2026-01-31")["meal_registration_from"], "17:45")
        for value in ("25:00", "7:30", 1830):
            with self.assertRaises(ValueError):
                model.change(data, "set_preferences", {"preferences": {"meal_registration_from": value}}, "2026-01-31")
        data = model.change(data, "set_preferences", {"preferences": {"meal_registration_from": None}}, "2026-01-31")
        self.assertIsNone(model.registration_time(data))

if __name__ == "__main__":
    unittest.main()
