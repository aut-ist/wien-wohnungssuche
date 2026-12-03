# Wohnungssuche Wien

Privates Tool: täglich Eigentumswohnungen scrapen, nach Lage und Heizung filtern
und auf einer teilbaren Karte (GitHub Pages, `docs/`) zeigen.

- `python run.py all` scrapt und baut die Karte. `python run.py build` baut nur.
- Kriterien: `config.json` (Preis bis 1.200.000 € seit 2026-11-11, davor 1.150.000 € ab 2026-11-01, davor 1 Mio; m², ab 3 Zimmer seit 2026-10-28; auf der Karte Auswahl 3 / 4 / 5+) und `geo/zones.geojson` (Zonen,
  erzeugt von `tools/build_zones.py`). Außerdem raus: unbefristet vermietet und
  sanierungsbedürftig oder teilsaniert, seit 2026-11-06 auch "zu modernisierende" und "unsanierte" Wohnungen (`wohnungen/zustand.py`), befristet vermietet über Ende September 2027 hinaus
  (`miete_bis` liest das Enddatum). Von 2026-10-28 bis 2026-11-17 galt: genau 3 Zimmer nur bis 700.000 € (am 2026-11-17 erst komplett weg, am selben Abend neu: genau 3 Zimmer nur bis 850.000 €, Saad; `preis_max_3_zimmer`)
  (`filter_grund`) und im 18./19. nur bis 10 min Öffis zum Gürtel (`bewerten`; bei ungefährer Lage
  grau statt raus, solange es vom Umkreis aus reichen könnte); für 4+ Zimmer gilt die Preisgrenze nicht.
  Für Wohnungen, die ab 2026-11-12 neu gefunden werden (`guertel_max_min_ab`, frühestes "erstmals" der Gruppe),
  gilt im 18./19. auch bei 4+ Zimmern: höchstens 18 min Öffis zum Gürtel (Saad, erst 15, dann 18) (`guertel_max_min`, geschätzte Zeit wie in
  der Karte angezeigt). Die schon bekannten bleiben, wie sie sind (Saad: "Lass alle, die wir jetzt haben, drinnen,
  der Cut-off ist für die Zukunft"). Ist bei einer neuen nur der Bezirk bekannt, ist sie grau, bis die Adresse
  recherchiert ist (der Bezirkspunkt sagt nichts über die Gürtelzeit). Ausnahmen nur auf Saads Wort:
  review `{"guertel": {"ok": true}}` (2026-11-12: Seleskowitschgasse 2, 3 Zimmer, 14 min, Nest); 2026-11-24: Grinzinger Straße 34 „Haus im Haus“, 5 Zi, 22 min).
  Genauso für die Zonen: review `{"zone": {"ok": true}}` lässt eine Wohnung außerhalb der Zonen drin (2026-11-15: 3SI-Neubau
  Obere Donaustraße 23 zwischen Augarten und Donaukanal, beide 107,81-m²-Wohnungen; Saad wollte das Projekt zurück, als NEU).
  Und für die 3-Zimmer-Preisgrenze (`preis_max_3_zimmer`): review `{"preisregel": {"ok": true}}` (2026-11-22: Maison Währing,
  Staudgasse 40 Top 17, 3 Zi, 78,86 m², DG, 853.884 €; dazu `preis.eigennutzer` 853.884, weil IMMOcontract den Anlegerpreis nennt).
  Einzug spätestens Q3 2027 (`config.json` `einzug_spaetestens`): `zustand.bezug_einschaetzen`
  liest Fertigstellung/Bezug/"Verfügbar ab" aus allen Inseraten der Gruppe (der späteste Termin
  zählt; Lift, Balkone, Energieausweis, Miete zählen nicht) und sonst das Baujahr-Feld (2027 ohne
  Monat -> Frage an die Routine); review `{"zustand": {..., "bezug_ok": true}}` hebt es auf. Die Heizung (`wohnungen/heizung.py`: Gas, kein Gas,
  unklar) schließt seit 2026-10-28 nichts mehr aus; oben gibt es den Schalter "ohne Gasheizung".
  Sonst gelten für Gaswohnungen alle Regeln wie für alle anderen.
- Laufende Kosten (Wunsch 2026-11-04): über 700 € brutto im Monat raus (`laufende_kosten_max`), auch im Nest.
  `laufende_kosten()` in run.py schätzt Betriebskosten + Rücklage + Lift (+ ausgewiesene Heizkosten) aus allen
  Portalen: Portalfeld, im Text genannte Gesamtsumme oder Betriebskosten + Rücklage aus dem Text; der höchste
  plausible Wert zählt (Portale lassen die Rücklage oft weg). Gas/Strom der eigenen Therme ist nicht dabei.
  ImmoScout24 hat bis 2026-11-04 alle Kostenposten addiert (netto + USt + brutto = zwei- bis dreifach);
  `monatliche_kosten()` nimmt jetzt "Monatliche Kosten", alte Werte ohne `monatlich_neu` zählen nicht.
  Von Hand: review `{"kosten": {"betrag": N, "begruendung": ...}}`. Ebenfalls raus (gleicher Tag):
  Versteigerung, Exekution, Insolvenz/Konkurs, Masseverwalter, Bieterverfahren (`versteigerung()`);
  review `{"versteigerung": {"ok": true}}` hebt einen Fehlalarm auf.
  Bis 2026-11-16 wurden bei willhaben die ausgewiesenen Heizkosten zusätzlich zu "monatliche Kosten" addiert, obwohl die Summe sie
  schon enthält (Sebastianplatz 4: 579 € statt 706 €); behoben, 8 Wohnungen kamen zurück (7 davon im Papierkorb).
- Adress-Recherche: höchstens `RECHERCHE_PRO_TAG` (25) pro Morgen, `data/recherche.json` ist nach
  Vorrang sortiert (Nest, dann neueste; Gaswohnungen sind ganz normale Wohnungen); Grundrisse lädt der Workflow nur für diese.
- Täglicher Ablauf: GitHub Actions scrapt (`taeglich.yml`, drei Termine ab 04:23 UTC, wer heute
  schon gescrapt hat, überspringt; Datum in `data/letzter_scrape.txt`; die GitHub-Termine fallen oft
  aus oder kommen Stunden später). Um 05:00 UTC (06:00 Wien, Winterzeit) startet eine Claude-Cloud-Routine, stößt den Scrape an, wartet bis 100 min, prüft
  `data/pending.json` und recherchiert; sie wartet mit ihrer Zusammenfassung (= Benachrichtigung)
  bis 09:15 Wiener Zeit, so will es das Paar. In der Cloud blockt der Proxy die Portale, dort nie
  scrapen; fehlt der Scrape, committet die Routine `data/anstoss.txt`, das startet den Workflow.
  Erreicht `run.py scrape` gar kein Portal, bricht er ab (Exit 2), ohne etwas zu speichern.
  derStandard (403) und FindMyHome (Timeouts) sperren GitHub-Server teilweise: `wohnungen/http.py`
  überspringt einen Host nach 2 Fehlschlägen in Folge für den Rest des Laufs (auch Nominatim), und
  nach `SCRAPE_MAX_MIN` (75) bricht jede Anfrage ab, damit der Lauf noch speichert. Nie wieder lange
  Warte-/Wiederholschleifen pro Anfrage einbauen: am 2026-10-29 lief der Scrape so in den 2-h-Abbruch.
  Ein voller Scrape dauert 40 bis 60 Minuten; pusht in der Zeit jemand, nimmt der Workflow den
  neuen Stand von main, legt nur die Scrape-Daten darüber und baut neu (kein Rebase-Konflikt).
