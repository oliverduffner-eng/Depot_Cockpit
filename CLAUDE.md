# Depot-Cockpit – Notizen für Claude

Kostenloses Vermögens-Dashboard. Soll auch für Fremde taugen: Texte auf Deutsch, kurz, neutral, ohne Werbesprache und
ohne Bezug auf ein bestimmtes Depot.

## Leitlinie: schlank bleiben (Umbau 29.12.2026)

Elf Reiter waren überladen. Seitdem gilt:

- **Fünf Reiter:** Übersicht, Bestand, Verlauf, Markt, Daten. Am Handy als Leiste unten, ab 820 px oben.
- **Nur „Daten“ nimmt Eingaben an** (hochladen, eintragen, ändern, sichern, Einstellungen). Alle anderen Reiter zeigen nur an.
  „Ändern“ in einem Detailfenster springt nach „Daten“ und öffnet dort das Formular (`goEdit()`).
- **Keine Zahl doppelt.** Übersicht = Summe, Kurve Gesamt (12 Monate), eine Aufteilung (umschaltbar Art/Depot/Währung). Mehr nicht.
- **Bestand** = eine Liste für alles, eine Zeile je Posten: Name, klein Stück und Depot, rechts Wert und G/V in %. Details erst beim Antippen.
- **Verlauf** = Gesamt, Depots, Krypto, Edelmetall. Kein Verlauf je Depot, Gold und Silber nicht getrennt. Monatsauswertung und Rechenweg eingeklappt.
- Neues erst fragen, ob es in einen bestehenden Reiter passt. Vormerken: Altersvorsorgedepot (ab 1.1.2027) als weitere Art im Bestand.

Stand vor dem Umbau: Commit `69c0668` (`git show 69c0668:site/index.html`).

## Aufbau

- `site/index.html` – das komplette Dashboard (eine Datei, kein Build). Läuft auf GitHub Pages:
  https://oliverduffner-eng.github.io/Depot_Cockpit/
  Reihenfolge im Skript: Grundfunktionen, Beispieldaten, Werte/Signale, Speichern und Kursdateien, `calc()`/`holdings()`, Ansichten
  (`vOver`, `vBestand`, `INFO` = Detailfenster, `vVerlauf`, `vErtr`, `vMarkt`), Verlauf rechnen, `vDaten`, Formulare, Parser, Import, `vImpressum`/`vDatenschutz`, Bedienung.
- Adressen: `#uebersicht`, `#bestand`, `#bestand/<art>` (aktien, etfs, krypto, edelmetall, konten, vorsorge …), `#bestand/d:<depotId>`,
  `#verlauf`, `#verlauf/ertraege`, `#markt`, `#daten`, dazu `#impressum` und `#datenschutz` (Fußzeile) und `#daten/betreiber` (Schlüssel zum Kurseholen,
  für Fremde nicht sichtbar). Alte Reiter leiten um (`OLD` in `route()`).
- `site/manifest.webmanifest`, `site/icons/` – App-Symbol (Ring mit kleinem Bullen; Alternative: Kurslinie mit Bulle) für den Home-Bildschirm. `vorschau.png` = Bild beim Teilen des Links (1200 × 630).

### Kurse (seit 30.12.2026 ohne Yahoo, für alle Besucher erlaubt)

Schlüssel für einen Wert ist überall die **ISIN**, bei Krypto `C:<Kürzel>` (`hk()`), dazu `XAU`, `XAG` (je Unze in Euro), `XAUUSD`, `XAGUSD` (in Dollar), `SPX`, `NDX`, `DAX`.

- `scripts/fetch.py` – stellt bei jedem Lauf `site/data/` zusammen: ruft `eu.py` und `coins.py` auf, holt die Wechselkurse (`fx` = EUR je Einheit, tagsüber laufend
  von CoinGecko, wenn sie höchstens 3 % vom EZB-Kurs abweichen; `fxc` = Stand um 22 Uhr an den letzten Werktagen für „zum Vortag“ in Dollar, `chgIn()`; bei Gold und Silber ist der Vortag immer der Werktag davor, `preWd()`, weil sie auch am 24. und 31.12. gehandelt werden), schreibt
  `anbieter.json` (Impressum) und kopiert den fertigen Verlauf aus `verlauf/`. `dead` = vom Handel ausgeschlossen, Wert 0. Fällt eine Quelle aus, gilt der vorige Stand von der Seite.
