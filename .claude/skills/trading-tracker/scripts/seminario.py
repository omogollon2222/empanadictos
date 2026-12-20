#!/usr/bin/env python3
"""Estrategias del Seminario Creando Riqueza sobre SPY (velas de 1 hora).

  python3 seminario.py descargar        # velas 1h de SPY (Yahoo, 730 dias) -> datos/SPY_1h*.csv
Herramienta educativa. No crea ordenes en ningun broker.
"""
import csv, json, os, sys, urllib.request
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(BASE, "datos")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch(ticker, interval, rango, prepost):
    last = None
    for host in ("query1", "query2"):
        try:
            d = _get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{ticker}?range={rango}"
                     f"&interval={interval}&includePrePost={'true' if prepost else 'false'}")
            break
        except Exception as e:  # noqa: BLE001
            last = e
    else:
        raise last
    res = d["chart"]["result"][0]
    off = res["meta"].get("gmtoffset", -18000)
    q = res["indicators"]["quote"][0]
    out = []
    for i, ts in enumerate(res.get("timestamp", [])):
        vals = [q[k][i] for k in ("open", "high", "low", "close")]
        if None in vals:
            continue
        local = datetime.fromtimestamp(ts, timezone.utc) + timedelta(seconds=off)
        out.append([local.strftime("%Y-%m-%d %H:%M"), *vals, q["volume"][i] or 0])
    return out


def cmd_descargar():
    os.makedirs(DATOS, exist_ok=True)
    for name, prepost in (("SPY_1h.csv", False), ("SPY_1h_ext.csv", True)):
        rows = fetch("SPY", "1h", "730d", prepost)
        with open(os.path.join(DATOS, name), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["DatetimeNY", "Open", "High", "Low", "Close", "Volume"])
            w.writerows(rows)
        print(name, len(rows), rows[0][0] if rows else "-", "->", rows[-1][0] if rows else "-")
    rows = fetch("SPY", "1d", "5y", False)
    with open(os.path.join(DATOS, "SPY_1d.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Open", "High", "Low", "Close", "Volume"])
        w.writerows([[r[0][:10], *r[1:]] for r in rows])
    print("SPY_1d.csv", len(rows))


if __name__ == "__main__":
    {"descargar": cmd_descargar}[sys.argv[1]]()
