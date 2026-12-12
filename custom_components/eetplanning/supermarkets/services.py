"""Home Assistant actions for the optional supermarket integrations."""
import asyncio
import errno
import logging
import socket
from time import monotonic

import aiohttp
import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import DOMAIN
from . import catalog

_LOGGER = logging.getLogger(__name__)


def _failure(error):
    """Return a safe message and whether a second connection is appropriate."""
    if isinstance(error, aiohttp.ClientConnectorDNSError):
        return "DNS kon het webadres van de supermarkt niet vinden.", False
    if isinstance(error, aiohttp.ClientSSLError):
        return "Beveiligde verbinding met de supermarkt mislukt (TLS). Controleer de systeemklok.", False
    if isinstance(error, aiohttp.ConnectionTimeoutError):
        return "Verbinding met de supermarkt opzetten duurde te lang.", True
    if isinstance(error, aiohttp.SocketTimeoutError):
        return "De supermarkt antwoordde niet op tijd bij het lezen van de pagina.", True
    if isinstance(error, TimeoutError):
        return "De tijdslimiet voor het ophalen van de productpagina is verstreken.", True
    if isinstance(error, aiohttp.ServerDisconnectedError):
        return "De supermarkt heeft de verbinding verbroken.", True
    if isinstance(error, aiohttp.ClientOSError):
        transient = error.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ECONNRESET, errno.ETIMEDOUT)
        return "Netwerkverbinding met de supermarkt mislukt.", transient
    if isinstance(error, aiohttp.ClientPayloadError):
        return "De productpagina is onvolledig ontvangen.", False
    return "Het ophalen van de productpagina is mislukt.", False


async def _lookup(hass, db, payload):
    """One bounded IPv4 fallback on transport failures only, never on a save."""
    started = monotonic()
    attempts = ((socket.AF_UNSPEC, 9), (socket.AF_INET, 16))
    for family, seconds in attempts:
        timeout = aiohttp.ClientTimeout(total=seconds, connect=5, sock_read=seconds - 1)
        session = async_get_clientsession(hass, family=family)
        try:
            return await db.markets.lookup(db.data, session, timeout=timeout, **payload)
        except (aiohttp.ClientError, TimeoutError) as err:
            message, retry = _failure(err)
            code = type(err).__name__
            if retry and family == socket.AF_UNSPEC:
                _LOGGER.debug("Supermarket lookup: %s after %.1fs, retrying over IPv4", code, monotonic() - started)
                continue
            route = "IPv4" if family == socket.AF_INET else "standaard"
            _LOGGER.warning("Supermarket lookup failed (%s, %s, %.1fs)", code, route, monotonic() - started)
            raise HomeAssistantError(f"{message} ({code}, {route})") from err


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
