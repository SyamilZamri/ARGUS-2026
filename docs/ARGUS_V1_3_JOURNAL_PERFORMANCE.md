# ARGUS Core V1.3 — Journal Performance Tracker

V1.3 turns the Signal Journal into a measurable feedback loop.

## What changed

- New Performance tab in App Mode.
- Journal entries can be updated/closed from the dashboard.
- ARGUS calculates P/L percentage from entry vs current/exit price.
- Performance summary includes win rate, average P/L, average win, average loss, and setup breakdown.
- SQLite auto-migrates older journal tables.

## Dashboard workflow

1. Start `START_ARGUS_APP.bat`.
2. Run scan using Demo or TradingView Live.
3. Press Journal on candidates worth tracking.
4. Open Signal Journal.
5. Press Update to enter current/exit price.
6. Open Performance to review signal quality.

## CLI workflow

```bash
python -m argus_core.cli journal --limit 50
python -m argus_core.cli journal-update --id 1 --exit-price 155.50 --status CLOSED --notes "Exited after target hit"
python -m argus_core.cli performance
```

## Why this matters

The journal data becomes the future ML training dataset. We should not train ARGUS until this table has enough real-world signal outcomes.
