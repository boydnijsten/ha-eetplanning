"""Local meal planning integration."""
from pathlib import Path
import voluptuous as vol
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from .const import DOMAIN, CARD_URL
from .storage import Database

OPS = ("upsert_recipe", "set_plan", "finish_meal", "add_freezer", "consume_freezer", "set_preferences", "set_prep_task", "set_stock", "adjust_stock", "record_stock_use")


async def async_setup(hass, config):
    async def get_data(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        return db.get_data()

    async def mutate(call):
        db = hass.data.get(DOMAIN)
        if db is None:
            raise HomeAssistantError("Configure Eetplanning first")
        try:
            await db.mutate(call.service, dict(call.data["payload"]))
        except (ValueError, KeyError, TypeError) as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(DOMAIN, "get_data", get_data,
                                 schema=vol.Schema({}), supports_response=SupportsResponse.ONLY)
    for operation in OPS:
        hass.services.async_register(DOMAIN, operation, mutate,
                                     schema=vol.Schema({vol.Required("payload"): dict}))
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(Path(__file__).parent / "eetplanning-card.js"), False)
    ])
    return True


async def async_setup_entry(hass, entry):
    db = Database(hass)
    await db.load()
    hass.data[DOMAIN] = db
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, ["sensor"]):
        hass.data.pop(DOMAIN, None)
        return True
    return False
