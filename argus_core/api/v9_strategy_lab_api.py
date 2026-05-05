from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from argus_core.engine.strategy_lab import run_strategy_lab, strategy_catalog

VERSION = "9.0.0-strategy-lab"
app = FastAPI(title="ARGUS V9 Strategy Lab", version=VERSION)

V9_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>ARGUS V9 Strategy Lab</title>
  <style>
    body{margin:0;font-family:Inter,Segoe UI,Arial,sans-serif;background:#07101d;color:#eaf0ff;padding:28px}
    .panel{max-width:980px;margin:0 auto;background:#111b31;border:1px solid #263554;border-radius:22px;padding:24px;box-shadow:0 12px 35px rgba(0,0,0,.25)}
    h1{margin-top:0}.muted{color:#91a3c8}.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-top:18px}
    a{display:block;padding:14px 16px;border-radius:16px;background:#0b1326;border:1px solid #263554;color:#7dd3fc;text-decoration:none;font-weight:800}
    code{background:#0b1326;padding:3px 6px;border-radius:7px}.warn{color:#fbbf24}
    @media(max-width:760px){.grid{grid-template-columns:1fr}}
  </style>
</head>
<body>
  <div class="panel">
    <h1>ARGUS V9 Strategy Lab</h1>
    <p class="muted">Read-only strategy evaluation against closed journal samples. It does not execute trades.</p>
    <p class="warn">Start by closing/updating journaled signals first. Empty journal data will return <code>NOT_ENOUGH_DATA</code>.</p>
    <div class="grid">
      <a href="/v9/strategy-lab/strategies">List strategies</a>
      <a href="/v9/strategy-lab/run?strategy=ai_momentum">Run AI Momentum</a>
      <a href="/docs">API docs</a>
    </div>
  </div>
</body>
</html>
"""


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": VERSION, "module": "v9_strategy_lab"}


@app.get("/v9", response_class=HTMLResponse)
def v9_home() -> str:
    return V9_HTML


@app.get("/v9/strategy-lab/strategies")
def v9_strategies() -> dict:
    return {"version": VERSION, "strategies": strategy_catalog()}


@app.get("/v9/strategy-lab/run")
def v9_run_strategy(
    strategy: str = Query("ai_momentum", description="Built-in strategy name"),
    limit: int = Query(10000, ge=1, le=10000),
) -> dict:
    return run_strategy_lab(strategy_name=strategy, limit=limit)