- Seitencheck (`tools/seitencheck.py`, Playwright, iPhone-Emulation): öffnet docs/ und prüft JS-Fehler,
  Eier, Karten, geladene Bilder (< 150), DOM-Größe -> `data/seitencheck.json`. Läuft im täglichen
  Workflow (die Routine meldet Probleme ganz oben) und als eigener Workflow bei jeder Änderung an
  docs/index.html (schlägt fehl -> Mail). Vor jedem Push von docs/index.html lokal laufen lassen.
  Hintergrund: 2026-10-29 stürzte die Seite am iPhone ab, weil die Liste alle Karten mit je 12
  Fotos auf einmal baute; jetzt 30 Karten pro Schritt (`listeRendern`), Fotos erst beim Wischen.
- Was die Automatik nicht eindeutig beurteilen kann, steht in `data/pending.json`.
  Das prüft Claude nach `REVIEW.md` und trägt es mit `python run.py review-file` ein.
- `data/listings.json` ist der Zustand (alle Inserate), `data/reviews.json` die
  Prüfergebnisse. Beides wird committet.
- Nur Python-Standardbibliothek, damit es überall ohne Installation läuft.
- Portale: ein Modul pro Portal in `wohnungen/` (Schnittstelle: `wohnungen/QUELLEN.md`,
  Liste: `wohnungen/quellen.py`). `python run.py scrape --quellen wh,is` scrapt nur einzelne.
  Nicht machbar (Stand 2026-10): immowelt (DataDome), RE/MAX (Cloudflare), wohnnet
  (Immobilienbereich liefert Fehlerseite), immmo (spiegelt nur andere Portale), EHL/Otto.
- Öffi-Zeit zum Gürtel (18./19. Bezirk): `tools/oeffi_zeiten.py` rechnet aus dem GTFS-Fahrplan der
  Wiener Linien die mittlere Zeit je Haltestelle bis zu einer U6-Station am Gürtel ->
  `geo/guertel_zeiten.json`; `guertel_zeit()` in run.py addiert den Fußweg. Neu rechnen, wenn
  sich Fahrpläne ändern (z. B. zum Fahrplanwechsel im Dezember).
- Versetzte Punkte: willhaben-Detailseiten nennen `POSITION_RADIUS_METERS` (oft 250–270 m), dann
  liegt das Haus nur irgendwo in diesem Umkreis (`lage_radius`; ImmoScout24 übernimmt denselben
  Punkt). So ein Inserat ist "Lage ungefähr", raus, wenn der Punkt selbst außerhalb liegt (die
  Zonen gelten streng, Toleranz 50 m für Ungenauigkeit der Zeichnung), grau mit Lage-Frage, wenn
  der Umkreis eine Zonengrenze schneidet (`geo.pruefe_umkreis`). Die blauen Zonen werden auf der
  Karte nur nicht angezeigt (Wunsch), sie gelten aber. Umgekehrt bei der roten Zone im 9.
  (Lichtental-Nord, Westgrenze Liechtensteinstraße): bei unsicherer Lage (versetzter Punkt, nur
  Straße, ungefähre Prüfung) nur raus, wenn der ganze Umkreis darin liegt, sonst grau
  (`rot_vielleicht_draussen` in run.py) – im Zweifel bleibt die Wohnung. Seit 2026-10-29 gibt es
  eine zweite rote Zone im 19. (Heiligenstadt): alles östlich der Straßenbahn 37 (Nußdorfer Straße,
  Döblinger Hauptstraße, Hohe Warte bis zur Schleife) bis zum Donaukanal, vom Gürtel bis zur Kante
  Hohe-Warte-Schleife – Bahnhof Heiligenstadt. Punkte der Straßenbahn aus geo/oeffis.geojson, Ost-
  und Südrand ist die Bezirksgrenze (`zuschneiden: "genau"` in tools/build_zones.py, braucht shapely);
  es gilt dieselbe Im-Zweifel-drin-Regel.
- Seit 2026-11-01 kommt auch ein Teil des 3. Bezirks in Frage (blaue Zone `landstrasse`, gilt streng wie
  die im 1./2.): Wienfluss bis Donaukanal (Bezirksgrenze, genau zugeschnitten), im Süden der Rennweg
  (Schwarzenbergplatz bis St. Marx), im Osten Saads Handlinie vom Donaukanal beim Kunst Haus Wien über
  U3 Kardinal-Nagl-Platz zum Rennweg (Weißgerberlände und Erdberg sind draußen). 1030 wird auf allen
  Portalen gescrapt; Inserate nur mit "3. Bezirk" sind grau mit Lage-Frage wie im 1./2.
  Seit 2026-11-01 abends zusätzlich nur, was zu Fuß höchstens 700 m von U Landstraße oder U Rochusgasse
  liegt (Saad: max. 10 min; tools/fussweg_zone.py, OSM-Fußweg-Routing -> geo/fussweg_landstrasse.geojson,
  build_zones schneidet die Zone damit), dazu eine rote Zone nach Saads Umriss (Weißgerberviertel vom Donaukanal
  bis Lorbeergasse, Hetzgasse/Löwengasse bis unters Hundertwasserhaus). Sie gilt streng (`streng`: auch
  ungefähre Lagen darin sind raus, nicht "im Zweifel drin" wie im 9./19.). Seit 2026-11-11 werden keine roten Zonen
  mehr auf der Karte gezeichnet (Wunsch), sie gelten aber alle weiter.
- Gemeindebau (Wunsch 2026-11-11, "nicht neben Sozialbauten"): liegt eine Wohnung mit genauer Lage höchstens
  `gemeindebau_min_m` (30 m: Nachbarhaus oder direkt gegenüber) vom Umriss eines Gemeindebaus, ist sie raus (Filter, wie
  zu hohe Kosten). Daten: geo/gemeindebauten.geojson aus `tools/fetch_gemeindebauten.py` (GEMBAUTENFLOGD), Prüfung
  `geo.gemeindebau_naehe` (nur Standardbibliothek). Ungefähre Lagen werden nicht geprüft; Nest und Brutkasten bleiben
  unangetastet (Saad); review `{"gemeindebau": {"ok": true}}` hebt einen Fehlalarm auf. Bei 30 m flogen am ersten Tag
  16 Inserate raus; bei 100 m wäre es die Hälfte der Karte gewesen (Gemeindebauten stehen fast überall).
  Seit 2026-11-16 AUS (Saad: „ignoriere in Zukunft diese Gemeindebau-Regel“): `gemeindebau_min_m` = 0 in config.json; dadurch kamen
  23 Wohnungen zurück, 14 davon liegen im Papierkorb und bleiben weg. Code und Daten bleiben, aber nicht wieder einschalten.
