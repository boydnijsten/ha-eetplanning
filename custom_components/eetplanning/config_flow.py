import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import CONF_SHOPPING_ENTITY, DEFAULT_SHOPPING_ENTITY, DOMAIN


class EetplanningConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="Eetplanning", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return EetplanningOptionsFlow()


class EetplanningOptionsFlow(config_entries.OptionsFlowWithReload):
    """Central settings that belong to the installation, not to a dashboard card."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SHOPPING_ENTITY, DEFAULT_SHOPPING_ENTITY)
        schema = vol.Schema({
            vol.Required(CONF_SHOPPING_ENTITY, default=current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="todo")
            ),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
