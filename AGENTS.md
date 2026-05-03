# ARGUS Project Instructions for Coding Agents

ARGUS is a local-first AI trading assistant for US stocks.

Priorities:
1. Protect user capital.
2. No real broker execution unless explicitly requested by the user in a future confirmed phase.
3. Paper trading first.
4. Keep demo/offline fallback working.
5. TradingView/Yahoo live data must fail gracefully.
6. Avoid black-box buy/sell signals.
7. ML output is advisory, not automatic execution.
8. Preserve Windows App Mode launcher: `START_ARGUS_APP.bat`.
9. Keep SQLite migrations backward compatible.
10. Do not remove legacy tools unless instructed.

Current stack:
- Python
- FastAPI local app
- SQLite
- HTML dashboard served by FastAPI
- Demo provider, TradingView/tvscreener provider, Yahoo candle/news integrations

Do not introduce React, Next.js, Postgres, Redis, Docker, auth, cloud deployment, or broker execution unless explicitly scoped.