- `scripts/eu.py` – Kurse für alle in Deutschland gehandelten Wertpapiere nach ISIN, in Euro, Quelle Sparcero (sammelt die 15 Minuten verzögerten
  Pflichtdaten der EU-Börsen), Schlüssel im GitHub-Secret `SPARCERO_KEY`. Rund 70.000 Werte aus 78 Ländern.
  Zeilenformat der Sammeldatei: `{"ISIN":…,"prices":{Börse:{Währung:{p,t}}}}`, nur die letzten Handelstage. Ohne neuen Handel bleibt der letzte Kurs aus dem
  vorigen Stand bis zu 30 Tage stehen (`carry()`), bei Ausfall der ganze vorige Stand. Nur Börsen für Privatanleger (`DE`), kein Blockhandel (XIGG), keine Eurex.
  Schreibt `site/data/eu/<Land>.json` und in `market.json` `eu`/`euT`/`euN`, `px` (Index-ETFs) und als Kontrolle und Ersatz `metal` (Gold aus Xetra-Gold, Silber aus
  WisdomTree Physical Silver mit fallendem Anspruch, `silver_oz()`; der Silber-ETC steht oft Stunden still). Das Cockpit lädt je Land eine Datei (`loadEU()`, `EU[isin]` = [Kurs, Datum, 1 = Prozent]).
  Der sichtbare Hinweis „Data by Sparcero“ in der Fußzeile ist Bedingung, ebenso: niemals Geld für die Kurse verlangen.
  Kontrolle: Meldungen am Lauf (`say()`), Stichprobe `config/stichprobe.txt` (`check()`). Lesen ohne Protokoll:
  `gh api repos/$R/check-runs/<build-Job>/annotations`.
- `scripts/coins.py` – die 1.000 größten Coins in Euro, Quelle CoinGecko, Schlüssel im GitHub-Secret `COINGECKO_KEY` (Tarif Demo, 10.000 Abrufe im Monat,
  gebraucht rund 5.000, nicht kommerziell). Schreibt `coins`/`coinsT` in `market.json`, das Cockpit findet sie über Kürzel oder Name (`coinKey()`).
  Von hier kommen auch die laufenden Wechselkurse und der Spotpreis von Gold und Silber (`rates()`, geprüft 30.12.2026 gegen gold.de und goldpreis.de: höchstens 0,2 % daneben).
  Der Spotpreis gilt, wenn er höchstens 5 % neben dem Börsenkurs oder neben einem gedeckten Coin liegt (`METAL`: PAXG, XAUT, KAG). Der Börsenkurs allein reichte nicht: Am 31.12.2026 stieg
  Silber über Nacht um 4,4 %, der richtige Preis wurde verworfen.
  Pflicht ist der Hinweis „Data provided by CoinGecko“ mit Link (Fußzeile).
- `scripts/hist.py` – einmal je Handelstag nach 23 Uhr (`tageskurse.yml`): Tagesschlusskurse aller Werte ab 8.9.2025 von Sparcero (`/cgi/candles/`, je 100 Werte
  ein Abruf, rund 3.000 Abrufe und 80 MB), daraus Wochenreihe, letzte 90 Tage und Kennzahlen. Splits werden an Kurs **und** Umsatz erkannt (`is_split()`,
  beide Listen stehen in den Meldungen am Lauf), Ausreißer übergangen, bei neuer ISIN wird der alte Verlauf angehängt (`SUCC`, von Hand pflegen). Kennzahlen rechnen in der Heimatwährung (`HOME`, US-Aktien
  in Dollar) und stehen in Euro zum Kurs `meta.fx`; im Cockpit bringt `ind()` sie auf den heutigen Kurs, die Kurve läuft über `meta.fxd` ebenfalls in der Heimatwährung. Damit stimmt der Abstand zur 200-Tage-Linie
  mit anderen Seiten überein (geprüft gegen Yahoo: Abweichung meist unter 0,5 Punkte). Krypto: ein Jahr von CoinGecko einmal je Coin, danach schreibt das Skript fort.
  Ergebnis: Ordner `verlauf/` im Zwischenspeicher von GitHub (`actions/cache`, nicht im Repo), 4.096 kleine Dateien `h/<Fach>.json`, zusammen gut 50 MB.
  Das Cockpit lädt nur die Fächer, die es braucht (`fach()`, `loadH()`, gleiche Rechnung wie in Python). Fehlt der Zwischenspeicher, rechnet der nächste Lauf neu.
