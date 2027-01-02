"""Nifty F&O live dashboard.  Start:  python app.py   then open http://127.0.0.1:8000"""
import subprocess, sys, threading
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

lock = threading.Lock()
live = {"busy": False, "progress": "", "error": "", "data": None}
report = {"busy": False, "error": ""}
mom = {"busy": False, "progress": "", "error": "", "data": momentum.saved()}
small = {"busy": False, "progress": "", "error": "", "data": smallcap.saved()}


def run_refresh():
    try:
        live["data"] = market.collect(lambda m: live.update(progress=m))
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
    try:
        mom["data"] = momentum.collect(lambda m: mom.update(progress=m))
    except Exception as e:
        mom["error"] = str(e)
    finally:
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
            state.update(busy=True, error="")
            threading.Thread(target=target, daemon=True).start()


@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "page.html").read_text(encoding="utf-8")


@app.get("/api/data")
def data():
    out = BASE / "output" / "index.html"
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
    return {**mom, "today": momentum.today()}


@app.post("/api/momentum/refresh")
def momentum_refresh():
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
    uvicorn.run(app, host="127.0.0.1", port=8000)
