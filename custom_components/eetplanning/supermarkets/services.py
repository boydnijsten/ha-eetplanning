"""Home Assistant actions for the optional supermarket integrations."""
import voluptuous as vol
from aiohttp import ClientError
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import DOMAIN
from . import catalog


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
                return await db.markets.lookup(db.data, async_get_clientsession(hass), **payload)
            return await db.market_change(call.service, payload)
        except (ClientError, TimeoutError) as err:
            raise HomeAssistantError("Supermarkt niet bereikbaar. Probeer het later opnieuw.") from err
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
