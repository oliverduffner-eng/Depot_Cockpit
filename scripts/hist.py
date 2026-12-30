#!/usr/bin/env python3
"""Tagesschlusskurse aller Wertpapiere und der größten Coins, einmal je Handelstag nach Börsenschluss.

Quelle für Wertpapiere ist Sparcero (Tageskurse der EU-Börsen ab September 2025, in Euro), für Krypto CoinGecko
(ein Jahr zurück, danach schreibt das Skript selbst fort).
Ergebnis im Ordner verlauf/ (liegt im Zwischenspeicher von GitHub, nicht im Repo):
  h/<Fach>.json  {"US0231351067": [[Wochenschlüsse], [letzte 90 Tage], [50-Tage, 200-Tage, RSI, 52W-Hoch, 52W-Tief]]}
                 Beide Reihen enden am letzten Tag, kürzere beginnen später. Coins heißen "C:BTC", Gold "XAU", Silber "XAG" (je Unze, dazu "XAUUSD" und "XAGUSD" in Dollar),
                 Indizes "SPX", "NDX" und "DAX", gemessen an ETFs (index).
  meta.json      Handelstage und Wochen (jeweils Montag) zu den Reihen, Kennung und Anzahl
  isins.json, krypto.json  Gedächtnis für den nächsten Lauf
Alle Reihen stehen in Euro. Die Kennzahlen rechnen in der Heimatwährung (US-Aktien in Dollar) und stehen umgerechnet
zum letzten Wechselkurs (meta.json, Feld fx) in Euro. So stimmt der Abstand zur 200-Tage-Linie mit dem überein, was andere Seiten zeigen.
Splits werden erkannt und herausgerechnet, einzelne Ausreißer übergangen, bei neuer ISIN wird der alte Verlauf angehängt.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import coins
import eu
from eu import GOLD, INDEX, OZ, SILVER, say, silver_oz

CANDLES = "https://mifid.sparcero.com/api/1.0/cgi/candles/"
CHART = "https://api.coingecko.com/api/v3/coins/{}/market_chart?vs_currency=eur&days=365"
DIR = Path(__file__).resolve().parents[1] / "verlauf"
START = "2025-09-08"
FACHER = 4096  # so viele Dateien, damit ein Depot nur kleine Teile lädt
# Reihenfolge der Börsen: Tradegate zuerst, weil der Schluss um 22 Uhr auch für US-Aktien passt
ORDER = ["TGAT", "XETR", "LSSI", "XHAM", "XSTU", "XFRA", "XMUN", "XDUS", "XHAN"]
CALENDAR = ["IE00B4L5Y983", "DE0007164600", "US67066G1040", "US0378331005", "DE0008404005"]
# Neue ISIN -> alte ISIN nach Umfirmierung oder Umtausch 1:1. Der alte Verlauf wird vorn angehängt, wenn die Kurse zusammenpassen.
SUCC = {"CH1499059983": "CH0012032048", "DE000FRE5EN2": "DE0005785604", "US30233Q1085": "US30231G1022", "BMG162371022": "CA11271J1075"}
DAILY = ("USD", "GBP", "CHF", "JPY", "CAD", "AUD", "HKD", "DKK", "SEK", "NOK")  # Wechselkurse je Tag für die Kurven im Cockpit
HOME = {**dict.fromkeys(("US", "KY", "BM", "VG", "MH", "PA", "LR", "PR"), "USD"), "CA": "CAD", "GB": "GBP", "GG": "GBP", "JE": "GBP", "IM": "GBP", "CH": "CHF", "LI": "CHF",
        "DK": "DKK", "SE": "SEK", "NO": "NOK", "JP": "JPY", "HK": "HKD", "CN": "HKD", "AU": "AUD", "NZ": "NZD", "SG": "SGD", "KR": "KRW", "IN": "INR", "IL": "ILS",
        "ZA": "ZAR", "BR": "BRL", "MX": "MXN", "PL": "PLN", "CZ": "CZK", "HU": "HUF", "RO": "RON", "TR": "TRY", "IS": "ISK"}
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
PRODUCT = re.compile(r"NLEX|NLBNP|CH1[1-9]|FREX|DE000[B-Z]|IT00279")  # Hebelprodukte, in den Meldungen weggelassen
SPLITS = (2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)
STAT = {"n": 0, "bytes": 0, "left": "", "leftB": ""}
LOCK = threading.Lock()


def expected(now: datetime | None = None) -> str:
    """Letzter Börsentag, dessen Schlusskurse fertig sind: heute ab 23 Uhr, sonst der Vortag; am Wochenende Freitag."""
    t = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo("Europe/Berlin"))
    d = t.date() if t.hour >= 23 else t.date() - timedelta(days=1)
    while d.weekday() > 4:
        d -= timedelta(days=1)
    return d.isoformat()


def fach(key: str) -> str:
    h = 0
    for c in key:
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    return f"{h % FACHER:03x}"


def api(params: dict, key: str) -> dict:
    url = CANDLES + "?" + urllib.parse.urlencode(params, safe=":,")
    for k in range(6):
        try:
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "Depot-Cockpit", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=180) as r:  # noqa: S310
                raw = r.read()
                with LOCK:
                    STAT["n"] += 1
                    STAT["bytes"] += len(raw)
                    STAT["left"] = r.headers.get("X-RateLimit-Remaining-Day", "")
                    STAT["leftB"] = r.headers.get("X-RateLimit-Remaining-Day-Bytes", "")
                return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            wait = int(e.headers.get("Retry-After") or 0) if e.code == 429 else 0
            if e.code not in (429, 500, 502, 503, 504) or wait > 300:
                raise
            time.sleep(max(wait, 3 * (k + 1)))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
            time.sleep(3 * (k + 1))
    raise RuntimeError("Dienst antwortet nicht")


def candles(pairs: list[str], key: str, fields: str = "c", **kw) -> list[dict]:
    """Reihen in Euro oder in Prozent (Anleihen)."""
    r = api({"pairs": ",".join(pairs), "interval": "1d", "fields": fields, **kw}, key)
    return [s for s in r.get("series") or [] if s.get("currency") == "EUR" or s.get("unit") == "percent"]


day_of = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")  # noqa: E731


# ---------- Rechnen ----------
def clean(c: list) -> list:
    """Einzelner Tag weit daneben, davor und danach gleich: Ausreißer der Quelle."""
    idx = [i for i, v in enumerate(c) if v is not None]
    for a, i, b in zip(idx, idx[1:], idx[2:]):
        p, v, q = c[a], c[i], c[b]
        if p and q and abs(p - q) < 0.15 * max(p, q) and (v > 1.4 * max(p, q) or v < 0.71 * min(p, q)):
            c[i] = None
    return c


def jumps(c: list) -> list[tuple[int, float]]:
    """Sprünge, die nach Split aussehen: [(Tag, Faktor)], Faktor 4 = aus einer Aktie wurden vier."""
    out = []
    idx = [i for i, v in enumerate(c) if v is not None]
    for a, b in zip(idx, idx[1:]):
        if b - a > 5 or min(c[a], c[b]) < 0.5:  # Pennystocks springen auch ohne Split auf das Doppelte
            continue
        r = c[a] / c[b]
        for n in SPLITS:
            tol = 0.04 if n == 2 else 0.06
            if abs(r / n - 1) < tol:
                out.append((b, float(n)))
                break
            if abs(r * n - 1) < tol:
                out.append((b, 1 / n))
                break
    return out


def is_split(vol: dict[int, float], j: int, n: float, limit: float = 5) -> tuple[bool, float, float]:
    """Ein Split ändert die gehandelten Stücke im selben Verhältnis, der Umsatz in Euro bleibt etwa gleich. Bei einem Kurssturz vervielfacht er sich.
    Rückgabe: Urteil, Umsatz danach und Umsatz am Tag selbst, jeweils im Verhältnis zu vorher (Split: beides nahe 1).
    Ohne regelmäßigen Handel lässt sich das nicht unterscheiden, dann bleibt der Kurs, wie er ist."""
    before = [vol[i] for i in range(j - 20, j) if vol.get(i)]
    after = [vol[i] for i in range(j + 1, j + 21) if vol.get(i)]
    if len(before) < 12 or len(after) < 3 or len(after) < 0.6 * min(20, max(vol) - j):
        return False, 0, 0
    b = median(before) * n
    x, y = median(after) / b, vol.get(j, 0) / b
    return 0.1 < x < 4 and y < limit, x, y


def rsi(c: list[float], n: int = 14) -> float | None:
    """RSI nach Wilder."""
    d = [y - x for x, y in zip(c, c[1:])]
    if len(d) < n + 1:
        return None
    up = sum(x for x in d[:n] if x > 0) / n
    dn = -sum(x for x in d[:n] if x < 0) / n
    for x in d[n:]:
        up = (up * (n - 1) + max(x, 0)) / n
        dn = (dn * (n - 1) + max(-x, 0)) / n
    return 100.0 if dn == 0 else 100 - 100 / (1 + up / dn)


g5 = lambda v: float(f"{v:.5g}")  # noqa: E731


def numbers(full: list[float], year: int = 252) -> list:
    """50- und 200-Tage-Linie, RSI, 52-Wochen-Hoch und -Tief."""
    r = rsi(full)
    y = full[-year:]
    return [sum(full[-50:]) / 50 if len(full) >= 50 else None, sum(full[-200:]) / 200 if len(full) >= 200 else None, r, max(y), min(y)]


def entry(c: list, week_end: list[int], fx: list[float] | None = None, m: list | None = None) -> list | None:
    """Aus Tagesschlüssen (None = kein Handel) wird der Eintrag für das Cockpit. fx: Euro je Einheit der Heimatwährung an jedem Tag."""
    idx = [i for i, v in enumerate(c) if v is not None]
    if len(idx) < 2 or len(c) - 1 - idx[-1] > 45:
        return None
    f, last, full = idx[0], None, []
    for v in c[f:]:
        last = v if v is not None else last
        full.append(last)
    w = [g5(full[i - f]) for i in week_end if i >= f]
    d = [g5(v) for v in full[-90:]] if sum(1 for v in c[-90:] if v is not None) >= 30 else []
    if m is None:
        m = numbers([v / x for v, x in zip(full, fx[f:])]) if fx else numbers(full)
    k = fx[-1] if fx else 1
    return [w, d, [round(v, 1) if i == 2 else g5(v * k) if v is not None else None for i, v in enumerate(m)] if m[2] is not None else [None if v is None else g5(v * k) for v in m]]


def ecb(days: list[str]) -> dict[str, list[float]]:
    """Euro je Einheit Fremdwährung an jedem Handelstag, aus den Referenzkursen der EZB."""
    raw = urllib.request.urlopen(urllib.request.Request(ECB, headers={"User-Agent": "Depot-Cockpit"}), timeout=60).read()  # noqa: S310
    text = zipfile.ZipFile(io.BytesIO(raw)).read("eurofxref-hist.csv").decode("utf-8")
    rows = {r["Date"]: r for r in csv.DictReader(io.StringIO(text), skipinitialspace=True) if "2025-08-20" <= r["Date"]}
    out = {}
    for c in set(HOME.values()):
        last, vals = None, []
        old = [d for d in sorted(rows) if d < days[0]]
        for d in old[-5:] + days:
            v = (rows.get(d) or {}).get(c) or ""
            last = 1 / float(v) if v not in ("", "N/A") else last
            vals.append(last)
        vals = vals[len(old[-5:]):]
        if all(vals):
            out[c] = vals
    return out


# ---------- Wertpapiere ----------
class Build:
    def __init__(self, key: str, days: list[str], fx: dict[str, list[float]] | None = None):
        self.key, self.days, self.at, self.fx = key, days, {d: i for i, d in enumerate(days)}, fx or {}
        self.week_end = [i for i, d in enumerate(days) if i + 1 == len(days) or date.fromisoformat(days[i + 1]).isocalendar()[:2] != date.fromisoformat(d).isocalendar()[:2]]
        self.weeks = [(date.fromisoformat(days[i]) - timedelta(days=date.fromisoformat(days[i]).weekday())).isoformat() for i in self.week_end]
        self.splits: list[str] = []
        self.crashes: list[str] = []
        self.span = {"from": days[0], "to": days[-1]}

    def closes(self, batch: list[tuple[str, list[str]]]) -> tuple[dict[str, list], dict[str, str], set[str]]:
        """Schlusskurse je Tag. Fehlen der ersten Börse mehr als 10 % der Tage, füllt die nächste die Lücken."""
        n = len(self.days)
        got = {i: [None] * n for i, _ in batch}
        src: dict[str, str] = {}
        pct: set[str] = set()
        for rnd in range(3):
            pairs = [f"{m[rnd]}:{i}" for i, m in batch if rnd < len(m) and (rnd == 0 or sum(v is not None for v in got[i]) < 0.9 * n)]
            if not pairs:
                break
            for s in candles(pairs, self.key, **self.span):
                c = got.get(s["isin"])
                if c is None:
                    continue
                src.setdefault(s["isin"], s["operatingVenue"])
                if s.get("unit") == "percent":
                    pct.add(s["isin"])
                for t, v in s["candles"]:
                    k = self.at.get(day_of(t))
                    if k is not None and v and c[k] is None:
                        c[k] = float(v)
        return got, src, pct

    def unsplit(self, isin: str, c: list, mic: str) -> list:
        found = []
        for j, n in jumps(c):
            if isin[:2] in ("XS", "JE") and 0.3 < n < 3.5:  # gehebelte Produkte halbieren oder verdoppeln sich auch ohne Split
                continue
            a, b = max(0, j - 25), min(len(self.days) - 1, j + 25)
            vol = {}
            for s in candles([f"{mic}:{isin}"], self.key, "c,v", **{"from": self.days[a], "to": self.days[b]}):
                for t, _, v in s["candles"]:
                    vol[self.at.get(day_of(t), -1)] = v or 0
            found.append((j, n, *is_split(vol, j, n, 99 if isin.startswith("JP") else 5)))  # Tokio begrenzt Tagesverluste, dort halbiert sich nur ein Split
        up = [n > 1 for _, n, yes, *_ in found if yes]
        odd = len(up) > 2 or len(set(up)) > 1  # hin und zurück oder mehr als zwei: ein Zockerwert, keine Splits
        for j, n, yes, x, y in found:
            if yes and not odd:
                c = [v / n if v is not None and i < j else v for i, v in enumerate(c)]
            if x:
                with LOCK:
                    (self.splits if yes and not odd else self.crashes).append(f"{isin} {self.days[j]} {'1:' + str(round(n)) if n > 1 else str(round(1 / n)) + ':1'} ({x:.1f}, {y:.1f})")
        return c

    def chain(self, isin: str, c: list) -> list:
        """Verlauf der alten ISIN vorn anhängen, wenn der Übergang ohne Sprung passt."""
        old = SUCC[isin]
        o = self.unsplit(old, clean(self.closes([(old, ORDER[:3])])[0][old]), "TGAT")
        a, b = [i for i, v in enumerate(o) if v is not None], [i for i, v in enumerate(c) if v is not None]
        if not a or not b:
            return c
        last = max((i for i in a if i <= b[0]), default=None)
        if last is None or b[0] - last > 8 or abs(c[b[0]] / o[last] - 1) > 0.1:
            say("warning", f"Neue ISIN {isin}: Verlauf von {old} passt nicht")
            return c
        return [v if v is not None else (o[i] if i <= b[0] else None) for i, v in enumerate(c)]

    def batch(self, batch) -> dict[str, list]:
        got, src, pct = self.closes(batch)
        out = {}
        for isin, c in got.items():
            c = clean(c)
            if isin in src and isin not in pct:
                c = self.unsplit(isin, c, src[isin])
            if isin in SUCC:
                c = self.chain(isin, c)
            e = entry(c, self.week_end, None if isin in pct else self.fx.get(HOME.get(isin[:2], "")))
            if e:
                out[isin] = e
        return out


def universe(key: str, old: dict[str, list[str]]) -> dict[str, list[str]]:
    """ISIN -> Börsen mit Euro- oder Prozentkurs, die bevorzugte zuerst. Bekannte Werte ohne neuen Handel bleiben dabei."""
    out = {}
    for line in eu.download(key):
        line = line.strip()
        if not line:
            continue
        for isin, venues in eu.entries(json.loads(line)):
            if not eu.ISIN.match(isin) or eu.certificate(isin, set(venues)):
                continue
            m = [mic for mic, cur in venues.items() if isinstance(cur, dict) and ("EUR" in cur or any(isinstance(x, dict) and x.get("unit") == "percent" for x in cur.values()))]
            if m:
                out[isin] = sorted(m, key=lambda x: (ORDER.index(x) if x in ORDER else 99, x))[:4]
    for isin, m in old.items():
        out.setdefault(isin, m)
    return out


def index(b: Build, c: list, plain: list, div: float) -> list:
    """Verlauf eines US-Index ohne Einfluss des Wechselkurses, am letzten Tag gleich dem Kurs des abgesicherten ETF (c).
    Der abgesicherte ETF liefert die Tagesbewegung, der normale ETF in Dollar die Höhe. Ihr Verhältnis, geglättet über vier Wochen, rechnet die Kosten
    der Absicherung heraus. div: Dividenden im Jahr, die im ETF stecken, im Index aber nicht."""
    rel = [u / x / v if u and v else None for u, v, x in zip(plain, c, b.fx["USD"])]
    q, last = [], None
    for i in range(len(c)):
        w = [x for x in rel[max(0, i - 10):i + 11] if x]
        last = median(w) if w else last
        q.append(last)
    end = date.fromisoformat(b.days[-1])
    return [v * r / q[-1] * (1 + div) ** ((end - date.fromisoformat(d)).days / 365) if v and r else None for v, r, d in zip(c, q, b.days)]


def extras(b: Build) -> dict[str, list]:
    """Gold und Silber je Unze, dazu die Indizes."""
    got, _, _ = b.closes([(GOLD, ["XETR", "TGAT", "XSTU"]), (SILVER, ["XETR", "TGAT", "XSTU"])])
    gold = [v * OZ if v else None for v in clean(got[GOLD])]
    silver = [v / silver_oz(d) if v else None for v, d in zip(clean(got[SILVER]), b.days)]
    pairs = [("XAU", gold), ("XAG", silver)]
    if usd := b.fx.get("USD"):
        pairs += [(k + "USD", [v / x if v else None for v, x in zip(c, usd)]) for k, c in pairs[:2]]
    out = {k: e for k, c in pairs if (e := entry(c, b.week_end))}
    # US-Indizes mit dem Schluss um 22 Uhr (Tradegate), DAX mit dem Schluss von Xetra
    got, _, _ = b.closes([(i, ["XETR", "TGAT", "XSTU"] if k == "DAX" else ["TGAT", "XETR", "XSTU"]) for k, (h, p, _) in INDEX.items() for i in (h, p) if i])
    for k, (isin, plain, div) in INDEX.items():
        c = clean(got[isin])
        if e := entry(index(b, c, clean(got[plain]), div) if plain and "USD" in b.fx else c, b.week_end):
            out[k] = e
    return out


# ---------- Krypto ----------
def crypto(b: Build, state: dict, budget: int = 420) -> tuple[dict[str, list], dict]:
    """Ein Jahr zurück einmalig je Coin holen, danach jeden Tag den Schlusskurs anhängen."""
    key = os.environ.get("COINGECKO_KEY", "").strip()
    if not key:
        return {}, state
    top, seen = [], set()
    for page in (1, 2, 3, 4):
        for c in coins.read(page, key):
            s, p = str(c.get("symbol") or "").upper(), c.get("current_price")
            if s and p and s not in seen:
                seen.add(s)
                top.append((s, c["id"], float(p)))
    probe = set(coins.PROBE)
    want = [x for i, x in enumerate(top) if i < 300 or x[0] in probe or x[0] in state]
    today, new, bad = b.days[-1], 0, 0
    for s, cid, p in want:
        st = state.get(s)
        if not st or st.get("id") != cid:
            if new >= budget:
                continue
            new += 1
            try:
                req = urllib.request.Request(CHART.format(urllib.parse.quote(cid)), headers={"x-cg-demo-api-key": key, "User-Agent": "Depot-Cockpit"})
                with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
                    pts = json.load(r).get("prices") or []
                st = {"id": cid, "p": {}}
                for ms, v in pts:
                    t = datetime.fromtimestamp(ms / 1000, timezone.utc)
                    if v:  # der Punkt um 0 Uhr ist der Schluss des Vortags
                        st["p"][(t - timedelta(hours=1)).strftime("%Y-%m-%d")] = g5(v)
                state[s] = st
            except Exception as e:  # noqa: BLE001
                bad += 1
                if bad > 8:
                    say("warning", f"Krypto-Verlauf abgebrochen nach {new} Coins: {type(e).__name__}: {e}")
                    break
            time.sleep(0.75)
            continue
        if today == datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat():
            st["p"][today] = g5(p)
    out = {}
    for s, st in state.items():
        p = sorted((d, v) for d, v in st["p"].items() if d <= today)
        if len(p) < 30:
            continue
        every, (d0, v0) = [p[0][1]], p[0]  # Kennzahlen über alle Kalendertage, fehlende Wochenenden dazwischen
        for d1, v1 in p[1:]:
            gap = (date.fromisoformat(d1) - date.fromisoformat(d0)).days
            every += [v0 + (v1 - v0) * i / gap for i in range(1, gap + 1)]
            d0, v0 = d1, v1
        e = entry([st["p"].get(d) for d in b.days], b.week_end, None, numbers(every, 365))
        if e:
            out["C:" + s] = e
    say("notice", f"Krypto-Verlauf: {len(out)} Coins, {new} neu geholt, {bad} Fehler")
    return out, state


# ---------- Ablauf ----------
def load(name: str, default):
    try:
        return json.loads((DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def main(limit: int | None = None) -> int:
    key = os.environ.get("SPARCERO_KEY", "").strip()
    if not key:
        say("notice", "Kein Schlüssel hinterlegt, Tageskurse übersprungen.")
        return 0
    t0, ask = time.time(), expected()
    cal: set[str] = set()
    for s in candles([f"{m}:{i}" for i in CALENDAR for m in ("TGAT", "XETR")], key, **{"from": START, "to": ask}):
        cal.update(day_of(c[0]) for c in s["candles"])
    days = sorted(d for d in cal if START <= d <= ask)
    if len(days) < 200:
        raise RuntimeError(f"nur {len(days)} Handelstage")
    b = Build(key, days, ecb(days))
    uni = universe(key, load("isins.json", {}))
    todo = sorted(uni.items(), key=lambda x: (x[1][0], x[0]))[:limit]
    parts = [todo[i:i + 100] for i in range(0, len(todo), 100)]
    data: dict[str, list] = {}
    fails = 0
    with ThreadPoolExecutor(6) as ex:
        for f in [ex.submit(b.batch, p) for p in parts]:
            try:
                data.update(f.result())
            except Exception as e:  # noqa: BLE001
                fails += 1
                if fails == 1:
                    say("warning", f"Teil fehlgeschlagen: {type(e).__name__}: {e}")
    if fails > len(parts) * 0.05:
        raise RuntimeError(f"{fails} von {len(parts)} Teilen fehlgeschlagen, der alte Verlauf bleibt")
    n = len(data)
    data.update(extras(b))
    kr, state = crypto(b, load("krypto.json", {}))
    data.update(kr)
    boxes: dict[str, dict] = {}
    for k in sorted(data):
        boxes.setdefault(fach(k), {})[k] = data[k]
    new = DIR.with_name("verlauf_neu")
    shutil.rmtree(new, ignore_errors=True)
    (new / "h").mkdir(parents=True)
    size = 0
    for f, x in boxes.items():
        raw = json.dumps(x, separators=(",", ":"))
        size += len(raw)
        (new / "h" / f"{f}.json").write_text(raw, encoding="utf-8")
    meta = {"v": datetime.now(timezone.utc).strftime("%y%m%d%H%M"), "ask": ask, "n": n, "f": FACHER, "d": b.days[-90:], "w": b.weeks, "fx": {c: g5(v[-1]) for c, v in sorted(b.fx.items())},
            "fxd": {c: [g5(x) for x in b.fx[c][-90:]] for c in DAILY if c in b.fx}}
    (new / "meta.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
    (new / "isins.json").write_text(json.dumps({i: uni[i] for i in data if i in uni}, separators=(",", ":")), encoding="utf-8")
    (new / "krypto.json").write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    shutil.rmtree(DIR, ignore_errors=True)
    new.rename(DIR)
    say("notice", f"Tageskurse bis {b.days[-1]}: {n} von {len(todo)} Werten, {len(b.days)} Handelstage, {len(boxes)} Dateien, {size / 1e6:.1f} MB, "
        f"größte {max(p.stat().st_size for p in (DIR / 'h').iterdir()) // 1024} KB. {STAT['n']} Abrufe, {STAT['bytes'] / 1e6:.0f} MB geladen, "
        f"heute noch frei: {STAT['left']} Abrufe, {int(STAT['leftB'] or 0) / 1e6:.0f} MB. Dauer {time.time() - t0:.0f} s. Fehlteile: {fails}")
    stock = lambda a: ", ".join(x for x in sorted(a) if not PRODUCT.match(x))[:15000]  # noqa: E731
    say("notice", f"{len(b.splits)} Splits herausgerechnet, davon Aktien, ETFs und Fonds (Umsatz danach und am Tag, Split nahe 1): {stock(b.splits)}")
    say("notice", f"{len(b.crashes)} ähnliche Kurssprünge, die kein Split sind: {stock(b.crashes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else None))
