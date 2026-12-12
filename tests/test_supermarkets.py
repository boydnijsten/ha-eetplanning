"""Offline checks for provider, lookup and commit logic using only the standard library."""
import json
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components" / "eetplanning"))
try:
    import model
    import supermarkets as markets
    from supermarkets import jumbo
finally:
    sys.path.pop(0)

URL = "https://www.jumbo.com/producten/melk-123PAK"
TODAY = "2026-01-01"
PRODUCT = {
    "@type": "Product", "sku": "123PAK", "name": "Melk 1,5 L",
    "brand": {"name": "Voorbeeld"}, "gtin13": "0123456789012",
    "image": "https://www.jumbo.com/dam-images/test.jpg",
    "offers": {"priceCurrency": "EUR", "lowPrice": 1.99, "highPrice": 1.99},
}


def page(**override):
    data = {"@graph": [{"@type": "BreadcrumbList"}, {**PRODUCT, **override}]}
    return '<script type="application/ld+json">broken</script><script type="application/ld+json">' + json.dumps(data) + "</script>"


class Response:
    content_type = "text/html"

    def __init__(self, body=None, status=200, location=None):
        self.body = (body if body is not None else page()).encode()
        self.status = status
        self.content = self
        self.headers = {"Location": location}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        pass

    async def iter_chunked(self, size):
        for i in range(0, len(self.body), size):
            yield self.body[i:i + size]


class Session:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.urls = []

    def get(self, url, *, allow_redirects, headers, timeout):
        assert not allow_redirects
        assert "text/html" in headers["Accept"] and "nl-NL" in headers["Accept-Language"]
        self.urls.append(url)
        return next(self.responses, Response())


class JumboTests(unittest.TestCase):
    def test_graph_and_pack(self):
        result = jumbo.parse(page(), URL)
        self.assertEqual((result["package_size"], result["unit"], result["comparison_size"]), (1500, "ml", 0.001))
        self.assertEqual(result["ean"], "0123456789012")
        self.assertEqual(result["image_url"], PRODUCT["image"])
        self.assertEqual(result["package_price"], 1.99)
        self.assertEqual(jumbo.parse(page(name="Bloem 0.5 kg"), URL)["package_size"], 500)
        self.assertEqual(jumbo.parse(page(name="Eieren 6 Stuks"), URL)["unit"], "stuk")

    def test_ambiguous_values_not_imported(self):
        for name in ("Melk 4 x 2.4 L", "Melk 6x1 L", "Melk", "Melk 1 L + 1 L", "Melk 0 ml"):
            result = jumbo.parse(page(name=name, image="https://elsewhere.test/img", gtin13="0123456789013",
                                      offers={"priceCurrency": "EUR", "lowPrice": 1, "highPrice": 2}), URL)
            self.assertFalse({"package_size", "image_url", "ean", "package_price"} & result.keys())
        for offers in ({"priceCurrency": "USD", "price": 2}, {"priceCurrency": "EUR", "price": 0}, []):
            self.assertNotIn("package_price", jumbo.parse(page(offers=offers), URL))

    def test_wrong_or_ambiguous_product(self):
        for body in ("<html>empty</html>", page(sku="987PAK"), page() + page(), page(name="")):
            with self.assertRaises(ValueError):
                jumbo.parse(body, URL)


class LookupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = markets.Supermarkets()
        self.session = Session()
        self.data = markets.configure(model.migrate(model.empty()), "jumbo", True)
        self.category = self.data["category_order"][0]

    async def lookup(self, url=URL, key=None):
        return await self.service.lookup(self.data, self.session, url, key)

    def apply(self, result, refresh=False, **payload):
        return self.service.apply(self.data, {"preview_id": result["preview_id"], **payload},
                                  refresh, model.change, TODAY)

    async def test_off_by_default_and_profile_binding(self):
        data = model.migrate(model.empty())
        self.assertFalse(markets.catalog(data)["jumbo"]["enabled"])
        with self.assertRaises(ValueError):
            await self.service.lookup(data, self.session, URL)
        self.assertEqual(self.session.urls, [])
        payload = {"name": "Test", "profile_id": "shop", "supermarket": "jumbo"}
        with self.assertRaises(ValueError):
            model.change(data, "upsert_store_profile", payload, TODAY)
        edited = model.change(self.data, "upsert_store_profile", payload, TODAY)
        edited = markets.configure(edited, "jumbo", False)
        edited = model.change(edited, "upsert_store_profile", {"profile_id": "shop", "name": "Renamed"}, TODAY)
        self.assertEqual(edited["store_profiles"]["shop"]["supermarket"], "jumbo")

    async def test_invalid_urls_do_not_connect(self):
        for url in ("http://www.jumbo.com/producten/melk-123PAK", "https://www.jumbo.com.evil.test/producten/a-123PAK",
                    "https://www.jumbo.com@evil.test/producten/a-123PAK", URL.replace(".com", ".com:123"),
                    "https://127.0.0.1/", "https://www.jumbo.com/recepten/a-123PAK", "https://www.jumbo.com/"):
            with self.assertRaises(ValueError):
                await self.lookup(url)
        self.assertEqual(self.session.urls, [])

    async def test_redirect_safety_and_limits(self):
        for location in ("//other.test/producten/a-123PAK", "/producten/ander-456PAK"):
            self.session = Session(Response(status=302, location=location))
            with self.assertRaises(ValueError):
                await self.lookup()
            self.assertEqual(self.session.urls, [URL])
        self.session = Session(Response(status=301, location="/producten/nieuwe-naam-123PAK"))
        response = await self.lookup(URL + "?track=1#test")
        self.assertEqual(self.session.urls, [URL, URL.replace("melk", "nieuwe-naam")])
        self.assertEqual(response["product"]["product_url"], self.session.urls[-1])
        for bad in (Response(status=404), Response("x" * (markets.MAX_BYTES + 1))):
            self.session = Session(bad)
            with self.assertRaises(ValueError):
                await self.lookup()
        self.assertFalse(self.data["products"])

    async def test_import_only_after_review_and_no_duplicates(self):
        before = deepcopy(self.data)
        proposal = await self.lookup()
        self.assertEqual(self.data, before)
        proposal["changes"]["brand"] = "Client edit"
        self.data, response = self.apply(proposal, category_id=self.category)
        saved = self.data["products"][response["product_id"]]
        self.assertEqual(saved["brand"], "Voorbeeld")
        self.assertEqual(saved["category_id"], self.category)
        self.assertIsNone(saved["stock_name"])
        self.assertNotIn("package_price", saved)
        self.assertFalse(self.data.get("stock"))
        with self.assertRaises(ValueError):
            self.apply(proposal)
        duplicate = await self.lookup(URL.replace("melk", "nieuwe-naam"))
        self.assertNotIn("preview_id", duplicate)
        self.assertEqual(duplicate["matches"][0]["product_id"], response["product_id"])

    async def test_price_is_opt_in(self):
        self.data, response = self.apply(await self.lookup(), include_price=True)
        product = self.data["products"][response["product_id"]]
        self.assertEqual(product["package_price"], 1.99)
        self.assertNotIn("preview_id", await self.lookup(None, response["product_id"]))

    async def test_fill_only_and_protect_personal_data(self):
        self.data["stock"] = {"Melk": {"quantity": 3, "unit": "pak", "category": "Zuivel"}}
        payload = {"product_id": "a", "product_url": URL, "name": "Mijn melk", "stock_name": "Melk",
                   "category": "Zuivel", "unit": "pak", "package_size": 1, "receipt_aliases": ["BON"],
                   "package_price": 2.20, "receipt_reference_price": 1.80, "brand": "Eigen merk"}
        self.data = model.change(self.data, "upsert_product", payload, TODAY)
        self.data["recipes"]["dinner"] = {"ingredient_amounts": [{"product_id": "a"}]}
        before = deepcopy(self.data)
        result = await self.lookup(None, "a")
        self.assertEqual(set(result["changes"]), {"image_url", "ean"})
        updated, response = self.apply(result, True, product_id="a", include_price=True)
        before["products"]["a"].update(result["changes"])
        self.assertEqual(updated, before)
        self.assertEqual(response["product_id"], "a")

    async def test_guard_expiry_state_and_target(self):
        self.data["products"]["a"] = {"name": "Mijn melk", "product_url": URL}
        result = await self.lookup(None, "a")
        with self.assertRaises(ValueError):
            self.apply(result, True, product_id="b")
        with self.assertRaises(ValueError):
            self.apply(result)
        with patch.object(markets, "monotonic", return_value=float("inf")), self.assertRaises(ValueError):
            self.apply(result, True, product_id="a")
        self.data["products"]["a"]["brand"] = "Later ingevoerd"
        with self.assertRaises(ValueError):
            self.apply(result, True, product_id="a")
        self.data = markets.configure(self.data, "jumbo", False)
        with self.assertRaises(ValueError):
            self.apply(result, True, product_id="a")

    async def test_conflicting_identity(self):
        self.data["products"]["a"] = {"name": "Mijn melk", "ean": "11111111"}
        with self.assertRaises(ValueError):
            await self.lookup(URL, "a")
        self.data["products"]["a"] = {"name": "Mijn melk", "product_url": URL.replace("123", "456")}
        with self.assertRaises(ValueError):
            await self.lookup(URL, "a")
        self.data["products"]["b"] = {"name": "Nog een melk", "ean": PRODUCT["gtin13"]}
        self.assertNotIn("preview_id", await self.lookup())
