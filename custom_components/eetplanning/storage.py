"""Serialized persistent storage for Eetplanning."""
import asyncio
import logging
from uuid import uuid4
from datetime import timedelta
from copy import deepcopy
from homeassistant.core import callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers import dispatcher
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util
from .const import DEFAULT_SHOPPING_ENTITY, DOMAIN
from .supermarkets import Supermarkets, catalog, configure
from .model import empty, change, snapshot, migrate, replenishment_step, stock_names, use_replenishment_list, describe_change, registration_due

_LOGGER = logging.getLogger(__name__)
STOCK_OPERATIONS = {"set_stock", "adjust_stock", "record_stock_use", "finish_meal", "set_prep_task",
                    "undo_inventory", "set_preferences", "upsert_product", "add_product_to_stock",
                    "delete_product", "delete_stock"}


class Database:
    def __init__(self, hass, shopping_entity=DEFAULT_SHOPPING_ENTITY):
        self.hass = hass
        self.shopping_entity = shopping_entity
        self.store = Store(hass, 1, DOMAIN, private=True)
        self.lock = asyncio.Lock()
        self.markets = Supermarkets()
        self._instance = uuid4().hex
        self._revision = 0
        self.data = migrate(empty())
        self._stop_interval = None
        self._sync_task = None
        self._stopped = False
        self.replenishment_error = None

    async def _save(self, updated):
        """Publish a new revision only after the storage write succeeds."""
        await self.store.async_save(updated)
        self.data = updated
        self._revision += 1

    async def load(self):
        saved = await self.store.async_load()
        if saved is not None:
            updated = use_replenishment_list(migrate(saved), self.shopping_entity, DEFAULT_SHOPPING_ENTITY)
            if updated != saved:
                await self._save(updated)
            else:
                self.data = updated
        else:
            self.data = use_replenishment_list(self.data, self.shopping_entity, DEFAULT_SHOPPING_ENTITY)

    async def mutate(self, operation, payload, dry_run=False):
        """Apply a mutation and return a summary. A dry run validates and summarizes only:
        nothing is stored, no update is signalled and the shopping list is not touched."""
        async with self.lock:
            before = self.data
            updated = change(before, operation, payload, dt_util.now().date().isoformat())
            if not dry_run:
                await self._save(updated)
        summary = {"dry_run": dry_run, "changes": describe_change(before, updated)}
        if dry_run:
            return summary
        dispatcher.async_dispatcher_send(self.hass, DOMAIN + "_updated")
        if operation in STOCK_OPERATIONS:
            await self.sync_replenishment()
        return summary

    async def market_change(self, operation, payload):
        # A lookup is read-only. Merge the reviewed fields against the latest state under the lock.
        async with self.lock:
            if self._stopped:
                raise ValueError("Eetplanning is opnieuw geladen.")
            if operation == "set_supermarket":
                updated = configure(self.data, payload["supermarket"], payload["enabled"])
                response = None
            else:
                updated, response = self.markets.apply(
                    self.data, payload, operation == "refresh_product", change, dt_util.now().date().isoformat()
                )
            await self._save(updated)
            if operation == "set_supermarket":
                if not payload["enabled"]:
                    self.markets = Supermarkets()
            else:
                self.markets.forget(payload["preview_id"])
        dispatcher.async_dispatcher_send(self.hass, DOMAIN + "_updated")
        return response

    def start_replenishment(self):
        self._stop_interval = async_track_time_interval(self.hass, self._queue_sync, timedelta(minutes=1))
        self._queue_sync()

    @callback
    def _queue_sync(self, *_):
        if not self._stopped and (self._sync_task is None or self._sync_task.done()):
            self._sync_task = self.hass.async_create_task(self.sync_replenishment())

    async def stop_replenishment(self):
        self._stopped = True
        if self._stop_interval:
            self._stop_interval()
            self._stop_interval = None
        if self._sync_task and not self._sync_task.done():
            self._sync_task.cancel()
            await asyncio.gather(self._sync_task, return_exceptions=True)
        async with self.lock:
            pass

    async def sync_replenishment(self):
        if self._stopped:
            return
        changed = False
        old_error = self.replenishment_error
        async with self.lock:
            if self._stopped:
                return
            try:
                state = self.hass.states.get(self.shopping_entity)
                if state is None or state.state in ("unavailable", "unknown"):
                    raise RuntimeError("Boodschappenlijst niet beschikbaar")
                limit = 4 * (len(stock_names(self.data)) + len(self.data.get("replenishment_ledger", {}))) + 10
                previous_action = None
                for _ in range(limit):
                    response = await self.hass.services.async_call("todo", "get_items",
                        {"entity_id": self.shopping_entity, "status": ["needs_action", "completed"]},
                        blocking=True, return_response=True)
                    items = response[self.shopping_entity]["items"]
                    if not isinstance(items, list):
                        raise ValueError("Invalid to-do response")
                    ledger, action = replenishment_step(self.data, items)
                    if ledger != self.data.get("replenishment_ledger", {}):
                        updated = deepcopy(self.data)
                        updated["replenishment_ledger"] = ledger
                        await self._save(updated)
                        changed = True
                    if action is None:
                        break
                    if action == previous_action:
                        raise RuntimeError("Boodschappenlijst bevestigde de wijziging niet")
                    previous_action = action
                    service, payload = action
                    await self.hass.services.async_call("todo", service,
                        {"entity_id": self.shopping_entity, **payload}, blocking=True)
                else:
                    raise RuntimeError("Aanvulsynchronisatie heeft de limiet bereikt")
                self.replenishment_error = None
            except Exception as err:
                # Stock is already committed; never report it as failed because the list failed.
                self.replenishment_error = str(err) or type(err).__name__
                if self.replenishment_error != old_error:
                    _LOGGER.warning("Automatic stock shopping sync failed: %s", err)
            if self.replenishment_error != old_error:
                self._revision += 1
        if changed or self.replenishment_error != old_error:
            dispatcher.async_dispatcher_send(self.hass, DOMAIN + "_updated")

    def get_data(self):
        return deepcopy(self.data)

    def view(self, *, compact=False):
        now = dt_util.now()
        today = now.date().isoformat()
        result = snapshot(self.data, today, registration_due(self.data, now.hour, now.minute), compact=compact)
        # A new day and a config entry reload both invalidate browser caches.
        result["revision"] = f"{self._instance}:{today}:{self._revision}"
        if not compact:
            result["supermarkets"] = catalog(self.data)
        result["replenishment_error"] = self.replenishment_error
        result["shopping_entity"] = self.shopping_entity
        result["automatic_shopping"] = {r["uid"]: r["expected"] for r in self.data.get("replenishment_ledger", {}).values() if r.get("mode") == "owned" and r.get("uid")}
        return result
