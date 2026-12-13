"""Machine-readable payload schemas for every Eetplanning action.

Plain dicts in JSON Schema (draft 2020-12) style, served by the read-only
`describe_actions` action so API clients do not have to guess from prose.
The validation in `model.py` (and the voluptuous schemas of the supermarket
actions) is the source of truth; keep these schemas in step with it.

Conventions:
- Payloads of the data-changing actions are not closed: the model ignores
  unknown keys, so no `additionalProperties: false` is claimed there. The
  supermarket actions do reject unknown keys.
- A "text" is a string with at least one non-space character; surrounding
  whitespace is stripped and the length limit applies before stripping.
- Quantities allow at most three decimal places, prices at most two.

No Home Assistant imports and no relative imports: tests load this file directly.
"""
from copy import deepcopy

DIALECT = "https://json-schema.org/draft/2020-12/schema"


def _text(limit, description=None):
    schema = {"type": "string", "minLength": 1, "maxLength": limit, "pattern": "\\S"}
    if description:
        schema["description"] = description
    return schema


def _nullable(schema, description=None):
    """Allow null next to the given schema."""
    result = deepcopy(schema)
    kind = result.get("type")
    if isinstance(kind, str):
        result["type"] = [kind, "null"]
    elif isinstance(kind, list) and "null" not in kind:
        result["type"] = [*kind, "null"]
    if "enum" in result and None not in result["enum"]:
        result["enum"] = [*result["enum"], None]
    if description:
        result["description"] = description
    return result


def _clearable(limit, description=None):
    """Optional text that null or an empty string clears."""
    schema = {"type": ["string", "null"], "maxLength": limit,
              "description": "Null or an empty string clears the value."}
    if description:
        schema["description"] = description + " Null or an empty string clears the value."
    return schema


def _quantity(low=0, high=1000000, description=None, places=3):
    schema = {"type": "number", "minimum": low, "maximum": high,
              "description": f"At most {places} decimal places."}
    if description:
        schema["description"] = f"{description} At most {places} decimal places."
    return schema


def _integer(low, high, description=None):
    schema = {"type": "integer", "minimum": low, "maximum": high}
    if description:
        schema["description"] = description
    return schema


def _obj(properties, required=(), description=None, closed=False, **extra):
    schema = {"type": "object", "properties": properties}
    if required:
        schema["required"] = list(required)
    if closed:
        schema["additionalProperties"] = False
    if description:
        schema["description"] = description
    schema.update(extra)
    return schema


DATE = {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "format": "date",
        "description": "ISO date YYYY-MM-DD."}
TODAY = {**DATE, "description": "ISO date YYYY-MM-DD; must be today. Defaults to today."}
URL = {"type": ["string", "null"], "maxLength": 2048,
       "description": "HTTP(S) web address without credentials; null or an empty string clears it."}
EAN = {"type": ["string", "null"], "pattern": "^$|^[0-9]{8}$|^[0-9]{12,14}$",
       "description": "EAN/GTIN as a string of 8, 12, 13 or 14 digits (keeps leading zeros). Null or empty clears it."}
PRICE = _nullable(_quantity(0, 100000, "Price in EUR.", places=2))
UNDO_ID = _text(64, "Unique client-chosen ID; lets undo_inventory reverse this action once. Reusing an ID is rejected.")
DRY_RUN = {"type": "boolean", "default": False,
           "description": "Validate and return the change summary without saving. Requires return_response: true."}
STOCK_AMOUNTS = {"type": "object", "maxProperties": 30, "propertyNames": {"maxLength": 100, "pattern": "\\S"},
                 "additionalProperties": _quantity(0.001),
                 "description": "Maps stock article names to quantities in the article's stock unit."}
