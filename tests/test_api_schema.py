import ast
import importlib.util
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/eetplanning"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


model = load("model")
api_schema = load("api_schema")

TODAY = "2027-01-15"


def registered_ops():
    """OPS from __init__.py without importing Home Assistant."""
    tree = ast.parse((ROOT / "__init__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "OPS" for t in node.targets):
            def parts(value):
                # A literal tuple plus tuples imported from model, e.g. (...) + CATEGORY_OPS + LOCATION_OPS.
                if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
                    return parts(value.left) + parts(value.right)
                if isinstance(value, ast.Name):
                    return tuple(getattr(model, value.id))
                return tuple(ast.literal_eval(value))
            return parts(node.value)
    raise AssertionError("OPS not found")


def supermarket_actions():
    source = (ROOT / "supermarkets/services.py").read_text(encoding="utf-8")
    return set(re.findall(r'^\s*action\("([a-z_]+)"', source, re.M))


TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: type(v) is int,
    "number": lambda v: type(v) in (int, float),
    "boolean": lambda v: type(v) is bool,
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def validate(value, schema, path="payload"):
    """Tiny JSON Schema subset validator; returns a list of errors."""
    errors = []
    kinds = schema.get("type")
    if kinds is not None:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(TYPES[k](value) for k in kinds):
            return [f"{path}: expected {kinds}, got {value!r}"]
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", len(value)):
            errors.append(f"{path}: length out of range")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: does not match {schema['pattern']}")
    if type(value) in (int, float):
        if value < schema.get("minimum", value) or value > schema.get("maximum", value):
            errors.append(f"{path}: {value} out of range")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", len(value)):
            errors.append(f"{path}: item count out of range")
        if schema.get("uniqueItems") and len(set(map(repr, value))) != len(value):
            errors.append(f"{path}: duplicate items")
        for i, item in enumerate(value):
            errors += validate(item, schema.get("items", {}), f"{path}[{i}]")
    if isinstance(value, dict):
        if len(value) > schema.get("maxProperties", len(value)):
            errors.append(f"{path}: too many properties")
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing {key}")
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            errors += validate(key, schema.get("propertyNames", {}), f"{path} key {key!r}")
            if key in props:
                errors += validate(item, props[key], f"{path}.{key}")
            elif extra is False:
                errors.append(f"{path}: unexpected {key}")
            elif isinstance(extra, dict):
                errors += validate(item, extra, f"{path}.{key}")
    if "anyOf" in schema and not any(not validate(value, s, path) for s in schema["anyOf"]):
        errors.append(f"{path}: matches none of anyOf")
    return errors


RECIPE = ("upsert_recipe", {"recipe_id": "testrecept", "name": "Testrecept"})
MILK = ("set_stock", {"name": "Melk", "quantity": 2, "unit": "pak"})
PRODUCT = ("upsert_product", {"product_id": "melk-test", "name": "Melk"})
CATEGORY = ("upsert_category", {"category_id": "cat-test", "name": "Testcategorie"})
PROFILE = ("upsert_store_profile", {"profile_id": "winkel-test", "name": "Testwinkel"})
LOCATION = ("upsert_storage_location", {"location_id": "loc-test", "name": "Testlocatie"})
PLAN_TODAY = ("set_plan", {"entries": [{"date": TODAY, "recipe_id": "testrecept"}]})

# Minimal prior state each example needs, as (operation, payload) steps.
PREPARE = {
    "set_plan": [RECIPE],
    "schedule_recipe": [RECIPE],
    "take_planned_freezer": [RECIPE, ("add_freezer", {"recipe_id": "testrecept", "portions": 2, "batch_id": "testbatch"}),
                             ("set_plan", {"entries": [{"date": TODAY, "recipe_id": "testrecept", "from_freezer": True, "servings": 1}]})],
    "swap_plan": [RECIPE, PLAN_TODAY],
    "finish_meal": [RECIPE, PLAN_TODAY],
    "add_freezer": [RECIPE],
    "set_freezer_note": [RECIPE, ("add_freezer", {"recipe_id": "testrecept", "portions": 2, "batch_id": "testbatch"})],
    "consume_freezer": [RECIPE, ("add_freezer", {"recipe_id": "testrecept", "portions": 2, "batch_id": "testbatch"})],
    "set_prep_task": [RECIPE, ("set_plan", {"entries": [{"date": TODAY, "recipe_id": "testrecept", "pantry_items": ["Melk klaarzetten"]}]})],
    "adjust_stock": [MILK],
    "record_stock_use": [MILK, ("upsert_recipe", {"recipe_id": "testrecept", "name": "Testrecept", "stock_items": ["Melk"]}), PLAN_TODAY],
    "undo_inventory": [MILK, ("adjust_stock", {"name": "Melk", "delta": -1, "undo_id": "test-undo-1"})],
    "add_product_to_stock": [PRODUCT],
    "delete_product": [PRODUCT],
    "delete_stock": [MILK],
    "delete_category": [CATEGORY],
    "set_category_order": [CATEGORY, ("delete_category", {"category_id": model.category_key("Overig")})],
    "delete_store_profile": [PROFILE],
    "set_default_store_profile": [PROFILE],
    "set_shopping_category": [CATEGORY],
    "set_shopping_item_link": [MILK],
    "set_store_override": [PROFILE],
    "delete_storage_location": [LOCATION],
    "set_storage_location_order": [LOCATION],
}


class ApiSchemaTests(unittest.TestCase):
    def test_every_registered_action_is_described(self):
        expected = {"get_data", "get_view", "get_category_settings", "get_recipe", "describe_actions",
                    *registered_ops(), *supermarket_actions()}
        self.assertEqual(set(api_schema.ACTIONS), expected)
        self.assertEqual(len(supermarket_actions()), 5)

    def test_data_changing_actions_accept_dry_run(self):
        for name in registered_ops():
            self.assertEqual(api_schema.ACTIONS[name]["payload"]["properties"]["dry_run"]["type"], "boolean", name)

    def test_preference_schema_matches_model(self):
        schema = api_schema.describe("set_preferences")["payload"]["properties"]["preferences"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), model.PREFERENCE_KEYS)
        self.assertEqual(schema["properties"]["assistant_notes"]["x-maxBytes"], model.ASSISTANT_NOTES_BYTES)
        # Exercise each preference type, including settings already used by older MCP clients.
        settings = {
            "week_pattern": {"day": ["item"]}, "standard_pantry": ["Rijst"], "milk_rule": "regel",
            "food_preferences": ["fruit"], "shopping_format": "lijst", "jumbo": {"enabled": False},
            "freezer_policy": "regel", "provisional_items": [], "oven_potato_portions": {},
            "jumbo_personal_week_offers": {"date": None}, "receipt_product_reference": {"A": {"name": "B"}},
            "receipt_exclusions": ["X"], "receipt_unresolved": {"Y": "check"}, "stock_policy": {},
            "freezer_batch_notes": {"id": "test"}, "shopping_category_order": ["Groente"],
            "shopping_route_notes": {"aisles": []}, "home_category_order": [], "home_category_review": {},
            "cellar_popup": {"enabled": True, "entity_id": "binary_sensor.door", "user_id": "id",
                             "user_name": "Test", "min_open_seconds": 0, "timeout_seconds": 3600},
            "shopping_favorites": ["Melk"], "meal_registration_from": "", "assistant_notes": {"vrije_sleutel": [1]},
        }
        self.assertEqual(set(settings), model.PREFERENCE_KEYS)
        self.assertEqual(validate(settings, schema), [])
        result = model.change(model.empty(), "set_preferences", {"preferences": settings}, TODAY)
        self.assertEqual(result["preferences"], settings)
        for key in settings:
            with self.subTest(key=key):
                invalid = {key: False}
                self.assertTrue(validate(invalid, schema))
                with self.assertRaises(ValueError):
                    model.change(model.empty(), "set_preferences", {"preferences": invalid}, TODAY)

    def test_invalid_preference_fields(self):
        schema = api_schema.PREFERENCES
        for invalid in (
            {"shopping_favorits": []}, {"standard_pantry": ["Melk", 3]}, {"meal_registration_from": "25:01"},
            {"receipt_product_reference": {"a": 4}}, {"freezer_batch_notes": {"a": []}},
            {"receipt_unresolved": {"a": None}}, {"cellar_popup": {"enabled": 1}},
            {"cellar_popup": {"entity_id": 1}}, {"cellar_popup": {"min_open_seconds": True}},
            {"cellar_popup": {"timeout_seconds": 3601}}, {"cellar_popup": {"user": "test"}},
        ):
            with self.subTest(patch=invalid):
                self.assertTrue(validate(invalid, schema))
                with self.assertRaises(ValueError):
                    model.change(model.empty(), "set_preferences", {"preferences": invalid}, TODAY)

    def test_examples_run_against_the_model(self):
        for name in registered_ops():
            with self.subTest(name):
                data = model.migrate(model.empty())
                for operation, payload in PREPARE.get(name, []):
                    data = model.change(data, operation, payload, TODAY)
                example = api_schema.ACTIONS[name]["example"]
                before = repr(data)
                model.change(data, name, example, TODAY)
                self.assertEqual(repr(data), before)

    def test_examples_match_their_schema(self):
        for name, entry in api_schema.ACTIONS.items():
            with self.subTest(name):
                self.assertTrue(entry["description"])
                if entry["payload"] is None:
                    self.assertIsNone(entry["example"])
                    continue
                self.assertEqual(entry["payload"]["type"], "object")
                self.assertEqual(validate(entry["example"], entry["payload"]), [])

    def test_validator_rejects_bad_payloads(self):
        schema = api_schema.ACTIONS["set_stock"]["payload"]
        self.assertTrue(validate({"quantity": 1}, schema))
        self.assertTrue(validate({"name": "Melk", "quantity": True}, schema))
        self.assertTrue(validate({"name": "Melk", "storage_location": 3}, schema))
        self.assertTrue(validate({"name": "Melk", "adjust": 1}, api_schema.ACTIONS["adjust_stock"]["payload"]))
        self.assertTrue(validate({"supermarket": "jumbo", "enabled": True, "x": 1}, api_schema.ACTIONS["set_supermarket"]["payload"]))

    def test_describe(self):
        listing = api_schema.describe()
        names = [x["name"] for x in listing["actions"]]
        self.assertEqual(names, sorted(api_schema.ACTIONS))
        self.assertEqual(set(listing["actions"][0]), {"name", "description"})
        entry = api_schema.describe("set_stock")
        self.assertEqual(entry["name"], "set_stock")
        self.assertEqual(entry["example"], api_schema.ACTIONS["set_stock"]["example"])
        self.assertIn("$schema", entry["payload"])
        self.assertIsNone(api_schema.describe("get_data")["payload"])
        entry["payload"]["properties"].clear()
        self.assertTrue(api_schema.ACTIONS["set_stock"]["payload"]["properties"])
        for bad in ("bestaat_niet", 3):
            with self.assertRaises(ValueError):
                api_schema.describe(bad)


if __name__ == "__main__":
    unittest.main()
