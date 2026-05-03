# ARGUS Core V1.2 — Strategy & Risk Engine

V1.2 upgrades ARGUS from a simple scanner into a practical trading assistant foundation.

## What is new

- Watchlist universes:
  - `default_us_growth`
  - `ai_semiconductor`
  - `ai_software`
  - `high_growth`
  - `megacap_quality`
- Component scoring:
  - trend
  - momentum
  - volume/liquidity
  - theme quality
  - valuation sanity
  - risk adjustment
- Setup classification:
  - `MOMENTUM_CONTINUATION`
  - `BREAKOUT_WATCH`
  - `PULLBACK_WATCH`
  - `BASE_BUILDING`
  - `RISK_OFF`
- Risk plan per signal:
  - suggested stop
  - suggested take profit
  - max position risk percent
- Signal journal:
  - manually save candidates from the dashboard
  - creates historical data for future ML training

## App mode

Double click:

```text
START_ARGUS_APP.bat
```

Open dashboard:

```text
http://127.0.0.1:8000/
```

## Suggested workflow

1. Run TradingView Live scan on `default_us_growth`.
2. Check only `BUY_WATCH` and high-quality `WATCH` rows.
3. Avoid `HIGH` risk rows.
4. Open the chart manually and validate:
   - market condition
   - support/resistance
   - news/catalyst
   - earnings date
5. Journal only setups worth tracking.
6. Review journal later to build ML labels.

## Important

ARGUS is a screening and journaling assistant, not financial advice or an auto-trading system. Always validate the chart, catalyst, stop loss, and position size manually.
