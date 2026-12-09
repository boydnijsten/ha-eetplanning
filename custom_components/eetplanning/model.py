"""Pure domain model; no Home Assistant dependencies."""
from copy import deepcopy
from datetime import date, timedelta
from calendar import monthrange
from uuid import uuid4
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit


def empty():
    return {"recipes": {}, "plan": {}, "freezer": {}, "history": {}, "preferences": {}}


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


def batch(data, recipe_id, portions, frozen_on, batch_id=None):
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
    return key


def default_stock_category(name):
    value = name.casefold()
    if any(x in value for x in ("pommes", "diepvries", "krieltjes", "friet")):
        return "Diepvries"
    if any(x in value for x in ("pasta", "rijst", "noedels", "couscous", "bloem")):
        return "Droge voorraad"
    if any(x in value for x in ("pot", "blik", "boontjes", "wortelen", "rode kool")):
        return "Potten & blikken"
    return "Overig"


def stock_record(data, name):
    """Normalize legacy status strings without inventing a quantity."""
    value = data.get("stock", {}).get(name)
    v = value if isinstance(value, dict) else {}
    unit = v.get("unit", "verpakking")
    return {"quantity": v.get("quantity", 0 if value == "out" else None),
            "unit": unit, "minimum": v.get("minimum", 1),
            "category": v.get("category") or default_stock_category(name),
            "step": v.get("step", 1), "package_size": v.get("package_size", 1),
            "package_unit": v.get("package_unit", "verpakking"),
            "package_price": v.get("package_price"),
            "comparison_size": v.get("comparison_size", 1),
            "comparison_unit": v.get("comparison_unit") or unit,
            "comparison_group": v.get("comparison_group") or name,
            "portion_size": v.get("portion_size"), "display_mode": v.get("display_mode", "stock"),
            "brand": v.get("brand"), "product_text": v.get("product_text"),
            "product_url": v.get("product_url"), "ean": v.get("ean")}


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


def recipe_stock(data, entry):
    recipe = data["recipes"].get(entry.get("recipe_id"), {})
    names = stock_names(data)
    explicit = recipe.get("stock_items", [])
    tasks = entry.get("pantry_items", [])
    return list(dict.fromkeys([*explicit, *[x for x in tasks if x in names]]))


