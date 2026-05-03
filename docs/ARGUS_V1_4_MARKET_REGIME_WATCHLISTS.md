# ARGUS Core V1.4 — Market Regime + Watchlist Intelligence

V1.4 adds a broad-market brain before ARGUS accepts aggressive long signals.

## Market Regime

ARGUS checks these proxies:

- SPY — broad US market
- QQQ — Nasdaq / growth tech
- SMH — semiconductor sector
- XLK — technology sector
- IWM — small caps
- DIA — Dow / mature industrial market

The regime label can be:

- `RISK_ON` — broad market supports aggressive watchlist scanning
- `NEUTRAL` — be selective
- `CAUTION` — downgrade weaker BUY_WATCH signals
- `RISK_OFF` — capital protection mode

## Regime Gate

When Regime Gate is ON:

- `RISK_ON`: BUY_WATCH remains allowed
- `NEUTRAL`: marginal medium-risk signals may be downgraded
- `CAUTION`: only very high quality low-risk signals keep BUY_WATCH
- `RISK_OFF`: long signals are downgraded to WATCH_ONLY or AVOID

## Watchlist Manager

Built-in watchlists remain available, and V1.4 adds user watchlists stored in:

```text
data/watchlists/user_watchlists.json
```

You can create a watchlist from the dashboard:

```text
Name: my_ai_leaders
Symbols: NVDA,AMD,PLTR,AVGO,MSFT,META
```

Then select that watchlist in the scanner.

## API

```text
GET /market/regime?source=demo
GET /watchlists?meta=true
PUT /watchlists/{name}
DELETE /watchlists/{name}
```

## CLI

```bash
python -m argus_core.cli market-regime --source demo
python -m argus_core.cli scan --source demo --universe ai_semiconductor --limit 25
python -m argus_core.cli scan --source demo --universe ai_semiconductor --no-regime-gate
```
