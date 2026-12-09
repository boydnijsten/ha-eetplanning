# Eetplanning for Home Assistant

Early development version 0.1.16. Local recipes, ratings, date-based meal planning and freezer batches with a compact Lovelace card. No cloud API or personal data in this repository.

## Installation (development preview)

1. Back up Home Assistant. In HACS add this repository as a custom repository, category **Integration**; download the default branch. Alternatively copy the `custom_components/eetplanning` folder into your HA configuration.
2. Restart HA at a convenient time. Settings > Devices & services > Add integration > Eetplanning.
3. In Settings > Dashboards > Resources (advanced mode), add `/eetplanning/eetplanning-card.js` as JavaScript module.
4. Add a manual card to an existing dashboard:

```yaml
type: custom:eetplanning-card
entity: sensor.eetplanning_vandaag
shopping_entity: todo.eetplanning_boodschappen
```

If HA assigns a different entity ID, use the actual ID. The card highlights the registration button from 18:30 HA local time, but the form opens only on request and can always be cancelled. Meals without a linked recipe (eating elsewhere or provisional labels) have no registration button. Optional recipe links open in a new browser context. Existing ratings are not requested again. Registering a meal twice is rejected. The small freezer link under Today opens the freezer view. The Shopping tab uses a configured HA to-do list; create it first if needed. Item descriptions group the list by day and recipe. Favorites are the standard_pantry and optional shopping_favorites preferences. Stock is counted in whole units (e.g. packs, jars, pieces). Unknown quantities remain unknown. Set a unit and a minimum per product; stock at or below minimum can be added to the shopping list. The Today view shows explicitly linked recipe stock_items and matching pantry preparation items, with one-tap use of one unit or marking the product empty. A product can only be recorded once per meal; additional corrections use the stock manager. Checking off a purchased item does not automatically change stock. No automatic meal-plan shopping synchronization yet.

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
    recipe_url: https://example.com/recipe
