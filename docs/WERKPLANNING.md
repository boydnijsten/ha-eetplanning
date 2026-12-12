# Werkplanning

Bijgewerkt: 12 december 2026, na v0.5.0-beta.3. Werk de taken in volgorde af, tenzij de eigenaar anders kiest. Vink een taak af in dezelfde commit die hem afrondt. Werkwijze en controles staan in `AGENTS.md`, de afspraken met de eigenaar in `docs/SPELREGELS.md`.

## Releases

Er zijn nog geen actieve gebruikers. Een release (ook v0.5.0) komt er alleen als de eigenaar daar expliciet om vraagt. Commit gewoon op `main`.

## Onderhoud (geen nieuwe functies)

### 1. [ ] Boodschappenlijst niet meer vastzetten in de backend

**Probleem.** `storage.py` gebruikt vast `SHOPPING_ENTITY = "todo.eetplanning_boodschappen"` voor het automatisch aanvullen bij minimumvoorraad. De README (installatiestap 4) en de kaarteditor (`shopping_entity`) laten de gebruiker een andere lijst kiezen. Wie dat doet, krijgt aanvullingen op de verkeerde lijst of de fout "Boodschappenlijst niet beschikbaar".

**Oplossing.** Voeg een options flow toe (`config_flow.py`) met een entity-selector voor domein `todo`, standaard `todo.eetplanning_boodschappen`. `Database` leest de waarde uit `entry.options` en herlaadt bij wijziging. Bestaande installaties zonder optie houden het huidige gedrag. Laat `view()` de gekozen entiteit meegeven, zodat de kaart hem als standaard kan gebruiken. Bij een wissel van lijst verhuist het `replenishment_ledger` niet: bestaande automatische items op de oude lijst blijven ongemoeid. Documenteer dat.

**Klaar als:** de lijst instelbaar is via Instellingen → Integraties → Eetplanning → Configureren, de README dit beschrijft, en er een test in `tests/ha/` is voor een afwijkende lijst.

### 2. [ ] Sensorattributen buiten de recorder houden

**Probleem.** `sensor.eetplanning_vandaag` zet de hele `view()` in de attributen: receptencatalogus, voorraad, producten, weekplanning. In een gevuld huishouden is dat ruim meer dan de 16 KB die de recorder per toestand opslaat. Home Assistant logt dan een waarschuwing, en bij elke wijziging en elk kwartier wordt een grote toestand naar de database geschreven. Daarnaast roept de sensor `view()` meerdere keren per update aan.

**Oplossing.** Zet `_unrecorded_attributes` op de grote sleutels (of op alles behalve een kleine samenvatting) in `MealSensor` en `ExpiringSensor`. Bereken `view()` één keer per statusupdate. De kaart blijft de attributen live lezen, dus aan de frontend verandert niets.

**Klaar als:** geen recorderwaarschuwing meer met een gevulde testdatabase, en de kaart werkt ongewijzigd.

### 3. [ ] Home Assistant-tests in CI

`tests/ha/` draait nu nergens automatisch: het mapje heeft geen `__init__.py` en CI installeert Home Assistant Core niet. Voeg in `.github/workflows/model-tests.yml` een tweede job toe die `homeassistant==2026.12.*` installeert en `python -m unittest discover -s tests/ha` draait. Laat de `release`-job op beide jobs wachten. Let op de draaitijd: cache pip.

### 4. [ ] Testen zonder sporen: `dry_run` op wijzigende acties

**Probleem.** Volgens de spelregels mag een functionele test via MCP geen testrecepten, voorraadcorrecties of andere gegevens achterlaten in de productieomgeving. Nu kan ChatGPT een actie alleen echt uitvoeren en daarna handmatig terugdraaien.

**Oplossing.** Geef alle wijzigende acties een optioneel `dry_run: true` in de payload. De integratie valideert en berekent dan de wijziging met `model.change()`, maar slaat niets op, stuurt geen update-signaal en raakt de boodschappenlijst niet aan. Registreer de acties met `SupportsResponse.OPTIONAL` en geef bij `dry_run` een korte samenvatting terug: wat zou er veranderen (bijvoorbeeld voorraad voor en na, nieuwe of gewijzigde ID's). Beschrijf `dry_run` in `services.yaml`.

**Klaar als:** elke actie uit `OPS` een `dry_run` ondersteunt, een test bewijst dat de opslag ongewijzigd blijft, en de eetplanningchat er via MCP mee kan testen.

## Ter bespreking met de eigenaar

Grotere keuzes. Niet bouwen voordat de eigenaar een richting kiest. Per punt staat een advies.

- **Persoonlijke keuzes uit de code halen.** Een paar dingen staan nu vast in `model.py`, terwijl de spelregels zeggen dat ze in de configuratie horen. Het gaat om de opslaglocaties (`STORAGE_LOCATIONS`: Kelder, Keuken, Koelkast, Vriezer), het tijdstip waarop "na het eten" begint (18:30 in `storage.view()`) en de trefwoorden voor een standaardcategorie (`default_stock_category`). *Advies:* maak opslaglocaties een centrale lijst met vaste ID's, net als categorieën, met een migratie die de huidige vier behoudt. Zet de tijd bij de algemene instellingen. De trefwoorden kunnen weg zodra ChatGPT de categorie zelf meegeeft.
- **Payloads beter vindbaar voor ChatGPT.** Elke actie neemt nu een vrij `payload`-object, en de velden staan alleen als lopende tekst in `services.yaml`. Daarnaast voegt `set_preferences` willekeurige sleutels samen zonder controle, zodat een tikfout ongemerkt wordt opgeslagen. *Advies:* een leesactie `describe_actions` die per actie een JSON-schema teruggeeft, en `set_preferences` beperken tot bekende sleutels. Het `payload`-formaat zelf blijft gelijk, zodat bestaande ChatGPT-afspraken blijven werken.
- **Hoe de kaarten aan hun gegevens komen.** Taak 2 beperkt de opslag, maar de volledige dataset gaat nog steeds bij elke wijziging en elk kwartier naar ieder open dashboard, ook naar de Wall Display. *Advies:* de sensor houdt alleen de dagstatus vast, en de kaarten halen de rest op met `get_data` als de sensor een nieuw versienummer meldt. Dat is een grotere wijziging in alle kaarten, dus pas na taak 2 en als de display traag aanvoelt.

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