- Seit 2026-11-11 auch ein Stück Hernals (17., `mit_zonen`, Zone `hernals` in tools/build_zones.py, ohne Toleranzrand):
  Dreieck Kalvarienberggasse (Westseite nicht) / 18er-Grenze / Jörgerstraße (Jörgerstraße selbst nicht; Saad: nachts
  unangenehm). Grundlage: Gebäudedaten der Stadt (GEBAEUDEINFOOGD fast nur Gründerzeit, GEMBAUTENFLOGD kaum Gemeindebau),
  westlich der Kalvarienberggasse gemischter. Öffis: 9 (Blumengasse), 43/2 (Jörgerstraße), U6 Alser Straße/Michelbeuern
  ca. 600 m. Seitdem hat geo/bezirke.geojson auch den 17. (tools/fetch_bezirke.py); alle Portale scrapen 1170.
  Am selben Abend verkleinert (Saad: Kinder sollen nicht im 17. in die Schule): nur noch, wo zu Fuß die nächste öffentliche
  Volksschule und die nächste öffentliche AHS außerhalb des 17. liegen (tools/schulweg_zone.py, Schulen aus SCHULEOGD,
  OSM-Fußwege -> geo/schulweg_hernals.geojson, build_zones schneidet; Gebiete aus mehreren Teilen werden eigene Zonen
  `hernals`, `hernals_2`). Saad: „im Zweifelsfall mit rein nehmen“, darum zählt ein Punkt noch, wenn die Schule außerhalb
  bis zu 50 m weiter ist (TOLERANZ_M; so sind LEONORA Leopold-Ernst-Gasse 10 und Leitermayergasse 4 drin). Übrig: ein Stück
  Schumanngasse-Ende/Antonigasse/Leopold-Ernst-Gasse/Leitermayergasse bis Blumengasse 1–9 (ca. 4,8 ha); der Rest des
  Dreiecks liegt klar näher an VS Rötzergasse/Kindermanngasse und GRg 17 Geblergasse. Wien hat keine Schulsprengel und keine feste km-Grenze:
  VS teilt die Bildungsdirektion bei Überbuchung nach Schulweg/Geschwistern zu, AHS reiht nach Eignung, Geschwistern, Wohnortnähe
  (relativ zu den anderen Anmeldungen). Die G-18-Dependance Wielemansgasse zählt als 18.
- Öffi-Linien auf der Karte (tools/fetch_oeffis.py, lokal laufen lassen, braucht shapely): 8., 9., 18., 19.
  und die blauen Zonen im 2. und 3. Straßenbahn/Bus/U-Bahn aus dem GTFS der Wiener Linien (aktuelle Wege, U-Bahn
  in Linienfarbe, ohne Nachtbusse und Sonderfahrpläne); OEFFLINIENOGD von data.wien.gv.at ist veraltet
  (13A, Linie 2) und liefert nur noch S-Bahn-Strecken und U-/S-Stationen. Die U5 (in Bau, bis
  Frankhplatz ab 2030, bis Hernals Mitte 2030er) ist auf Wunsch eingezeichnet, als gäbe es sie schon
  (`U5_STATIONEN`); die Öffi-Zeiten zum Gürtel rechnen ohne sie.
- Verkehrslärm auf der Karte (Wunsch 2026-11-10): Knopf "Verkehrslärm" oben links (am Handy nur Auto-Icon neben "Karte groß"), WMS von laerminfo.at (`inspire.lfrz.gv.at/000804/wms`, Ebene `2022_STRASSE_24H_ZONEN_OE`, CC BY 4.0, Quellenangabe "Datenquelle: www.laerminfo.at" Pflicht). Unter Zoom 13 (ab ca. 1:100.000) zeichnet der Dienst nur rote Linien statt Zonen, deshalb fordert `LaermKacheln` dort größere Bilder an (bis 2048 px, ab Zoom 11). Ist die Lärmkarte an, sind alle Öffis aus (`oeffisAnwenden`).
- Flüssige Karte am Handy (2026-11-10, gemessen mit Playwright, CPU-Bremse, Software-Grafik): größte Bremsen waren `filter: drop-shadow` auf den Eiern (am Handy aus), die Grundkarte (Handy-Auflösung auf 1,5 begrenzt, 3D-Gebäude-Ebene entfernt) und Dauer-Animationen (stehen still, solange die Karte bewegt wird, Klasse `karte-bewegt`). Keine neuen CSS-Filter auf Karten-Markern einbauen.
- Fläche: seit 2026-10-30 ab 75 m² (`flaeche_min`); Wohnungen, die vorher schon gefunden wurden
  (`erstmals` der Gruppe, auch über Neu-Inserate), bleiben ab 70 m² (`flaeche_min_bestand`), so wollte
  es das Paar. Der Scrape lädt Detailseiten noch ab 70 m², weil er nicht weiß, ob ein neues Inserat
  zu einer bekannten Wohnung gehört.
