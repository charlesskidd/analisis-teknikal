
import json, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
SITE_ROOT = HERE.parent.parent
import importlib.util
spec = importlib.util.spec_from_file_location("sc", "/workspace/gb56/screener.py")
# reuse functions by execing definitions only
src = (HERE / "screener.py").read_text()
defs = src.split("assets=[]")[0]
ns = {}
exec(defs, ns)
decode = ns["decode"]; ema = ns["ema"]; rsi = ns["rsi"]; adx = ns["adx"]; macd = ns["macd"]

SITE = SITE_ROOT / "data"
scr = json.loads((HERE / "_work" / "screener.json").read_text())
WIN = 48
WARM = 80  # extra bars before window for cloud (26 shift + 52) 

def ichi_cloud(h, l):
    N = len(h)
    def mid(n, i):
        if i < n-1: return None
        return (max(h[i-n+1:i+1]) + min(l[i-n+1:i+1])) / 2
    ten = [mid(9, i) for i in range(N)]
    kij = [mid(26, i) for i in range(N)]
    sa = [None]*N; sb = [None]*N
    for i in range(N):
        j = i - 26
        if j < 0: continue
        if ten[j] is not None and kij[j] is not None:
            sa[i] = (ten[j] + kij[j]) / 2
        if j >= 51:
            sb[i] = mid(52, j)
    return sa, sb

def hx(n):
    n = int(n)
    return format(n, "x") if n >= 0 else "-" + format(-n, "x")

def enc(vals, dec):
    # delta encoding of rounded ints; None -> "n"
    m = 10 ** dec
    out = []
    prev = None
    for v in vals:
        if v is None:
            out.append("n"); prev = None; continue
        iv = int(round(v * m))
        if prev is None:
            out.append(hx(iv))
        else:
            out.append(hx(iv - prev))
        prev = iv
    return str(dec) + "|" + ",".join(out)

def dec_for(vals, p):
    xs = [abs(v) for v in vals if v is not None]
    if not xs: return 2
    med = sorted(xs)[len(xs)//2]
    if med >= 1000: return 1
    if med >= 100: return 2
    if med >= 1: return max(p, 3) if med < 10 else 2
    if med >= 0.01: return 5
    return 7

series = {}
sizes = 0
for a in scr["assets"]:
    if not a["sig"]:
        continue
    m = a["m"]
    mk = json.loads((SITE/"markets"/f"{m}.json").read_text())
    sl = mk["slugs"][a["sym"]]
    o = json.loads((SITE/"ohlcv"/m/f"{sl}.json").read_text())
    ts, op, hi, lo, cl, vo = decode(o["tf"]["1d"])
    N = len(cl)
    e21 = ema(cl, 21); e50 = ema(cl, 50); e200 = ema(cl, 200)
    pdi, mdi, ax = adx(hi, lo, cl)
    rr = rsi(cl)
    mm, sg = macd(cl)
    sa, sb = ichi_cloud(hi, lo)
    start = max(0, N - WIN)
    dates = [datetime.datetime.fromtimestamp(t, datetime.UTC).date().isoformat() for t in ts[start:]]
    p = a["p"]
    dp = dec_for(cl[start:], p)
    pack = {
        "d": dates,
        "o": enc(op[start:], dp),
        "h": enc(hi[start:], dp),
        "l": enc(lo[start:], dp),
        "c": enc(cl[start:], dp),
        "e21": enc(e21[start:], dp),
        "e50": enc(e50[start:], dp),
        "e200": enc(e200[start:], dp),
        "pdi": enc(pdi[start:], 1),
        "mdi": enc(mdi[start:], 1),
        "adx": enc(ax[start:], 1),
        "rsi": enc(rr[start:], 1),
        "macd": enc(mm[start:], max(dp, 2)),
        "sig": enc(sg[start:], max(dp, 2)),
        "sa": enc(sa[start:], dp),
        "sb": enc(sb[start:], dp),
    }
    if any(x > 0 for x in vo[-30:]):
        pack["v"] = enc(vo[start:], 0)
        avg = []
        for i in range(start, N):
            if i >= 20:
                avg.append(sum(vo[i-20:i]) / 20)
            else:
                avg.append(None)
        pack["va"] = enc(avg, 0)
    key = a["m"] + "|" + a["sym"]
    series[key] = pack

out = HERE / "_work" / "screener_series.json"
out.write_text(json.dumps(series, ensure_ascii=False, separators=(",", ":")))
print("assets", len(series), "bytes", out.stat().st_size)
# sample decode check
k = next(iter(series))
print(k, json.dumps(series[k])[:500])
