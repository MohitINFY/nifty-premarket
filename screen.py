"""Smallcap Top 50: price rules from smallcap.py's data, company figures from your fundamentals.csv."""
import csv, io, re, time
from pathlib import Path

FILE = Path(__file__).resolve().parent / "fundamentals.csv"
TOP = 50
MIN_GROWTH = 12.0    # sales and net profit growth over 1 year, each at least this %
MIN_RETURN = 10.0    # 1-year price return above this %
MAX_PLEDGE = 10.0    # promoter pledge below this %

# Accepted column headings, compared in lower case without "%" and punctuation.
COLUMNS = {
    "symbol": r"(nse code|nse symbol|symbol)",
    "sales": r"(net )?(sales|revenue) (growth|var)( ttm| 12m| 1year| 1 year)?",
    "profit": r"(net )?profit (growth|var)( ttm| 12m| 1year| 1 year)?",
    "pledge": r"(promoter )?(pledged|pledge|pledging)( percentage)?",
}


def number(text):
    try:
        return float(str(text).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def parse(text):
    rows = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    head = next(rows, [])
    clean = [" ".join(re.sub(r"[^a-z0-9 ]", " ", h.lower()).split()) for h in head]
    where = {k: next((i for i, h in enumerate(clean) if re.fullmatch(p, h)), None) for k, p in COLUMNS.items()}
    missing = [k for k, i in where.items() if i is None]
    if missing:
        raise ValueError(f"fundamentals.csv has no column for: {', '.join(missing)}. Its headings are: {', '.join(head)}")
    out = {}
    for row in rows:
        row += [""] * (len(head) - len(row))
        sym = row[where["symbol"]].strip().upper()
        if sym:
            out[sym] = {k: number(row[where[k]]) for k in ("sales", "profit", "pledge")}
    return out


def run(prices):
    """prices is the saved Smallcap 500 data, or None."""
    res = {"rows": [], "steps": [], "error": "", "note": "", "top": TOP}
    if not prices:
        res["error"] = "No price data yet. Open the Smallcap 500 tab and let it load."
        return res
    stocks = prices["stocks"]
    if not any("uptrend" in s for s in stocks):
        res["error"] = "Saved prices are from the older version. Press Refresh small caps on the Smallcap 500 tab."
        return res
    res["note"] = f"Prices updated {prices['updated']}."

    def step(label, rows):
        res["steps"].append([label, len(rows)])
        return rows

    step("Stocks with prices", stocks)
    stocks = step("Supertrend (10,3) uptrend", [s for s in stocks if s.get("uptrend")])
    stocks = step(f"1-year return above {MIN_RETURN:g}%", [s for s in stocks if (s.get("1Y") or 0) > MIN_RETURN])
    if not FILE.exists():
        res["error"] = ("fundamentals.csv not found, so sales, profit and pledge rules are NOT applied. "
                        "No Top 50 is shown until you add it next to app.py.")
        return res
    try:
        facts = parse(FILE.read_text(encoding="utf-8-sig", errors="replace"))
    except ValueError as e:
        res["error"] = str(e)
        return res
    res["note"] += f" fundamentals.csv is {int((time.time() - FILE.stat().st_mtime) // 86400)} days old."

    known = [dict(s, **facts[s["symbol"]]) for s in stocks
             if s["symbol"] in facts and None not in facts[s["symbol"]].values()]
    step("Have all three figures in fundamentals.csv", known)
    grown = step(f"Sales and profit growth at least {MIN_GROWTH:g}%",
                 [s for s in known if s["sales"] >= MIN_GROWTH and s["profit"] >= MIN_GROWTH])
    passed = step(f"Promoter pledge below {MAX_PLEDGE:g}%", [s for s in grown if s["pledge"] < MAX_PLEDGE])
    res["rows"] = sorted(passed, key=lambda s: -s["1Y"])[:TOP]
    return res