- Nest-Recherche: JEDE Wohnung, die ins Nest gelegt wird, wird auf ihre Lage geprüft (auch mit
  "genauen" Portal-Koordinaten: Makler setzen teils Standardpunkte, z. B. MAISON WÄHRING zeigte
  Kreuzgasse 23 statt Staudgasse 40). Neue Nest-Wohnungen meldet das
  `tools/nest_waechter.py` (läuft im Hintergrund einer Claude-Sitzung, beendet sich beim Fund).
  Genauso jede Wohnung auf der Karte (grün oder grau, nicht im Papierkorb, auch ältere, die nach einer
  Regeländerung wieder auftaucht) ohne Adresse mit Hausnummer: `run.py build` listet sie
  in `data/recherche.json`, der Workflow legt ihre Grundrisse nach `data/grundrisse/ID/`, und die
  tägliche Routine recherchiert sie (in der Cloud sind die Portalseiten gesperrt, Bauträger- und
  Maklerseiten nicht). Erledigt = Eintrag in `data/nest_geprueft.json`, auch wenn nichts gefunden wurde.
  Ziel ist die Hausnummer, möglichst auch das Top. Vorgehen: alle Portaltexte der Gruppe lesen →
  angehängte Dokumente öffnen (`dokumente` in recherche.json: Grundriss-/Exposé-PDFs, die willhaben-Makler
  anhängen; schon der Dateiname kann die Adresse nennen, 2026-11-01 "Gentzgasse_83_Top03_Einrichtung.pdf" bei
  einem Inserat ganz ohne Adresse, das die erste Recherche als "unklar" abgelegt hatte) →
  Grundrisse ansehen (siehe unten) → Bauträger bzw. Projekt herausfinden und die eigenen Webseiten
  von Bauträger und Makler mit der Projektseite bzw. dem Exposé suchen: dort stehen meist Straße mit Hausnummer und eine
  Einheitenliste (Top, Zimmer, m², Preis), an der man die Wohnung eindeutig erkennt. Das ist
  verlässlicher als Portaladressen: Bei der ESTINA-Gartenwohnung nannten willhaben und
  ImmoScout24 beide Krottenbachstraße 105, laut Einheitenliste ist es Krottenbachstraße 182, Top 2.7
  ("Punkt identisch" auf zwei Portalen beweist nichts) → Grundrisse: die Bilder unter den Fotos
  (`python tools/grundrisse.py ID ZIEL` speichert sie; das Schriftfeld nennt oft Projekt und
  Adresse, und gleiche Grundrisse entlarven Doppelte verschiedener Makler → review "gleich_wie")
  → Websuche nach dem Inserat und dem Projektnamen auf anderen Seiten (weekend.at, immomarktplatz,
  Firmenbuch, Pressemeldungen; oft steht dort die Adresse) → sonst rückwärts erschließen: bei
  Projekten alle Einheiten auf ImmoScout24 suchen (ohne Preisgrenze) und die zufällig versetzten
  Punkte mitteln, Schwester-Inserate desselben Hauses (gleicher Energieausweis) vergleichen, bei
  versetzten Punkten den Umkreis absuchen, Gehzeiten/Entfernungen aus dem Text mit `tools/ortung.py`
  einmessen. Ergebnis mit `run.py review ID --adresse/--lat --lon --sicherheit` für alle IDs der
  Gruppe eintragen, in `data/nest_geprueft.json` vermerken, bauen, pushen, Wächter neu starten.
- Neue Wohnungen immer recherchieren (Saad 2026-11-13: "für die neuen Wohnungen ordentlichen Research immer"): ab
  `RECHERCHE_ALLE_AB` kommt jede neue Wohnung einmal in data/recherche.json, auch wenn das Portal eine Hausnummer nennt
  (`portaladresse_pruefen: true` = bestätigen oder korrigieren). Bewährt am 2026-11-12 (12 von 15 Nest-Adressen gefunden):
  Exposé-PDFs auf Makler-Seiten (Kuhn: "Salierigasse 1/4+5"), Energieausweis-PDFs (storage.justimmo.at nennt "Straße Nr - Top X",
  auch die eines anderen Maklers für dieselbe Wohnung), große derStandard-Fotos (Straßenschild + Hausnummer lesbar),
  dieselbe Wohnung bei anderen Maklern (immomarktplatz, ir.at, weekend.at; gleiche Fotos/Grundrisse/Energieausweis),
  Stadt-Wien-WFS (data.wien.gv.at: ADRESSENOGD, FMZKBKMOGD-Umrisse gegen Grundrissmaße, GEBAEUDEINFOOGD Baujahr,
  STRASSENGRAPHOGD für "Sackgasse"), Orthofoto (mapsneu.wien.gv.at bmaporthofoto30cm) gegen Fensterblick und Dachform,
  Nordpfeil im Grundriss + Straßenachse, Wikimedia-Commons-Fotos der Nachbarhäuser. "genau" nur mit Beleg (Dokument oder
  eindeutiges Foto), sonst "ungefaehr" mit Gegenproben; nie raten.
  Deep Research 2026-11-28 (4 von 4 Häusern gefunden, 3 frühere "ungefähr" waren FALSCH): PDFs immer mit der ganzen Seite
  rendern (PyMuPDF `page.get_pixmap(clip=page.mediabox)` bzw. CropBox ignorieren): das Schriftfeld "Breitenfelder Gasse 3 /
  Tür 11" lag außerhalb des sichtbaren Ausschnitts; GEBAEUDEINFOOGD-Baujahre können falsch sein (Graf-Starhemberg-Gasse 27
  ist ein Nachkriegsbau, als Gründerzeit geführt), darum jede Hausnummer auf einem Fassadenfoto mit Google Street View
  vergleichen (Portal, Nummernschild, Nachbarhäuser; so wurde es Johann-Strauß-Gasse 27); alte, gelöschte Inserate derselben
  Wohnung im Internet-Archiv (web.archive.org) suchen: deren Kartenpunkt war exakt (Lambrechtgasse 16 statt 10);
  derStandard-Privatinserate hängen oft Einreichpläne an; 360°-Touren (Ogulo: api.ogulo.com/tour/viewer?short_code=… ->
  tour.json auf S3) liefern Panoramen: Höhenwinkel eines bekannten Turms (AKH ~127 m über Wiener Null, FMZKBKMOGD-Höhen)
  ergibt den Abstand, der Fensterblick die Straße gegenüber (Schumanngasse 16: Sichtziegelfassade + Lutherkirche).
  Doppelte weggeworfener Wohnungen: "gleich_wie" auch auf ein seit Wochen offline Inserat setzen (wird als frühere Nummer
  mitgeführt, der Papierkorb gilt weiter); bei Nest-Wohnungen nicht: dort hat das Paar bewusst eine Kopie weggeworfen.
