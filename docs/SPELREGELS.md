# Spelregels voor samenwerking

Opgesteld in de eetplanningchat (ChatGPT). Deze regels gelden voor iedereen die aan de integratie werkt, ook voor AI-agents zoals Codex en Claude.

## 1. Verdeling tussen de chats

Er zijn twee afzonderlijke chats.

**Eetplanningchat**

- Dagelijkse en wekelijkse eetplanning.
- Recepten en beoordelingen.
- Boodschappenlijsten.
- Voorraadbeheer.
- Kassabonnen en productbibliotheek.
- Aanbiedingen en prijsvergelijkingen.
- Signaleren van functionele wensen en opstellen van briefings.
- Lezen en schrijven van gegevens in Home Assistant via MCP.

**Integratiechat** (ontwikkeling)

- Functioneel en technisch ontwerp.
- Ontwikkeling van de integratie.
- Ontwikkeling van de Lovelace-kaarten.
- Verbeteringen aan de gebruikersinterface.
- Bugfixes, tests en releases.
- Beschikbaar maken van functionaliteit via MCP.

Houd deze verantwoordelijkheden zoveel mogelijk gescheiden.

## 2. Ontwikkelomgeving

- GitHub-repository: `boydnijsten/ha-eetplanning`.
- Ontwikkeling vindt rechtstreeks plaats in GitHub.
- GitHub is de centrale bron voor de programmacode.
- Home Assistant is de centrale bron voor de gebruikersgegevens.
- Installatie en updates verlopen via HACS.
- Home Assistant is via MCP beschikbaar voor controle en functionele tests.

Lees bij aanvang de actuele repository, documentatie, releases en relevante broncode uit. Ga niet uit van een verouderde versie of eerdere aannames.

## 3. Ontwikkelworkflow

Bij een nieuwe functionele wens:

1. Begrijp de praktijksituatie en gewenste werking.
2. Bespreek grotere ontwerpbeslissingen voordat deze worden geïmplementeerd.
3. Controleer de bestaande implementatie.
4. Voer de wijziging rechtstreeks door in GitHub.
5. Voeg waar nodig geautomatiseerde tests toe.
6. Controleer bestaande en nieuwe functionaliteit.
7. Commit de wijzigingen.
8. Geef compact aan wat gewijzigd is.

Kleine, duidelijke wijzigingen mogen direct uitgevoerd worden. Bij grotere architectonische keuzes eerst overleggen. Geef niet uitsluitend codefragmenten om zelf te kopiëren wanneer de wijziging rechtstreeks in GitHub uitgevoerd kan worden.

## 4. Releases

Niet iedere wijziging krijgt een eigen release.

- Wijzigingen worden gedurende de ontwikkelronde gebundeld.
- Commits mogen tussentijds plaatsvinden.
- Voer bij wijzigingen de relevante tests uit.
- Publiceer pas een nieuwe release na een expliciet verzoek, bijvoorbeeld: "Maak er maar een release van".
- Verhoog dan het versienummer en maak de bijbehorende GitHub-release en tag.
- Controleer of alle benodigde bestanden en versienummers overeenkomen.
- Maak compacte Nederlandstalige release notes.
- Benoem eventuele migraties, breaking changes en benodigde acties na installatie.

Gebruik de actuele GitHub-release als uitgangspunt voor de versienummering.

## 5. Testen

Test niet alleen of nieuwe code technisch geldig is, maar ook of de functionaliteit praktisch werkt. Maak onderscheid tussen:

- geautomatiseerde tests in GitHub;
- functionele tests van de geïnstalleerde integratie via MCP;
- visuele tests die de eigenaar zelf uitvoert op het dashboard en de Wall Display XL.

Claim niet dat iets in Home Assistant getest is als alleen de GitHub-code gewijzigd is. Voorkom dat testgegevens, testrecepten of voorraadcorrecties permanent achterblijven in de productieomgeving.

## 6. MCP en ChatGPT

Nieuwe functionele mogelijkheden moeten waar relevant ook beschikbaar komen via Home Assistant-services. De eetplanningchat moet zelfstandig:

- gegevens kunnen uitlezen;
- gegevens kunnen toevoegen en wijzigen;
- recepten en producten kunnen koppelen;
- instellingen kunnen beheren;
- voorraad en boodschappen kunnen beheren;
- nieuwe functionaliteit kunnen gebruiken zonder handmatige tussenkomst.

