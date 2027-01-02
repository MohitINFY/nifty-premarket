"""Live index and macro quotes for the dashboard. Reuses the fetch code in premarket.py."""
import threading, time
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import market
import premarket as pm

GROUPS = [("BROAD MARKET", "Broad market"), ("SECTORAL", "Sectors"), ("THEMATIC", "Themes")]
_cache, _locks = {}, {"indices": threading.Lock(), "macro": threading.Lock(),
                "filings": threading.Lock(), "headlines": threading.Lock()}


def _cached(key, seconds, fn):
    """Reuse a recent answer; on failure keep the older data and report the error."""
    with _locks[key]:
        old = _cache.get(key)
        if old and time.time() - old[0] < seconds:
            return old[1]
        try:
            res = {"data": fn(), "error": "", "updated": datetime.now(pm.IST).strftime("%d %b %H:%M:%S IST")}
        except Exception as e:
            res = {**(old[1] if old else {"data": None, "updated": ""}), "error": str(e)[:200]}
        _cache[key] = (time.time(), res)
        return res


def _change(last, old):
    old = pm.num(old, None)
    return round(pm.pct(last, old), 2) if old else None


def parse_indices(payload):
    """NSE /api/allIndices -> rows grouped into broad market, sectors and themes."""
    groups = {label: [] for _, label in GROUPS}
    for r in payload["data"]:
        key, name, last = str(r.get("key", "")).upper(), r.get("index"), pm.num(r.get("last"), None)
        if not name or last is None:
            continue
        label = next((lab for word, lab in GROUPS if word in key), None)
        if name.upper() in ("NIFTY 50", "NIFTY BANK", "INDIA VIX"):
            label = "Broad market"
        if not label:
            continue                      # strategy and bond indices are left out
        month = r.get("perChange30d")
        year = r.get("perChange365d")
        groups[label].append({
            "name": name, "last": last, "day": pm.num(r.get("percentChange"), None),
            "1W": _change(last, r.get("oneWeekAgoVal")),
            "1M": pm.num(month, None) if month not in (None, "", "-") else _change(last, r.get("oneMonthAgoVal")),
            "1Y": pm.num(year, None) if year not in (None, "", "-") else _change(last, r.get("oneYearAgoVal")),
            "high": pm.num(r.get("yearHigh"), None), "low": pm.num(r.get("yearLow"), None),
            "adv": r.get("advances"), "dec": r.get("declines")})
    order = ["NIFTY 50", "NIFTY BANK", "INDIA VIX"]
    groups["Broad market"].sort(key=lambda x: order.index(x["name"].upper()) if x["name"].upper() in order else 9)
    if not any(groups.values()):
        raise RuntimeError("NSE returned no index data")
    return groups


def indices():
    return _cached("indices", 15, lambda: parse_indices(pm.Net().get(f"{pm.NSE}/api/allIndices").json()))


def _macro():
    net = pm.Net()

    def one(item):
        key, label, ticker, group, mode = item
        try:
            bars = pm.yahoo(net, ticker, "1d", "1mo")
            last, prev = bars[-1][1], bars[-2][1]
            chg = (last - prev) * 100 if mode == "yield" else pm.pct(last, prev)
            week = bars[-6][1] if len(bars) >= 6 else None
            wk = None if week is None else (last - week) * 100 if mode == "yield" else pm.pct(last, week)
            return {"key": key, "label": label, "group": group, "last": last, "chg": chg, "week": wk,
                    "unit": "bp" if mode == "yield" else "%", "asof": str(bars[-1][2])}
        except Exception:
            return {"label": label, "group": group, "last": None}

    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(one, pm.GLOBAL))
    if all(r["last"] is None for r in rows):
        raise RuntimeError("No quotes received from Yahoo Finance")
    return rows


# A daily move of at least this % raises the banner.
SHOCK = {"copper": 3.0, "alum": 3.0, "steel": 3.0, "brent": 3.0, "gold": 2.0, "silver": 3.0, "natgas": 5.0}


def shocks(rows):
    """Large commodity moves, with the stocks linked to each in premarket.SENSITIVITY."""
    out = []
    for r in rows or []:
        limit = SHOCK.get(r.get("key"))
        if not limit or r.get("last") is None or abs(r["chg"]) < limit:
            continue
        sign = 1 if r["chg"] > 0 else -1
        linked = {s: w[r["key"]] * sign for s, w in pm.SENSITIVITY.items() if r["key"] in w}
        out.append({"label": r["label"], "chg": r["chg"], "asof": r.get("asof", ""),
                    "gain": sorted(s for s, v in linked.items() if v > 0),
                    "hurt": sorted(s for s, v in linked.items() if v < 0)})
    return out


def macro():
    res = _cached("macro", 45, _macro)
    return {**res, "shocks": shocks(res["data"])}


def _filings():
    now = datetime.now(pm.IST)
    stocks = market.universe()[0]
    rows = [a for a in pm.filings(pm.Net(), now - timedelta(days=2), now) if a["sym"] in stocks]
    rows.sort(key=lambda a: a["when"], reverse=True)
    return [{"symbol": a["sym"], "title": a["title"], "link": a["link"], "time": a["when"].strftime("%d %b %H:%M"),
             "flag": bool(market.RED.search(a["title"])) or pm.text_score([{"title": a["title"]}]) <= -2}
            for a in rows]


def parse_headlines(xml_text):
    out = []
    for it in ET.fromstring(xml_text).iter("item"):
        title, link = it.findtext("title") or "", it.findtext("link") or ""
        try:
            when = parsedate_to_datetime(it.findtext("pubDate")).astimezone(pm.IST)
        except (TypeError, ValueError):
            continue
        if link.startswith(("http://", "https://")):
            out.append({"title": title, "link": link, "time": when.strftime("%d %b %H:%M"), "ts": when.timestamp(),
                        "flag": bool(market.RED.search(title))})
    return sorted(out, key=lambda n: -n["ts"])[:40]


def _headlines():
    q = quote('(Nifty OR Sensex OR RBI OR "crude oil" OR "US Fed") when:1d')
    return parse_headlines(pm.Net().get(market.NEWS_URL.format(q)).content)


def news():
    return {"filings": _cached("filings", 120, _filings), "market": _cached("headlines", 120, _headlines)}
