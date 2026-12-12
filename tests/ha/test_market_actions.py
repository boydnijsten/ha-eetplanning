"""Optional integration check with HA Core installed. No real network or production store."""
import asyncio
import socket
import ssl
import tempfile
import unittest
from contextlib import asynccontextmanager
from unittest.mock import Mock, patch

import aiohttp
import httpx2
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.ssl import SSL_ALPN_HTTP11_HTTP2

from custom_components import eetplanning
from custom_components.eetplanning.storage import Database
from custom_components.eetplanning.supermarkets import MAX_BYTES, services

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
        self.respond = Mock(side_effect=lambda req: httpx2.Response(
            200, html=PAGE, extensions={"http_version": b"HTTP/2"}
        ))
        client = await self.enterAsyncContext(httpx2.AsyncClient(
            transport=httpx2.MockTransport(self.respond), cookies={"session": "private"}, follow_redirects=True
        ))
        self.primary = self.enterContext(patch.object(services, "get_async_client", return_value=client))
        self.fallback = self.enterContext(patch.object(services, "async_create_clientsession"))

    async def call(self, service, **payload):
        return await self.hass.services.async_call(
            "eetplanning", service, {"payload": payload} if payload else {}, blocking=True,
            return_response=service not in ("set_supermarket", "upsert_store_profile"),
        )

    async def test_store_and_response(self):
        self.assertFalse((await self.call("get_supermarkets"))["supermarkets"]["jumbo"]["enabled"])
        with self.assertRaises(HomeAssistantError):
            await self.call("lookup_product", product_url=URL)
        self.primary.assert_not_called()
        self.fallback.assert_not_called()
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        await self.call("upsert_store_profile", profile_id="shop", name="Winkel", supermarket="jumbo")
        preview = await self.call("lookup_product", product_url=URL + "?tracking=yes#fragment")
        self.primary.assert_called_once_with(self.hass, alpn_protocols=SSL_ALPN_HTTP11_HTTP2)
        self.fallback.assert_not_called()
        request = self.respond.call_args.args[0]
        self.assertEqual((request.method, str(request.url)), ("GET", URL))
        self.assertNotIn("Cookie", request.headers)
        self.assertIn("nl-NL", request.headers["Accept-Language"])
        self.assertIn("text/html", request.headers["Accept"])
        self.assertEqual(preview["http_version"], "HTTP/2")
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
        self.respond.side_effect = httpx2.ReadTimeout(URL)
        self.fallback.return_value.get.side_effect = aiohttp.SocketTimeoutError(URL)
        with self.assertLogs(services.__name__) as logs:
            with self.assertRaisesRegex(HomeAssistantError, "HTTPX.*ReadTimeout.*IPv4.*SocketTimeoutError") as error:
                await self.call("lookup_product", product_url=URL)
        self.assertNotIn(URL, str(logs.output) + str(error.exception))
        self.respond.assert_called_once()
        self.fallback.return_value.get.assert_called_once()
        self.fallback.return_value.detach.assert_called_once()
        self.assertEqual(before, self.db.data)

    async def test_ipv4_fallback_with_fresh_preview(self):
        async def chunks(size):
            yield PAGE.encode()

        @asynccontextmanager
        async def get(url, **kwargs):
            self.assertEqual(url, URL)
            self.assertFalse(kwargs["allow_redirects"])
            response = Mock(status=200, version=aiohttp.HttpVersion11, headers={"Content-Type": "text/html"})
            response.content.iter_chunked = chunks
            yield response

        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        self.respond.side_effect = httpx2.ReadTimeout("timeout")
        self.fallback.return_value.get.side_effect = get
        result = await self.call("lookup_product", product_url=URL)
        self.assertIn("preview_id", result)
        self.assertEqual(result["http_version"], "HTTP/1.1")
        self.respond.assert_called_once()
        self.fallback.assert_called_once()
        self.assertEqual(self.fallback.call_args.kwargs["family"], socket.AF_INET)
        self.assertIsInstance(self.fallback.call_args.kwargs["cookie_jar"], aiohttp.DummyCookieJar)
        self.fallback.return_value.detach.assert_called_once()
        self.assertFalse(self.db.data["products"])

    async def test_mid_page_timeout_diagnostic(self):
        class Stalled(httpx2.AsyncByteStream):
            async def __aiter__(self):
                yield b"partial"
                raise httpx2.ReadTimeout(URL)

        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        response = httpx2.Response(200, headers={"Content-Type": "text/html"}, stream=Stalled(),
                                   extensions={"http_version": b"HTTP/2"})
        self.respond.side_effect = [response]
        self.fallback.return_value.get.side_effect = TimeoutError
        with self.assertLogs(services.__name__):
            with self.assertRaisesRegex(HomeAssistantError, "HTTP/2 pagina lezen ReadTimeout.*IPv4.*TimeoutError"):
                await self.call("lookup_product", product_url=URL)
        self.assertTrue(response.is_closed)
        self.assertFalse(self.db.data["products"])

    async def test_no_retry_for_certificate_or_dns_errors(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        for cause, message in ((ssl.CertificateError(), "TLS"), (socket.gaierror(), "DNS")):
            with self.subTest(message=message), self.assertLogs(services.__name__):
                self.respond.reset_mock()
                error = httpx2.ConnectError(URL)
                error.__cause__ = cause
                self.respond.side_effect = error
                with self.assertRaisesRegex(HomeAssistantError, message):
                    await self.call("lookup_product", product_url=URL)
                self.respond.assert_called_once()
                self.fallback.assert_not_called()
        self.assertFalse(self.db.data["products"])

    async def test_no_retry_for_rejections_redirects_or_invalid_content(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        for response, message in (
            (httpx2.Response(429), "HTTP 429"),
            (httpx2.Response(302, headers={"Location": "https://example.org/"}), "HTTPS"),
            (httpx2.Response(301, headers={"Location": "/producten/test-456PAK"}), "ander artikelnummer"),
            (httpx2.Response(200, json={}), "geen HTML"),
            (httpx2.Response(200, html="x" * (MAX_BYTES + 1)), "te groot"),
        ):
            with self.subTest(message=message):
                self.respond.reset_mock()
                self.respond.side_effect = [response]
                with self.assertRaisesRegex(HomeAssistantError, message):
                    await self.call("lookup_product", product_url=URL)
                self.respond.assert_called_once()
                self.fallback.assert_not_called()
        self.assertFalse(self.db.data["products"])

    async def test_cancelled_lookup_is_not_retried(self):
        await self.call("set_supermarket", supermarket="jumbo", enabled=True)
        self.respond.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.call("lookup_product", product_url=URL)
        self.respond.assert_called_once()
        self.fallback.assert_not_called()
