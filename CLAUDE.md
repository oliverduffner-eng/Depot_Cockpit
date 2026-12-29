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
  Reihenfolge im Skript: Grundfunktionen, Beispieldaten, Werte/Signale, Speichern und Kursdatei, `calc()`/`holdings()`, Ansichten
  (`vOver`, `vBestand`, `INFO` = Detailfenster, `vVerlauf`, `vErtr`, `vMarkt`), Verlauf rechnen, `vDaten`, Formulare, Parser, Import, Bedienung.
- Adressen: `#uebersicht`, `#bestand`, `#bestand/<art>` (aktien, etfs, krypto, edelmetall, konten, vorsorge …), `#bestand/d:<depotId>`,
  `#verlauf`, `#verlauf/ertraege`, `#markt`, `#daten`. Alte Reiter leiten um (`OLD` in `route()`).
- `scripts/fetch.py` – holt Kurse über yfinance (Ersatz: Stooq) und schreibt `site/data/market.json`:
  Kurs, Vortag, 50/200-Tage-Linie, RSI 14, 52-Wochen-Hoch/Tief, 90-Tage-Verlauf, Währung; dazu
  Wechselkurse (EUR je Fremdwährung). Indizes, VIX, Gold (GC=F), Silber (SI=F) immer dabei.
- `scripts/eu.py` – Kurse für alle in Deutschland gehandelten Wertpapiere nach ISIN, in Euro, Quelle Sparcero (sammelt die 15 Minuten verzögerten
  Pflichtdaten der EU-Börsen). Läuft seit 29.12.2026, Schlüssel im GitHub-Secret `SPARCERO_KEY`. Rund 66.000 Werte aus 77 Ländern.
  Zeilenformat der Sammeldatei: `{"ISIN":…,"prices":{Börse:{Währung:{p,t}}}}`, nur die letzten Handelstage. Ohne neuen Handel bleibt der letzte Kurs aus dem
  vorigen Stand bis zu 30 Tage stehen (`carry()`), bei Ausfall der ganze vorige Stand. Nur Börsen für Privatanleger (`DE`), kein Blockhandel (XIGG), keine Eurex.
  Schreibt `site/data/eu/<Land>.json` und `eu`/`euT`/`euN` in `market.json`. Das Cockpit lädt je Land eine Datei (`loadEU()`, `EU[isin]`), Yahoo-Kurse haben
  bisher Vorrang (`eff()`). Der sichtbare Hinweis „Data by Sparcero“ in der Fußzeile ist Bedingung, ebenso: niemals Geld für die Kurse verlangen.
  Kontrolle: Meldungen am Lauf (`say()`), Abgleich mit `isin-map.txt` und Stichprobe `config/stichprobe.txt` (`compare()`). Lesen ohne Protokoll:
  `gh api repos/$R/check-runs/<build-Job>/annotations`.
- **Anleihen** stehen dort in Prozent vom Nennwert. `isBond()` erkennt sie an Art, ISIN oder Name, `bondPx()` rechnet um (Nennwert je Stück 1, 100 oder 1.000 aus dem
  Kaufpreis). Fremdwährung (`bondFx()`): Es bleibt beim Kurs aus der Datei. `eff().pc` = Kurs in Prozent, Stop und Ziel gelten dann auch in Prozent.
- **Nur WKN in der Datei:** `wknIsin()` bildet für deutsche Papiere die ISIN (DE000 + WKN + Prüfziffer) und übernimmt sie, wenn es einen Kurs gibt. Für ausländische Papiere
  gibt es keine freie Zuordnung, dann steht „ISIN fehlt“ unter „Daten“.
- `scripts/coins.py` – **vorbereitet, noch nicht mit echten Daten geprüft:** die 500 größten Coins in Euro, Quelle CoinGecko, nur mit GitHub-Secret `COINGECKO_KEY`
  (Tarif Demo, 10.000 Abrufe im Monat, nicht kommerziell). Schreibt `coins`/`coinsT` in `market.json`, das Cockpit findet sie über Kürzel oder Name (`coinOf()`),
  Yahoo hat bisher Vorrang. Pflicht ist der Hinweis „Data provided by CoinGecko“ mit Link (Fußzeile, `#cgsrc`).
- `config/symbols.txt` – Kürzel im Yahoo-Format (`GOOGL`, `SAP.DE`, `MC.PA`, `BUR.L`, `BTC-EUR`).
- `config/isin-map.txt` – ISIN bzw. Krypto-Kürzel → Yahoo-Kürzel (`-` = nicht handelbar, Wert 0). Steht in `market.json` als `isin`;
  Positionen ohne eigenes Kürzel nutzen es automatisch (`symOf()`), beim Import wird es übernommen. Dazu Verlauf für verkaufte Wertpapiere.
- `site/data/history.json` – Wochenschlusskurse 6 Jahre (`w`, `p`, `cur`, `isin`), wird pro Lauf erzeugt bzw.
  einmal täglich neu geholt (sonst von der Seite übernommen, `PAGES_URL`). Nicht im Repo eingecheckt.
