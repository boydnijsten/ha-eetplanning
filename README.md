# Eetplanning for Home Assistant

Eetplanning is a local Home Assistant custom integration for meal planning, recipes, household inventory, shopping lists and freezer inventory. It includes a Lovelace card and Home Assistant actions for managing data from dashboards, automations and external clients such as ChatGPT through the Home Assistant MCP integration.

**Status:** development preview. Back up your Home Assistant installation before installing or updating.

## Features

- Recipe database with ingredients, categories, notes, optional recipe links and ratings.
- Date-based meal planning, including meals without a recipe, such as eating elsewhere.
- Meal registration, preparation tasks, and recording portions frozen after cooking.
- Household stock management with categories, search, decimal quantities, configurable withdrawal steps, purchase pack sizes and minimum stock levels.
- Product library with specific product variants, receipt aliases, reference prices and optional links to shared stock articles.
- Optional target stock and a fixed-minimum policy flag; comparable prices per kilogram, liter or item.
- Meal-specific inventory usage, including marking products as empty.
- Freezer inventory with portions, original freezing dates and quality-date reminders.
- Undo for inventory adjustments, meal-specific stock usage and freezer withdrawals.
- Shopping list management through a configurable Home Assistant to-do entity, including favorite products and replenishment suggestions.
- Optional product lookup, import and fill-only updates from public Jumbo product links.
- Local storage and shared data across Home Assistant clients.

## Installation

1. In HACS, add this repository as a custom repository with category **Integration** and download it. Alternatively, copy `custom_components/eetplanning` to your Home Assistant configuration directory.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and select **Eetplanning**.
4. Create a Home Assistant to-do list for shopping, for example a local to-do list named *Eetplanning boodschappen*. If you use another list, select it afterwards under **Configure** on the integration.
5. Under **Settings → Dashboards → Resources** (advanced mode), add the following resource as a JavaScript module:

   `/eetplanning/eetplanning-card.js`

6. Add the custom card to a dashboard:

```yaml
type: custom:eetplanning-card
entity: sensor.eetplanning_vandaag
```

Use your actual sensor entity ID. Leave `shopping_entity` empty to follow the central list, or set it to override that choice on this card. No additional frontend integration is required.

### Updating

Download the updated integration through HACS, restart Home Assistant and reload the dashboard. The resource URL stays the same. If a browser or embedded display retains old code, reload without cache. Check the version at the top of a card dialog on each device. If a wall display still shows an older version after reloading, restart the display and check again.

**Upgrade from v0.5.0-beta.5 and earlier.** Reload every dashboard and wall display after restarting Home Assistant. The sensor now carries a compact summary. Older cached cards may show incomplete data. Check any external templates that read the former `stock`, `products`, `recipe_catalog`, `week` or other detailed attributes. Use the response from `eetplanning.get_view` in a script, automation or trigger-based template where you previously read those attributes. No change to stored data is required.

## Using Eetplanning

### Recipes and meal planning

An independent Lovelace card (`type: custom:eetplanning-recipes-card`) uses the same JavaScript resource and meal sensor as the daily card. Browse recipes by search, category or rating, open details and schedule a recipe on a chosen date. Replacing an existing meal requires confirmation; completed and started meals are protected. Scheduling does not automatically add shopping items or deduct stock. The separate recipe card does not run the cellar-door shortcut.

```yaml
type: custom:eetplanning-recipes-card
entity: sensor.eetplanning_vandaag
```


Recipes may specify a base serving count and structured ingredient amounts (name, quantity, unit and optional non-scaling flag). The recipe editor can update these quantities and preparation steps. The serving selector scales ingredient quantities for display only. Scheduling stores `servings` (people eating) and `planned_freezer_portions` (additional portions to cook); the sum scales the ingredient requirements. The meal registration defaults to the planned freezer portions, which remain editable. An ingredient may explicitly link to an existing `stock_name`; matching units or g/kg and ml/l conversions produce scaled stock proposals and current-stock shortage warnings. Explicit day-level stock amounts override these suggestions. Unlinked or incompatible units require manual review; legacy stock proposals remain unchanged. No shopping items or stock deductions are created automatically when scheduling. Legacy text ingredients remain readable and are not automatically parsed. Structured ingredients regenerate the compatibility text list.

Recipe details can be opened from today, the weekly overview or the searchable recipe catalog. They include ingredients, ordered preparation instructions, notes, current rating, optional recipe link, number of registrations, latest registered date, freezer portions and the latest 30 registered meals. History is based on actual meal registrations, not planned dates. Instructions can be maintained using `upsert_recipe`; existing recipes without instructions remain unchanged.

