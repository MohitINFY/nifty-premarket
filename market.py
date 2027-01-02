"""Live data for the dashboard: F&O stock list, prices (Yahoo Finance), news (Google News RSS)."""
import calendar, csv, io, json, re, threading, time, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote

import requests

from names import NAMES

BASE = Path(__file__).resolve().parent
IST = timezone(timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
LOTS_URL = "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}.NS?range=2y&interval=1d"
NEWS_URL = "https://news.google.com/rss/search?q={}&hl=en-IN&gl=IN&ceid=IN:en"

BIG_MOVE = 4.0    # % move today that always gets its headlines shown
NEWS_DAYS = 2     # how far back headlines are read

# Headlines containing these are raised even if the price has not moved yet.
RED_FLAGS = [
    r"call(s|ed)? off", r"tariffs?", r"(anti[- ]dumping|safeguard|import|export) duty", r"cessation of .{0,60}(joint venture|jv|agreement|arrangement|deal|pact)", r"scrap(s|ped)?", r"terminat\w+", r"cancel(s|led|ed)?", r"ends? .{0,30}(jv|joint venture|pact|deal|agreement)",
    r"(jv|joint venture|deal|merger|acquisition).{0,30}(off|ends|fails|falls through|dropped)", r"pulls? out", r"withdraw(s|n)?",
    r"raids?", r"search(es)? operation", r"fraud", r"probe", r"sebi (order|bars|ban)", r"show[- ]cause", r"tax (demand|notice)",
    r"penalty", r"resign(s|ed|ation)", r"downgrad\w+", r"default", r"usfda", r"warning letter", r"block deal",
    r"stake sale", r"pledge", r"plunge\w*", r"slump\w*", r"crash\w*", r"tank\w*", r"surge\w*", r"order win", r"wins? .{0,20}order",
]
RED = re.compile(r"\b(" + "|".join(RED_FLAGS) + r")\b", re.I)

# Used only if the NSE list cannot be downloaded and there is no symbols.txt.
FALLBACK = {
    "RELIANCE": "Reliance Industries", "HDFCBANK": "HDFC Bank", "ICICIBANK": "ICICI Bank", "INFY": "Infosys",
    "TCS": "Tata Consultancy Services", "SBIN": "State Bank of India", "BHARTIARTL": "Bharti Airtel", "ITC": "ITC",
    "LT": "Larsen & Toubro", "AXISBANK": "Axis Bank", "KOTAKBANK": "Kotak Mahindra Bank", "HINDUNILVR": "Hindustan Unilever",
    "BAJFINANCE": "Bajaj Finance", "MARUTI": "Maruti Suzuki", "SUNPHARMA": "Sun Pharma", "TITAN": "Titan Company",
    "ASIANPAINT": "Asian Paints", "WIPRO": "Wipro", "HCLTECH": "HCL Technologies", "TATASTEEL": "Tata Steel",
    "JSWSTEEL": "JSW Steel", "HINDALCO": "Hindalco", "ONGC": "ONGC", "NTPC": "NTPC", "POWERGRID": "Power Grid",
    "ADANIENT": "Adani Enterprises", "ADANIPORTS": "Adani Ports", "ULTRACEMCO": "UltraTech Cement", "DIXON": "Dixon Technologies",
    "ETERNAL": "Eternal", "TRENT": "Trent", "BEL": "Bharat Electronics", "HAL": "Hindustan Aeronautics", "DLF": "DLF",
}


def parse_lots(text):
    """Stock rows of NSE's lot-size file (index rows come before the 'Individual Securities' line)."""
    out, stocks = {}, False
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2:
            continue
        name, sym = row[0].strip(), row[1].strip().upper()
        if "individual securities" in name.lower():
            stocks = True
        elif stocks and name and re.fullmatch(r"[A-Z0-9&\-]+", sym) and sym != "SYMBOL":
            out[sym] = name
    return out


def universe():
    """Returns ({symbol: company name}, warning or '')."""
    own = BASE / "symbols.txt"
    if own.exists():
        syms = {}
        for line in own.read_text(encoding="utf-8").splitlines():
            sym, _, name = line.partition(",")
            if sym.strip():
                syms[sym.strip().upper()] = name.strip() or sym.strip().upper()
        return syms, ""
    cache = BASE / "fo_mktlots.csv"
    try:
        r = requests.get(LOTS_URL, headers=UA, timeout=15)
        r.raise_for_status()
        syms = parse_lots(r.text)
        if len(syms) < 50:
            raise ValueError("unexpected file")
        cache.write_text(r.text, encoding="utf-8")
        return syms, ""
    except Exception as e:
        if cache.exists():
            return parse_lots(cache.read_text(encoding="utf-8")), "NSE stock list not reachable; using the last saved copy."
        return dict(FALLBACK), f"NSE stock list not reachable ({type(e).__name__}); only {len(FALLBACK)} large stocks are covered."


def save_json(path, data):
    """Write in one step, so a half-written file is never read."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def parse_sizes(text, today):
    """{symbol: (lot size, contract month)} for the first month that is not already over."""
    out, months = {}, []
    for row in csv.reader(io.StringIO(text)):
        cells = [c.strip() for c in row]
        if len(cells) < 3:
            continue
        if cells[1].upper() in ("SYMBOL",):
            months = []
            for i, c in enumerate(cells[2:], 2):
                try:
                    d = datetime.strptime(c.title(), "%b-%y")
                except ValueError:
                    continue
                if (d.year, d.month) >= (today.year, today.month):
                    months.append((d, i))
            continue
        for d, i in sorted(months):
            if i < len(cells) and cells[i].isdigit():
                out[cells[1].upper()] = (int(cells[i]), d.strftime("%b %Y"))
                break
    return out


def lot_sizes():
    """From the lot-size file that universe() keeps up to date."""
    try:
        return parse_sizes((BASE / "fo_mktlots.csv").read_text(encoding="utf-8-sig"), datetime.now(IST).date())
    except OSError:
        return {}


def months_back(day, n):
    y, m = divmod(day.year * 12 + day.month - 1 - n, 12)
    return day.replace(year=y, month=m + 1, day=min(day.day, calendar.monthrange(y, m + 1)[1]))


def supertrend(bars, period=10, factor=3.0):
    """bars = [(high, low, close), ...], oldest first. Returns (is_uptrend, line) or None."""
    if len(bars) < period * 5:          # too little history for a stable average range
        return None
    ranges, atr, upper, lower, up, prev = [], None, None, None, True, None
    for high, low, close in bars:
        tr = high - low if prev is None else max(high - low, abs(high - prev), abs(low - prev))
        if atr is None:
            ranges.append(tr)
            if len(ranges) == period:
                atr = sum(ranges) / period
        else:
            atr = (atr * (period - 1) + tr) / period
        if atr is not None:
            mid = (high + low) / 2
            new_up, new_low = mid + factor * atr, mid - factor * atr
            if upper is None:
                upper, lower = new_up, new_low
                up = close >= mid
            else:
                # bands only tighten, unless the previous close broke through them
                upper = new_up if new_up < upper or prev > upper else upper
                lower = new_low if new_low > lower or prev < lower else lower
                up = close >= lower if up else close > upper
        prev = close
    return up, round(lower if up else upper, 2)


def summarise(chart):
    """One Yahoo chart result -> price, today's change and period returns."""
    meta = chart["meta"]
    stamps = chart["timestamp"]
    close = chart["indicators"]["quote"][0]["close"]
    adj = (chart["indicators"].get("adjclose") or [{}])[0].get("adjclose") or close
    bars = [(datetime.fromtimestamp(t, IST).date(), c, a) for t, c, a in zip(stamps, close, adj) if c and a]
    price = meta.get("regularMarketPrice") or bars[-1][1]
    day = datetime.fromtimestamp(meta.get("regularMarketTime") or stamps[-1], IST).date()
    before = [b for b in bars if b[0] < day]
    res = {"price": round(price, 2), "date": day.isoformat(),
           "day": round((price / before[-1][1] - 1) * 100, 2) if before else None}
    targets = {"1W": day - timedelta(days=7), "1M": months_back(day, 1),
               "3M": months_back(day, 3), "1Y": months_back(day, 12),
               "6M": months_back(day, 6), "YTD": day.replace(month=1, day=1) - timedelta(days=1),
               "3Y": months_back(day, 36), "5Y": months_back(day, 60)}
    for key, target in targets.items():
        base = [b for b in bars if b[0] <= target]   # last close on or before that date
        res[key] = round((price / base[-1][2] - 1) * 100, 2) if base else None
    series = [(b[0], b[2]) for b in bars]
    if series and series[-1][0] == day:
        series[-1] = (day, price)
    res["daily"] = {series[i][0].isoformat(): round((series[i][1] / series[i - 1][1] - 1) * 100, 2)
                    for i in range(max(1, len(series) - 10), len(series))}      # last 10 sessions
    quote_ = chart["indicators"]["quote"][0]
    daily = [b for b in zip(quote_.get("high") or [], quote_.get("low") or [], close) if all(b)]
    trend = supertrend(daily)
    res["uptrend"], res["st"] = trend if trend else (None, None)
    return res


def fetch_price(symbol, url=YAHOO_URL):
    for attempt in range(3):
        try:
            r = requests.get(url.format(quote(symbol)), headers=UA, timeout=15)
            if r.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return summarise(r.json()["chart"]["result"][0])
        except Exception:
            time.sleep(1)
    return None


def short_name(name):
    return re.sub(r"\b(limited|ltd)\b\.?", "", name, flags=re.I).strip(" .")


def aliases(symbol, name):
    return NAMES.get(symbol) or [short_name(name)]


# Other organisations whose names contain a listed stock's name.
NOT_LISTED = ["Reserve Bank of India", "Central Bank of India", "South Indian Bank", "L&T Technology"]


def other_names(words):
    """Longer names that contain one of these, e.g. "L&T Finance" when looking for "L&T"."""
    everyone = [a for v in NAMES.values() for a in v] + NOT_LISTED
    return [o for o in everyone if o not in words
            and any(re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", o, re.I) for w in words)]


def mentions(headline, symbol, name):
    """True if a headline is about this stock (and not a longer name such as "L&T Finance")."""
    words = aliases(symbol, name) + [symbol]
    others = sorted(other_names(words), key=len, reverse=True)
    if others:
        headline = re.sub("|".join(map(re.escape, others)), " ", headline, flags=re.I)
    pattern = r"(?<![\w&])(" + "|".join(map(re.escape, words)) + r")(?![\w&])"
    return bool(re.search(pattern, headline.replace("\u2019", "'"), re.I))


def parse_news(xml_text, symbol, name, now=None, days=NEWS_DAYS):
    now = now or datetime.now(timezone.utc)
    items = []
    for it in ET.fromstring(xml_text).iter("item"):
        title, link = it.findtext("title", ""), it.findtext("link", "")
        try:
            when = parsedate_to_datetime(it.findtext("pubDate", ""))
        except (TypeError, ValueError):
            continue
        if now - when > timedelta(days=days) or not link.startswith(("http://", "https://")):
            continue
        if not mentions(title.rsplit(" - ", 1)[0], symbol, name):
            continue
        items.append({"title": title, "link": link, "time": when.astimezone(IST).strftime("%d %b %H:%M"),
                      "ts": when.timestamp(), "flag": bool(RED.search(title))})
    return sorted(items, key=lambda x: -x["ts"])


NEWS_GAP = 0.7          # seconds between news requests, so Google is not flooded
NEWS_KEEP = 30 * 60     # reuse an answer for this long
NEWS_PAUSE = 10 * 60    # stop asking for this long after Google refuses
_news = {"cache": {}, "next": 0.0, "blocked": 0.0, "problem": ""}
_news_lock = threading.Lock()


def news_problem():
    return _news["problem"]


def news_time(symbol, days=NEWS_DAYS):
    """When this stock's headlines were last received, or None."""
    old = _news["cache"].get((symbol, days))
    return datetime.fromtimestamp(old[0], IST).strftime("%d %b %H:%M") if old else None


def fetch_news(symbol, name, days=NEWS_DAYS):
    """List of headlines, or None if the news could not be checked."""
    key = (symbol, days)
    old = _news["cache"].get(key)
    if old and time.time() - old[0] < NEWS_KEEP:
        return old[1]
    fallback = old[1] if old else None
    with _news_lock:                      # take a turn, spaced NEWS_GAP apart
        wait = _news["next"] - time.time()
        if wait > 0:
            time.sleep(wait)
        _news["next"] = time.time() + NEWS_GAP
    if time.time() < _news["blocked"]:
        return fallback
    names = " OR ".join(f'"{a}"' for a in aliases(symbol, name))
    q = quote(f"({names}) (share OR shares OR stock) when:{days}d")
    try:
        r = requests.get(NEWS_URL.format(q), headers=UA, timeout=15)
        if r.status_code in (429, 503):
            _news["blocked"] = time.time() + NEWS_PAUSE
            _news["problem"] = (f"Google News is limiting requests (HTTP {r.status_code}). "
                                "Wait 10 minutes or more before refreshing again.")
            return fallback
        r.raise_for_status()
        items = parse_news(r.content, symbol, name, days=days)
    except Exception as e:
        _news["problem"] = f"Last news error: {type(e).__name__} {str(e)[:120]}"
        return fallback
    _news["cache"][key] = (time.time(), items)
    _news["problem"] = ""
    return items


def collect(progress=lambda msg: None, previous=None, publish=lambda data: None):
    """previous: the last result, shown until newer figures arrive. publish: receives partial results."""
    syms, warning = universe()
    prices = {}
    with ThreadPoolExecutor(8) as pool:
        for i, (s, p) in enumerate(zip(syms, pool.map(fetch_price, syms)), 1):
            if p:
                prices[s] = p
            progress(f"Prices {i}/{len(syms)}")
    if not prices:
        raise RuntimeError("No prices received from Yahoo Finance. Check your internet connection and try again.")

    news = {}                                   # start from the headlines we already have
    if previous:
        missed = set(previous.get("no_news", []))
        news = {s["symbol"]: [] for s in previous["stocks"] if s["symbol"] not in missed}
        for n in previous.get("headlines", []):
            news.setdefault(n["symbol"], []).append({k: v for k, v in n.items() if k != "symbol"})
        for s in previous["stocks"]:            # a price that failed this time keeps its last value
            if s["symbol"] in syms and s["symbol"] not in prices:
                prices[s["symbol"]] = {k: v for k, v in s.items() if k not in ("symbol", "name")}
    publish(build(syms, warning, prices, news))

    with ThreadPoolExecutor(4) as pool:
        for i, (s, n) in enumerate(zip(syms, pool.map(lambda s: fetch_news(s, syms[s]), syms)), 1):
            if n is not None:                   # otherwise keep the older headlines
                news[s] = n
            progress(f"News {i}/{len(syms)}")
            if i % 25 == 0:
                publish(build(syms, warning, prices, news))
    return build(syms, warning, prices, news)


def build(syms, warning, prices, news):
    watch = []
    for s, name in syms.items():
        move = (prices.get(s) or {}).get("day")
        items = news.get(s) or []
        flagged = [n for n in items if n["flag"]]
        big = move is not None and abs(move) >= BIG_MOVE
        if big or flagged:
            watch.append({"symbol": s, "name": name, "day": move, "price": (prices.get(s) or {}).get("price"),
                          "big": big, "checked": news.get(s) is not None,
                          "news": (flagged + [n for n in items if not n["flag"]])[:4]})
    # Big movers first (largest move first), then news-only alerts (newest first).
    watch.sort(key=lambda w: (not w["big"], -abs(w["day"] or 0) if w["big"] else -max(n["ts"] for n in w["news"])))

    return {
        "updated": datetime.now(IST).strftime("%d %b %Y %H:%M:%S IST"), "ts": time.time(),
        "price_date": max(p["date"] for p in prices.values()),
        "warning": warning, "total": len(syms), "big_move": BIG_MOVE,
        "no_price": sorted(set(syms) - set(prices)),
        "no_news": sorted(s for s in syms if news.get(s) is None),
        "watch": watch,
        "news_problem": news_problem(),
        "headlines": sorted((dict(n, symbol=s) for s in syms for n in (news.get(s) or [])),
                            key=lambda n: -n["ts"])[:800],
        "stocks": [{"symbol": s, "name": syms[s], **p} for s, p in prices.items()],
    }
