"""Optional integration check with HA Core installed. No real network or production store."""
import asyncio
import socket
import ssl
import tempfile
import unittest
from unittest.mock import Mock, call, patch

import aiohttp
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
        self.client = self.enterContext(patch("custom_components.eetplanning.supermarkets.services.async_get_clientsession"))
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
        with self.assertLogs("custom_components.eetplanning.supermarkets.services") as logs:
            with self.assertRaisesRegex(HomeAssistantError, "tijdslimiet.*TimeoutError, IPv4"):
                await self.call("lookup_product", product_url=URL)
        self.assertNotIn(URL, str(logs.output))
        self.assertEqual(self.fetch.await_count, 2)
        self.assertEqual(before, self.db.data)

    async def test_ipv4_fallback_with_fresh_preview(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        self.fetch.side_effect = [aiohttp.SocketTimeoutError(), (PAGE, URL)]
        result = await self.call("lookup_product", product_url=URL)
        self.assertIn("preview_id", result)
        self.assertEqual(self.client.call_args_list, [
            call(self.hass, family=socket.AF_UNSPEC), call(self.hass, family=socket.AF_INET)
        ])
        self.assertEqual([x.kwargs["timeout"].total for x in self.fetch.await_args_list], [9, 16])
        self.assertFalse(self.db.data["products"])

    async def test_no_retry_for_certificate_dns_or_site_rejections(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        for error, message in (
            (aiohttp.ClientConnectorCertificateError(Mock(), ssl.CertificateError()), "TLS"),
            (aiohttp.ClientConnectorDNSError(Mock(), OSError()), "DNS"),
            (ValueError("HTTP 429"), "HTTP 429"),
            (ValueError("ander artikelnummer"), "ander artikelnummer"),
        ):
            with self.subTest(message=message):
                self.fetch.reset_mock()
                self.fetch.side_effect = error
                with self.assertRaisesRegex(HomeAssistantError, message):
                    await self.call("lookup_product", product_url=URL)
                self.fetch.assert_awaited_once()
        self.assertFalse(self.db.data["products"])

    async def test_cancelled_lookup_is_not_retried(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        self.fetch.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.call("lookup_product", product_url=URL)
        self.fetch.assert_awaited_once()
