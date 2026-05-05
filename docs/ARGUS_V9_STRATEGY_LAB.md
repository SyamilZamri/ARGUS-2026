# ARGUS V9 Strategy Lab

ARGUS V9 adds a read-only strategy laboratory for evaluating rule-based strategy filters against closed journal samples.

## What V9 adds

- `argus_core/engine/strategy_lab.py`
- `argus_core/api/v9_strategy_lab_api.py`
- `START_ARGUS_V9_STRATEGY_LAB.bat`
- tests for strategy listing, empty-data handling, and mocked rule filtering

## Built-in strategies

### `ai_momentum`
Momentum-biased AI strategy for higher-quality BUY/WATCH ideas.

### `conservative_quality`
Lower-risk quality filter for cleaner watchlist candidates.

### `high_risk_growth_watch`
Aggressive growth watchlist only. For observation, not automatic buying.

## Supported rule fields

- `min_score`
- `allowed_decisions`
- `allowed_setups`
- `allowed_ml_buckets`
- `max_risk_level`
- `min_catalyst_score`
- `exclude_market_regime`

## API endpoints

Run V9 standalone:

```bash
uvicorn argus_core.api.v9_strategy_lab_api:app --reload --host 127.0.0.1 --port 8000
```

Or on Windows, double-click:

```text
START_ARGUS_V9_STRATEGY_LAB.bat
```

Open:

```text
http://127.0.0.1:8000/v9
```

Useful endpoints:

```text
GET /health
GET /v9
GET /v9/strategy-lab/strategies
GET /v9/strategy-lab/run?strategy=ai_momentum
GET /v9/strategy-lab/run?strategy=conservative_quality
GET /v9/strategy-lab/run?strategy=high_risk_growth_watch
```

## Expected output states

- `OK` — strategy matched at least one closed journal sample.
- `NO_MATCHES` — closed journal samples exist, but none matched the strategy.
- `NOT_ENOUGH_DATA` — no closed journal samples exist yet.
- `UNKNOWN_STRATEGY` — invalid strategy name.

## Safety

V9 is read-only. It evaluates existing journal data only. It does not connect to a broker, does not place orders, and does not modify broker state.

## Recommended workflow

1. Run normal ARGUS scanner.
2. Journal only clean signals.
3. Update/close journal entries after outcome is known.
4. Run V9 Strategy Lab.
5. Compare strategy performance using win rate, average P/L, and rejected sample reasons.

## Notes

This first V9 integration is intentionally standalone so it does not disturb the existing dashboard routes. After testing, it can be mounted into the main FastAPI app if desired.
