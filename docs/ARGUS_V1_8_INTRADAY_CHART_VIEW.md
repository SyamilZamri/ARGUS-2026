# ARGUS Core V1.8 — Intraday Validation + Chart View

V1.8 upgrades the V1.7 daily candle validator with intraday OHLC validation and a lightweight chart view inside the ARGUS app dashboard.

## What changed

- New **Intraday + Chart** tab.
- New intraday validator using 15m, 30m, 60m, or 90m candles.
- New chart view for journal entries with entry, stop-loss, and take-profit lines.
- New API endpoints:
  - `POST /outcomes/intraday-validate`
  - `GET /journal/{journal_id}/chart`
- New CLI command:

```bash
python -m argus_core.cli intraday-validate --source yfinance --interval 60m --horizon-days 10
```

## Suggested workflow

1. Run a scan.
2. Journal only the clean setups.
3. Open **Intraday + Chart**.
4. Validate outcomes using Demo first, then Yahoo Finance.
5. Enter a journal ID and load the chart to visually inspect the move after signal time.

## Important note

Intraday OHLC is stronger than daily validation, but it is still not tick-level data. If TP and SL are both touched inside the same candle, ARGUS uses the selected conflict policy. Conservative mode assumes stop-loss first.
