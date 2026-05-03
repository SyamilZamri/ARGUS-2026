# ARGUS V1.2.1 Scan Failed Fix

This patch improves TradingView Live stability.

## What changed

- TradingView symbol scans are now batched.
- NaN/invalid market values are cleaned before JSON output.
- `/scan` now returns clearer error details.
- New debug endpoint:

```text
http://127.0.0.1:8000/debug/scan?source=tvscreener&symbols=NVDA,AMD,PLTR&limit=5
```

## Recommended test order

1. Start with `START_ARGUS_APP.bat`.
2. Test `Demo / Offline` + `AI Semiconductor`.
3. Test `TradingView Live` + `Custom Symbols` using:

```text
NVDA,AMD,PLTR
```

4. Then test bigger universe scans.

If a live scan fails, open:

```text
http://127.0.0.1:8000/debug/scan?source=tvscreener&symbols=NVDA,AMD,PLTR&limit=5
```

Copy the error text and share it for the next patch.
