
import json, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
SITE_ROOT = HERE.parent.parent
BT = HERE / "_work" / "bt"
ASSETS = [
  ("global","GSPC","^GSPC","S&P 500","USD",2),
  ("global","NDX","^NDX","Nasdaq 100","USD",2),
  ("global","JKSE","^JKSE","IHSG","IDR",2),
  ("global","N225","^N225","Nikkei 225","JPY",2),
  ("global","HSI","^HSI","Hang Seng","HKD",2),
  ("global","GCF","GC=F","Emas","USD",2),
  ("global","CLF","CL=F","Minyak WTI","USD",2),
  ("global","DX-Y.NYB","DX-Y.NYB","DXY","",2),
  ("crypto","BTC-USD","BTC-USD","Bitcoin","USD",2),
  ("crypto","ETH-USD","ETH-USD","Ethereum","USD",2),
  ("crypto","SOL-USD","SOL-USD","Solana","USD",2),
  ("crypto","XRP-USD","XRP-USD","XRP","USD",4),
  ("crypto","BNB-USD","BNB-USD","BNB","USD",2),
  ("us","AAPL","AAPL","Apple","USD",2),
  ("us","NVDA","NVDA","NVIDIA","USD",2),
  ("us","MSFT","MSFT","Microsoft","USD",2),
  ("us","AMZN","AMZN","Amazon","USD",2),
  ("us","GOOGL","GOOGL","Alphabet","USD",2),
  ("us","META","META","Meta","USD",2),
  ("us","TSLA","TSLA","Tesla","USD",2),
  ("us","JPM","JPM","JPMorgan Chase","USD",2),
  ("idx","BBCA.JK","BBCA.JK","BCA","IDR",0),
  ("idx","BBRI.JK","BBRI.JK","BRI","IDR",0),
  ("idx","BMRI.JK","BMRI.JK","Bank Mandiri","IDR",0),
  ("idx","TLKM.JK","TLKM.JK","Telkom Indonesia","IDR",0),
  ("idx","ASII.JK","ASII.JK","Astra International","IDR",0),
  ("fx","EURUSDX","EURUSD=X","EUR/USD","",4),
  ("fx","IDRX","IDR=X","USD/IDR","",0),
  ("fx","GBPUSDX","GBPUSD=X","GBP/USD","",4),
  ("fx","JPYX","JPY=X","USD/JPY","",2),
]

def hx(n):
    n=int(round(n)); return format(n,'x') if n>=0 else '-'+format(-n,'x')

def clean(rows):
    out=[]
    for t,o,h,l,c in rows:
        if c is None or c <= 0: continue
        if o is None or o <= 0 or o < c*0.5 or o > c*1.8: o = c
        if h is None or h <= 0 or h > c*1.8 or h < max(o,c): h = max(o,c)
        if l is None or l <= 0 or l < c*0.5 or l > min(o,c): l = min(o,c)
        out.append((t,o,h,l,c))
    return out

def load(prefix, f):
    j=json.loads((BT/f"{prefix}_{f}.json").read_text())["chart"]["result"][0]
    ts=j["timestamp"]; q=j["indicators"]["quote"][0]
    rows=[]
    for i,t in enumerate(ts):
        rows.append((t,q["open"][i],q["high"][i],q["low"][i],q["close"][i]))
    return clean(rows)

def choose_dec(rows, p):
    closes=sorted(abs(r[4]) for r in rows)
    med=closes[len(closes)//2]
    if med >= 1000: d=2
    elif med >= 1: d=max(p,4) if med<100 else 2
    elif med >= 0.01: d=max(p,6)
    else: d=max(p,8)
    return int(min(max(d,0),10))

def encode(rows, dec):
    m=10**dec
    ints=[[int(r[0]),int(round(r[1]*m)),int(round(r[2]*m)),int(round(r[3]*m)),int(round(r[4]*m))] for r in rows]
    deltas=[format(round((ints[i][0]-ints[i-1][0])/86400),'x') for i in range(1,len(ints))]
    vals=[]; prev=0
    for i,(t,o,h,l,c) in enumerate(ints):
        a=c if i==0 else c-prev
        vals += [hx(a), hx(o-c), hx(h-max(o,c)), hx(min(o,c)-l)]
        prev=c
    return str(dec)+'|'+format(ints[0][0],'x')+'|'+','.join(deltas)+'|'+','.join(vals)

def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.UTC).date().isoformat()

out=[]
for m,f,sym,name,cur,p in ASSETS:
    d=load("d", f)
    w=load("w", f)
    cut = d[-1][0] - 4*365.25*86400
    d4=[r for r in d if r[0] >= cut]
    dd=choose_dec(d4,p); wd=choose_dec(w,p)
    out.append({
        "m": m, "sym": sym, "name": name, "cur": cur, "p": p,
        "d": encode(d4, dd), "w": encode(w, wd),
        "d0": iso(d4[0][0]), "d1": iso(d4[-1][0]), "w0": iso(w[0][0]),
        "dn": len(d4), "wn": len(w),
    })
    print(sym, "daily", len(d4), iso(d4[0][0]), "weekly", len(w), iso(w[0][0]), "chars", len(out[-1]["d"])+len(out[-1]["w"]))
(SITE_ROOT / "data" / "pages" / "backtester.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",",":")))
print("bytes", (SITE_ROOT / "data" / "pages" / "backtester.json").stat().st_size, "assets", len(out))
