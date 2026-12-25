
import json, glob, datetime, zoneinfo, math

ASSETS = [
 ("^JKSE","IHSG","JKSE","id","Indeks"),
 ("^GSPC","S&P 500","GSPC","us","Indeks"),
 ("^NDX","Nasdaq 100","NDX","us","Indeks"),
 ("^DJI","Dow Jones","DJI","us","Indeks"),
 ("^HSI","Hang Seng","HSI","hk","Indeks"),
 ("^N225","Nikkei 225","N225","jp","Indeks"),
 ("^FTSE","FTSE 100","FTSE","gb","Indeks"),
 ("^GDAXI","DAX","DAX","de","Indeks"),
 ("000001.SS","Shanghai","SSEC","cn","Indeks"),
 ("^GSPTSE","S&P/TSX","TSX","ca","Indeks"),
 ("^AXJO","ASX 200","AXJO","au","Indeks"),
 ("^STOXX50E","Euro Stoxx 50","STOXX50E","eu","Indeks"),
 ("^KS11","KOSPI","KS11","kr","Indeks"),
 ("DX-Y.NYB","DXY","DXY","us","Mata Uang"),
 ("EURUSD=X","EUR/USD","EURUSD","euus","Mata Uang"),
 ("JPY=X","USD/JPY","USDJPY","jp","Mata Uang"),
 ("IDR=X","USD/IDR","USDIDR","id","Mata Uang"),
 ("GBPUSD=X","GBP/USD","GBPUSD","gb","Mata Uang"),
 ("GC=F","Emas","GC","gold","Komoditas"),
 ("SI=F","Perak","SI","silver","Komoditas"),
 ("CL=F","Minyak WTI","WTI","oil","Komoditas"),
 ("NG=F","Gas Alam","NG","gas","Komoditas"),
 ("BTC-USD","Bitcoin","BTC","btc","Kripto"),
 ("ETH-USD","Ethereum","ETH","eth","Kripto"),
 ("SOL-USD","Solana","SOL","sol","Kripto"),
 ("XRP-USD","XRP","XRP","xrp","Kripto"),
]
def fname(sym):
    return "raw/" + sym.replace("^","IDX_").replace("=","_").replace("/","_") + ".json"

def load(sym):
    j=json.load(open(fname(sym))); res=j["chart"]["result"][0]; m=res["meta"]
    tz=zoneinfo.ZoneInfo(m["exchangeTimezoneName"])
    q=res["indicators"]["quote"][0]
    rows={}
    for i,t in enumerate(res["timestamp"]):
        o,h,l,c=q["open"][i],q["high"][i],q["low"][i],q["close"][i]
        if None in (o,h,l,c): continue
        d=datetime.datetime.fromtimestamp(t,tz).date().isoformat()
        if o<=0: o=c
        if h<=0: h=c
        if l<=0: l=c
        h=max(h,o,c); l=min(l,o,c)
        rows[d]=(o,h,l,c)  # later duplicate overwrites -> keep last
    ds=sorted(rows)
    return ds, [rows[d] for d in ds], m

def r(x, p):
    return None if x is None else round(x, p)

def sma(a, n):
    out=[None]*len(a)
    for i in range(n-1, len(a)):
        w=a[i-n+1:i+1]
        if any(v is None for v in w): continue
        out[i]=sum(w)/n
    return out

def ema(a, n):
    out=[None]*len(a)
    k=2/(n+1)
    # seed with SMA of first n valid
    start=None
    for i in range(len(a)):
        if a[i] is not None:
            start=i; break
    if start is None or len(a)-start < n: return out
    s=sum(a[start:start+n])/n
    out[start+n-1]=s
    prev=s
    for i in range(start+n, len(a)):
        prev=a[i]*k+prev*(1-k)
        out[i]=prev
    return out

