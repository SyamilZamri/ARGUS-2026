# ARGUS Core V1.7 — Candle-Based Historical Validation

V1.7 upgrades the outcome system from latest-price tracking to candle-based validation.

## Why this matters

V1.6 could only ask: “Where is price now?”

V1.7 asks: “After ARGUS journaled this setup, did the candle high hit take-profit first, or did the candle low hit stop first?”

This is much closer to real trading review.

## What it validates

For every open journal signal, ARGUS reads:

- symbol
- journal time
- entry price
- suggested stop
- suggested take-profit
- horizon days

Then it fetches daily OHLC candles and walks forward candle by candle.

## Same-candle conflict

Daily candles do not show exact intraday sequence. If both stop and target were touched in the same daily candle, ARGUS uses one of three policies:

- conservative — assumes stop first
- nearest_open — estimates based on which level was nearer to the candle open
- optimistic — assumes target first

Default: conservative.

## How to use

1. Run scan.
2. Journal interesting signals.
3. Wait several days, or test with demo data.
4. Go to Candle Validator.
5. Choose Demo first, then Yahoo Finance for live candles.
6. Click Validate Candles.

## CLI

```bash
python -m argus_core.cli candle-validate --source yfinance --horizon-days 10 --target-pct 3 --loss-pct -2 --conflict-policy conservative
```

## Important limitation

V1.7 uses daily candles. For precise stop/target sequence, intraday candles are better. That becomes a future V1.8/V1.9 feature.
