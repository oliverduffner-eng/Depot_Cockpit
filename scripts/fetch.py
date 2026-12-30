#!/usr/bin/env python3
"""Stellt die Kursdateien für das Depot-Cockpit zusammen. Läuft bei jedem Kursabruf (update.yml), etwa alle 30 Minuten.

  eu.py     Kurse aller Wertpapiere nach ISIN, dazu Indizes, Gold und Silber (Quelle Sparcero)
  coins.py  Krypto (Quelle CoinGecko)
  hist.py   Verlauf und Kennzahlen: rechnet tageskurse.yml einmal je Handelstag, hier wird nur der Ordner verlauf/ übernommen
Dazu kommen die Wechselkurse der EZB. Ergebnis: site/data/market.json, site/data/eu/ und site/data/h/.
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


def rates() -> dict:
    """fx = Euro je Einheit Fremdwährung, fxD = Tag. Referenzkurse der EZB, bei Ausfall der vorige Stand."""
    try:
        with urllib.request.urlopen(urllib.request.Request(ECB, headers={"User-Agent": "Depot-Cockpit"}), timeout=30) as r:  # noqa: S310
            xml = r.read().decode("utf-8")
        day = re.search(r"time=['\"](\d{4}-\d\d-\d\d)", xml)
        fx = {c: float(f"{1 / float(v):.6g}") for c, v in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)", xml)}
        if not day or "USD" not in fx:
            raise ValueError("Format der EZB passt nicht")
        return {"fx": fx, "fxD": day[1]}
    except Exception as e:  # noqa: BLE001
        say("warning", f"Wechselkurse: es gilt der vorige Stand, {type(e).__name__}: {e}")
        try:
            old = json.loads(eu.page("market.json"))
            return {k: old[k] for k in ("fx", "fxD") if k in old}
        except Exception:  # noqa: BLE001
            return {}


def history() -> tuple[dict, bool]:
    """Verlauf aus dem Zwischenspeicher übernehmen. Zweiter Wert: Es gibt einen neueren Handelstag, tageskurse.yml soll laufen."""
    try:
        meta = json.loads((hist.DIR / "meta.json").read_text(encoding="utf-8"))
        shutil.copytree(hist.DIR / "h", DATA / "h", dirs_exist_ok=True)
    except (OSError, ValueError) as e:
        say("warning", f"Kein Kursverlauf im Zwischenspeicher: {type(e).__name__}: {e}")
        return {}, True
    return {"h": {k: meta[k] for k in ("v", "f", "d", "w", "fx") if k in meta}}, meta["ask"] < hist.expected()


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
    h, stale = history()
    payload = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **rates(), "dead": DEAD, **eu.prices(), **coins.coins(), **h}
    (DATA / "market.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    say("notice", f"Wechselkurse vom {payload.get('fxD', '–')}. Gold {payload.get('metal', {}).get('gold', '–')} €, Silber {payload.get('metal', {}).get('silver', '–')} € je Unze. "
        f"Verlauf bis {(h.get('h') or {}).get('d', ['–'])[-1]}{', neuer Handelstag fehlt noch' if stale else ''}. market.json: {(DATA / 'market.json').stat().st_size // 1024} KB")
    if out := os.environ.get("GITHUB_OUTPUT"):
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"hist={'alt' if stale else 'neu'}\n")
    # Ein Lauf ohne Kurse gilt als Fehler, damit GitHub Bescheid gibt.
    return 0 if payload.get("eu") else 1


if __name__ == "__main__":
    sys.exit(main())
