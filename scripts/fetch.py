#!/usr/bin/env python3
"""Holt Kurse und Kennzahlen für das Depot-Cockpit.

Liest die Kürzel aus config/symbols.txt, ergänzt Indizes, VIX, Gold, Silber
und die nötigen Wechselkurse und schreibt alles nach site/data/market.json.
Quelle ist Yahoo Finance (über yfinance), bei Ausfällen Stooq als Ersatz.
Es stehen keine Stückzahlen oder Beträge in dieser Datei.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

import coins
import eu

try:
    import yfinance as yf
except ImportError:  # pragma: no cover - nur lokal ohne Paket
    yf = None

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "config" / "symbols.txt"
HMAP = ROOT / "config" / "isin-map.txt"
OUT = ROOT / "site" / "data" / "market.json"
HIST = ROOT / "site" / "data" / "history.json"

# Marktdaten, die das Dashboard immer braucht
MARKET = {
    "spx": "^GSPC",    # S&P 500
    "dax": "^GDAXI",   # DAX
    "ndx": "^NDX",     # Nasdaq 100
    "vix": "^VIX",     # Volatilitätsindex
    "gold": "GC=F",    # Gold, USD je Feinunze (Future)
    "silver": "SI=F",  # Silber, USD je Feinunze (Future)
}
FX_ALWAYS = ["USD", "CHF", "GBP"]

# Währung nach Börsenendung (Yahoo-Format)
SUFFIX_CUR = {
    "DE": "EUR", "F": "EUR", "PA": "EUR", "AS": "EUR", "MI": "EUR", "BR": "EUR",
    "LS": "EUR", "MC": "EUR", "VI": "EUR", "HE": "EUR", "IR": "EUR", "SG": "EUR",
    "DU": "EUR", "MU": "EUR", "BE": "EUR", "HM": "EUR", "HA": "EUR",
    "L": "GBX", "IL": "USD", "SW": "CHF", "TO": "CAD", "V": "CAD", "CO": "DKK",
    "ST": "SEK", "OL": "NOK", "HK": "HKD", "T": "JPY", "AX": "AUD", "WA": "PLN",
}


def guess_cur(sym: str) -> str:
    # Krypto im Yahoo-Format: BTC-EUR, ETH-USD
    if "-" in sym and sym.rsplit("-", 1)[1] in ("EUR", "USD", "GBP", "CHF"):
        return sym.rsplit("-", 1)[1]
    if sym.startswith("^") or sym.endswith("=F"):
        return "USD" if sym not in ("^GDAXI",) else "EUR"
    if "." in sym:
        return SUFFIX_CUR.get(sym.rsplit(".", 1)[1], "EUR")
    return "USD"


def norm_cur(c: str | None) -> str | None:
    if not c:
        return None
    if c in ("GBp", "GBX", "GBx"):
        return "GBX"
    return c.upper()


def read_symbols() -> list[str]:
    syms: list[str] = []
    if CFG.exists():
        for line in CFG.read_text(encoding="utf-8").splitlines():
            s = line.split("#", 1)[0].strip().upper()
            for part in s.replace(",", " ").split():
                if part and part not in syms:
                    syms.append(part)
    return syms


def rnd(x, n=4):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return round(x, n)


def rsi(close: pd.Series, n: int = 14):
    """RSI nach Wilder."""
    d = close.diff().dropna()
    if len(d) < n + 1:
        return None
    up = d.clip(lower=0).tolist()
    dn = (-d.clip(upper=0)).tolist()
    au = sum(up[:n]) / n
    ad = sum(dn[:n]) / n
    for u, v in zip(up[n:], dn[n:]):
        au = (au * (n - 1) + u) / n
        ad = (ad * (n - 1) + v) / n
    if ad == 0:
        return 100.0
    return 100 - 100 / (1 + au / ad)


def metrics(df: pd.DataFrame) -> dict | None:
    if df is None or df.empty or "Close" not in df:
        return None
    c = pd.to_numeric(df["Close"], errors="coerce").dropna()
    if c.empty:
        return None
    h = pd.to_numeric(df.get("High", c), errors="coerce").reindex(c.index).fillna(c)
    lo = pd.to_numeric(df.get("Low", c), errors="coerce").reindex(c.index).fillna(c)
    last = float(c.iloc[-1])
    prev = float(c.iloc[-2]) if len(c) > 1 else None
    year = c.index >= c.index[-1] - pd.Timedelta(days=365)
    return {
        "px": rnd(last),
        "prev": rnd(prev),
        "chg": rnd(last / prev - 1, 6) if prev else None,
        "sma50": rnd(c.iloc[-50:].mean()) if len(c) >= 50 else None,
        "sma200": rnd(c.iloc[-200:].mean()) if len(c) >= 200 else None,
        "rsi": rnd(rsi(c), 1),
        "hi52": rnd(h[year].max()),
        "lo52": rnd(lo[year].min()),
        "d": pd.Timestamp(c.index[-1]).strftime("%Y-%m-%d"),
        "spark": [rnd(v, 4) for v in c.iloc[-90:].tolist()],
    }


def yahoo_batch(tickers: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not tickers or yf is None:
        return out
    try:
        df = yf.download(
            tickers, period="15mo", interval="1d", auto_adjust=False,
            group_by="ticker", threads=True, progress=False,
        )
    except Exception as e:  # noqa: BLE001
        print(f"Sammelabruf fehlgeschlagen: {e}", file=sys.stderr)
        return out
    multi = isinstance(df.columns, pd.MultiIndex)
    for t in tickers:
        try:
            if multi:
                if t not in df.columns.get_level_values(0):
                    continue
                sub = df[t]
            else:
                sub = df
            m = metrics(sub)
            if m:
                out[t] = m
        except Exception as e:  # noqa: BLE001
            print(f"{t}: {e}", file=sys.stderr)
    return out


def yahoo_single(t: str) -> dict | None:
    if yf is None:
        return None
    for attempt in range(2):
        try:
            df = yf.Ticker(t).history(period="15mo", interval="1d", auto_adjust=False)
            m = metrics(df)
            if m:
                return m
        except Exception as e:  # noqa: BLE001
            print(f"{t} (einzeln): {e}", file=sys.stderr)
        time.sleep(2)
    return None


def stooq_symbol(t: str) -> str | None:
    fixed = {"^GSPC": "^spx", "^GDAXI": "^dax", "^NDX": "^ndx", "GC=F": "xauusd", "SI=F": "xagusd"}
    if t in fixed:
        return fixed[t]
    if t.startswith("EUR") and t.endswith("=X") and len(t) == 8:
        return t[:6].lower()
    if t.endswith(".DE"):
        return t[:-3].lower() + ".de"
    if "." not in t and not t.startswith("^") and "=" not in t:
        return t.replace("-", ".").lower() + ".us"
    return None


def stooq(t: str) -> dict | None:
    s = stooq_symbol(t)
    if not s:
        return None
    try:
        df = pd.read_csv(f"https://stooq.com/q/d/l/?s={s}&i=d")
        if "Close" not in df or df.empty:
            return None
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.set_index("Date").sort_index()
        df = df[df.index >= df.index[-1] - pd.Timedelta(days=460)]
        m = metrics(df)
        if m:
            m["src"] = "stooq"
        return m
    except Exception as e:  # noqa: BLE001
        print(f"{t} (Stooq): {e}", file=sys.stderr)
        return None


def read_map() -> dict[str, str]:
    """ISIN bzw. Krypto-Kürzel -> Yahoo-Kürzel ("-" = nicht handelbar)."""
    m: dict[str, str] = {}
    if HMAP.exists():
        for line in HMAP.read_text(encoding="utf-8").splitlines():
            parts = line.split("#", 1)[0].split()
            if len(parts) >= 2:
                m[parts[0].upper()] = parts[1].upper()
    return m


def reuse_history(tickers: list[str]) -> dict | None:
    """Der Wochenverlauf ändert sich nur einmal am Tag: Stand von der Seite übernehmen,
    wenn er von heute ist und dieselben Kürzel enthält. Schont Yahoo bei 30-Minuten-Läufen."""
    base = os.environ.get("PAGES_URL", "").rstrip("/")
    if not base:
        return None
    try:
        with urllib.request.urlopen(base + "/data/history.json", timeout=20) as r:
            old = json.load(r)
    except Exception as e:  # noqa: BLE001
        print(f"Kein alter Verlauf auf der Seite ({e}) – wird neu geholt.")
        return None
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if str(old.get("updated", ""))[:10] == today and sorted(old.get("asked", [])) == sorted(tickers):
        return old
    return None


def weekly_history(tickers: list[str]) -> dict | None:
    """Wochenschlusskurse der letzten 6 Jahre, für den Vermögensverlauf im Dashboard."""
    if not tickers or yf is None:
        return None
    try:
        df = yf.download(
            tickers, period="6y", interval="1wk", auto_adjust=False,
            group_by="ticker", threads=True, progress=False,
        )
    except Exception as e:  # noqa: BLE001
        print(f"Verlauf fehlgeschlagen: {e}", file=sys.stderr)
        return None
    if df is None or df.empty:
        return None
    multi = isinstance(df.columns, pd.MultiIndex)
    dates = [pd.Timestamp(x).strftime("%Y-%m-%d") for x in df.index]
    prices = {}
    for t in tickers:
        try:
            if multi:
                if t not in df.columns.get_level_values(0):
                    continue
                c = pd.to_numeric(df[t]["Close"], errors="coerce")
            else:
                c = pd.to_numeric(df["Close"], errors="coerce")
            vals = [None if pd.isna(v) else rnd(v, 4) for v in c.tolist()]
            if any(v is not None for v in vals):
                prices[t] = vals
        except Exception as e:  # noqa: BLE001
            print(f"{t} (Verlauf): {e}", file=sys.stderr)
    return {"w": dates, "p": prices}


def currency_of(t: str) -> str:
    """Währung: bei London fragen wir Yahoo, sonst reicht die Börsenendung."""
    if t.endswith(".L") and yf is not None:
        try:
            c = norm_cur(yf.Ticker(t).fast_info.get("currency"))
            if c:
                return c
        except Exception:  # noqa: BLE001
            pass
    return guess_cur(t)


def main() -> int:
    user = read_symbols()
    base = list(MARKET.values())
    curs = {t: currency_of(t) for t in user}
    need_fx = set(FX_ALWAYS)
    for c in curs.values():
        c2 = "GBP" if c == "GBX" else c
        if c2 != "EUR":
            need_fx.add(c2)
    fx_tickers = [f"EUR{c}=X" for c in sorted(need_fx)]

    all_t = []
    for t in base + user + fx_tickers:
        if t not in all_t:
            all_t.append(t)

    print(f"Hole {len(all_t)} Werte …")
    data = yahoo_batch(all_t)
    for t in all_t:
        if t in data:
            continue
        m = yahoo_single(t) or stooq(t)
        if m:
            data[t] = m

    fx = {}
    for c in sorted(need_fx):
        m = data.get(f"EUR{c}=X")
        if m and m.get("px"):
            fx[c] = rnd(1 / m["px"], 6)  # EUR je 1 Einheit Fremdwährung

    q = {}
    for t in base + user:
        m = data.get(t)
        if not m:
            continue
        m["cur"] = curs.get(t) or guess_cur(t)
        q[t] = m

    missing = [t for t in base + user if t not in q]
    payload = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "Yahoo Finance (yfinance), Ersatz Stooq",
        "market": MARKET,
        "fx": fx,
        "q": q,
        "missing": missing,
        "isin": read_map(),
        **eu.prices(),
        **coins.coins(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    rate = {"EUR": 1.0, **fx, "GBX": (fx.get("GBP") or 0) / 100}
    eur = {t: m["px"] * rate[m["cur"]] for t, m in q.items() if m.get("px") and rate.get(m["cur"])}
    if payload.get("eu"):
        eu.compare(payload["isin"], eur)
    if payload.get("coins"):
        coins.compare(payload["coins"], eur)

    # Wochenverlauf (6 Jahre) für den Reiter „Verlauf“, inkl. verkaufter Wertpapiere aus isin-map.txt
    hmap = read_map()
    extra = [t for t in dict.fromkeys(hmap.values()) if t != "-" and t not in all_t]
    hcurs = {t: curs.get(t) or (currency_of(t) if t in extra else guess_cur(t)) for t in all_t + extra}
    hfx = sorted({("GBP" if c == "GBX" else c) for c in hcurs.values()} - {"EUR"} - set(need_fx))
    hist_t = all_t + extra + [f"EUR{c}=X" for c in hfx]
    hist = reuse_history(hist_t)
    if hist:
        print("Verlauf von heute übernommen.")
    else:
        hist = weekly_history(hist_t)
        if hist:
            hist["updated"] = payload["updated"]
            hist["asked"] = sorted(hist_t)
            hist["isin"] = hmap
            hist["cur"] = {t: hcurs.get(t) or guess_cur(t) for t in hist["p"] if not t.endswith("=X")}
            print(f"Verlauf: {len(hist['p'])} Werte, {len(hist['w'])} Wochen; ohne Verlauf: "
                  + (", ".join(t for t in hist_t if t not in hist["p"]) or "keine"))
    if hist:
        HIST.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print(f"{len(q)} Werte geschrieben, Wechselkurse: {', '.join(f'{k}={v}' for k, v in fx.items())}")
    for t in base + user:
        m = q.get(t)
        if m:
            print(f"  {t:10} {m['px']:>12} {m['cur']:4} 200T={m['sma200']} RSI={m['rsi']} Stand {m['d']}")
    if missing:
        print("Ohne Daten: " + ", ".join(missing))
    # Ein Lauf ohne jeden Kurs gilt als Fehler, damit GitHub Bescheid gibt.
    return 0 if q else 1


if __name__ == "__main__":
    sys.exit(main())
