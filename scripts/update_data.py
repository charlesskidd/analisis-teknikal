#!/usr/bin/env python3
"""Update OHLCV data for Daftar Pustaka · Analisis Teknikal from Yahoo Finance.

Writes:
  data/markets/<market>.json          daftar + ringkasan + bar harian (untuk verdict)
  data/ohlcv/<market>/<slug>.json     6 timeframe per aset (15m, 1h, 4h, 1d, 1w, 1M)
  assets/logos/<market>/<slug>.png    logo asli (diunduh sekali, lalu dipakai ulang)
  data/dashboards/<key>.json          data dashboard indikator (26 aset global)
  data/home.json                      jumlah aset & hitungan verdict di beranda

Satu ticker yang gagal tidak menggagalkan proses: data lama dipertahankan.
"""
import json, os, re, sys, time, io, urllib.request, urllib.parse, datetime
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site" if (ROOT / "site").is_dir() else ROOT
SCRIPTS = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("YF_CACHE", "/tmp/yf-cache"))
CACHE.mkdir(parents=True, exist_ok=True)
MARKETS = ["global", "us", "idx", "crypto", "fx"]

def slug(sym):
    return re.sub(r"[^A-Za-z0-9.-]", "_", sym.replace("^", "").replace("=", ""))

def hx(n):
    n = int(round(n))
    return format(n, "x") if n >= 0 else "-" + format(-n, "x")

def encode_rows(rows, dec, with_vol):
    m = 10 ** dec
    ints = [[int(r[0]), int(round(r[1] * m)), int(round(r[2] * m)), int(round(r[3] * m)), int(round(r[4] * m)), int(r[5] or 0)] for r in rows]
    deltas = [format(ints[i][0] - ints[i - 1][0], "x") for i in range(1, len(ints))]
    vals, prev, vols = [], 0, []
    for i, (t, o, h, l, c, v) in enumerate(ints):
        a = c if i == 0 else c - prev
        vals += [hx(a), hx(o - c), hx(h - max(o, c)), hx(min(o, c) - l)]
        vols.append(format(max(0, v), "x"))
        prev = c
    out = str(dec) + "|" + format(ints[0][0], "x") + "|" + ",".join(deltas) + "|" + ",".join(vals)
    if with_vol:
        out += "|" + ",".join(vols)
    return out

