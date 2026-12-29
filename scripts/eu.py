#!/usr/bin/env python3
"""Kurse für alle in Deutschland gehandelten Wertpapiere, nach ISIN und in Euro.

Börsen in der EU müssen ihre Handelsdaten 15 Minuten nach Veröffentlichung kostenlos bereitstellen
(MiFIR Art. 13). Sparcero sammelt sie und gibt sie kostenlos weiter. Weitergeben darf man sie, solange
niemand dafür bezahlt; der Hinweis „Data by Sparcero“ muss sichtbar sein (steht in der Fußzeile).

Läuft nur, wenn der Schlüssel als GitHub-Secret SPARCERO_KEY hinterlegt ist. Ohne Schlüssel passiert nichts.
Ergebnis: site/data/eu/<Land>.json = {"d": "2026-12-29", "p": {"US0231351067": [256.4, 0]}}
          (Kurs in EUR, Alter in Tagen vor d). Das Cockpit lädt nur die Länder, die es braucht.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://mifid.sparcero.com/api/1.0"
URL = BASE + "/files/last-prices.jsonl.gz"
OUT = Path(__file__).resolve().parents[1] / "site" / "data" / "eu"
ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$")
# Deutsche Handelsplätze: Xetra, Tradegate, Hamburg (mit LS Exchange), Lang & Schwarz, gettex/München,
# Frankfurt, Stuttgart, Düsseldorf, Hannover, Berlin
DE = {"XETR", "TGAT", "XHAM", "LSSI", "XMUN", "XFRA", "XSTU", "XDUS", "XHAN", "XBER"}
MAX_AGE = 10  # Tage


def say(kind: str, text: str) -> None:
    """Meldung, die auf GitHub oben am Lauf steht (dort ohne Durchsuchen des Protokolls lesbar)."""
    if os.environ.get("GITHUB_ACTIONS"):
        text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        print(f"::{kind} title=Kurse nach ISIN::{text}")
    else:
        print(text, file=sys.stderr if kind == "warning" else sys.stdout)


def certificate(isin: str, mics: set[str]) -> bool:
    """Zertifikate und Hebelprodukte (DE000 + Buchstabe) weglassen, Aktien wie BASF (auf Xetra) behalten."""
    return isin.startswith("DE000") and isin[5].isalpha() and isin[5] != "A" and not mics & {"XETR", "TGAT"}


def pick(venues: dict, now: float) -> tuple[float, float] | None:
    """Neuester Euro-Kurs, deutsche Handelsplätze zuerst. Ein Ausreißer am selben Tag wird übergangen."""
    c = []
    for mic, curs in venues.items():
        x = curs.get("EUR") if isinstance(curs, dict) else None
        try:
            p, t = float(x["p"]), float(x["t"])
        except (TypeError, KeyError, ValueError):
            continue
        if p > 0 and now - MAX_AGE * 86400 <= t <= now + 3600:
            c.append((mic in DE, t, p))
    if not c:
        return None
    if any(x[0] for x in c):
        c = [x for x in c if x[0]]
    c.sort(key=lambda x: -x[1])
    day = [p for _, t, p in c if c[0][1] - t < 86400]
    mid = sorted(day)[len(day) // 2]
    for _, t, p in c:
        if len(day) < 3 or abs(p / mid - 1) <= 0.1:
            return p, t
    return c[0][2], c[0][1]


def entries(obj):
    """Eine Zeile {"ISIN": …, "prices": {Börse: {Währung: {p, t}}}} oder die ganze Datei {ISIN: {Börse: …}}."""
    if not isinstance(obj, dict):
        return
    isin = obj.get("ISIN") or obj.get("isin")
    if isinstance(isin, str):
        yield isin, obj.get("prices") or {}
        return
    for k, v in obj.items():
        if ISIN.match(k) and isinstance(v, dict):
            yield k, v


HEAD: list[str] = []  # Anfang der Datei, falls das Format nicht passt


def build(lines, now: float) -> tuple[dict[str, dict], float]:
    out: dict[str, dict] = {}
    HEAD.clear()
    newest = 0.0
    today = datetime.fromtimestamp(now, timezone.utc).date()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if len(HEAD) < 3:
            HEAD.append(line[:500])
        for isin, venues in entries(json.loads(line)):
            if certificate(isin, set(venues)):
                continue
            r = pick(venues, now)
            if not r:
                continue
            p, t = r
            newest = max(newest, t)
            age = max(0, (today - datetime.fromtimestamp(t, timezone.utc).date()).days)
            out.setdefault(isin[:2], {})[isin] = [float(f"{p:.6g}"), age]
    return out, newest


def write(by: dict[str, dict], now: float, folder: Path = OUT) -> dict[str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    idx = {}
    for cc, p in sorted(by.items()):
        raw = json.dumps({"d": day, "p": dict(sorted(p.items()))}, separators=(",", ":"))
        (folder / f"{cc}.json").write_text(raw, encoding="utf-8")
        idx[cc] = hashlib.sha1(raw.encode()).hexdigest()[:8]
    return idx


def download(key: str, url: str = URL) -> io.TextIOBase:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "Depot-Cockpit"})
    raw = urllib.request.urlopen(req, timeout=120).read()  # noqa: S310
    if raw[:2] == b"\x1f\x8b":
        return io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(raw)), encoding="utf-8")
    return io.StringIO(raw.decode("utf-8"))


def german(key: str) -> list[dict]:
    """Deutsche Handelsplätze laut Dienst; ohne Antwort bleibt die feste Liste."""
    try:
        req = urllib.request.Request(BASE + "/cgi/exchange-list/", headers={"Authorization": f"Bearer {key}", "User-Agent": "Depot-Cockpit"})
        x = [e for e in json.load(urllib.request.urlopen(req, timeout=30)) if e.get("countryCode") == "DE"]  # noqa: S310
        DE.update(e["operatingVenueMic"] for e in x)
        return x
    except Exception as e:  # noqa: BLE001
        say("warning", f"Börsenliste nicht erreichbar: {type(e).__name__}: {e}")
        return []


def reuse(folder: Path = OUT) -> dict:
    """Bei einem Ausfall den zuletzt veröffentlichten Stand behalten."""
    base = os.environ.get("PAGES_URL", "").rstrip("/")
    if not base:
        return {}
    try:
        with urllib.request.urlopen(base + "/data/market.json", timeout=20) as r:  # noqa: S310
            old = json.load(r)
        folder.mkdir(parents=True, exist_ok=True)
        for cc in old.get("eu") or {}:
            with urllib.request.urlopen(f"{base}/data/eu/{cc}.json", timeout=20) as r:  # noqa: S310
                (folder / f"{cc}.json").write_bytes(r.read())
        return {k: old[k] for k in ("eu", "euT", "euN") if k in old}
    except Exception as e:  # noqa: BLE001
        say("warning", f"Auch kein alter Stand: {e}")
        return {}


def prices(now: float | None = None) -> dict:
    """Felder für market.json: eu = Kennung je Land, euT = jüngster Kurs, euN = Anzahl."""
    key = os.environ.get("SPARCERO_KEY", "").strip()
    if not key:
        say("notice", "Kein Schlüssel hinterlegt, übersprungen.")
        return {}
    now = now or datetime.now(timezone.utc).timestamp()
    x = german(key)
    if x:
        say("notice", "Deutsche Handelsplätze: " + ", ".join(f"{e['operatingVenueMic']} {e.get('exchangeName')} (ab {e.get('historyFrom')})" for e in x))
    try:
        by, newest = build(download(key), now)
        n = sum(len(v) for v in by.values())
        if n < 1000:
            raise RuntimeError(f"nur {n} Werte. Anfang der Datei:\n" + "\n".join(HEAD))
    except Exception as e:  # noqa: BLE001
        say("warning", f"Fehlgeschlagen: {type(e).__name__}: {e}")
        return reuse()
    idx = write(by, now)
    size = {cc: (OUT / f"{cc}.json").stat().st_size for cc in idx if (OUT / f"{cc}.json").exists()}
    say("notice", "Größte Länder: " + ", ".join(f"{cc} {len(by[cc])} ({size[cc] // 1024} KB)" for cc in sorted(size, key=size.get, reverse=True)[:12]))
    t = datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    say("notice", f"{n} Werte aus {len(idx)} Ländern, jüngster Kurs {t}")
    return {"eu": idx, "euT": t, "euN": n}


def compare(isins: dict[str, str], eur: dict[str, float], folder: Path = OUT) -> None:
    """Abgleich mit den Werten aus isin-map.txt: Was fehlt, was weicht vom bisherigen Kurs ab?"""
    if not folder.exists():
        return
    have: dict[str, list] = {}
    for f in folder.glob("*.json"):
        have.update(json.loads(f.read_text(encoding="utf-8")).get("p", {}))
    want = {i: s for i, s in isins.items() if ISIN.match(i) and not i.startswith("XF")}
    live = {i: s for i, s in want.items() if s in eur}
    miss = [f"{i} ({s})" for i, s in live.items() if i not in have]
    off = []
    for i, s in live.items():
        if i in have and abs(have[i][0] / eur[s] - 1) > 0.03:
            off.append(f"{i} ({s}): {have[i][0]} statt {eur[s]:.4g}, {have[i][1]} Tage alt")
    say("notice", f"Abgleich: {len(live) - len(miss)} von {len(live)} laufenden Werten gefunden, "
        f"{sum(i in have for i in want)} von {len(want)} insgesamt.\n"
        f"Fehlen: {', '.join(miss) or 'keine'}\nMehr als 3 % Abweichung: {'; '.join(off) or 'keine'}")


if __name__ == "__main__":
    print(prices())
