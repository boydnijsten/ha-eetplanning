"""Pure domain model; no Home Assistant dependencies."""
import json
from copy import deepcopy
from datetime import date, timedelta
from calendar import monthrange
from uuid import uuid4
from hashlib import sha256
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from urllib.parse import urlsplit


def empty():
    return {"recipes": {}, "plan": {}, "freezer": {}, "history": {}, "preferences": {}, "products": {}, "product_schema": 1}


def day(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Use an ISO date (YYYY-MM-DD)")
    return value


def string(value, limit=500):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Invalid text")
    return value.strip()


def recipe_url(value):
    """Optional web URL, never a script or file URL."""
    if value is None or value == "":
        return None
    value = string(value, 2048)
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("Invalid recipe URL")
    parsed = urlsplit(value)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Recipe URL must be an HTTP(S) web address")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Expected integer {low}–{high}")
    return value


def stock_number(value, low=0, high=1000000, places=3):
    if type(value) not in (int, float):
        raise ValueError("Expected numeric quantity")
    try:
        n = Decimal(str(value))
        if not n.is_finite() or not Decimal(str(low)) <= n <= Decimal(str(high)):
            raise ValueError("Quantity out of range")
        if n != n.quantize(Decimal(1).scaleb(-places)):
            raise ValueError("Too many decimal places")
    except InvalidOperation as err:
        raise ValueError("Invalid quantity") from err
    return int(n) if n == n.to_integral_value() else float(n)


def stock_add(value, delta):
    return float(Decimal(str(value)) + Decimal(str(delta)))


def quality_date(frozen):
    d = date.fromisoformat(frozen)
    m = d.month + 2
    year = d.year + m // 12
    month = m % 12 + 1
    return date(year, month, min(d.day, monthrange(year, month)[1])).isoformat()


def freezer_note(value):
    return None if value is None or value == "" else string(value, 500)


def batch(data, recipe_id, portions, frozen_on, batch_id=None, note=None):
    if recipe_id not in data["recipes"]:
        raise ValueError("Unknown recipe")
    integer(portions, 1, 100)
    day(frozen_on)
    key = batch_id or uuid4().hex
    if key in data["freezer"]:
        raise ValueError("Batch already exists")
    data["freezer"][key] = {
        "recipe_id": recipe_id, "portions": portions, "frozen_on": frozen_on,
        "quality_date": quality_date(frozen_on),
    }
    if note is not None:
        data["freezer"][key]["note"] = freezer_note(note)
    return key


def legacy_stock_category(name):
    # Only used once by the location migration to pin categories older versions guessed on the fly.
    value = name.casefold()
    if any(x in value for x in ("pommes", "diepvries", "krieltjes", "friet")):
        return "Diepvries"
    if any(x in value for x in ("pasta", "rijst", "noedels", "couscous", "bloem")):
        return "Droge voorraad"
    if any(x in value for x in ("pot", "blik", "boontjes", "wortelen", "rode kool")):
        return "Potten & blikken"
    return "Overig"


DEFAULT_LOCATIONS = (("loc-kelder", "Kelder", "stairs-down"), ("loc-keuken", "Keuken", "silverware-fork-knife"),
                     ("loc-koelkast", "Koelkast", "fridge-outline"), ("loc-vriezer", "Vriezer", "snowflake"))
LOCATION_OPS = ("upsert_storage_location", "delete_storage_location", "set_storage_location_order")
TIME_PATTERN = r"([01][0-9]|2[0-3]):[0-5][0-9]"


def stock_record(data, name):
    """Normalize legacy status strings without inventing a quantity."""
    value = data.get("stock", {}).get(name)
    v = value if isinstance(value, dict) else {}
    unit = v.get("unit", "verpakking")
    return {"quantity": v.get("quantity", 0 if value == "out" else None),
            "unit": unit, "minimum": v.get("minimum", 1),
            "category": v.get("category") or "Overig",
            "step": v.get("step", 1), "package_size": v.get("package_size", 1),
            "package_unit": v.get("package_unit", "verpakking"),
            "package_price": v.get("package_price"),
            "comparison_size": v.get("comparison_size", 1),
            "comparison_unit": v.get("comparison_unit") or unit,
            "comparison_group": v.get("comparison_group") or name,
            "portion_size": v.get("portion_size"), "display_mode": v.get("display_mode", "stock"),
            "brand": v.get("brand"), "product_text": v.get("product_text"),
            "product_url": v.get("product_url"), "ean": v.get("ean"),
            "target_quantity": v.get("target_quantity"), "minimum_locked": v.get("minimum_locked", False),
            "storage_location": v.get("storage_location"), "storage_location_id": v.get("storage_location_id")}


