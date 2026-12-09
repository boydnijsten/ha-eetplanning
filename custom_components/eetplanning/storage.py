"""Serialized persistent storage for Eetplanning."""
import asyncio
from copy import deepcopy
from homeassistant.helpers.storage import Store
from homeassistant.helpers import dispatcher
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .model import empty, change, snapshot, migrate


class Database:
    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, DOMAIN, private=True)
        self.lock = asyncio.Lock()
        self.data = empty()

    async def load(self):
        saved = await self.store.async_load()
        if saved is not None:
            updated = migrate(saved)
            if updated != saved:
                await self.store.async_save(updated)
            self.data = updated

    async def mutate(self, operation, payload):
        async with self.lock:
            updated = change(self.data, operation, payload, dt_util.now().date().isoformat())
            await self.store.async_save(updated)
            self.data = updated
        dispatcher.async_dispatcher_send(self.hass, DOMAIN + "_updated")

    def get_data(self):
        return deepcopy(self.data)

    def view(self):
        now = dt_util.now()
        return snapshot(self.data, now.date().isoformat(), (now.hour, now.minute) >= (18, 30))
