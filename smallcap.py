"""Nifty Smallcap 500: stock list from NSE, returns from Yahoo Finance."""
import csv, io, json, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import requests

import market

BASE = Path(__file__).resolve().parent
OWN = BASE / "smallcap500.csv"            # your own download, or the last one fetched
SAVED = BASE / "smallcap_perf.json"       # last results, so the tab opens at once
# NSE's usual addresses for index lists. Not confirmed for this index, hence the manual option.
URLS = ["https://nsearchives.nseindia.com/content/indices/ind_niftysmallcap500_list.csv",
        "https://niftyindices.com/IndexConstituent/ind_niftysmallcap500_list.csv",
        "https://nsearchives.nseindia.com/content/indices/ind_niftysmallcap500list.csv"]
HELP = ("Could not download the Smallcap 500 list. Download the constituent CSV for Nifty Smallcap 500 "
        "from niftyindices.com, save it as smallcap500.csv next to app.py, then press Refresh.")


def parse_list(text):
    out = {}
    for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if isinstance(v, str)}
        sym = r.get("symbol", "").upper()
        if sym and not sym.startswith("DUMMY"):
            out[sym] = (r.get("company name") or sym, r.get("industry") or "Other")
    return out


def stock_list():
    for url in URLS:
        try:
            r = requests.get(url, headers=market.UA, timeout=15)
            r.raise_for_status()
            syms = parse_list(r.text)
            if len(syms) >= 400:
                OWN.write_text(r.text, encoding="utf-8")
                return syms, ""
        except Exception:
            pass
    if OWN.exists():
        syms = parse_list(OWN.read_text(encoding="utf-8-sig", errors="replace"))
        if syms:
            age = int((time.time() - OWN.stat().st_mtime) // 86400)
            return syms, f"Using smallcap500.csv saved {age} days ago; NSE download not available." if age > 30 else ""
    raise RuntimeError(HELP)


def fetch(symbol):
    now = int(time.time())
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/{}.NS"
           f"?period1={now - int(5.2 * 366 * 86400)}&period2={now}&interval=1d")
    return market.fetch_price(symbol, url)


def collect(progress=lambda msg: None):
    syms, warning = stock_list()
    prices = {}
    with ThreadPoolExecutor(6) as pool:
        for i, (s, p) in enumerate(zip(syms, pool.map(fetch, syms)), 1):
            if p:
                prices[s] = p
            progress(f"{i}/{len(syms)}")
    if not prices:
        raise RuntimeError("No prices received from Yahoo Finance. Check your internet connection.")
    res = {"updated": datetime.now(market.IST).strftime("%d %b %Y %H:%M IST"), "warning": warning,
           "total": len(syms), "latest": max(p["date"] for p in prices.values()),
           "no_price": sorted(set(syms) - set(prices)),
           "stocks": [{"symbol": s, "name": syms[s][0], "industry": syms[s][1], **p} for s, p in prices.items()]}
    SAVED.write_text(json.dumps(res), encoding="utf-8")
    return res


def saved():
    try:
        return json.loads(SAVED.read_text(encoding="utf-8"))
    except Exception:
        return None
