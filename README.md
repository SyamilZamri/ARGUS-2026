# ARGUS Core V3 Complete

This build includes the V3 News/Sentiment + Catalyst Intelligence dashboard.

Run:

```text
START_ARGUS_APP.bat
```

Open V3 dashboard:

```text
http://127.0.0.1:8000/v3
```

Legacy scanner remains available at:

```text
http://127.0.0.1:8000/
```

See `docs/ARGUS_V3_COMPLETE_NEWS_CATALYST.md`.

---

# ARGUS Core V1.3.2 — US Stock Growth Scanner

ARGUS Core V1.3.2 is a production-style foundation for a US stock AI trading assistant. It focuses on **growth + momentum screening**, not auto-trading.

## What V1 does

- Scans US growth/watchlist stocks
- Separates data adapter, scoring engine, risk engine, storage, API and CLI
- Produces ranked opportunities: `BUY_WATCH`, `WATCH`, `WAIT`, or `AVOID`
- Saves scan history into SQLite
- Exports scan results into CSV/JSON
- Runs in demo mode even without live data access
- Includes live TradingView/tvscreener adapter for US stock scans
- Keeps demo adapter as fallback when live data is unavailable

## Important trading disclaimer

This project is for research, education, and personal analysis. It does not provide financial advice and does not execute trades. Always paper-trade first and manage risk.

## Quick start

```bash
cd ARGUS_Core_V1
python -m venv .venv
.venv\Scripts\activate     # Windows
# source .venv/bin/activate # Mac/Linux
pip install -r requirements.txt
python -m argus_core.cli scan --market us --source demo --limit 20

# Live TradingView/tvscreener scan
python -m argus_core.cli scan --market us --source tvscreener --limit 50 --export
```

## Start API

```bash
uvicorn argus_core.api.main:app --reload --port 8000
```

Open:

- http://127.0.0.1:8000/health
- http://127.0.0.1:8000/scan?source=demo&limit=25
- http://127.0.0.1:8000/scan?source=tvscreener&limit=50
- http://127.0.0.1:8000/docs

## Recommended workflow

1. Run demo scan
2. Review scores and reasons
3. Adjust watchlist in `configs/watchlists.yml`
4. Paper trade only the best setups
5. Run live scan using `--source tvscreener`
6. Use `docs/LIVE_TVSCREENER_GUIDE.md` for live adapter details

## Project structure

```text
ARGUS_Core_V1/
├── argus_core/
│   ├── adapters/      # market data providers
│   ├── engine/        # scoring, risk, decisions
│   ├── storage/       # SQLite persistence
│   ├── api/           # FastAPI endpoints
│   └── cli.py         # command line interface
├── configs/           # strategy/risk/watchlist config
├── data/              # exports + local db
├── scripts/           # helper scripts
├── tests/             # lightweight tests
└── docs/              # guides and roadmap
```


## ARGUS App Mode — Double Click Launcher

For Windows, you can run ARGUS without typing commands:

```text
START_ARGUS_APP.bat
```

It starts the FastAPI backend and opens the local browser dashboard automatically.

For a lighter launch, try:

```text
START_ARGUS_APP_SILENT.vbs
```

If anything fails, use the `.bat` launcher so the error stays visible.


## V1.2 Upgrade

This build adds watchlist universes, component scoring, setup classification, risk planning, and a signal journal in the dashboard. Start with `START_ARGUS_APP.bat`.


## ARGUS Core V1.3 — Journal Performance Tracker

New in V1.3:
- Performance tab in the app dashboard.
- Update/close journaled signals from the browser.
- Auto P/L calculation from entry price vs current/exit price.
- Win rate, average P/L, average win/loss, and setup breakdown.
- CLI commands: `journal`, `journal-update`, and `performance`.

Start as usual:

```bash
START_ARGUS_APP.bat
```

The dashboard opens at:

```text
http://127.0.0.1:8000/
```

Recommended workflow:
1. Run TradingView Live scan.
2. Journal only strong BUY_WATCH/WATCH candidates.
3. After a few days, update the journal with current or exit price.
4. Use the Performance tab to see which setup types are working.

This is still a screening and journaling assistant. It is not financial advice and does not place trades.

## V1.4 + V1.5 Update

This build includes:

- V1.4 Market Regime Analyzer
- V1.4 Regime Gate for safer decision downgrades
- V1.4 User Watchlist Manager
- V1.5 Journal-based Backtest Lite
- Journal delete / clear test data controls

Start app mode:

```text
START_ARGUS_APP.bat
```

Useful endpoints:

```text
GET /market/regime?source=demo
GET /backtest/lite
GET /watchlists?meta=true
```


## V1.6 — Historical Outcome Tracker

Adds the Outcome Tracker tab and `python -m argus_core.cli outcome-refresh`. This updates open journal entries with latest price, P/L %, and horizon outcome labels.


## ARGUS Core V1.8 — Intraday Validation + Chart View

V1.7 adds daily OHLC candle validation for journaled signals. Instead of only checking the latest price, ARGUS can now estimate whether the suggested take-profit or stop-loss was touched first after a signal was journaled.

### App Mode

Double click:

```text
START_ARGUS_APP.bat
```

Then open the **Candle Validator** tab. Start with **Demo / Offline** first. For live US candles, choose **Yahoo Finance**.

### CLI

```bash
python -m argus_core.cli candle-validate --source yfinance --horizon-days 10 --target-pct 3 --loss-pct -2 --conflict-policy conservative
```

Conflict policy means what ARGUS should assume if a daily candle touches both stop and target on the same day:

- `conservative`: assume stop hit first. Safest default.
- `nearest_open`: estimate sequence based on which level was nearer to candle open.
- `optimistic`: assume target hit first. Use only for analysis comparison, not safety.

V1.7 is still educational and semi-automated. It does not place trades.


## V1.8 - Intraday Validation + Chart View

V1.8 adds intraday OHLC validation and a simple in-app chart view for journal entries. Use the **Intraday + Chart** tab after journaling a signal. Yahoo Finance supports live intraday candles, while Demo / Offline is available for testing.

CLI example:

```bash
python -m argus_core.cli intraday-validate --source yfinance --interval 60m --horizon-days 10 --target-pct 3 --loss-pct -2 --conflict-policy conservative
```

## ARGUS Core V4 Complete — ML Signal Ranker

This package is the latest local-first ARGUS build for GitHub/Codex handoff.

Run on Windows by double-clicking:

```text
START_ARGUS_APP.bat
```

Main V4 dashboard:

```text
http://127.0.0.1:8000/v4
```

V4 adds:

- ML signal ranker
- baseline heuristic fallback when data is insufficient
- local logistic model training from closed journal outcomes
- prediction history in SQLite
- V3 catalyst dashboard retained at `/v3`
- classic scanner and legacy tools retained at `/`

Safety constraints:

- No real broker execution
- Paper trading only
- SQLite local database
- Demo/offline fallback should remain available
- ML is advisory, not automatic trading advice