- Bis zum Haus, jedes Mal (Saad 2026-11-24, genervt: "warum muss ich das immer wieder schreiben?"): Ergebnis der Recherche ist
  IMMER ein Haus mit Hausnummer und dessen Koordinaten, "genau" mit Beleg, sonst "ungefaehr" mit dem wahrscheinlichsten Haus; nur
  Straße oder selbst geschätzte Koordinaten zählen nicht. Ursache am 2026-11-24: die Cloud-Routine (lief auf Sonnet) erreicht
  data.wien.gv.at/Overpass nicht (403), schrieb Koordinaten "aus eigenem Wissen" (Gymnasiumstraße 2 km daneben) und wartete dann
  2,5 h auf 09:15. Seitdem: `run.py build` legt je Eintrag in recherche.json `kandidaten` an (alle Häuser im Suchkreis
  `kandidaten_radius_m` um `portalpunkt` bzw. `punkt`, aus GEBAEUDEINFOOGD: Adresse, Bezirk, Bauzeit, Geschoße, Nutzung,
  Architekt; Zwischenspeicher `data/haus_kandidaten.json`, den der GitHub-Lauf füllt und committet), die Routine läuft auf Opus,
  muss die Zeit bis 09:15 für die Recherche nutzen und jedes Ergebnis auf ein Haus bringen. Beispiel: "Gymnasiumstraße/
  Hasenauerstraße, Eckhaus, 1180" = Gymnasiumstraße 61 (die Nordecke ist schon 1190). GEBAEUDEINFOOGD hat für Häuser nach
  1945 nur "nach 1945", kein Baujahr.
  Regelcheck im Code: `run.py build` schreibt `data/regelcheck.json` (`ohne_haus`: neue sichtbare Wohnungen ohne Hausnummer oder
  ohne Street-View-Punkt) und loggt "⚠️ Adressen: ..."; die Routine (Schritt 8b) recherchiert diese zuerst und meldet Reste ganz oben.
  In jeder Claude-Sitzung nach dem build dieselbe Datei prüfen und abarbeiten, bevor etwas als fertig gilt.
  Kontrolle 2026-11-27 (Saad: „richtig grottig“; ein unabhängiger Kontroll-Agent fand Verstöße bei 7 von 8 neuen Wohnungen):
  seitdem (1) `review-file`/`review` lehnen eine Lage „genau“/„ungefaehr“ ohne lat/lon oder ohne Hausnummer ab (Wassergasse 34 war
  gefunden, aber ohne Koordinaten eingetragen und vom build still verworfen); (2) „unklar“ in nest_geprueft schließt den Fall nicht
  mehr, er bleibt hinten in recherche.json mit `frueher`; (3) der Regelcheck zählt auch Wohnungen, die erst seit RECHERCHE_ALLE_AB
  sichtbar sind (sichtbar_seit), prüft Grundrisse auch am ersten Tag und meldet „vermutlich weggeworfen: gleich wie <id>“, wenn eine
  sichtbare neue Wohnung einem online weggeworfenen Inserat gleicht (Makler, PLZ, Zimmer, m² ±1,5, HWB ±5 % bzw. Preis ±3 %;
  Gersthofer Straße 11 und The Pearl Top 24 kamen so als NEU zurück); (4) die Routine startet am Ende (Schritt 8c) einen frischen
  Kontroll-Agenten (Agent-Werkzeug), der alle sichtbaren neuen und Nest-Wohnungen gegen alle Regeln prüft, und behebt jeden Fund;
  (5) `tools/grundrisse.py --zeichnen` stürzte an Wohnungen ohne Plan ab (KeyError), jetzt lädt es dort die Fotos zum Schätzen.
  Größte Ursache bleibt das Netz der Cloud-Umgebung: Portale, Maklerseiten, data.wien.gv.at, OSM gesperrt.
- Neubauprojekte direkt bei Bauträgern (Wunsch 2026-11-09): `wohnungen/bautraeger.py` liest täglich die Einheitenlisten aus
  `data/bautraeger_projekte.json` (Tabellen, data-Attribute, RIWOG-JSON) und die 3SI-Übersicht; nur freie Wohnungen mit Preis, kein Büro,
  nichts Vermietetes. Saad will keine Dubletten: `_bautraeger_einsortieren` in run.py ordnet jede Einheit über m² und Preis (dazu Straße,
  Projektname oder Nähe) der bekannten Wohnung zu, auch alten Nummern im Papierkorb/Nest; neu auf der Karte ist nur, was kein Portal hat.
  Die Routine sucht montags neue Projekte (REVIEW.md). Allgemeine Google-Suchen bringen nur Portale, Projektname + Adresse + "Projekt Wohnungen"
  findet die Projektseiten. EHL (größter Anbieter hier, Liste nur per JavaScript, kein Bot-Schutz): `tools/ehl_einheiten.py` liest sie im Workflow vor dem Scrape mit Playwright nach `data/ehl_einheiten.json`. Nicht auslesbar (data/bautraeger_offen.json): Raiffeisen WohnBau (Preis nur auf Detailseiten), Tom Krauss, einzelne kleine Seiten.
- Schwester-Inserate automatisch (seit 2026-10-30, `gleiches_haus` in run.py): hat ein Inserat ohne
  Hausnummer denselben Makler und Energieausweis (HWB + fGEE) wie ein Inserat mit Hausnummer, oder
  mindestens zwei gleiche willhaben-Fotodateien, übernimmt `build` dessen Adresse (Top nach "/" weg),
  wenn alle Treffer dasselbe Haus nennen. Anlass: Lind "Idealer Grundriss…" (Währinger Straße 168,
  Top 39 + Nachbarwohnung) hatte die Routine nur als "Währinger Straße" eingetragen. Grundrisse:
  `tools/grundrisse.py` erkennt auch farbige Pläne (schwarze Mauern + große einfarbige Flächen);
  vorher fand es sie nicht, und die Routine schrieb "keine Grundrisse".
- Fotos (Wunsch 2026-11-06): alle Fotos aller Portale, gleiche nur einmal, Grundriss als zweites Foto.
  Die Suche liefert bei ImmoScout24/FindMyHome/sREAL/Raiffeisen nur 1-4 Vorschaubilder und hat bis 2026-11-06
  die Fotos der Detailseite jeden Morgen überschrieben; jetzt bleibt die längere Liste. `tools/bild_hashes.py`
  (pillow, im Workflow) speichert je Foto-URL Fingerabdruck und Grundriss-Wert in `data/bild_hashes.json`;
  `_bilder_der_gruppe` in run.py wirft Fotos mit <= 6 von 64 Bits Unterschied als doppelt raus,
  `_grundriss_nach_vorne` stellt seit 2026-11-17 ALLE Grundrisse (Wert >= 0,6, bester zuerst) direkt hinter das erste Foto, dann erst die übrigen Fotos (Saad; vorher nur den besten an Stelle 2). Grundlage ist `data/grundriss_klassen.json` (angesehene Bilder: plan/kein/haesslich), weil der Grundriss-Wert Lagepläne, Logos und Badfotos mit 0,8-0,9 bewertet; ohne Eintrag nur der beste Kandidat wie früher. Ohne Fingerabdrücke:
  je Makler nur das Inserat mit den meisten Fotos.
- Neu gezeichnete Grundrisse (Wunsch 2026-11-06): gibt es für eine Nest- oder neue Wohnung nur abfotografierte,
  technische oder bekritzelte Pläne, zeichnet Claude sie neu: `data/grundriss_plaene/ID.json` (Räume in Metern,
  Format in `wohnungen/grundriss_svg.py`) -> `run.py build` zeichnet `docs/grundrisse/ID.svg`, zeigt es als
  zweites Foto und schiebt die Originale (`ersetzt`, auch dieselben Bilder anderer Portale) ans Ende.
  Schöne fertige Pläne, die nicht unter den Inseratsfotos sind (z. B. aus einem angehängten PDF): Bild nach `docs/grundrisse/`,
  Eintrag in `data/grundriss_bilder.json` (`{"ID": {"ids": [...], "bild": "ID.jpg"}}`), dann ebenfalls zweites Foto.
  Wer noch dran ist: `data/grundriss_offen.json` (build), Bilder groß in `data/grundrisse_zeichnen/ID/`
  (`tools/grundrisse.py --zeichnen` im Workflow), erledigt in `data/grundriss_geprueft.json`; Ablauf für die
  Routine in REVIEW.md. Vorschau als PNG: `python tools/grundriss_zeichnen.py ID --png datei.png`.
  Seit 2026-11-22 (Saad) steht in jedem gezeichneten Plan außen an der Seite, wo Straße und Innenhof liegen (`seiten` im JSON);
  mehrere zusammen angebotene Wohnungen (spiegelverkehrte Nachbarwohnung) werden nebeneinander gezeichnet.
