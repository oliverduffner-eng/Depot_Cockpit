#!/usr/bin/env python3
"""Kurse für alle in Deutschland gehandelten Wertpapiere, nach ISIN und in Euro.

Börsen in der EU müssen ihre Handelsdaten 15 Minuten nach Veröffentlichung kostenlos bereitstellen
(MiFIR Art. 13). Sparcero sammelt sie und gibt sie kostenlos weiter. Weitergeben darf man sie, solange
niemand dafür bezahlt; der Hinweis „Data by Sparcero“ muss sichtbar sein (steht in der Fußzeile).

Läuft nur, wenn der Schlüssel als GitHub-Secret SPARCERO_KEY hinterlegt ist. Ohne Schlüssel passiert nichts.
Ergebnis: site/data/eu/<Land>.json = {"d": "2026-12-29", "p": {"US0231351067": [256.4, 0]}}
          (Kurs in EUR, Alter in Tagen vor d). Das Cockpit lädt nur die Länder, die es braucht.
Die Quelle enthält nur die letzten Handelstage. Wird ein Wert länger nicht gehandelt, bleibt sein letzter Kurs
aus dem vorigen Stand bis zu KEEP Tage stehen. Anleihen stehen in Prozent vom Nennwert, das rechnet das Cockpit um.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

URL = "https://mifid.sparcero.com/api/1.0/files/last-prices.jsonl.gz"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "data" / "eu"
ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}\d$")
# Deutsche Handelsplätze: Xetra, Tradegate, Hamburg (mit LS Exchange), Lang & Schwarz, gettex/München,
# Frankfurt, Stuttgart, Düsseldorf, Hannover, Berlin
DE = {"XETR", "TGAT", "XHAM", "LSSI", "XMUN", "XFRA", "XSTU", "XDUS", "XHAN", "XBER"}
MAX_AGE = 10  # Tage, so alt darf ein Kurs in der Quelle höchstens sein
KEEP = 30  # Tage, so lange bleibt der letzte Kurs ohne neuen Handel stehen


def say(kind: str, text: str) -> None:
    """Meldung, die auf GitHub oben am Lauf steht (dort ohne Durchsuchen des Protokolls lesbar)."""
    if os.environ.get("GITHUB_ACTIONS"):
        text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
        print(f"::{kind} title=Kurse nach ISIN::{text}")
    else:
        print(text, file=sys.stderr if kind == "warning" else sys.stdout)


def certificate(isin: str, mics: set[str]) -> bool:
    """Zertifikate und Hebelprodukte (DE000 + Buchstabe) weglassen: Es sind Zehntausende, und ihr letzter Handelskurs sagt wenig.
    Es bleiben Aktien wie BASF (Xetra, Tradegate), Fonds von Deka und DWS (Hamburg, Hannover) und Bundesanleihen (BU)."""
    if not isin.startswith("DE000") or not isin[5].isalpha() or isin[5] == "A" or isin[5:7] == "BU":
        return False
    return not (mics & {"XETR", "TGAT"} or (isin[5:7] in ("DK", "DW") and mics & {"XHAM", "XHAN"}))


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


def build(lines, now: float) -> tuple[dict[str, dict], float, set[str]]:
    """Kurse je Land, Zeitpunkt des jüngsten Kurses und die weggelassenen Zertifikate."""
    out: dict[str, dict] = {}
    drop: set[str] = set()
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
                drop.add(isin)
                continue
            r = pick(venues, now)
            if not r:
                continue
            p, t = r
            newest = max(newest, t)
            age = max(0, (today - datetime.fromtimestamp(t, timezone.utc).date()).days)
            out.setdefault(isin[:2], {})[isin] = [float(f"{p:.6g}"), age]
    return out, newest, drop


def save(cc: str, data: dict) -> str:
    """Länderdatei schreiben, Rückgabe: Kennung des Inhalts."""
    OUT.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":"))
    (OUT / f"{cc}.json").write_text(raw, encoding="utf-8")
    return hashlib.sha1(raw.encode()).hexdigest()[:8]


def write(by: dict[str, dict], now: float) -> dict[str, str]:
    day = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")
    return {cc: save(cc, {"d": day, "p": dict(sorted(p.items()))}) for cc, p in sorted(by.items())}


def download(key: str, url: str = URL) -> io.TextIOBase:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "Depot-Cockpit"})
    raw = urllib.request.urlopen(req, timeout=120).read()  # noqa: S310
    if raw[:2] == b"\x1f\x8b":
        return io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(raw)), encoding="utf-8")
    return io.StringIO(raw.decode("utf-8"))


def previous() -> tuple[dict, dict[str, dict]]:
    """Zuletzt veröffentlichter Stand: die Felder aus market.json und die Länderdateien."""
    base = os.environ.get("PAGES_URL", "").rstrip("/")
    if not base:
        return {}, {}

    def get(name: str):
        with urllib.request.urlopen(f"{base}/data/{name}?t={int(time.time())}", timeout=20) as r:  # noqa: S310
            return json.load(r)

    try:
        old = get("market.json")
        cc = list(old.get("eu") or {})
        with ThreadPoolExecutor(8) as ex:
            files = dict(zip(cc, ex.map(lambda c: get(f"eu/{c}.json"), cc)))
        return {k: old[k] for k in ("eu", "euT", "euN") if k in old}, files
    except Exception as e:  # noqa: BLE001
        say("warning", f"Voriger Stand nicht lesbar: {type(e).__name__}: {e}")
        return {}, {}


def carry(by: dict[str, dict], old: dict[str, dict], now: float, drop: set[str]) -> int:
    """Werte ohne neuen Handel behalten ihren letzten Kurs, mit dem Datum von damals."""
    today = datetime.fromtimestamp(now, timezone.utc).date()
    n = 0
    for cc, f in old.items():
        gone = (today - date.fromisoformat(f["d"])).days
        for isin, (px, age) in f["p"].items():
            if 0 <= gone + age <= KEEP and isin not in by.get(cc, {}) and isin not in drop:
                by.setdefault(cc, {})[isin] = [px, gone + age]
                n += 1
    return n


def prices(now: float | None = None) -> dict:
    """Felder für market.json: eu = Kennung je Land, euT = jüngster Kurs, euN = Anzahl."""
    key = os.environ.get("SPARCERO_KEY", "").strip()
    if not key:
        say("notice", "Kein Schlüssel hinterlegt, übersprungen.")
        return {}
    now = now or datetime.now(timezone.utc).timestamp()
    meta, old = previous()
    try:
        by, newest, drop = build(download(key), now)
        n = sum(len(v) for v in by.values())
        if n < 1000:
            raise RuntimeError(f"nur {n} Werte. Anfang der Datei:\n" + "\n".join(HEAD))
    except Exception as e:  # noqa: BLE001
        say("warning", f"Fehlgeschlagen, es gilt der vorige Stand: {type(e).__name__}: {e}")
        for cc, f in old.items():
            save(cc, f)
        return meta
    kept = carry(by, old, now, drop)
    idx = write(by, now)
    top = sorted(by, key=lambda cc: -len(by[cc]))[:6]
    t = datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    say("notice", f"{n} Werte gehandelt, dazu {kept} mit älterem Kurs aus dem vorigen Stand ({sum(len(f['p']) for f in old.values())} Werte), aus {len(idx)} Ländern. {len(drop)} Zertifikate weggelassen. Jüngster Kurs {t}.\n"
        f"Größte Dateien: {', '.join(f'{cc} {len(by[cc])}' for cc in top)}")
    return {"eu": idx, "euT": t, "euN": n + kept}


def compare(isins: dict[str, str], eur: dict[str, float]) -> None:
    """Kontrolle nach jedem Lauf: Werte aus isin-map.txt gegen den bisherigen Kurs, dazu eine Stichprobe bekannter Werte."""
    have: dict[str, list] = {}
    for f in OUT.glob("*.json"):
        have.update(json.loads(f.read_text(encoding="utf-8"))["p"])
    live = {i: s for i, s in isins.items() if ISIN.match(i) and s in eur}
    now = {s for i, s in live.items() if i in have}  # nach einem Umtausch führt auch die neue ISIN zum Kürzel
    miss = [f"{i} ({s})" for i, s in live.items() if s not in now]
    off = [f"{i} ({s}) {have[i][0]} statt {eur[s]:.4g}, {have[i][1]} Tage alt"
           for i, s in live.items() if i in have and abs(have[i][0] / eur[s] - 1) > 0.03]
    say("notice", f"Abgleich: {len(set(live.values())) - len(miss)} von {len(set(live.values()))} laufenden Werten gefunden.\n"
        f"Fehlen: {', '.join(miss) or 'keine'}\nMehr als 3 % Abweichung: {'; '.join(off) or 'keine'}")
    probe = [x.split(None, 1) for x in (ROOT / "config" / "stichprobe.txt").read_text(encoding="utf-8").splitlines() if ISIN.match(x[:12])]
    miss = [f"{i} {n}" for i, n in probe if i not in have]
    say("warning" if len(miss) > len(probe) / 10 else "notice", f"Stichprobe: {len(probe) - len(miss)} von {len(probe)} bekannten Werten gefunden.\n"
        f"Fehlen: {', '.join(miss) or 'keine'}\nÄlter als 3 Tage: {', '.join(f'{n} ({have[i][1]})' for i, n in probe if i in have and have[i][1] > 3) or 'keine'}")
    say("notice", "Kurse der Stichprobe in EUR: " + "; ".join(f"{n} {have[i][0]}" for i, n in probe if i in have))


if __name__ == "__main__":
    print(prices())
