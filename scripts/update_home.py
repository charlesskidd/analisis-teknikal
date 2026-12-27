#!/usr/bin/env python3
"""Perbarui data/home.json: jumlah aset, hitungan verdict, dan tanggal data.

Juga menjalankan scripts/pages/update_pages.py agar data Screener, Makro, Backtester,
Kesimpulan Multi-Timeframe, Watchlist, dan carousel Sorotan Aset Bullish ikut terbarui."""
import json, subprocess, datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
SITE = ROOT / "site" if (ROOT / "site").is_dir() else ROOT
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

def tgl(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"

def main():
    # Bab 4 (Screener, Makro, Backtester), Bab 5 (Kesimpulan Multi-Timeframe),
    # Bab 6 (Watchlist) dan carousel Sorotan Aset Bullish ikut diperbarui setiap hari.
    try:
        import subprocess as _sp, sys as _sys
        _sp.run([_sys.executable, str(SCRIPTS / "pages" / "update_pages.py")], cwd=ROOT, timeout=1500)
    except Exception as e:
        print("home: pembaruan halaman bab baru gagal", e)
    hp = SITE / "data" / "home.json"
    home = json.loads(hp.read_text())
    try:
        p = subprocess.run(["node", str(SCRIPTS / "consensus" / "counts.mjs")], cwd=ROOT, capture_output=True, text=True, timeout=300)
        cons = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
    except Exception as e:
        print("home: hitungan konsensus gagal", e)
        cons = None
    chart_assets = 0
    last = []
    for sec in home["sections"]:
        for it in sec[2]:
            url = it[1]
            if url.startswith("chart/"):
                m = url.split("/")[1].replace(".html", "")
                mk = json.loads((SITE / "data" / "markets" / f"{m}.json").read_text())
                n = len(mk["assets"])
                chart_assets += n
                import re
                it[0] = re.sub(r"\(\d+ ", f"({n} ", it[0])
                it[2] = re.sub(r"^\d+ ", f"{n} ", it[2])
                if cons and m in cons:
                    it[3] = cons[m]["counts"]
                if mk.get("lastBar"):
                    last.append(mk["lastBar"])
            elif url.startswith("dashboard/"):
                k = url.split("/")[1].replace(".html", "")
                try:
                    arr = json.loads((SITE / "data" / "dashboards" / f"{k}.json").read_text())
                    cc = {"bearish": 0, "bullish": 0, "netral": 0}
                    for x in arr:
                        cc[x["V"][k]["v"]] += 1
                    it[3] = cc
                    if arr and arr[0].get("dates"):
                        last.append(arr[0]["dates"][-1])
                except Exception as e:
                    print("home: dashboard", k, "gagal dibaca", e)
    home["chartAssets"] = chart_assets
    home["assetsPerDashboard"] = 26
    if last:
        lo, hi = min(last), max(last)
        rng = tgl(hi) if lo == hi else (f"{datetime.date.fromisoformat(lo).day}–{tgl(hi)}" if lo[:7] == hi[:7] else f"{tgl(lo)} – {tgl(hi)}")
        home["foot"] = f"Data harian Yahoo Finance, data terakhir {rng} · Diperbarui otomatis setiap hari 06.00 WIB · Daftar Pustaka · Analisis Teknikal"
    home["updated"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).date().isoformat()
    hp.write_text(json.dumps(home, ensure_ascii=False, separators=(",", ":")))
    print("home: diperbarui, aset chart", chart_assets, "konsensus", "ok" if cons else "tidak dihitung")

if __name__ == "__main__":
    main()
