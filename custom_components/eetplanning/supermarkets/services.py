"""Home Assistant actions for the optional supermarket integrations."""
import errno
import logging
import socket
import ssl
from contextlib import aclosing, asynccontextmanager
from time import monotonic

import aiohttp
import httpx2
import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.util.ssl import SSL_ALPN_HTTP11_HTTP2

from ..const import DOMAIN
from . import catalog

_LOGGER = logging.getLogger(__name__)
_HEADERS = {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "nl-NL,nl;q=0.9"}


class _PageRequest:
    """Open one validated URL at a time. Never reuse cookies for product lookups."""

    def __init__(self, hass, fallback):
        self.hass = hass
        self.fallback = fallback
        self.route = "IPv4" if fallback else "HTTPX"
        self.phase = "wachten op antwoord"
        self.version = None

    @asynccontextmanager
    async def __call__(self, url):
        self.phase = "wachten op antwoord"
        self.version = None
        if self.fallback:
            session = async_create_clientsession(
                self.hass, family=socket.AF_INET, auto_cleanup=False, cookie_jar=aiohttp.DummyCookieJar()
            )
            try:
                timeout = aiohttp.ClientTimeout(total=10, connect=5, sock_read=9)
                async with session.get(url, allow_redirects=False, headers=_HEADERS, timeout=timeout) as response:
                    self.version = f"HTTP/{response.version.major}.{response.version.minor}"
                    self.phase = "pagina lezen"
                    yield response.status, response.headers, response.content.iter_chunked(65536)
            finally:
                session.detach()  # HA owns the shared connector.
            return

        client = get_async_client(self.hass, alpn_protocols=SSL_ALPN_HTTP11_HTTP2)
        request = client.build_request("GET", url, headers=_HEADERS, timeout=httpx2.Timeout(9, connect=5))
        request.headers.pop("Cookie", None)
        response = await client.send(request, stream=True, auth=None, follow_redirects=False)
        async with aclosing(response):
            self.version = response.http_version
            self.phase = "pagina lezen"
            yield response.status_code, response.headers, response.aiter_bytes(chunk_size=65536)


def _failure(error):
    """Classify wrapped network failures without exposing the request or URL."""
    transient = False
    cause = error
    while cause is not None:
        if isinstance(cause, (aiohttp.ClientConnectorDNSError, socket.gaierror)):
            return "DNS kon het webadres van de supermarkt niet vinden.", False
        if isinstance(cause, (aiohttp.ClientSSLError, ssl.SSLError)):
            return "Beveiligde verbinding met de supermarkt mislukt (TLS). Controleer de systeemklok.", False
        if isinstance(cause, OSError) and cause.errno in (
            errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ECONNRESET, errno.ETIMEDOUT
        ):
            transient = True
        cause = cause.__cause__
    if isinstance(error, (aiohttp.ConnectionTimeoutError, httpx2.ConnectTimeout)):
        return "Verbinding met de supermarkt opzetten duurde te lang.", True
    if isinstance(error, (aiohttp.SocketTimeoutError, httpx2.ReadTimeout)):
        return "De supermarkt antwoordde niet op tijd.", True
    if isinstance(error, (TimeoutError, httpx2.TimeoutException)):
        return "De tijdslimiet voor het ophalen van de productpagina is verstreken.", True
    if isinstance(error, (aiohttp.ServerDisconnectedError, httpx2.ReadError, httpx2.RemoteProtocolError)):
        return "De supermarkt heeft de verbinding verbroken.", True
    if isinstance(error, (aiohttp.ClientOSError, httpx2.ConnectError)):
        return "Netwerkverbinding met de supermarkt mislukt.", transient
    if isinstance(error, (aiohttp.ClientPayloadError, httpx2.DecodingError)):
        return "De productpagina is onvolledig ontvangen.", False
    return "Het ophalen van de productpagina is mislukt.", False


async def _lookup(hass, db, payload):
    """Negotiate HTTP/2 first. Retry once over IPv4 only for transient failures."""
    started = monotonic()
    failures = []
    for fallback in (False, True):
        request = _PageRequest(hass, fallback)
        try:
            result = await db.markets.lookup(db.data, request, **payload)
            return {**result, "http_version": request.version}
        except (aiohttp.ClientError, httpx2.HTTPError, httpx2.InvalidURL, TimeoutError) as err:
            message, retry = _failure(err)
            route = request.version or request.route
            failures.append(f"{route} {request.phase} {type(err).__name__}")
            if retry and not fallback:
                continue
            detail = " → ".join(failures)
            _LOGGER.warning("Supermarket lookup failed (%s, %.1fs)", detail, monotonic() - started)
            raise HomeAssistantError(f"{message} ({detail})") from None


def register(hass):
    async def handle(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configureer Eetplanning eerst.")
        payload = call.data.get("payload", {})
        try:
            if call.service == "get_supermarkets":
                return {"supermarkets": catalog(db.data)}
            if call.service == "lookup_product":
                return await _lookup(hass, db, payload)
            return await db.market_change(call.service, payload)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

    def action(name, fields, response=SupportsResponse.ONLY):
        schema = vol.Schema({vol.Required("payload"): fields} if fields else {})
        hass.services.async_register(DOMAIN, name, handle, schema=schema, supports_response=response)

    action("get_supermarkets", {})
    action("set_supermarket", {vol.Required("supermarket"): str, vol.Required("enabled"): bool},
           SupportsResponse.NONE)
    action("lookup_product", {vol.Optional("product_url"): str, vol.Optional("product_id"): str})
    confirm = {vol.Required("preview_id"): str, vol.Optional("include_price"): bool}
    action("import_product", {**confirm, vol.Optional("category_id"): str})
    action("refresh_product", {**confirm, vol.Required("product_id"): str})
