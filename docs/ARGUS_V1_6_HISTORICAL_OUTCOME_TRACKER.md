# ARGUS Core V1.6 — Historical Outcome Tracker

V1.6 adds an outcome tracker for journaled signals.

## What it does

- Reads all `OPEN` journal signals.
- Pulls latest price from Demo or TradingView Live.
- Updates current price and P/L %.
- Labels each signal as:
  - `TRACKING`
  - `TAKE_PROFIT_HIT`
  - `STOP_HIT`
  - `HORIZON_WIN`
  - `HORIZON_LOSS`
  - `HORIZON_FLAT`

## How to use in App Mode

1. Double click `START_ARGUS_APP.bat`.
2. Journal a few scanner results.
3. Open the `Outcome Tracker` tab.
4. Choose source: Demo or TradingView Live.
5. Click `Refresh Outcomes`.

Default mode only updates tracking. It does **not** close signals unless you set `Auto Close = Yes`.

## CLI

```bash
python -m argus_core.cli outcome-refresh --source tvscreener --horizon-days 5 --target-pct 3 --loss-pct -2
```

Auto-close signals that hit TP/stop/horizon rules:

```bash
python -m argus_core.cli outcome-refresh --source tvscreener --auto-close
```

## Important limitation

This uses the latest/last available price only. It cannot prove whether stop loss or take profit was hit intraday first without historical candle data. V1.7 should add real candle-based historical validation.