- **VIX und Indexstände:** keine frei nutzbare Quelle gefunden. Den VIX gibt Cboe für eine offene Seite nur mit Vertrag heraus (Preisliste: 300 $ im Monat), Google verbietet
  die Weitergabe seiner Kurse, FRED und Yahoo sind nur für die eigene Nutzung. Deshalb: Indizes an ETFs (`INDEX` in `eu.py`, `IDXP`), statt VIX geht die Schwankung des S&P 500 über 21 Handelstage (`vol30()`) in die Ampel ein,
  der VIX selbst ist nur eine Zeile mit Link zu Google Finance (Wunsch 30.12.2026, keine eigene Anzeige und kein Feld von Hand mehr).
  US-Indizes: Tagesbewegung vom ETF mit Währungsabsicherung (sonst verfälscht der EZB-Tageskurs die Veränderung um bis zu 0,6 Punkte), Höhe vom normalen ETF
  (`index()` in `hist.py`). Gegen den echten S&P 500 geprüft: Tagesänderung im Schnitt 0,3 Punkte daneben, Schwankung 17,9 statt 19,5 %.
- **Anleihen** stehen in Prozent vom Nennwert. `pctPos()` erkennt sie am dritten Feld im Kurs oder an Art, ISIN, Name (`isBond()`), `bondPx()` rechnet um (Nennwert je Stück 1, 100
  oder 1.000 aus dem Kaufpreis). Fremdwährung (`bondFx()`): Es bleibt beim Kurs aus der Datei. `eff().pc` = Kurs in Prozent, Stop und Ziel gelten dann auch in Prozent.
- **Nur WKN in der Datei:** `wknIsin()` bildet für deutsche Papiere die ISIN (DE000 + WKN + Prüfziffer) und übernimmt sie, wenn es einen Kurs gibt. Für ausländische Papiere
  gibt es keine freie Zuordnung, dann steht „ISIN fehlt“ unter „Daten“.
- **Alter Verlauf** (vor September 2025, aus der Yahoo-Zeit): Geräte, die das Cockpit schon bis 30.12.2026 genutzt haben, speichern ihn einmalig unter `localStorage['dc_h']`
  (`grabOld()`, `PAST`), die Sicherung nimmt ihn mit (Feld `h`). `fetch.py` reicht die Datei `data/history.json` dafür bis 31.1.2027 weiter (`OLD_UNTIL`), danach
  können `old_history()` und `grabOld()` weg. Für neue Nutzer beginnt die Kurve im September 2025.

### Abläufe auf GitHub

- `update.yml` – holt die Kurse, trägt einmal täglich `data/stand.json` ein (hält den Zeitplan aktiv) und veröffentlicht die Seite. Läuft bei jedem Push,
  auf Zuruf und nach Zeitplan (GitHub verzögert oder lässt Läufe aus). Meldet `hist.py` über `hist=alt`, dass ein Handelstag fehlt, startet er `tageskurse.yml`.
- `tageskurse.yml` – `hist.py`, danach ein Kursabruf zum Veröffentlichen. Nach einem Fehlschlag frühestens zwei Stunden später wieder.
- `takt.yml` – Taktgeber, weil GitHub die meisten geplanten Läufe auslässt (gemessen 1 bis 4 am Tag statt 32). Jeder Lauf von `update.yml` startet am Ende
  `takt.yml`; das wartet die Zeit aus der Umgebung `takt` (Settings → Environments → Wait timer, 25 Minuten, nur vom Besitzer einstellbar) und startet den nächsten Abruf:
  werktags 8–23 Uhr jeden Takt, sonst alle 3 Stunden. Ohne Wartezeit hält der Takt an (Schutz vor Endlosschleife). Test: `gh workflow run takt.yml -f test=true`.
  Achtung beim Testen: Jeder Push startet einen Abruf und damit den Timer neu.