- Google-Maps-Link: geprüfte Adresse, sonst der Punkt ("ungefähr"), nie nur der Bezirk. Seit 2026-11-21 gibt es Street View auch bei ungefährer Lage, wenn
  ein bestimmtes Haus (Hausnummer) geschätzt ist (Link „Street View (ungefähr)“); die Maps-Suche bekommt die Adresse ohne Top. Street View
  startet am nächsten Straßenpunkt vor dem Haus mit Blick aufs Haus (`strassenblick` in
  wohnungen/geocode.py, Cache `data/strassenblick_cache.json`); am Hauspunkt selbst zeigt Google
  oft Nutzerfotos aus Höfen statt der Straßenansicht.
- Preis für Eigennutzer: manche Inserate zeigen den Anlegerpreis netto (ohne 20 % USt). Das Paar
  zieht selbst ein, also zählt der Eigennutzerpreis (Filter und Anzeige): `eigennutzer_preis()` in
  run.py liest ihn aus dem Text ("Eigennutzerpreis: € …", "… für Endnutzer"), sonst Anlegerpreis
  + 20 % und Frage `preis` an die Routine; von Hand per review `{"preis": {"eigennutzer": N}}`.
- Online-Status: Nest-Wohnungen werden beim Scrape einzeln aufgerufen (`online_pruefen`), auch
  wenn die Suche sie nicht zeigt. Verschwundene Inserate bleiben 14 Tage in der Liste, ausgegraut
  ("nicht mehr online"), aber nicht auf der Karte. Neu inserierte Wohnungen (gleicher Makler,
  Portal, m², Zimmer, Stock, HWB; ohne HWB auf beiden Seiten derselbe Titel; `neu_inseriert`) übernehmen Verlauf, Nest und Prüfungen der alten Nummer,
  Zusätzlich hängt `build` verschwundene Nummern aus dem Nest-Archiv (preisverlauf.json) an die Gruppe, wenn alle
  noch online stehenden Nummern des Archiv-Eintrags in dieser Gruppe sind (2026-11-15: FPF-Gartenwohnung verlor sonst das Nest-Ei),
  und hängt verschwundene Papierkorb-/Nest-Inserate an ihre Kopie auf einem anderen Portal (`_gleiche_kopie`: gleicher Makler,
  Titelanfang, PLZ, Zimmer, m², Preis, HWB; 2026-11-15 kamen so 11 weggeworfene Wohnungen über derStandard zurück, weil willhaben/
  ImmoScout sie seit der 75-m²-Grenze nicht mehr laden). Liegen Nummern einer Wohnung im Nest und im Papierkorb, zählt auf der
  Seite die jüngere Entscheidung (`imPapierkorb`),
  auch wenn die alte schon Wochen weg ist (bis sie gelöscht wird; Rausgeworfenes bleibt dafür ein Jahr in
  listings.json).
- Papierkorb und Neu-Inserate (Wunsch 2026-10-30): wer eine ausgegraute ("nicht mehr online") Wohnung
  rauswirft und sie taucht wieder auf, sieht sie wieder, als NEU ab dem Tag der Rückkehr; wer eine
  online stehende rauswirft, sieht dieselbe Wohnung auch neu inseriert nicht mehr. `build` merkt sich
  in `data/papierkorb_status.json` pro Eintrag (Zeitstempel), ob die Wohnung auf der zuletzt gebauten
  Karte ausgegraut war, und gibt wieder Aufgetauchten `korb_frei` (id -> Zeitstempel) und `neu_seit`
  mit; die Seite ignoriert genau diese Einträge. Erneut rausgeworfen = neuer Zeitstempel = weg.
- Preisverlauf: jedes Inserat merkt sich Preisänderungen (`preis_historie`), die Gruppe führt sie
  über alle Portale zusammen (`preisverlauf`, dazu `online_seit` = frühestes Inseratsdatum). Für
  Nest-Wohnungen hält `data/preisverlauf.json` den Verlauf und den letzten Stand fest, auch über
  Neu-Inserate hinweg; verschwindet das Inserat, bleibt die Wohnung grau "nicht mehr online" sichtbar.
- Duplikate: `gruppieren()` in run.py führt dieselbe Wohnung über Portale zu einem Punkt
  zusammen (Preis ±1,5 %, Fläche ±1,5 m², pro Portal nur ein Inserat). Anderer Energieausweis
  (HWB > 5 % Abweichung) oder anderes Baujahr heißt anderes Haus: nie zusammenführen.
  Von Hand: review "gleich_wie" (Saad 2026-11-12: Währinger Gürtel 79 Top 13, Immolwin 141 m² und Wohnkader
  "ca. 150 m²" ohne Energieausweis-Werte, gleiche Räume auf den Fotos). Review-Eckdaten füllen sonst nur Lücken;
  mit `"vorrang": true` ersetzen sie Fläche/Zimmer der Portale (dort 141 m² laut Grundriss und Vorschreibung).
- "Neu" auf der Karte zählt ab dem ersten Tag, an dem eine Wohnung auf der Karte steht
  (`data/sichtbar_seit.json`), nicht ab dem ersten Fund; so sind auch Wohnungen neu, die erst nach
  einer Regeländerung passen ("NEU" nur in der Liste). Karte: grünes Ei für alles, was in Frage
  kommt, hell-oranges Ei mit Gasheizung (bewusst blasser als das goldorange Nest-Ei; blass = schon angeschaut, gestrichelt = Lage ungefähr),
  goldenes Ei = im Nest, goldorange = im Nest mit Gasheizung; keine passt/unklar/raus- und keine
  Neu-Markierung auf der Karte (Wunsch).
