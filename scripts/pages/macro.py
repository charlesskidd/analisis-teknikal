
import json, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
SITE_ROOT = HERE.parent.parent
SITE = SITE_ROOT / "data"
YF = HERE / "_work" / "yf"

def pct(a, b):
    return None if not b else round((a / b - 1) * 100, 2)

def perf(dates, closes):
    last = closes[-1]
    n = len(closes)
    def back(k):
        return closes[-1-k] if n > k else None
    # YTD: last close of previous year
    y = dates[-1][:4]
    prev = None
    for d, c in zip(dates, closes):
        if d[:4] < y:
            prev = c
    return {
        "d1": pct(last, back(1)),
        "w1": pct(last, back(5)),
        "m1": pct(last, back(21)),
        "m3": pct(last, back(63)),
        "ytd": pct(last, prev),
        "last": last,
        "date": dates[-1],
    }

SECTORS = [
    ("XLK", "Teknologi"), ("XLF", "Keuangan"), ("XLV", "Kesehatan"), ("XLE", "Energi"),
    ("XLY", "Konsumer Siklikal"), ("XLP", "Konsumer Defensif"), ("XLI", "Industri"),
    ("XLU", "Utilitas"), ("XLRE", "Real Estat"), ("XLB", "Material"), ("XLC", "Komunikasi"),
]
us = []
for sym, name in SECTORS + [("SPY", "S&P 500 (SPY)")]:
    j = json.loads((YF / f"{sym}.json").read_text())["chart"]["result"][0]
    ts = j["timestamp"]; q = j["indicators"]["quote"][0]
    dates=[]; closes=[]
    for i,t in enumerate(ts):
        c = q["close"][i]
        if c is None: continue
        dates.append(datetime.datetime.fromtimestamp(t, datetime.UTC).date().isoformat())
        closes.append(c)
    p = perf(dates, closes)
    p.update({"sym": sym, "name": name})
    us.append(p)

IDX_GROUPS = {
    "Perbankan": ["BBCA","BBRI","BMRI","BBNI","BRIS","ARTO","BBTN","PNBN","NISP","MEGA","BJBR","BJTM","BTPS","BFIN"],
    "Energi/Komoditas": ["BREN","AMMN","TPIA","BYAN","ADRO","PTBA","ITMG","ANTM","INCO","MDKA","MBMA","BRPT","PGAS","PGEO","CUAN","MEDC","AKRA","ADMR","HRUM","INKP","ESSA","NCKL","TINS","PTRO","INDY","DSNG","LSIP","AALI","TKIM","DSSA","GEMS","ELSA","RAJA","BUMI","ENRG","DOID","BRMS","TAPG","MYOH","TOBA","ISSP","UNTR","SMDR"],
    "Konsumer": ["ICBP","INDF","UNVR","KLBF","CPIN","JPFA","MAPI","AMRT","ACES","GGRM","HMSP","MYOR","SIDO","ERAA","HEAL","MIKA","SILO","ULTJ","CMRY","AVIA","MAPA","ASII","AUTO","SMSM","BIRD","SRTG"],
    "Telko/Tekno": ["TLKM","EXCL","ISAT","TOWR","TBIG","GOTO","BUKA","EMTK","MTEL"],
    "Properti/Infrastruktur": ["SMGR","INTP","JSMR","SMRA","BSDE","CTRA","PWON"],
}
mk = json.loads((SITE/"markets/idx.json").read_text())
by = {a["sym"].replace(".JK",""): a for a in mk["assets"]}
assigned = set(t for v in IDX_GROUPS.values() for t in v)
missing = [t for t in by if t not in assigned]
print("unassigned", missing)
idx = []
for g, ticks in IDX_GROUPS.items():
    members=[]
    for t in ticks:
        a = by.get(t)
        if not a: 
            print("missing", t); continue
        p = perf(a["dates"], a["c"])
        p.update({"sym": t, "name": a["name"]})
        members.append(p)
    def avg(key):
        xs=[m[key] for m in members if m[key] is not None]
        return round(sum(xs)/len(xs), 2) if xs else None
    idx.append({"name": g, "n": len(members), "d1": avg("d1"), "w1": avg("w1"), "m1": avg("m1"), "m3": avg("m3"), "ytd": avg("ytd"), "members": members})

# relative strength series from daily ohlcv, last ~1y aligned by date
REL = [("^GSPC","S&P 500"),("^JKSE","IHSG"),("GC=F","Emas"),("BTC-USD","Bitcoin"),("DX-Y.NYB","DXY"),("CL=F","Minyak WTI")]
gmk = json.loads((SITE/"markets/global.json").read_text())
series = {}
for sym, name in REL:
    a = next(x for x in gmk["assets"] if x["sym"] == sym)
    series[sym] = dict(zip(a["dates"], a["c"]))
# union dates within last 370 days
all_dates = sorted(set(d for s in series.values() for d in s))
cut = (datetime.date.fromisoformat(all_dates[-1]) - datetime.timedelta(days=370)).isoformat()
all_dates = [d for d in all_dates if d >= cut]
rel = {"dates": all_dates, "series": []}
for sym, name in REL:
    vals=[]; last=None
    for d in all_dates:
        if d in series[sym]:
            last = series[sym][d]
        vals.append(None if last is None else round(last, 4))
    rel["series"].append({"sym": sym, "name": name, "c": vals})

MACRO = [("^TNX","US 10Y Yield","%"),("DX-Y.NYB","DXY",""),("^VIX","VIX",""),("IDR=X","USD/IDR","Rp"),("GC=F","Emas","USD"),("CL=F","Minyak WTI","USD")]
macro=[]
for sym, name, unit in MACRO:
    a = next(x for x in gmk["assets"] if x["sym"] == sym)
    c=a["c"]; dates=a["dates"]
    spark = [round(x, 4) for x in c[-60:]]
    macro.append({
        "sym": sym, "name": name, "unit": unit, "last": c[-1], "date": dates[-1],
        "d1": pct(c[-1], c[-2]), "w1": pct(c[-1], c[-6]) if len(c)>6 else None,
        "m1": pct(c[-1], c[-22]) if len(c)>22 else None,
        "chg": round(c[-1]-c[-2], 4),
        "spark": spark,
    })

out = {"us": us, "idx": idx, "rel": rel, "macro": macro, "asof": max(x["date"] for x in macro)}
(SITE_ROOT / "data" / "pages" / "makro.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",",":")))
print("bytes", (SITE_ROOT / "data" / "pages" / "makro.json").stat().st_size)
for x in us: print(x["sym"], x["d1"], x["w1"], x["m1"], x["m3"], x["ytd"], x["date"])
for x in idx: print(x["name"], x["n"], x["d1"], x["w1"], x["m1"], x["m3"], x["ytd"])
for x in macro: print(x["name"], x["last"], x["d1"], x["date"])
print("rel dates", rel["dates"][0], rel["dates"][-1], len(rel["dates"]))
