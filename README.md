# Nifty F&O dashboard

## Start the live dashboard
Windows: double-click `run.bat`. Mac or Linux: `sh run.sh`. Then open http://127.0.0.1:8000

| Tab | Shows |
|---|---|
| Pre-market & macro | The original report. Rebuild it with its button, best before 9:00 |
| Indices | NSE broad, sector and theme indices, updated every 30 seconds |
| Live macro | Gold, crude, yields, currencies and world indices |
| Stock alerts | F&O stocks with big moves or alert headlines |
| News | NSE filings, F&O stock headlines and market headlines, with search |
| F&O performance | Best and worst F&O stocks over 1W, 1M, 3M, 1Y |
| Smallcap 500 | All Nifty Smallcap 500 stocks, today to 5 years, sortable. Takes a few minutes the first time |

Settings for stock alerts are at the top of `market.py`; news names are in `names.py`.
The sections below describe the pre-market report, which also still runs on its own.

---

# Nifty F&O pre-market dashboard

## Run it on your computer (start here)
1. Install Python 3.10 or newer from python.org (on Windows, tick "Add Python to PATH").
2. Unzip this folder, open a terminal inside it, and run `pip install requests`.
3. At about 8:30 IST run `python premarket.py`.
4. Open `output/index.html` in your browser. A run takes a few minutes because of the news.

Options: `--gift 24150` (type GIFT Nifty yourself), `--no-news` (quick run), `--scorecard`.

## Put it online (optional, GitHub Pages)
1. Create a GitHub repository and upload everything here, including the `.github` folder.
2. Settings > Pages > Source: **GitHub Actions**.
3. Actions tab > premarket > **Run workflow** to test.

Limits: on a free GitHub account Pages needs a public repository, so anyone with the link can see it.
NSE often blocks cloud servers, so the online run may fail where your home computer works.
Scheduled runs can start late. The workflow does not skip NSE holidays.

## Reading the dashboard
- **Nifty open**: GIFT Nifty compared with the last close of the same-month Nifty future. Within ±0.2% is "Flat".
- **Score**: News + Filing + Global + ADR + OI. +2 or more is Up, -2 or less is Down.
- **ATM straddle**: ATM call + put closing price as % of spot, for the nearest monthly expiry.
- **OI wall**: strikes with the most put and call open interest.
- **Flags**: ban, results, board meeting or ex-date before expiry, or a strong headline. Check these before selling.

## Tuning
Edit `SENSITIVITY` (which stocks react to crude, metals, Nasdaq and so on) and `WORDS`
(headline keywords) near the top of `premarket.py`.

## Testing without internet
`python test_sample.py` runs everything on invented data and writes `output/sample.html`.

## Uptrend & downtrend momentum tab
Add F&O stocks to either list with the box on the tab, or remove
one with its ✕. A stock stays in one list only. The lists are saved in `momentum.txt`; commit that file
to keep your changes in git. The analysis refreshes in the background
every 15 minutes while the app is open, and the last saved figures show meanwhile. Lot sizes come from
`fo_mktlots.csv`. Each run is also saved in `momentum_history/`. To run it without the page:
`python momentum.py`.

## Smallcap Top 50 tab
Rules: daily Supertrend (10,3) up, 1-year return above 10%, sales and net profit growth at least 12%,
promoter pledge below 10%. Ranked by 1-year return.

Put `fundamentals.csv` next to `app.py`. It needs these columns: `NSE Code`, `Sales growth`,
`Profit growth`, `Pledged percentage` (growth over the last year, not 3 or 5 years).
Update it after each results season. Do not commit it to a public repository.
Press **Refresh small caps** once after updating so the trend is calculated.
