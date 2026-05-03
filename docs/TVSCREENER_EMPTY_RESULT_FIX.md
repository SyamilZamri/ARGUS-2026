# TradingView Live shows "No result returned" - Fix

This build includes a fix for exact-symbol live scans.

## What happened
Earlier ARGUS asked TradingView for a broad US screener slice, then filtered for symbols like `NVDA,AMD,PLTR`. If those symbols were not inside the returned slice, the dashboard showed:

`No result returned.`

## What changed
ARGUS now detects when symbols are entered and queries TradingView using exact ticker mode with US exchange prefixes:

- `NASDAQ:SYMBOL`
- `NYSE:SYMBOL`
- `AMEX:SYMBOL`

It then normalizes symbols like `NASDAQ:NVDA` back to `NVDA`.

## How to test
1. Double click `START_ARGUS_APP.bat`
2. Select `TradingView Live`
3. Use symbols:

```text
NVDA,AMD,PLTR,AVGO,TSM,MSFT,META,GOOGL,AMZN,TSLA
```

4. Click `Run Scan`

If it still returns empty, try clearing the symbols field and run broad mode. If broad mode also returns empty, TradingView may be blocked/rate-limited or the network request failed.
