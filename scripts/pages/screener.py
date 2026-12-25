
import json, datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
SITE_ROOT = HERE.parent.parent
SITE = SITE_ROOT / "data"
MARKETS = [("global","Indeks Global & Makro"),("us","Saham US"),("idx","Saham IDX"),("crypto","Kripto"),("fx","Forex")]
LOOKBACK = 5

def decode(s):
    parts = s.split("|")
    m = 10 ** int(parts[0])
    ts = [int(parts[1], 16)]
    if parts[2]:
        for d in parts[2].split(","):
            ts.append(ts[-1] + int(d, 16))
    vals = parts[3].split(",") if len(parts) > 3 and parts[3] else []
    vols = parts[4].split(",") if len(parts) > 4 and parts[4] else []
    o=[];h=[];l=[];c=[];v=[]; prev=0
    for i in range(len(ts)):
        a = int(vals[i*4],16); dO=int(vals[i*4+1],16); dH=int(vals[i*4+2],16); dL=int(vals[i*4+3],16)
        cc = a if i==0 else prev + a
        oo = cc + dO
        o.append(oo/m); h.append((max(oo,cc)+dH)/m); l.append((min(oo,cc)-dL)/m); c.append(cc/m)
        v.append(int(vols[i],16) if i < len(vols) and vols[i] else 0)
        prev = cc
    return ts,o,h,l,c,v

def ema(a, n):
    out=[None]*len(a)
    if len(a) < n: return out
    k = 2/(n+1)
    s = sum(a[:n])/n
    out[n-1]=s
    for i in range(n, len(a)):
        s = a[i]*k + s*(1-k)
        out[i]=s
    return out

def rsi(c, n=14):
    out=[None]*len(c)
    if len(c) <= n: return out
    g=l=0.0
    for i in range(1,n+1):
        d=c[i]-c[i-1]
        if d>0: g+=d
        else: l-=d
    g/=n; l/=n
    out[n] = 100.0 if l==0 else 100-100/(1+g/l)
    for i in range(n+1,len(c)):
        d=c[i]-c[i-1]
        g=(g*(n-1)+max(d,0))/n
        l=(l*(n-1)+max(-d,0))/n
        out[i]=100.0 if l==0 else 100-100/(1+g/l)
    return out

def adx(h,l,c,n=14):
    N=len(c)
    pdi=[None]*N; mdi=[None]*N; ax=[None]*N
    if N < 2*n+1: return pdi,mdi,ax
    tr=[0.0]*N; pdm=[0.0]*N; mdm=[0.0]*N
    for i in range(1,N):
        up=h[i]-h[i-1]; dn=l[i-1]-l[i]
        pdm[i]= up if up>dn and up>0 else 0.0
        mdm[i]= dn if dn>up and dn>0 else 0.0
        tr[i]=max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    str_=sum(tr[1:n+1]); sp=sum(pdm[1:n+1]); sm=sum(mdm[1:n+1])
    dx=[]
    def put(i):
        p = 100*sp/str_ if str_ else 0.0
        m = 100*sm/str_ if str_ else 0.0
        pdi[i]=p; mdi[i]=m
        dx.append(100*abs(p-m)/(p+m) if p+m else 0.0)
        if len(dx)==n:
            ax[i]=sum(dx)/n
        elif len(dx)>n:
            ax[i]=(ax[i-1]*(n-1)+dx[-1])/n
    put(n)
    for i in range(n+1,N):
        str_ = str_ - str_/n + tr[i]
        sp = sp - sp/n + pdm[i]
        sm = sm - sm/n + mdm[i]
        put(i)
    return pdi,mdi,ax

def macd(c):
    e12=ema(c,12); e26=ema(c,26)
    m=[None if e12[i] is None or e26[i] is None else e12[i]-e26[i] for i in range(len(c))]
    start=next((i for i,x in enumerate(m) if x is not None), None)
    sig=[None]*len(c)
    if start is None: return m,sig
    vals=[m[i] for i in range(start,len(c))]
    s=ema(vals,9)
    for j,x in enumerate(s): sig[start+j]=x
    return m,sig

def ichimoku(h,l):
    N=len(h)
    def mid(n,i):
        if i < n-1: return None
        return (max(h[i-n+1:i+1])+min(l[i-n+1:i+1]))/2
    ten=[mid(9,i) for i in range(N)]
    kij=[mid(26,i) for i in range(N)]
    # cloud visible at bar i was computed 26 bars earlier
    top=[None]*N; bot=[None]*N
    for i in range(N):
        j=i-26
        if j < 0 or ten[j] is None or kij[j] is None or j < 51: continue
        sa=(ten[j]+kij[j])/2
        sb=mid(52,j)
        if sb is None: continue
        top[i]=max(sa,sb); bot[i]=min(sa,sb)
    return top,bot

def dstr(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.UTC).date().isoformat()