Planned meals can be moved to today by swapping two dates, with user confirmation. An empty day can be moved as well; preparation tasks, stock proposals and shopping references follow the meal. Completed meals and meals with recorded preparation or stock withdrawals cannot be swapped.

A meal may have explicit `shopping_items` referencing exact names on the shared to-do list. The dashboard signals open linked shopping items and known shortages of explicitly linked stock articles. Unknown counts and unlinked ingredients are not treated as shortages. Checking off shopping items does not change stock automatically; future shortages are based on current stock, not predicted consumption.

Recipes are identified by a unique recipe ID and can be assigned to dates. Alternatively, a date can have a plain text label instead of a recipe. Preparation tasks can specify items to thaw or collect from stock.

Meal registration optionally records a rating and the number of portions frozen. A meal can only be registered once. Meals without a linked recipe do not require registration.

Ratings use a scale from 1 to 5: **Niet meer maken**, **Viel tegen**, **Prima voor de afwisseling**, **Zeker vaker eten**, **Absolute favoriet**.

### Household inventory

Stock is tracked in a configurable base unit, such as pieces, bottles, bags, kilograms or liters. Quantities can have up to three decimal places. Unknown quantities are represented by `null`, not zero.

Each stock article can define a withdrawal step, optional portion size, reference purchase pack, minimum stock and optional target quantity. A fixed minimum is a policy flag for external assistants, not a restriction on manual edits. The primary display can use stock units, complete portions, package equivalents or comparable weight/volume; all are derived from one stored quantity. Products can be withdrawn independently of a meal or linked to today's recipe. Meal-specific usage can be recorded once per product per meal, either as a deduction or as empty stock. Meal completion allows users to edit proposed deductions, remove articles and add substitutes from stock. Confirmed deductions, rating and frozen portions are saved atomically. Previously meal-specific deductions are not repeated. Optional recipe or day `stock_amounts` propose amounts; the stock step is the fallback. A thaw task can explicitly link an article and amount via `thaw_stock`; checking deducts it and unchecking restores it only if the stock still matches. Unlinked preparation tasks remain checklists. Generic stock withdrawals are not automatically associated with a meal.

At or below the minimum stock level, products can be added to the shopping list. Purchasing a product or checking it off the shopping list does not automatically replenish inventory.

Supported inventory adjustments and freezer withdrawals can be undone. Undo restores the previous record only if its current state still matches the recorded result. Manual absolute count edits and shopping actions are not included in the undo mechanism. The dashboard's undo history is retained until the card is reloaded; the backend maintains a bounded journal.

### Storage locations

Storage locations are a central list with stable IDs (`loc-…`), managed under **Algemene instellingen → Locaties** or with `upsert_storage_location`, `delete_storage_location` and `set_storage_location_order`. New installations start with Kelder, Keuken, Koelkast and Vriezer. Stock articles have an optional `storage_location` (name) and `storage_location_id`; renaming a location updates the name on its articles. A location in use can only be deleted with a replacement location or by explicitly clearing it. `get_view` returns `storage_locations` (ordered names) and `storage_location_records` (`id`, `name`, `icon`). Existing articles without a location remain unassigned. Location and category can be filtered independently. Management includes empty and unknown stock, supports direct quantity changes and location filters. There is no separate counting mode.

An optional client-side cellar-door shortcut opens the stock popup filtered to Kelder after an observed open-to-closed door transition lasting at least three seconds. Configure the card with `cellar_door_entity` and either `cellar_user_id` (preferred) or `cellar_user_name` (exact Home Assistant display name); alternatively set the preferences object `cellar_popup: {entity_id, user_id}` or `{entity_id, user_name}` via MCP. Both a door entity and matching authenticated user are required. No trigger on initial page load, hidden page, other popup, active meal edit or busy card. The automatically opened popup closes after 60 seconds of inactivity by default. From v0.3.7, the visual Lovelace card editor also supports enabling/disabling the shortcut, selecting a binary sensor, entering the exact target user's display name or selecting the currently logged-in user's ID, and configuring the minimum open time (0–300 seconds) and inactivity timeout (0–3600 seconds, 0 disables auto-close). Optional YAML keys are `cellar_enabled`, `cellar_min_open_seconds`, and `cellar_timeout_seconds`; preferences support `enabled`, `min_open_seconds`, and `timeout_seconds`. Explicit card values override global preferences; legacy configurations without an enable flag keep their previous behavior. It only works while the dashboard card is mounted; it does not navigate or wake the display. Manual navigation remains available and does not automatically change inventory.

### Product library

