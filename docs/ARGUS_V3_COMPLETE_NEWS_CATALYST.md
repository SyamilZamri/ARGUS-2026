# ARGUS Core V3 Complete — News, Sentiment & Catalyst Intelligence

V3 adds the missing catalyst layer on top of the technical scanner and paper-trading workflow.

## What V3 adds

- News / catalyst scanner for US stocks
- Demo news provider for offline testing
- Yahoo Finance RSS provider for live headlines
- Keyword-based sentiment scoring
- Catalyst classification:
  - EARNINGS
  - ANALYST_RATING
  - AI_DATA_CENTER
  - PRODUCT_PARTNERSHIP
  - MACRO_POLICY
  - LEGAL_RISK
  - MNA
  - GENERAL_NEWS
- V3 fusion score:
  - Technical score remains the main signal
  - Catalyst score confirms, upgrades, or warns
  - Strong negative catalysts reduce the composite score
- V2 trade plan and paper trading endpoints included in the V3 dashboard

## How to run

Double click:

```text
START_ARGUS_APP.bat
```

Then open:

```text
http://127.0.0.1:8000/v3
```

The legacy scanner remains here:

```text
http://127.0.0.1:8000/
```

## Recommended workflow

1. Use Demo source first to confirm the app works.
2. Switch Market Source to TradingView Live after scanner is stable.
3. Switch News Source to Yahoo RSS for live catalyst headlines.
4. Run V3 scan on AI/semiconductor names.
5. Prioritize only stocks where:
   - Technical score is strong
   - Catalyst bias is bullish or low risk
   - Composite score is high
   - Market regime is not risk-off
6. Create a trade plan.
7. Paper enter only if risk/reward is acceptable.

## Important limitation

V3 sentiment is rule-based and transparent. It is useful for filtering headlines quickly, but it is not a full LLM reasoning engine yet. It should be treated as an assistant for research, not a financial adviser.

## Next natural upgrade

V4 should be the ML Signal Ranker. V3 now creates the right foundation because the system can store:

- technical score
- catalyst score
- news type
- trade plan
- paper-trade outcome

That data can later become training data for an ML ranker.