- Kärtchen in der Liste (Wunsch 2026-11-13): erster Tipp aufs Kärtchen fliegt die Karte sanft zur Wohnung
  (`vorwaehlen`, Zoom 15, nicht zu nah, damit man beim Hinzoomen sieht, wo sie liegt), Ei und Kärtchen leuchten; zweiter Tipp aufs
  Kärtchen oder aufs Ei öffnet die Ansicht. Ein Tipp aufs Foto zählt genauso (Saad), Wischen durch die Fotos nicht. Seit 2026-11-22 auch
  auf der Karte: erster Tipp aufs Ei zentriert die Wohnung und zeigt die Fußwege zu den Öffis (liegt sie schon im Blick, nur sanft
  zentrieren, sonst hinfliegen), zweiter Tipp aufs Ei oder aufs Kärtchen öffnet sie. Nie herauszoomen (vorwaehlen/oeffne halten mindestens die
  aktuelle Zoomstufe). Das angetippte Ei markiert sein Kärtchen in der Liste (oranger Rahmen) und scrollt die Liste dorthin. Sind die
  Details schon offen (Computer), öffnet ein Ei direkt seine Wohnung. Öffis zu Fuß: eine weiter entfernte Haltestelle nur, wenn dort
  eine Linie fährt, die näher noch nicht vorkam; während des Zoomens sind Fußwege und Haltestellen-Beschriftungen ausgeblendet, am
  Handy ist die Beschriftung kurz („3′ 40 41“). Vorschaubild beim Drüberfahren: erstes Foto der Wohnung (willhaben-„bild“ war
  2026-11 doppelt zusammengesetzt, `_bild_url` in wohnungen/willhaben.py).
- Brutkasten (Wunsch 2026-11-07): Nestle, die das Paar besichtigen will. Tab "🐣 Brutkasten" statt des
  Papierkorb-Tabs (Papierkorb jetzt als Link unter der Liste), 🐣-Knopf auf Karten und in den Details, auf der
  Karte ein leuchtendes Küken. Gespeichert im Nest-Eintrag (`gemerkt[id] = "fav <Zeitstempel>"`), weil die
  Firebase-Regeln nur gemerkt/papierkorb/gesehen erlauben. Eine Wohnung ist entweder im Nest oder im Brutkasten (Wunsch 2026-11-08):
  im Brutkasten steht sie nicht in der Nest-Liste, 🐣 oder 🥚 legt sie zurück ins Nest; für Scrape und Recherche zählt sie weiter wie eine Nest-Wohnung.
  Die Gast-Ansicht (`?nest`, nichts änderbar) zeigt seit 2026-11-08 nur den Brutkasten, keine Nest-Wohnungen.
  `?tante` (2026-11-22, für die Tante): gleiche Nur-Ansehen-Ansicht, aber Nest UND Brutkasten in zwei Tabs (Küken = Brutkasten,
  goldenes Ei = Nest).
  Teilen (2026-11-18): Knopf "↗ Teilen" in jeder Wohnung -> Link `?nest&w=ID` (Gast sieht nur diese eine Wohnung,
  geöffnet, nichts änderbar); im Brutkasten-Tab "↗ Brutkasten teilen" -> `?nest`. iPhone: Teilen-Menü, sonst Link kopieren.
- Merken, Papierkorb und "angesehen" sind gemeinsam für alle Besucher: Firebase Realtime
  Database, Adresse in `docs/einstellungen.json`, Regeln in `tools/firebase-regeln.json`.
  Der tägliche Workflow sichert den Stand nach `data/markierungen.json`. Wiederherstellen:
  `curl -X PUT -d @data/markierungen.json <firebase-url>/markierungen.json` (dafür kurz
  `.write` auf `markierungen` erlauben).
- Ideen-Grätzl (2026-11-15): kurz gab es auf der Karte einen Knopf „💡 Ideen“ mit 13 Vorschlägen außerhalb der Suchgebiete; Saad hat
  daraus Botschaftsviertel und Freihausviertel als Zonen übernommen und die Ideen-Ansicht danach verworfen (Code, Daten und Tool entfernt).
- Seit 2026-11-22 (Saad) zeichnet tools/fetch_oeffis.py jede Linie, die durch unsere Gebiete fährt oder von einer Wohnung in 10 min
  zu Fuß erreichbar ist (oeffis_nah), ganz bis zur Endstation (nur an der Stadtgrenze abgeschnitten).
- Öffis auf der Karte (Saad 2026-11-15, am Handy sonst „scheußlich unübersichtlich“): in der Übersicht nur U-Bahn und S-Bahn,
  Straßenbahn ab Zoom 14, Bus seit 2026-11-22 auch ab 14 und gleich kräftig wie die Straßenbahn, nur gestrichelt (Saad), Stationen ab 14. 
- Seit 2026-11-15 (Saad, „großzügige Grenzen“) zwei weitere blaue Zonen: Botschaftsviertel im 3. (Rennweg bis Beatrixgasse,
  Ungargasse bis Heumarkt, ergänzt die Fußweg-Zone um den Rochusmarkt nach Westen) und Freihausviertel/Wieden-Nord im 4. (alles
  nördlich ca. 48,192°, Höhe Mühlgasse/Rainergasse/Südrand Theresianum, inkl. Belvedere-Westseite). Dafür wird 1040 auf allen Portalen
  gescrapt (config `mit_zonen`, Slugs in den Portal-Modulen, FindMyHome-Bezirk 103), geo/bezirke.geojson hat den 4., Inserate nur mit
  „4. Bezirk“ sind grau mit Lage-Frage wie im 1./2./3. Beide Gebiete kamen aus den Ideen-Grätzln.
- Kartendetails (2026-11-15, Saad: Infos der neuen Wohnungen unvollständig): Stockwerk kommt, wenn kein Portal es als Feld liefert, aus
  „Stockwerk: …“/„Etage: …“ im Text (`_stockwerk_aus_text`); review `eckdaten` kann jetzt auch `stockwerk`, `baujahr`, `zustand` setzen
  (Recherche-Wissen, z. B. „Dachgeschoß (Maisonette)“, „Gründerzeit (Inserat sagt 1957)“). Street View: der 150-pro-Lauf-Deckel zählte
  bis dahin auch Punkte aus dem Zwischenspeicher mit, dadurch bekamen neue Wohnungen nach den ersten 150 keinen Link.
- Wieden nach Saads Zeichnung (2026-11-15 abends, ersetzt die Linie bei 48,192°): Zone `wieden` in tools/build_zones.py, aus einem
  Google-Maps-Screenshot über fünf Bezugspunkte entzerrt (Restfehler < 20 m), ohne `nur_in_bezirk` (gilt im 4. und den Streifen im 1., 3., 5.).
  Dafür wird 1050 auf allen Portalen gescrapt (FindMyHome-Bezirk 104); im 5. zählt nur dieser Streifen, Inserate nur mit
  „5. Bezirk“ sind deshalb raus (nicht grau wie im 1./2./3./4.).
- Saads zweite Zeichnung (2026-11-16, „nimm die Gegend allgemein noch weiter auf“): Zone `wieden` jetzt Ring/Babenbergerstraße –
  Mariahilfer Straße bis Höhe Stiftgasse – Wienzeile/Pilgramgasse – Margaretenstraße – Nikolsdorf – Weyringergasse – Quartier Belvedere –
  Belvedere-Ostseite (erste Häuser im Fasanviertel) – Rennweg, 100 m Rand, mit der alten Zone vereinigt (341 ha). Dafür wird 1060 auf allen
  Portalen gescrapt (FindMyHome-Bezirk 105); „nur 6. Bezirk“ ist grau (nicht raus wie im 5.).