Library products and stock articles can be deleted independently after confirmation in management. Deleting a library product does not change stock counts. Deleting a stock article unlinks its products, removes its stock references and invalidates related inventory undo operations; recipe ingredients, shopping to-do items and completed meals are retained. Stock already withdrawn for an unfinished meal must be resolved first.

The product library stores specific items independently of stock. Multiple products can link to one stock article using its exact name; products with no link can be used as shopping references without managing inventory. Linking or creating a stock article does not increment its quantity. A newly created article starts with unknown quantity. Set an explicit stock quantity per purchase pack where needed to translate purchased products to stock units; the integration does not process purchases automatically.

Each product has a stable `product_id`, `name`, nullable `stock_name`, optional `stock_quantity_per_package`, category, brand, product text, reference URL, EAN, product unit, package size and price, comparison unit and size, comparison group, and `receipt_aliases` (list of strings). Receipt aliases are reference data only. Optional `receipt_size_text` and `receipt_reference_price` preserve receipt reference information separately from normal prices. External clients interpret ambiguous receipts and recommend products; the user decides.

On first upgrade, legacy stock metadata is copied into specific product records, exact-name receipt references are linked and other receipt references become unlinked products. Exclusions and unresolved entries are retained in preferences. Existing stock keys and quantities are not merged or renamed during migration. The user can explicitly rename an article without merging it with another; linked products, recipe references and preparation tasks follow the new name. Existing shopping-list entries and original receipt references remain unchanged. Legacy stock metadata remains available for compatibility; product library records are the source for specific product information. The stock article retains reference pack and display settings for inventory use.

### Optional supermarket providers (v0.5.0 beta)

Under **Algemene instellingen → Supermarkten**, enable Jumbo. This is optional and off by default. You can associate a store profile with an enabled supermarket under **Winkelprofielen**. This records the chain for that profile. A link determines the provider, and prices shown are online reference values only. Disabling a provider retains existing products and profile associations.

Open **Boodschappen → Voorraad beheren → Productbibliotheek**. Choose **Via productlink** for a new product or the cloud download icon beside an existing record to fill missing details. Paste a public HTTPS product link if needed and choose **Gegevens ophalen**. Review the variant, EAN and package. Choose a category for a new item if desired. To save a known web price as an empty reference price, tick the price box. Choose **Importeren** or **Aanvullen** to save. Going back discards the proposal.

- Reads product JSON-LD from public Jumbo pages. The link must contain a supported product code. Tracking parameters and fragments are removed. The lookup stops if a redirect changes the SKU or domain, or if the product data is invalid. No credentials, account access, background scans, orders or receipt sync.
- Home Assistant installs the `h2` dependency for HTTP/2 support. Lookups use Home Assistant’s HTTPX client with HTTP/2 negotiation. After a timeout or certain connection failures, the integration retries once over IPv4 with HTTP/1.1. Each attempt allows up to 10 seconds, including redirects. HTTP refusals, DNS errors and certificate errors stop immediately. Failed lookups do not write product data. Network errors distinguish waiting for a response from reading the page.
- Only a single unambiguous EUR price is proposed. Unclear packs and multipacks require manual entry. Package measurements are proposed together only if existing units and conversion fields are all empty. Existing prices, aliases, category, stock links and quantities are preserved. No stock or shopping action is triggered by the import.
- Conflicting identifiers or a possible duplicate (SKU, EAN or exact name ignoring case) require manual review. A preview is temporary, valid for up to ten minutes, with a maximum of 100 outstanding previews. Re-read the product if the record changes. The integration checks the preview again when saving.
- A lookup sends the product path to the supermarket. The browser may load the product photo from Jumbo. Product pages, formats and availability can change. If lookup fails, manual editing remains available.

### Purchase packs and price comparison

Stock quantity, purchase pack size and comparable content are independent:

| Field | Description | Example |
| --- | --- | --- |
| `quantity` | Quantity in stock units, or null | 8 |
| `unit` | Stock unit | fles |
| `step` | Quantity used per withdrawal | 1 |
| `minimum` | Replenishment threshold in stock units | 2 |
| `target_quantity` | Optional desired stock in the same unit | 6 |
| `minimum_locked` | Fixed-minimum policy flag; manual edits remain allowed | false |
| `category` | Product category | Dranken |
| `package_size` | Stock units in one purchase pack | 6 |
| `package_unit` | Purchase pack label | sixpack |
| `package_price` | Optional normal price per purchase pack, EUR | 9.00 |
| `comparison_size` | Comparable content per stock unit | 1.5 |
| `comparison_unit` | Unit used for price comparison | liter |
| `comparison_group` | Identifier for comparable product variants | Cola |
| `portion_size` | Optional quantity per serving, in stock units | null |
| `display_mode` | Primary display: stock, packages, portions or comparison | stock |
| `brand` | Optional product brand | Example brand |
| `product_text` | Optional full product description or matching preferences | Cola original, 1.5 L |
| `product_url` | Optional HTTP(S) product reference URL | null |
| `ean` | Optional EAN/GTIN as a string, preserving leading zeros | null |