```

`set_plan`: payload.entries is a list of date (YYYY-MM-DD) and recipe_id, or date and label for a meal elsewhere. Optional thaw_items and pantry_items are lists of preparation tasks on recipe days. Only specified dates are updated. Tasks appear on Today and are shared between devices; they can be checked or unchecked. No automatic stock deduction or mobile notification. Completed dates cannot be changed.

`finish_meal`: payload.date, recipe_id (required; meals without a linked recipe are not registered), optional rating, portions (default zero). Requires a matching plan entry.
`add_freezer`: payload.recipe_id, portions, optional frozen_on, batch_id.
`consume_freezer`: payload.batch_id, portions (default one).
`set_preferences`: payload.preferences, a mapping merged at top level.

`set_prep_task`: payload.date, recipe_id, kind (thaw_items or pantry_items), item, done (boolean).
`set_stock`: payload.name, quantity (whole number or null), optional unit and minimum.
`adjust_stock`: payload.name, delta (signed whole number).
`record_stock_use`: payload.date, recipe_id, name, mode (use or empty), optional amount (default 1). Idempotence is enforced by rejecting repeated meal/product recordings. Recipe upserts accept stock_items (exact product names). Legacy status values migrate to unknown except out (zero).

Quality dates are three calendar months after freezing, not automatic safety expiry dates. The warning sensor counts portions with quality dates within 14 days or already passed. The database is stored locally in HA storage. Back it up with HA; do not commit it to GitHub. Restrict access to trusted HA users and MCP clients.

## Status

This is a development preview, not a validated stable release. Shopping list synchronization, push notifications, post-save correction flows and additional end-to-end tests remain to be implemented.

Run the standalone model tests with `python -m unittest discover -s tests`. Live HA and Wall Display testing is required.

### Quick stock access

Today includes a direct link to take items from stock independently of a meal. Products are grouped by editable category and searchable. Use the separate meal-specific action if taking stock for today's linked recipe to avoid double recording. Stock categories are suggested for known product types and otherwise default to Overig. The same groups are used in stock management and shopping favorites. The set_stock action also accepts a category string.

### Rating scale

The card labels all five rating choices and displays the saved label in Today and Week: 1 Niet meer maken; 2 Viel tegen; 3 Prima voor de afwisseling; 4 Zeker vaker eten; 5 Absolute favoriet. Selecting the chosen option again clears the optional rating before saving. Existing numeric ratings need no migration.

### Popup layout

The Today stock shortcut and the Shopping stock manager open the same native modal. It supports all stock or today's linked products, with counts, adjustments, corrections and replenishment shortcuts. Adding shopping items opens a separate modal with the same category and product grid layout. Square category buttons are horizontally scrollable, with icons, text and category accent colors; product tiles reuse their category color. No Browser Mod dependency. Popup layout must be verified on Wall Display XL.

### Stock popup modes

Pakken is the compact default: tap a product tile to subtract one unit, with zero and unknown counts disabled. Beheren shows plus/minus, direct count correction, product creation and shopping shortcuts. Dit gerecht keeps the meal-specific once-per-product registration and the explicit empty action. All modes use the same local inventory. The Shopping stock manager opens directly in Beheren. Category buttons are 64 px square and compact grids use a 100 px minimum tile width.

### Fixed popup dimensions

Inventory and shopping popups use a fixed height of up to 640 px, constrained to the available viewport with 12 px margins. The header, category controls, search and footer remain stationary while the product area scrolls. Scroll position is retained when quantities or list states update and reset when switching category or mode. Compact product tiles have fixed heights so changes in quantity or shopping status do not shift their neighbors. Very short viewports use a scrollable body to keep all controls accessible.

### Stable dashboard resource URL

From v0.1.9 onward, use `/eetplanning/eetplanning-card.js` without a version suffix. The integration serves only the public card JavaScript with `Cache-Control: no-store, max-age=0` and loads the installed file at HA startup. Existing versioned URLs still work, but remove their suffix once to use the permanent URL. After future HACS downloads, restart HA and reload the dashboard. Already-open pages still run their existing module until reloaded; if a WebView or proxy retains an older copy, clear its frontend cache once. No household data is served by this public asset endpoint.

### Stable popup rendering and freezer

Dialogs are explicitly fixed and centered in the viewport. Existing popup controls are updated in place on data changes, scroll positions are retained, and stock management tiles have fixed heights. The freezer shortcut and expiry warning open a freezer modal; tap a batch to take one portion. Empty batches remain in their original slot until closing the modal to avoid accidental taps on shifted items. Verify behavior on the target display.

### Undo inventory actions

Stock and freezer dialogs have a fixed Undo button. It reverses the most recent successfully recorded tap (including meal-specific stock use and empty marking), and repeated undo goes backwards through the current card's action stack. The original freezer batch and dates are restored even after its last portion was removed. Undo records are stored server-side with a bounded journal; the card's local undo stack lasts until the dashboard is reloaded. If another action changed the affected record, undo is rejected rather than overwriting that change. Manual absolute count edits and shopping actions are not part of this undo stack.

### Stock units and comparable prices

Stock is tracked in base units, including decimal quantities (up to three decimals). `step` defines one tap; `package_size` defines base units per purchase pack, `package_unit` its label. `package_price` is optional EUR per pack. `comparison_size` is comparable content per base unit and `comparison_unit` its unit (e.g. liter). `comparison_group` groups comparable variants, e.g. Cola. Unit price in the stock sensor is package_price / (package_size * comparison_size). Example: 6 bottles at 1.5 L each and EUR 9 cost EUR 1/L. Alternative sizes can be separate products with the same comparison group, or compared by the assistant against the reference. No automatic offer search implemented. Unknown counts must be entered via the gear button; +/- never opens the editor. Existing counts are not converted automatically when changing units. Dialog dimensions are locked in pixels per opening. The URL remains unchanged.

### Compact grid layout

All categories share a single continuous product grid; colors identify categories without separate rows. The three management controls use an explicitly scoped three-column grid, with fixed name and count areas. Popup chrome is compact and the fixed height is up to 720 px, allowing more room for products. Verify on the installed browser and wall display.

### Stock management list

Beheren uses compact fixed-height rows with a category accent, product and unit details, current quantity, minus/plus/settings controls, and optional pack and shopping actions. Pakken, Dit gerecht and shopping shortcuts retain their tile grids. Category filters, search and undo remain available.

### Compact stock toolbar

The full-width stock mode selector is replaced by a fixed gear/basket toggle alongside the horizontally scrollable categories. The selected category and search are retained when switching modes. Meal-specific registration remains available through the Today shortcut, not the general stock toolbar. The popup header shows the loaded frontend version to help identify stale browser caches. Update by downloading the integration and restarting Home Assistant, then reload the browser; the resource URL remains unchanged.

### Product editor

The editor separates stock, purchasing and price comparison. Stock and package units are selected from standard choices; older custom units remain selectable. Choosing a new stock unit resets comparison defaults (kg, g, liter and ml map to kg/liter with the corresponding factor); existing quantities are never converted automatically. Counted items may be compared by piece, kg or liter. A live price preview and fixed Save/Cancel footer make setup easier. The stored service schema is unchanged; existing data is preserved.
