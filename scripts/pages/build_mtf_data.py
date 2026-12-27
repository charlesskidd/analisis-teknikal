#!/usr/bin/env python3
"""Build data Kesimpulan Pasar Multi-Timeframe (4H, 1D, 1W, 1M) untuk semua aset.

Sumber: /workspace/ghpages-ta/site/data/markets/<pasar>.json + ohlcv/<pasar>/<slug>.json
Keluaran: /workspace/gb57/data/<pasar>.json  (siap dipakai juga untuk GitHub Pages nanti)

Indikator dihitung dari seluruh riwayat (rumus sama dengan Chart All-in-One):
  EMA 21, EMA 50, DI Cross JT (+DI, -DI, ADX 14), MACD 12/26/9, RSI 14, Ichimoku (Senkou A/B).
Chart menyimpan 48 bar terakhir + EMA 21 + EMA 50 dalam bentuk delta-hex ringkas.
"""
import json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

DATA = str(HERE.parent.parent / "data")
OUT = str(HERE / "_work" / "mtf")
MARKETS = ["global", "us", "idx", "crypto", "fx"]
TFS = ["4h", "1d", "1w", "1M"]
NBARS = 48
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def decode(s):
    parts = s.split("|")
    m = 10 ** int(parts[0])
    ts = [int(parts[1], 16)]
    if len(parts) > 2 and parts[2]:
        for x in parts[2].split(","):
            ts.append(ts[-1] + int(x, 16))
    vals = parts[3].split(",") if len(parts) > 3 and parts[3] else []
    o, h, l, c = [], [], [], []
    prev = 0
    for i in range(len(ts)):
        a = int(vals[i * 4], 16)
        dO = int(vals[i * 4 + 1], 16)
        dH = int(vals[i * 4 + 2], 16)
        dL = int(vals[i * 4 + 3], 16)
        cc = a if i == 0 else prev + a
        oo = cc + dO
        o.append(oo / m)
        h.append((max(oo, cc) + dH) / m)
        l.append((min(oo, cc) - dL) / m)
        c.append(cc / m)
        prev = cc
    return ts, o, h, l, c


def hx(n):
    n = int(round(n))
    return format(n, "x") if n >= 0 else "-" + format(-n, "x")


def encode(ts, o, h, l, c, dec):
    m = 10 ** dec
    ints = [[int(t), int(round(o[i] * m)), int(round(h[i] * m)), int(round(l[i] * m)), int(round(c[i] * m))] for i, t in enumerate(ts)]
    deltas = [format(ints[i][0] - ints[i - 1][0], "x") for i in range(1, len(ints))]
    vals, prev = [], 0
    for i, (t, oo, hh, ll, cc) in enumerate(ints):
        a = cc if i == 0 else cc - prev
        vals += [hx(a), hx(oo - cc), hx(hh - max(oo, cc)), hx(min(oo, cc) - ll)]
        prev = cc
    return str(dec) + "|" + format(ints[0][0], "x") + "|" + ",".join(deltas) + "|" + ",".join(vals)


def pack_line(e, st, dec):
    m = 10 ** dec
    out, prev = [], None
    for v in e[st:]:
        if v is None:
            out.append("")
        else:
            iv = int(round(v * m))
            out.append(hx(iv) if prev is None else hx(iv - prev))
            prev = iv
    return ",".join(out)