The stock records in `get_view` include `unit_price`, calculated as follows.

`package_price / (package_size × comparison_size)`

For the example above, a sixpack contains 9 liters, so its reference price is €1 per liter. A withdrawal reduces the stock by one bottle; adding one purchase pack increases it by six bottles.

For potatoes measured in kilograms, a step of 0.5 and a package size of 1 allow half-kilogram withdrawals from one-kilogram purchase packs. Set the comparison unit to kg and comparison size to 1.

For a product stored in grams, such as a 600 g bag of pommes duchesse, set `package_size: 600`, `portion_size: 150`, `step: 150`, `comparison_unit: kg` and `comparison_size: 0.001`. A stock of 1,050 g corresponds to seven full portions and 1.75 reference bags. Package equivalents do not track individual opened or differently sized packages. `get_view` returns `package_equivalent`, `comparison_quantity`, `portions_available`, `portions_per_package` and `price_per_portion` as calculated values.

When changing a stock unit, existing quantities are not automatically converted. Check the quantity, minimum, target, step, portion and reference package size. Explicit product-to-stock conversion factors are cleared and must be reconfirmed.

The frontend provides standard unit choices. API clients should supply consistent units and conversion factors explicitly. Comparable products can share a comparison group; external clients can use reference prices to evaluate different package sizes. Optional product descriptions, brand, reference URLs and EAN/GTIN identifiers help external clients identify products and compare offers. Product links are references. Only an explicit lookup using an enabled supermarket provider retrieves a product page. Automated offer discovery is not part of this integration.

### Freezer inventory

Frozen meals are tracked by batch, recipe, portion count and original freezing date. Optional batch notes describe deviations from the recipe (for example missing accompaniments); notes are displayed on freezer tiles, can be entered at meal completion, and can be edited independently via `set_freezer_note`. They do not change the recipe or meal history. A quality date is calculated three calendar months after freezing. The warning sensor counts portions whose quality date is within 14 days or has passed. These dates are quality guidance, not a determination that food is unsafe.

Portions can be withdrawn individually. Undo can restore the original batch and dates, including when its last portion was withdrawn.

### Shopping

The card reads and modifies the configured Home Assistant to-do list.

Automatic stock replenishment uses one central to-do list, `todo.eetplanning_boodschappen` by default. Change it under **Settings → Devices & services → Eetplanning → Configure**. The sensor exposes the chosen list as `shopping_entity`; cards without their own `shopping_entity` use it. After switching lists, the integration starts managing the new list from scratch: items it created on the previous list stay there and are no longer updated or removed. Known stock below its minimum produces one generic article item, with the shortage rounded up to whole purchase packages. The desired/target quantity is advisory only. Existing open items matching the article name or its explicitly linked product names/receipt aliases (including a product suffix separated by ` – `) take precedence. An unchanged integration-owned item is updated as stock changes and removed once the minimum is met. A manually edited, completed or removed item is left alone for the remainder of that shortage episode; reaching the minimum resets suppression. Unknown counts do not trigger purchases or clear existing requests. Ownership and pending actions are stored persistently; reconciliation runs after stock-related mutations, at startup and once per minute. A to-do service failure does not roll back saved stock; the integration retries and shows an error. Native to-do services do not offer atomic compare-and-swap against concurrent external edits; reconciliation re-reads the list before each mutation. No automatic choice of brand, store or product variant. Favorites are derived from stock products and the `shopping_favorites` preference. The `standard_pantry` preference also defines stock products whose quantities have not yet been counted.

Shopping items can be grouped using their to-do descriptions. The integration does not automatically generate shopping lists from meal plans or synchronize purchased items to stock.

## Entities

Default entity IDs may differ depending on your installation.

| Entity | Purpose |
| --- | --- |
| `sensor.eetplanning_vandaag` | Today's meal. Attributes include `today`, `tomorrow`, a compact `rolling_week` without ingredient lists, `expiring`, `replenishment_error`, `automatic_shopping`, `cellar_popup`, `shopping_entity` and `revision`. |
| `sensor.eetplanning_vriezer_waarschuwing` | Number of freezer portions within or past the quality-date warning window; attributes include affected batches |

Sensors refresh on changes and at local midnight. The meal registration button uses the display clock. Treat `revision` as an opaque token that also changes on reload, at midnight and when shopping sync errors change. A dry run leaves it unchanged. The three cards and their editors share a single `get_view` request per revision on the same dashboard connection. While refreshing, they retain the last complete view. If loading fails, the cards warn and retry after ten seconds.

