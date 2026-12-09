# Eetplanning for Home Assistant

Early development version 0.1.0. Local recipes, ratings, date-based meal planning and freezer batches with a compact Lovelace card. No cloud API or personal data in this repository.

## Installation (development preview)

1. Back up Home Assistant. In HACS add this repository as a custom repository, category **Integration**; download the default branch. Alternatively copy the `custom_components/eetplanning` folder into your HA configuration.
2. Restart HA at a convenient time. Settings > Devices & services > Add integration > Eetplanning.
3. In Settings > Dashboards > Resources (advanced mode), add `/eetplanning/eetplanning-card.js?v=0.1.0` as JavaScript module.
4. Add a manual card to an existing dashboard:

```yaml
type: custom:eetplanning-card
entity: sensor.eetplanning_vandaag
```

If HA assigns a different entity ID, use the actual ID. The card switches to meal registration at 18:30 HA local time; it can also be opened manually earlier. Existing ratings are not requested again. Registering a meal twice is rejected. The freezer tab removes one portion per tap.

## Actions

Call `eetplanning.get_data` with response enabled to read the full database. Other actions accept a `payload` object; examples use fictitious data.

```yaml
action: eetplanning.upsert_recipe
data:
  payload:
    recipe_id: demo
    name: Example recipe
    category: other
    ingredients:
      - 200 g rice
    rating: 4
```

`set_plan`: payload.entries is a list of date (YYYY-MM-DD) and recipe_id, or date and label for a meal elsewhere. Only specified dates are updated. Completed dates cannot be changed.

`finish_meal`: payload.date, recipe_id (null for external meal), optional rating, portions (default zero). Requires a matching plan entry.
`add_freezer`: payload.recipe_id, portions, optional frozen_on, batch_id.
`consume_freezer`: payload.batch_id, portions (default one).
`set_preferences`: payload.preferences, a mapping merged at top level.

Quality dates are three calendar months after freezing, not automatic safety expiry dates. The warning sensor counts portions with quality dates within 14 days or already passed. The database is stored locally in HA storage. Back it up with HA; do not commit it to GitHub. Restrict access to trusted HA users and MCP clients.

## Status

This is a development preview, not a validated stable release. Shopping list synchronization, grouped ingredient UI, push notifications, correction flows and additional end-to-end tests remain to be implemented.

Run the standalone model tests with `python -m unittest discover -s tests`. Live HA and Wall Display testing is required.