def change(current, operation, p, today):
    """Validate and apply to a copy. Invalid calls leave the original intact."""
    data = deepcopy(current)
    undo_id = p.get("undo_id") if operation in ("adjust_stock", "record_stock_use", "consume_freezer") else None
    if undo_id is not None:
        undo_id = string(undo_id, 64)
        if undo_id in data.get("undo_log", {}):
            raise ValueError("This action was already recorded")
    if operation == "undo_inventory":
        token = string(p["undo_id"], 64)
        log = data.get("undo_log", {})
        action = log.get(token)
        if not action or action.get("undone"):
            raise ValueError("This action cannot be undone again")
        if action["type"] == "freezer":
            key = action["key"]
            if data["freezer"].get(key) != action["after"]:
                raise ValueError("Freezer stock changed; undo the later action first")
            data["freezer"][key] = deepcopy(action["before"])
        else:
            name = action["key"]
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
                r[field] = "" if field == "notes" and value == "" else string(value)
        if "name" not in r:
            raise ValueError("A recipe needs a name")
        if "ingredients" in p:
            items = p["ingredients"]
            if not isinstance(items, list) or len(items) > 100:
                raise ValueError("Ingredients must be a list of strings")
            r["ingredients"] = [string(i) for i in items]
        if "rating" in p:
            r["rating"] = None if p["rating"] is None else integer(p["rating"], 1, 5)
        if "stock_items" in p:
            items = p["stock_items"]
            if not isinstance(items, list) or len(items) > 30:
                raise ValueError("stock_items must be a list of product names")
            r["stock_items"] = list(dict.fromkeys(string(x, 100) for x in items))
        if "recipe_url" in p:
            r["recipe_url"] = recipe_url(p["recipe_url"])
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
            if rid is not None:
                if rid not in data["recipes"]:
                    raise ValueError("Unknown recipe")
                entry = {"recipe_id": rid, "label": None}
                same_recipe = previous.get("recipe_id") == rid
                for field in ("thaw_items", "pantry_items"):
                    raw = e.get(field, previous.get(field, []) if same_recipe else [])
                    if not isinstance(raw, list) or len(raw) > 20:
                        raise ValueError(f"{field} must be a list of up to 20 strings")
                    items = list(dict.fromkeys(string(x, 200) for x in raw))
                    entry[field] = items
                    completed = previous.get(field + "_done", []) if same_recipe else []
                    entry[field + "_done"] = [x for x in completed if x in items]
                entry["stock_used"] = previous.get("stock_used", {}) if same_recipe else {}
                data["plan"][d] = entry
            else:
                data["plan"][d] = {"recipe_id": None, "label": string(e["label"])}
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
        portions = integer(p.get("portions", 0), 0, 100)
        rating = p.get("rating")
        if rid is None:
            raise ValueError("Meals without a recipe do not need registration")
        if rid is not None:
            if rid not in data["recipes"]:
                raise ValueError("Unknown recipe")
            if rating is not None:
                data["recipes"][rid]["rating"] = integer(rating, 1, 5)
            if portions:
                batch(data, rid, portions, d, "meal-" + d)
        data["history"][d] = {"recipe_id": rid, "name": data["recipes"][rid]["name"] if rid else planned["label"], "rating": rating, "portions_frozen": portions}
    elif operation == "add_freezer":
        frozen = day(p.get("frozen_on", today))
        if frozen > today:
            raise ValueError("Freezing date cannot be in the future")
        batch(data, p["recipe_id"], p["portions"], frozen, p.get("batch_id"))
    elif operation == "consume_freezer":
        key = p["batch_id"]
        if key not in data["freezer"]:
            raise ValueError("Unknown freezer batch")
        item = data["freezer"][key]
        item["portions"] -= integer(p.get("portions", 1), 1, item["portions"])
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
        if p["done"] and p["item"] not in completed:
            completed.append(p["item"])
        elif not p["done"] and p["item"] in completed:
            completed.remove(p["item"])
    elif operation == "set_stock":
        name = string(p["name"], 100)
        record = stock_record(data, name)
        if "unit" in p:
            record["unit"] = string(p["unit"], 32)
        if "minimum" in p:
            record["minimum"] = stock_number(p["minimum"])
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
            amount = stock_number(p.get("amount", record["step"]), 0.001)
            if record["quantity"] is None:
                raise ValueError("Count the stock first, or mark it empty")
            record["quantity"] = stock_number(stock_add(record["quantity"], -amount))
        else:
            raise ValueError("Unknown stock use mode")
        data.setdefault("stock", {})[name] = record
        used[name] = {"mode": mode, "remaining": record["quantity"]}
    elif operation == "set_preferences":
        if not isinstance(p["preferences"], dict):
            raise ValueError("Preferences must be an object")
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
    return data


def snapshot(data, today, after_dinner=False):
    d = date.fromisoformat(today)
    monday = d - timedelta(days=d.weekday())

    def planned(when):
        entry = data["plan"].get(when)
        if not entry:
            return {"date": when, "name": None, "recipe_id": None, "done": False}
        rid = entry["recipe_id"]
        r = data["recipes"].get(rid, {})
        return {"date": when, "name": r.get("name") or entry["label"], "recipe_id": rid,
                "rating": r.get("rating"), "ingredients": r.get("ingredients", []),
                "recipe_url": r.get("recipe_url"), "requires_registration": rid is not None,
                "prep": [{"kind": field, "item": item, "done": item in entry.get(field + "_done", [])}
                         for field in ("thaw_items", "pantry_items") for item in entry.get(field, [])],
                "stock_items": [{"name": name, **stock_record(data, name),
                                 "recorded": name in entry.get("stock_used", {})}
                                for name in recipe_stock(data, entry)],
                "done": when in data["history"]}

    freezer = [
        {"batch_id": k, **v, "name": data["recipes"].get(v["recipe_id"], {}).get("name", v["recipe_id"])}
        for k, v in data["freezer"].items()
    ]
    freezer.sort(key=lambda x: (x["quality_date"], x["frozen_on"], x["batch_id"]))
    limit = (d + timedelta(days=14)).isoformat()
    preferences = data.get("preferences", {})
    stock = {name: priced_stock(data, name) for name in stock_names(data)}
    favorites = list(dict.fromkeys([*stock, *[x for x in preferences.get("shopping_favorites", []) if isinstance(x, str)]]))
    return {"stock": stock, "shopping_favorites": favorites, "today": planned(today), "tomorrow": planned((d + timedelta(days=1)).isoformat()),
            "week": [planned((monday + timedelta(days=i)).isoformat()) for i in range(7)],
            "freezer": freezer, "expiring": [x for x in freezer if x["quality_date"] <= limit],
            "after_dinner": after_dinner}
