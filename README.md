# Depot-Cockpit

Kostenloses Dashboard für das eigene Vermögen: mehrere Depots, Krypto, Konten, Gold und Silber in einer Übersicht. Ohne Anmeldung, die Daten bleiben im Browser.

**Seite:** https://oliverduffner-eng.github.io/Depot_Cockpit/ · **Demo:** https://oliverduffner-eng.github.io/Depot_Cockpit/?demo

| Reiter | Inhalt |
|---|---|
| Übersicht | Gesamtvermögen, Kurve, Aufteilung |
| Bestand | Alle Positionen, Konten und Werte in einer Liste, Details beim Antippen |
| Verlauf | Wertentwicklung, Dividenden und Zinsen |
| Markt | Ampel, Watchlist, Gold und Silber (Euro oder Dollar), Indizes |
| Daten | Der einzige Ort zum Hochladen, Eintragen und Ändern |

## So funktioniert es

| Teil | Wo | Was |
|---|---|---|
| Kurse der Wertpapiere | `scripts/eu.py` | Rund 70.000 Aktien, ETFs, Fonds und Anleihen nach ISIN in Euro, dazu Indizes. Quelle Sparcero (EU-Börsen, 15 Minuten verzögert). |
| Krypto | `scripts/coins.py` | Die 1.000 größten Coins in Euro, dazu Gold, Silber und laufende Wechselkurse. Quelle CoinGecko. |
| Verlauf und Kennzahlen | `scripts/hist.py` | Tageskurse ab September 2025, 50- und 200-Tage-Linie, RSI, 52-Wochen-Spanne. Einmal je Handelstag nach Börsenschluss. |
| Zusammenstellen | `scripts/fetch.py` | Holt die Kurse, ergänzt die Wechselkurse (EZB, CoinGecko) und schreibt alles nach `site/data/`. Werktags von 8 bis 23 Uhr etwa alle 30 Minuten, sonst alle drei Stunden. |
| Dashboard | `site/index.html` | Wird auf GitHub Pages veröffentlicht und lädt nur die Kurse, die es braucht. |
| Deine Bestände | nur im Browser | Stückzahlen, Kaufpreise, Depots, Edelmetall und Watchlist liegen im Speicher des Browsers, nicht im Repo. Übertragen auf ein anderes Gerät: unter „Daten“ sichern und dort hochladen. |

Neue Aktien muss niemand anmelden: Mit der ISIN kommt der Kurs von selbst, bei Krypto reicht der Name.

## Einmalig einrichten

1. **Schlüssel der beiden Kursquellen** anlegen und als Secret hinterlegen (Tabelle unten).
2. **Impressum:** ein weiteres Secret mit dem Namen `IMPRESSUM` anlegen, eine Angabe je Zeile: Name, Straße, PLZ und Ort, freiwillig eine E-Mail-Adresse. Statt der Wohnadresse geht auch die c/o-Adresse eines Dienstes, der Gerichtspost annimmt. Das Cockpit zeigt die Angaben im Impressum, im Projekt stehen sie nicht. Ohne Secret geht es auch über **Actions → „Kurse aktualisieren“ → „Run workflow“**: Angaben mit Semikolon getrennt in das Feld eintragen, sie bleiben dann stehen. Ein Minus löscht sie wieder.
3. **Settings → Pages → Source: „GitHub Actions“** wählen.
4. **Actions → „Tageskurse“ → „Run workflow“** einmal starten. Das dauert etwa zehn Minuten und startet danach den Kursabruf.
5. **Settings → Environments → takt → Wait timer: 25 → „Save protection rules“**. Damit holt GitHub die Kurse etwa alle 30 Minuten statt nur wenige Male am Tag.
   (Die Umgebung „takt“ entsteht beim ersten Lauf von selbst.)

Kurse sofort holen: `…/Depot_Cockpit/#daten/betreiber` öffnen und dort einen GitHub-Schlüssel hinterlegen. Der Bereich ist nur für den Betreiber und sonst nicht sichtbar.

## Schlüssel der Kursquellen

Beide Dienste sind kostenlos. Die Schlüssel liegen als Secret im Repo: **Settings → Secrets and variables → Actions → New repository secret**.

| Quelle | Name des Secrets | Schlüssel anlegen | Bedingungen |
|---|---|---|---|
| Sparcero, Wertpapiere nach ISIN | `SPARCERO_KEY` | https://sparcero.com | Nie Geld für die Kurse verlangen, Hinweis „Data by Sparcero“ sichtbar lassen |
| CoinGecko, Krypto | `COINGECKO_KEY` | https://www.coingecko.com/en/api, Tarif „Demo“ | Nicht kommerziell, Hinweis „Data provided by CoinGecko“ sichtbar lassen |

Ob alles ankommt, steht nach jedem Lauf unter **Actions → „Kurse aktualisieren“ → Lauf öffnen → Annotations**.

## Hinweise

- Die Indizes sind an ETFs gemessen (iShares S&P 500 und Invesco EQQQ Nasdaq-100, beide mit Währungsabsicherung, und iShares Core DAX), denn deren Kurse sind frei nutzbar.
- Den VIX darf eine offene Seite nur mit Vertrag der Börse Cboe zeigen. Das Cockpit verlinkt ihn deshalb nur. In die Ampel geht die tatsächliche Schwankung des S&P 500 ein.
- Gold und Silber sind Spotpreise je Unze. Verlauf und 200-Tage-Linie stammen aus den Börsenkursen von Xetra-Gold und WisdomTree Physical Silver.
- Keine Anlageberatung. Die Signale beschreiben nur Kurse, Linien und eigene Marken.