## Design

Fest: „Lime hell“ – Anthrazit #383D46 (dunkle Felder, Text), Blaugrau #A3A8BA/#EDEFF3 (Hintergrund), Neonlime #D2FF19 als Akzent
für aktiven Reiter und die eine Hauptaktion (auf hellem Grund #5C7A00). Schrift: Space Grotesk (Überschriften, große Zahlen) + Inter,
beide liegen in `site/fonts/` (OFL). Nichts von fremden Servern laden, auch keine Google Fonts.
Eine Zeile sieht überall gleich aus: `it()`. Aufklappbares über `det()` bzw. `<details data-k>`, der Zustand bleibt beim Neuzeichnen erhalten.

## Datenschutz

Das Repo ist öffentlich. **Keine Stückzahlen, Beträge, Kontostände oder Depotnummern ins Repo.**
Bestände liegen nur im Browser (`localStorage`, Schlüssel `dc_s`). Übertragung zwischen Geräten
über „Daten → Sicherung speichern“, auf dem anderen Gerät im selben Reiter hochladen.

Demo: `?demo` an der Adresse zeigt Beispieldaten, alles bearbeitbar, aber `save()` schreibt nichts, kein GitHub-Anstoß,
kein Betreiber-Kasten. Eigene Daten im selben Browser bleiben unberührt. Ohne `?demo` sieht ein neuer Besucher dieselben
Beispieldaten (`sample`), bis er „Eigene Daten“ antippt, etwas einträgt oder eine Datei übernimmt (`ensureOwn()`).

Weitere Schlüssel im Gerät: `dc_h` (alter Verlauf), `dc_bak` (Tag der letzten Sicherung), `dc_gh`/`dc_ghT` (Betreiber), `dc_saved`. „Alle Daten löschen“ entfernt alles mit `dc_`.
Safari löscht Daten von Webseiten nach sieben Tagen ohne Nutzung, Apps auf dem Home-Bildschirm nicht. Darum der Hinweis oben im Reiter „Daten“ (`IOS`, `SAF`) und `keepData()`.

**Impressum:** Name, Anschrift und freiwillig eine E-Mail stehen nie im Repo, auch nicht in Commit-Texten oder Tests. `imprint()` in `fetch.py` schreibt sie nach `data/anbieter.json`, `who()` zeigt sie im Impressum.
Zwei Wege: das GitHub-Secret `IMPRESSUM` (hat Vorrang, von hier aus nicht erreichbar) oder die Eingabe `impressum` beim Start von `update.yml` (`gh api -X POST repos/$R/actions/workflows/update.yml/dispatches`,
Angaben mit `;` getrennt). Die Eingabe bleibt stehen: Jeder Lauf übernimmt sie von der veröffentlichten Seite (Merkmal `k`). Ändern = neu eingeben, löschen = `-` eingeben. Nie als Umgebungsvariable weiterreichen, die stünde im Protokoll.
Im Datenschutztext steht nur der Name mit Link zum Impressum (`who(1)`), weil günstige Adressdienste die Nutzung dort verbieten (z. B. Flexdienst FlexStart).
Pflicht nach § 18 Abs. 1 MStV (Name und Anschrift, sobald das Angebot nicht nur privat ist) und Art. 13 DSGVO (Kontakt). Ohne Wohnadresse gibt es zwei Wege: nur Familie und
Freunde (kein Impressum nötig) oder die c/o-Adresse eines Dienstes, der förmliche Zustellungen annimmt. Letzteres ist höchstrichterlich nicht geklärt und Sache des Einzelfalls
(Leitfaden der Medienanstalten, Stand Oktober 2026, von der LFK Baden-Württemberg verlinkt). Die LFK weist in der Regel erst hin, bevor sie ein Bußgeld verhängt. Bei neuen Diensten oder Links den Datenschutztext
in `vDatenschutz()` mit anpassen und das Datum „Stand“ ändern.

## Datenmodell im Browser (`dc_s`)

`{v:2, depots:[{id,name}], acc:[{id,name,bank,kind:'verrechnung'|'giro'|'tagesgeld'|'festgeld'|'sonst',bal,rate,d,depot}], pos:[{id,depot,name,isin,sym,cur,type,qty,cost,px,pxD,stop,target}],
watch:[{id,name,isin,sym,cur,px,pxD,entry,stop,target,fv,note}], metals:[{id,metal,name,g,n,cost}],
income:[{id,depot,d,name,isin,k:'div'|'zins'|'steuer',brutto,steuer}], other:[{id,name,cat,value,d}],
snap:[{d,f:2,v:{'D:<depotId>',G,S,'K:<kontoId>','V:<wertId>','X:K'},c:{…}}], tx:{<depotId>:{asOf,ev,sp,cf,nm,sy}},
set:{hcGold,hcSilver,mcur:'EUR'|'USD' (Gold und Silber im Reiter „Markt“),man:{USD,CHF,…,XAU,XAG}}}`

- `px`/`cur` = manueller Kurs; der Live-Kurs hat Vorrang und wird in `cur` umgerechnet (`eff()`).
- `sym` = Kürzel, nur noch für Krypto (`BTC` oder früher `BTC-EUR`). Alte Yahoo-Kürzel bei Wertpapieren stören nicht, zählen aber nicht mehr.
- `cost` = Einstand gesamt in EUR. `other.cat==='kredit'` wird vom Gesamtvermögen abgezogen.
- Konten: alles Geld auf Konten. `acc.depot` gesetzt = zählt beim Depot (`depCash()`), sonst frei (`accFree()`,
  Verlauf-Baustein `A`). Importe setzen das Verrechnungskonto des Depots (`setDepCash()`). Alte Daten (`depots[].cash`, `other` mit giro/tagesgeld)
  werden in `norm()` einmalig per `migrateAcc()` zu Konten. `other` = nur noch Bauspar, Vorsorge, Immobilie, Fahrzeug, Sonstiges, Kredit.
- `metals[].d` = Kaufdatum (für den Verlauf, optional).

## Verlauf (Reiter „Verlauf“)

- `snap`: ein Tagesstand je Tag, an dem das Cockpit mit Kursen geöffnet bzw. gespeichert wird (`takeSnap()`), Format `f:2`.
  Werte `v` und eingezahlt/Einstand `c` je Baustein: Depot `D:id` (inkl. verknüpfter Konten), Gold `G`, Silber `S`, freies Konto `K:id`, weiterer Wert `V:id`,
  `X:K` = Krypto über alle Depots (Teilmenge, zählt nicht in Gesamt/Depots). Fehlt einem Baustein ein Kurs, wird er an dem Tag nicht aufgezeichnet.
  Ältere Tagesstände ohne `f` (bis 29.12.2026) stammen aus der Einrichtung und werden ignoriert, sie enthielten Ausreißer.
- `buildSeries()`: je Baustein ein Modell (Transaktionen, Kaufdaten oder heutiger Bestand × alter Kurs), das auf die Aufzeichnungen gezogen wird
  (Faktor und Versatz je Tag, dazwischen fließend). Keine Sprünge zwischen Modell und Aufzeichnung. `cleanRec()`: erste Woche = Einrichten,
  Ausreißer bis fünf Tage und Testdepots unter zwei Wochen fallen weg. Neue Depots/Konten nach 30 Tagen Betrieb zählen erst ab ihrem ersten Tag.
  Einen falschen Tag löscht man unter „Daten → Aufgezeichnete Tage“. Gezeigt wird nur zusammengefasst (`segList()`).
- `tx[depotId]`: aus dem TR-Transaktionsexport. `ev`=[Datum, ISIN, ΔStück, ΔEinstand], `sp`=Splits [Datum, ISIN, Faktor],
  `cf`=[Datum, ΔKonto, ΔEinzahlung] (Einzahlung = CASH-Typen mit INBOUND/OUTBOUND/INPAYMENT/CARD_TRANSACTION …).
  Damit wird der Depotwert pro Woche aus Bestand × Wochenkurs (Splits zurückgerechnet) + Konto bestimmt; Einzahlungen = Netto-Zuflüsse.
- Ohne `tx`: heutiger Bestand mit alten Kursen zurückgerechnet. Edelmetall ab Kaufdatum. Weitere Werte konstant. Fehlen einem Wert nur die Kurse vor September 2025
  (neu im Depot, kein alter Verlauf gesichert), entwickelt er sich dort wie der Rest des Depots (`neu` in `modelFill()`).
- `hxPx(Schlüssel, Woche)` liefert den Wochenkurs: ab September 2025 aus `h/`, davor aus `PAST`. Ein Split seit dem Sichern wird über die gemeinsamen Wochen ausgeglichen.
- Wochenpunkte im Abstand bis 3 Tage zu einem Tagesstand entfallen. Rendite = Modified Dietz über die Zeitpunkte der Zuflüsse.

## Neue Version

Der Workflow ersetzt `__APPV__` in `index.html` durch den SHA1 der Datei und schreibt `site/version.json`. Das Cockpit prüft beim Öffnen,
beim Zurückkehren und alle 5 Min. (`checkUpdate()`) und zeigt bei Abweichung die Leiste „Neue Version ist da. Jetzt laden“
(lädt `index.html` mit `cache:'reload'` und dann neu). Wichtig für die Home-Bildschirm-App auf dem iPhone (kein Neu-laden-Knopf).

## Kurse beim Öffnen anstoßen

GitHub-Zeitpläne laufen unzuverlässig (teils 2 Läufe am Tag). Deshalb kann das Cockpit den Workflow selbst starten:
Fine-grained Token (nur dieses Repo, Actions: Read and write) liegt **nur im Gerät** unter `localStorage['dc_gh']`
(nicht in `dc_s`, nicht in Sicherungen). Beim Öffnen/Zurückkehren: sind die Kurse älter als 30 Min. und der letzte
Anstoß (`dc_ghT`) älter als 12 Min., `POST /repos/{REPO}/actions/workflows/update.yml/dispatches` (ref main),
dann `market.json` alle 20 s neu laden, bis `updated` wechselt (max. 7 Min.). Der Knopf oben rechts stößt sofort an.
401/403/404 → Hinweis, Schlüssel neu eintragen. Eintragen unter „Daten → Für den Betreiber“.

## Importe (Reiter „Daten“)

Ein Feld für alles (`#upfile` → `takeFile()`): PDF, CSV/Text und Sicherung (JSON) werden am Inhalt erkannt, Excel wird mit Hinweis abgelehnt.
Vorschau in `impBox()`. Das Ziel-Depot schlägt `guessDep()` vor (Broker-Name, sonst gleiche Positionen, sonst neues Depot).
Positionen, die in der Datei fehlen, werden genannt und ohne Haken entfernt (`goneBy()`, `imp.keep`).

- Depot-CSV (comdirect, Smartbroker+, ING u. a.): Spalten werden per Überschrift erkannt (`ROLE`-Liste), die ISIN auch mitten in einer Spalte („ISIN / WKN“).
  Listen von Buchungen (Kauf, Verkauf …) werden abgelehnt, sonst käme je Buchung eine Position heraus.
- Scalable Capital, Transaktions-CSV (`date;time;status;reference;description;assetType;type;isin;shares;price;amount;fee;tax;currency`): `parseSC()` rechnet Bestand, Einstand,
  Kontostand, Erträge und Verlauf. Nur Status `Executed`. `amount` ist brutto, Gebühr positiv, Steuer positiv (Erstattung negativ). Bei `Security transfer` und
  `Corporate action` trägt die Stückzahl das Vorzeichen, raus und wieder rein nimmt den Kaufpreis mit. Gebaut nach Beschreibungen und zwei echten Zeilen aus dem Forum von
  Portfolio Performance, **noch nicht mit einer ganzen echten Datei geprüft**, deshalb die Hinweise in der Vorschau (`imp.notes`).
- Trade-Republic-Transaktionsexport (`transaction_id`, `shares`, …): `parseTRX()` rechnet Bestand,
  Einstand (gleitender Durchschnitt inkl. Gebühren), Kontostand (Summe amount+fee+tax) und
  Dividenden/Zinsen/Steuerkorrekturen. Splits, Umtausch (MERGER/EXCHANGE) und Abschreibungen werden berücksichtigt.
- Trade-Republic-Vermögensübersicht als PDF: `readPdf()` lädt pdf.js erst bei Bedarf aus `site/vendor/pdfjs/` (3.11.174, Apache-2.0),
  `parsePdfHoldings()` liest Blöcke „<Stück> Stk. <Name> … ISIN … Aktiv <Kurs> <Datum> <Kurswert>“, Krypto-Kürzel (LNK→LINK), Cashkonto,
  prüft gegen „GESAMT“. Kein Einstand im PDF: vorhandene bleiben über ISIN/Kürzel/Name erhalten. Kontoauszug-PDF wird erkannt und abgelehnt (keine Stückzahlen).
- Edelmetall-CSV: `Metall;Bezeichnung;Gramm je Stück;Anzahl;Kaufpreis gesamt EUR;Kaufdatum` (statt Gramm auch `Unzen`).
  Ergänzen: gleicher Posten (Metall, Name, g, Anzahl) bekommt nur Datum/Kaufpreis. Die Vorlage enthält den aktuellen Bestand.
- Sicherung (JSON): „Ergänzen“ führt Depots nach Namen zusammen (`mergeIn()`), „Ersetzen“ überschreibt alles.

## Testen

In der Sandbox sind die Kursquellen und die Seite gesperrt (nur WebFetch kommt an die Seite). Die Skripte prüft man mit einem nachgebauten Dienst (`http.server`),
echte Kurse über einen Lauf auf GitHub und dessen Meldungen (Annotations). Das Cockpit am besten mit Playwright und `/usr/bin/google-chrome`: alle Anfragen abfangen
(`page.route`), `index.html`, `data/market.json`, `data/eu/…` und `data/h/…` ausliefern, Bestand per `localStorage['dc_s']` vorgeben, dann die Ansichten über
`location.hash` durchgehen (320, 390, 820 px und Desktop). Die Funktionen liegen global, `page.evaluate("calc()")` geht direkt.
Nach Umbauten Summen, Verlauf und Importe gegen die vorige Version vergleichen.

## Offen

- **Freigabe für Fremde:** Das Impressum steht seit 1.1.2027. Für Suchmaschinen bleibt die Seite gesperrt (`<meta name="robots" content="noindex">`), auch wegen der Anschrift. Nur auf Wunsch aufheben.
  Kurse: seit 30.12.2026 nur Quellen mit erlaubter Weitergabe. Rechtsgrundlage der Börsenkurse: MiFIR Art. 13, ESMA-Frage 1553. Direkt bei gettex laden geht nicht,
  deren Bedingungen verbieten die Weitergabe. GitHub Pages: höchstens 100 GB im Monat (weiche Grenze), nicht für kommerzielle Angebote.
- Import von Scalable Capital mit einer echten Datei prüfen. Consorsbank liefert nur die WKN, flatex keinen Export.
- Ab 1.2.2027: `old_history()` in `fetch.py` und `grabOld()` in `index.html` entfernen.
- Altersvorsorgedepot ab 1.1.2027 als eigene Art (Zulagen, Beiträge) sobald es Produkte und Exporte gibt.
- Dividenden und Verlauf aus Transaktionen nur für Trade Republic; Smartbroker+- und Comdirect-Umsatzimport fehlt (Beispieldateien nötig).
- Neue ISIN nach Umfirmierung oder Umtausch: Verlauf nur über die Liste `SUCC` in `hist.py`.
- Weitere Wünsche: Kauf/Verkauf buchen, Freistellungsauftrag/Steuer-Reiter, Alarm (Push/E-Mail), Kursdienst für andere Nutzer.
- Actions laufen noch auf Node-20-Versionen (nur Warnungen).
