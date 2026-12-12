# Werkplanning

Bijgewerkt: 12 december 2026, na v0.5.0-beta.3. Werk de taken in volgorde af, tenzij de eigenaar anders kiest. Vink een taak af in dezelfde commit die hem afrondt. Werkwijze en controles staan in `AGENTS.md`, de afspraken met de eigenaar in `docs/SPELREGELS.md`.

## Releases

Er zijn nog geen actieve gebruikers. Een release (ook v0.5.0) komt er alleen als de eigenaar daar expliciet om vraagt. Commit gewoon op `main`.

## Onderhoud (geen nieuwe functies)

### 1. [x] Boodschappenlijst niet meer vastzetten in de backend

*Stand 12 dec: code klaar (optiescherm, `Database.shopping_entity`, kaarten vallen terug op de centrale lijst, nieuw aanvullogboek bij wisselen van lijst, modeltests). HA-tests in CI geslaagd. Nog te doen: controle in de echte Home Assistant (optiescherm openen, lijst kiezen).*

**Probleem.** `storage.py` gebruikt vast `SHOPPING_ENTITY = "todo.eetplanning_boodschappen"` voor het automatisch aanvullen bij minimumvoorraad. De README (installatiestap 4) en de kaarteditor (`shopping_entity`) laten de gebruiker een andere lijst kiezen. Wie dat doet, krijgt aanvullingen op de verkeerde lijst of de fout "Boodschappenlijst niet beschikbaar".

**Oplossing.** Voeg een options flow toe (`config_flow.py`) met een entity-selector voor domein `todo`, standaard `todo.eetplanning_boodschappen`. `Database` leest de waarde uit `entry.options` en herlaadt bij wijziging. Bestaande installaties zonder optie houden het huidige gedrag. Laat `view()` de gekozen entiteit meegeven, zodat de kaart hem als standaard kan gebruiken. Bij een wissel van lijst verhuist het `replenishment_ledger` niet: bestaande automatische items op de oude lijst blijven ongemoeid. Documenteer dat.

**Klaar als:** de lijst instelbaar is via Instellingen → Integraties → Eetplanning → Configureren, de README dit beschrijft, en er een test in `tests/ha/` is voor een afwijkende lijst.

### 2. [x] Sensorattributen buiten de recorder houden

*Stand 12 dec: code klaar. `MealSensor` sluit alle attributen behalve de standaardvelden uit met `MATCH_ALL` (nagekeken in de recorder-code van HA 2026.12.2), en `view()` wordt één keer per statusupdate berekend. Nog niet gecontroleerd in de echte Home Assistant.*

**Probleem.** `sensor.eetplanning_vandaag` zet de hele `view()` in de attributen: receptencatalogus, voorraad, producten, weekplanning. In een gevuld huishouden is dat ruim meer dan de 16 KB die de recorder per toestand opslaat. Home Assistant logt dan een waarschuwing, en bij elke wijziging en elk kwartier wordt een grote toestand naar de database geschreven. Daarnaast roept de sensor `view()` meerdere keren per update aan.

**Oplossing.** Zet `_unrecorded_attributes` op de grote sleutels (of op alles behalve een kleine samenvatting) in `MealSensor` en `ExpiringSensor`. Bereken `view()` één keer per statusupdate. De kaart blijft de attributen live lezen, dus aan de frontend verandert niets.

**Klaar als:** geen recorderwaarschuwing meer met een gevulde testdatabase, en de kaart werkt ongewijzigd.

### 3. [x] Home Assistant-tests in CI

*Stand 12 dec: klaar. Job `ha` draait met Python 3.14 (vereist door HA 2026.12) en `requirements-test-ha.txt`. De release-job wacht op beide jobs.*

`tests/ha/` draait nu nergens automatisch: het mapje heeft geen `__init__.py` en CI installeert Home Assistant Core niet. Voeg in `.github/workflows/model-tests.yml` een tweede job toe die `homeassistant==2026.12.*` installeert en `python -m unittest discover -s tests/ha` draait. Laat de `release`-job op beide jobs wachten. Let op de draaitijd: cache pip. (HA 2026.12 vereist Python 3.14.)

### 4. [x] Testen zonder sporen: `dry_run` op wijzigende acties