## Home Assistant actions

All actions are in the `eetplanning` domain. Except for `get_data`, `get_view`, `get_category_settings` and `get_supermarkets`, actions accept a `payload` object.

Every data-changing action in the table below accepts an optional `dry_run: true` inside its `payload`. Call it with `return_response: true`: the integration validates the payload and returns `{"dry_run": true, "changes": {...}}` without saving anything, signalling an update or touching the shopping list. `changes` lists, per section (such as `recipes`, `plan`, `stock`, `products`), the added, removed and changed keys. A normal call with `return_response: true` returns the same summary for the change it saved. Use a dry run to check a change from an assistant before applying it; it leaves no test data behind. The supermarket actions do not support `dry_run`; their preview step already saves nothing.

**Preference updates**

Use `describe_actions` with `{"action":"set_preferences"}` to discover the accepted keys and value types. Each supplied key replaces its entire value. If any key is unknown or its value has the wrong type, the whole update fails. Existing settings remain readable through `get_data`, including legacy keys. Send only the keys you want to change. Replaying all stored preferences may include unsupported legacy keys.

For custom assistant agreements, use the free-form `assistant_notes` object. Its compact UTF-8 JSON representation must fit in 20,480 bytes including braces. Read and merge existing notes before replacing that key. To preview a change, call `set_preferences` with response enabled and a payload such as `{"preferences":{"shopping_favorites":["Melk"]},"dry_run":true}`.

