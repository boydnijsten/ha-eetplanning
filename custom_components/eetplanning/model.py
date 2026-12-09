"""Pure domain model; no Home Assistant dependencies."""
from copy import deepcopy
from datetime import date, timedelta
from calendar import monthrange
from uuid import uuid4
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


def change(current, operation, p, today):
    """Validate and apply to a copy. Invalid calls leave the original intact."""
    data = deepcopy(current)
    if operation == "upsert_recipe":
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
        status = p["status"]
        if status not in ("unknown", "stocked", "low", "out"):
            raise ValueError("Invalid stock status")
        data.setdefault("stock", {})[name] = status
    elif operation == "set_preferences":
        if not isinstance(p["preferences"], dict):
            raise ValueError("Preferences must be an object")
        data["preferences"].update(deepcopy(p["preferences"]))
    else:
        raise ValueError("Unknown operation")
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
                "done": when in data["history"]}

    freezer = [
        {"batch_id": k, **v, "name": data["recipes"].get(v["recipe_id"], {}).get("name", v["recipe_id"])}
        for k, v in data["freezer"].items()
    ]
    freezer.sort(key=lambda x: (x["quality_date"], x["frozen_on"], x["batch_id"]))
    limit = (d + timedelta(days=14)).isoformat()
    preferences = data.get("preferences", {})
    stock = {name: "unknown" for name in preferences.get("standard_pantry", []) if isinstance(name, str)}
    stock.update(data.get("stock", {}))
    favorites = list(dict.fromkeys([*stock, *[x for x in preferences.get("shopping_favorites", []) if isinstance(x, str)]]))
    return {"stock": stock, "shopping_favorites": favorites, "today": planned(today), "tomorrow": planned((d + timedelta(days=1)).isoformat()),
            "week": [planned((monday + timedelta(days=i)).isoformat()) for i in range(7)],
            "freezer": freezer, "expiring": [x for x in freezer if x["quality_date"] <= limit],
            "after_dinner": after_dinner}
