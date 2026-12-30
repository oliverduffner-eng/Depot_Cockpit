#!/usr/bin/env python3
"""Einmaliger Vergleich der neuen Tageskurse mit den bisherigen Zahlen von Yahoo. Wird nach der Umstellung gelöscht."""
import json
import os
import re
import urllib.request
from pathlib import Path
from statistics import median

from eu import say
from hist import DIR, fach

B = os.environ["PAGES_URL"] + "/data/"
get = lambda n: json.load(urllib.request.urlopen(B + n, timeout=60))  # noqa: E731,S310
M, H = get("market.json"), get("history.json")
meta = json.loads((DIR / "meta.json").read_text())


def new(k):
    p = Path(DIR / "h" / f"{fach(k)}.json")
    return json.loads(p.read_text()).get(k) if p.exists() else None


def fx(c, i):
    if c == "EUR":
        return 1.0
    if c == "GBX":
        return fx("GBP", i) / 100
    v = (H["p"].get(f"EUR{c}=X") or [None] * 999)[i]
    return 1 / v if v else M["fx"].get(c)


keys = {i: s for i, s in M["isin"].items() if s != "-" and re.match(r"^[A-Z]{2}[A-Z0-9]{9}\d$", i)}
keys |= {"C:" + re.sub(r"\d{4,}$", "", s.split("-")[0]): s for s in H["p"] if re.search(r"-(EUR|USD)$", s)}
keys |= {"XAU": "GC=F", "XAG": "SI=F", "SPX": "^GSPC", "NDX": "^NDX", "DAX": "^GDAXI"}
pos = {w: i for i, w in enumerate(H["w"])}
out, none = [], []
for k, s in keys.items():
    e, old = new(k), H["p"].get(s)
    if not e or not old:
        none.append(f"{k} ({s}){'' if e else ' neu fehlt'}{'' if old else ' alt fehlt'}")
        continue
    cur = H["cur"].get(s) or M["q"].get(s, {}).get("cur") or ("USD" if s.endswith("=F") else "EUR")
    ws = meta["w"][len(meta["w"]) - len(e[0]):]
    r = [e[0][j] / (old[pos[w]] * fx(cur, pos[w])) for j, w in enumerate(ws) if w in pos and old[pos[w]] and w != meta["w"][-1]]
    q, m = M["q"].get(s, {}), e[2]
    f = (fx(cur, len(H["w"]) - 1) or 1) if q else 1
    d = lambda a, b: f"{(a / b - 1) * 100:+.1f}" if a and b else "–"  # noqa: E731
    out.append(f"{k} {s}: {len(r)} Wochen, Mitte {(median(r) - 1) * 100:+.1f} %, von {(min(r) - 1) * 100:+.1f} bis {(max(r) - 1) * 100:+.1f} %"
               + (f" | Abstand 200T {(e[1][-1] / m[1] - 1) * 100:+.1f} statt {(q['px'] / q['sma200'] - 1) * 100:+.1f}" if q.get("sma200") and m[1] and e[1] else "") + (f" | 50T {d(m[0], (q.get('sma50') or 0) * f)} 200T {d(m[1], (q.get('sma200') or 0) * f)} RSI {m[2]} statt {q.get('rsi')}" if q else ""))
for i in range(0, len(out), 45):
    say("notice", f"Vergleich {i // 45 + 1}:\n" + "\n".join(out[i:i + 45]))
def vol(a):
    import math
    a = a[-31:]
    r = [math.log(y / x) for x, y in zip(a, a[1:])]
    m = sum(r) / len(r)
    return math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1) * 252) * 100


y = M["q"]["^GSPC"]["spark"]
say("notice", f"Schwankung S&P 500, 30 Tage: Yahoo {vol(y[:-1]):.1f}, abgesicherter ETF {vol(new('IE00B3ZW0K18')[1]):.1f}, ETF in Dollar {vol(new('SPX')[1]):.1f}, ETF in Euro {vol(new('IE00B5BMR087')[1]):.1f}. VIX {M['q']['^VIX']['px']}")
say("notice", "Ohne Gegenstück: " + ", ".join(none))
