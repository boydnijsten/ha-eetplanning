# Logboek

Kort verslag per werksessie: wat er gedaan is, wat getest is en wat openstaat. Nieuwste bovenaan.

Gebruikte termen: **gecommit** (staat op `main`), **CI** (geautomatiseerde tests in GitHub geslaagd), **getest in HA** (gecontroleerd in de echte Home Assistant van de eigenaar). Een release staat er alleen bij als die echt gepubliceerd is.

## 13 december 2026 – Codex, v0.5.1-beta.1

- De eigenaar gaf akkoord voor een voorrelease met taak 6 en 7. De wijzigingen voor eigen templates en de updateprocedure staan in `release-notes/0.5.1-beta.1.md`.
- De eigenaar bevestigde dat de deurtrigger op de Wall Display weer werkte na een herstart met kaartversie v0.5.0-beta.5. De precieze oorzaak is niet vastgesteld. De triggerlogica is niet gewijzigd.
- Na installatie van v0.5.1-beta.1 de kaartversie op elk scherm controleren en de nieuwe weergave en voorkeursvalidatie via MCP testen.

## 13 december 2026 – Codex, taak 7

- De sensor geeft een samenvatting en een revisie door. De kaarten en editors delen per HA-verbinding de volledige weergave uit `get_view`. De sensor ververst bij wijzigingen en om middernacht. Een herstart geeft een nieuwe revisie.
- Een lege kaartinstelling voor de boodschappenlijst volgt nu de centrale keuze. Een expliciete lijst blijft voorrang krijgen.
- Met 300 recepten en 500 producten was de compacte JSON van het testmodel 1.685 bytes, tegen 115.771 bytes voor de volledige weergave. Dit meet de gegevensomvang, niet de laadtijd van de Wall Display.
- Gecontroleerd in een tijdelijke HA-installatie en in Chromium met nagebootste HA-antwoorden op 360 en 960 pixels. Drie kaarten en twee editors delen één aanvraag per revisie. De vorige stand blijft zichtbaar tijdens het laden.
- Geen release. Op de installatie van de eigenaar draait bèta 5. De nieuwe sensor en kaarten moeten daar nog worden getest. Neem de wijziging van de sensorattributen en het herladen van het dashboard op in de volgende release notes.

## 13 december 2026 – Codex

**Taak 6 afgerond.** De geïnstalleerde bèta 5 gaf via MCP het schema van `set_preferences` en een wijzigingsoverzicht bij een proef met `dry_run`. Met `get_data` zijn de namen en typen van 19 gebruikte voorkeuren gecontroleerd. De nieuwe validatie ondersteunt ook de 13 die in het oorspronkelijke ontwerp ontbraken.

- `set_preferences` controleert de aangeleverde velden vóór het samenvoegen. Onbekende bestaande sleutels blijven bewaard. Nieuwe vrije notities passen in `assistant_notes`.
- Modeltests, schematests en een HA-test met tijdelijke opslag controleren onder meer de bytegrens, ongeldige combinaties, proefwijzigingen en opnieuw laden.
- Geen release of wijziging in de productiegegevens. De nieuwe validatie is nog niet op de installatie van de eigenaar getest.

## 12 december 2026 (release beta.5) – Claude (Claude Code)

- **v0.5.0-beta.5** op verzoek van de eigenaar. Bevat alleen de registratieknop die opvalt vanaf `meal_registration_from` (of altijd zonder tijd). Release notes in `release-notes/0.5.0-beta.5.md`.
- Nog niet getest in de echte Home Assistant.

## 12 december 2026 (registratieknop) – Claude (Claude Code)

- **Besluit eigenaar:** de knop "Maaltijd registreren" valt op vanaf `meal_registration_from`. Zonder ingevulde tijd valt hij altijd op. De instelling blijft centraal (advies Claude, spelregel 8); per kaart afwijken kan later.
- **Model:** zonder tijd geldt `registration_due` altijd. `meal_registration_from` is `null` tot er een tijd is ingesteld; de vaste standaardtijd 18:30 is vervallen.
- **Kaart:** vóór het tijdstip is de knop rustig (klasse `waiting`), daarna vol in de primaire kleur (klasse `due`). De kaart tekent zichzelf op het tijdstip opnieuw, maar onderbreekt geen open popup of bewerking. De klok van het scherm telt.
- **Getest:** modeltests en een HA-test (CI), plus de testpagina: zonder tijd opvallend, vóór het tijdstip rustig, ná het tijdstip opvallend, en de timer schakelt op het tijdstip om. Niet getest in de echte Home Assistant of op de Wall Display. Geen release.