| Action | Payload and behavior |
| --- | --- |
| `get_view` | No payload. Returns the full dashboard view including `revision`, inventory, calculated prices, products, recipe catalog, planning, shopping metadata, freezer and settings for the cards. |
| `get_data` | No payload. Returns the stored database as an action response. |
| `get_category_settings` | No payload. Returns categories, home category order, store profiles, default profile and shopping links. |
| `describe_actions` | Optional `action` (action name). Without it, returns every action name with a short description; with it, returns that action's payload as a JSON Schema (draft 2020-12) plus a minimal example. Read-only, also works before the integration is configured. |
| `get_supermarkets` | No payload. Returns provider IDs, capabilities and enabled state. |
| `set_supermarket` | `supermarket` (e.g. `jumbo`), `enabled` (boolean). |
| `upsert_store_profile` | `profile_id` (omit, null or empty for a new profile), `name`, optional `duplicate_from`, `supermarket` (enabled ID, or null to unlink; omission preserves the link), `category_order`, `overrides` (replaces the complete map). |
| `lookup_product` | `product_url` for new items. For an existing item pass `product_id` and, if it lacks a URL, also `product_url`. Response includes `product`, `changes`, `matches`, the negotiated `http_version` and a `preview_id` only if applicable. |
| `import_product` | `preview_id` from a new-product lookup, optional `category_id`, `include_price` (default false). Returns `product_id` and `applied` fields. |
| `refresh_product` | `preview_id` and the same `product_id` from an existing-product lookup, optional `include_price` (default false). Returns `product_id` and `applied` fields. |
| `get_recipe` | `recipe_id`. Returns recipe details and recent registration history. |
| `upsert_recipe` | `recipe_id`, `name` for new recipes; optional `category`, `ingredients` (legacy list of strings), `base_servings` (1–100 or null), `preparation_minutes` (1–1440 or null), `stock_amounts` (article name → proposed quantity), `notes` (empty or null clears), `ingredient_amounts` (list of objects with name, quantity or null, unit or null, scale boolean, optional stock_name, optional product_id, optional alternative_product_ids), `instructions` (ordered list of strings), `rating` (1–5 or null), `recipe_url` (HTTP(S) or null), `stock_items` (exact product names), `notes`. Unspecified existing fields are retained. |
| `set_plan` | `entries`: up to 31 objects with `date` (YYYY-MM-DD) and `recipe_id` or `label`. Recipe entries may include `from_freezer`, `servings`, `planned_freezer_portions`, `thaw_items`, `pantry_items`, `stock_amounts`, `thaw_stock` and `shopping_items`. Only supplied dates are updated; completed dates cannot be changed. |
| `schedule_recipe` | `date`, `recipe_id`, `expected` (required: current plan identity, or null for an empty date), optional `from_freezer`, `stock_amounts`, `expected_stock_amounts`, `servings`, `planned_freezer_portions`, `expected_portions` (previous portion settings), `replace: true` to replace an existing meal. Prevents stale or unsafe changes. |
| `swap_plan` | `first_date`, `second_date`, optional `expected_first` and `expected_second` (plan identities or null). Swaps complete entries without modifying inventory; only unstarted, unfinished dates from today onward. |
| `finish_meal` | `recipe_id`, optional `date` (defaults to today), `rating`, `portions` (0–100; defaults to the planned `planned_freezer_portions`), `freezer_note`, `stock_usage` (confirmed deductions; today's meal only). Requires a matching meal; a date can only be completed once. |
| `set_prep_task` | `recipe_id`, `kind` (thaw_items or pantry_items), `item`, `done` (boolean), optional `date` (defaults to today; must be today). Today's unfinished meal only. |
| `set_stock` | `name`, optional `new_name` (rename without merging), and stock fields from the table above, plus `storage_location` (name of an existing location) or `storage_location_id`, and `category_id` (takes precedence over `category`). Only `brand`, `product_text`, `product_url`, `ean`, `package_price`, `portion_size` and `target_quantity` can be cleared with null. Omitted fields retain their existing values. Use product actions for specific product metadata. |
| `upsert_product` | `product_id`, `name` for new entries; optional product fields and `receipt_aliases`, `stock_name` (existing article or null), `stock_quantity_per_package`. No inventory changes. |
| `delete_product` | `product_id`, optional `expected_name`. Deletes a specific product, not inventory. |
| `delete_stock` | `name`, `confirm: true`, optional `expected_quantity`, `expected_unit`. Removes stock article, unlinks products and inventory references. |
| `add_product_to_stock` | `product_id`, `stock_name`, optional `unit`, optional `stock_quantity_per_package`. Links to an existing article or creates one with unknown quantity. |
| `adjust_stock` | `name`, and one of `delta` (signed stock quantity), `steps` (signed integer) or `packages` (signed integer) or `portions` (signed integer; requires portion size). Requires known stock and cannot result in negative quantities. Optional `undo_id`. |
| `record_stock_use` | `recipe_id`, `name`, `mode` (use or empty), optional `date` (defaults to today; must be today), `amount` (defaults to product step), `undo_id`. Today's unfinished meal only; repeated use of the same product is rejected. |
| `add_freezer` | `recipe_id`, `portions` (1–100), optional `frozen_on` and `batch_id`. |
| `set_freezer_note` | `batch_id`, optional `note` (up to 500 characters; null, empty or omitted clears it). Updates batch-specific text only. |
| `consume_freezer` | `batch_id`, optional `portions` (default 1), optional `undo_id`. |
| `undo_inventory` | `undo_id` from a successful adjust_stock, record_stock_use or consume_freezer action. An action can only be undone once. |
| `set_preferences` | Supply a `preferences` object with only the keys to replace. See the validation rules above. `meal_registration_from` (HH:MM, or null) is validated: from this time the daily card highlights the meal registration button; without a time it is always highlighted. The card re-renders at that time; it uses the display's clock. |
| `upsert_storage_location` | `location_id` (omit, null or empty for a new location), `name` (unique), `icon` (MDI slug). Renaming updates linked stock articles. |
| `delete_storage_location` | `location_id`, `replacement_location_id` when articles use it (another location ID, or null to clear). Stock quantities are not changed. |
| `set_storage_location_order` | `location_order`: every storage location ID exactly once. |
| `upsert_category` | `category_id` (omit, null or empty for a new category), `name` (unique), `icon` (MDI slug, optional `mdi:` prefix), `color` (#RRGGBB). |
| `delete_category` | `category_id`, `replacement_category_id` when the category is in use. At least one category remains. |
| `set_category_order` | `category_order`: every category ID exactly once (home order). |
| `delete_store_profile` | `profile_id`, `replacement_profile_id` when deleting the default profile while others exist. |
| `set_default_store_profile` | `profile_id`. |
| `set_shopping_category` | `name` (exact shopping summary), optional `category_id` (null or omitted clears). |
| `set_shopping_item_link` | `uid`, `summary` (required unless both links are null), optional `product_id` and `stock_name`. Both null clears the link. Does not change the to-do list. |
| `set_store_override` | `profile_id`, `target` (`product:<id>`, `stock:<name>` or `name:<text>`), optional `category_id` and `position` (lower first; 1000000 last). Both null removes the override; omitted fields keep their values. |

Stock quantities, minimums and conversion factors support up to three decimal places, with a maximum of 1,000,000 stock units. Steps and pack/content factors must be positive. Reference prices support two decimal places. Set a unique undo ID when an API client needs to reverse an action.

### Examples

Add a recipe:

```yaml
action: eetplanning.upsert_recipe
data:
  payload:
    recipe_id: example_pasta
    name: Example pasta
    category: pasta
    ingredients:
      - 200 g pasta
    stock_items:
      - Pasta
    rating: 4
```

Define a stock product (illustrative values):

```yaml
action: eetplanning.set_stock
data:
  payload:
    name: Cola 1.5 L
    category: Dranken
    quantity: 8
    unit: fles
    step: 1
    minimum: 2
    package_unit: sixpack
    package_size: 6
    package_price: 9.00
    comparison_group: Cola
    comparison_unit: liter
    comparison_size: 1.5
```

Add two purchase packs:

```yaml
action: eetplanning.adjust_stock
data:
  payload:
    name: Cola 1.5 L
    packages: 2
```

Read the stored data in an automation or script:

```yaml
action: eetplanning.get_data
response_variable: meal_data
```

The raw database response contains stored records. For the normalized dashboard view, including calculated unit prices, use the following action in a script or automation.

```yaml
- action: eetplanning.get_view
  response_variable: meal_view
```

Subsequent steps can use `{{ meal_view.stock }}` and `{{ meal_view.products }}`. MCP clients can call the same read-only action without a payload.

## Storage and external access

Data is stored locally using Home Assistant's storage mechanism. Include it in Home Assistant backups. The integration does not require a cloud API and does not send household data to GitHub.

External clients can use the Home Assistant actions to manage recipes, plans, inventory and preferences. For ChatGPT access, configure the Home Assistant MCP integration and grant the appropriate read and write permissions. External access and shopping-list actions remain subject to the permissions of the connected client. Only connect trusted clients.

## Development

Changes can be committed and tested on `main` without publishing a release. Bundle improvements until a release is explicitly approved. To publish, update the manifest and frontend version together, write a concise Dutch summary of the entire bundle in `release-notes/<version>.md`, and commit with a message starting with `Release v<version>` (or manually run the workflow on `main`). The workflow publishes only after all checks pass; existing release tags are never moved. Ordinary commits do not publish Marketplace updates.

Built-in providers live under `custom_components/eetplanning/supermarkets/`. Register the provider module ID, label and exact hosts in `PROVIDERS` (canonical host first). Implement `product_key(url)` to validate a product path and return a stable SKU, and `parse(page, url)` to return validated product fields. The common layer handles network requests, duplicate checks and confirmation. Provider modules load only on demand.

Use `X.Y.Z-beta.N` (N starts at 1) for a public GitHub pre-release. The workflow adds `--prerelease` automatically and keeps the previous stable release as the latest stable version. Use `X.Y.Z` for a stable release. To opt in on Home Assistant 2026.12, go to Settings → Devices & services → Marketplace → Eetplanning. Enable the disabled **Pre-release** entity and turn its switch on. Back up before installing. Restart Home Assistant and reload the dashboard after updating.

Run the standalone model, provider and dashboard tests. With Node.js available, the Python suite also tests the card cache with 300 recipes and 500 products.

```sh
python -m unittest discover -s tests
node --check custom_components/eetplanning/eetplanning-card.js
```

With Home Assistant Core installed (tested with 2026.12.2), run `python -m unittest discover -s tests/ha` separately. These tests use a temporary store, HA service registry and simulated HTTP responses.

This is a development preview. End-to-end testing in Home Assistant and on target displays is still required. Automated offer discovery, meal-plan shopping synchronization and push notifications are not implemented.


Prepared freezer meals can be selected in the recipe library and scheduled using `from_freezer: true` and `servings`. Scheduling reserves available batches in earliest-quality-date order, including their notes, without reducing physical stock. Replacing or moving an unstarted meal releases or moves the reservation. `take_planned_freezer` withdraws today's reserved portions once; finishing an untaken frozen meal withdraws them atomically. Frozen meal registration does not propose the original cooking ingredients and disallows refreezing; additional stock articles can be entered manually. Direct freezer consumption respects reservations. Recipe library and freezer management show available and reserved portions.

Additional stock articles can be included in the frozen meal plan via `stock_amounts`, including quantities and shortage checks. Only these day-specific articles are proposed for withdrawal. `expected_stock_amounts` guards against concurrent changes. They remain editable at registration; planning does not alter either the recipe or inventory.

The recipe library supports sorting by rating, name, last registration, available freezer portions and total preparation time; category filters, optional grouping and a minimum rating can be combined. Preparation time is an optional `preparation_minutes` value (1–1440 minutes); unknown values remain unknown and sort last. Last eaten and registration counts are derived from meal history.

The recipe list displays one selectable actual registered meal count over the preceding 1, 3 or 6 calendar months (default 3; preference stored locally in the browser) (inclusive of the cutoff date and today, clamped to the last day of shorter months). These are cumulative rolling windows, not calendar-month buckets; future meals and planned-but-unregistered meals are excluded. The all-time registration count remains available through the API and recipe detail.


From v0.3.7, the daily card editor supports multiple independent door shortcuts through `door_triggers`, an array of objects with `enabled`, `entity_id`, `location` (Kelder, Keuken, Koelkast or Vriezer), `user_id` or `user_name`, `min_open_seconds` and `timeout_seconds`. Each has its own observed door state and inactivity timer duration; the first matching configured rule wins if multiple doors close during one update, and an existing popup is never replaced. A freezer-location trigger opens the generic stock popup filtered to Vriezer, not the prepared-meal library. When `door_triggers` is explicitly configured (including an empty array), it overrides legacy cellar settings. Existing single-door configurations are imported as a Kelder rule when the editor first saves the trigger list. The separate recipe card does not run these shortcuts.


### Mobile shopping card

Use `type: custom:eetplanning-shopping-card` on a dedicated mobile dashboard view. It reads and updates the same HA todo entity by UID; completed items from the current session can be reopened. Set `shopping_entity`, `entity` (stock metadata), optional `active_entity`, `session_sensor` (session snapshot with `ignored_completed`), `start_script`, `stop_script`. Optional `category_map` maps exact item names (or the base before ` – `) to categories; `category_order` is the store-route order. Unmatched items are grouped under Onbekend. Optional `deposit_entity` (on means pending), `deposit_confirm_script` and `deposit_skip_script` connect to a separately configured deposit workflow. The card does not start or stop sessions based on location, or change stock. Point the Live Activity URL to the dashboard view. No old completed items are shown outside a session.

The mobile shopping card uses the same category icon and color mapping as the stock card. Its visual card editor lets you move categories up/down and reset the order; the saved `category_order` belongs to that dashboard card, and new stock categories are appended after the saved order. This does not yet change the Live Activity's ordering.

Structured recipe ingredients can independently link a preferred library `product_id` (or null) and `alternative_product_ids` (up to 30 existing IDs, ordered and deduplicated; preferred product excluded). Products need not have inventory links. Replacing `ingredient_amounts` replaces the complete list, so include existing links when editing it; omitted product fields default to null/empty. Product deletion clears only matching ingredient references, never the quantities or stock links; stock deletion does not remove product links. `get_recipe`, `get_data` and scaled ingredient requirements expose these fields. They are references only: no automatic purchases, stock consumption, cost calculation or offer selection is performed.

The mobile shopping card can display known product identity (name/brand/pack details) and a stored price per purchase package, or the last stored receipt reference price, to help identify the correct product in store. It uses exact library names/aliases, unambiguous linked stock references or matching explicit product suffixes. Conflicting alternatives and unknown prices are not guessed. Prices are reference values, not verified live prices or line totals; no stock or shopping item is modified.

Library products may store an optional `image_url` (direct HTTPS image URL, distinct from `product_url`). The mobile shopping card lazily loads the image for an unambiguous product reference; failed images disappear without blocking the checklist. Save a direct image URL using `upsert_product` or the optional supermarket lookup. External image hosts receive normal image requests without a referrer. Product image URLs can change.

On the shopping card, a product thumbnail with an unambiguous stored `product_url` opens that product page in a separate tab. The photo link is separate from the checklist button, so opening the product page does not mark the item completed. If conflicting library records provide different product URLs, no link is attached.

### Central categories and store profiles (v0.4.0)
The category settings services share stable category IDs; existing category names remain available for legacy clients. Legacy name-based stock/product updates may create a category; ID-based writes validate existing references. Home order is independent of store routes. The first migration retains legacy preferences, imports `home_category_order` and appends missing categories alphabetically. It imports `shopping_category_order` into a separate profile named after `shopping_route_notes.store` (fallback: `Winkel`). Product and stock categories are preserved without automatic store overrides. Category deletion requires replacement when referenced. Old undo entries for affected categories are invalidated to avoid restoring removed names. `get_category_settings` returns the complete settings; all mutations use `payload` and do not write to the HA todo list.

The cards support `sort_mode: dish|home|store` and `profile_id`. Omit the profile to use the central default. Existing nonempty card-local `category_order`/`category_map` remain in legacy mode until a profile is selected. Shopping item links are keyed by UID and exact summary; profile overrides are presentation only. `set_store_override` updates one target without replacing other overrides.

General settings (gear in the main card) provide category and store profile editing, separate orders, duplication, replacement and store product overrides. The shopping card displays a quantity in the product title when an explicit leading quantity can be read from its description (including automatic restocking). Weight and volume remain recipe quantities, not inferred packaging counts. Todo contents remain unchanged.
