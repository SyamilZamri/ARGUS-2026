# ARGUS Core V1.5 — Backtest Lite

V1.5 adds a journal-based performance tester.

This is intentionally called **Backtest Lite** because it does not yet use full historical candle data. It evaluates only signals that were:

1. Found by ARGUS scanner
2. Manually saved using the Journal button
3. Later updated or closed with a current/exit price

## Why this matters

Before building machine learning, ARGUS needs to know whether its signals are actually useful.

Backtest Lite answers early questions like:

- Which score threshold performs best?
- Does `BUY_WATCH` outperform `WATCH`?
- Which setup type works better?
- Are high-score signals actually producing positive expectancy?

## Dashboard

Open the app and go to:

```text
Backtest Lite
```

Click **Run Backtest Lite**.

## API

```text
GET /backtest/lite
```

## CLI

```bash
python -m argus_core.cli backtest-lite
```

## Important limitation

Small sample sizes are noisy. Do not trust the result until you have collected enough closed journal entries.

A good starting target:

```text
At least 30–50 closed signals before drawing serious conclusions.
```

## Next after V1.5

The natural next step is V1.6:

```text
Historical price adapter + automatic 5-day / 10-day outcome tracking
```

That will allow ARGUS to backtest signals without relying only on manual journal updates.