## 12 december 2026 (release) – Claude (Claude Code)

- **v0.5.0-beta.4** op verzoek van de eigenaar. Bevat alles sinds beta.3: taak 1, 2, 4, 5, 6 (deel 1, 2 en 4) en 8. Release notes in `release-notes/0.5.0-beta.4.md`. Pre-release, dus alleen zichtbaar met Pre-release aan in HACS.
- Nog niet getest in de echte Home Assistant.

## 12 december 2026 (taak 5) – Claude (Claude Code)

**Taak 5: persoonlijke keuzes naar centrale instellingen** (klaar, gecommit op `main`)
- **Opslaglocaties** zijn een centrale lijst met vaste ID's (`loc-kelder` enz.). Nieuwe acties: `upsert_storage_location`, `delete_storage_location` (bij gebruik alleen met een vervanger of expliciet leegmaken) en `set_storage_location_order`. `set_stock` accepteert een locatienaam (hoofdletterongevoelig) of `storage_location_id`. De sensor geeft `storage_locations` (namen, zoals voorheen) en `storage_location_records`.
- **Migratie:** de vier bestaande locaties krijgen vaste ID's in de huidige volgorde. Een onbekende oude locatienaam wordt een eigen locatie en gaat nooit verloren. Artikelen zonder locatie blijven onaangeroerd.
- **Kaart:** gebruikt de centrale lijst in de voorraadfilter, de voorraadeditor en de deurtriggers. Deurtriggers blijven op naam werken. Nieuw: de tabbladen **Locaties** en **Algemeen** in Algemene instellingen.
- **Afrondtijd:** de vaste 18:30 is nu de voorkeur `meal_registration_from` (HH:MM), in te stellen in het tabblad Algemeen of via `set_preferences`. Ontdekt: sinds de commit van 11 december ("Simplify today card…") gebruikt de kaart dit tijdstip niet meer. Daarvoor kleurde de knop "Maaltijd registreren" vanaf 18:30 op. Open vraag aan de eigenaar.
- **Trefwoorden:** het raden van een categorie op trefwoord is verwijderd. Nieuwe artikelen zonder categorie krijgen "Overig". De migratie legt de categorie die oudere versies bij elke weergave raadden één keer vast, zodat bestaande artikelen niet verschuiven.
- **Getest:** modeltests (migratie, hernoemen, verwijderen, volgorde, tijdsinstelling), schematests en een HA-test via de actie-afhandeling. De kaart is gecontroleerd in een lokale testpagina met nagebootste Home Assistant: weergave, volgorde, toevoegen, verwijderen met vervanger, tijd opslaan, eigen locatie in filter en editor, geen consolefouten. Niet gecontroleerd in de echte Home Assistant of op de Wall Display.

## 12 december 2026 (vervolg) – Claude (Claude Code)

**Taak 8: beschrijvingen gelijk met de code** (klaar, gecommit op `main`)
- Dertien actiebeschrijvingen in `services.yaml` gecorrigeerd: welke velden optioneel zijn, wat de standaardwaarden zijn en welke velden met `null` gewist kunnen worden.
- De README-actietabel bevat nu alle 37 acties. Nieuw in de tabel: `get_category_settings`, de categorieacties en de winkelprofielacties.
- Twee kleine gedragswijzigingen:
  - Een ontbrekend verplicht veld geeft bij elke actie de melding "Verplicht veld ontbreekt of verwijzing is onbekend: … Zie describe_actions." Voorheen was dat een kale KeyError zoals `'name'`. Bij `schedule_recipe` zonder `expected` volgt een eigen uitleg.
  - `upsert_recipe` accepteert `notes: null` om notities te wissen. Voorheen werd dat geweigerd.
- Tests: twee modeltests en één HA-test toegevoegd.

## 12 december 2026 – Claude (Claude Code)

