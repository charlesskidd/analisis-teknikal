import json, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
SITE_ROOT = HERE.parent.parent
WORK = HERE / "_work"

MK = ["global", "us", "idx", "crypto", "fx"]
LABEL = {"global": "Indeks Global & Makro", "us": "Saham US", "idx": "Saham IDX", "crypto": "Kripto", "fx": "Forex"}
cons = json.load(open(WORK / "consensus.json"))
scr = json.load(open(WORK / "screener_with_series.json"))
S = {(a["m"], a["sym"]): a for a in scr["assets"]}

def sig_label(g):
    k, s, note = g["k"], g["s"], g["note"]
    if k == "di":
        return "DI Cross JT " + ("Bullish" if s == "bull" else "Bearish")
    if k == "e21":
        return "Di Atas 21 EMA" if s == "bull" else "Di Bawah 21 EMA"
    if k == "gx":
        return "Golden Cross" if s == "bull" else "Death Cross"
    if k == "ichi":
        return "Tembus Atas Awan Ichimoku" if s == "bull" else "Tembus Bawah Awan Ichimoku"
    if k == "macd":
        return "MACD Cross Bullish" if s == "bull" else "MACD Cross Bearish"
    if k == "rsi":
        return "RSI Oversold" if s == "bull" else "RSI Overbought"
    if k == "vol":
        return "Lonjakan Volume Naik" if s == "bull" else "Lonjakan Volume Turun"
    return k

def ema(vals, n):
    a = 2 / (n + 1)
    out = []
    e = None
    for i, v in enumerate(vals):
        if v is None:
            out.append(e)
            continue
        if e is None:
            e = v
        else:
            e = a * v + (1 - a) * e
        out.append(e)
    return out

assets = []
series = {}
for m in MK:
    d = json.load(open(SITE_ROOT / "data" / "markets" / f"{m}.json"))
    cm = {c["sym"]: c for c in cons[m]}
    for x in d["assets"]:
        idx = [j for j, v in enumerate(x["c"]) if v is not None]
        li, pi = idx[-1], idx[-2]
        last, prev = x["c"][li], x["c"][pi]
        chg = round((last / prev - 1) * 100, 2)
        k = cm[x["sym"]]
        s = S[(m, x["sym"])]
        sigs = sorted(s["sig"], key=lambda g: (g["d"], -g["ago"]), reverse=True)
        latest = sigs[0] if sigs else None
        bull = sum(1 for g in s["sig"] if g["s"] == "bull")
        bear = sum(1 for g in s["sig"] if g["s"] == "bear")
        aid = m + "|" + x["sym"]
        assets.append({
            "id": aid, "m": m, "sym": x["sym"], "tick": x["tick"], "name": x["name"],
            "cur": x["cur"], "p": x["p"], "last": round(last, max(x["p"], 4)), "chg": chg,
            "date": x["dates"][li], "cons": k["v"],
            "cb": k["vals"]["Bullish"], "cr": k["vals"]["Bearish"], "cn": k["vals"]["Netral"],
            "sig": sig_label(latest) if latest else "", "sigDir": latest["s"] if latest else "",
            "sigDate": latest["d"] if latest else "", "sigNote": latest["note"] if latest else "",
            "nb": bull, "nr": bear,
        })
        closes = [x["c"][j] for j in idx]
        e21 = ema(closes, 21)
        series[aid] = {"c": closes, "e": e21, "d": [x["dates"][j] for j in idx]}

json.dump(assets, open(SITE_ROOT / "data" / "pages" / "watchlist.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("assets", len(assets), collections.Counter(a["cons"] for a in assets))

# carousel: consensus bullish, ranked by (bull votes - bear votes) + (bull signals - bear signals)
cand = []
for a in assets:
    if a["cons"] != "bullish":
        continue
    score = (a["cb"] - a["cr"]) + (a["nb"] - a["nr"])
    cand.append((score, a["cb"], a["nb"], a))
cand.sort(key=lambda t: (t[0], t[1], t[2]), reverse=True)
picked = [t[3] for t in cand[:15]]
# ensure every market with a bullish asset is represented (at least 1)
for m in MK:
    if any(p["m"] == m for p in picked):
        continue
    best = next((t[3] for t in cand if t[3]["m"] == m), None)
    if best is None:
        continue
    # replace the lowest-ranked pick from the most represented market
    cnt = collections.Counter(p["m"] for p in picked)
    donor = max(cnt, key=lambda mm: cnt[mm])
    for i in range(len(picked) - 1, -1, -1):
        if picked[i]["m"] == donor:
            picked[i] = best
            break
order = {id(t[3]): i for i, t in enumerate(cand)}
picked.sort(key=lambda p: order[id(p)])
# dedupe same symbol appearing in two markets (e.g. BTC in global & crypto)
seen = set()
final = []
for p in picked:
    key = p["name"]
    if key in seen:
        continue
    seen.add(key)
    final.append(p)
if len(final) < 12:
    for t in cand:
        if len(final) >= 15:
            break
        if t[3]["name"] in seen:
            continue
        seen.add(t[3]["name"])
        final.append(t[3])
    final.sort(key=lambda p: order[id(p)])

cards = []
for p in final:
    sr = series[p["id"]]
    n = 36
    c = sr["c"][-n:]
    e = sr["e"][-n:]
    s = S[(p["m"], p["sym"])]
    bulls = [g for g in sorted(s["sig"], key=lambda g: g["d"], reverse=True) if g["s"] == "bull"]
    labels = []
    for g in bulls:
        lb = sig_label(g)
        if lb not in labels:
            labels.append(lb)
    if not labels:
        labels = ["Konsensus Bullish"]
    cards.append({
        "id": p["id"], "m": p["m"], "ml": LABEL[p["m"]], "sym": p["sym"], "tick": p["tick"], "name": p["name"],
        "cur": p["cur"], "p": p["p"], "last": p["last"], "chg": p["chg"], "date": p["date"],
        "cb": p["cb"], "cr": p["cr"], "cn": p["cn"], "badges": labels[:2],
        "c": [round(v, 6) for v in c], "e": [round(v, 6) if v is not None else None for v in e],
        "score": (p["cb"] - p["cr"]) + (p["nb"] - p["nr"]),
    })
json.dump(cards, open(WORK / "carousel_bullish.json", "w"), ensure_ascii=False, indent=1)
print("cards", len(cards), collections.Counter(c["m"] for c in cards))
for c in cards:
    print(c["score"], c["m"], c["name"], c["tick"], c["last"], c["chg"], c["badges"], len(c["c"]))
