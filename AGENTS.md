# Agent instructions for ha-eetplanning

Home Assistant custom integration (HACS) for meal planning, recipes, stock, product library, freezer and shopping. The owner is Dutch; all user-facing text (UI, error messages, release notes) is Dutch. Code, comments, commit messages and README are English.

**Read `docs/SPELREGELS.md` first.** These are the owner's working agreements and take precedence over anything below. Talk to the owner in Dutch, compactly, and always state clearly whether something is a proposal, a committed change, a published release or tested in the owner's Home Assistant.

Open work is tracked in `docs/WERKPLANNING.md`. Pick the first open task unless told otherwise, and tick it off there in the same commit that completes it. Small, clear changes may go straight to `main`; discuss larger architectural choices with the owner first.

## Layout

- `custom_components/eetplanning/model.py`: pure, HA-free domain logic. `change(data, operation, payload, today)` is the single mutation entry point and returns a new dict; it never mutates its input. `migrate()` upgrades stored data on load; `snapshot()` builds the dashboard view.
- `storage.py`: `Database` wraps `model` with an `asyncio.Lock`, HA `Store`, and the automatic minimum-stock sync to the to-do list.
- `__init__.py`: registers every operation in `OPS` (plus `CATEGORY_OPS`) as an HA action taking a `payload` dict, and serves the card JS at `/eetplanning/eetplanning-card.js`.
- `services.yaml`: action descriptions. Every new operation needs an entry here and in `OPS`.
- `sensor.py`: `sensor.eetplanning_vandaag` (summary and revision, full view via `get_view`) and the freezer warning sensor.
- `supermarkets/`: optional providers. `PROVIDERS` in `__init__.py`; each provider module implements `product_key(url)` and `parse(page, url)`. The common layer handles fetching, previews, duplicate checks and saving.
- `eetplanning-card.js`: all Lovelace cards (daily, recipes, shopping) in one file, no build step. `EETPLANNING_CARD_VERSION` on line 1.

## Rules

- Keep domain logic in `model.py` and test it there; HA glue stays thin.
- Never guess: unknown quantities stay `null`, ambiguous products or prices are not matched automatically, purchases never change stock automatically. Existing data is never silently merged, renamed or overwritten; destructive actions require explicit confirmation.
- Data changes need a migration in `migrate()` that preserves existing data, plus a test.
- Validation errors are raised as `ValueError`; `__init__.py` turns them into `HomeAssistantError`. Write new messages in Dutch (most existing ones in `model.py` are still English).
- No new network access, cloud calls or background scans without the owner asking for it.
- Every feature must also be usable through an HA action with a precise payload description in `services.yaml`: ChatGPT manages the data through MCP, the UI is never the only way.
- Personal choices (lists, locations, times, keywords) belong in central settings, not in code. Prefer central settings over per-card options unless a card deliberately differs.
- Decisions the owner reviews with ChatGPT (meal choice, minimum stock, category order) are not automated inside the integration.
- UI targets a Shelly Wall Display XL: compact, touch-friendly, few taps, no layout jumps, clear back buttons.
- Never leave test data in the owner's Home Assistant. Passing CI is not the same as tested in Home Assistant; say which one you did.

## Checks

Python 3.12 (CI); local Python must be 3.11 or newer because of `asyncio.timeout`.

```sh
python -m unittest discover -s tests
node --check custom_components/eetplanning/eetplanning-card.js
```

`tests/ha/` needs Home Assistant Core (Python 3.14 for HA 2026.12): `pip install -r requirements-test-ha.txt`, then `python -m unittest discover -s tests/ha`. CI runs it in the `ha` job.

When calling actions yourself, use `describe_actions` for payload schemas and `dry_run: true` (with `return_response`) to check a change without saving it.

## Releases

Commit freely to `main`; ordinary commits do not publish. Only release when the owner explicitly approves. A release is one commit whose message starts with `Release v<version>` and that:

1. sets the same version in `manifest.json` and `EETPLANNING_CARD_VERSION`;
2. adds `release-notes/<version>.md`: a short Dutch summary of everything since the previous release, with a **Bijwerken** section;
3. updates the README where behaviour changed.

`X.Y.Z-beta.N` becomes a GitHub pre-release, `X.Y.Z` a stable release. The workflow only releases when the release commit is the newest commit on `main` at push time, so push it last.
