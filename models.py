from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field

Decision = Literal["BUY_WATCH", "WATCH", "WATCH_ONLY", "WAIT", "AVOID"]
SetupType = Literal[
    "MOMENTUM_CONTINUATION",
    "BREAKOUT_WATCH",
    "PULLBACK_WATCH",
    "BASE_BUILDING",
    "RISK_OFF",
    "UNCLASSIFIED",
]

class MarketSnapshot(BaseModel):
    symbol: str
    name: str | None = None
    market: str = "US"
    sector: str | None = None
    industry: str | None = None
    price: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    rel_volume: float | None = None
    market_cap: float | None = None
    rsi14: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    ema20: float | None = None
    ema50: float | None = None
    ema200: float | None = None
    pe_ttm: float | None = None
    atr14: float | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

class ScoredOpportunity(BaseModel):
    snapshot: MarketSnapshot
    score: float
    decision: Decision
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    setup_type: SetupType = "UNCLASSIFIED"
    component_scores: dict[str, float] = Field(default_factory=dict)
    reasons: list[str]
    warnings: list[str]
    suggested_stop: float | None = None
    suggested_take_profit: float | None = None
    position_risk_pct: float | None = None
    market_regime: str | None = None
    decision_gate_reason: str | None = None
    scanned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MarketRegimeReport(BaseModel):
    regime: Literal["RISK_ON", "NEUTRAL", "CAUTION", "RISK_OFF"]
    score: float
    action_bias: str
    source: str
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    indicators: list[dict[str, Any]] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