def rsi(c, n=14):
    out=[None]*len(c)
    gains=[]; losses=[]
    ag=al=None
    for i in range(1,len(c)):
        ch=c[i]-c[i-1]
        g=max(ch,0); l=max(-ch,0)
        if i<=n:
            gains.append(g); losses.append(l)
            if i==n:
                ag=sum(gains)/n; al=sum(losses)/n
                out[i]=100 if al==0 else 100-100/(1+ag/al)
        else:
            ag=(ag*(n-1)+g)/n; al=(al*(n-1)+l)/n
            out[i]=100 if al==0 else 100-100/(1+ag/al)
    return out

def stdev(a, n):
    out=[None]*len(a)
    for i in range(n-1,len(a)):
        w=a[i-n+1:i+1]; m=sum(w)/n
        out[i]=math.sqrt(sum((x-m)**2 for x in w)/n)
    return out

def stoch(h,l,c,n=14,ks=3,ds=3):
    raw=[None]*len(c)
    for i in range(n-1,len(c)):
        hh=max(h[i-n+1:i+1]); ll=min(l[i-n+1:i+1])
        raw[i]=50.0 if hh==ll else (c[i]-ll)/(hh-ll)*100
    k=sma(raw,ks)
    d=sma(k,ds)
    return k,d

def adx(h,l,c,n=14):
    N=len(c)
    tr=[None]*N; pdm=[None]*N; mdm=[None]*N
    for i in range(1,N):
        up=h[i]-h[i-1]; dn=l[i-1]-l[i]
        pdm[i]=up if (up>dn and up>0) else 0.0
        mdm[i]=dn if (dn>up and dn>0) else 0.0
        tr[i]=max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    pdi=[None]*N; mdi=[None]*N; dx=[None]*N; ax=[None]*N
    if N < 2*n+2: return ax,pdi,mdi
    str_=sum(tr[1:n+1]); sp=sum(pdm[1:n+1]); sm=sum(mdm[1:n+1])
    def put(i):
        pdi[i]=0 if str_==0 else 100*sp/str_
        mdi[i]=0 if str_==0 else 100*sm/str_
        s=pdi[i]+mdi[i]
        dx[i]=0 if s==0 else 100*abs(pdi[i]-mdi[i])/s
    put(n)
    for i in range(n+1,N):
        str_=str_-str_/n+tr[i]; sp=sp-sp/n+pdm[i]; sm=sm-sm/n+mdm[i]
        put(i)
    first=2*n-1
    ax[first]=sum(dx[n:first+1])/n
    for i in range(first+1,N):
        ax[i]=(ax[i-1]*(n-1)+dx[i])/n
    return ax,pdi,mdi

def hh(a,i,n): return max(a[i-n+1:i+1])
def ll(a,i,n): return min(a[i-n+1:i+1])

