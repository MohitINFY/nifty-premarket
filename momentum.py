"""Uptrend and downtrend momentum buckets: returns, trend check and news. Lists are in momentum.txt."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import market
import premarket as pm

BASE = Path(__file__).resolve().parent
LISTS = BASE / "momentum.txt"
SAVED = BASE / "momentum_latest.json"
HISTORY = BASE / "momentum_history"          # one file per trading day, so past runs can be reviewed
NIFTY = "https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?range=2y&interval=1d"
NEWS_DAYS = 4                                # long enough to cover a weekend
PERIODS = ["day", "1W", "1M", "3M", "6M", "1Y"]


def lists():
    out = {"UP": [], "DOWN": []}
    for line in LISTS.read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key.strip().upper() in out:
            out[key.strip().upper()] += [s.strip().upper() for s in value.split(",") if s.strip()]
    return {k: list(dict.fromkeys(v)) for k, v in out.items()}


def average(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def tone(items):
    """Rough reading from the report's headline keywords, not a judgement on the company."""
    score = pm.text_score(items) if items else 0
    return "positive" if score >= 0.5 else "negative" if score <= -0.5 else "neutral"


def analyse(name, rows):
    expected = name == "UP"
    ranked = sorted((r for r in rows if r.get("day") is not None), key=lambda r: r["day"], reverse=True)
    return {"count": len(rows),
            "average": {p: average(r.get(p) for r in rows) for p in PERIODS},
            "have": {p: sum(r.get(p) is not None for r in rows) for p in PERIODS},
            "rose": sum(r["day"] > 0 for r in ranked), "fell": sum(r["day"] < 0 for r in ranked),
            "best": [[r["symbol"], r["day"]] for r in ranked[:3]],
            "worst": [[r["symbol"], r["day"]] for r in ranked[::-1][:3]],
            "turned": [r["symbol"] for r in rows if r.get("uptrend") is not None and r["uptrend"] != expected],
            "bad_news": [r["symbol"] for r in rows if r["tone"] == "negative"],
            "good_news": [r["symbol"] for r in rows if r["tone"] == "positive"]}


def build(buckets, names, sizes, prices, news, nifty):
    res = {"run": datetime.now(market.IST).strftime("%d %b %Y %H:%M IST"), "ts": time.time(), "version": time.time_ns(),
           "price_date": max(p["date"] for p in prices.values() if p),
           "nifty": nifty, "news_problem": market.news_problem(), "buckets": {}}
    for name, members in buckets.items():
        rows = []
        for s in members:
            got = news.get(s)
            items = got["items"] if got else []
            lot, month = sizes.get(s, (None, None))
            price = prices.get(s) or {}
            rows.append({"symbol": s, "name": names[s], **price, "lot": lot, "lot_month": month,
                         "value": round(lot * price["price"]) if lot and price.get("price") else None,
                         "checked": got is not None, "news_asof": got and got["asof"], "tone": tone(items),
                         "news": sorted(items, key=lambda n: (not n["flag"], -n["ts"]))[:5]})
        res["buckets"][name] = {"rows": rows, **analyse(name, rows)}

    # Average daily return of each bucket over the last 10 sessions, beside Nifty 50.
    dates = sorted({d for p in prices.values() if p for d in p.get("daily", {})})[-10:]
    res["daily"] = [{"date": d,
                     "up": average(r.get("daily", {}).get(d) for r in res["buckets"]["UP"]["rows"]),
                     "down": average(r.get("daily", {}).get(d) for r in res["buckets"]["DOWN"]["rows"]),
                     "nifty": (nifty or {}).get("daily", {}).get(d)} for d in reversed(dates)]
    return res


def collect(progress=lambda msg: None, previous=None, publish=lambda data: None):
    """previous: the last result, kept until newer figures arrive. publish: receives partial results."""
    buckets = lists()
    symbols = buckets["UP"] + buckets["DOWN"]
    names = {s: market.aliases(s, s)[0] for s in symbols}
    old = {r["symbol"]: r for b in (previous or {}).get("buckets", {}).values() for r in b["rows"]}
    extra = ("symbol", "name", "lot", "lot_month", "value", "checked", "news_asof", "tone", "news")
    prices = {}
    with ThreadPoolExecutor(6) as pool:
        for i, (s, p) in enumerate(zip(symbols, pool.map(market.fetch_price, symbols)), 1):
            prices[s] = p
            progress(f"Prices {i}/{len(symbols)}")
    if not any(prices.values()):
        raise RuntimeError("No prices received from Yahoo Finance. Check your internet connection.")
    for s in symbols:                   # a price that failed this time keeps its last value
        if not prices[s] and old.get(s, {}).get("price") is not None:
            prices[s] = {k: v for k, v in old[s].items() if k not in extra}
    market.universe()                   # refreshes the saved lot-size file when possible
    sizes = market.lot_sizes()
    nifty = market.fetch_price("NIFTY", NIFTY) or (previous or {}).get("nifty")
    news = {s: {"items": r["news"], "asof": r.get("news_asof") or previous["run"]}
            for s, r in old.items() if r.get("checked")}
    publish(build(buckets, names, sizes, prices, news, nifty))

    with ThreadPoolExecutor(4) as pool:
        found = pool.map(lambda s: market.fetch_news(s, names[s], NEWS_DAYS), symbols)
        for i, (s, n) in enumerate(zip(symbols, found), 1):
            if n is not None:
                news[s] = {"items": n, "asof": market.news_time(s, NEWS_DAYS)
                           or datetime.now(market.IST).strftime("%d %b %H:%M")}
            progress(f"News {i}/{len(symbols)}")
            if i % 8 == 0:
                publish(build(buckets, names, sizes, prices, news, nifty))

    res = build(buckets, names, sizes, prices, news, nifty)
    market.save_json(SAVED, res)
    HISTORY.mkdir(exist_ok=True)
    market.save_json(HISTORY / f"{res['price_date']}.json", res)
    return res


def saved():
    return market.load_json(SAVED)


if __name__ == "__main__":
    done = collect()
    print(f"Saved analysis for {done['price_date']}")
