# ARGUS Live TradingView/tvscreener Adapter Guide

ARGUS Core V1 now includes a bundled `tvscreener` package and a live adapter at:

```text
argus_core/adapters/tvscreener_provider.py
```

## Run live US stock scan

From the ARGUS project root:

```bash
python -m argus_core.cli scan --market us --source tvscreener --limit 50 --export
```

Shortcut aliases also work:

```bash
python -m argus_core.cli scan --source tv --limit 50
python -m argus_core.cli scan --source tradingview --limit 50
```

## Scan specific tickers

```bash
python -m argus_core.cli scan --source tvscreener --symbols NVDA,AMD,PLTR,AVGO,TSM --export
```

## Run through API

```bash
uvicorn argus_core.api.main:app --reload --port 8000
```

Then open:

```text
http://127.0.0.1:8000/scan?source=tvscreener&limit=50
http://127.0.0.1:8000/scan?source=tvscreener&symbols=NVDA,AMD,PLTR
```

## What the adapter pulls

The adapter requests US/America market rows from TradingView and normalizes these fields into ARGUS:

- symbol/name
- sector and industry
- price and daily change
- volume and relative volume
- market cap
- RSI 14
- MACD and MACD signal
- EMA20, EMA50, EMA200
- PE TTM
- ATR 14

## Fallback mode

If TradingView is blocked, unavailable, rate-limited, or your network has no internet access, use demo mode:

```bash
python -m argus_core.cli scan --source demo --limit 25
```

## Important note

`tvscreener` is an unofficial TradingView screener wrapper. It is good for research, scanning, and prototyping. Do not treat it as broker-grade execution data. For real trading, confirm signals with your broker/feed and paper-trade first.
