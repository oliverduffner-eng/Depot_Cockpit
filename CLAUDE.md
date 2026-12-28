# Depot-Cockpit – Notizen für Claude

Persönliches Vermögens-Dashboard. Antworten und Texte auf Deutsch, kurz und ohne Werbesprache.

## Aufbau

- `site/index.html` – das komplette Dashboard (eine Datei, kein Build). Läuft auf GitHub Pages:
  https://oliverduffner-eng.github.io/Depot_Cockpit/
- `scripts/fetch.py` – holt Kurse über yfinance (Ersatz: Stooq) und schreibt `site/data/market.json`:
  Kurs, Vortag, 50/200-Tage-Linie, RSI 14, 52-Wochen-Hoch/Tief, 90-Tage-Verlauf, Währung; dazu
  Wechselkurse (EUR je Fremdwährung). Indizes, VIX, Gold (GC=F), Silber (SI=F) immer dabei.
- `config/symbols.txt` – Kürzel im Yahoo-Format (`GOOGL`, `SAP.DE`, `MC.PA`, `BUR.L`, `BTC-EUR`).
- `config/isin-map.txt` – ISIN bzw. Krypto-Kürzel → Yahoo-Kürzel (`-` = nicht handelbar, Wert 0). Steht in `market.json` als `isin`;
  Positionen ohne eigenes Kürzel nutzen es automatisch (`symOf()`), beim Import wird es übernommen. Dazu Verlauf für verkaufte Wertpapiere.
- `site/data/history.json` – Wochenschlusskurse 6 Jahre (`w`, `p`, `cur`, `isin`), wird pro Lauf erzeugt bzw.
  einmal täglich neu geholt (sonst von der Seite übernommen, `PAGES_URL`). Nicht im Repo eingecheckt.
- `site/manifest.webmanifest`, `site/icons/` – App-Symbol (Ring mit kleinem Bullen; Alternative: Kurslinie mit Bulle) für den Home-Bildschirm.
- `.github/workflows/update.yml` – werktags ca. alle 30 Min. (Minute 7 und 37, 6–21 Uhr UTC; GitHub verzögert oder lässt Läufe aus) und bei jedem Push: Kurse holen, einmal
  täglich bzw. bei neuen Kürzeln `data/market.json` committen (hält den Zeitplan aktiv), Pages deployen.

## Design

Übersicht ist nur Anzeige (keine Formulare, keine „+“-Knöpfe); Eingaben gehören in den jeweiligen Reiter:
Depots, Krypto, Edelmetall, Konten, Weitere Werte (`vWerte()`, `other`), Erträge, Watchlist, Daten.


Fest: „Lime hell“ – Anthrazit #383D46 (Kopfbereich, Text), Blaugrau #A3A8BA/#EDEFF3 (Hintergrund),
Neonlime #D2FF19 als Akzent (auf hellem Grund #5C7A00). Schrift: Space Grotesk (Überschriften, Zahlen) + Inter.
Keine Farbauswahl mehr in der App.

## Datenschutz

Das Repo ist öffentlich. **Keine Stückzahlen, Beträge, Kontostände oder Depotnummern ins Repo.**
Bestände liegen nur im Browser (`localStorage`, Schlüssel `dc_s`). Übertragung zwischen Geräten
über „Daten → Als Datei sichern / Datei einspielen“.

Demo: `?demo` an der Adresse zeigt Beispieldaten, alles bearbeitbar, aber `save()` schreibt nichts, kein GitHub-Anstoß,
keine Schlüssel-Box. Eigene Daten im selben Browser bleiben unberührt.

## Datenmodell im Browser (`dc_s`)

`{v:2, depots:[{id,name}], acc:[{id,name,bank,kind:'verrechnung'|'giro'|'tagesgeld'|'festgeld'|'sonst',bal,rate,d,depot}], pos:[{id,depot,name,isin,sym,cur,type,qty,cost,px,pxD,stop,target}],
watch:[{id,name,sym,cur,px,pxD,entry,stop,target,fv,note}], metals:[{id,metal,name,g,n,cost}],
income:[{id,depot,d,name,isin,k:'div'|'zins'|'steuer',brutto,steuer}], other:[{id,name,cat,value,d}],
snap:[{d,v:{'D:<depotId>',G,S,O},c:{…}}], tx:{<depotId>:{asOf,ev,sp,cf,nm,sy}},
set:{hcGold,hcSilver,vix,vixD,man:{USD,CHF,…,XAU,XAG}}}`

- `px`/`cur` = manueller Kurs; Live-Kurs aus `market.json` hat Vorrang und wird in `cur` umgerechnet (`eff()`).
- `cost` = Einstand gesamt in EUR. `other.cat==='kredit'` wird vom Gesamtvermögen abgezogen.
- Konten (Reiter „Konten“, `vKonten()`): alles Geld auf Konten. `acc.depot` gesetzt = zählt beim Depot (`depCash()`), sonst frei (`accFree()`,
  Verlauf-Baustein `A`). Importe setzen das Verrechnungskonto des Depots (`setDepCash()`). Alte Daten (`depots[].cash`, `other` mit giro/tagesgeld)
  werden in `norm()` einmalig per `migrateAcc()` zu Konten. `other` = nur noch Bauspar, Vorsorge, Immobilie, Fahrzeug, Sonstiges, Kredit.
- `metals[].d` = Kaufdatum (für den Verlauf, optional).

## Verlauf (Reiter „Verlauf“)

