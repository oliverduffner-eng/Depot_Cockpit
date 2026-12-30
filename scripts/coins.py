#!/usr/bin/env python3
"""Krypto-Kurse in Euro für die 1.000 größten Coins, Quelle CoinGecko.

Läuft nur, wenn ein kostenloser Demo-Schlüssel als GitHub-Secret COINGECKO_KEY hinterlegt ist (10.000 Abrufe im
Monat, gebraucht werden rund 5.000: vier Seiten und die Wechselkurse je Lauf, dazu der Verlauf in hist.py). Bedingungen: nicht kommerziell, und der Hinweis „Data provided by CoinGecko“
mit Link muss sichtbar sein (steht in der Fußzeile).
Ergebnis in market.json: "coins": {"BTC": [Kurs in EUR, "Bitcoin"]}, "coinsT": Zeitpunkt.
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timezone

from eu import page as published
from eu import say

URL = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=eur&order=market_cap_desc&per_page=250&page={}"
RATES = "https://api.coingecko.com/api/v3/exchange_rates"
PAGES = 4
# Gängige Coins bei deutschen Brokern, nur zur Kontrolle nach jedem Lauf
PROBE = ("BTC ETH SOL XRP ADA DOGE DOT LTC BCH LINK AVAX SUI TRX SHIB XLM UNI AAVE ATOM NEAR ALGO ETC FIL ICP HBAR POL XTZ GRT SAND MANA AXS "
         "CRV COMP SNX YFI SKY 1INCH ENJ BAT ZRX SUSHI ANKR CHZ PEPE ARB OP APT INJ TAO RENDER FET BNB USDC TON KAS VET IOTA XMR DASH ZEC NEO").split()


def read(page: int, key: str) -> list:
    req = urllib.request.Request(URL.format(page), headers={"x-cg-demo-api-key": key, "Accept": "application/json", "User-Agent": "Depot-Cockpit"})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        return json.load(r)


def rates() -> dict[str, float]:
    """Euro je Einheit Währung, dazu Gold (XAU) und Silber (XAG) je Unze, alle paar Minuten neu. Leer ohne Schlüssel oder bei einem Ausfall."""
    key = os.environ.get("COINGECKO_KEY", "").strip()
    if not key:
        return {}
    try:
        req = urllib.request.Request(RATES, headers={"x-cg-demo-api-key": key, "Accept": "application/json", "User-Agent": "Depot-Cockpit"})
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
            x = json.load(r)["rates"]
        eur = float(x["eur"]["value"])
        return {c.upper(): eur / float(v["value"]) for c, v in x.items() if v.get("type") in ("fiat", "commodity") and float(v["value"]) > 0}
    except Exception as e:  # noqa: BLE001
        say("warning", f"Laufende Kurse fehlen, es gelten die der EZB und der Börsen: {type(e).__name__}: {e}")
        return {}


def previous() -> dict:
    """Bei einem Ausfall gilt der zuletzt veröffentlichte Stand."""
    try:
        old = json.loads(published("market.json"))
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


if __name__ == "__main__":
    print(coins())
