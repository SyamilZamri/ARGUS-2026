# ARGUS Core V4 Complete — ML Signal Ranker

V4 adds a local ML ranking layer on top of the existing technical scanner, catalyst intelligence, trade planning, and paper-trading lab.

## What V4 adds

- ML probability and score for each scan result
- Rank bucket: `A_SETUP`, `B_WATCH`, `C_NEUTRAL`, `D_AVOID`
- Baseline heuristic mode when there is not enough data
- Local no-dependency logistic model training from closed journal outcomes
- Prediction history stored in SQLite
- V4 dashboard at `/v4`

## Important safety rule

The ML ranker is advisory only. It should not be treated as automatic buy/sell instruction. ARGUS must remain paper-trading-first and no real broker execution is included.

## Training requirement

At least 12 closed journal outcomes with both winners and losers are required before local training is allowed. Until then, ARGUS uses `BASELINE_HEURISTIC`.

## Run

Double click:

```text
START_ARGUS_APP.bat
```

Then open:

```text
http://127.0.0.1:8000/v4
```