def ema(a, n):
    out = [None] * len(a)
    st = 0
    while st < len(a) and a[st] is None:
        st += 1
    if len(a) - st < n:
        return out
    prev = sum(a[st:st + n]) / n
    out[st + n - 1] = prev
    k = 2 / (n + 1)
    for i in range(st + n, len(a)):
        prev = a[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(c, n=14):
    out = [None] * len(c)
    ag = al = 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        g, l = max(ch, 0), max(-ch, 0)
        if i <= n:
            ag += g
            al += l
            if i == n:
                ag /= n
                al /= n
                out[i] = 100 if al == 0 else 100 - 100 / (1 + ag / al)
        else:
            ag = (ag * (n - 1) + g) / n
            al = (al * (n - 1) + l) / n
            out[i] = 100 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def adx(h, l, c, n=14):
    N = len(c)
    tr = [0.0] * N
    pdm = [0.0] * N
    mdm = [0.0] * N
    for i in range(1, N):
        up = h[i] - h[i - 1]
        dn = l[i - 1] - l[i]
        pdm[i] = up if up > dn and up > 0 else 0
        mdm[i] = dn if dn > up and dn > 0 else 0
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    pdi = [None] * N
    mdi = [None] * N
    dx = [None] * N
    ax = [None] * N
    if N < 2 * n + 2:
        return ax, pdi, mdi
    str_ = sp = sm = 0.0
    for i in range(1, n + 1):
        str_ += tr[i]
        sp += pdm[i]
        sm += mdm[i]

    def put(i):
        pdi[i] = 0 if str_ == 0 else 100 * sp / str_
        mdi[i] = 0 if str_ == 0 else 100 * sm / str_
        s = pdi[i] + mdi[i]
        dx[i] = 0 if s == 0 else 100 * abs(pdi[i] - mdi[i]) / s

    put(n)
    for i in range(n + 1, N):
        str_ = str_ - str_ / n + tr[i]
        sp = sp - sp / n + pdm[i]
        sm = sm - sm / n + mdm[i]
        put(i)
    first = 2 * n - 1
    ax[first] = sum(dx[n:first + 1]) / n
    for i in range(first + 1, N):
        ax[i] = (ax[i - 1] * (n - 1) + dx[i]) / n
    return ax, pdi, mdi


def ichimoku(h, l):
    N = len(h)
    ten = [None] * N
    kij = [None] * N
    sa_raw = [None] * N
    sb_raw = [None] * N
    for i in range(N):
        if i >= 8:
            ten[i] = (max(h[i - 8:i + 1]) + min(l[i - 8:i + 1])) / 2
        if i >= 25:
            kij[i] = (max(h[i - 25:i + 1]) + min(l[i - 25:i + 1])) / 2
        if ten[i] is not None and kij[i] is not None:
            sa_raw[i] = (ten[i] + kij[i]) / 2
        if i >= 51:
            sb_raw[i] = (max(h[i - 51:i + 1]) + min(l[i - 51:i + 1])) / 2
    sa = [None] * N
    sb = [None] * N
    for i in range(26, N):
        sa[i] = sa_raw[i - 26]
        sb[i] = sb_raw[i - 26]
    return sa, sb


def r(v, nd):
    return None if v is None else round(v, nd)


def label_time(ts, tf, tz):
    try:
        dt = datetime.fromtimestamp(ts, ZoneInfo(tz))
    except Exception:
        dt = datetime.fromtimestamp(ts, timezone.utc)
    if tf == "1M":
        return BULAN[dt.month - 1] + " " + str(dt.year)
    base = str(dt.day) + " " + BULAN[dt.month - 1] + " " + str(dt.year)
    if tf == "4h":
        base += " " + dt.strftime("%H:%M")
    return base


def analyse(ts, o, h, l, c, dec, tf, tz):
    N = len(c)
    e21 = ema(c, 21)
    e50 = ema(c, 50)
    e12 = ema(c, 12)
    e26 = ema(c, 26)
    macd = [None if e12[i] is None or e26[i] is None else e12[i] - e26[i] for i in range(N)]
    sig = ema(macd, 9)
    rs = rsi(c)
    ax, pdi, mdi = adx(h, l, c)
    sa, sb = ichimoku(h, l)
    i = N - 1
    close = c[i]
    votes = []  # 1 bull, -1 bear, 0 netral, None tidak tersedia

    # 1. harga vs 21 EMA & EMA 50
    if e21[i] is not None and e50[i] is not None:
        if close > e21[i] and close > e50[i]:
            votes.append(1)
        elif close < e21[i] and close < e50[i]:
            votes.append(-1)
        else:
            votes.append(0)
    elif e21[i] is not None:
        votes.append(1 if close > e21[i] else -1 if close < e21[i] else 0)
    else:
        votes.append(None)
    # 2. DI
    if pdi[i] is not None and mdi[i] is not None:
        votes.append(1 if pdi[i] > mdi[i] else -1 if pdi[i] < mdi[i] else 0)
    else:
        votes.append(None)
    # 3. MACD
    if macd[i] is not None and sig[i] is not None:
        votes.append(1 if macd[i] > sig[i] else -1 if macd[i] < sig[i] else 0)
    else:
        votes.append(None)
    # 4. RSI
    if rs[i] is not None:
        votes.append(1 if rs[i] >= 55 else -1 if rs[i] <= 45 else 0)
    else:
        votes.append(None)
    # 5. Ichimoku
    if sa[i] is not None and sb[i] is not None:
        top, bot = max(sa[i], sb[i]), min(sa[i], sb[i])
        votes.append(1 if close > top else -1 if close < bot else 0)
    else:
        votes.append(None)

    avail = [v for v in votes if v is not None]
    nb = sum(1 for v in avail if v == 1)
    nr = sum(1 for v in avail if v == -1)
    if len(avail) < 3:
        status = "n"
    elif nb >= 3 and nb > nr:
        status = "b"
    elif nr >= 3 and nr > nb:
        status = "r"
    else:
        status = "n"

    st = max(0, N - NBARS)
    hist = None if macd[i] is None or sig[i] is None else macd[i] - sig[i]
    pd = dec + 2
    chg = None if N < 2 or c[i - 1] == 0 else (close / c[i - 1] - 1) * 100
    return {
        "s": status,
        "v": [("" if v is None else "+" if v == 1 else "-" if v == -1 else "0") for v in votes],
        "n": len(avail),
        "b": encode(ts[st:], o[st:], h[st:], l[st:], c[st:], dec),
        "e1": pack_line(e21, st, dec),
        "e5": pack_line(e50, st, dec),
        "c": r(close, dec),
        "chg": r(chg, 2),
        "e21": r(e21[i], dec + 1),
        "e50": r(e50[i], dec + 1),
        "pdi": r(pdi[i], 1),
        "mdi": r(mdi[i], 1),
        "adx": r(ax[i], 1),
        "macd": r(macd[i], pd),
        "sig": r(sig[i], pd),
        "hist": r(hist, pd),
        "rsi": r(rs[i], 1),
        "sa": r(sa[i], dec + 1),
        "sb": r(sb[i], dec + 1),
        "t": label_time(ts[i], tf, tz),
        "bars": N,
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    summary = {}
    for mk in MARKETS:
        meta = json.load(open(f"{DATA}/markets/{mk}.json"))
        assets = []
        for a in meta["assets"]:
            d = json.load(open(f"{DATA}/ohlcv/{mk}/{a['slug']}.json"))
            tz = d.get("tz") or "UTC"
            tfs = {}
            for tf in TFS:
                s = d["tf"].get(tf)
                if not s:
                    continue
                dec = int(s.split("|")[0])
                ts, o, h, l, c = decode(s)
                if len(c) < 2:
                    continue
                tfs[tf] = analyse(ts, o, h, l, c, dec, tf, tz)
            assets.append({
                "sym": a["sym"], "tick": a["tick"], "name": a["name"], "p": a["p"],
                "cur": a.get("cur", ""), "tz": tz, "tf": tfs,
            })
        out = {"market": mk, "updated": meta.get("updated"), "lastBar": meta.get("lastBar"), "assets": assets}
        path = f"{OUT}/{mk}.json"
        json.dump(out, open(path, "w"), separators=(",", ":"), ensure_ascii=False)
        cnt = {"b": 0, "r": 0, "n": 0}
        align = {"bull": 0, "bear": 0, "mix": 0}
        incomplete = []
        for a in assets:
            sts = []
            for tf in TFS:
                if tf in a["tf"]:
                    cnt[a["tf"][tf]["s"]] += 1
                    sts.append(a["tf"][tf]["s"])
                else:
                    incomplete.append((a["tick"], tf))
            if len(sts) == 4 and all(s == "b" for s in sts):
                align["bull"] += 1
            elif len(sts) == 4 and all(s == "r" for s in sts):
                align["bear"] += 1
            else:
                align["mix"] += 1
        summary[mk] = {"assets": len(assets), "status": cnt, "align": align, "incomplete": incomplete, "bytes": os.path.getsize(path)}
    json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
