"""Optional integration check with HA Core installed. No real network or production store."""
import tempfile
import unittest
from unittest.mock import Mock, patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components import eetplanning
from custom_components.eetplanning.storage import Database

URL = "https://www.jumbo.com/producten/test-123PAK"
PAGE = """<script type="application/ld+json">
{"@type":"Product","sku":"123PAK","name":"Test 2 L","offers":{"price":2.40,"priceCurrency":"EUR"}}
</script>"""


class MarketActions(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hass = HomeAssistant(tmp.name)
        self.addAsyncCleanup(self.hass.async_stop, force=True)
        with patch.object(HomeAssistant, "http", Mock(), create=True):
            await eetplanning.async_setup(self.hass, {})
        self.db = self.hass.data["eetplanning"] = Database(self.hass)
        await self.db.load()
        self.enterContext(patch("custom_components.eetplanning.supermarkets.services.async_get_clientsession"))
        self.fetch = self.enterContext(patch("custom_components.eetplanning.supermarkets.fetch", return_value=(PAGE, URL)))

    async def call(self, service, **payload):
        return await self.hass.services.async_call(
            "eetplanning", service, {"payload": payload} if payload else {}, blocking=True,
            return_response=service not in ("set_supermarket", "upsert_store_profile"),
        )

    async def test_store_and_response(self):
        self.assertFalse((await self.call("get_supermarkets"))["supermarkets"]["jumbo"]["enabled"])
        with self.assertRaises(HomeAssistantError):
            await self.call("lookup_product", product_url=URL)
        self.fetch.assert_not_awaited()
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        await self.call("upsert_store_profile", profile_id="shop", name="Winkel", supermarket="jumbo")
        preview = await self.call("lookup_product", product_url=URL)
        self.assertFalse(self.db.data["products"])
        result = await self.call("import_product", preview_id=preview["preview_id"])
        with self.assertRaises(HomeAssistantError):
            await self.call("import_product", preview_id=preview["preview_id"])
        key = result["product_id"]
        self.assertNotIn("package_price", self.db.data["products"][key])
        preview = await self.call("lookup_product", product_id=key)
        result = await self.call("refresh_product", product_id=key, preview_id=preview["preview_id"], include_price=True)
        self.assertEqual(result["applied"], ["package_price"])
        await self.call("set_supermarket", supermarket="jumbo", enabled=False)
        saved = Database(self.hass)
        await saved.load()
        self.assertEqual(self.db.data, saved.data)
        self.assertEqual(saved.view()["products"][key]["unit_price"], 1.2)
        self.assertEqual(saved.view()["store_profiles"]["shop"]["supermarket"], "jumbo")
        self.assertFalse(saved.view()["supermarkets"]["jumbo"]["enabled"])
        self.assertFalse(saved.data.get("stock"))

    async def test_network_failure(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        before = self.db.get_data()
        self.fetch.side_effect = TimeoutError
        with self.assertRaisesRegex(HomeAssistantError, "niet bereikbaar"):
            await self.call("lookup_product", product_url=URL)
        self.assertEqual(before, self.db.data)
