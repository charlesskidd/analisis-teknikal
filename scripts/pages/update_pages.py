
#!/usr/bin/env python3
"""Perbarui data halaman Bab 4, Bab 5, Bab 6 dan carousel Sorotan Aset Bullish.

Dipanggil oleh scripts/update_home.py setelah data pasar harian diperbarui, sehingga
rutinitas harian ikut memperbarui:
  data/pages/screener.json        Radar & Screener Sinyal Harian (+ mini chart bukti)
  data/pages/makro.json           Dashboard Makro & Rotasi Sektor
  data/pages/backtester.json      Backtester Strategi Historis
  data/pages/kesimpulan-*.json    Kesimpulan Pasar Multi-Timeframe (4H, 1D, 1W, 1M)
  data/pages/watchlist.json       Watchlist Pribadi
  data/home.json -> spots         carousel Sorotan Aset Bullish di beranda
Jika satu bagian gagal, data lama bagian itu dipertahankan.
"""
import json, shutil, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
SITE = SCRIPTS.parent
WORK = HERE / "_work"
PAGES = SITE / "data" / "pages"
MK = ["global", "us", "idx", "crypto", "fx"]
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLY", "XLP", "XLI", "XLU", "XLRE", "XLB", "XLC", "SPY"]


def run(args, cwd):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout)[-600:])
    return p.stdout


def fetch_yahoo(sym, query, dest):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + "?" + query
    for a in range(4):
        try:
            host = "query1" if a % 2 == 0 else "query2"
            req = urllib.request.Request(url.replace("query1", host), headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=30).read()
            j = json.loads(data)
            if j.get("chart", {}).get("result") and len(j["chart"]["result"][0].get("timestamp") or []) > 30:
                dest.write_bytes(data)
                return True
        except Exception:
            pass
        time.sleep(1.5 * (a + 1))
    return False


def screener():
    run([sys.executable, "screener.py"], HERE)
    run([sys.executable, "series.py"], HERE)
    scr = json.loads((WORK / "screener.json").read_text())
    series = json.loads((WORK / "screener_series.json").read_text())
    scr["series"] = series
    if len(scr["assets"]) < 400:
        raise RuntimeError("screener hanya %d aset" % len(scr["assets"]))
    (PAGES / "screener.json").write_text(json.dumps(scr, ensure_ascii=False, separators=(",", ":")))
    (WORK / "screener_with_series.json").write_text(json.dumps(scr, ensure_ascii=False, separators=(",", ":")))
    return scr


def mtf():
    run([sys.executable, "build_mtf_data.py"], HERE)
    res = {}
    for m in MK:
        d = json.loads((WORK / "mtf" / (m + ".json")).read_text())
        if not d.get("assets"):
            raise RuntimeError("mtf kosong " + m)
        (PAGES / ("kesimpulan-%s.json" % m)).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        res[m] = d
    summ = WORK / "mtf" / "summary.json"
    return json.loads(summ.read_text()) if summ.exists() else None


def watchlist_carousel():
    run(["node", str(SCRIPTS / "consensus" / "list.mjs"), str(WORK / "consensus.json")], SITE)
    run([sys.executable, "build_data.py"], HERE)
    cards = json.loads((WORK / "carousel_bullish.json").read_text())
    keep = ["id", "m", "ml", "sym", "tick", "name", "cur", "p", "last", "chg", "date", "cb", "cr", "cn", "badges", "c", "e"]
    hp = SITE / "data" / "home.json"
    home = json.loads(hp.read_text())
    home["spots"] = [{k: c[k] for k in keep} for c in cards]
    hp.write_text(json.dumps(home, ensure_ascii=False, separators=(",", ":")))
    return len(cards)


def macro():
    yf = WORK / "yf"
    yf.mkdir(parents=True, exist_ok=True)
    bad = [s for s in SECTORS if not fetch_yahoo(s, "interval=1d&range=2y&includePrePost=false", yf / (s + ".json"))]
    if bad:
        raise RuntimeError("unduhan sektor gagal: %s" % bad)
    run([sys.executable, "macro.py"], HERE)


def backtester():
    bt = WORK / "bt"
    bt.mkdir(parents=True, exist_ok=True)
    src = (HERE / "bt_data.py").read_text()
    ns = {}
    exec(src.split("def hx")[0], ns)
    bad = []
    for m, f, sym, name, cur, p in ns["ASSETS"]:
        if not fetch_yahoo(sym, "interval=1d&range=5y&includePrePost=false", bt / ("d_" + f + ".json")):
            bad.append(sym + " 1d")
        if not fetch_yahoo(sym, "interval=1wk&period1=0&period2=9999999999", bt / ("w_" + f + ".json")):
            bad.append(sym + " 1wk")
    if bad:
        raise RuntimeError("unduhan backtester gagal: %s" % bad)
    run([sys.executable, "bt_data.py"], HERE)


def update_home_counts(scr, summary):
    hp = SITE / "data" / "home.json"
    home = json.loads(hp.read_text())
    bull = sum(1 for a in scr["assets"] for s in a["sig"] if s["s"] == "bull") if scr else None
    bear = sum(1 for a in scr["assets"] for s in a["sig"] if s["s"] == "bear") if scr else None
    wl = json.loads((PAGES / "watchlist.json").read_text())
    wl_counts = {"bullish": 0, "bearish": 0, "netral": 0}
    for a in wl:
        if a.get("cons") in wl_counts:
            wl_counts[a["cons"]] += 1
    for sec in home["sections"]:
        for it in sec[2]:
            u = it[1]
            if u == "screener.html" and scr is not None:
                it[3] = {"bearish": bear, "bullish": bull, "netral": 0}
            elif u.startswith("kesimpulan-") and summary:
                m = u[len("kesimpulan-"):-len(".html")]
                if m in summary:
                    al = summary[m]["align"]
                    it[3] = {"bearish": al["bear"], "bullish": al["bull"], "netral": al["mix"]}
            elif u == "watchlist.html":
                it[3] = wl_counts
    hp.write_text(json.dumps(home, ensure_ascii=False, separators=(",", ":")))


def main():
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    PAGES.mkdir(parents=True, exist_ok=True)
    scr = summary = None
    for name, fn in [("screener", screener), ("mtf", mtf), ("watchlist+carousel", watchlist_carousel), ("makro", macro), ("backtester", backtester)]:
        try:
            r = fn()
            if name == "screener":
                scr = r
            if name == "mtf":
                summary = r
            print("pages:", name, "diperbarui", "" if r is None or isinstance(r, (dict,)) else r)
        except Exception as e:
            print("pages:", name, "gagal, data lama dipertahankan:", str(e)[:400])
    try:
        update_home_counts(scr, summary)
    except Exception as e:
        print("pages: hitungan beranda gagal", e)
    shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