PLAN_IDENTITY = _nullable(_obj(
    {"recipe_id": {"type": ["string", "null"]}, "label": {"type": ["string", "null"]},
     "from_freezer": {"const": True}, "freezer_allocations": {"type": "array", "items": {"type": "object"}}},
    ("recipe_id", "label"),
    "Copy plan_identity exactly as returned by the sensor or get_data view; null for an empty date. Compared for equality.",
))
PORTIONS = {
    "servings": _nullable(_integer(1, 100), "People eating. Null keeps the recipe's base servings."),
    "planned_freezer_portions": _integer(0, 100, "Extra portions to cook for the freezer. Needs servings; servings + planned_freezer_portions <= 100."),
}
INGREDIENT = _obj({
    "name": _text(500),
    "quantity": _nullable(_quantity(0.001), "Amount for base_servings, or null if unknown."),
    "unit": {"type": ["string", "null"], "maxLength": 32, "description": "Null or empty means no unit."},
    "scale": {"type": "boolean", "default": True, "description": "Scale with servings. Scalable quantities require base_servings."},
    "stock_name": {"type": ["string", "null"], "maxLength": 100, "description": "Existing stock article name; null or empty for none."},
    "product_id": {"type": ["string", "null"], "maxLength": 100, "description": "Existing library product ID; null or empty for none."},
    "alternative_product_ids": {"type": "array", "maxItems": 30, "items": _text(100),
                                "description": "Existing library product IDs."},
}, ("name",))
PLAN_ENTRY = _obj({
    "date": DATE,
    "recipe_id": {"type": ["string", "null"], "description": "Existing recipe ID. Omit or null to plan a label instead."},
    "label": _text(500, "Required when there is no recipe_id, e.g. eating elsewhere."),
    "from_freezer": {"type": "boolean", "description": "Eat already frozen portions; reserves freezer batches. Needs servings and planned_freezer_portions 0."},
    **PORTIONS,
    "thaw_items": {"type": "array", "maxItems": 20, "items": _text(200)},
    "pantry_items": {"type": "array", "maxItems": 20, "items": _text(200)},
    "shopping_items": {"type": "array", "maxItems": 50, "items": _text(200),
                       "description": "Exact shopping list names required for this meal."},
    "stock_amounts": STOCK_AMOUNTS,
    "thaw_stock": {"type": "object", "maxProperties": 20,
                   "description": "Keyed by an item of thaw_items; checking that task deducts the stock.",
                   "additionalProperties": _obj({
                       "name": _text(100, "Existing stock article; each article once."),
                       "amount": _quantity(0.001),
                       "unit": {"type": "string", "description": "Optional check; must equal the article's unit."},
                   }, ("name", "amount"))},
}, ("date",), "Recipe fields other than date/recipe_id/label apply to recipe days only; omitted fields keep their values when the recipe is unchanged.")
OVERRIDE = _obj({
    "category_id": {"type": ["string", "null"], "description": "Existing category ID."},
    "position": _nullable(_integer(-1000000, 1000000), "Lower comes first; 1000000 is last."),
}, description="Both null removes the override.")
OVERRIDE_TARGET = {"type": "string", "maxLength": 600, "pattern": "^(product|stock|name):.",
                   "description": "product:<product_id>, stock:<stock article name> or name:<shopping item text>."}

STOCK_FIELDS = {
    "storage_location": {"type": ["string", "null"], "maxLength": 60,
                         "description": "Name of an existing storage location (case-insensitive), or null to clear. See get_data storage_locations."},
    "storage_location_id": {"type": ["string", "null"], "maxLength": 100,
                            "description": "ID of an existing storage location, or null to clear. Takes precedence over storage_location."},
    "unit": _text(32),
    "minimum": _quantity(0, description="Replenishment threshold."),
    "target_quantity": _nullable(_quantity()),
    "minimum_locked": {"type": "boolean"},
    "step": _quantity(0.001, description="Quantity per withdrawal."),
    "package_size": _quantity(0.001, description="Stock units per purchase pack."),
    "package_unit": _text(32),
    "package_price": PRICE,
    "comparison_size": _quantity(0.001, description="Comparable content per stock unit."),
    "comparison_unit": _text(32),
    "comparison_group": _text(100),
    "portion_size": _nullable(_quantity(0.001), "Stock units per serving. Required for display_mode portions."),
    "display_mode": {"enum": ["stock", "packages", "portions", "comparison"]},
    "category": _text(60, "Category name; unknown names create a category."),
    "category_id": {"type": "string", "description": "Existing category ID; overrides category."},
    "brand": _clearable(100),
    "product_text": _clearable(1000),
    "product_url": URL,
    "ean": EAN,
}
PRODUCT_FIELDS = {
    "category": _clearable(60, "Category name; unknown names create a category."),
    "category_id": {"type": "string", "description": "Existing category ID; overrides category."},
    "brand": _clearable(100),
    "product_text": _clearable(1000),
    "unit": _clearable(32),
    "package_unit": _clearable(32),
    "comparison_unit": _clearable(32),
    "comparison_group": _clearable(100),
    "receipt_size_text": _clearable(200),
    "package_size": _nullable(_quantity(0.001)),
    "comparison_size": _nullable(_quantity(0.001)),
    "stock_quantity_per_package": _nullable(_quantity(0.001), "Stock units in one pack, in the linked article's unit. Cleared when unlinked."),
    "package_price": PRICE,
    "receipt_reference_price": PRICE,
    "product_url": URL,
    "image_url": {**URL, "description": "Direct HTTPS image address; null or an empty string clears it."},
    "ean": EAN,
    "receipt_aliases": {"type": "array", "maxItems": 100, "items": _text(200),
                        "description": "Replaces the complete alias list."},
    "stock_name": {"type": ["string", "null"], "maxLength": 100,
                   "description": "Existing stock article to link, or null to unlink. Use add_product_to_stock to create one."},
}