def choose_dec(rows, p):
    closes = sorted(abs(r[4]) for r in rows if r[4])
    med = closes[len(closes) // 2] if closes else 1
    if med >= 1000: d = 2
    elif med >= 1: d = max(p, 4) if med < 100 else 2
    elif med >= 0.01: d = max(p, 6)
    elif med >= 0.0001: d = max(p, 8)
    else: d = max(p, 10)
    return int(min(max(d, 0), 10))

def fetch(sym, key, query, refresh=True):
    fn = CACHE / (slug(sym) + "__" + key + ".json")
    if fn.exists() and not refresh and fn.stat().st_size > 200:
        return json.loads(fn.read_text())
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + "?" + query
    err = None
    for a in range(4):
        host = "query1" if a % 2 == 0 else "query2"
        try:
            req = urllib.request.Request(url.replace("query1", host), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            j = json.loads(data)
            if not j.get("chart", {}).get("result"):
                err = "noresult"; time.sleep(1 + a); continue
            fn.write_bytes(data)
            return j
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            if e.code == 404:
                break
            time.sleep(1.5 * (a + 1))
        except Exception as e:
            err = str(e)[:80]
            time.sleep(1.5 * (a + 1))
    if fn.exists() and fn.stat().st_size > 200:
        return json.loads(fn.read_text())
    raise RuntimeError(f"{sym} {key}: {err}")

def tz_of(meta):
    try:
        return ZoneInfo(meta.get("exchangeTimezoneName") or "UTC")
    except Exception:
        return datetime.timezone.utc

def rows_of(j):
    res = j["chart"]["result"][0]
    meta = res["meta"]
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    vol = q.get("volume") or [0] * len(ts)
    rows = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if c is None:
            continue
        if o is None: o = c
        if h is None: h = max(o, c)
        if l is None: l = min(o, c)
        h = max(h, o, c); l = min(l, o, c)
        rows.append([int(t), float(o), float(h), float(l), float(c), int(vol[i] or 0) if i < len(vol) else 0])
    return meta, rows

def merge_tail(meta, rows, key):
    if len(rows) < 2:
        return rows
    tz = tz_of(meta)
    a = datetime.datetime.fromtimestamp(rows[-2][0], tz)
    b = datetime.datetime.fromtimestamp(rows[-1][0], tz)
    same = False
    if key == "15m":
        same = rows[-1][0] - rows[-2][0] < 15 * 60
    elif key == "60m":
        same = rows[-1][0] - rows[-2][0] < 60 * 60
    elif key == "1d":
        same = a.date() == b.date()
    elif key == "1wk":
        same = (a.date().toordinal() - a.weekday()) == (b.date().toordinal() - b.weekday())
    elif key == "1mo":
        same = (a.year, a.month) == (b.year, b.month)
    if not same:
        return rows
    p, l = rows[-2], rows[-1]
    return rows[:-2] + [[p[0], p[1], max(p[2], l[2]), min(p[3], l[3]), l[4], (p[5] or 0) + (l[5] or 0)]]

def resample4h(meta, rows):
    tz = tz_of(meta)
    groups, cur_day, day_rows = [], None, []
    for r in rows:
        d = datetime.datetime.fromtimestamp(r[0], tz).date()
        if d != cur_day:
            if day_rows: groups.append(day_rows)
            day_rows, cur_day = [], d
        day_rows.append(r)
    if day_rows: groups.append(day_rows)
    out = []
    for day in groups:
        for i in range(0, len(day), 4):
            ch = day[i:i + 4]
            out.append([ch[0][0], ch[0][1], max(x[2] for x in ch), min(x[3] for x in ch), ch[-1][4], sum(x[5] or 0 for x in ch)])
    return out

REQS = {
    "15m": "interval=15m&range=5d&includePrePost=false",
    "60m": "interval=60m&range=60d&includePrePost=false",
    "1d": "interval=1d&range=2y&includePrePost=false",
    "1wk": "interval=1wk&range=5y&includePrePost=false",
    "1mo": "interval=1mo&period1=0&period2={now}&includePrePost=false",
}
LIMITS = {"15m": 100, "1h": 120, "4h": 120, "1d": 520, "1w": 270}

def load_universe():
    ex = json.loads((SCRIPTS / "existing_meta.json").read_text())
    ad = json.loads((SCRIPTS / "additions.json").read_text())
    uni = {}
    for m in MARKETS:
        lst = [dict(a, existing=True) for a in ex[m]]
        for a in ad[m]:
            if m == "global":
                sym, name, tick, flag, cur = a
                lst.append(dict(sym=sym, name=name, tick=tick, flag=flag, cur=cur, p=2, existing=False))
            elif m == "crypto":
                sym, name, tick = a
                lst.append(dict(sym=sym, name=name, tick=tick, flag="coin:" + tick, cur="USD", p=None, existing=False))
            elif m == "us":
                lst.append(dict(sym=a, name=None, tick=a, flag="us", cur="USD", p=2, existing=False))
            elif m == "idx":
                t = a.replace(".JK", "")
                lst.append(dict(sym=a, name=None, tick=t, flag="id", cur="IDR", p=0, existing=False))
            elif m == "fx":
                lst.append(dict(sym=a, name=None, tick=None, flag=None, cur=None, p=None, existing=False))
        uni[m] = lst
    return uni

def clean_name(n, m):
    if not n: return n
    n = re.sub(r"\s+", " ", n).strip()
    if m == "idx":
        n = re.sub(r"^PT\.?\s+", "", n, flags=re.I)
        n = re.sub(r"\s*\(Persero\)", "", n, flags=re.I)
        n = re.sub(r"\s+Tbk\.?$", "", n, flags=re.I)
    if m == "us":
        n = re.sub(r",?\s+(Inc\.?|Corporation|Corp\.?|Company|Co\.|plc|Ltd\.?|Holdings|N\.V\.|S\.A\.|& Co\.?)$", "", n, flags=re.I)
        n = re.sub(r",?\s+(Inc\.?|Corporation|Corp\.?)$", "", n, flags=re.I)
    if m == "crypto":
        n = re.sub(r"\s+USD$", "", n)
    return n.strip()

def fx_meta(sym, meta):
    name = meta.get("shortName") or meta.get("longName") or ""
    mm = re.match(r"^([A-Z]{3})/([A-Z]{3})", name)
    if mm:
        b, q = mm.group(1), mm.group(2)
    else:
        s = sym.replace("=X", "")
        if len(s) == 6: b, q = s[:3], s[3:]
        else: b, q = "USD", s
    if q == "CNH": q = "CNY"
    if b == "CNH": b = "CNY"
    price = meta.get("regularMarketPrice") or 1
    p = 2 if price >= 100 else (4 if price >= 1 else 6)
    return dict(name=f"{b}/{q}", tick=f"{b}{q}", flag=f"pair:{b.lower()}-{q.lower()}", cur=q, p=p)

def precision_for(price, m):
    if m == "idx": return 0
    if price is None: return 2
    a = abs(price)
    if a >= 1: return 2
    if a >= 0.01: return 4
    if a >= 0.0001: return 6
    return 8

def rnd(v, d):
    return round(float(v), d)

def build_asset(m, a, refresh=True):
    sym = a["sym"]
    data = {}
    metas = {}
    errors = []
    for key, q in REQS.items():
        try:
            j = fetch(sym, key, q.replace("{now}", str(int(time.time()))), refresh)
            meta, rows = rows_of(j)
            rows = merge_tail(meta, rows, key)
            data[key] = rows
            metas[key] = meta
        except Exception as e:
            errors.append(str(e))
    if "1d" not in data or len(data["1d"]) < 30:
        raise RuntimeError(f"{sym}: data harian tidak cukup ({'; '.join(errors)})")
    meta = metas.get("1d") or next(iter(metas.values()))
    tzname = meta.get("exchangeTimezoneName") or "UTC"
    tz = tz_of(meta)
    out = dict(a)
    if m == "fx" and not a.get("existing"):
        out.update(fx_meta(sym, meta))
    if not out.get("name"):
        out["name"] = clean_name(meta.get("longName") or meta.get("shortName") or out["tick"] or sym, m)
    last_price = data["1d"][-1][4]
    if out.get("p") is None:
        out["p"] = precision_for(last_price, m)
    p = out["p"]
    tf = {}
    if "15m" in data and data["15m"]:
        tf["15m"] = data["15m"][-LIMITS["15m"]:]
    if "60m" in data and data["60m"]:
        tf["1h"] = data["60m"][-LIMITS["1h"]:]
        tf["4h"] = resample4h(metas["60m"], data["60m"])[-LIMITS["4h"]:]
    tf["1d"] = data["1d"][-LIMITS["1d"]:]
    if "1wk" in data and data["1wk"]:
        tf["1w"] = data["1wk"][-LIMITS["1w"]:]
    if "1mo" in data and data["1mo"]:
        tf["1M"] = data["1mo"]
    with_vol = m != "fx"
    enc = {}
    for k, rows in tf.items():
        if not rows: continue
        wv = with_vol and (m in ("global",) or k == "1d" or m in ("us", "idx", "crypto"))
        if m == "fx": wv = False
        enc[k] = encode_rows(rows, choose_dec(rows, p), wv)
    # daily bars for verdict calculation (same window as canvas version)
    keep = 212 if m == "us" else 300
    daily = data["1d"][-keep:]
    dd = 4 if p >= 4 else (3 if p == 3 else max(p, 2))
    if m == "crypto": dd = max(p, 6) if abs(last_price) < 1 else max(p, 2)
    dates = [datetime.datetime.fromtimestamp(r[0], tz).date().isoformat() for r in daily]
    # drop duplicate dates
    ded = {}
    for d, r in zip(dates, daily):
        ded[d] = r
    dates = sorted(ded)
    daily = [ded[d] for d in dates]
    raw = dict(sym=sym, name=out["name"], tick=out["tick"], flag=out["flag"], cur=out.get("cur") or meta.get("currency") or "", p=p,
               dates=dates, o=[rnd(r[1], dd) for r in daily], h=[rnd(r[2], dd) for r in daily], l=[rnd(r[3], dd) for r in daily], c=[rnd(r[4], dd) for r in daily],
               slug=slug(sym))
    return raw, dict(sym=sym, tz=tzname, tf=enc), errors

LOGO_ALIAS = {"IOTA": "miota"}
LOGO_EXTRA = {
    "JTO": "https://coin-images.coingecko.com/coins/images/33228/small/jto.png",
    "ORDI": "https://coin-images.coingecko.com/coins/images/30162/small/ordi.png",
}

def logo_urls(m, a):
    if m in ("us", "idx"):
        return [f"https://assets.parqet.com/logos/symbol/{a['sym']}?format=png", f"https://financialmodelingprep.com/image-stock/{a['sym']}.png"]
    if m == "crypto":
        t = a["tick"].lower()
        alt = LOGO_ALIAS.get(a["tick"], t)
        return [f"https://assets.coincap.io/assets/icons/{t}@2x.png",
                f"https://cdn.jsdelivr.net/gh/spothq/cryptocurrency-icons@master/128/color/{alt}.png",
                f"https://cdn.jsdelivr.net/gh/spothq/cryptocurrency-icons@master/128/color/{t}.png"] + ([LOGO_EXTRA[a["tick"]]] if a["tick"] in LOGO_EXTRA else [])
    return []

def ensure_logo(m, a):
    d = SITE / "assets" / "logos" / m
    d.mkdir(parents=True, exist_ok=True)
    sl = slug(a["sym"])
    for ext in ("webp", "png", "jpg"):
        f = d / f"{sl}.{ext}"
        if f.exists() and f.stat().st_size > 100:
            return f"../assets/logos/{m}/{sl}.{ext}"
    from PIL import Image
    for url in logo_urls(m, a):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            b = urllib.request.urlopen(req, timeout=30).read()
            if len(b) < 100:
                continue
            im = Image.open(io.BytesIO(b)).convert("RGBA")
            im.thumbnail((96, 96))
            f = d / f"{sl}.png"
            im.save(f, "PNG", optimize=True)
            return f"../assets/logos/{m}/{sl}.png"
        except Exception:
            continue
    return None

def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    if path.exists() and path.read_text() == txt:
        return False
    path.write_text(txt)
    return True

def main():
    refresh = "--cached" not in sys.argv
    uni = load_universe()
    report = {}
    for m in MARKETS:
        assets = uni[m]
        results = {}
        def job(a):
            try:
                return a["sym"], build_asset(m, a, refresh), None
            except Exception as e:
                return a["sym"], None, str(e)
        with ThreadPoolExecutor(6) as ex:
            for sym, res, err in ex.map(job, assets):
                results[sym] = (res, err)
        mpath = SITE / "data" / "markets" / f"{m}.json"
        old = json.loads(mpath.read_text()) if mpath.exists() else {"assets": [], "tz": {}, "logos": {}, "slugs": {}}
        old_by = {r["sym"]: r for r in old.get("assets", [])}
        out_assets, tzmap, logos, slugs, failed, ok = [], dict(old.get("tz", {})), {}, dict(old.get("slugs", {})), [], 0
        old_logos = old.get("logos", {})
        for a in assets:
            sym = a["sym"]
            res, err = results[sym]
            sl = slug(sym)
            if res is None:
                failed.append((sym, err))
                if sym in old_by:
                    out_assets.append(old_by[sym])
                    if old_by[sym]["tick"] in old_logos: logos[old_by[sym]["tick"]] = old_logos[old_by[sym]["tick"]]
                continue
            raw, ohlc, errs = res
            ok += 1
            lp = ensure_logo(m, raw) if m in ("us", "idx", "crypto") else None
            if lp:
                raw["logo"] = lp
                logos[raw["tick"]] = lp
            elif raw["tick"] in old_logos:
                logos[raw["tick"]] = old_logos[raw["tick"]]
            out_assets.append(raw)
            tzmap[sym] = ohlc["tz"]
            slugs[sym] = sl
            # keep previously stored timeframes that failed this run
            op = SITE / "data" / "ohlcv" / m / f"{sl}.json"
            if op.exists():
                try:
                    prev = json.loads(op.read_text())
                    for k, v in (prev.get("tf") or {}).items():
                        ohlc["tf"].setdefault(k, v)
                except Exception:
                    pass
            write_json(op, ohlc)
        now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        last_dates = sorted({r["dates"][-1] for r in out_assets if r.get("dates")})
        mk = {"market": m, "updated": old.get("updated"), "lastBar": last_dates[-1] if last_dates else None, "assets": out_assets, "tz": tzmap, "logos": logos, "slugs": slugs}
        changed = write_json(mpath, mk)
        if changed:
            mk["updated"] = now
            write_json(mpath, mk)
        report[m] = dict(total=len(out_assets), ok=ok, failed=failed, logos=len(logos))
        print(m, "total", len(out_assets), "ok", ok, "failed", failed, "logos", len(logos), flush=True)
    (SITE / "data" / "update-report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))

if __name__ == "__main__":
    main()