def priced_stock(data, name):
    r = stock_record(data, name)
    price = r["package_price"]
    q, portion = r["quantity"], r["portion_size"]
    pack = Decimal(str(r["package_size"]))
    factor = Decimal(str(r["comparison_size"]))
    amount = None if q is None else Decimal(str(q))
    serving = None if portion is None else Decimal(str(portion))
    return {**r,
            "unit_price": None if price is None else round(float(Decimal(str(price)) / (pack * factor)), 4),
            "package_equivalent": None if amount is None else round(float(amount / pack), 6),
            "comparison_quantity": None if amount is None else float(amount * factor),
            "portions_available": None if amount is None or serving is None else int(amount // serving),
            "portions_per_package": None if serving is None else round(float(pack / serving), 6),
            "price_per_portion": None if serving is None or price is None else round(float(Decimal(str(price)) * serving / pack), 4)}


def stock_names(data):
    names = data.get("preferences", {}).get("standard_pantry", [])
    return list(dict.fromkeys([*[x for x in names if isinstance(x, str)], *data.get("stock", {})]))


PRODUCT_FIELDS = ("brand", "product_text", "product_url", "ean", "category", "unit",
                  "package_size", "package_unit", "package_price", "comparison_size", "comparison_unit", "comparison_group")
PRODUCT_IDENTITY = ("brand", "product_text", "product_url", "ean")
PRODUCT_METADATA = (*PRODUCT_IDENTITY, "package_price")


def product_key(prefix, name):
    return prefix + "-" + sha256(name.encode("utf-8")).hexdigest()[:32]


def legacy_product(data, name):
    r = stock_record(data, name)
    product = {k: deepcopy(r[k]) for k in PRODUCT_FIELDS}
    product.update(name=r["product_text"] or name, stock_name=name,
                   stock_quantity_per_package=r["package_size"], receipt_aliases=[])
    return product


# Central category identities are independent of storage and store routes.
CATEGORY_DEFAULTS = {
    "Groente, fruit & aardappelen": ("carrot", "#619b72"),
    "Vlees & vis": ("food-steak", "#ba765c"),
    "Kaas & vleeswaren": ("cheese", "#bc8b38"),
    "Brood & bakkerij": ("bread-slice-outline", "#b68862"),
    "Ontbijt, beleg & houdbare zuivel": ("bread-slice-outline", "#b8839e"),
    "Ontbijt & beleg": ("bread-slice-outline", "#b8839e"),
    "Houdbare zuivel": ("cup-outline", "#5b9eaa"),
    "Pasta, rijst & wereldkeuken": ("pasta", "#bc8b38"),
    "Potten & blikken": ("food-variant", "#68945b"),
    "Sauzen, kruiden & bakken": ("shaker-outline", "#ba765c"),
    "Zuivel & boter": ("cup-outline", "#5b9eaa"),
    "Dranken": ("cup-water", "#5b9eaa"),
    "Huishouden & baby": ("home-outline", "#8b7ab8"),
    "Snacks & snoep": ("cookie-outline", "#b88b48"),
    "Diepvries": ("snowflake", "#5596c6"),
    "Overig": ("dots-horizontal", "#8b939c"),
}
CATEGORY_OPS = ("upsert_category", "delete_category", "set_category_order",
                "upsert_store_profile", "delete_store_profile", "set_default_store_profile",
                "set_shopping_category", "set_shopping_item_link", "set_store_override")


def category_key(name):
    return "cat-" + sha256(name.casefold().encode("utf-8")).hexdigest()[:24]


def category_id_for(data, name, create=False):
    cats = data.setdefault("categories", {})
    name = string(name, 60)
    if name.casefold() in ("alle", "onbekend"):
        raise ValueError("Reserved category name")
    for key, record in cats.items():
        if record["name"].casefold() == name.casefold():
            return key
    if not create:
        raise ValueError("Unknown category: " + name)
    key = category_key(name)
    if key in cats:
        key = "cat-" + uuid4().hex
    icon, color = CATEGORY_DEFAULTS.get(name, ("tag-outline", "#78909c"))
    cats[key] = {"name": name, "icon": icon, "color": color}
    data.setdefault("category_order", []).append(key)
    return key


def require_category(data, key):
    key = string(key, 100)
    if key not in data.get("categories", {}):
        raise ValueError("Unknown category ID: " + key)
    return key


def category_order_ids(data, values, complete=False):
    if not isinstance(values, list):
        raise ValueError("category_order must be a list of IDs")
    ids = [require_category(data, key) for key in values]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate category ID")
    if complete and set(ids) != set(data["categories"]):
        raise ValueError("Include each category exactly once")
    return ids


def category_records(data):
    for record in data.get("products", {}).values():
        yield record
    for record in data.get("stock", {}).values():
        if isinstance(record, dict):
            yield record


def sync_category_records(data):
    # The legacy name is retained for existing clients; IDs are stable references.
    for record in category_records(data):
        name = record.get("category")
        if not name:
            record.pop("category_id", None)
            continue
        key = category_id_for(data, name, create=True)
        record["category"] = data["categories"][key]["name"]
        record["category_id"] = key
    for name in stock_names(data):
        category_id_for(data, stock_record(data, name)["category"], create=True)
    return data


def migrate_categories(data):
    if data.get("category_schema") == 1:
        return data
    data.setdefault("categories", {})
    data.setdefault("category_order", [])
    data.setdefault("store_profiles", {})
    data.setdefault("default_store_profile", None)
    data.setdefault("shopping_categories", {})
    data.setdefault("shopping_item_links", {})
    prefs = data.get("preferences", {})

    def saved_order(field):
        names = prefs.get(field)
        if not isinstance(names, list):
            return []
        ids = []
        for name in names:
            try:
                ids.append(category_id_for(data, name, create=True))
            except ValueError:
                # Legacy preferences are unvalidated. Keep invalid entries in the original preferences.
                continue
        return list(dict.fromkeys(ids))

    route = saved_order("shopping_category_order")
    home = saved_order("home_category_order")
    sync_category_records(data)
    if not data["categories"]:
        category_id_for(data, "Overig", create=True)
    if route and not data["store_profiles"]:
        notes = deepcopy(prefs.get("shopping_route_notes", {}))
        store = notes.get("store") if isinstance(notes, dict) else None
        name = store.strip() if isinstance(store, str) else ""
        data["store_profiles"]["store-legacy"] = {
            "name": name if 0 < len(name) <= 100 else "Winkel",
            "category_order": route, "overrides": {}, "notes": notes,
        }
        data["default_store_profile"] = "store-legacy"
    # Preserve the saved home order and append missing categories independently of the store.
    remaining = data["categories"].keys() - set(home)
    data["category_order"] = home + sorted(remaining, key=lambda k: data["categories"][k]["name"].casefold())
    data["category_schema"] = 1
    return data


def category_settings(data):
    return {key: deepcopy(data.get(key, default)) for key, default in
            (("categories", {}), ("category_order", []), ("store_profiles", {}),
             ("default_store_profile", None), ("shopping_categories", {}), ("shopping_item_links", {}))}


def shopping_name(value):
    return " ".join(string(value, 500).casefold().split())


def validate_override_key(data, key):
    key = string(key, 600)
    kind, sep, value = key.partition(":")
    if not sep or not value:
        raise ValueError("Override key must be product:ID, stock:NAME or name:NAME")
    if kind == "product" and value in data.get("products", {}):
        return key
    if kind == "stock" and value in stock_names(data):
        return key
    if kind == "name":
        return "name:" + shopping_name(value)
    raise ValueError("Unknown override target: " + key)


def category_change(data, operation, p):
    import re
    cats, profiles = data["categories"], data["store_profiles"]
    if operation == "upsert_category":
        key = string(p.get("category_id") or "cat-" + uuid4().hex, 100)
        old = cats.get(key, {})
        name = string(p.get("name", old.get("name")), 60)
        if name.casefold() in ("alle", "onbekend") or any(k != key and c["name"].casefold() == name.casefold() for k, c in cats.items()):
            raise ValueError("Duplicate or reserved category name")
        icon = string(p.get("icon", old.get("icon", "tag-outline")), 80).removeprefix("mdi:")
        color = string(p.get("color", old.get("color", "#78909c")), 7)
        if not re.fullmatch(r"[a-z0-9-]+", icon) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ValueError("Use an MDI icon and hex color")
        if key not in cats:
            data["category_order"].append(key)
        elif name != old["name"]:
            for stock_name in stock_names(data):
                if stock_record(data, stock_name)["category"] == old["name"]:
                    record = stock_record(data, stock_name)
                    record.update(category=name, category_id=key)
                    data.setdefault("stock", {})[stock_name] = record
            for record in category_records(data):
                if record.get("category_id") == key or record.get("category") == old["name"]:
                    record.update(category=name, category_id=key)
            # Old undo snapshots must not restore a renamed category.
            for action in data.get("undo_log", {}).values():
                if action.get("type") != "freezer" and any(isinstance(action.get(k), dict) and action[k].get("category") == old["name"] for k in ("before", "after")):
                    action["invalidated"] = True
        cats[key] = {"name": name, "icon": icon, "color": color}
    elif operation == "set_category_order":
        data["category_order"] = category_order_ids(data, p["category_order"], complete=True)
    elif operation == "delete_category":
        key = require_category(data, p["category_id"])
        replacement = p.get("replacement_category_id")
        used = any(record.get("category_id") == key or record.get("category") == cats[key]["name"] for record in category_records(data))
        used = used or any(stock_record(data, n)["category"] == cats[key]["name"] for n in stock_names(data))
        used = used or key in data["shopping_categories"].values() or any(key in v["category_order"] or any(o.get("category_id") == key for o in v["overrides"].values()) for v in profiles.values())
        if used or replacement is not None:
            replacement = require_category(data, replacement)
            if replacement == key:
                raise ValueError("Choose a different replacement category")
        if len(cats) == 1:
            raise ValueError("Keep at least one category")
        if replacement:
            for n in stock_names(data):
                if stock_record(data, n)["category"] == cats[key]["name"]:
                    record = stock_record(data, n)
                    record.update(category=cats[replacement]["name"], category_id=replacement)
                    data.setdefault("stock", {})[n] = record
            for record in category_records(data):
                if record.get("category_id") == key or record.get("category") == cats[key]["name"]:
                    record.update(category=cats[replacement]["name"], category_id=replacement)
            for name, value in list(data["shopping_categories"].items()):
                if value == key:
                    data["shopping_categories"][name] = replacement
            for v in profiles.values():
                v["category_order"] = list(dict.fromkeys(replacement if x == key else x for x in v["category_order"]))
                for o in v["overrides"].values():
                    if o.get("category_id") == key:
                        o["category_id"] = replacement
            for action in data.get("undo_log", {}).values():
                if action.get("type") != "freezer" and any(isinstance(action.get(k), dict) and action[k].get("category") == cats[key]["name"] for k in ("before", "after")):
                    action["invalidated"] = True
        data["category_order"].remove(key)
        del cats[key]
    elif operation == "upsert_store_profile":
        key = string(p.get("profile_id") or "store-" + uuid4().hex, 100)
        source = p.get("duplicate_from")
        if source is not None and (source not in profiles or key in profiles):
            raise ValueError("Choose an existing source and a new profile ID")
        old = deepcopy(profiles.get(source if source is not None else key, {}))
        name = string(p.get("name", old.get("name")), 100)
        if any(k != key and v["name"].casefold() == name.casefold() for k, v in profiles.items()):
            raise ValueError("Duplicate profile name")
        order = category_order_ids(data, p.get("category_order", old.get("category_order", data["category_order"])))
        overrides = deepcopy(old.get("overrides", {}))
        if "overrides" in p:
            if not isinstance(p["overrides"], dict):
                raise ValueError("Overrides must be an object")
            overrides = {}
            for target, value in p["overrides"].items():
                target = validate_override_key(data, target)
                if target in overrides or not isinstance(value, dict):
                    raise ValueError("Duplicate or invalid override")
                category = value.get("category_id")
                position = value.get("position")
                if category is not None:
                    category = require_category(data, category)
                if position is not None:
                    position = integer(position, -1000000, 1000000)
                if category is not None or position is not None:
                    overrides[target] = {"category_id": category, "position": position}
        provider = p.get("supermarket", old.get("supermarket"))
        if provider is not None and provider != old.get("supermarket") and provider not in data.get("enabled_supermarkets", []):
            raise ValueError("Schakel de supermarkt eerst in.")
        profiles[key] = {"name": name, "category_order": order, "overrides": overrides,
                         "notes": deepcopy(old.get("notes", {})), "supermarket": provider}
        if data.get("default_store_profile") is None:
            data["default_store_profile"] = key
    elif operation == "delete_store_profile":
        key = string(p["profile_id"], 100)
        if key not in profiles:
            raise ValueError("Unknown profile")
        if data.get("default_store_profile") == key:
            replacement = p.get("replacement_profile_id")
            if replacement is not None and (replacement == key or replacement not in profiles):
                raise ValueError("Unknown replacement profile")
            if len(profiles) > 1 and replacement is None:
                raise ValueError("Select a replacement default profile")
            data["default_store_profile"] = replacement
        del profiles[key]
    elif operation == "set_default_store_profile":
        key = string(p["profile_id"], 100)
        if key not in profiles:
            raise ValueError("Unknown profile")
        data["default_store_profile"] = key
    elif operation == "set_store_override":
        profile_id = string(p["profile_id"], 100)
        if profile_id not in profiles:
            raise ValueError("Unknown profile")
        target = validate_override_key(data, p["target"])
        overrides = profiles[profile_id]["overrides"]
        old = overrides.get(target, {})
        category = p.get("category_id", old.get("category_id"))
        position = p.get("position", old.get("position"))
        if category is not None:
            category = require_category(data, category)
        if position is not None:
            position = integer(position, -1000000, 1000000)
        if category is None and position is None:
            overrides.pop(target, None)
        else:
            overrides[target] = {"category_id": category, "position": position}
    elif operation == "set_shopping_category":
        name = shopping_name(p["name"])
        if p.get("category_id") is None:
            data["shopping_categories"].pop(name, None)
        else:
            data["shopping_categories"][name] = require_category(data, p["category_id"])
    elif operation == "set_shopping_item_link":
        uid = string(p["uid"], 200)
        product, stock = p.get("product_id"), p.get("stock_name")
        if product is not None and product not in data.get("products", {}):
            raise ValueError("Unknown product ID")
        if stock is not None and stock not in stock_names(data):
            raise ValueError("Unknown stock article")
        if product is None and stock is None:
            data["shopping_item_links"].pop(uid, None)
        else:
            data["shopping_item_links"][uid] = {"summary": string(p["summary"], 500), "product_id": product, "stock_name": stock}


def migrate(current):
    """One-time, idempotent migration. Preserve stock keys and all old data."""
    data = deepcopy(current)
    # Import notes recorded by older clients before native batch notes existed.
    notes = data.get("preferences", {}).get("freezer_batch_notes", {})
    if isinstance(notes, dict):
        for key in list(notes):
            value = notes[key]
            item = data.get("freezer", {}).get(key)
            if item is not None and isinstance(value, str) and value.strip() and len(value) <= 500:
                item.setdefault("note", value.strip())
                del notes[key]
    if data.get("product_schema") == 1:
        return migrate_tail(data)
    products = data.setdefault("products", {})
    prefs = data.get("preferences", {})
    stock = data.get("stock", {})
    by_name = {}
    for name in stock_names(data):
        by_name.setdefault(name.casefold(), []).append(name)
        raw = stock.get(name)
        if isinstance(raw, dict) and any(raw.get(k) is not None and raw.get(k) != "" for k in PRODUCT_METADATA):
            products.setdefault(product_key("legacy", name), legacy_product(data, name))
    refs = prefs.get("receipt_product_reference", {})
    excluded = prefs.get("receipt_exclusions", []) or []
    unresolved = prefs.get("receipt_unresolved", {}) or {}
    if isinstance(refs, dict):
        for alias, ref in refs.items():
            if not isinstance(alias, str) or not alias.strip() or alias in excluded or alias in unresolved:
                continue
            if not isinstance(ref, dict) or not isinstance(ref.get("name"), str) or not ref["name"].strip():
                continue
            name = ref["name"].strip()
            matches = by_name.get(name.casefold(), [])
            if len(matches) == 1:
                stock_name = matches[0]
                key = product_key("legacy", stock_name)
                product = products.setdefault(key, legacy_product(data, stock_name))
            else:
                key = product_key("receipt", alias)
                product = products.setdefault(key, {"name": name, "stock_name": None,
                                                   "stock_quantity_per_package": None, "receipt_aliases": []})
            aliases = product.setdefault("receipt_aliases", [])
            if alias not in aliases:
                aliases.append(alias)
            # Receipt values are references, not normal prices or confirmed pack sizes.
            if isinstance(ref.get("size"), str) and ref["size"].strip():
                product.setdefault("receipt_size_text", ref["size"])
            if type(ref.get("price")) in (int, float):
                try:
                    product.setdefault("receipt_reference_price", stock_number(ref["price"], 0, 100000, 2))
                except ValueError:
                    pass
            if not product.get("product_url") and ref.get("url"):
                try:
                    product["product_url"] = recipe_url(ref["url"])
                except (ValueError, TypeError):
                    pass
    # Only migrate explicit fixed-minimum agreements. Never infer a new threshold.
    policy = prefs.get("stock_policy", {})
    if isinstance(policy, dict):
        locked = policy.get("minimum_locked", [])
        method = str(policy.get("method", ""))
        for name, record in stock.items():
            explicit = isinstance(locked, list) and name in locked
            # Legacy Dutch policy: "<exact stock name> altijd minimaal ..., niet automatisch verlagen."
            clause = next((part for part in method.split(";") if
                           (name + " altijd minimaal ") in part and "niet automatisch verlagen" in part), "")
            if isinstance(record, dict) and (explicit or clause):
                record.setdefault("minimum_locked", True)
    data["product_schema"] = 1
    return migrate_tail(data)


def migrate_tail(data):
    if data.get("location_schema") != 1:
        # Pin the categories older versions derived from keywords, so nothing moves.
        for name, raw in data.get("stock", {}).items():
            if isinstance(raw, dict) and not raw.get("category"):
                raw["category"] = legacy_stock_category(name)
    return migrate_locations(migrate_categories(data))


def migrate_locations(data):
    """Turn the fixed location names into central records with stable IDs. Keep unknown names."""
    if data.get("location_schema") == 1:
        return data
    locations = data.setdefault("storage_locations", {})
    order = data.setdefault("storage_location_order", [])
    for key, name, icon in DEFAULT_LOCATIONS:
        if key not in locations:
            locations[key] = {"name": name, "icon": icon}
            order.append(key)
    for raw in data.get("stock", {}).values():
        if not isinstance(raw, dict):
            continue
        name = raw.get("storage_location")
        if not isinstance(name, str) or not name.strip():
            continue
        key = next((k for k, loc in locations.items() if loc["name"].casefold() == name.strip().casefold()), None)
        if key is None:
            key = "loc-" + uuid4().hex
            locations[key] = {"name": name.strip()[:60], "icon": "map-marker-outline"}
            order.append(key)
        raw["storage_location"] = locations[key]["name"]
        raw["storage_location_id"] = key
    data["location_schema"] = 1
    return data


def location_records(data):
    locations = data.get("storage_locations", {})
    return [{"id": key, **locations[key]} for key in data.get("storage_location_order", []) if key in locations]


def set_record_location(data, record, p):
    locations = data["storage_locations"]
    if "storage_location_id" in p:
        key = p["storage_location_id"]
        if key is not None and key not in locations:
            raise ValueError("Onbekende opslaglocatie-ID.")
    else:
        name = p["storage_location"]
        if name is None or name == "":
            key = None
        elif not isinstance(name, str):
            raise ValueError("Geef een opslaglocatie als tekst of null.")
        else:
            key = next((k for k, loc in locations.items() if loc["name"].casefold() == name.strip().casefold()), None)
            if key is None:
                raise ValueError("Onbekende opslaglocatie: " + name + ". Maak die eerst aan met upsert_storage_location.")
    record["storage_location_id"] = key
    record["storage_location"] = locations[key]["name"] if key else None


def location_change(data, operation, p):
    import re
    locations, order = data["storage_locations"], data["storage_location_order"]
    stock = [raw for raw in data.get("stock", {}).values() if isinstance(raw, dict)]
    if operation == "upsert_storage_location":
        key = string(p.get("location_id") or "loc-" + uuid4().hex, 100)
        old = locations.get(key, {})
        name = string(p.get("name", old.get("name")), 60)
        if name.casefold() in ("alle", "onbekend", "unknown") or any(
                k != key and loc["name"].casefold() == name.casefold() for k, loc in locations.items()):
            raise ValueError("Deze locatienaam bestaat al of is gereserveerd.")
        icon = string(p.get("icon", old.get("icon", "map-marker-outline")), 80).removeprefix("mdi:")
        if not re.fullmatch(r"[a-z0-9-]+", icon):
            raise ValueError("Gebruik een MDI-icoon, bijvoorbeeld fridge-outline.")
        if key not in locations:
            order.append(key)
        locations[key] = {"name": name, "icon": icon}
        for raw in stock:
            if raw.get("storage_location_id") == key:
                raw["storage_location"] = name
    elif operation == "delete_storage_location":
        key = string(p["location_id"], 100)
        if key not in locations:
            raise ValueError("Onbekende opslaglocatie-ID.")
        used = [raw for raw in stock if raw.get("storage_location_id") == key]
        if used:
            if "replacement_location_id" not in p:
                raise ValueError("Deze locatie is in gebruik. Geef replacement_location_id mee, of null om de locatie bij die artikelen leeg te maken.")
            replacement = p["replacement_location_id"]
            if replacement is not None and (replacement == key or replacement not in locations):
                raise ValueError("Kies een andere, bestaande vervangende locatie.")
            for raw in used:
                raw["storage_location_id"] = replacement
                raw["storage_location"] = locations[replacement]["name"] if replacement else None
        del locations[key]
        order.remove(key)
    else:
        new = p["location_order"]
        if not isinstance(new, list) or sorted(new) != sorted(locations) or len(set(new)) != len(new):
            raise ValueError("Geef elke opslaglocatie-ID precies één keer.")
        data["storage_location_order"] = list(new)


def registration_time(data, strict=False):
    """(hour, minute) from which today's meal registration is highlighted, or None for always."""
    import re
    value = data.get("preferences", {}).get("meal_registration_from")
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not re.fullmatch(TIME_PATTERN, value):
        if strict:
            raise ValueError("meal_registration_from moet een tijd als HH:MM zijn, of null om de knop altijd te laten opvallen.")
        return None
    hour, minute = value.split(":")
    return int(hour), int(minute)


# Validate incoming keys only. Legacy settings remain readable even when
# their type or name is no longer accepted for writes.
PREFERENCE_LISTS = {
    "standard_pantry", "shopping_favorites", "food_preferences", "provisional_items",
    "receipt_exclusions", "shopping_category_order", "home_category_order",
}
PREFERENCE_STRINGS = {"milk_rule", "shopping_format", "freezer_policy"}
PREFERENCE_OBJECTS = {
    "week_pattern", "jumbo", "oven_potato_portions", "jumbo_personal_week_offers",
    "receipt_product_reference", "receipt_unresolved", "stock_policy", "freezer_batch_notes",
    "shopping_route_notes", "home_category_review", "cellar_popup", "assistant_notes",
}
PREFERENCE_KEYS = PREFERENCE_LISTS | PREFERENCE_STRINGS | PREFERENCE_OBJECTS | {"meal_registration_from"}
ASSISTANT_NOTES_BYTES = 20 * 1024


def _validate_cellar_popup(settings):
    limits = {"min_open_seconds": 300, "timeout_seconds": 3600}
    for key, value in settings.items():
        if key in ("entity_id", "user_id", "user_name"):
            if not isinstance(value, str):
                raise ValueError(f"cellar_popup.{key} moet tekst zijn.")
        elif key == "enabled":
            if type(value) is not bool:
                raise ValueError("cellar_popup.enabled moet true of false zijn.")
        elif key in limits:
            if type(value) is not int or not 0 <= value <= limits[key]:
                raise ValueError(f"cellar_popup.{key} moet een geheel getal van 0 tot {limits[key]} zijn.")
        else:
            raise ValueError(f"Onbekend veld '{key}' in cellar_popup. Zie describe_actions.")


def validate_preferences(patch):
    """Check the entire update before merging any of its top-level keys."""
    if not isinstance(patch, dict):
        raise ValueError("Geef preferences als object op.")
    for key, value in patch.items():
        if key not in PREFERENCE_KEYS:
            allowed = ", ".join(sorted(PREFERENCE_KEYS))
            raise ValueError(f"Onbekende voorkeur '{key}'. Toegestaan zijn {allowed}.")
        if key in PREFERENCE_STRINGS and not isinstance(value, str):
            raise ValueError(f"{key} moet tekst zijn.")
        if key in PREFERENCE_LISTS and (
            not isinstance(value, list) or not all(isinstance(item, str) for item in value)
        ):
            raise ValueError(f"{key} moet een lijst met teksten zijn.")
        if key in PREFERENCE_OBJECTS and not isinstance(value, dict):
            raise ValueError(f"{key} moet een object zijn.")
        if key == "meal_registration_from":
            registration_time({"preferences": patch}, strict=True)
        elif key == "cellar_popup":
            _validate_cellar_popup(value)
        elif key == "receipt_product_reference" and not all(isinstance(v, dict) for v in value.values()):
            raise ValueError("Elke bonalias in receipt_product_reference moet naar een object verwijzen.")
        elif key in ("receipt_unresolved", "freezer_batch_notes") and not all(
            isinstance(v, str) for v in value.values()
        ):
            raise ValueError(f"Elke waarde in {key} moet tekst zijn.")
        elif key == "assistant_notes":
            try:
                encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
            except (TypeError, ValueError, RecursionError) as err:
                raise ValueError("Geef assistant_notes als geldig JSON-object op.") from err
            if len(encoded) > ASSISTANT_NOTES_BYTES:
                raise ValueError("assistant_notes mag maximaal 20 KiB (20.480 bytes) bevatten.")


def registration_due(data, hour, minute):
    start = registration_time(data)
    return start is None or (hour, minute) >= start


def product_record(data, product_id):
    product = data.get("products", {}).get(product_id)
    if not product:
        raise ValueError("Unknown library product")
    return deepcopy(product)


def product_view(product):
    result = deepcopy(product)
    price, pack, size = (product.get(k) for k in ("package_price", "package_size", "comparison_size"))
    result["unit_price"] = (round(float(Decimal(str(price)) / (Decimal(str(pack)) * Decimal(str(size)))), 4)
                            if price is not None and pack and size else None)
    return result


def update_product(data, p):
    key = string(p["product_id"], 100)
    product = deepcopy(data.get("products", {}).get(key, {"receipt_aliases": [], "stock_name": None,
                       "stock_quantity_per_package": None}))
    if "name" in p:
        product["name"] = string(p["name"], 200)
    if not product.get("name"):
        raise ValueError("A product needs a name")
    for field, limit in (("brand", 100), ("product_text", 1000), ("category", 60), ("unit", 32),
                         ("package_unit", 32), ("comparison_unit", 32), ("comparison_group", 100),
                         ("receipt_size_text", 200)):
        if field in p:
            v = p[field]
            product[field] = None if v is None or v == "" else string(v, limit)
    for field in ("package_size", "comparison_size", "stock_quantity_per_package"):
        if field in p:
            v = p[field]
            product[field] = None if v is None else stock_number(v, 0.001)
    for field in ("package_price", "receipt_reference_price"):
        if field in p:
            v = p[field]
            product[field] = None if v is None else stock_number(v, 0, 100000, 2)
    if "product_url" in p:
        product["product_url"] = recipe_url(p["product_url"])
    if "image_url" in p:
        image = recipe_url(p["image_url"])
        if image is not None and urlsplit(image).scheme != "https":
            raise ValueError("Product image URL must use HTTPS")
        product["image_url"] = image
    if "ean" in p:
        v = p["ean"]
        if v is None or v == "":
            product["ean"] = None
        else:
            v = string(v, 14)
            if len(v) not in (8, 12, 13, 14) or not v.isascii() or not v.isdigit():
                raise ValueError("EAN/GTIN must be 8, 12, 13 or 14 digits")
            product["ean"] = v
    if "receipt_aliases" in p:
        aliases = p["receipt_aliases"]
        if not isinstance(aliases, list) or len(aliases) > 100:
            raise ValueError("receipt_aliases must be a list of up to 100 strings")
        product["receipt_aliases"] = list(dict.fromkeys(string(x, 200) for x in aliases))
    if "stock_name" in p:
        target = p["stock_name"]
        if target is not None:
            target = string(target, 100)
            if target not in stock_names(data):
                raise ValueError("Unknown stock article; use add_product_to_stock")
        if target != product.get("stock_name") and "stock_quantity_per_package" not in p:
            product["stock_quantity_per_package"] = None
        product["stock_name"] = target
    if product.get("stock_name") is None:
        product["stock_quantity_per_package"] = None
    data.setdefault("products", {})[key] = product


def add_product_to_stock(data, p):
    key = string(p["product_id"], 100)
    product = product_record(data, key)
    name = string(p["stock_name"], 100)
    existing = stock_names(data)
    if name not in existing:
        if any(n.casefold() == name.casefold() for n in existing):
            raise ValueError("Use the existing stock article name")
        unit = string(p.get("unit") or product.get("unit"), 32)
        record = stock_record(data, name)
        record.update(unit=unit, quantity=None, category=product.get("category") or "Overig",
                      comparison_unit=unit, comparison_group=name)
        # New stock starts unknown. Product references never imply purchases.
        if unit == product.get("unit"):
            for field in ("package_size", "package_unit", "comparison_size", "comparison_unit"):
                if product.get(field) is not None:
                    record[field] = product[field]
        data.setdefault("stock", {})[name] = record
    conversion = p.get("stock_quantity_per_package")
    if "stock_quantity_per_package" not in p and product.get("stock_name") == name:
        conversion = product.get("stock_quantity_per_package")
    elif "stock_quantity_per_package" not in p and stock_record(data, name)["unit"] == product.get("unit"):
        conversion = product.get("package_size")
    update_product(data, {"product_id": key, "stock_name": name, "stock_quantity_per_package": conversion})


def delete_product(data, p):
    key = string(p["product_id"], 100)
    product = product_record(data, key)
    if "expected_name" in p and product["name"] != p["expected_name"]:
        raise ValueError("Product changed; refresh")
    # Legacy stock metadata is a compatibility copy, not a second product.
    # Remove that copy when its original library product is deleted.
    if key.startswith("legacy-"):
        for name, raw in data.get("stock", {}).items():
            if isinstance(raw, dict) and (key == product_key("legacy", name) or product.get("stock_name") == name):
                for field in PRODUCT_METADATA:
                    raw[field] = None
    del data["products"][key]
    for profile in data.get("store_profiles", {}).values():
        profile["overrides"].pop("product:" + key, None)
    for link in data.get("shopping_item_links", {}).values():
        if link.get("product_id") == key:
            link["product_id"] = None
    # Keep ingredients and stock links intact when a library product is deleted.
    for recipe in data.get("recipes", {}).values():
        for row in recipe.get("ingredient_amounts", []):
            if row.get("product_id") == key:
                row["product_id"] = None
            if key in (row.get("alternative_product_ids") or []):
                row["alternative_product_ids"] = [x for x in row["alternative_product_ids"] if x != key]


def delete_stock(data, p, today):
    name = string(p["name"], 100)
    if name not in stock_names(data):
        raise ValueError("Unknown stock article")
    if p.get("confirm") is not True:
        raise ValueError("Explicit confirmation required")
    record = stock_record(data, name)
    if "expected_quantity" in p and record["quantity"] != p["expected_quantity"]:
        raise ValueError("Stock quantity changed; review before deleting")
    if "expected_unit" in p and record["unit"] != p["expected_unit"]:
        raise ValueError("Stock unit changed; review before deleting")
    # Preserve finished meals and prevent removing inventory involved in an unfinished
    # withdrawal, including a linked thaw task that was already checked.
    for when, entry in data.get("plan", {}).items():
        if when in data.get("history", {}) or when < today:
            continue
        if name in entry.get("stock_used", {}) or any(
            link.get("name") == name and task in entry.get("thaw_items_done", [])
            for task, link in entry.get("thaw_stock", {}).items()
        ):
            raise ValueError("Stock already withdrawn for an unfinished meal; correct or finish that meal first")
    for product in data.get("products", {}).values():
        if product.get("stock_name") == name:
            product["stock_name"] = None
            product["stock_quantity_per_package"] = None
    prefs = data.get("preferences", {})
    for field in ("standard_pantry", "shopping_favorites"):
        if isinstance(prefs.get(field), list):
            prefs[field] = [x for x in prefs[field] if x != name]
    # Remove only inventory references; keep recipe ingredients and preparation text.
    for recipe in data.get("recipes", {}).values():
        for row in recipe.get("ingredient_amounts", []):
            if row.get("stock_name") == name:
                row["stock_name"] = None
        if isinstance(recipe.get("stock_items"), list):
            recipe["stock_items"] = [x for x in recipe["stock_items"] if x != name]
        recipe.get("stock_amounts", {}).pop(name, None)
    for when, entry in data.get("plan", {}).items():
        if when in data.get("history", {}) or when < today:
            continue
        entry.get("stock_amounts", {}).pop(name, None)
        links = entry.get("thaw_stock", {})
        for task in list(links):
            if links[task].get("name") == name:
                del links[task]
    # An old inventory undo must never recreate a deleted article.
    for action in data.get("undo_log", {}).values():
        if action.get("type") != "freezer" and action.get("key") == name:
            action["invalidated"] = True
    data.setdefault("stock", {}).pop(name, None)
    for profile in data.get("store_profiles", {}).values():
        profile["overrides"].pop("stock:" + name, None)
    for link in data.get("shopping_item_links", {}).values():
        if link.get("stock_name") == name:
            link["stock_name"] = None


def rename_stock(data, name, new_name):
    new_name = string(new_name, 100)
    if new_name == name:
        return
    if any(n != name and n.casefold() == new_name.casefold() for n in stock_names(data)):
        raise ValueError("Stock article already exists; merging is not supported")
    stock = data.setdefault("stock", {})
    if name not in stock:
        raise ValueError("Unknown stock article")
    stock[new_name] = stock.pop(name)
    for profile in data.get("store_profiles", {}).values():
        overrides = profile["overrides"]
        if "stock:" + name in overrides:
            overrides["stock:" + new_name] = overrides.pop("stock:" + name)
    for link in data.get("shopping_item_links", {}).values():
        if link.get("stock_name") == name:
            link["stock_name"] = new_name
    ledger = data.get("replenishment_ledger", {})
    if name in ledger and new_name not in ledger:
        ledger[new_name] = ledger.pop(name)
    for product in data.get("products", {}).values():
        if product.get("stock_name") == name:
            product["stock_name"] = new_name
    # Keep a stable legacy product ID if it has already been migrated.
    def replace_in_list(owner, key):
        if isinstance(owner.get(key), list):
            owner[key] = list(dict.fromkeys(new_name if x == name else x for x in owner[key]))
    prefs = data.get("preferences", {})
    for key in ("standard_pantry", "shopping_favorites"):
        replace_in_list(prefs, key)
    for recipe in data.get("recipes", {}).values():
        for row in recipe.get("ingredient_amounts", []):
            if row.get("stock_name") == name:
                row["stock_name"] = new_name
        replace_in_list(recipe, "stock_items")
        amounts = recipe.get("stock_amounts", {})
        if name in amounts:
            if new_name in amounts:
                raise ValueError("Both articles referenced in stock amounts")
            amounts[new_name] = amounts.pop(name)
    for entry in data.get("plan", {}).values():
        for key in ("pantry_items", "pantry_items_done"):
            replace_in_list(entry, key)
        for link in entry.get("thaw_stock", {}).values():
            if link.get("name") == name:
                link["name"] = new_name
        amounts = entry.get("stock_amounts", {})
        if name in amounts:
            if new_name in amounts:
                raise ValueError("Both articles referenced in stock amounts")
            amounts[new_name] = amounts.pop(name)
        used = entry.get("stock_used", {})
        if name in used:
            if new_name in used:
                raise ValueError("Both articles are referenced by this meal; cannot rename")
            used[new_name] = used.pop(name)
    for action in data.get("undo_log", {}).values():
        if action.get("type") != "freezer" and action.get("key") == name:
            action["key"] = new_name


def sync_legacy_product(data, name, p):
    """Keep old metadata-writing clients working without changing other variants."""
    if not any(k in p for k in PRODUCT_METADATA):
        return
    products = data.setdefault("products", {})
    key = product_key("legacy", name)
    # A renamed article retains the stable ID of its migrated product.
    linked_legacy = [k for k, v in products.items() if k.startswith("legacy-") and v.get("stock_name") == name]
    if key not in products and len(linked_legacy) == 1:
        key = linked_legacy[0]
    r = stock_record(data, name)
    if key in products:
        if products[key].get("stock_name") != name:
            raise ValueError("Legacy product no longer linked; use upsert_product")
        updates = {k: r[k] for k in PRODUCT_FIELDS if k in p}
        if "product_text" in p and r.get("product_text"):
            updates["name"] = r["product_text"]
        update_product(data, {"product_id": key, **updates})
    elif any(v.get("stock_name") == name for v in products.values()):
        raise ValueError("Use upsert_product for linked product metadata")
    elif any(r.get(k) is not None for k in PRODUCT_METADATA):
        products[key] = legacy_product(data, name)


def stock_amounts(value):
    if not isinstance(value, dict) or len(value) > 30:
        raise ValueError("stock_amounts must be an object with at most 30 articles")
    return {string(name, 100): stock_number(amount, 0.001) for name, amount in value.items()}


def thaw_links(data, value, items):
    if not isinstance(value, dict) or len(value) > 20:
        raise ValueError("thaw_stock must be an object keyed by thaw task")
    result = {}
    seen = set()
    for item, link in value.items():
        if item not in items or not isinstance(link, dict):
            raise ValueError("Unknown thaw task")
        name = string(link["name"], 100)
        if name not in stock_names(data) or name in seen:
            raise ValueError("Thaw stock must identify a unique existing article")
        seen.add(name)
        unit = stock_record(data, name)["unit"]
        if link.get("unit", unit) != unit:
            raise ValueError("Stock unit changed")
        result[item] = {"name": name, "amount": stock_number(link["amount"], 0.001), "unit": unit}
    return result


def deduct_for_meal(data, entry, name, amount, expected=None, source=None):
    if name not in stock_names(data):
        raise ValueError("Unknown stock article")
    used = entry.setdefault("stock_used", {})
    if name in used:
        raise ValueError("Stock already recorded for this meal: " + name)
    record = stock_record(data, name)
    if record["quantity"] is None:
        raise ValueError("Count the stock first: " + name)
    if expected is not None and (expected.get("quantity") != record["quantity"] or expected.get("unit") != record["unit"]):
        raise ValueError("Stock changed; review the amount: " + name)
    amount = stock_number(amount, 0.001)
    record["quantity"] = stock_number(stock_add(record["quantity"], -amount))
    data.setdefault("stock", {})[name] = record
    used[name] = {"mode": "use", "amount": amount, "unit": record["unit"], "remaining": record["quantity"]}
    if source is not None:
        used[name].update(source)


def plan_identity(entry):
    if entry is None:
        return None
    identity = {"recipe_id": entry.get("recipe_id"), "label": entry.get("label")}
    if entry.get("from_freezer"):
        identity["from_freezer"] = True
        identity["freezer_allocations"] = deepcopy(entry.get("freezer_allocations", []))
    return identity


def plan_started(entry):
    return bool(entry and any(entry.get(k) for k in ("stock_used", "thaw_items_done", "pantry_items_done", "freezer_taken")))


def meal_shortages(data, entry, amounts):
    result = []
    for name in recipe_stock(data, entry):
        if name in entry.get("stock_used", {}) or name not in stock_names(data):
            continue
        r = stock_record(data, name)
        required = amounts.get(name, r["step"])
        if r["quantity"] is not None and r["quantity"] < required:
            result.append({"name": name, "quantity": r["quantity"], "required": required, "unit": r["unit"]})
    return result


def freezer_reserved(data, exclude_date=None):
    reserved = {}
    for when, entry in data.get("plan", {}).items():
        if when == exclude_date or when in data.get("history", {}) or entry.get("freezer_taken"):
            continue
        for row in entry.get("freezer_allocations", []):
            key = row["batch_id"]
            reserved[key] = reserved.get(key, 0) + row["portions"]
    return reserved


def reserve_freezer(data, recipe_id, portions, when):
    reserved = freezer_reserved(data, when)
    remaining = portions
    result = []
    for key, batch in sorted(data.get("freezer", {}).items(), key=lambda item: (item[1]["quality_date"], item[1]["frozen_on"], item[0])):
        if batch["recipe_id"] != recipe_id:
            continue
        count = min(remaining, max(0, batch["portions"] - reserved.get(key, 0)))
        if count:
            result.append({"batch_id": key, "portions": count, "note": batch.get("note"), "frozen_on": batch["frozen_on"], "quality_date": batch["quality_date"]})
            remaining -= count
        if not remaining:
            return result
    raise ValueError("Not enough unreserved freezer portions")


def take_planned_freezer(data, entry, when):
    if not entry.get("from_freezer") or not entry.get("freezer_allocations"):
        raise ValueError("No frozen meal planned")
    if entry.get("freezer_taken"):
        return
    other = freezer_reserved(data, when)
    for row in entry["freezer_allocations"]:
        key, count = row["batch_id"], row["portions"]
        batch = data["freezer"].get(key)
        if not batch or batch["recipe_id"] != entry["recipe_id"] or batch["portions"] - other.get(key, 0) < count:
            raise ValueError("Reserved freezer portions unavailable; review planning")
        batch["portions"] -= count
        if not batch["portions"]:
            del data["freezer"][key]
    entry["freezer_taken"] = True


def portion_plan(entry):
    entry = entry or {}
    return {"servings": entry.get("servings"), "planned_freezer_portions": entry.get("planned_freezer_portions", 0)}


def validate_portions(servings, frozen):
    servings = None if servings is None else integer(servings, 1, 100)
    frozen = integer(frozen, 0, 100)
    if (servings is None and frozen) or (servings is not None and servings + frozen > 100):
        raise ValueError("Choose 1–100 total portions, including frozen portions")
    return {"servings": servings, "planned_freezer_portions": frozen}


def ingredient_requirements(recipe, entry):
    base = recipe.get("base_servings")
    portions = portion_plan(entry)
    total = portions["servings"] + portions["planned_freezer_portions"] if portions["servings"] is not None else base
    factor = Decimal(total) / Decimal(base) if base and total else Decimal(1)
    result = []
    for row in recipe.get("ingredient_amounts", []):
        quantity = row.get("quantity")
        if quantity is not None:
            quantity = float((Decimal(str(quantity)) * (factor if row.get("scale", True) else 1)).quantize(Decimal("0.001")))
        result.append({**row, "quantity": quantity})
    return result


def convert_ingredient_quantity(quantity, source, target):
    if quantity is None or not source or not target:
        return None
    aliases = {"stuks": "stuk", "l": "liter", "gram": "g", "kilogram": "kg", "milliliter": "ml"}
    source, target = aliases.get(source.lower(), source.lower()), aliases.get(target.lower(), target.lower())
    if source == target:
        return quantity
    physical = {"g": ("mass", Decimal(1)), "kg": ("mass", Decimal(1000)),
                "ml": ("volume", Decimal(1)), "liter": ("volume", Decimal(1000))}
    a, b = physical.get(source), physical.get(target)
    if a and b and a[0] == b[0]:
        return float((Decimal(str(quantity)) * a[1] / b[1]).quantize(Decimal("0.001")))
    return None


def planned_stock_amounts(data, entry):
    if entry.get("from_freezer"):
        amounts = dict(entry.get("stock_amounts", {}))
        for link in entry.get("thaw_stock", {}).values():
            amounts.setdefault(link["name"], link["amount"])
        return amounts
    recipe = data["recipes"].get(entry.get("recipe_id"), {})
    amounts = dict(recipe.get("stock_amounts", {}))
    mapped = {}
    for row in ingredient_requirements(recipe, entry):
        name = row.get("stock_name")
        if name not in stock_names(data):
            continue
        amount = convert_ingredient_quantity(row.get("quantity"), row.get("unit"), stock_record(data, name)["unit"])
        if amount is not None and amount > 0:
            mapped[name] = stock_add(mapped.get(name, 0), amount)
    amounts.update(mapped)
    amounts.update(entry.get("stock_amounts", {}))
    for link in entry.get("thaw_stock", {}).values():
        amounts.setdefault(link["name"], link["amount"])
    return amounts


def recipe_stock(data, entry):
    recipe = data["recipes"].get(entry.get("recipe_id"), {})
    names = stock_names(data)
    explicit = [] if entry.get("from_freezer") else recipe.get("stock_items", [])
    tasks = entry.get("pantry_items", [])
    amounts = planned_stock_amounts(data, entry)
    linked = [x["name"] for x in entry.get("thaw_stock", {}).values()]
    return list(dict.fromkeys([*explicit, *[x for x in tasks if x in names], *amounts, *linked, *entry.get("stock_used", {})]))


def change(current, operation, p, today):
    """Validate and apply to a copy. Invalid calls leave the original intact."""
    data = migrate(current) if any(current.get(k) != 1 for k in ("product_schema", "category_schema", "location_schema")) else deepcopy(current)
    if operation in ("set_stock", "upsert_product") and "category_id" in p:
        p = {**p, "category": data["categories"][require_category(data, p["category_id"])]["name"]}
    undo_id = p.get("undo_id") if operation in ("adjust_stock", "record_stock_use", "consume_freezer") else None
    if undo_id is not None:
        undo_id = string(undo_id, 64)
        if undo_id in data.get("undo_log", {}):
            raise ValueError("This action was already recorded")
    if operation in CATEGORY_OPS:
        category_change(data, operation, p)
    elif operation in LOCATION_OPS:
        location_change(data, operation, p)
    elif operation == "undo_inventory":
        token = string(p["undo_id"], 64)
        log = data.get("undo_log", {})
        action = log.get(token)
        if not action or action.get("undone") or action.get("invalidated"):
            raise ValueError("This action cannot be undone again")
        if action["type"] == "freezer":
            key = action["key"]
            if data["freezer"].get(key) != action["after"]:
                raise ValueError("Freezer stock changed; undo the later action first")
            data["freezer"][key] = deepcopy(action["before"])
        else:
            name = action["key"]
            if name not in stock_names(data):
                raise ValueError("Stock article no longer exists")
            if stock_record(data, name) != stock_record({"stock": {name: action["after"]}}, name):
                raise ValueError("Stock changed; undo the later action first")
            if action["type"] == "meal":
                d = action["date"]
                entry = data["plan"].get(d)
                if d != today or d in data["history"] or not entry or entry["recipe_id"] != action["recipe_id"]:
                    raise ValueError("Meal changed or was completed; correct via stock management")
                used = entry.get("stock_used", {})
                if used.get(name) != action["meal_after"]:
                    raise ValueError("Meal registration changed")
                del used[name]
            data.setdefault("stock", {})[name] = stock_record({"stock": {name: action["before"]}}, name)
        action["undone"] = True
    elif operation == "upsert_recipe":
        key = string(p["recipe_id"], 64)
        old = data["recipes"].get(key, {})
        r = {**old}
        for field in ("name", "category", "notes"):
            if field in p:
                value = p[field]
                r[field] = "" if field == "notes" and value in ("", None) else string(value)
        if "name" not in r:
            raise ValueError("A recipe needs a name")
        if "ingredients" in p:
            items = p["ingredients"]
            if not isinstance(items, list) or len(items) > 100:
                raise ValueError("Ingredients must be a list of strings")
            r["ingredients"] = [string(i) for i in items]
        if "ingredients" in p and old.get("ingredient_amounts") and "ingredient_amounts" not in p and r["ingredients"] != old.get("ingredients"):
            raise ValueError("Update ingredient_amounts instead of replacing structured ingredients with text")
        if "preparation_minutes" in p:
            r["preparation_minutes"] = None if p["preparation_minutes"] is None else integer(p["preparation_minutes"], 1, 1440)
        if "base_servings" in p:
            r["base_servings"] = None if p["base_servings"] is None else integer(p["base_servings"], 1, 100)
        if "ingredient_amounts" in p:
            r["ingredient_amounts"] = ingredient_rows(p["ingredient_amounts"])
            if any(row["stock_name"] and row["stock_name"] not in stock_names(data) for row in r["ingredient_amounts"]):
                raise ValueError("Unknown linked stock article")
            for row in r["ingredient_amounts"]:
                for product_id in ([row["product_id"]] if row["product_id"] else []) + row["alternative_product_ids"]:
                    if product_id not in data.get("products", {}):
                        raise ValueError("Unknown linked product: " + product_id)
            if r["ingredient_amounts"]:
                r["ingredients"] = [ingredient_text(row) for row in r["ingredient_amounts"]]
        if any(row.get("quantity") is not None and row.get("scale", True) for row in r.get("ingredient_amounts", [])) and r.get("base_servings") is None:
            raise ValueError("Scalable ingredient quantities require base_servings")
        if "instructions" in p:
            instructions = p["instructions"]
            if not isinstance(instructions, list) or len(instructions) > 100:
                raise ValueError("Instructions must be a list of up to 100 steps")
            r["instructions"] = [string(step, 2000) for step in instructions]
        if "rating" in p:
            r["rating"] = None if p["rating"] is None else integer(p["rating"], 1, 5)
        if "stock_items" in p:
            items = p["stock_items"]
            if not isinstance(items, list) or len(items) > 30:
                raise ValueError("stock_items must be a list of product names")
            r["stock_items"] = list(dict.fromkeys(string(x, 100) for x in items))
        if "recipe_url" in p:
            r["recipe_url"] = recipe_url(p["recipe_url"])
        if "stock_amounts" in p:
            r["stock_amounts"] = stock_amounts(p["stock_amounts"])
        r.setdefault("rating", None)
        r.setdefault("ingredients", [])
        r.setdefault("category", "overig")
        data["recipes"][key] = r
    elif operation == "set_plan":
        entries = p["entries"]
        if not isinstance(entries, list) or len(entries) > 31:
            raise ValueError("Entries must be a list (maximum 31)")
        seen = set()
        for e in entries:
            d = day(e["date"])
            if d in seen or d in data["history"]:
                raise ValueError("Duplicate or completed date")
            seen.add(d)
            rid = e.get("recipe_id")
            previous = data["plan"].get(d, {})
            if previous.get("stock_used") and previous.get("recipe_id") != rid:
                raise ValueError("Meal stock already recorded; correct before changing recipe")
            if rid is not None:
                if rid not in data["recipes"]:
                    raise ValueError("Unknown recipe")
                entry = {"recipe_id": rid, "label": None}
                same_recipe = previous.get("recipe_id") == rid
                from_freezer = e.get("from_freezer", bool(previous.get("from_freezer")) if same_recipe else False)
                if type(from_freezer) is not bool:
                    raise ValueError("from_freezer must be boolean")
                same_mode = same_recipe and from_freezer == bool(previous.get("from_freezer"))
                if plan_started(previous) and not same_mode:
                    raise ValueError("Preparation already recorded; cannot change meal source")
                same_recipe = same_mode
                old_portions = portion_plan(previous if same_recipe else None)
                portions = validate_portions(e.get("servings", old_portions["servings"]), e.get("planned_freezer_portions", old_portions["planned_freezer_portions"]))
                if same_recipe and plan_started(previous) and portions != old_portions:
                    raise ValueError("Preparation already recorded; cannot change planned portions")
                entry.update(portions)
                if from_freezer:
                    if portions["servings"] is None or portions["planned_freezer_portions"]:
                        raise ValueError("Choose portions to eat from the freezer; no extra portions to freeze")
                    entry["from_freezer"] = True
                    entry["freezer_taken"] = bool(previous.get("freezer_taken")) if same_recipe else False
                    if same_recipe and portions == old_portions:
                        entry["freezer_allocations"] = deepcopy(previous["freezer_allocations"])
                    else:
                        entry["freezer_allocations"] = reserve_freezer(data, rid, portions["servings"], d)
                for field in ("thaw_items", "pantry_items"):
                    raw = e.get(field, previous.get(field, []) if same_recipe else [])
                    if not isinstance(raw, list) or len(raw) > 20:
                        raise ValueError(f"{field} must be a list of up to 20 strings")
                    items = list(dict.fromkeys(string(x, 200) for x in raw))
                    entry[field] = items
                    completed = previous.get(field + "_done", []) if same_recipe else []
                    entry[field + "_done"] = [x for x in completed if x in items]
                shopping = e.get("shopping_items", previous.get("shopping_items", []) if same_recipe else [])
                if not isinstance(shopping, list) or len(shopping) > 50:
                    raise ValueError("shopping_items must be a list of up to 50 exact shopping list names")
                entry["shopping_items"] = list(dict.fromkeys(string(x, 200) for x in shopping))
                entry["stock_used"] = previous.get("stock_used", {}) if same_recipe else {}
                entry["stock_amounts"] = stock_amounts(e.get("stock_amounts", previous.get("stock_amounts", {}) if same_recipe else {}))
                old_links = previous.get("thaw_stock", {}) if same_recipe else {}
                raw_links = e.get("thaw_stock", {k: v for k, v in old_links.items() if k in entry["thaw_items"]})
                entry["thaw_stock"] = thaw_links(data, raw_links, entry["thaw_items"])
                for used in entry["stock_used"].values():
                    if used.get("source") == "thaw":
                        item = used["task"]
                        if old_links.get(item) != entry["thaw_stock"].get(item):
                            raise ValueError("Undo the thaw withdrawal before changing its task")
                data["plan"][d] = entry
            else:
                if previous.get("freezer_taken"):
                    raise ValueError("Frozen meal already withdrawn")
                data["plan"][d] = {"recipe_id": None, "label": string(e["label"])}
    elif operation == "schedule_recipe":
        when = day(p["date"])
        rid = string(p["recipe_id"], 64)
        if when < today or when in data["history"]:
            raise ValueError("Choose an unfinished date from today onwards")
        if rid not in data["recipes"]:
            raise ValueError("Unknown recipe")
        previous = data["plan"].get(when)
        if "expected" not in p:
            raise ValueError("Geef expected mee: de huidige plan_identity van deze datum, of null voor een lege dag.")
        if p["expected"] != plan_identity(previous):
            raise ValueError("Planning changed; review the date again")
        same = bool(previous and previous.get("recipe_id") == rid)
        from_freezer = p.get("from_freezer", bool(previous.get("from_freezer")) if same else False)
        if type(from_freezer) is not bool:
            raise ValueError("from_freezer must be boolean")
        same_mode = same and from_freezer == bool(previous.get("from_freezer"))
        if "expected_portions" in p and p["expected_portions"] != portion_plan(previous):
            raise ValueError("Planned portions changed; review again")
        old_portions = portion_plan(previous if same_mode else None)
        portions = validate_portions(p.get("servings", old_portions["servings"]), p.get("planned_freezer_portions", old_portions["planned_freezer_portions"]))
        previous_amounts = previous.get("stock_amounts", {}) if same_mode else {}
        extras = stock_amounts(p.get("stock_amounts", previous_amounts))
        if "stock_amounts" in p and any(name not in stock_names(data) for name in extras):
            raise ValueError("Unknown additional stock article")
        if "expected_stock_amounts" in p and p["expected_stock_amounts"] != (previous or {}).get("stock_amounts", {}):
            raise ValueError("Additional ingredients changed; review again")
        if same_mode and portions == old_portions and extras == previous_amounts:
            return data
        if plan_started(previous):
            raise ValueError("Preparation or stock withdrawals already recorded")
        if previous and not same and p.get("replace") is not True:
            raise ValueError("Confirm replacement of the existing meal")
        return change(data, "set_plan", {"entries": [{"date": when, "recipe_id": rid, "from_freezer": from_freezer, "stock_amounts": extras, **portions}]}, today)
    elif operation == "take_planned_freezer":
        when = day(p["date"])
        entry = data["plan"].get(when)
        if when != today or when in data["history"] or not entry or entry["recipe_id"] != p["recipe_id"]:
            raise ValueError("Only today\'s planned frozen meal can be withdrawn")
        take_planned_freezer(data, entry, when)
    elif operation == "swap_plan":
        first, second = day(p["first_date"]), day(p["second_date"])
        if first == second or min(first, second) < today:
            raise ValueError("Choose two different dates from today onwards")
        if first in data["history"] or second in data["history"]:
            raise ValueError("A completed meal cannot be moved")
        a, b = data["plan"].get(first), data["plan"].get(second)
        if a is None and b is None:
            raise ValueError("Neither date has a meal")
        if "expected_first" in p and p["expected_first"] != plan_identity(a):
            raise ValueError("Planning changed; refresh")
        if "expected_second" in p and p["expected_second"] != plan_identity(b):
            raise ValueError("Planning changed; refresh")
        if plan_started(a) or plan_started(b):
            raise ValueError("Preparation or stock deductions already recorded; review before moving")
        for date_key, entry in ((first, b), (second, a)):
            if entry is None:
                data["plan"].pop(date_key, None)
            else:
                data["plan"][date_key] = entry
    elif operation == "finish_meal":
        d = day(p.get("date", today))
        if d > today:
            raise ValueError("Cannot finish a future meal")
        rid = p.get("recipe_id")
        if d in data["history"]:
            raise ValueError("Meal already registered")
        planned = data["plan"].get(d)
        if not planned or planned["recipe_id"] != rid:
            raise ValueError("Plan changed or no meal planned; refresh")
        portions = integer(p.get("portions", planned.get("planned_freezer_portions", 0)), 0, 100)
        if planned.get("from_freezer"):
            if portions:
                raise ValueError("Do not refreeze already prepared frozen meals through registration")
            take_planned_freezer(data, planned, d)
        note = freezer_note(p.get("freezer_note"))
        if note and not portions:
            raise ValueError("A freezer note requires frozen portions")
        rating = p.get("rating")
        if rid is None:
            raise ValueError("Meals without a recipe do not need registration")
        if rid is not None:
            if rid not in data["recipes"]:
                raise ValueError("Unknown recipe")
            if rating is not None:
                data["recipes"][rid]["rating"] = integer(rating, 1, 5)
            if portions:
                batch(data, rid, portions, d, "meal-" + d, note)
        usage = p.get("stock_usage", [])
        if not isinstance(usage, list) or len(usage) > 100:
            raise ValueError("stock_usage must be a list")
        if usage and d != today:
            raise ValueError("Stock deductions require today\'s meal")
        for item in usage:
            name = string(item["name"], 100)
            deduct_for_meal(data, planned, name, item["amount"], item.get("expected"), {"source": "finish"})
        data["history"][d] = {"recipe_id": rid, "name": data["recipes"][rid]["name"] if rid else planned["label"], "rating": rating, "portions_frozen": portions}
        if planned.get("from_freezer"):
            data["history"][d]["from_freezer"] = True
            data["history"][d]["freezer_portions_used"] = planned["servings"]
    elif operation == "add_freezer":
        frozen = day(p.get("frozen_on", today))
        if frozen > today:
            raise ValueError("Freezing date cannot be in the future")
        batch(data, p["recipe_id"], p["portions"], frozen, p.get("batch_id"), p.get("note"))
    elif operation == "set_freezer_note":
        key = string(p["batch_id"], 100)
        if key not in data["freezer"]:
            raise ValueError("Unknown freezer batch")
        note = freezer_note(p.get("note"))
        if note is None:
            data["freezer"][key].pop("note", None)
        else:
            data["freezer"][key]["note"] = note
    elif operation == "consume_freezer":
        key = p["batch_id"]
        if key not in data["freezer"]:
            raise ValueError("Unknown freezer batch")
        item = data["freezer"][key]
        available = item["portions"] - freezer_reserved(data).get(key, 0)
        item["portions"] -= integer(p.get("portions", 1), 1, available)
        if item["portions"] == 0:
            del data["freezer"][key]
    elif operation == "set_prep_task":
        d = day(p.get("date", today))
        if d != today or d in data["history"]:
            raise ValueError("Only today's unfinished meal can be updated")
        entry = data["plan"].get(d)
        field = p["kind"]
        if field not in ("thaw_items", "pantry_items") or not entry or not entry.get("recipe_id"):
            raise ValueError("No matching preparation task")
        if entry["recipe_id"] != p.get("recipe_id") or p["item"] not in entry.get(field, []):
            raise ValueError("Plan changed; refresh")
        if type(p["done"]) is not bool:
            raise ValueError("done must be a boolean")
        completed = entry.setdefault(field + "_done", [])
        link = entry.get("thaw_stock", {}).get(p["item"]) if field == "thaw_items" else None
        if link and p["done"] and p["item"] not in completed:
            name = link["name"]
            record = stock_record(data, name)
            if record["unit"] != link["unit"]:
                raise ValueError("Stock unit changed; update the thaw task")
            deduct_for_meal(data, entry, name, link["amount"], source={"source": "thaw", "task": p["item"]})
        elif link and not p["done"] and p["item"] in completed:
            name = link["name"]
            used = entry.get("stock_used", {}).get(name)
            if used and used.get("source") == "thaw" and used.get("task") == p["item"]:
                record = stock_record(data, name)
                if record["quantity"] != used["remaining"] or record["unit"] != used["unit"]:
                    raise ValueError("Stock changed; correct via stock management")
                record["quantity"] = stock_number(stock_add(record["quantity"], used["amount"]))
                data.setdefault("stock", {})[name] = record
                del entry["stock_used"][name]
        if p["done"] and p["item"] not in completed:
            completed.append(p["item"])
        elif not p["done"] and p["item"] in completed:
            completed.remove(p["item"])
    elif operation == "delete_product":
        delete_product(data, p)
    elif operation == "delete_stock":
        delete_stock(data, p, today)
    elif operation == "upsert_product":
        update_product(data, p)
    elif operation == "add_product_to_stock":
        add_product_to_stock(data, p)
    elif operation == "set_stock":
        name = string(p["name"], 100)
        record = stock_record(data, name)
        old_unit = record["unit"]
        if "expected_quantity" in p and (name not in stock_names(data) or p["expected_quantity"] != record["quantity"]):
            raise ValueError("Stock changed; count again")
        if "expected_unit" in p and p["expected_unit"] != old_unit:
            raise ValueError("Stock unit changed; count again")
        if "storage_location_id" in p or "storage_location" in p:
            set_record_location(data, record, p)
        if "unit" in p:
            record["unit"] = string(p["unit"], 32)
        if "minimum" in p:
            record["minimum"] = stock_number(p["minimum"])
        if "target_quantity" in p:
            record["target_quantity"] = None if p["target_quantity"] is None else stock_number(p["target_quantity"])
        if "minimum_locked" in p:
            if type(p["minimum_locked"]) is not bool:
                raise ValueError("minimum_locked must be a boolean")
            record["minimum_locked"] = p["minimum_locked"]
        for field in ("step", "package_size", "comparison_size"):
            if field in p:
                record[field] = stock_number(p[field], 0.001)
        for field in ("package_unit", "comparison_unit", "comparison_group"):
            if field in p:
                record[field] = string(p[field], 100 if field == "comparison_group" else 32)
        if "unit" in p and "comparison_unit" not in p and record["comparison_size"] == 1:
            record["comparison_unit"] = record["unit"]
        if "package_price" in p:
            record["package_price"] = None if p["package_price"] is None else stock_number(p["package_price"], 0, 100000, 2)
        for field, limit in (("brand", 100), ("product_text", 1000)):
            if field in p:
                value = p[field]
                record[field] = None if value is None or value == "" else string(value, limit)
        if "product_url" in p:
            record["product_url"] = recipe_url(p["product_url"])
        if "ean" in p:
            value = p["ean"]
            if value is None or value == "":
                record["ean"] = None
            else:
                value = string(value, 14)
                if len(value) not in (8, 12, 13, 14) or not value.isascii() or not value.isdigit():
                    raise ValueError("EAN/GTIN must be 8, 12, 13 or 14 digits")
                record["ean"] = value
        if "portion_size" in p:
            record["portion_size"] = None if p["portion_size"] is None else stock_number(p["portion_size"], 0.001)
        if "display_mode" in p:
            if p["display_mode"] not in ("stock", "packages", "portions", "comparison"):
                raise ValueError("Invalid stock display mode")
            record["display_mode"] = p["display_mode"]
        if record["display_mode"] == "portions" and record["portion_size"] is None:
            if "display_mode" in p:
                raise ValueError("A portion size is required for portion display")
            record["display_mode"] = "stock"
        if "category" in p:
            record["category"] = string(p["category"], 60)
        if "quantity" in p:
            value = p["quantity"]
            record["quantity"] = None if value is None else stock_number(value)
        elif "status" in p:
            status = p["status"]
            if status not in ("unknown", "stocked", "low", "out"):
                raise ValueError("Invalid stock status")
            if status == "out":
                record["quantity"] = 0
            elif status == "unknown":
                record["quantity"] = None
            else:
                raise ValueError("Enter an actual quantity instead of a status")
        data.setdefault("stock", {})[name] = record
        sync_legacy_product(data, name, p)
        if record["unit"] != old_unit:
            # Previously confirmed conversion is expressed in the old stock unit.
            for product in data.get("products", {}).values():
                if product.get("stock_name") == name:
                    product["stock_quantity_per_package"] = None
        if "new_name" in p:
            rename_stock(data, name, p["new_name"])
    elif operation == "adjust_stock":
        name = string(p["name"], 100)
        record = stock_record(data, name)
        if "steps" in p:
            delta = float(Decimal(str(record["step"])) * integer(p["steps"], -1000, 1000))
        elif "packages" in p:
            delta = float(Decimal(str(record["package_size"])) * integer(p["packages"], -1000, 1000))
        elif "portions" in p:
            if record["portion_size"] is None:
                raise ValueError("Set the portion size first")
            delta = float(Decimal(str(record["portion_size"])) * integer(p["portions"], -1000, 1000))
        else:
            delta = stock_number(p["delta"], -1000000)
        if record["quantity"] is None:
            raise ValueError("Count the stock first")
        record["quantity"] = stock_number(stock_add(record["quantity"], delta))
        data.setdefault("stock", {})[name] = record
    elif operation == "record_stock_use":
        d = day(p.get("date", today))
        if d != today or d in data["history"]:
            raise ValueError("Only today's unfinished meal can be updated")
        entry = data["plan"].get(d)
        name = string(p["name"], 100)
        if not entry or not entry.get("recipe_id") or entry["recipe_id"] != p.get("recipe_id") or name not in recipe_stock(data, entry):
            raise ValueError("No matching stock item for this meal")
        used = entry.setdefault("stock_used", {})
        if name in used:
            raise ValueError("Stock already recorded for this meal; use stock management to correct")
        record = stock_record(data, name)
        mode = p["mode"]
        if mode == "empty":
            record["quantity"] = 0
        elif mode == "use":
            amount = stock_number(p.get("amount", planned_stock_amounts(data, entry).get(name, record["step"])), 0.001)
            if record["quantity"] is None:
                raise ValueError("Count the stock first, or mark it empty")
            record["quantity"] = stock_number(stock_add(record["quantity"], -amount))
        else:
            raise ValueError("Unknown stock use mode")
        data.setdefault("stock", {})[name] = record
        used[name] = {"mode": mode, "remaining": record["quantity"], "unit": record["unit"],
                      "amount": amount if mode == "use" else None}
    elif operation == "set_preferences":
        validate_preferences(p["preferences"])
        data["preferences"].update(deepcopy(p["preferences"]))
    else:
        raise ValueError("Unknown operation")
    if undo_id is not None:
        if operation == "consume_freezer":
            key = p["batch_id"]
            record = {"type": "freezer", "key": key,
                      "before": deepcopy(current["freezer"][key]), "after": deepcopy(data["freezer"].get(key))}
        else:
            name = string(p["name"], 100)
            record = {"type": "meal" if operation == "record_stock_use" else "stock", "key": name,
                      "before": stock_record(current, name), "after": stock_record(data, name)}
            if operation == "record_stock_use":
                record.update(date=d, recipe_id=entry["recipe_id"], meal_after=deepcopy(entry["stock_used"][name]))
        log = data.setdefault("undo_log", {})
        log[undo_id] = record
        while len(log) > 200:
            del log[next(iter(log))]
    return sync_category_records(data)


def ingredient_rows(value):
    if not isinstance(value, list) or len(value) > 100:
        raise ValueError("ingredient_amounts must be a list of up to 100 ingredients")
    result = []
    for row in value:
        if not isinstance(row, dict):
            raise ValueError("Expected an ingredient object")
        name = string(row["name"], 500)
        amount = row.get("quantity")
        unit = row.get("unit")
        scale = row.get("scale", True)
        if type(scale) is not bool:
            raise ValueError("scale must be boolean")
        if amount is not None:
            amount = stock_number(amount, 0.001)
        unit = None if unit in (None, "") else string(unit, 32)
        stock_name = row.get("stock_name")
        stock_name = None if stock_name in (None, "") else string(stock_name, 100)
        product_id = row.get("product_id")
        product_id = None if product_id is None or product_id == "" else string(product_id, 100)
        alternatives = row.get("alternative_product_ids", [])
        if not isinstance(alternatives, list) or len(alternatives) > 30:
            raise ValueError("alternative_product_ids must be a list of up to 30 product IDs")
        alternatives = list(dict.fromkeys(string(x, 100) for x in alternatives))
        alternatives = [x for x in alternatives if x != product_id]
        result.append({"name": name, "quantity": amount, "unit": unit, "scale": scale, "stock_name": stock_name,
                       "product_id": product_id, "alternative_product_ids": alternatives})
    return result


def ingredient_text(row):
    if row["quantity"] is None:
        return row["name"]
    return " ".join(str(x) for x in (row["quantity"], row["unit"], row["name"]) if x is not None)


def recipe_details(data, recipe_id):
    recipe_id = string(recipe_id, 64)
    recipe = data.get("recipes", {}).get(recipe_id)
    if recipe is None:
        raise ValueError("Unknown recipe")
    history = [
        {"date": when, "rating": entry.get("rating"), "portions_frozen": entry.get("portions_frozen", 0)}
        for when, entry in data.get("history", {}).items()
        if entry.get("recipe_id") == recipe_id
    ]
    history.sort(key=lambda entry: entry["date"], reverse=True)
    return {
        "recipe_id": recipe_id, "name": recipe["name"], "category": recipe.get("category"),
        "rating": recipe.get("rating"), "ingredients": deepcopy(recipe.get("ingredients", [])),
        "preparation_minutes": recipe.get("preparation_minutes"),
        "base_servings": recipe.get("base_servings"), "ingredient_amounts": deepcopy(recipe.get("ingredient_amounts", [])),
        "instructions": deepcopy(recipe.get("instructions", [])), "notes": recipe.get("notes"),
        "recipe_url": recipe.get("recipe_url"), "times_registered": len(history),
        "last_registered": history[0]["date"] if history else None,
        "history": history[:30],
        "freezer_portions": sum(v["portions"] for v in data.get("freezer", {}).values()
                               if v.get("recipe_id") == recipe_id),
    }


def months_ago(value, months):
    """Shift by calendar months, clamping to the target month's last day."""
    year, month = divmod(value.year * 12 + value.month - 1 - months, 12)
    return date(year, month + 1, min(value.day, monthrange(year, month + 1)[1]))


def snapshot(data, today, after_dinner=False, *, compact=False):
    d = date.fromisoformat(today)
    monday = d - timedelta(days=d.weekday())

    def planned(when, summary=False):
        entry = data["plan"].get(when)
        if not entry:
            return {"date": when, "name": None, "recipe_id": None, "done": False, "plan_identity": None, "started": False, "shopping_items": [], "stock_shortages": []}
        rid = entry["recipe_id"]
        r = data["recipes"].get(rid, {})
        if summary:
            return {"date": when, "name": r.get("name") or entry.get("label"), "recipe_id": rid,
                    "done": when in data["history"], "started": plan_started(entry),
                    "from_freezer": bool(entry.get("from_freezer")), **portion_plan(entry)}
        amounts = planned_stock_amounts(data, entry)
        requirements = [] if entry.get("from_freezer") else ingredient_requirements(r, entry)
        portions = portion_plan(entry)
        return {"date": when, "name": r.get("name") or entry["label"], "recipe_id": rid,
                "plan_identity": plan_identity(entry), "started": plan_started(entry),
                "shopping_items": entry.get("shopping_items", []),
                "stock_shortages": [] if when in data["history"] else meal_shortages(data, entry, amounts),
                **portions, "total_portions": portions["servings"] + portions["planned_freezer_portions"] if portions["servings"] is not None else None,
                "ingredient_requirements": requirements,
                "from_freezer": bool(entry.get("from_freezer")), "freezer_taken": bool(entry.get("freezer_taken")),
                "freezer_allocations": deepcopy(entry.get("freezer_allocations", [])),
                "stock_amounts": deepcopy(entry.get("stock_amounts", {})),
                "rating": r.get("rating"), "ingredients": r.get("ingredients", []),
                "recipe_url": r.get("recipe_url"), "requires_registration": rid is not None,
                "prep": [{"kind": field, "item": item, "done": item in entry.get(field + "_done", []),
                          "stock": entry.get("thaw_stock", {}).get(item) if field == "thaw_items" else None}
                         for field in ("thaw_items", "pantry_items") for item in entry.get(field, [])],
                "stock_items": [{"name": name, **stock_record(data, name),
                                 "recorded": name in entry.get("stock_used", {}),
                                 "usage": entry.get("stock_used", {}).get(name),
                                 "suggested_amount": amounts.get(name, stock_record(data, name)["step"])}
                                for name in recipe_stock(data, entry)],
                "done": when in data["history"]}

    reserved = freezer_reserved(data)
    freezer = [
        {"batch_id": k, **v, "reserved_portions": reserved.get(k, 0), "available_portions": max(0, v["portions"] - reserved.get(k, 0)), "name": data["recipes"].get(v["recipe_id"], {}).get("name", v["recipe_id"])}
        for k, v in data["freezer"].items()
    ]
    freezer.sort(key=lambda x: (x["quality_date"], x["frozen_on"], x["batch_id"]))
    limit = (d + timedelta(days=14)).isoformat()
    preferences = data.get("preferences", {})
    days = [(d + timedelta(days=i)).isoformat() for i in range(7)]
    common = {
        "today": planned(today), "tomorrow": planned(days[1]),
        "cellar_popup": deepcopy(preferences.get("cellar_popup", {})),
        "expiring": [x for x in freezer if x["quality_date"] <= limit],
    }
    if compact:
        # Sensor updates must not build the product and recipe catalogs.
        return {**common, "rolling_week": [planned(day, summary=True) for day in days]}
    stock = {name: priced_stock(data, name) for name in stock_names(data)}
    products = {key: product_view(product) for key, product in data.get("products", {}).items()}
    for name, record in stock.items():
        record["category_id"] = next((k for k, c in data.get("categories", {}).items() if c["name"] == record["category"]), None)
        record["product_ids"] = [key for key, product in products.items() if product.get("stock_name") == name]
    favorites = list(dict.fromkeys([*stock, *[x for x in preferences.get("shopping_favorites", []) if isinstance(x, str)]]))
    history_stats = {}
    periods = {str(n): months_ago(d, n).isoformat() for n in (1, 3, 6)}
    empty_counts = {"1": 0, "3": 0, "6": 0}
    for when, entry in data.get("history", {}).items():
        rid = entry.get("recipe_id")
        if rid and when <= today:
            stats = history_stats.setdefault(rid, {"last_registered": None, "times_registered": 0, "eaten_recently": dict(empty_counts)})
            stats["times_registered"] += 1
            for months, cutoff in periods.items():
                if when >= cutoff:
                    stats["eaten_recently"][months] += 1
            if stats["last_registered"] is None or when > stats["last_registered"]:
                stats["last_registered"] = when
    freezer_stats = {}
    for b in freezer:
        stats = freezer_stats.setdefault(b["recipe_id"], {"freezer_portions": 0, "freezer_available": 0})
        stats["freezer_portions"] += b["portions"]
        stats["freezer_available"] += b["available_portions"]
    catalog = [{"recipe_id": key, "name": r["name"], "category": r.get("category"), "rating": r.get("rating"),
                "preparation_minutes": r.get("preparation_minutes"), "base_servings": r.get("base_servings"),
                **history_stats.get(key, {"last_registered": None, "times_registered": 0, "eaten_recently": dict(empty_counts)}),
                **freezer_stats.get(key, {"freezer_portions": 0, "freezer_available": 0})}
               for key, r in data["recipes"].items()]
    return {"stock": stock, "products": products, "shopping_favorites": favorites, **category_settings(data),
            "recipe_catalog": catalog,
            "schedule": {when: {"name": data["recipes"].get(entry.get("recipe_id"), {}).get("name") or entry.get("label"),
                                "plan_identity": plan_identity(entry), **portion_plan(entry), "from_freezer": bool(entry.get("from_freezer")), "freezer_taken": bool(entry.get("freezer_taken")), "freezer_allocations": deepcopy(entry.get("freezer_allocations", [])), "stock_amounts": deepcopy(entry.get("stock_amounts", {})), "started": plan_started(entry), "done": when in data["history"]}
                         for when, entry in data["plan"].items() if when >= today},
            "storage_locations": [loc["name"] for loc in location_records(data)],
            "storage_location_records": location_records(data),
            "meal_registration_from": None if registration_time(data) is None else "%02d:%02d" % registration_time(data),
            **common,
            "week": [planned((monday + timedelta(days=i)).isoformat()) for i in range(7)],
            "rolling_week": [common["today"], common["tomorrow"], *[planned(day) for day in days[2:]]],
            "freezer": freezer,
            "after_dinner": after_dinner}



def replenishment_need(data, name):
    """Minimum only; the target quantity is advice, never a trigger."""
    if name not in stock_names(data):
        return None
    r = stock_record(data, name)
    if r["quantity"] is None:
        return None
    deficit = Decimal(str(r["minimum"])) - Decimal(str(r["quantity"]))
    if deficit <= 0:
        return None
    size = Decimal(str(r["package_size"]))
    if not size.is_finite() or size <= 0:
        return None
    packages = int((deficit / size).to_integral_value(rounding=ROUND_CEILING))
    return {"packages": packages, "package_unit": r["package_unit"],
            "quantity": float(size * packages), "unit": r["unit"]}


def replenishment_description(need, token):
    def fmt(n):
        return format(Decimal(str(n)).normalize(), "f").replace(".", ",")
    return (f"Automatische aanvulling: {need['packages']} × {need['package_unit']}"
            f" ({fmt(need['quantity'])} {need['unit']} totaal)"
            f"\nEetplanning-ID: {token}")


def todo_fingerprint(item):
    return {"summary": item.get("summary", ""), "description": item.get("description") or "",
            "status": item.get("status"), "due": item.get("due"),
            "due_date": item.get("due_date"), "due_datetime": item.get("due_datetime")}


def todo_expected(name, description):
    return todo_fingerprint({"summary": name, "description": description, "status": "needs_action"})


def manual_todo_matches(data, name, item, exclude_uid=None):
    if item.get("status") != "needs_action" or (exclude_uid is not None and item.get("uid") == exclude_uid):
        return False
    def key(value):
        return " ".join(value.casefold().split())
    names = {key(name)}
    for product in data.get("products", {}).values():
        if product.get("stock_name") == name:
            for value in [product.get("name"), *product.get("receipt_aliases", [])]:
                if isinstance(value, str) and value.strip():
                    names.add(key(value))
    summary = item.get("summary") or ""
    # Explicit product suffixes used in the shopping list, never fuzzy matching.
    return key(summary) in names or key(summary.split(" – ", 1)[0]) in names


SUMMARY_SKIP = {"undo_log"}


def describe_change(before, after):
    """Summarize what a mutation changed, per top-level section, for API clients.

    Dict sections list added, removed and changed keys (recipe IDs, dates, article names ...).
    Other values are shown before and after.
    """
    result = {}
    for section in sorted(set(before) | set(after)):
        if section in SUMMARY_SKIP or before.get(section) == after.get(section):
            continue
        old, new = before.get(section), after.get(section)
        if isinstance(old, dict) and isinstance(new, dict):
            result[section] = {
                "added": sorted(k for k in new if k not in old),
                "removed": sorted(k for k in old if k not in new),
                "changed": sorted(k for k in new if k in old and new[k] != old[k]),
            }
        else:
            result[section] = {"before": deepcopy(old), "after": deepcopy(new)}
    return result


def use_replenishment_list(data, entity_id, default):
    """Start a fresh ledger when the configured shopping list changes.

    Items the integration created on the previous list are left there untouched; they are
    simply no longer managed. Existing installations without a recorded list used the default.
    """
    if data.get("replenishment_list", default) == entity_id:
        return data
    updated = deepcopy(data)
    updated["replenishment_ledger"] = {}
    updated["replenishment_list"] = entity_id
    return updated


def replenishment_step(data, items):
    """Return a persistent ledger and at most one to-do operation.

    Persist the returned ledger BEFORE executing its operation, then read the
    list again. A pending action can be recovered after restart. Only unchanged
    items owned by the integration may be updated or removed. Manual edits,
    completion and deletion suppress automatic creation for this shortage.
    """
    ledger = deepcopy(data.get("replenishment_ledger", {}))
    names = set(stock_names(data))
    by_uid = {item["uid"]: item for item in items if item.get("uid")}
    for name in sorted(names | set(ledger)):
        need = replenishment_need(data, name)
        known = name in names and stock_record(data, name)["quantity"] is not None
        clear = name not in names or (known and need is None)
        rec = ledger.get(name)
        if rec and rec.get("mode") == "manual":
            if clear:
                ledger.pop(name, None)
            continue

        if rec and rec.get("mode") == "adding":
            marker = "Eetplanning-ID: " + rec["token"]
            candidates = [i for i in items if marker in (i.get("description") or "").splitlines()]
            if len(candidates) == 1 and candidates[0].get("uid") and todo_fingerprint(candidates[0]) == rec["expected"]:
                rec = {"mode": "owned", "token": rec["token"], "uid": candidates[0]["uid"], "expected": rec["expected"]}
                ledger[name] = rec
            elif candidates:
                if clear:
                    ledger.pop(name, None)
                else:
                    ledger[name] = {"mode": "manual"}
                continue
            elif clear:
                ledger.pop(name, None)
                continue
            elif any(manual_todo_matches(data, name, i) for i in items):
                ledger[name] = {"mode": "manual"}
                continue
            elif need:
                desc = replenishment_description(need, rec["token"])
                rec["expected"] = todo_expected(name, desc)
                return ledger, ("add_item", {"item": name, "description": desc})
            else:
                continue

        if rec and rec.get("mode") == "owned":
            item = by_uid.get(rec["uid"])
            if item is None:
                if rec.get("removing"):
                    if rec.get("suppress") and not clear:
                        ledger[name] = {"mode": "manual"}
                        continue
                    ledger.pop(name, None)
                    rec = None
                else:
                    if clear:
                        ledger.pop(name, None)
                    else:
                        ledger[name] = {"mode": "manual"}
                    continue
            else:
                fingerprint = todo_fingerprint(item)
                if rec.get("pending") == fingerprint:
                    rec["expected"] = fingerprint
                    rec.pop("pending", None)
                elif rec["expected"] != fingerprint:
                    if clear:
                        ledger.pop(name, None)
                    else:
                        ledger[name] = {"mode": "manual"}
                    continue
                other = any(manual_todo_matches(data, name, i, rec["uid"]) for i in items)
                if clear or (need and other):
                    rec["removing"] = True
                    rec["suppress"] = bool(not clear and other)
                    return ledger, ("remove_item", {"item": rec["uid"]})
                rec.pop("removing", None)
                rec.pop("suppress", None)
                if not need:
                    continue
                desc = replenishment_description(need, rec["token"])
                expected = todo_expected(name, desc)
                if rec["expected"] != expected:
                    rec["pending"] = expected
                    return ledger, ("update_item", {"item": rec["uid"], "rename": name, "description": desc})
                rec.pop("pending", None)
                continue

        if not rec and need:
            if any(manual_todo_matches(data, name, i) for i in items):
                ledger[name] = {"mode": "manual"}
                continue
            token = uuid4().hex
            desc = replenishment_description(need, token)
            ledger[name] = {"mode": "adding", "token": token, "expected": todo_expected(name, desc)}
            return ledger, ("add_item", {"item": name, "description": desc})
    return ledger, None