- S-Bahn (2026-11-16, Saad: „vom Hauptbahnhof ist man mit der S-Bahn schnell in Mitte“): tools/fetch_oeffis.py zeichnet die S-Bahn-Strecken
  in ganz Wien (an der Stadtgrenze aus BEZIRKSGRENZEOGD abgeschnitten) und die S-Bahn-Stationen: OEFFHALTESTOGD LTYP 5 bis ca. 100 m neben
  einer Strecke mit Bahnlinien in HLINIEN (HLINIEN ist abgeschnitten); Rennweg, Wien Mitte und Quartier Belvedere von Hand. Öffis
  (Straßenbahn/Bus/U-Bahn) gelten jetzt für alle blauen Zonen (`GEBIETE`).
- iPhone-Abstürze (2026-11-17, „wiederholt ein Problem“ beim Öffnen/Rauswerfen): (1) Vorschauleisten luden bis zu 60 Fotos in voller Größe,
  jetzt nur sichtbare (`thumbsLaden`), am Handy gar keine Leiste; (2) jedes Firebase-Ereignis (auch das Echo der eigenen Änderung und
  „gesehen“) baute alle Eier, Liste, Detail und Minikarte neu, jetzt nur bei echten Änderungen, „gesehen“ nur am Ei; (3) Fotos von
  Bauträger-/Makler-Seiten (3SI, WINEGG, EHL, justimmo, bis 15 MP) laufen verkleinert über images.weserv.nl (`bu()`, Fallback aufs Original);
  (4) raus-Wohnungen nur mit 1 Foto, ohne Preisverlauf in listings.json.
- Öffis zu Fuß (Saad 2026-11-22): unter „Lage“ steht für jede Wohnung auf der Karte die Liste aller Haltestellen (U-Bahn, S-Bahn,
  Straßenbahn, Bus) bis 10 min Fußweg, nächste zuerst, mit Linien (`oeffis_nah`, `oeffis_zu_fuss()` in run.py). Gehzeit echt über
  das OSM-Fußwegnetz (routing.openstreetmap.de, FOSSGIS-OSRM „foot“: eine Tabellen-Anfrage je Wohnung, Zwischenspeicher
  `data/fusswege_cache.json` je Koordinate); ohne Antwort Schätzung wie bei der Gürtelzeit (Luftlinie, 64 m/min), dann „~“ vor der Zeit.
  Je Haltestellenname zählt der nächste Steig. Daten: `geo/haltestellen.json` aus `tools/haltestellen.py` (GTFS der Wiener Linien, nur
  Linien, die an einem normalen Werktag mind. 12-mal halten, ohne Nachtbusse; S-Bahn-Stationen aus docs/geo/oeffis.geojson). Zum
  Fahrplanwechsel neu laufen lassen. Eine recherchierte Adresse (auch geschätztes Haus) rechnet die Liste beim nächsten build neu.
  Karte: beim Antippen in der Liste und beim Öffnen zeichnet die Seite die Fußwege zu diesen Haltestellen (gepunktet blau, Route
  vom selben Dienst, im Browser geladen und gemerkt) mit Beschriftung „3 min Name Linien“, auch in der kleinen Lage-Karte.
- S-Bahn-Lücken (2026-11-22): OEFFLINIENOGD hat die Stammstrecke Quartier Belvedere – Rennweg – Wien Mitte – Praterstern (Tunnel) und
  S40-Stücke bei Spittelau/vor Nußdorf nicht; `OSM_STRECKEN` in tools/fetch_oeffis.py holt sie aus OpenStreetMap (kürzester Weg über
  die Gleise). Die Stammstrecke ist 7.9.2026 bis Ende Okt. 2027 gesperrt (in OSM railway=construction); Saad will die Sperre nicht
  angezeigt haben („wir wohnen dort sehr lange“). fetch_oeffis behält S-Strecken und Stationen der bisherigen Datei (die OGD-Daten
  lieferten am 2026-11-22 plötzlich weniger, u. a. ohne Station Meidling).
- Eier (2026-11-22, Saad): kein Unterschied mehr zwischen angeschaut/nicht angeschaut (Filter, Legende, blasse Eier, Tag „scho gschaut“
  weg; Firebase merkt „gesehen“ weiter); „Lage ungefähr“ ist eine kleine weiße Fragezeichen-Plakette oben rechts am Ei (auch Gold/Küken)
  statt gestricheltem Rand. Filter ohne Status, „nur neue“, „no ned gschaut“.
- Grätzlprofile (Saad 2026-12-03): unter „Lage“ steht bei jeder Nest- und Brutkasten-Wohnung (auch in `?nest`/`?tante`) ein kurzer
  Block mit „mehr“ zum Aufklappen: Einkommen (Zählsprengel, 2023, Neubauten fehlen), Alter (Raster 250 m ums Haus, 1.1.2026),
  Herkunft (Zählbezirk), Bildung/Arbeit/Eigentum/Staatsangehörigkeiten (nur Bezirk), Wahl 2025 (Wahlsprengel), Häuser in 150 m,
  Gemeindebauten in 300 m, Parks/Schulen/Markt, Straßenlärm, Preisvergleich und ein sachliches Fazit. Ebene und Stand stehen
  immer dabei; keine Wertungen über Bevölkerungsgruppen. Knopf „🏘️ Grätzl“ auf der Karte (über dem Lärm-Knopf) zeigt die 13 Zonen,
  Antippen öffnet alle Zonenwerte. Zonen = 1 bis 8 Zählsprengel, nur getrennt, wo sie sich deutlich unterscheiden (Saad);
  Definition `ZONEN` in `tools/graetzl.py`. Das Tool (lokal, shapely + Netz, Quellen in `data/graetzl_quellen/`, nicht im Git)
  schreibt `geo/graetzl.json`; neu laufen lassen bei neuen Zonen, neuen Bezirken oder neuen Daten (Einkommen, Raster, Wahl).
  `run.py build` (`wohnungen/graetzl.py`, nur Standardbibliothek) hängt `w["graetzl"]` an: Zone per Punkt im Polygon, sonst
  Zählsprengel-Profil; Lärm von laerminfo.at (max. 40 neue Abfragen je build, `data/laerm_cache.json`); Preise live aus
  `data/listings.json`: Eigennutzerpreis/m², 40–250 m², nur Adresse/Straße, ohne eigene Wohnungen (auch Kopien bis 25 m, ±2,5 m²),
  ein Wert pro Haus, Vergleich mit gleicher Art (Erstbezug / Altbau / Nachkriegsbau, `klasse()`) im Umkreis 400 m (bis 1 km, ab 6
  Häusern). Grundbuch-Kaufpreise 2025 nur je Bezirk (`BEZIRKE` im Tool). Schreibt auch `docs/graetzl.json` für die Kartenebene.
