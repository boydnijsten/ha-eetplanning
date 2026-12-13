"""Local meal planning integration."""
from pathlib import Path
import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from .const import CARD_URL, CONF_SHOPPING_ENTITY, DEFAULT_SHOPPING_ENTITY, DOMAIN
from .storage import Database
from .supermarkets.services import register as register_supermarkets
from .model import recipe_details, CATEGORY_OPS, LOCATION_OPS, category_settings
from .api_schema import describe


def api_error(err):
    """Turn a validation error into a readable action error."""
    if isinstance(err, KeyError):
        return HomeAssistantError(f"Verplicht veld ontbreekt of verwijzing is onbekend: {err.args[0] if err.args else err}. Zie describe_actions.")
    return HomeAssistantError(str(err))

OPS = ("upsert_recipe", "set_plan", "schedule_recipe", "take_planned_freezer", "swap_plan", "finish_meal", "add_freezer", "set_freezer_note", "consume_freezer", "set_preferences", "set_prep_task", "set_stock", "adjust_stock", "record_stock_use", "undo_inventory", "upsert_product", "add_product_to_stock", "delete_product", "delete_stock") + CATEGORY_OPS + LOCATION_OPS


class CardView(HomeAssistantView):
    """Serve the public JavaScript asset without browser caching."""

    url = CARD_URL
    name = "eetplanning:card"
    requires_auth = False

    def __init__(self, content: bytes):
        self._content = content

    async def get(self, request):
        return web.Response(
            body=self._content,
            content_type="application/javascript",
            charset="utf-8",
            headers={"Cache-Control": "no-store, max-age=0"},
        )


async def async_setup(hass, config):
    async def get_data(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        return db.get_data()

    async def get_view(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configureer Eetplanning eerst.")
        return db.view()

    async def get_category_settings(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        return category_settings(db.get_data())

    async def get_recipe(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        try:
            return recipe_details(db.get_data(), call.data["payload"]["recipe_id"])
        except (ValueError, KeyError, TypeError) as err:
            raise api_error(err) from err

    async def describe_actions(call):
        # Static schemas only: works before the integration is configured.
        payload = call.data.get("payload") or {}
        try:
            return describe(payload.get("action"))
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

    async def mutate(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        payload = dict(call.data["payload"])
        dry_run = payload.pop("dry_run", False)
        if type(dry_run) is not bool:
            raise HomeAssistantError("dry_run moet true of false zijn.")
        if dry_run and not call.return_response:
            raise HomeAssistantError("Een dry_run heeft alleen zin met return_response: true.")
        try:
            summary = await db.mutate(call.service, payload, dry_run)
        except (ValueError, KeyError, TypeError) as err:
            raise api_error(err) from err
        return summary if call.return_response else None

    hass.services.async_register(DOMAIN, "get_data", get_data,
                                 schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "get_view", get_view,
                                 schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "get_category_settings", get_category_settings,
                                 schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "get_recipe", get_recipe,
                                 schema=vol.Schema({vol.Required("payload"): dict}), supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "describe_actions", describe_actions,
                                 schema=vol.Schema({vol.Optional("payload"): dict}), supports_response=SupportsResponse.ONLY)
    for operation in OPS:
        hass.services.async_register(DOMAIN, operation, mutate,
                                     schema=vol.Schema({vol.Required("payload"): dict}),
                                     supports_response=SupportsResponse.OPTIONAL)
    register_supermarkets(hass)
    card_path = Path(__file__).parent / "eetplanning-card.js"
    content = await hass.async_add_executor_job(card_path.read_bytes)
    hass.http.register_view(CardView(content))
    return True


async def async_setup_entry(hass, entry):
    db = Database(hass, entry.options.get(CONF_SHOPPING_ENTITY, DEFAULT_SHOPPING_ENTITY))
    await db.load()
    hass.data[DOMAIN] = db
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    db.start_replenishment()
    return True


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, ["sensor"]):
        db = hass.data.pop(DOMAIN, None)
        if db is not None:
            await db.stop_replenishment()
        return True
    return False