def scan(ts,o,h,l,c,v, has_vol):
    N=len(c)
    sig=[]
    dates=[dstr(t) for t in ts]
    lo = max(1, N-LOOKBACK)
    pdi,mdi,ax = adx(h,l,c)
    for i in range(lo,N):
        if pdi[i] is None or pdi[i-1] is None: continue
        if pdi[i-1] <= mdi[i-1] and pdi[i] > mdi[i]:
            sig.append(("di","bull",i, f"ADX {ax[i]:.1f}" if ax[i] is not None else ""))
        elif pdi[i-1] >= mdi[i-1] and pdi[i] < mdi[i]:
            sig.append(("di","bear",i, f"ADX {ax[i]:.1f}" if ax[i] is not None else ""))
    top,bot = ichimoku(h,l)
    for i in range(lo,N):
        if top[i] is None or top[i-1] is None: continue
        if c[i-1] <= top[i-1] and c[i] > top[i]:
            sig.append(("ichi","bull",i,"Tembus ke atas awan"))
        elif c[i-1] >= bot[i-1] and c[i] < bot[i]:
            sig.append(("ichi","bear",i,"Tembus ke bawah awan"))
    e50=ema(c,50); e200=ema(c,200)
    for i in range(lo,N):
        if None in (e50[i],e200[i],e50[i-1],e200[i-1]): continue
        if e50[i-1] <= e200[i-1] and e50[i] > e200[i]:
            sig.append(("gx","bull",i,"EMA 50 memotong ke atas EMA 200"))
        elif e50[i-1] >= e200[i-1] and e50[i] < e200[i]:
            sig.append(("gx","bear",i,"EMA 50 memotong ke bawah EMA 200"))
    e21=ema(c,21)
    for i in range(lo,N):
        if e21[i] is None or e21[i-1] is None: continue
        if c[i-1] <= e21[i-1] and c[i] > e21[i]:
            sig.append(("e21","bull",i,"Harga kembali ke atas 21 EMA"))
        elif c[i-1] >= e21[i-1] and c[i] < e21[i]:
            sig.append(("e21","bear",i,"Loss of 21 EMA"))
    r=rsi(c)
    for i in range(lo,N):
        if r[i] is None: continue
        if r[i] < 30:
            sig.append(("rsi","bull",i,f"RSI {r[i]:.1f} · oversold"))
        elif r[i] > 70:
            sig.append(("rsi","bear",i,f"RSI {r[i]:.1f} · overbought"))
    # RSI state: keep only the latest bar in window? If oversold persists, listing each day duplicates.
    # Keep the most recent day the condition holds, and note streak.
    m,sg = macd(c)
    for i in range(lo,N):
        if None in (m[i],sg[i],m[i-1],sg[i-1]): continue
        if m[i-1] <= sg[i-1] and m[i] > sg[i]:
            sig.append(("macd","bull",i,"MACD memotong ke atas Signal"))
        elif m[i-1] >= sg[i-1] and m[i] < sg[i]:
            sig.append(("macd","bear",i,"MACD memotong ke bawah Signal"))
    if has_vol:
        for i in range(lo,N):
            if i < 21: continue
            avg = sum(v[i-20:i])/20
            if avg > 0 and v[i] > 1.5*avg:
                ratio = v[i]/avg
                bull = c[i] >= c[i-1]
                sig.append(("vol","bull" if bull else "bear",i,f"Volume {ratio:.1f}x rata-rata 20 hari"))
    # collapse RSI repeats: keep last occurrence only
    rsi_rows=[s for s in sig if s[0]=="rsi"]
    sig=[s for s in sig if s[0]!="rsi"]
    if rsi_rows:
        last=rsi_rows[-1]
        streak=len(rsi_rows)
        note=last[3] + (f" · {streak} hari beruntun" if streak>1 else "")
        sig.append((last[0],last[1],last[2],note))
    out=[]
    for kind,side,i,note in sig:
        out.append({"k":kind,"s":side,"d":dates[i],"ago":N-1-i,"note":note})
    out.sort(key=lambda x:(x["ago"], x["k"]))
    return out

assets=[]
counts={}
for m,label in MARKETS:
    mk=json.loads((SITE/"markets"/f"{m}.json").read_text())
    for a in mk["assets"]:
        sl=mk["slugs"][a["sym"]]
        o=json.loads((SITE/"ohlcv"/m/f"{sl}.json").read_text())
        ts,op,hi,lo_,cl,vo=decode(o["tf"]["1d"])
        has_vol = any(x>0 for x in vo[-30:])
        sigs=scan(ts,op,hi,lo_,cl,vo,has_vol)
        chg = (cl[-1]/cl[-2]-1)*100 if len(cl)>1 and cl[-2] else 0
        assets.append({
            "m":m,"sym":a["sym"],"tick":a.get("tick") or a["sym"],"name":a["name"],
            "p":a.get("p",2),"last":cl[-1],"chg":round(chg,2),"date":dstr(ts[-1]),
            "sig":sigs,
        })
        for s in sigs:
            counts[(s["k"],s["s"])]=counts.get((s["k"],s["s"]),0)+1
print("assets",len(assets))
print(sorted(counts.items()))
bull=sum(len([s for s in a["sig"] if s["s"]=="bull"]) for a in assets)
bear=sum(len([s for s in a["sig"] if s["s"]=="bear"]) for a in assets)
print("bull",bull,"bear",bear,"withsig",sum(1 for a in assets if a["sig"]))
(HERE / "_work" / "screener.json").write_text(json.dumps({"lookback":LOOKBACK,"assets":assets},ensure_ascii=False,separators=(",",":")))
print("bytes", (HERE / "_work" / "screener.json").stat().st_size)
