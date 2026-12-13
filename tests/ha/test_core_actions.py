"""Integration checks for core actions with HA Core installed. Temporary store only."""
import tempfile
import unittest
from unittest.mock import Mock, patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components import eetplanning
from custom_components.eetplanning.const import DEFAULT_SHOPPING_ENTITY
from custom_components.eetplanning.storage import Database

RECIPE = {"recipe_id": "testrecept", "name": "Testrecept"}


class CoreActions(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hass = HomeAssistant(self.tmp.name)
        self.addAsyncCleanup(self.hass.async_stop, force=True)
        with patch.object(HomeAssistant, "http", Mock(), create=True):
            await eetplanning.async_setup(self.hass, {})
        self.db = self.hass.data["eetplanning"] = Database(self.hass)
        await self.db.load()

    async def call(self, service, payload, response=True):
        return await self.hass.services.async_call(
            "eetplanning", service, {"payload": payload}, blocking=True, return_response=response,
        )

    async def test_dry_run_saves_nothing_and_returns_summary(self):
        before = self.db.get_data()
        result = await self.call("upsert_recipe", {**RECIPE, "dry_run": True})
        self.assertEqual(result["dry_run"], True)
        self.assertEqual(result["changes"]["recipes"]["added"], ["testrecept"])
        self.assertEqual(self.db.get_data(), before)
        self.assertIsNone(await self.db.store.async_load())

    async def test_normal_call_saves_and_optionally_returns_summary(self):
        self.assertIsNone(await self.call("upsert_recipe", RECIPE, response=False))
        self.assertIn("testrecept", self.db.get_data()["recipes"])
        result = await self.call("upsert_recipe", {**RECIPE, "name": "Ander testrecept"})
        self.assertEqual((result["dry_run"], result["changes"]["recipes"]["changed"]), (False, ["testrecept"]))
        self.assertEqual((await self.db.store.async_load())["recipes"]["testrecept"]["name"], "Ander testrecept")

    async def test_dry_run_requires_response_and_boolean(self):
        with self.assertRaises(HomeAssistantError):
            await self.call("upsert_recipe", {**RECIPE, "dry_run": True}, response=False)
        with self.assertRaises(HomeAssistantError):
            await self.call("upsert_recipe", {**RECIPE, "dry_run": "ja"})
        self.assertNotIn("testrecept", self.db.get_data()["recipes"])

    async def test_invalid_dry_run_reports_validation_error(self):
        with self.assertRaises(HomeAssistantError):
            await self.call("upsert_recipe", {"recipe_id": "testrecept", "dry_run": True})

    async def test_missing_field_gives_readable_error(self):
        with self.assertRaisesRegex(HomeAssistantError, "Verplicht veld ontbreekt.*name"):
            await self.call("adjust_stock", {"delta": 1})

    async def test_storage_locations_through_actions(self):
        await self.call("upsert_storage_location", {"location_id": "loc-test", "name": "Testlocatie"}, response=False)
        await self.call("set_stock", {"name": "Melk", "quantity": 1, "unit": "pak", "storage_location": "testlocatie"}, response=False)
        view = self.db.view()
        self.assertIn("Testlocatie", view["storage_locations"])
        self.assertEqual(view["stock"]["Melk"]["storage_location_id"], "loc-test")
        with self.assertRaises(HomeAssistantError):
            await self.call("delete_storage_location", {"location_id": "loc-test"}, response=False)
        await self.call("delete_storage_location", {"location_id": "loc-test", "replacement_location_id": "loc-kelder"}, response=False)
        self.assertEqual(self.db.view()["stock"]["Melk"]["storage_location"], "Kelder")
        self.assertIsNone(self.db.view()["meal_registration_from"])
        self.assertTrue(self.db.view()["after_dinner"])

    async def test_preferences_validation_preview_and_persistence(self):
        schema = (await self.call("describe_actions", {"action": "set_preferences"}))["payload"]
        self.assertFalse(schema["properties"]["preferences"]["additionalProperties"])
        patch = {"assistant_notes": {"test": "voorbeeld"}, "meal_registration_from": "17:45"}
        result = await self.call("set_preferences", {"preferences": patch, "dry_run": True})
        self.assertEqual(result["changes"]["preferences"]["added"], sorted(patch))
        self.assertIsNone(await self.db.store.async_load())
        await self.call("set_preferences", {"preferences": patch})
        for dry_run in (True, False):
            with self.assertRaisesRegex(HomeAssistantError, "Onbekende voorkeur.*typo"):
                await self.call("set_preferences", {"preferences": {"assistant_notes": {}, "typo": 1},
                                                    "dry_run": dry_run})
        reloaded = Database(self.hass)
        await reloaded.load()
        self.assertEqual(reloaded.get_data()["preferences"], patch)
        self.assertEqual(self.db.get_data()["preferences"], patch)

    async def test_describe_actions(self):
        listing = await self.hass.services.async_call(
            "eetplanning", "describe_actions", {}, blocking=True, return_response=True)
        names = {a["name"] for a in listing["actions"]}
        self.assertTrue({"describe_actions", "upsert_recipe", "set_stock"} <= names)
        detail = await self.call("describe_actions", {"action": "upsert_recipe"})
        self.assertIn("dry_run", detail["payload"]["properties"])
        with self.assertRaises(HomeAssistantError):
            await self.call("describe_actions", {"action": "bestaat_niet"})


class ShoppingList(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.hass = HomeAssistant(self.tmp.name)
        self.addAsyncCleanup(self.hass.async_stop, force=True)

    async def test_default_list_is_exposed(self):
        db = Database(self.hass)
        await db.load()
        self.assertEqual(db.view()["shopping_entity"], DEFAULT_SHOPPING_ENTITY)

    async def test_other_list_is_used_and_ledger_restarts(self):
        first = Database(self.hass)
        await first.load()
        data = first.get_data()
        data["replenishment_ledger"] = {"Melk": {"mode": "manual"}}
        await first.store.async_save(data)

        second = Database(self.hass, "todo.andere_lijst")
        await second.load()
        self.assertEqual(second.view()["shopping_entity"], "todo.andere_lijst")
        self.assertEqual(second.data["replenishment_ledger"], {})
        self.assertEqual((await second.store.async_load())["replenishment_list"], "todo.andere_lijst")

        await second.sync_replenishment()
        self.assertEqual(second.replenishment_error, "Boodschappenlijst niet beschikbaar")

    async def test_existing_install_on_default_list_keeps_ledger(self):
        first = Database(self.hass)
        await first.load()
        data = first.get_data()
        data["replenishment_ledger"] = {"Melk": {"mode": "manual"}}
        await first.store.async_save(data)
        again = Database(self.hass)
        await again.load()
        self.assertEqual(again.data["replenishment_ledger"], {"Melk": {"mode": "manual"}})