N_SHOW=150
out_assets=[]
for sym,name,tick,flag,group in ASSETS:
    ds,bars,m=load(sym)
    o=[b[0] for b in bars]; h=[b[1] for b in bars]; l=[b[2] for b in bars]; c=[b[3] for b in bars]
    N=len(c)
    # precision
    p = 2
    if max(c) < 10: p = 4
    elif max(c) < 100: p = 3
    # Ichimoku
    ten=[None]*N; kij=[None]*N; sa_raw=[None]*N; sb_raw=[None]*N
    for i in range(N):
        if i>=8: ten[i]=(hh(h,i,9)+ll(l,i,9))/2
        if i>=25: kij[i]=(hh(h,i,26)+ll(l,i,26))/2
        if ten[i] is not None and kij[i] is not None: sa_raw[i]=(ten[i]+kij[i])/2
        if i>=51: sb_raw[i]=(hh(h,i,52)+ll(l,i,52))/2
    # spans plotted at i come from i-26
    spanA=[None]*N; spanB=[None]*N
    for i in range(N):
        if i-26>=0:
            spanA[i]=sa_raw[i-26]; spanB[i]=sb_raw[i-26]
    # future cloud: 26 bars ahead, values computed at last bars
    futA=[sa_raw[N-26+k] if N-26+k < N else None for k in range(26)]
    futB=[sb_raw[N-26+k] if N-26+k < N else None for k in range(26)]
    chikou_ref = c[N-1-26] if N>26 else None  # price where chikou (current close) is plotted
    e12=ema(c,12); e26=ema(c,26)
    macd=[None if e12[i] is None or e26[i] is None else e12[i]-e26[i] for i in range(N)]
    sig=ema(macd,9)
    hist=[None if macd[i] is None or sig[i] is None else macd[i]-sig[i] for i in range(N)]
    rs=rsi(c,14)
    mid=sma(c,20); sd=stdev(c,20)
    up=[None if mid[i] is None else mid[i]+2*sd[i] for i in range(N)]
    lo=[None if mid[i] is None else mid[i]-2*sd[i] for i in range(N)]
    bw=[None if mid[i] in (None,0) else (up[i]-lo[i])/mid[i]*100 for i in range(N)]
    ema20=ema(c,20); ema50=ema(c,50); ema200=ema(c,200)
    k_,d_=stoch(h,l,c)
    ax,pdi,mdi=adx(h,l,c)
    # fibonacci swing over last 90 bars
    W=90
    s0=N-W
    hi_i=max(range(s0,N), key=lambda i:(h[i], i))
    lo_i=min(range(s0,N), key=lambda i:(l[i], -i))
    SH=h[hi_i]; SL=l[lo_i]
    uptrend = lo_i < hi_i
    ratios=[0.236,0.382,0.5,0.618,0.786]
    if uptrend:
        fib={rt: SH - rt*(SH-SL) for rt in ratios}
    else:
        fib={rt: SL + rt*(SH-SL) for rt in ratios}
    last=c[-1]; prev=c[-2]
    chg=last-prev; pct=chg/prev*100

    # verdicts
    V={}
    # ichimoku
    top=max(spanA[-1],spanB[-1]); bot=min(spanA[-1],spanB[-1])
    if last>top and ten[-1]>kij[-1]: iv="bullish"
    elif last<bot and ten[-1]<kij[-1]: iv="bearish"
    else: iv="netral"
    pos = "di atas awan" if last>top else ("di bawah awan" if last<bot else "di dalam awan")
    tk = "Tenkan di atas Kijun" if ten[-1]>kij[-1] else ("Tenkan di bawah Kijun" if ten[-1]<kij[-1] else "Tenkan = Kijun")
    # recent TK cross
    cross=None
    for i in range(N-1, max(N-30,26), -1):
        if ten[i] is None or kij[i] is None or ten[i-1] is None or kij[i-1] is None: break
        a0=ten[i-1]-kij[i-1]; a1=ten[i]-kij[i]
        if a0<=0<a1: cross=("bullish", ds[i]); break
        if a0>=0>a1: cross=("bearish", ds[i]); break
    chik = "Chikou di atas harga 26 hari lalu" if last>chikou_ref else "Chikou di bawah harga 26 hari lalu"
    fut_col = "awan depan hijau (Span A > Span B)" if futA[-1]>futB[-1] else "awan depan merah (Span A < Span B)"
    V["ichimoku"]={"v":iv,"note":f"Harga {pos}; {tk}; {chik}; {fut_col}.","cross":cross,
        "vals":{"Tenkan":ten[-1],"Kijun":kij[-1],"Span A":spanA[-1],"Span B":spanB[-1],"Chikou":last}}

    # fib
    g_hi=max(fib[0.5],fib[0.618]); g_lo=min(fib[0.5],fib[0.618])
    if uptrend:
        if last>=fib[0.5]: fv="bullish"
        elif last<fib[0.618]: fv="bearish"
        else: fv="netral"
    else:
        if last<=fib[0.5]: fv="bearish"
        elif last>fib[0.618]: fv="bullish"
        else: fv="netral"
    if last> g_hi: zone="di atas Golden Pocket"
    elif last< g_lo: zone="di bawah Golden Pocket"
    else: zone="di dalam Golden Pocket (0,5–0,618)"
    arah="naik (swing low mendahului swing high)" if uptrend else "turun (swing high mendahului swing low)"
    V["fib"]={"v":fv,"note":f"Swing {arah} dalam 90 hari terakhir; harga penutupan {zone}.","trend":"naik" if uptrend else "turun",
        "vals":{"Swing High":SH,"Swing Low":SL,**{str(rt):fib[rt] for rt in ratios}},
        "hiDate":ds[hi_i],"loDate":ds[lo_i],"hiIdx":hi_i-(N-N_SHOW),"loIdx":lo_i-(N-N_SHOW)}

    # macd
    mv,sv=macd[-1],sig[-1]
    if mv>sv and mv>0: mcv="bullish"
    elif mv<sv and mv<0: mcv="bearish"
    else: mcv="netral"
    rel="MACD di atas Signal" if mv>sv else "MACD di bawah Signal"
    zero="di atas garis nol" if mv>0 else "di bawah garis nol"
    mcross=None
    for i in range(N-1, max(N-40,35), -1):
        if None in (macd[i],sig[i],macd[i-1],sig[i-1]): break
        a0=macd[i-1]-sig[i-1]; a1=macd[i]-sig[i]
        if a0<=0<a1: mcross=("bullish", ds[i]); break
        if a0>=0>a1: mcross=("bearish", ds[i]); break
    V["macd"]={"v":mcv,"note":f"{rel} dan {zero}; histogram {'positif' if hist[-1]>0 else 'negatif'}.","cross":mcross,
        "vals":{"MACD":mv,"Signal":sv,"Histogram":hist[-1]}}

    # rsi
    rv=rs[-1]
    if rv>=70: rsv="bullish"; zn="zona overbought (≥70)"
    elif rv<=30: rsv="bearish"; zn="zona oversold (≤30)"
    elif rv>55: rsv="bullish"; zn="di atas midline 50"
    elif rv<45: rsv="bearish"; zn="di bawah midline 50"
    else: rsv="netral"; zn="di sekitar midline 50 (45–55)"
    V["rsi"]={"v":rsv,"note":f"RSI {rv:.1f} {zn}.","vals":{"RSI":rv}}

    # bollinger
    bws=[x for x in bw[-120:] if x is not None]
    srt=sorted(bws); pct20=srt[max(0,int(len(srt)*0.2)-1)]
    squeeze = bw[-1] <= pct20
    if squeeze: bbv="netral"
    elif last>mid[-1]: bbv="bullish"
    elif last<mid[-1]: bbv="bearish"
    else: bbv="netral"
    if last>up[-1]: bp="menembus pita atas"
    elif last<lo[-1]: bp="menembus pita bawah"
    elif last>mid[-1]: bp="di atas garis tengah"
    else: bp="di bawah garis tengah"
    V["bb"]={"v":bbv,"note":f"Harga {bp}; bandwidth {bw[-1]:.2f}% {'— squeeze (≤ persentil 20 dari 120 hari)' if squeeze else '— tidak squeeze'}.","squeeze":squeeze,
        "vals":{"Upper":up[-1],"Middle":mid[-1],"Lower":lo[-1],"Bandwidth":bw[-1],"%B": (last-lo[-1])/(up[-1]-lo[-1])*100 if up[-1]!=lo[-1] else 50}}

    # ema
    a20,a50,a200=ema20[-1],ema50[-1],ema200[-1]
    if a20>a50>a200 and last>a20: ev="bullish"; st="struktur Golden (EMA20 > EMA50 > EMA200) dan harga di atas EMA20"
    elif a20<a50<a200 and last<a20: ev="bearish"; st="struktur Death (EMA20 < EMA50 < EMA200) dan harga di bawah EMA20"
    else:
        ev="netral"
        order = "EMA20 > EMA50 > EMA200" if a20>a50>a200 else ("EMA20 < EMA50 < EMA200" if a20<a50<a200 else "susunan EMA campuran")
        st = f"{order}; harga {'di atas' if last>a50 else 'di bawah'} EMA50"
    V["ema"]={"v":ev,"note":st+".","vals":{"EMA20":a20,"EMA50":a50,"EMA200":a200}}

    # stoch adx
    kv,dv,adv,pv,mvv=k_[-1],d_[-1],ax[-1],pdi[-1],mdi[-1]
    if adv<20: sv_="netral"; why=f"ADX {adv:.1f} < 20 (tren lemah)"
    elif pv>mvv and kv>=dv: sv_="bullish"; why=f"+DI {pv:.1f} > −DI {mvv:.1f}, ADX {adv:.1f} ≥ 20, %K di atas %D"
    elif mvv>pv and kv<=dv: sv_="bearish"; why=f"−DI {mvv:.1f} > +DI {pv:.1f}, ADX {adv:.1f} ≥ 20, %K di bawah %D"
    else:
        sv_="netral"
        why=f"DI dan Stochastic tidak searah (+DI {pv:.1f}, −DI {mvv:.1f}, %K {kv:.1f}, %D {dv:.1f}); ADX {adv:.1f}"
    dcross=None
    for i in range(N-1, max(N-40,30), -1):
        if None in (pdi[i],mdi[i],pdi[i-1],mdi[i-1]): break
        a0=pdi[i-1]-mdi[i-1]; a1=pdi[i]-mdi[i]
        if a0<=0<a1: dcross=("bullish", ds[i]); break
        if a0>=0>a1: dcross=("bearish", ds[i]); break
    V["stoch"]={"v":sv_,"note":why+".","cross":dcross,"vals":{"%K":kv,"%D":dv,"ADX":adv,"+DI":pv,"−DI":mvv}}

    s=N-N_SHOW
    def cut(a, pp): return [r(x,pp) for x in a[s:]]
    ip = p+1 if p<4 else p+1
    asset={
      "sym":sym,"name":name,"tick":tick,"flag":flag,"group":group,
      "cur":m.get("currency") or "",
      "dates":ds[s:],
      "o":cut(o,p),"h":cut(h,p),"l":cut(l,p),"c":cut(c,p),
      "last":r(last,p),"prev":r(prev,p),"chg":r(chg,p if p>2 else 2),"pct":round(pct,2),
      "p":p,
      "ten":cut(ten,ip),"kij":cut(kij,ip),"sa":cut(spanA,ip),"sb":cut(spanB,ip),
      "futA":[r(x,ip) for x in futA],"futB":[r(x,ip) for x in futB],
      "macd":cut(macd,ip+1),"sig":cut(sig,ip+1),"hist":cut(hist,ip+1),
      "rsi":cut(rs,2),
      "bbu":cut(up,ip),"bbm":cut(mid,ip),"bbl":cut(lo,ip),"bw":cut(bw,2),
      "e20":cut(ema20,ip),"e50":cut(ema50,ip),"e200":cut(ema200,ip),
      "k":cut(k_,2),"d":cut(d_,2),"adx":cut(ax,2),"pdi":cut(pdi,2),"mdi":cut(mdi,2),
      "fib":{k2:r(v2,ip) for k2,v2 in V["fib"]["vals"].items()},
      "V":V,
      "barsTotal":N,
    }
    # round verdict vals
    for kk in V:
        V[kk]["vals"]={a:r(b, ip+1 if kk=="macd" else (2 if kk in ("rsi","stoch") else ip)) for a,b in V[kk]["vals"].items()}
    out_assets.append(asset)

for _a in out_assets: _a.pop("barsTotal",None)
json.dump(out_assets, open("assets.json","w"), ensure_ascii=False, separators=(",",":"))
for a in out_assets:
    print(a["name"], a["dates"][-1], a["last"], a["pct"], a.get("barsTotal"), {k:v["v"] for k,v in a["V"].items()})
import os
print("size", os.path.getsize("assets.json"))
