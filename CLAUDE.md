# Depot-Cockpit – Notizen für Claude

Persönliches Vermögens-Dashboard. Antworten und Texte auf Deutsch, kurz und ohne Werbesprache.

## Aufbau

- `site/index.html` – das komplette Dashboard (eine Datei, kein Build). Läuft auf GitHub Pages:
  https://oliverduffner-eng.github.io/Depot_Cockpit/
- `scripts/fetch.py` – holt Kurse über yfinance (Ersatz: Stooq) und schreibt `site/data/market.json`:
  Kurs, Vortag, 50/200-Tage-Linie, RSI 14, 52-Wochen-Hoch/Tief, 90-Tage-Verlauf, Währung; dazu
  Wechselkurse (EUR je Fremdwährung). Indizes, VIX, Gold (GC=F), Silber (SI=F) immer dabei.
- `config/symbols.txt` – Kürzel im Yahoo-Format (`GOOGL`, `SAP.DE`, `MC.PA`, `BUR.L`, `BTC-EUR`).
- `.github/workflows/update.yml` – werktags alle 30 Min. und bei jedem Push: Kurse holen, einmal
  täglich bzw. bei neuen Kürzeln `data/market.json` committen (hält den Zeitplan aktiv), Pages deployen.

## Design

Fest: „Lime hell“ – Anthrazit #383D46 (Kopfbereich, Text), Blaugrau #A3A8BA/#EDEFF3 (Hintergrund),
Neonlime #D2FF19 als Akzent (auf hellem Grund #5C7A00). Schrift: Space Grotesk (Überschriften, Zahlen) + Inter.
Keine Farbauswahl mehr in der App.

## Datenschutz

Das Repo ist öffentlich. **Keine Stückzahlen, Beträge, Kontostände oder Depotnummern ins Repo.**
Bestände liegen nur im Browser (`localStorage`, Schlüssel `dc_s`). Übertragung zwischen Geräten
über „Daten → Als Datei sichern / Datei einspielen“.

## Datenmodell im Browser (`dc_s`)

`{v:2, depots:[{id,name,cash}], pos:[{id,depot,name,isin,sym,cur,type,qty,cost,px,pxD,stop,target}],
watch:[{id,name,sym,cur,px,pxD,entry,stop,target,fv,note}], metals:[{id,metal,name,g,n,cost}],
income:[{id,depot,d,name,isin,k:'div'|'zins'|'steuer',brutto,steuer}], other:[{id,name,cat,value,d}],
set:{hcGold,hcSilver,vix,vixD,man:{USD,CHF,…,XAU,XAG}}}`

- `px`/`cur` = manueller Kurs; Live-Kurs aus `market.json` hat Vorrang und wird in `cur` umgerechnet (`eff()`).
- `cost` = Einstand gesamt in EUR. `other.cat==='kredit'` wird vom Gesamtvermögen abgezogen.

## Importe (Reiter „Daten“)

- Depot-CSV (Comdirect, Smartbroker+ u. a.): Spalten werden per Überschrift erkannt (`ROLE`-Liste).
- Trade-Republic-Transaktionsexport (`transaction_id`, `shares`, …): `parseTRX()` rechnet Bestand,
  Einstand (gleitender Durchschnitt inkl. Gebühren), Kontostand (Summe amount+fee+tax) und
  Dividenden/Zinsen/Steuerkorrekturen. Splits, Umtausch (MERGER/EXCHANGE) und Abschreibungen werden berücksichtigt.
- Sicherung (JSON): „Ergänzen“ führt Depots nach Namen zusammen, „Ersetzen“ überschreibt alles.

## Testen

Kein Netz zu Yahoo in der Sandbox. Seite mit jsdom laden, `fetch` auf eine lokale `market.json`
umbiegen, `scrollTo` stubben, dann Ansichten über `location.hash` durchgehen. Echte Kurse prüfen:
Workflow per `gh api …/actions/workflows/update.yml/dispatches` starten und `data/market.json` pullen.

## Offen

- Kein Live-Kürzel für Honeywell Aerospace (neu gelistet) – Kurs von Hand.
- Dividenden kommen bisher nur aus dem Trade-Republic-Export; Smartbroker+-Transaktionsimport fehlt.
- Actions laufen noch auf Node-20-Versionen (nur Warnungen).
