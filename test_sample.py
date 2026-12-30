"""Runs the whole pipeline on INVENTED data, with no internet. Writes output/sample.html."""
import io, json, zipfile
from datetime import datetime, date, timedelta
from email.utils import format_datetime

import premarket as pm

NOW = datetime(2026, 12, 30, 8, 30, tzinfo=pm.IST)
SESSION = date(2026, 12, 29)          # also a monthly expiry day
NAMES = {"INFY": "Infosys Limited", "ONGC": "Oil & Natural Gas Corporation Limited",
         "BPCL": "Bharat Petroleum Corporation Limited", "HINDALCO": "Hindalco Industries Limited",
         "RELIANCE": "Reliance Industries Limited", "SBIN": "State Bank of India"}
NAMES.update({f"DUMMY{i}": f"Dummy{i} Limited" for i in range(50)})


class Resp:
    def __init__(self, body):
        self.content = body if isinstance(body, bytes) else body.encode()
        self.text = self.content.decode(errors="replace")

    def json(self):
        return json.loads(self.text)


def bhav():
    cols = ("FinInstrmTp TckrSymb XpryDt StrkPric OptnTp OpnPric ClsPric PrvsClsgPric UndrlygPric "
            "OpnIntrst ChngInOpnIntrst TtlTradgVol").split()
    rows = []
    def add(*v):
        rows.append(",".join(map(str, v)))
    for sym in list(NAMES) + ["NIFTY"]:
        f, o, spot = ("IDF", "IDO", 24000) if sym == "NIFTY" else ("STF", "STO", 1000)
        add(f, sym, SESSION, "", "", spot, spot, spot, spot, 10, -90, 5)               # expiring contract
        add(f, sym, "2027-01-25", "", "", spot, spot * 1.006, spot * 0.996, spot, 1000, 200, 50)
        for k in (spot * 0.98, spot, spot * 1.02):
            for t in ("CE", "PE"):
                add(o, sym, "2027-01-25", k, t, 0, spot * 0.02, 0, spot, 500 if k != spot else 100, 0, 10)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("b.csv", ",".join(cols) + "\n" + "\n".join(rows))
    return buf.getvalue()


class FakeNet:
    def get(self, url, **kw):
        if "fo_mktlots" in url:
            return Resp("UNDERLYING,SYMBOL,JAN-27\nNIFTY 50,NIFTY,65\n" +
                        "".join(f"{n},{s},500\n" for s, n in NAMES.items()) + "Gone Ltd,GONE, \n")
        if "secban" in url:
            return Resp("Securities in Ban For Trade Date 30-DEC-2026:\n1,DUMMY1\n")
        if "BhavCopy" in url:
            return Resp(bhav())
        if "finance.yahoo" in url:
            move = 1.03 if "BZ%3DF" in url else 0.985 if "%5EIXIC" in url else 1.004
            close = int(datetime(2026, 12, 29, 15, 0, tzinfo=pm.IST).timestamp())
            ts = [close - 86400, close, int(NOW.timestamp()) - 3600]
            return Resp(json.dumps({"chart": {"result": [{"meta": {"gmtoffset": 0}, "timestamp": ts,
                        "indicators": {"quote": [{"close": [100, 100, 100 * move]}]}}]}}))
        if "event-calendar" in url:
            return Resp(json.dumps([{"symbol": "INFY", "date": "14-Jan-2027", "purpose": "Financial Results"}]))
        if "corporateActions" in url:
            return Resp(json.dumps([{"symbol": "SBIN", "exDate": "08-Jan-2027", "subject": "Dividend"}]))
        if "announcements" in url:
            return Resp(json.dumps([{"symbol": "RELIANCE", "desc": "Order", "an_dt": "29-Dec-2026 19:10:00",
                                     "attchmntText": "Company bags large order", "attchmntFile": ""}]))
        if "fiidii" in url:
            return Resp(json.dumps([{"category": "FII/FPI", "date": "29-Dec-2026", "netValue": "-1234.5"}]))
        if "marketStatus" in url:
            return Resp(json.dumps({"giftnifty": {"LASTPRICE": "24240", "PERCHANGE": "0.4",
                        "EXPIRYDATE": "25-Jan-2027", "TIMESTMP": "30-Dec-2026 08:29"}}))
        if "news.google" in url:
            items = ""
            if "Reliance" in url:
                when = format_datetime(NOW - timedelta(hours=3))
                items = (f"<item><title>Reliance shares surge as brokerage upgrades &lt;b&gt;stock&lt;/b&gt;, raises target - X</title>"
                         f"<link>javascript:alert(1)</link><pubDate>{when}</pubDate></item>")
            return Resp(f"<rss><channel>{items}</channel></rss>")
        raise AssertionError("unexpected url " + url)


r = pm.build(FakeNet(), NOW)
by = {s["sym"]: s for s in r["stocks"]}
assert not [x for x in r["status"] if not x[1]], r["status"]
assert len(by) == 56 and "GONE" not in by
assert r["session"] == SESSION
assert r["nifty"]["call"] == "Positive" and abs(r["nifty"]["gap"] - (24240 / (24000 * 1.006) - 1) * 100) < 1e-9
p = by["INFY"]["pos"]
assert p["oi_chg"] is None and "buildup" not in p, "expiry-day rollover must not count as buildup"
assert abs(p["straddle"] - 4.0) < 1e-9 and p["expiry"] == "2027-01-25"
assert by["ONGC"]["call"] == "Up" and by["BPCL"]["call"] == "Down"
assert by["RELIANCE"]["call"] == "Up" and "BIG NEWS" in by["RELIANCE"]["flags"]
assert "RESULTS 14 Jan" in by["INFY"]["flags"] and "EX-DATE" in by["SBIN"]["flags"]
assert "F&O BAN" in by["DUMMY1"]["flags"]
page = pm.render(r, demo=True)
assert 'href="javascript' not in page and "<b>stock</b>" not in page
pm.OUT.mkdir(exist_ok=True)
(pm.OUT / "sample.html").write_text(page, encoding="utf-8")
print("all checks passed;", r["nifty"]["call"], round(r["nifty"]["gap"], 2))
