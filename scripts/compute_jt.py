
import json, datetime, zoneinfo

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
def fn(folder, sym):
    return folder + "/" + sym.replace("^","IDX_").replace("=","_") + ".json"

def load(folder, sym):
    j=json.load(open(fn(folder, sym))); res=j["chart"]["result"][0]; m=res["meta"]
    tz=zoneinfo.ZoneInfo(m["exchangeTimezoneName"])
    q=res["indicators"]["quote"][0]
    rows={}
    for i,t in enumerate(res["timestamp"]):
        o,h,l,c=q["open"][i],q["high"][i],q["low"][i],q["close"][i]
        if None in (o,h,l,c): continue
        dt=datetime.datetime.fromtimestamp(t,tz).date()
        if o<=0: o=c
        if h<=0: h=c
        if l<=0: l=c
        h=max(h,o,c); l=min(l,o,c)
        if folder=="raw_w":
            key=(dt - datetime.timedelta(days=dt.weekday())).isoformat()
            if key in rows:
                po,ph,pl,pc,pd=rows[key]
                rows[key]=(po,max(ph,h),min(pl,l),c,dt.isoformat())
            else:
                rows[key]=(o,h,l,c,dt.isoformat())
        else:
            rows[dt.isoformat()]=(o,h,l,c,dt.isoformat())
    ks=sorted(rows)
    ds=[rows[k][4] for k in ks]
    return ds,[rows[k][:4] for k in ks],m

def rnd(x,p): return None if x is None else round(x,p)

def ema(a,n):
    out=[None]*len(a); k=2/(n+1)
    st=0
    while st<len(a) and a[st] is None: st+=1
    if len(a)-st<n: return out
    prev=sum(a[st:st+n])/n; out[st+n-1]=prev
    for i in range(st+n,len(a)):
        prev=a[i]*k+prev*(1-k); out[i]=prev
    return out

def adx(h,l,c,n=14):
    N=len(c)
    tr=[None]*N; pdm=[None]*N; mdm=[None]*N
    for i in range(1,N):
        up=h[i]-h[i-1]; dn=l[i-1]-l[i]
        pdm[i]=up if (up>dn and up>0) else 0.0
        mdm[i]=dn if (dn>up and dn>0) else 0.0
        tr[i]=max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    pdi=[None]*N; mdi=[None]*N; dx=[None]*N; ax=[None]*N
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

def prec(c):
    p=2
    if max(c)<10: p=4
    elif max(c)<100: p=3
    return p

def fp(x,p):
    d = 2 if abs(x)>=100 else (max(p,2) if abs(x)>=1 else 4)
    s=f"{x:,.{d}f}"
    return s.replace(",","X").replace(".",",").replace("X",".")

