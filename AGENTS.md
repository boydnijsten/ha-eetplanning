# Agent instructions for ha-eetplanning

Home Assistant custom integration (HACS) for meal planning, recipes, stock, product library, freezer and shopping. The owner is Dutch; all user-facing text (UI, error messages, release notes) is Dutch. Code, comments, commit messages and README are English.

Open work is tracked in `docs/WERKPLANNING.md`. Pick the first open task unless told otherwise, and tick it off there in the same commit that completes it.

## Layout

- `custom_components/eetplanning/model.py`: pure, HA-free domain logic. `change(data, operation, payload, today)` is the single mutation entry point and returns a new dict; it never mutates its input. `migrate()` upgrades stored data on load; `snapshot()` builds the dashboard view.
- `storage.py`: `Database` wraps `model` with an `asyncio.Lock`, HA `Store`, and the automatic minimum-stock sync to the to-do list.
- `__init__.py`: registers every operation in `OPS` (plus `CATEGORY_OPS`) as an HA action taking a `payload` dict, and serves the card JS at `/eetplanning/eetplanning-card.js`.
- `services.yaml`: action descriptions. Every new operation needs an entry here and in `OPS`.
- `sensor.py`: `sensor.eetplanning_vandaag` (full view in attributes) and the freezer warning sensor.
- `supermarkets/`: optional providers. `PROVIDERS` in `__init__.py`; each provider module implements `product_key(url)` and `parse(page, url)`. The common layer handles fetching, previews, duplicate checks and saving.
- `eetplanning-card.js`: all Lovelace cards (daily, recipes, shopping) in one file, no build step. `EETPLANNING_CARD_VERSION` on line 1.

## Rules

- Keep domain logic in `model.py` and test it there; HA glue stays thin.
- Never guess: unknown quantities stay `null`, ambiguous products or prices are not matched automatically, purchases never change stock automatically. Existing data is never silently merged, renamed or overwritten; destructive actions require explicit confirmation.
- Data changes need a migration in `migrate()` that preserves existing data, plus a test.
- Validation errors are raised as `ValueError` with a Dutch message; `__init__.py` turns them into `HomeAssistantError`.
- No new network access, cloud calls or background scans without the owner asking for it.

## Checks

Python 3.12 (CI); local Python must be 3.11 or newer because of `asyncio.timeout`.

```sh
python -m unittest discover -s tests
node --check custom_components/eetplanning/eetplanning-card.js
```

`tests/ha/` needs Home Assistant Core installed and is not run in CI yet: `python -m unittest discover -s tests/ha`.

## Releases

Commit freely to `main`; ordinary commits do not publish. Only release when the owner explicitly approves. A release is one commit whose message starts with `Release v<version>` and that:

1. sets the same version in `manifest.json` and `EETPLANNING_CARD_VERSION`;
2. adds `release-notes/<version>.md`: a short Dutch summary of everything since the previous release, with a **Bijwerken** section;
3. updates the README where behaviour changed.

`X.Y.Z-beta.N` becomes a GitHub pre-release, `X.Y.Z` a stable release. The workflow only releases when the release commit is the newest commit on `main` at push time, so push it last.