- `site/manifest.webmanifest`, `site/icons/` – App-Symbol (Ring mit kleinem Bullen; Alternative: Kurslinie mit Bulle) für den Home-Bildschirm.
- `.github/workflows/update.yml` – werktags ca. alle 30 Min. (Minute 7 und 37, 6–21 Uhr UTC; GitHub verzögert oder lässt Läufe aus) und bei jedem Push: Kurse holen, einmal
  täglich bzw. bei neuen Kürzeln `data/market.json` committen (hält den Zeitplan aktiv), Pages deployen.

- `.github/workflows/takt.yml` – Taktgeber, weil GitHub die meisten geplanten Läufe auslässt (gemessen 1 bis 4 am Tag statt 32). Jeder Lauf von `update.yml` startet am Ende
  `takt.yml`; das wartet die Zeit aus der Umgebung `takt` (Settings → Environments → Wait timer, 25 Minuten, nur vom Besitzer einstellbar) und startet den nächsten Abruf:
  werktags 8–23 Uhr jeden Takt, sonst alle 3 Stunden. Ohne Wartezeit hält der Takt an (Schutz vor Endlosschleife). Test: `gh workflow run takt.yml -f test=true`.
  Stand 29.12.2026: Wartezeit 25 Minuten eingestellt, ganzer Umlauf geprüft. Achtung beim Testen: Jeder Push startet einen Abruf und damit den Timer neu.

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

## Datenmodell im Browser (`dc_s`)

`{v:2, depots:[{id,name}], acc:[{id,name,bank,kind:'verrechnung'|'giro'|'tagesgeld'|'festgeld'|'sonst',bal,rate,d,depot}], pos:[{id,depot,name,isin,sym,cur,type,qty,cost,px,pxD,stop,target}],
watch:[{id,name,isin,sym,cur,px,pxD,entry,stop,target,fv,note}], metals:[{id,metal,name,g,n,cost}],
income:[{id,depot,d,name,isin,k:'div'|'zins'|'steuer',brutto,steuer}], other:[{id,name,cat,value,d}],
snap:[{d,f:2,v:{'D:<depotId>',G,S,'K:<kontoId>','V:<wertId>','X:K'},c:{…}}], tx:{<depotId>:{asOf,ev,sp,cf,nm,sy}},
set:{hcGold,hcSilver,vix,vixD,man:{USD,CHF,…,XAU,XAG}}}`

- `px`/`cur` = manueller Kurs; Live-Kurs aus `market.json` hat Vorrang und wird in `cur` umgerechnet (`eff()`).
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
- Ohne `tx`: heutiger Bestand mit alten Kursen zurückgerechnet. Edelmetall ab Kaufdatum. Weitere Werte konstant.
- Wochenpunkte im Abstand bis 3 Tage zu einem Tagesstand entfallen. Einzelne Fehlwochen der Kursquelle glättet `loadHX()`. Rendite = Modified Dietz über die Zeitpunkte der Zuflüsse.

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

- Depot-CSV (comdirect, Smartbroker+ u. a.): Spalten werden per Überschrift erkannt (`ROLE`-Liste).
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

Kein Netz zu Yahoo in der Sandbox. Am besten Playwright mit `/usr/bin/google-chrome`: alle Anfragen abfangen (`page.route`),
`index.html`, `data/market.json` und eine `history.json` ausliefern, Bestand per `localStorage['dc_s']` vorgeben, dann die Ansichten
über `location.hash` durchgehen (390 px und Desktop). Die Funktionen liegen global, `page.evaluate("calc()")` geht direkt.
Nach Umbauten Summen, Verlauf und Importe gegen die vorige Version vergleichen. Echte Kurse prüfen:
Workflow per `gh api …/actions/workflows/update.yml/dispatches` starten und `data/market.json` pullen.

## Offen

- **Vor einer Freigabe für Fremde:**
  1. `COINGECKO_KEY` anlegen lassen und den ersten echten Lauf prüfen.
  2. Danach Yahoo in der öffentlichen Fassung ersetzen (Yahoo-Daten sind nur für den Eigengebrauch gedacht): Verlauf ab September 2025 über `/cgi/eod/`,
     Gold über Xetra-Gold (DE000A0S9GB0, 1 Stück = 1 g), Krypto über CoinGecko, Indizes über ETFs.
     Rechtsgrundlage: MiFIR Art. 13, ESMA-Frage 1553 (kostenlose Weitergabe verzögerter Kurse darf nicht beschränkt werden). Direkt bei gettex laden geht
     nicht, deren Bedingungen verbieten die Weitergabe.
  3. Impressum und Datenschutzhinweis.
- Altersvorsorgedepot ab 1.1.2027 als eigene Art (Zulagen, Beiträge) sobald es Produkte und Exporte gibt.
- Kein Live-Kürzel für Honeywell Aerospace (neu gelistet) – Kurs von Hand.
- Dividenden und Verlauf aus Transaktionen nur für Trade Republic; Smartbroker+- und Comdirect-Umsatzimport fehlt (Beispieldateien nötig).
- Weitere Wünsche: Kauf/Verkauf buchen, Freistellungsauftrag/Steuer-Reiter, Alarm (Push/E-Mail), Kursdienst für andere Nutzer.
- Actions laufen noch auf Node-20-Versionen (nur Warnungen).