*Stand 12 dec: code klaar voor alle acties uit `OPS` (inclusief categorieacties), met `model.describe_change()` en modeltests. Een normale aanroep met `return_response` geeft ook het overzicht. HA-tests in CI bevestigen dat er bij `dry_run` niets wordt opgeslagen. Nog te doen: een proef via MCP vanuit de eetplanningchat. Supermarktacties vallen erbuiten.*

**Probleem.** Volgens de spelregels mag een functionele test via MCP geen testrecepten, voorraadcorrecties of andere gegevens achterlaten in de productieomgeving. Nu kan ChatGPT een actie alleen echt uitvoeren en daarna handmatig terugdraaien.

**Oplossing.** Geef alle wijzigende acties een optioneel `dry_run: true` in de payload. De integratie valideert en berekent dan de wijziging met `model.change()`, maar slaat niets op, stuurt geen update-signaal en raakt de boodschappenlijst niet aan. Registreer de acties met `SupportsResponse.OPTIONAL` en geef bij `dry_run` een korte samenvatting terug: wat zou er veranderen (bijvoorbeeld voorraad voor en na, nieuwe of gewijzigde ID's). Beschrijf `dry_run` in `services.yaml`.

**Klaar als:** elke actie uit `OPS` een `dry_run` ondersteunt, een test bewijst dat de opslag ongewijzigd blijft, en de eetplanningchat er via MCP mee kan testen.

### 8. [x] Beschrijvingen in `services.yaml` en README gelijktrekken met de code

*Stand 12 dec: klaar. Dertien beschrijvingen in `services.yaml` en de README-tabel aangepast; de tabel bevat nu alle 37 acties. `schedule_recipe` zonder `expected` geeft een Nederlandse uitleg, en een ontbrekend verplicht veld bij welke actie dan ook geeft "Verplicht veld ontbreekt …" in plaats van een kale KeyError. `upsert_recipe` accepteert nu ook `notes: null` om notities te wissen.*

Bij het maken van de schema's (taak 6) bleek de tekst op een aantal plekken af te wijken van wat de code doet. De schema's in `api_schema.py` volgen de code. Pas de lopende tekst aan, of overleg als het gedrag zelf onlogisch is:

- **`finish_meal`:** `portions` valt standaard terug op de geplande `planned_freezer_portions`, niet op 0. `date` is optioneel (standaard vandaag). `stock_usage` werkt alleen voor vandaag.
- **`set_plan` en `schedule_recipe`:** `from_freezer`, `servings`, `planned_freezer_portions`, `stock_amounts` en `expected_stock_amounts` ontbreken in de README. Bij `schedule_recipe` is `expected` verplicht: weglaten geeft nu een onduidelijke KeyError. Dat moet een nette Nederlandse foutmelding worden.
- **`set_stock` en `upsert_product`:** `category_id` wordt niet genoemd. De legacy-waarde `status` accepteert alleen `unknown` en `out`. Alleen een deel van de velden kan met `null` worden gewist, niet "optionele metadata" in het algemeen.
- **`set_freezer_note`:** `note` weglaten wist de notitie ook.
- **`set_prep_task` en `record_stock_use`:** `date` is optioneel en moet vandaag zijn.
- **`set_shopping_category`:** `category_id` weglaten wist de koppeling. Bij `set_shopping_item_link` is `summary` verplicht, behalve als beide koppelingen `null` zijn.
- **`upsert_recipe`:** `notes: null` wordt geweigerd, alleen een lege tekst wist de notities. Overweeg om `null` ook toe te staan.
- **`upsert_category` en `upsert_store_profile`:** een leeg of `null` ID maakt een nieuw ID aan.
- **README:** de actietabel mist `get_category_settings` en de categorie- en winkelprofielacties.

## Ontwerptaken

De eigenaar heeft op 12 december 2026 akkoord gegeven op de richting van deze drie taken. Volg het ontwerp hieronder. Wijkt de code af van wat hier staat, of blijkt een keuze onhandig, overleg dan eerst met de eigenaar.

### 5. [x] Persoonlijke keuzes uit de code naar centrale instellingen

*Stand 12 dec: klaar. Opslaglocaties centraal met ID's, migratie, drie acties, tab Locaties in Algemene instellingen. Avondgrens heet nu `meal_registration_from` (instelbaar in tab Algemeen). Trefwoorden verwijderd; de migratie legt de eerder geraden categorie één keer vast. Kaart gecontroleerd in een testpagina met nagebootste Home Assistant. Nog niet gecontroleerd in de echte Home Assistant of op de Wall Display.*

*Besluit eigenaar: de knop "Maaltijd registreren" valt op vanaf `meal_registration_from`, en altijd als er geen tijd is ingevuld. De instelling blijft centraal. De kaart tekent zichzelf op het tijdstip opnieuw.*

**Probleem.** Volgens spelregel 8 horen persoonlijke keuzes in de configuratie. Drie dingen staan nu vast in de code:

- **Opslaglocaties.** `STORAGE_LOCATIONS = ("Kelder", "Keuken", "Koelkast", "Vriezer")` staat in `model.py` en nog een keer los in `eetplanning-card.js` (regel 10). De kaart gebruikt die lijst voor filters, de voorraadeditor en de deurtriggers. `set_stock` weigert andere waarden.
- **Avondgrens.** `storage.view()` zet `after_dinner` vanaf 18:30. Geen enkele kaart gebruikt dit veld. Het staat alleen in de sensorattributen en is daardoor zichtbaar voor ChatGPT.
- **Trefwoorden voor categorieën.** `default_stock_category()` raadt een categorie op basis van woorden als "pasta" en "pommes". Dat botst ook met "niet raden" uit `AGENTS.md`.

**Ontwerp.**

1. **Opslaglocaties als centrale lijst, naar het voorbeeld van categorieën.** `data["storage_locations"]` wordt `{id: {"name", "icon"}}`, met `data["storage_location_order"]` voor de volgorde. Een stock-record krijgt `storage_location_id` erbij. `storage_location` (de naam) blijft bestaan voor oudere clients en wordt bij elke wijziging gesynchroniseerd, net als `category` en `category_id`.
   - **Migratie:** maak de vier huidige locaties aan met vaste ID's, zoals `loc-kelder`, in de huidige volgorde. Koppel bestaande records op naam. Een record zonder locatie blijft zonder locatie.
   - **Nieuwe acties:** `upsert_storage_location`, `delete_storage_location` en `set_storage_location_order`. Een locatie verwijderen die nog in gebruik is, mag alleen met een opgegeven vervangende locatie of met expliciet `null`, net als bij categorieën. "Alle" en "Onbekend" zijn gereserveerde namen.
   - `set_stock` accepteert `storage_location_id`, en voor compatibiliteit ook nog een bestaande naam.
   - `snapshot()` geeft `storage_locations` als geordende lijst `{id, name, icon}`. De kaart gebruikt die lijst en niet langer een eigen constante.
   - **Deurtriggers:** in de kaartconfiguratie blijft `location` een naam. Voeg optioneel `location_id` toe en geef dat voorrang. Bestaande dashboards blijven werken zonder dat ze opnieuw opgeslagen hoeven te worden.
   - **UI:** beheer de locaties in Algemene instellingen naast de categorieën: toevoegen, hernoemen, volgorde en verwijderen met vervanging. Houd het compact. Hergebruik de editor van de categorieën waar dat kan.
2. **Avondgrens.** Maak het een algemene instelling `evening_starts_at` ("HH:MM", standaard "18:30"), zodat het gedrag voor ChatGPT gelijk blijft. Instellen gaat via `set_preferences` (zie taak 6). Bouw er nog geen kaartlogica op. Als blijkt dat niemand het veld gebruikt, overleg dan over weghalen.
3. **Trefwoorden.** Verwijder `default_stock_category()`. Een nieuw artikel zonder categorie krijgt `"Overig"`. ChatGPT en de editor geven de categorie zelf mee. Bestaande categorieën veranderen niet: dit raakt alleen nieuwe artikelen.

**Tests.** Migratie van data met alle vier de locaties, met lege locaties en met een onbekende oude waarde (die blijft behouden en wordt een eigen locatie, nooit weggegooid). Hernoemen met synchronisatie van namen. Verwijderen met en zonder vervanging. `set_stock` met naam en met ID.

**Klaar als:** er geen vaste locatielijst meer in de code staat, bestaande installaties na migratie precies dezelfde indeling tonen, en ChatGPT locaties kan beheren via de nieuwe acties.

### 6. [ ] Acties vindbaar en controleerbaar voor ChatGPT

*Stand 12 dec: deel 1, 2 en 4 klaar. `describe_actions` dekt alle 37 acties (`api_schema.py`), `tests/test_api_schema.py` bewaakt dat elke actie een schema heeft en dat elk voorbeeld door `model.change()` komt. Deel 3 (`set_preferences` beperken) wacht op een uitlezing van de huidige sleutels in productie.*

**Probleem.** Elke actie neemt een vrij `payload`-object. De velden staan alleen als lopende tekst in `services.yaml`, dus ChatGPT moet raden naar namen, typen en verplichte velden. `set_preferences` voegt bovendien willekeurige sleutels samen (`data["preferences"].update(...)`), dus een tikfout wordt ongemerkt opgeslagen.

**Ontwerp.**

1. **Leesactie `describe_actions`** (`SupportsResponse.ONLY`). Optionele payload: `{"action": "<naam>"}`. Zonder payload geeft hij een lijst van alle acties met een korte beschrijving. Met een naam geeft hij het volledige JSON-schema van de payload: velden, typen, grenzen, verplicht of optioneel, en een voorbeeld. Zet de schema's in een nieuw bestand `api_schema.py`, als gewone Python-dicts. Neem ook `dry_run` (taak 4) en de supermarktacties op.
2. **Een test die het schema bij de code houdt.** De test controleert dat elke actie uit `OPS`, `CATEGORY_OPS` en de supermarktacties een schema heeft, en dat elk voorbeeld zonder fout door `model.change()` komt op een lege database. Een nieuwe actie zonder schema laat de test falen. Valideer payloads in deze stap nog niet tegen het schema: de validatie in `model.py` blijft leidend.
3. **`set_preferences` beperken tot bekende sleutels.** Bekende sleutels zijn nu: `standard_pantry`, `shopping_favorites`, `cellar_popup`, `stock_policy`, `shopping_route_notes`, `receipt_product_reference`, `receipt_exclusions` en `receipt_unresolved`, plus `evening_starts_at` uit taak 5. Valideer de vorm per sleutel. Een onbekende sleutel geeft een Nederlandse foutmelding met de toegestane sleutels. Voeg één vrije sleutel `assistant_notes` toe (object, maximaal 20 KB) waarin ChatGPT eigen afspraken kwijt kan.
   - **Let op, bestaande gegevens:** ChatGPT kan al andere sleutels in de voorkeuren hebben gezet. Die worden nooit verwijderd of aangepast. Ze blijven zichtbaar via `get_data`, alleen nieuwe schrijfacties op onbekende sleutels worden geweigerd.
   - **Eerst controleren:** laat de eetplanningchat vóór het bouwen met `get_data` uitlezen welke sleutels nu in `preferences` staan. Codex heeft geen toegang tot de productieomgeving. Neem sleutels die echt gebruikt worden op in de lijst.
4. **Verwijzing in `services.yaml`.** Zet in de beschrijving van elke actie de zin "Volledig schema: describe_actions". Houd de bestaande beschrijvingen, maar haal herhaling weg waar het schema hetzelfde zegt.

**Klaar als:** ChatGPT voor elke actie het schema kan opvragen, de schema-test in CI draait, en `set_preferences` geen onbekende sleutels meer opslaat zonder bestaande gegevens aan te tasten.

### 7. [ ] Minder data naar de dashboards

Bouw dit pas na taak 2. Taak 2 lost het opslagprobleem op, deze taak de hoeveelheid verkeer naar de dashboards.

**Probleem.** `sensor.eetplanning_vandaag` zet de complete `view()` in zijn attributen. Daarin zitten alle voorraad, producten, de receptencatalogus, de planning, de vriezer en de categorie-instellingen. Home Assistant stuurt de attributen bij elke wijziging, en elk kwartier door de vaste verversing, naar ieder open dashboard, ook naar de Wall Display. Iedere kaart rendert dan opnieuw. Hoe meer recepten en producten, hoe zwaarder dat wordt.

**Ontwerp.**

1. **Een revisienummer.** `Database` houdt een `revision` bij die bij elke opgeslagen wijziging met 1 omhooggaat. Dat geldt ook voor wijzigingen aan de boodschappen-ledger en de supermarktacties. Het nummer hoeft niet bewaard te worden: na een herstart begint het opnieuw, met een willekeurig start-ID erbij, zodat kaarten een herstart ook als wijziging zien.
2. **Leesactie `get_view`** (`SupportsResponse.ONLY`) die de volledige `view()` teruggeeft, met `revision`.
3. **De sensor houdt alleen het kleine deel vast:** `today`, `tomorrow`, `rolling_week` (zonder ingrediëntenlijsten), `expiring`, `replenishment_error`, `automatic_shopping`, `cellar_popup`, `shopping_entity` en `revision`. Hiermee blijven bestaande automatiseringen en de dagweergave werken zonder extra verzoek.
4. **De kaarten** halen bij het laden, en zodra `revision` verandert, één keer `get_view` op. Dat resultaat delen alle kaarten op dezelfde pagina via een gedeelde cache in de module, zodat drie kaarten niet drie keer ophalen. Gebruik daarna die gegevens in plaats van `state.attributes`. Wacht met renderen tot de gegevens binnen zijn. Toon tot die tijd de vorige stand, niet een lege kaart, om verspringen te voorkomen.
5. **Haal de verversing per kwartier weg uit de sensor**, behalve waar de datum of avondgrens echt verandert. Ververs dus op middernacht. De registratieknop heeft al een eigen timer in de kaart.

**Let op.**
- ChatGPT kan nu de volledige view via de sensor lezen. Leg in de README en in `services.yaml` vast dat dit voortaan via `get_view` gaat. Noem het als wijziging in de eerstvolgende release notes.
- Kaarten die nog een oude JS-versie uit de cache draaien, zien tijdelijk minder attributen. De kaart wordt al zonder cache geserveerd, maar meld in de release notes dat het dashboard herladen moet worden.
- Test met een grote testdatabase, bijvoorbeeld 300 recepten en 500 producten, dat één wijziging precies één `get_view` per pagina oplevert.

**Klaar als:** de sensorattributen klein zijn, alle kaarten gelijk werken met gegevens uit `get_view`, en er per wijziging één ophaalverzoek per open dashboard is. Of de Wall Display er merkbaar sneller van wordt, kan alleen de eigenaar zelf testen.

## Later, de eigenaar kiest eerst

Deze punten staan in de README als "nog niet gebouwd" of vielen buiten de 0.5-bèta. Begin er pas aan als de eigenaar er een kiest. Werk het dan eerst uit tot een korte briefing in dit bestand.

- **Kassabon importeren:** gekochte producten herkennen via `receipt_aliases` en voorraad aanvullen, altijd met een controlestap.
- **Tweede supermarkt** (bijvoorbeeld Albert Heijn) als provider onder `supermarkets/`. De opzet per provider bestaat al. Eerst nagaan of productpagina's bruikbare JSON-LD hebben.
- **Boodschappen vanuit de weekplanning:** tekorten uit geplande recepten als voorstel op de boodschappenlijst zetten. Nu gebeurt dat alleen bij minimumvoorraad.
- **Meldingen:** bijvoorbeeld 's ochtends ontdooien, vriezerporties die over datum raken, of een maaltijd die nog geregistreerd moet worden.
- **Live Activity in winkelvolgorde:** de winkelkaart volgt het winkelprofiel, de Live Activity nog niet.

## Technische schuld (alleen meenemen bij werk in dezelfde code)

- `model.change()` is één functie van ongeveer 470 regels met een `if operation == …`-keten. Splits per domein (recepten, planning, voorraad, producten, vriezer) als je daar toch werkt. Geen losse grote refactor.
- Vrijwel alle foutmeldingen in `model.py` (ruim 150) zijn nog Engels, terwijl de gebruiker ze in het dashboard en via ChatGPT te zien krijgt. Vertaal ze naar het Nederlands wanneer je de functie toch aanpast. Controleer of tests niet op de Engelse tekst leunen.
- `eetplanning-card.js` is één bestand van 220 KB met regels tot 1.800 tekens. Bouw nieuwe onderdelen leesbaar op. Herschrijf bestaande code alleen als je hem toch aanraakt.
