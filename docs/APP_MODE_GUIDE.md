# ARGUS App Mode Guide

This version lets you run ARGUS like a simple local app.

## First time

1. Extract the zip.
2. Double click `START_ARGUS_APP.bat`.
3. If Windows asks permission, allow Python for local/private network.
4. ARGUS will install missing Python requirements if needed.
5. Your browser should open automatically at `http://127.0.0.1:8000/`.

## Normal use

Double click:

```text
START_ARGUS_APP.bat
```

Then use the browser dashboard.

## Silent launcher

You can also double click:

```text
START_ARGUS_APP_SILENT.vbs
```

It launches the same app with less friction. If anything fails, use the `.bat` version so you can see the error.

## Recommended flow

1. Start with `Demo / Offline` source.
2. Confirm the dashboard works.
3. Switch to `TradingView Live` source.
4. Try symbols like:

```text
NVDA,AMD,PLTR,AVGO,TSM,MSFT,META,GOOGL,AMZN,TSLA
```

## How to stop ARGUS

Close the terminal/server window that opened when ARGUS started.

## Important

ARGUS is a scanner and trading assistant, not financial advice. Validate setups manually before entering trades.