def _change(description, properties, required=(), example=None, **extra):
    """A data-changing action: every one accepts dry_run."""
    return {"description": description,
            "payload": _obj({**properties, "dry_run": DRY_RUN}, required, **extra),
            "example": example}


PREFERENCES = {
    "type": "object",
    "description": "Supply only keys to replace. Omitted preferences are retained, including legacy keys.",
    "additionalProperties": False,
    "properties": {
        **{key: {"type": "array", "items": {"type": "string"}} for key in (
            "standard_pantry", "shopping_favorites", "food_preferences", "provisional_items",
            "receipt_exclusions", "shopping_category_order", "home_category_order",
        )},
        **{key: {"type": "string"} for key in ("milk_rule", "shopping_format", "freezer_policy")},
        **{key: {"type": "object"} for key in (
            "week_pattern", "jumbo", "oven_potato_portions", "jumbo_personal_week_offers",
            "stock_policy", "shopping_route_notes", "home_category_review",
        )},
        "receipt_product_reference": {"type": "object", "additionalProperties": {"type": "object"}},
        "receipt_unresolved": {"type": "object", "additionalProperties": {"type": "string"}},
        "freezer_batch_notes": {"type": "object", "additionalProperties": {"type": "string"}},
        "cellar_popup": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "entity_id": {"type": "string"}, "user_id": {"type": "string"}, "user_name": {"type": "string"},
                "enabled": {"type": "boolean"},
                "min_open_seconds": {"type": "integer", "minimum": 0, "maximum": 300},
                "timeout_seconds": {"type": "integer", "minimum": 0, "maximum": 3600},
            },
        },
        "meal_registration_from": {
            "type": ["string", "null"], "pattern": "^(([01][0-9]|2[0-3]):[0-5][0-9])?$", "maxLength": 5,
            "description": "Highlight registration from HH:MM. Null or an empty string means always.",
        },
        "assistant_notes": {
            "type": "object",
            "description": "Free-form JSON object. Maximum 20480 bytes of compact UTF-8 JSON, including braces.",
            "x-maxBytes": 20480,
        },
    },
}