N_SHOW=150
W_SHOW=120
daily=[]; weekly=[]
for sym,name,tick,flag,group in ASSETS:
    ds,bars,m=load("raw",sym)
    o=[b[0] for b in bars]; h=[b[1] for b in bars]; l=[b[2] for b in bars]; c=[b[3] for b in bars]
    N=len(c); p=prec(c); ip=p+1
    base=dict(sym=sym,name=name,tick=tick,flag=flag,group=group,cur=m.get("currency") or "",p=p)
    last=c[-1]; prev=c[-2]
    s=N-N_SHOW
    def cut(a,pp,s=s): return [rnd(x,pp) for x in a[s:]]
    common=dict(base, dates=ds[s:], o=cut(o,p), h=cut(h,p), l=cut(l,p), c=cut(c,p), last=rnd(last,p), prev=rnd(prev,p), chg=rnd(last-prev,p if p>2 else 2), pct=round((last-prev)/prev*100,2), tf="1D")

    # ---- DI Cross JT
    ax,pdi,mdi=adx(h,l,c)
    A,P,M=ax[-1],pdi[-1],mdi[-1]
    slope = A-ax[-6]
    arah = "naik" if slope>0.5 else ("turun" if slope<-0.5 else "datar")
    if A<20: v="netral"
    elif P>M: v="bullish"
    elif M>P: v="bearish"
    else: v="netral"
    kuat = "tren lemah (ADX < 20)" if A<20 else ("tren kuat (ADX ≥ 25)" if A>=25 else "tren mulai terbentuk (ADX 20–25)")
    cross=None; ci=None
    for i in range(N-1, max(N-60,30), -1):
        a0=pdi[i-1]-mdi[i-1]; a1=pdi[i]-mdi[i]
        if a0<=0<a1: cross=["bullish", ds[i]]; ci=i; break
        if a0>=0>a1: cross=["bearish", ds[i]]; ci=i; break
    dom = f"+DI {P:.1f} di atas −DI {M:.1f}" if P>M else f"−DI {M:.1f} di atas +DI {P:.1f}"
    note = f"{dom}; ADX {A:.1f} — {kuat}, ADX {arah} dibanding 5 hari lalu."
    if cross: note += f" DI Cross {'bullish (+DI memotong ke atas −DI)' if cross[0]=='bullish' else 'bearish (−DI mengungguli +DI)'} terakhir pada {cross[1]}."
    d1=dict(common)
    d1["adx"]=cut(ax,2); d1["pdi"]=cut(pdi,2); d1["mdi"]=cut(mdi,2)
    d1["V"]={"dijt":{"v":v,"note":note,"cross":cross,"crossIdx": (ci-s) if ci is not None and ci>=s else None,
        "vals":{"+DI":rnd(P,2),"−DI":rnd(M,2),"ADX":rnd(A,2),"ADX 5 hari lalu":rnd(ax[-6],2)}}}
    daily.append(("dijt", d1))

    # ---- 21 EMA daily + weekly
    e21=ema(c,21)
    wds,wbars,wm=load("raw_w",sym)
    wo=[b[0] for b in wbars]; wh=[b[1] for b in wbars]; wl=[b[2] for b in wbars]; wc=[b[3] for b in wbars]
    we21=ema(wc,21)
    above = last>e21[-1]
    # streak
    streak=0
    for i in range(N-1, 20, -1):
        if (c[i]>e21[i])==above: streak+=1
        else: break
    # last cross
    lcross=None
    for i in range(N-1, max(N-120,22), -1):
        a0=c[i-1]-e21[i-1]; a1=c[i]-e21[i]
        if a0<=0<a1: lcross=["reclaim", ds[i]]; break
        if a0>=0>a1: lcross=["loss", ds[i]]; break
    dist=(last-e21[-1])/e21[-1]*100
    wabove = wc[-1]>we21[-1]
    wtxt = f"mingguan: harga {'di atas' if wabove else 'di bawah'} 21 EMA mingguan ({fp(we21[-1],p)})"
    if abs(dist)<=0.5:
        v="netral"; st=f"Harga sedang menguji 21 EMA harian (jarak {dist:+.2f}%)".replace(".",",")
    elif above:
        v="bullish"
        st = (f"Reclaim 21 EMA: harga kembali ditutup di atas 21 EMA sejak {lcross[1]}" if lcross and lcross[0]=="reclaim" and streak<=10 else f"Hold di atas 21 EMA selama {streak} hari")
    else:
        v="bearish"
        st = (f"Loss of 21 EMA: harga ditutup di bawah 21 EMA sejak {lcross[1]}" if lcross and lcross[0]=="loss" and streak<=10 else f"Bertahan di bawah 21 EMA selama {streak} hari")
    if (v=="bullish" and not wabove) or (v=="bearish" and wabove):
        v="netral"; st += "; namun timeframe mingguan berlawanan"
    note = st + f". Jarak harga ke 21 EMA harian {dist:+.2f}%".replace(".",",") + f"; {wtxt}."
    d2=dict(common)
    d2["e21"]=cut(e21,ip)
    d2["V"]={"ema21":{"v":v,"note":note,"vals":{"Harga":rnd(last,p),"EMA 21 harian":rnd(e21[-1],ip),"EMA 21 mingguan":rnd(we21[-1],ip),"Jarak %":round(dist,2)}}}
    daily.append(("ema21", d2))

    # ---- Struktur & Fibonacci JT
    W=90; s0=N-W
    hi_i=max(range(s0,N), key=lambda i:(h[i], i))
    lo_i=min(range(s0,N), key=lambda i:(l[i], -i))
    SH=h[hi_i]; SL=l[lo_i]; R=SH-SL
    up = lo_i < hi_i
    ratios=[0.236,0.382,0.5,0.618,0.786]
    fib={}
    if up:
        for rt in ratios: fib[str(rt)] = SH - rt*R
        fib["1.272"] = SL + 1.272*R; fib["1.618"] = SL + 1.618*R
        fib["0"]=SL; fib["1"]=SH
    else:
        for rt in ratios: fib[str(rt)] = SL + rt*R
        fib["1.272"] = SH - 1.272*R; fib["1.618"] = SH - 1.618*R
        fib["0"]=SH; fib["1"]=SL
    # pivots
    k=3
    ph=[i for i in range(max(s0,k), N-k) if h[i]==max(h[i-k:i+k+1])]
    pl=[i for i in range(max(s0,k), N-k) if l[i]==min(l[i-k:i+k+1])]
    recent_pl=[i for i in pl if i>=N-60]
    recent_ph=[i for i in ph if i>=N-60]
    neck_i = min(recent_pl, key=lambda i:l[i]) if recent_pl else None
    neck = l[neck_i] if neck_i is not None else None
    # double top: two pivot highs within 2%, separated by a meaningful trough (>= 2%)
    dt=None
    for x in range(len(recent_ph)):
        for y in range(x+1,len(recent_ph)):
            i1,i2=recent_ph[x],recent_ph[y]
            if i2-i1<5: continue
            pk=max(h[i1],h[i2])
            if abs(h[i1]-h[i2])/pk>0.02: continue
            nk=min(l[i1:i2+1])
            if (min(h[i1],h[i2])-nk)/pk < 0.02: continue
            if i2 < N-40: continue
            dt=(i1,i2,nk)
    tol=0.015
    chg5=(last-c[-6])/c[-6]*100
    state=""
    dt_break = dt is not None and last < dt[2] and last >= dt[2]*0.95
    dt_zone = dt is not None and last >= dt[2] and last >= 0.97*max(h[dt[0]],h[dt[1]])
    sup_ref = SL
    if recent_pl:
        cand=[l[i] for i in recent_pl if l[i] <= last*1.005]
        if cand: sup_ref=max(cand)
    if dt_break:
        v="bearish"; state=f"Breakdown neckline double top: harga ditutup di bawah neckline {fp(dt[2],p)}"
    elif last < SL:
        v="bearish"; state="Breakdown di bawah swing low 90 hari"
    elif up and last > SH:
        v="bullish"; state="Breakout di atas swing high, menuju ekstensi 1,272 / 1,618"
    elif dt_zone:
        v="bearish"; state="Harga berada di zona resistance / double top"
    elif abs(last-SH)/SH<=tol and chg5<=0:
        v="bearish"; state="Harga dekat resistance swing high dan mulai melemah"
    elif abs(last-SH)/SH<=tol:
        v="bullish"; state="Harga mendekati resistance swing high dengan momentum naik"
    elif (last-sup_ref)/sup_ref<=0.02 and chg5>0:
        v="bullish"; state=f"Support bounce: harga memantul dari area support {fp(sup_ref,p)}"
    else:
        if up:
            if last>=fib["0.5"]: v="bullish"; state="Tren swing naik; harga bertahan di atas level 0,5"
            elif last<fib["0.618"]: v="bearish"; state="Tren swing naik; harga turun menembus Golden Pocket 0,618"
            else: v="netral"; state="Harga berada di dalam Golden Pocket 0,5–0,618"
        else:
            if last<=fib["0.5"]: v="bearish"; state="Tren swing turun; pantulan belum melewati level 0,5"
            elif last>fib["0.618"]: v="bullish"; state="Tren swing turun; harga menembus Golden Pocket ke atas"
            else: v="netral"; state="Harga berada di dalam Golden Pocket 0,5–0,618"
    note = state + f". Swing {'naik' if up else 'turun'} 90 hari: high {fp(SH,p)} ({ds[hi_i]}), low {fp(SL,p)} ({ds[lo_i]})."
    if dt and (dt_break or dt_zone): note += f" Dua puncak mirip terdeteksi pada {ds[dt[0]]} dan {ds[dt[1]]} (neckline {fp(dt[2],p)})."
    d3=dict(common)
    vals={"Swing High":SH,"Swing Low":SL}
    for kk in ["0.236","0.382","0.5","0.618","0.786","1.272","1.618"]: vals[kk]=fib[kk]
    d3["fib"]={kk:rnd(vv,ip) for kk,vv in fib.items()}
    d3["V"]={"fibjt":{"v":v,"note":note,"trend":"naik" if up else "turun","hiDate":ds[hi_i],"loDate":ds[lo_i],
        "hiIdx":hi_i-s,"loIdx":lo_i-s,"state":state,
        "neckIdx": (neck_i-s) if neck_i is not None else None, "neck": rnd(neck,ip) if neck is not None else None,
        "dt": [dt[0]-s, dt[1]-s, rnd(dt[2],ip)] if dt else None,
        "vals":{kk:rnd(vv,ip) for kk,vv in vals.items()}}}
    daily.append(("fibjt", d3))

    # ---- weekly MACD
    e12=ema(wc,12); e26=ema(wc,26)
    macd=[None if e12[i] is None or e26[i] is None else e12[i]-e26[i] for i in range(len(wc))]
    sig=ema(macd,9)
    hist=[None if macd[i] is None or sig[i] is None else macd[i]-sig[i] for i in range(len(wc))]
    NW=len(wc)
    mcross=None; mi=None
    for i in range(NW-1, 35, -1):
        if None in (macd[i],sig[i],macd[i-1],sig[i-1]): break
        a0=macd[i-1]-sig[i-1]; a1=macd[i]-sig[i]
        if a0<=0<a1: mcross=["bullish", wds[i]]; mi=i; break
        if a0>=0>a1: mcross=["bearish", wds[i]]; mi=i; break
    mv,sv,hv=macd[-1],sig[-1],hist[-1]
    weeks = (NW-1-mi) if mi is not None else None
    if mv>sv: v="bullish"
    elif mv<sv: v="bearish"
    else: v="netral"
    if mcross:
        nm = "MACD Bull Cross" if mcross[0]=="bullish" else "MACD Bear Cross"
        note = f"{nm} mingguan terakhir pada minggu {mcross[1]} ({weeks} minggu lalu); saat ini MACD {'di atas' if mv>sv else 'di bawah'} Signal, {'di atas' if mv>0 else 'di bawah'} garis nol."
    else:
        note = f"MACD {'di atas' if mv>sv else 'di bawah'} Signal."
    if weeks is not None and weeks<=3: note += " Persilangan masih baru (≤ 3 minggu)."
    wp=prec(wc); wip=wp+1
    sw=max(0,NW-W_SHOW)
    wl_=wc[-1]; wprev=wc[-2]
    w1=dict(base, p=wp, tf="1W", dates=wds[sw:], o=[rnd(x,wp) for x in wo[sw:]], h=[rnd(x,wp) for x in wh[sw:]], l=[rnd(x,wp) for x in wl[sw:]], c=[rnd(x,wp) for x in wc[sw:]],
        last=rnd(wl_,wp), prev=rnd(wprev,wp), chg=rnd(wl_-wprev, wp if wp>2 else 2), pct=round((wl_-wprev)/wprev*100,2))
    w1["macd"]=[rnd(x,wip+1) for x in macd[sw:]]; w1["sig"]=[rnd(x,wip+1) for x in sig[sw:]]; w1["hist"]=[rnd(x,wip+1) for x in hist[sw:]]
    w1["V"]={"macdw":{"v":v,"note":note,"cross":mcross,"crossIdx": (mi-sw) if mi is not None and mi>=sw else None,
        "vals":{"MACD":rnd(mv,wip+1),"Signal":rnd(sv,wip+1),"Histogram":rnd(hv,wip+1)}}}
    weekly.append(w1)
    print(name, ds[-1], d1["V"]["dijt"]["v"], d2["V"]["ema21"]["v"], d3["V"]["fibjt"]["v"], "| W", wds[-1], w1["V"]["macdw"]["v"], mcross, "|", d3["V"]["fibjt"]["state"][:70])

out={}
for key,d in daily: out.setdefault(key,[]).append(d)
out["macdw"]=weekly
for key,arr in out.items():
    json.dump(arr, open(f"jt-{key}.json","w"), ensure_ascii=False, separators=(",",":"))
    cc={"bearish":0,"bullish":0,"netral":0}
    for a in arr: cc[a["V"][key]["v"]]+=1
    print(key, len(arr), cc)