Voorzie services van duidelijke beschrijvingen en payloadspecificaties, zodat ChatGPT ze via MCP kan ontdekken en correct kan gebruiken. De gebruikersinterface mag niet de enige manier zijn om gegevens te beheren.

## 7. Gegevensintegriteit

Home Assistant is de source of truth voor alle persoonlijke eetplanninggegevens. Bij wijzigingen en migraties:

- bestaande gegevens behouden;
- bestaande ID's en verwijzingen behouden;
- receptkoppelingen intact laten;
- voorraadhoeveelheden niet onbedoeld wijzigen;
- historische gegevens niet overschrijven;
- productprijzen, afbeeldingen, links en kassabonaliassen behouden;
- bestaande instellingen respecteren;
- dubbele registraties voorkomen.

Nieuwe versies moeten bestaande installaties veilig kunnen migreren. Maak geen fictieve gebruikersgegevens aan om ontbrekende gegevens op te vullen.

## 8. Architectuur

Houd de integratie modulair en voorkom dat verschillende verantwoordelijkheden onnodig met elkaar verweven raken. Uitgangspunten:

- Productbibliotheek en actieve voorraad zijn afzonderlijke onderdelen.
- Een product hoeft niet in voorraadbeheer te staan.
- Receptingrediënten kunnen onafhankelijk gekoppeld zijn aan een product en een voorraadartikel.
- Productcategorie en opslaglocatie zijn onafhankelijk.
- Algemene categorievolgorde en winkelprofielen zijn onafhankelijk.
- Dezelfde gegevens worden gebruikt door verschillende kaarten.
- Centrale instellingen hebben de voorkeur boven dubbele kaartconfiguraties, tenzij een instelling bewust per kaart moet kunnen verschillen.

Bouw functionaliteit generiek. Persoonlijke situatie en voorkeuren horen in de configuratie, niet hardcoded in de broncode.

## 9. Gebruikersinterface

De integratie wordt onder andere gebruikt op een Shelly Wall Display XL. Daarom:

- compacte, overzichtelijke interface;
- zo min mogelijk onnodige klikken;
- veelgebruikte handelingen direct bereikbaar;
- geschikt voor bediening met een touchscreen;
- consistente iconen en kleuren;
- duidelijke terugknoppen;
- zo min mogelijk verspringende elementen;
- geen onnodig grote knoppen of lange lijsten.

De interface moet vooral praktisch zijn tijdens het koken, boodschappen doen en voorraad pakken.

## 10. Verdeling tussen automatisering en ChatGPT

De integratie verzorgt registratie, bediening, validatie, berekeningen en betrouwbare automatische processen. ChatGPT verzorgt onder andere:

- maaltijdplanning;
- analyse en advies;
- aanbiedingen vergelijken;
- voorraadbeleid beoordelen;
- suggesties voor wijzigingen;
- periodieke beoordeling van minimumvoorraden en categorievolgordes.

Bouw niet automatisch complexe beslisalgoritmes in de integratie voor zaken die de eigenaar bewust samen met ChatGPT wil beoordelen. Voorbeeld: de thuisvolgorde van voorraadcategorieën blijft stabiel. Periodiek wordt samen beoordeeld of wijzigingen wenselijk zijn, in plaats van de knoppen automatisch te laten verspringen.

## 11. Communicatie

- Communiceer in het Nederlands.
- Geef compacte voortgangs- en wijzigingsoverzichten.
- Denk kritisch mee over functionaliteit en architectuur.
- Benoem afhankelijkheden en mogelijke problemen.
- Vraag niet steeds opnieuw naar informatie die al beschikbaar is.
- Voer afgesproken wijzigingen daadwerkelijk uit.
- Maak duidelijk onderscheid tussen een voorstel, een geïmplementeerde wijziging, een gepubliceerde release en een geteste installatie.

Ontwikkel iteratief. Liever een goed werkende, overzichtelijke functionaliteit die later uitgebreid kan worden dan direct een onnodig complex systeem.

## 12. Start van een nieuwe sessie

Lees eerst de actuele stand van GitHub en Home Assistant uit. Controleer welke wijzigingen al gecommit zijn, welke release gepubliceerd is en welke functionaliteit daadwerkelijk geïnstalleerd is. Zet de ontwikkeling daarna voort vanaf de bestaande situatie.