ACTIONS = {
    "get_data": {
        "description": "Return the stored database (recipes, plan, freezer, history, preferences, stock, products). Takes no payload.",
        "payload": None, "example": None},
    "get_view": {
        "description": "Return the full dashboard view, including revision, stock, products, prices, recipes, "
                       "planning and freezer batches. Takes no payload. Compare revision with the meal sensor.",
        "payload": None, "example": None},
    "get_category_settings": {
        "description": "Return categories, home category order, store profiles, default profile and shopping links. Takes no payload.",
        "payload": None, "example": None},
    "get_recipe": {
        "description": "Return one recipe with instructions, ingredients, rating, link and its latest 30 registered meals.",
        "payload": _obj({"recipe_id": _text(64)}, ("recipe_id",)),
        "example": {"recipe_id": "testrecept"}},
    "describe_actions": {
        "description": "Without payload list all actions; with an action name return its payload schema and an example. Read-only.",
        "payload": _obj({"action": {"type": "string", "description": "Action name without the eetplanning. prefix."}}),
        "example": {"action": "set_stock"}},

    "upsert_recipe": _change(
        "Create or update a recipe. Omitted fields keep their stored values.",
        {"recipe_id": _text(64),
         "name": _text(500, "Required for a new recipe."),
         "category": _text(500),
         "notes": {"type": ["string", "null"], "maxLength": 500, "description": "Empty string or null clears the notes."},
         "ingredients": {"type": "array", "maxItems": 100, "items": _text(500),
                         "description": "Legacy text list. Rejected when it would replace structured ingredient_amounts."},
         "preparation_minutes": _nullable(_integer(1, 1440), "Total preparation time."),
         "base_servings": _nullable(_integer(1, 100)),
         "ingredient_amounts": {"type": "array", "maxItems": 100, "items": INGREDIENT,
                                "description": "Replaces the list and regenerates ingredients text."},
         "instructions": {"type": "array", "maxItems": 100, "items": _text(2000), "description": "Ordered steps."},
         "rating": _nullable(_integer(1, 5)),
         "stock_items": {"type": "array", "maxItems": 30, "items": _text(100), "description": "Exact stock article names."},
         "recipe_url": URL,
         "stock_amounts": STOCK_AMOUNTS},
        ("recipe_id",), {"recipe_id": "testrecept", "name": "Testrecept"}),
    "set_plan": _change(
        "Set plan entries for the given dates only; completed dates cannot be changed.",
        {"entries": {"type": "array", "maxItems": 31, "items": PLAN_ENTRY, "description": "Each date at most once."}},
        ("entries",), {"entries": [{"date": "2027-01-15", "recipe_id": "testrecept"}]}),
    "schedule_recipe": _change(
        "Plan a recipe on one unfinished date from today onwards, guarded against concurrent changes. No stock or shopping changes.",
        {"date": DATE,
         "recipe_id": _text(64),
         "expected": PLAN_IDENTITY,
         "from_freezer": {"type": "boolean"},
         **PORTIONS,
         "expected_portions": _obj({"servings": {"type": ["integer", "null"]},
                                    "planned_freezer_portions": {"type": "integer"}},
                                   ("servings", "planned_freezer_portions"),
                                   "Current servings and planned_freezer_portions of the date; compared for equality."),
         "stock_amounts": {**STOCK_AMOUNTS, "description": "Day-specific extra stock quantities; articles must exist."},
         "expected_stock_amounts": {"type": "object", "description": "Current stock_amounts of the date; compared for equality."},
         "replace": {"type": "boolean", "description": "Must be true to replace a different existing meal."}},
        ("date", "recipe_id", "expected"),
        {"date": "2027-01-15", "recipe_id": "testrecept", "expected": None}),
    "take_planned_freezer": _change(
        "Withdraw the freezer portions reserved for today's planned frozen meal. Repeat calls do nothing.",
        {"date": {**DATE, "description": "Must be today."}, "recipe_id": {"type": "string"}},
        ("date", "recipe_id"), {"date": "2027-01-15", "recipe_id": "testrecept"}),
    "swap_plan": _change(
        "Swap two complete plan entries from today onwards; an empty day moves too. Does not change inventory.",
        {"first_date": DATE, "second_date": DATE,
         "expected_first": PLAN_IDENTITY, "expected_second": PLAN_IDENTITY},
        ("first_date", "second_date"), {"first_date": "2027-01-15", "second_date": "2027-01-16"}),
    "finish_meal": _change(
        "Register a planned recipe meal as eaten, optionally freezing portions and deducting confirmed stock. Once per date.",
        {"date": {**DATE, "description": "Today or earlier; defaults to today. Stock deductions need today."},
         "recipe_id": {"type": "string", "description": "Must match the planned recipe; label-only days cannot be registered."},
         "rating": _nullable(_integer(1, 5), "Also updates the recipe rating."),
         "portions": _integer(0, 100, "Portions frozen. Defaults to the planned planned_freezer_portions; must be 0 for a meal from the freezer."),
         "freezer_note": {"type": ["string", "null"], "maxLength": 500, "description": "Batch note; requires portions > 0."},
         "stock_usage": {"type": "array", "maxItems": 100, "items": _obj({
             "name": _text(100), "amount": _quantity(0.001),
             "expected": _obj({"quantity": {"type": ["number", "null"]}, "unit": {"type": "string"}},
                              description="Current stock count; rejected when it differs."),
         }, ("name", "amount"))}},
        ("recipe_id",), {"date": "2027-01-15", "recipe_id": "testrecept"}),
    "add_freezer": _change(
        "Add a freezer batch of an existing recipe.",
        {"recipe_id": {"type": "string"},
         "portions": _integer(1, 100),
         "frozen_on": {**DATE, "description": "Today or earlier; defaults to today."},
         "batch_id": {"type": "string", "description": "Optional new unique ID; generated when omitted."},
         "note": {"type": ["string", "null"], "maxLength": 500}},
        ("recipe_id", "portions"), {"recipe_id": "testrecept", "portions": 2}),
    "set_freezer_note": _change(
        "Set or clear the note of a freezer batch. Does not change the quantity.",
        {"batch_id": _text(100),
         "note": {"type": ["string", "null"], "maxLength": 500, "description": "Null, empty or omitted clears the note."}},
        ("batch_id",), {"batch_id": "testbatch", "note": "Zonder saus"}),
    "consume_freezer": _change(
        "Take portions from a freezer batch; reserved portions cannot be taken.",
        {"batch_id": {"type": "string"},
         "portions": {"type": "integer", "minimum": 1, "default": 1, "description": "At most the unreserved portions."},
         "undo_id": UNDO_ID},
        ("batch_id",), {"batch_id": "testbatch", "portions": 1}),
    "set_preferences": _change(
        "Replace supplied preference keys only. Unknown keys are rejected. Use assistant_notes for custom data.",
        {"preferences": PREFERENCES},
        ("preferences",), {"preferences": {"shopping_favorites": ["Melk"]}}),
    "set_prep_task": _change(
        "Check or uncheck a preparation task of today's unfinished meal; a linked thaw task deducts or restores stock.",
        {"date": TODAY, "recipe_id": {"type": "string"},
         "kind": {"enum": ["thaw_items", "pantry_items"]},
         "item": {"type": "string", "description": "Exact task text from the plan."},
         "done": {"type": "boolean"}},
        ("recipe_id", "kind", "item", "done"),
        {"recipe_id": "testrecept", "kind": "pantry_items", "item": "Melk klaarzetten", "done": True}),
    "set_stock": _change(
        "Create or update a stock article with an absolute counted quantity and metadata. Omitted fields keep their values.",
        {"name": _text(100),
         "new_name": _text(100, "Rename without merging."),
         "quantity": _nullable(_quantity(), "Counted quantity in stock units, or null if unknown."),
         "status": {"enum": ["unknown", "out"], "description": "Legacy; ignored when quantity is given. out = 0, unknown = null."},
         "expected_quantity": {"type": ["number", "null"], "description": "Current quantity; rejected when it differs or the article is new."},
         "expected_unit": {"type": "string", "description": "Current unit; rejected when it differs."},
         **STOCK_FIELDS},
        ("name",), {"name": "Melk", "quantity": 2, "unit": "pak"}),
    "adjust_stock": _change(
        "Change a counted stock quantity relatively; never below zero. Give one of steps, packages, portions or delta.",
        {"name": _text(100),
         "delta": _quantity(-1000000, description="Signed quantity in stock units."),
         "steps": _integer(-1000, 1000, "Signed number of steps."),
         "packages": _integer(-1000, 1000, "Signed number of packs."),
         "portions": _integer(-1000, 1000, "Signed number of portions; needs portion_size."),
         "undo_id": UNDO_ID},
        ("name",), {"name": "Melk", "delta": -1},
        anyOf=[{"required": ["delta"]}, {"required": ["steps"]}, {"required": ["packages"]}, {"required": ["portions"]}]),
    "record_stock_use": _change(
        "Record stock used for today's unfinished meal, once per article. Does not change the shopping list.",
        {"date": TODAY, "recipe_id": {"type": "string"},
         "name": _text(100, "Stock article belonging to the meal."),
         "mode": {"enum": ["use", "empty"]},
         "amount": _quantity(0.001, description="For mode use; defaults to the planned amount or the article's step."),
         "undo_id": UNDO_ID},
        ("recipe_id", "name", "mode"), {"recipe_id": "testrecept", "name": "Melk", "mode": "use", "amount": 1}),
    "undo_inventory": _change(
        "Undo an adjust_stock, record_stock_use or consume_freezer call by its undo_id, if nothing changed since. Once only.",
        {"undo_id": _text(64)}, ("undo_id",), {"undo_id": "test-undo-1"}),
    "upsert_product": _change(
        "Create or update a library product. Omitted fields keep their values; never changes stock counts.",
        {"product_id": _text(100, "Stable unique ID."), "name": _text(200, "Required for a new product."), **PRODUCT_FIELDS},
        ("product_id",), {"product_id": "melk-test", "name": "Melk"}),
    "add_product_to_stock": _change(
        "Link a library product to a stock article, creating the article with unknown quantity if needed. Never adds stock.",
        {"product_id": _text(100), "stock_name": _text(100),
         "unit": _text(32, "Required for a new article when the product has no unit."),
         "stock_quantity_per_package": _nullable(_quantity(0.001))},
        ("product_id", "stock_name"), {"product_id": "melk-test", "stock_name": "Melk", "unit": "pak"}),
    "delete_product": _change(
        "Delete a library product; the linked stock article and recipe ingredients stay.",
        {"product_id": _text(100), "expected_name": {"type": "string", "description": "Rejected when the stored name differs."}},
        ("product_id",), {"product_id": "melk-test"}),
    "delete_stock": _change(
        "Delete a stock article and its inventory references; blocked while withdrawn for an unfinished meal.",
        {"name": _text(100), "confirm": {"const": True},
         "expected_quantity": {"type": ["number", "null"]}, "expected_unit": {"type": "string"}},
        ("name", "confirm"), {"name": "Melk", "confirm": True}),

    "upsert_category": _change(
        "Create or update a central category with a unique name.",
        {"category_id": {"type": ["string", "null"], "maxLength": 100, "description": "Omit or null for a new generated ID."},
         "name": _text(60, "Required for a new category; not alle or onbekend."),
         "icon": {"type": "string", "maxLength": 80, "pattern": "^(mdi:)?[a-z0-9-]+$", "description": "MDI icon slug."},
         "color": {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}},
        (), {"name": "Testcategorie"}),
    "delete_category": _change(
        "Delete a category; a used category needs a replacement. At least one category remains.",
        {"category_id": {"type": "string"},
         "replacement_category_id": {"type": ["string", "null"], "description": "Required when the category is in use."}},
        ("category_id",), {"category_id": "cat-test"}),
    "set_category_order": _change(
        "Set the home category order.",
        {"category_order": {"type": "array", "uniqueItems": True, "items": {"type": "string"},
                            "description": "Every category ID exactly once."}},
        ("category_order",), {"category_order": ["cat-test"]}),
    "upsert_storage_location": _change(
        "Create, rename or re-icon a central storage location. Renaming updates the name on linked stock articles.",
        {"location_id": {"type": ["string", "null"], "maxLength": 100, "description": "Omit or null for a new generated ID."},
         "name": _text(60, "Required for a new location; unique; not alle or onbekend."),
         "icon": {"type": "string", "maxLength": 80, "pattern": "^(mdi:)?[a-z0-9-]+$", "description": "MDI icon slug."}},
        (), {"name": "Testlocatie", "icon": "map-marker-outline"}),
    "delete_storage_location": _change(
        "Delete a storage location. When stock articles use it, replacement_location_id is required: another location ID, or null to clear it on those articles.",
        {"location_id": {"type": "string"},
         "replacement_location_id": {"type": ["string", "null"], "description": "Required when the location is in use."}},
        ("location_id",), {"location_id": "loc-test"}),
    "set_storage_location_order": _change(
        "Set the display order of storage locations.",
        {"location_order": {"type": "array", "uniqueItems": True, "items": {"type": "string"},
                            "description": "Every storage location ID exactly once."}},
        ("location_order",), {"location_order": ["loc-kelder", "loc-keuken", "loc-koelkast", "loc-vriezer", "loc-test"]}),
    "upsert_store_profile": _change(
        "Create, update or duplicate a store profile. Omitted fields keep their values; overrides replaces the whole map.",
        {"profile_id": {"type": ["string", "null"], "maxLength": 100, "description": "Omit or null for a new generated ID."},
         "name": _text(100, "Required for a new profile; unique."),
         "duplicate_from": {"type": ["string", "null"], "description": "Existing profile to copy into a new profile_id."},
         "supermarket": {"type": ["string", "null"], "description": "Enabled supermarket ID, or null to unlink."},
         "category_order": {"type": "array", "uniqueItems": True, "items": {"type": "string"},
                            "description": "Existing category IDs."},
         "overrides": {"type": "object", "propertyNames": OVERRIDE_TARGET, "additionalProperties": OVERRIDE}},
        (), {"profile_id": "winkel-test", "name": "Testwinkel"}),
    "delete_store_profile": _change(
        "Delete a store profile.",
        {"profile_id": {"type": "string"},
         "replacement_profile_id": {"type": ["string", "null"],
                                    "description": "Required when deleting the default profile while others exist."}},
        ("profile_id",), {"profile_id": "winkel-test"}),
    "set_default_store_profile": _change(
        "Choose the default store profile.",
        {"profile_id": {"type": "string"}}, ("profile_id",), {"profile_id": "winkel-test"}),
    "set_shopping_category": _change(
        "Assign a category to a shopping item text, or clear it.",
        {"name": _text(500, "Shopping item text; matched case-insensitively."),
         "category_id": {"type": ["string", "null"], "description": "Existing category ID; null or omitted clears."}},
        ("name",), {"name": "Melk", "category_id": "cat-test"}),
    "set_shopping_item_link": _change(
        "Link a to-do shopping item to a library product and/or stock article. Does not change the to-do list.",
        {"uid": _text(200, "To-do item UID."),
         "summary": _text(500, "Current item text; required unless both links are null."),
         "product_id": {"type": ["string", "null"], "description": "Existing library product ID."},
         "stock_name": {"type": ["string", "null"], "description": "Existing stock article name."}},
        ("uid",), {"uid": "todo-test-1", "summary": "Melk", "stock_name": "Melk"}),
    "set_store_override": _change(
        "Set one category and/or position override in a store profile; both null removes it. Omitted fields keep their values.",
        {"profile_id": {"type": "string"}, "target": OVERRIDE_TARGET,
         "category_id": OVERRIDE["properties"]["category_id"], "position": OVERRIDE["properties"]["position"]},
        ("profile_id", "target"), {"profile_id": "winkel-test", "target": "name:melk", "position": 10}),

    "get_supermarkets": {
        "description": "Return the supermarket IDs with name, enabled state and capabilities. Takes no payload; no network.",
        "payload": None, "example": None},
    "set_supermarket": {
        "description": "Enable or disable a supermarket provider. Disabling keeps products and store profiles. No response.",
        "payload": _obj({"supermarket": {"type": "string", "description": "ID from get_supermarkets, e.g. jumbo."},
                         "enabled": {"type": "boolean"}}, ("supermarket", "enabled"), closed=True),
        "example": {"supermarket": "jumbo", "enabled": True}},
    "lookup_product": {
        "description": "Read a public supermarket product page and return a 10-minute preview_id. Saves nothing.",
        "payload": _obj({"product_url": {"type": "string", "pattern": "^https://", "description": "HTTPS link of an enabled supermarket."},
                         "product_id": {"type": "string", "description": "Existing library product; add product_url if it has no link."}},
                        closed=True, anyOf=[{"required": ["product_url"]}, {"required": ["product_id"]}]),
        "example": {"product_url": "https://www.jumbo.com/producten/voorbeeld-123456PAK"}},
    "import_product": {
        "description": "Create one library product without stock from a new-product lookup_product preview.",
        "payload": _obj({"preview_id": {"type": "string"},
                         "category_id": {"type": "string", "description": "Existing category ID."},
                         "include_price": {"type": "boolean", "default": False, "description": "Also store the online reference price."}},
                        ("preview_id",), closed=True),
        "example": {"preview_id": "voorbeeld-preview-id"}},
    "refresh_product": {
        "description": "Fill only empty fields of an existing library product from its lookup_product preview.",
        "payload": _obj({"preview_id": {"type": "string"}, "product_id": {"type": "string"},
                         "include_price": {"type": "boolean", "default": False}},
                        ("preview_id", "product_id"), closed=True),
        "example": {"preview_id": "voorbeeld-preview-id", "product_id": "melk-test"}},
}


def describe(name=None):
    """List all actions, or return one action's schema and example."""
    if name is None:
        return {"actions": [{"name": key, "description": ACTIONS[key]["description"]} for key in sorted(ACTIONS)]}
    if not isinstance(name, str) or name not in ACTIONS:
        raise ValueError(f"Onbekende actie: {name}. Vraag describe_actions zonder payload op voor alle namen.")
    entry = deepcopy(ACTIONS[name])
    if entry["payload"] is not None:
        entry["payload"] = {"$schema": DIALECT, **entry["payload"]}
    return {"name": name, **entry}
