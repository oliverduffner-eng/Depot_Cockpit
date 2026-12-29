# Depot-Cockpit

Kostenloses Dashboard für das eigene Vermögen: mehrere Depots, Krypto, Konten, Gold und Silber in einer Übersicht. Ohne Anmeldung, die Daten bleiben im Browser.

**Seite:** https://oliverduffner-eng.github.io/Depot_Cockpit/ · **Demo:** https://oliverduffner-eng.github.io/Depot_Cockpit/?demo

| Reiter | Inhalt |
|---|---|
| Übersicht | Gesamtvermögen, Kurve, Aufteilung |
| Bestand | Alle Positionen, Konten und Werte in einer Liste, Details beim Antippen |
| Verlauf | Wertentwicklung, Dividenden und Zinsen |
| Markt | Ampel, VIX, Watchlist, Indizes |
| Daten | Der einzige Ort zum Hochladen, Eintragen und Ändern |

## So funktioniert es

| Teil | Wo | Was |
|---|---|---|
| Kurse und Kennzahlen | `scripts/fetch.py`, läuft per GitHub Action | Holt Kurse von Yahoo Finance, rechnet 200-Tage-Linie, RSI, 52-Wochen-Spanne, VIX, DAX, S&P 500, Gold, Silber und Wechselkurse. Werktags von 8 bis 23 Uhr etwa alle 30 Minuten, sonst alle drei Stunden. |
| Kurse nach ISIN | `scripts/eu.py` | Rund 66.000 Aktien, ETFs, Fonds und Anleihen in Euro, Quelle Sparcero. |
| Krypto | `scripts/coins.py` | Die 500 größten Coins in Euro, Quelle CoinGecko. Erst aktiv, wenn der Schlüssel hinterlegt ist. |
| Kürzel | `config/symbols.txt` | Liste der Aktien/ETFs, für die Kurse geholt werden. Nur Kürzel, keine Beträge. |
| Dashboard | `site/index.html` | Wird auf GitHub Pages veröffentlicht. Liest `data/market.json`. |
| Deine Bestände | nur im Browser | Stückzahlen, Einstände, Depots, Edelmetall und Watchlist-Marken liegen im Speicher des Browsers, nicht im Repo. Übertragen auf ein anderes Gerät: unter „Daten“ sichern und dort einspielen. |

## Einmalig einrichten

1. **Settings → Pages → Source: „GitHub Actions“** wählen.
2. **Settings → Environments → takt → Wait timer: 25 → „Save protection rules“**. Damit holt GitHub die Kurse etwa alle 30 Minuten statt nur wenige Male am Tag.
   (Die Umgebung „takt“ entsteht beim ersten Lauf von selbst.)
3. **Actions → „Kurse aktualisieren“ → „Run workflow“** einmal starten (danach läuft es automatisch).

## Neues Kürzel hinzufügen

`config/symbols.txt` öffnen → Stift-Symbol → Kürzel in eine neue Zeile → „Commit changes“. Nach etwa zwei Minuten sind die Kurse auf der Seite.

Format wie bei Yahoo Finance: `GOOGL` (USA), `SAP.DE` (Xetra), `MC.PA` (Paris), `BUR.L` (London), `NESN.SW` (Schweiz).

## Schlüssel der Kursquellen

Beide Dienste sind kostenlos. Die Schlüssel liegen als Secret im Repo: **Settings → Secrets and variables → Actions → New repository secret**.

| Quelle | Name des Secrets | Schlüssel anlegen | Bedingungen |
|---|---|---|---|
| Sparcero, Wertpapiere nach ISIN | `SPARCERO_KEY` | https://sparcero.com | Nie Geld für die Kurse verlangen, Hinweis „Data by Sparcero“ sichtbar lassen |
| CoinGecko, Krypto | `COINGECKO_KEY` | https://www.coingecko.com/en/api, Tarif „Demo“ | Nicht kommerziell, Hinweis „Data provided by CoinGecko“ sichtbar lassen |

Ob alles ankommt, steht nach jedem Lauf unter **Actions → „Kurse aktualisieren“ → Lauf öffnen → Annotations**.

## Hinweise

- Yahoo-Daten sind inoffiziell und leicht verzögert. Fällt Yahoo aus, versucht das Skript Stooq.
- Gold und Silber sind Future-Kurse (GC=F, SI=F), sehr nah am Spotpreis.
- Keine Anlageberatung. Die Signale beschreiben nur Kurse, Linien und eigene Marken.