Werkbranch: `claude/onderhoud`. Alles hieronder is gecommit. Niets is getest in de echte Home Assistant en er is geen release gemaakt.

**Opzet**
- `AGENTS.md`, `docs/SPELREGELS.md` (de spelregels uit de eetplanningchat) en `docs/WERKPLANNING.md` (taken 1–7) toegevoegd.
- Besloten: geen release van v0.5.0, want er zijn nog geen actieve gebruikers. Releases alleen op verzoek van de eigenaar.

**Taak 2: sensorattributen buiten de recorder** (code klaar)
- `MealSensor` sluit zijn attributen uit van de recordergeschiedenis met `_unrecorded_attributes = {MATCH_ALL}`. In de recorder-code van HA 2026.12.2 nagekeken dat dit werkt. De standaardvelden blijven bewaard.
- `view()` wordt per sensor één keer per statusupdate berekend in plaats van één keer per property.

**Taak 1: boodschappenlijst instelbaar** (code klaar, HA-test open)
- Optiescherm (Instellingen → Integraties → Eetplanning → Configureren) met een keuzelijst voor to-do-entiteiten. Standaard blijft `todo.eetplanning_boodschappen`, dus bestaande installaties veranderen niet.
- `Database` gebruikt de gekozen lijst. De sensor geeft hem door als `shopping_entity`.
- De hoofdkaart en de winkelkaart gebruiken hun eigen `shopping_entity` als die is ingesteld, anders de centrale lijst. De kaarteditors vullen nog steeds de standaardlijst in.
- Bij wisselen van lijst begint het aanvullogboek opnieuw (`use_replenishment_list`). Items op de oude lijst blijven staan en worden niet meer beheerd. Zonder deze stap zou de integratie lopende tekorten niet op de nieuwe lijst zetten.

**Taak 4: `dry_run`** (code klaar, HA-test open)
- Alle wijzigende acties uit `OPS` accepteren `dry_run: true` in de payload, aan te roepen met `return_response: true`. Er wordt dan niets opgeslagen, geen update gestuurd en de boodschappenlijst niet aangeraakt.
- Elke wijzigende actie met `return_response` geeft een overzicht terug van wat er per onderdeel is toegevoegd, verwijderd of gewijzigd (`model.describe_change`).
- Supermarktacties doen niet mee.

**Taak 6: `describe_actions`** (deel 1, 2 en 4 klaar)
- Nieuwe leesactie `describe_actions`: zonder payload een lijst van alle 37 acties, met `{"action": "<naam>"}` het volledige JSON-schema plus een voorbeeld. De schema's staan in `api_schema.py` en volgen de code, niet de lopende tekst.
- `tests/test_api_schema.py` faalt als een actie geen schema heeft, of als een voorbeeld niet door de modelvalidatie komt.
- Gevonden verschillen tussen documentatie en code staan als taak 8 in de werkplanning.

**Taak 3: HA-tests in CI** (klaar)
- Nieuwe CI-job `ha` met Home Assistant 2026.12.2. Die versie vereist Python 3.14; de eerste poging met 3.13 faalde daarop.
- Nieuwe HA-tests in `tests/ha/test_core_actions.py`: `dry_run` slaat niets op, een normale aanroep geeft een overzicht, foutgevallen, `describe_actions` en de centrale boodschappenlijst inclusief wisselen van lijst.
- Hiervoor is de `workflow`-scope aan de GitHub-token van het privé-account toegevoegd (door de eigenaar).

**Tests**
- CI groen op de werkbranch: 71 model-, schema- en supermarkttests (Python 3.12) en 15 HA-tests (Python 3.14, HA 2026.12.2).
- Lokaal draaien alleen de model- en schematests (Python 3.9 op deze Mac).

**Open**
- Controle in de echte Home Assistant: optiescherm, recorder (geen waarschuwing meer over attribuutgrootte), `dry_run` en `describe_actions` via MCP.
- `set_preferences` beperken (taak 6, deel 3) wacht op een uitlezing van de huidige voorkeurssleutels in productie.
- Taak 5 (opslaglocaties centraal), 7 (minder data naar dashboards) en 8 (documentatie gelijktrekken) zijn niet begonnen.
