"""Nifty F&O live dashboard.  Start:  python app.py   then open http://127.0.0.1:8000"""
import subprocess, sys, threading, time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

import live as quotes
import market
import momentum
import screen
import smallcap

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Nifty F&O dashboard")

LIVE_SAVED = BASE / "live_latest.json"
AGE = {"live": 30 * 60, "mom": 15 * 60, "small": 12 * 60 * 60}   # refresh when older than this

lock = threading.Lock()


def state(data):
    return {"busy": False, "progress": "", "error": "", "data": data, "tried": (data or {}).get("ts", 0)}


live = state(market.load_json(LIVE_SAVED))
report = {"busy": False, "error": ""}
mom = state(momentum.reshape(momentum.saved()))
small = state(smallcap.saved())


def keep(s, path, data):
    """Show partial results and save them, so they are there even if the app is closed mid-refresh."""
    s["data"] = data
    market.save_json(path, data)


def run_refresh():
    try:
        keep(live, LIVE_SAVED, market.collect(lambda m: live.update(progress=m), live["data"],
                                              lambda d: keep(live, LIVE_SAVED, d)))
    except Exception as e:
        live["error"] = str(e)       # the previous data stays on screen
    finally:
        live["busy"] = False


def run_small():
    try:
        small["data"] = smallcap.collect(lambda m: small.update(progress=m))
    except Exception as e:
        small["error"] = str(e)
    finally:
        small["busy"] = False


def run_momentum():
    def show(d):
        keep(mom, momentum.SAVED, momentum.reshape(d))
    try:
        while True:
            used = momentum.lists()
            show(momentum.collect(lambda m: mom.update(progress=m), mom["data"], show))
            with lock:                    # lists edited while we were running? then go round again
                if momentum.lists() == used:
                    mom["busy"] = False
                    return
    except Exception as e:
        mom["error"] = str(e)
        mom["busy"] = False


def run_report():
    try:
        p = subprocess.run([sys.executable, "premarket.py"], cwd=BASE, capture_output=True, text=True, timeout=900)
        if p.returncode:
            report["error"] = (p.stderr or p.stdout)[-600:]
    except Exception as e:
        report["error"] = str(e)
    finally:
        report["busy"] = False


def start(state, target):
    with lock:
        if not state["busy"]:
            state.update(busy=True, error="", tried=time.time())
            threading.Thread(target=target, daemon=True).start()


def refresh_if_old(s, target, age):
    if time.time() - s["tried"] > age:
        start(s, target)


def keep_fresh():
    """Runs while the app is open, so tabs are up to date even before they are opened."""
    turn = 0
    while True:
        try:
            refresh_if_old(mom, run_momentum, AGE["mom"])
            refresh_if_old(live, run_refresh, AGE["live"])
            refresh_if_old(small, run_small, AGE["small"])
            if turn % 15 == 0:           # open tabs update themselves; no need to ask NSE every minute
                quotes.indices(), quotes.macro(), quotes.news()
            turn += 1
        except Exception as e:
            print("Background refresh:", e)
        time.sleep(60)


@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "page.html").read_text(encoding="utf-8")


@app.get("/api/data")
def data():
    out = BASE / "output" / "index.html"
    if live["data"]:
        refresh_if_old(live, run_refresh, AGE["live"])
    return {**live, "report": {**report, "has_script": (BASE / "premarket.py").exists(),
                               "built": out.stat().st_mtime if out.exists() else None}}


@app.post("/api/refresh")
def refresh():
    start(live, run_refresh)
    return {"ok": True}


@app.post("/api/report")
def build_report():
    if (BASE / "premarket.py").exists():
        start(report, run_report)
    return {"ok": True}


@app.get("/api/indices")
def indices():
    return quotes.indices()


@app.get("/api/macro")
def macro():
    return quotes.macro()


@app.get("/api/news")
def news():
    return quotes.news()


@app.get("/api/smallcap")
def smallcap_data():
    if small["data"]:
        refresh_if_old(small, run_small, AGE["small"])
    return small


@app.post("/api/smallcap/refresh")
def smallcap_refresh():
    start(small, run_small)
    return {"ok": True}


@app.get("/api/screen")
def screen_data():
    return screen.run(small["data"])


@app.get("/api/momentum")
def momentum_data():
    refresh_if_old(mom, run_momentum, AGE["mom"])
    return mom


@app.post("/api/momentum/refresh")
def momentum_refresh():
    start(mom, run_momentum)
    return {"ok": True}


@app.get("/api/stocks")
def all_stocks():
    return {s: market.aliases(s, n)[0] for s, n in momentum.stocks().items()}


@app.post("/api/momentum/list")
def momentum_list(bucket: str, symbol: str, action: str):
    try:
        with lock:
            momentum.change_list(bucket, symbol, action)
            mom["data"] = momentum.reshape(mom["data"])
    except (ValueError, OSError) as e:
        return {"ok": False, "error": str(e)}
    start(mom, run_momentum)
    return {"ok": True}


@app.get("/report")
def show_report():
    out = BASE / "output" / "index.html"
    if out.exists():
        return FileResponse(out)
    return HTMLResponse("<p style='font-family:sans-serif'>No pre-market report built yet.</p>")


if __name__ == "__main__":
    import uvicorn
    threading.Thread(target=keep_fresh, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