- `snap`: ein Tagesstand je Tag, an dem das Cockpit mit Kursen geöffnet bzw. gespeichert wird (`takeSnap()`),
  Werte `v` und eingezahlt/Einstand `c` je Baustein: Depot `D:id` (inkl. verknüpfter Konten), Gold `G`, Silber `S`, freie Konten `A`, weitere Werte netto `O`.
  `X:K` = Krypto über alle Depots (Teilmenge der Depots, zählt nicht in Gesamt/Wertpapiere; `c` = Einstand). Reiter „Krypto“: `vKrypto()`.
- `tx[depotId]`: aus dem TR-Transaktionsexport. `ev`=[Datum, ISIN, ΔStück, ΔEinstand], `sp`=Splits [Datum, ISIN, Faktor],
  `cf`=[Datum, ΔKonto, ΔEinzahlung] (Einzahlung = CASH-Typen mit INBOUND/OUTBOUND/INPAYMENT/CARD_TRANSACTION …).
  Damit wird der Depotwert pro Woche aus Bestand × Wochenkurs (Splits zurückgerechnet) + Konto bestimmt; Einzahlungen = Netto-Zuflüsse.
- Ohne `tx`: heutiger Bestand mit alten Kursen zurückgerechnet. Edelmetall ab Kaufdatum. Weitere Werte konstant.
- Wochenpunkte werden durch echte Tagesstände ersetzt (±3 Tage). Rendite = Modified Dietz über die Zeitpunkte der Zuflüsse.

## Neue Version

Der Workflow ersetzt `__APPV__` in `index.html` durch den SHA1 der Datei und schreibt `site/version.json`. Das Cockpit prüft beim Öffnen,
beim Zurückkehren und alle 5 Min. (`checkUpdate()`) und zeigt bei Abweichung die Leiste „Neue Version … Jetzt laden“
(lädt `index.html` mit `cache:'reload'` und dann neu). Wichtig für die Home-Bildschirm-App auf dem iPhone (kein Neu-laden-Knopf).

## Kurse beim Öffnen anstoßen

GitHub-Zeitpläne laufen unzuverlässig (teils 2 Läufe am Tag). Deshalb kann das Cockpit den Workflow selbst starten:
Fine-grained Token (nur dieses Repo, Actions: Read and write) liegt **nur im Gerät** unter `localStorage['dc_gh']`
(nicht in `dc_s`, nicht in Sicherungen). Beim Öffnen/Zurückkehren: sind die Kurse älter als 30 Min. und der letzte
Anstoß (`dc_ghT`) älter als 12 Min., `POST /repos/{REPO}/actions/workflows/update.yml/dispatches` (ref main),
dann `market.json` alle 20 s neu laden, bis `updated` wechselt (max. 7 Min.). „Kurse laden“ stößt sofort an.
401/403/404 → Hinweis, Schlüssel neu eintragen.

## Importe (Reiter „Daten“)

- Depot-CSV (Comdirect, Smartbroker+ u. a.): Spalten werden per Überschrift erkannt (`ROLE`-Liste).
- Trade-Republic-Transaktionsexport (`transaction_id`, `shares`, …): `parseTRX()` rechnet Bestand,
  Einstand (gleitender Durchschnitt inkl. Gebühren), Kontostand (Summe amount+fee+tax) und
  Dividenden/Zinsen/Steuerkorrekturen. Splits, Umtausch (MERGER/EXCHANGE) und Abschreibungen werden berücksichtigt.
- Trade-Republic-Vermögensübersicht als PDF: `readPdf()` lädt pdf.js erst bei Bedarf aus `site/vendor/pdfjs/` (3.11.174, Apache-2.0),
  `parsePdfHoldings()` liest Blöcke „<Stück> Stk. <Name> … ISIN … Aktiv <Kurs> <Datum> <Kurswert>“, Krypto-Kürzel (LNK→LINK), Cashkonto,
  prüft gegen „GESAMT“. Kein Einstand im PDF: vorhandene bleiben über ISIN/Name erhalten. Kontoauszug-PDF wird erkannt und abgelehnt (keine Stückzahlen).
- Edelmetall-CSV (Reiter „Edelmetall“ → „CSV hochladen“, auch über „Daten“ erkannt): `Metall;Bezeichnung;Gramm je Stück;Anzahl;Kaufpreis gesamt EUR;Kaufdatum`
  (statt Gramm auch `Unzen`). Ergänzen: gleicher Posten (Metall, Name, g, Anzahl) bekommt nur Datum/Kaufpreis. „CSV-Vorlage“ lädt den aktuellen Bestand als CSV.
- Sicherung (JSON): „Ergänzen“ führt Depots nach Namen zusammen, „Ersetzen“ überschreibt alles.

## Testen

Kein Netz zu Yahoo in der Sandbox. Seite mit jsdom laden, `fetch` auf eine lokale `market.json`
umbiegen, `scrollTo` stubben, dann Ansichten über `location.hash` durchgehen. Echte Kurse prüfen:
Workflow per `gh api …/actions/workflows/update.yml/dispatches` starten und `data/market.json` pullen.

## Offen

- Kein Live-Kürzel für Honeywell Aerospace (neu gelistet) – Kurs von Hand.
- Dividenden und Verlauf aus Transaktionen nur für Trade Republic; Smartbroker+- und Comdirect-Umsatzimport fehlt (Beispieldateien nötig).
- Weitere Wünsche: Kauf/Verkauf buchen, Freistellungsauftrag/Steuer-Reiter, Alarm (Push/E-Mail), Kursdienst für andere Nutzer.
- Actions laufen noch auf Node-20-Versionen (nur Warnungen).
