"""Dashboard state; the full database is read through get_data."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.const import MATCH_ALL
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_change
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([MealSensor(hass.data[DOMAIN]), ExpiringSensor(hass.data[DOMAIN])])


class BaseSensor(SensorEntity):
    _attr_should_poll = False

    def __init__(self, db):
        self.db = db
        self._cached = None

    def _view(self):
        # One snapshot per state write instead of one per property.
        if self._cached is None:
            self._cached = self.db.view()
        return self._cached

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, DOMAIN + "_updated", self._refresh))
        self.async_on_remove(async_track_time_change(self.hass, self._refresh, minute=[0, 15, 30, 45], second=0))

    @callback
    def _refresh(self, *_):
        self._cached = None
        self.async_write_ha_state()


class MealSensor(BaseSensor):
    _attr_name = "Eetplanning vandaag"
    _attr_unique_id = "eetplanning_today"
    _attr_icon = "mdi:silverware-fork-knife"
    # The full dashboard view far exceeds the recorder's attribute limit; dashboards read it live.
    _unrecorded_attributes = frozenset({MATCH_ALL})

    @property
    def native_value(self):
        return (self._view()["today"]["name"] or "Niet gepland")[:255]

    @property
    def extra_state_attributes(self):
        return self._view()


class ExpiringSensor(BaseSensor):
    _attr_name = "Eetplanning vriezer waarschuwing"
    _attr_unique_id = "eetplanning_expiring"
    _attr_icon = "mdi:snowflake-alert"
    _attr_native_unit_of_measurement = "porties"

    @property
    def native_value(self):
        return sum(x["portions"] for x in self._view()["expiring"])

    @property
    def extra_state_attributes(self):
        return {"batches": self._view()["expiring"]}
