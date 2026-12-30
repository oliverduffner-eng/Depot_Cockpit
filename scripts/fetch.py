#!/usr/bin/env python3
"""Stellt die Kursdateien für das Depot-Cockpit zusammen. Läuft bei jedem Kursabruf (update.yml), etwa alle 30 Minuten.

  eu.py     Kurse aller Wertpapiere nach ISIN, dazu Indizes (Quelle Sparcero)
  coins.py  Krypto, Gold, Silber und laufende Wechselkurse (Quelle CoinGecko)
  hist.py   Verlauf und Kennzahlen: rechnet tageskurse.yml einmal je Handelstag, hier wird nur der Ordner verlauf/ übernommen
Dazu kommen die Referenzkurse der EZB und die Angaben für das Impressum aus dem GitHub-Secret IMPRESSUM.
Ergebnis: site/data/market.json, site/data/anbieter.json, site/data/eu/ und site/data/h/.
Es stehen keine Stückzahlen oder Beträge in diesen Dateien.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import coins
import eu
import hist
from eu import say

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
# Vom Handel ausgeschlossen, zählt mit 0: Hinterlegungsscheine von Gazprom und Tatneft
DEAD = ["US3682872078", "US8766292051"]
# So lange bleibt der frühere Kursverlauf (vor September 2025) abrufbar, damit ihn jedes Gerät einmal sichern kann
OLD_UNTIL = "2027-01-31"
MAJOR = ("USD", "GBP", "CHF", "JPY", "CAD", "AUD", "HKD", "DKK", "SEK", "NOK")


def previous() -> dict:
    """market.json der zuletzt veröffentlichten Seite."""
    try:
        return json.loads(eu.page("market.json"))
    except Exception:  # noqa: BLE001
        return {}


def ecb(old: dict) -> tuple[dict, str]:
    """Referenzkurse der EZB als Euro je Einheit und ihr Datum, bei Ausfall der vorige Stand."""
    try:
        with urllib.request.urlopen(urllib.request.Request(ECB, headers={"User-Agent": "Depot-Cockpit"}), timeout=30) as r:  # noqa: S310
            xml = r.read().decode("utf-8")
        day = re.search(r"time=['\"](\d{4}-\d\d-\d\d)", xml)
        fx = {c: float(f"{1 / float(v):.6g}") for c, v in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)", xml)}
        if not day or "USD" not in fx:
            raise ValueError("Format der EZB passt nicht")
        return fx, day[1]
    except Exception as e:  # noqa: BLE001
        say("warning", f"Wechselkurse: es gilt der vorige Stand, {type(e).__name__}: {e}")
        return old.get("fx") or {}, old.get("fxD") or ""


def rates(old: dict, etc: dict | None = None, now: datetime | None = None) -> dict:
    """fx = Euro je Einheit Fremdwährung, fxD = Tag der EZB. Die laufenden Kurse gelten, wenn sie höchstens 3 % vom Kurs der EZB abweichen.
    metal = Gold und Silber je Unze. Auch hier gilt der laufende Preis, solange er höchstens 4 % neben den Börsenkursen von Xetra-Gold und
    Silber-ETC (etc) liegt. Der Silber-ETC wird zu selten gehandelt, sein letzter Kurs ist oft Stunden alt.
    fxc = Stand um 22 Uhr an den letzten Handelstagen, zum Schlusskurs der Wertpapiere passend. Damit stimmt „zum Vortag“ auch in Dollar."""
    fx, day = ecb(old)
    live = coins.rates()
    t = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("Europe/Berlin"))
    off = {c: live[c] / v - 1 for c, v in fx.items() if live.get(c)}
    good = {c: float(f"{live[c]:.6g}") for c, x in off.items() if abs(x) <= 0.03}
    if live:
        say("notice", f"Laufende Wechselkurse: {len(good)} von {len(fx)}. Abstand zur EZB: " + ", ".join(f"{c} {off[c]:+.2%}" for c in MAJOR if c in off)
            + f". Gold {live.get('XAU', 0):.2f} € und Silber {live.get('XAG', 0):.3f} € je Unze, an der Börse {(etc or {}).get('gold', '–')} und {(etc or {}).get('silver', '–')}")
    fx = {**fx, **good}
    spot = [live.get("XAU"), live.get("XAG")]
    if all(spot) and (not etc or all(abs(x / etc[k] - 1) <= 0.04 for x, k in zip(spot, ("gold", "silver")))):
        etc = {"gold": round(spot[0], 2), "silver": round(spot[1], 3), "d": t.strftime("%Y-%m-%d")}
        good = {**good, "XAU": etc["gold"], "XAG": etc["silver"]}
    close = dict(sorted((old.get("fxc") or {}).items())[-9:])
    if live and t.weekday() < 5 and 8 <= t.hour < 22:
        close[t.strftime("%Y-%m-%d")] = {c: good[c] for c in (*MAJOR, "XAU", "XAG") if c in good}
    return {"fx": fx, "fxD": day, "fxc": close, **({"metal": etc} if etc else {})}


def imprint() -> None:
    """Angaben für das Impressum aus dem Secret, eine je Zeile. So stehen sie auf der Seite, aber nicht für immer im öffentlichen Projektverlauf."""
    rows = [x.strip() for x in os.environ.get("IMPRESSUM", "").replace("\\n", "\n").splitlines() if x.strip()]
    mail = next((m[0] for x in rows if (m := re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", x))), "")
    rows = [x for x in rows if "@" not in x]
    if len(rows) < 3:
        say("warning", "Impressum unvollständig: Das Secret IMPRESSUM braucht mindestens drei Zeilen (Name, Straße, PLZ und Ort). Eine E-Mail-Adresse ist freiwillig.")
    (DATA / "anbieter.json").write_text(json.dumps({"z": rows, "m": mail}, ensure_ascii=False), encoding="utf-8")


def history() -> tuple[dict, bool]:
    """Verlauf aus dem Zwischenspeicher übernehmen. Zweiter Wert: Es gibt einen neueren Handelstag, tageskurse.yml soll laufen."""
    try:
        meta = json.loads((hist.DIR / "meta.json").read_text(encoding="utf-8"))
        shutil.copytree(hist.DIR / "h", DATA / "h", dirs_exist_ok=True)
    except (OSError, ValueError) as e:
        say("warning", f"Kein Kursverlauf im Zwischenspeicher: {type(e).__name__}: {e}")
        return {}, True
    return {"h": {k: meta[k] for k in ("v", "f", "d", "w", "fx", "fxd") if k in meta}}, meta["ask"] < hist.expected()


def old_history() -> None:
    """Früheren Kursverlauf von der Seite übernehmen. Gelingt das nicht, bricht der Lauf ab, sonst wäre er mit dem nächsten Stand gelöscht."""
    if datetime.now(timezone.utc).strftime("%Y-%m-%d") > OLD_UNTIL or not os.environ.get("PAGES_URL"):
        return
    for k in range(5):
        try:
            raw = eu.page("history.json")
            json.loads(raw)
            (DATA / "history.json").write_bytes(raw)
            return
        except urllib.error.HTTPError as e:
            if e.code == 404:
                say("warning", "Der frühere Kursverlauf ist nicht mehr da.")
                return
            err = e
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(5 * (k + 1))
    raise RuntimeError(f"Früherer Kursverlauf nicht lesbar: {type(err).__name__}: {err}")


def main() -> int:
    DATA.mkdir(parents=True, exist_ok=True)
    old_history()
    imprint()
    h, stale = history()
    now, px = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), eu.prices()
    payload = {"updated": now, "dead": DEAD, **px, **rates(previous(), px.get("metal")), **coins.coins(), **h}
    (DATA / "market.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    say("notice", f"EZB vom {payload.get('fxD', '–')}, ein Dollar kostet {payload['fx'].get('USD', '–')} €. Gold {payload.get('metal', {}).get('gold', '–')} €, Silber {payload.get('metal', {}).get('silver', '–')} € je Unze. "
        f"Verlauf bis {(h.get('h') or {}).get('d', ['–'])[-1]}{', neuer Handelstag fehlt noch' if stale else ''}. market.json: {(DATA / 'market.json').stat().st_size // 1024} KB")
    if out := os.environ.get("GITHUB_OUTPUT"):
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"hist={'alt' if stale else 'neu'}\n")
    # Ein Lauf ohne Kurse gilt als Fehler, damit GitHub Bescheid gibt.
    return 0 if payload.get("eu") else 1


if __name__ == "__main__":
    sys.exit(main())
