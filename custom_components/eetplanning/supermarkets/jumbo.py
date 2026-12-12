"""Jumbo product pages. No login, store pricing, inferred discounts or account API."""
import json
import re
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlsplit

SKU = re.compile(r"/producten/[^/]+-([0-9]+[a-zA-Z]{1,8})/?$")
SIZE = re.compile(r"(?<!\S)(\d{1,5}(?:[.,]\d{1,3})?)\s*(kg|g|ml|cl|l|liter|stuks?)$", re.I)


def product_key(url):
    path = urlsplit(url).path
    match = SKU.fullmatch(path)
    if not match or "\\" in path:
        raise ValueError("Gebruik een Jumbo-productlink met artikelnummer.")
    return match[1].upper()


class _Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.blocks = []

    def handle_starttag(self, tag, attrs):
        self.active = tag == "script" and str(dict(attrs).get("type")).lower().strip() == "application/ld+json"

    def handle_endtag(self, tag):
        self.active = False

    def handle_data(self, data):
        if self.active:
            self.blocks.append(data)


def _products(page):
    parser = _Scripts()
    parser.feed(page)
    for block in parser.blocks:
        try:
            root = json.loads(block)
        except (ValueError, RecursionError):
            continue
        nodes = root.get("@graph", [root]) if isinstance(root, dict) else root
        if not isinstance(nodes, list):
            continue
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "Product":
                yield node


def _text(value, limit):
    if isinstance(value, str) and 0 < len(value.strip()) <= limit:
        return value.strip()
    return None


def _gtin(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", value):
        return None
    if int(value) and sum(int(n) * (1 if i % 2 == 0 else 3) for i, n in enumerate(reversed(value))) % 10 == 0:
        return value
    return None


def _price(offers):
    if isinstance(offers, list) and len(offers) == 1:
        offers = offers[0]
    if not isinstance(offers, dict) or offers.get("priceCurrency") != "EUR":
        return None
    if "OutOfStock" in str(offers.get("availability")):
        return None
    raw = offers.get("price")
    if "lowPrice" in offers or "highPrice" in offers:
        raw = offers.get("lowPrice")
        if raw != offers.get("highPrice"):
            return None
    if re.fullmatch(r"\d{1,5}(\.\d{1,2})?", str(raw)) and float(raw) > 0:
        return float(raw)
    return None


def _pack(name):
    """Only unambiguous single packs. Keep inventory units independent."""
    m = SIZE.search(name)
    if not m or re.search(r"\d\s*(?:[x×]|kg|g|ml|cl|l|liter|stuks?)\b|[+×]", name[:m.start()], re.I):
        return {}
    amount = Decimal(m[1].replace(",", "."))
    unit = m[2].lower()
    if unit in ("stuk", "stuks"):
        unit, compare, factor = "stuk", "stuk", 1
    elif unit in ("g", "kg"):
        amount *= 1000 if unit == "kg" else 1
        unit, compare, factor = "g", "kg", 0.001
    else:
        amount *= {"l": 1000, "liter": 1000, "cl": 10, "ml": 1}[unit]
        unit, compare, factor = "ml", "liter", 0.001
    if amount != int(amount) or not 1 <= amount <= 1000000:
        return {}
    return {"package_unit": "verpakking", "unit": unit, "package_size": int(amount),
            "comparison_unit": compare, "comparison_size": factor}


def parse(page, url):
    sku = product_key(url)
    matches = [item for item in _products(page) if str(item.get("sku", "")).upper() == sku]
    if len(matches) != 1:
        raise ValueError("Geen eenduidige productgegevens voor dit artikelnummer.")
    item = matches[0]
    name = _text(item.get("name"), 200)
    if not name:
        raise ValueError("De productnaam ontbreekt.")
    brand = item.get("brand")
    image = item.get("image")
    if isinstance(image, list):
        image = image[0] if image else None
    if isinstance(image, dict):
        image = image.get("url")
    image = _text(image, 2048)
    if image and not re.fullmatch(r"https://(?:www\.)?jumbo\.com/dam-images/[^\s\\]+", image):
        image = None
    fields = {
        "name": name, "product_url": url, "image_url": image,
        "brand": _text(brand.get("name") if isinstance(brand, dict) else brand, 100),
        "ean": _gtin(item.get("gtin13") or item.get("gtin")),
        "package_price": _price(item.get("offers")), **_pack(name),
    }
    return {key: value for key, value in fields.items() if value is not None}
