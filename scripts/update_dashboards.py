#!/usr/bin/env python3
"""Perbarui data dashboard indikator (26 aset global) dari Yahoo Finance."""
import json, os, shutil, subprocess, sys, tempfile, urllib.request, urllib.parse, time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
SITE = ROOT / "site" if (ROOT / "site").is_dir() else ROOT
SYMS = ["^JKSE","^GSPC","^NDX","^DJI","^HSI","^N225","^FTSE","^GDAXI","000001.SS","^GSPTSE","^AXJO","^STOXX50E","^KS11","DX-Y.NYB","EURUSD=X","JPY=X","IDR=X","GBPUSD=X","GC=F","SI=F","CL=F","NG=F","BTC-USD","ETH-USD","SOL-USD","XRP-USD"]

def fname(sym):
    return sym.replace("^", "IDX_").replace("=", "_").replace("/", "_") + ".json"

def fetch(sym, query, dest):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym) + "?" + query
    for a in range(4):
        try:
            req = urllib.request.Request(url.replace("query1", "query1" if a % 2 == 0 else "query2"), headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=30).read()
            j = json.loads(data)
            if j.get("chart", {}).get("result") and len(j["chart"]["result"][0].get("timestamp") or []) > 30:
                dest.write_bytes(data)
                return True
        except Exception as e:
            pass
        time.sleep(1.5 * (a + 1))
    return False

def main():
    work = Path(tempfile.mkdtemp(prefix="dash-"))
    (work / "raw").mkdir(); (work / "raw_w").mkdir()
    shutil.copy(SCRIPTS / "compute.py", work); shutil.copy(SCRIPTS / "compute_jt.py", work)
    bad = []
    for s in SYMS:
        if not fetch(s, "range=2y&interval=1d&includePrePost=false", work / "raw" / fname(s)):
            bad.append(s + " 1d")
        if not fetch(s, "range=10y&interval=1wk", work / "raw_w" / fname(s)):
            bad.append(s + " 1wk")
    if bad:
        print("dashboard: unduhan gagal, data lama dipertahankan:", bad)
        return 0
    for script in ("compute.py", "compute_jt.py"):
        p = subprocess.run([sys.executable, script], cwd=work, capture_output=True, text=True)
        if p.returncode != 0:
            print("dashboard: gagal", script, p.stderr[-800:], "data lama dipertahankan")
            return 0
    out = SITE / "data" / "dashboards"
    out.mkdir(parents=True, exist_ok=True)
    assets = json.loads((work / "assets.json").read_text())
    if len(assets) != 26:
        print("dashboard: jumlah aset tidak 26, data lama dipertahankan"); return 0
    blob = json.dumps(assets, ensure_ascii=False, separators=(",", ":"))
    for k in ("ichimoku", "ema", "macd", "rsi", "stoch", "fib", "bb"):
        (out / f"{k}.json").write_text(blob)
    for k in ("dijt", "ema21", "macdw", "fibjt"):
        arr = json.loads((work / f"jt-{k}.json").read_text())
        if len(arr) != 26:
            print("dashboard: jt", k, "tidak lengkap"); continue
        (out / f"{k}.json").write_text(json.dumps(arr, ensure_ascii=False, separators=(",", ":")))
    print("dashboard: diperbarui, bar terakhir", assets[0]["dates"][-1])
    return 0

if __name__ == "__main__":
    sys.exit(main())
