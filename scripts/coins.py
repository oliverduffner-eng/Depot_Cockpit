#!/usr/bin/env python3
"""Krypto-Kurse in Euro für die 1.000 größten Coins, Quelle CoinGecko.

Läuft nur, wenn ein kostenloser Demo-Schlüssel als GitHub-Secret COINGECKO_KEY hinterlegt ist (10.000 Abrufe im
Monat, gebraucht werden rund 4.000: vier Seiten je Lauf). Bedingungen: nicht kommerziell, und der Hinweis „Data provided by CoinGecko“
mit Link muss sichtbar sein (steht in der Fußzeile).
Ergebnis in market.json: "coins": {"BTC": [Kurs in EUR, "Bitcoin"]}, "coinsT": Zeitpunkt.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime, timezone

from eu import say

URL = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=eur&order=market_cap_desc&per_page=250&page={}"
PAGES = 4
# Gängige Coins bei deutschen Brokern, nur zur Kontrolle nach jedem Lauf
PROBE = ("BTC ETH SOL XRP ADA DOGE DOT LTC BCH LINK AVAX SUI TRX SHIB XLM UNI AAVE ATOM NEAR ALGO ETC FIL ICP HBAR POL XTZ GRT SAND MANA AXS "
         "CRV COMP SNX YFI SKY 1INCH ENJ BAT ZRX SUSHI ANKR CHZ PEPE ARB OP APT INJ TAO RENDER FET BNB USDC TON KAS VET IOTA XMR DASH ZEC NEO").split()


def read(page: int, key: str) -> list:
    req = urllib.request.Request(URL.format(page), headers={"x-cg-demo-api-key": key, "Accept": "application/json", "User-Agent": "Depot-Cockpit"})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        return json.load(r)


def previous() -> dict:
    """Bei einem Ausfall gilt der zuletzt veröffentlichte Stand."""
    base = os.environ.get("PAGES_URL", "").rstrip("/")
    if not base:
        return {}
    try:
        with urllib.request.urlopen(base + "/data/market.json", timeout=20) as r:  # noqa: S310
            old = json.load(r)
        return {k: old[k] for k in ("coins", "coinsT") if k in old}
    except Exception:  # noqa: BLE001
        return {}


def coins() -> dict:
    key = os.environ.get("COINGECKO_KEY", "").strip()
    if not key:
        return {}
    out: dict[str, list] = {}
    try:
        for page in range(1, PAGES + 1):
            for c in read(page, key):
                sym, px = str(c.get("symbol") or "").upper(), c.get("current_price")
                # Dasselbe Kürzel gibt es mehrfach. Die Liste ist nach Größe sortiert, der erste Coin zählt.
                if sym and isinstance(px, (int, float)) and px > 0 and sym not in out:
                    out[sym] = [float(f"{px:.6g}"), str(c.get("name") or sym)]
        if len(out) < 100:
            raise RuntimeError(f"nur {len(out)} Coins")
    except Exception as e:  # noqa: BLE001
        say("warning", f"Krypto fehlgeschlagen, es gilt der vorige Stand: {type(e).__name__}: {e}")
        return previous()
    miss = [s for s in PROBE if s not in out]
    say("notice", f"{len(out)} Coins, von {len(PROBE)} gängigen fehlen: {', '.join(miss) or 'keine'}")
    return {"coins": out, "coinsT": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def compare(found: dict[str, list], eur: dict[str, float]) -> None:
    """Kontrolle nach jedem Lauf: Coins aus symbols.txt gegen den bisherigen Kurs."""
    have = {t: found.get(re.sub(r"(?<=[A-Z])\d{4,}$", "", t.split("-")[0])) for t in eur if re.fullmatch(r"[A-Z0-9]+-(EUR|USD)", t)}
    off = {t: x[0] / eur[t] - 1 for t, x in have.items() if x}
    worst = max(off, key=lambda t: abs(off[t]), default=None)
    say("notice", f"Abgleich Krypto: {len(off)} von {len(have)} gefunden"
        + (f", größte Abweichung {worst} {off[worst]:+.2%}" if worst else "") + f". Fehlen: {', '.join(t for t, x in have.items() if not x) or 'keine'}")


if __name__ == "__main__":
    print(coins())
