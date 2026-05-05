from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import json
import sqlite3

try:
    from argus_core.utils.config import PROJECT_ROOT, ensure_dir
except Exception:  # pragma: no cover - fallback for isolated tests
    PROJECT_ROOT = Path.cwd()

    def ensure_dir(path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)


DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "db" / "argus_core_v1.sqlite"


@dataclass(frozen=True)
class StrategyRuleSet:
    """Code-first V9 strategy rules.

    This module is intentionally read-only. It evaluates existing closed journal
    samples and never places broker orders.
    """

    name: str
    description: str
    min_score: float | None = None
    allowed_decisions: tuple[str, ...] | None = None
    allowed_setups: tuple[str, ...] | None = None
    allowed_ml_buckets: tuple[str, ...] | None = None
    max_risk_level: str | None = None
    min_catalyst_score: float | None = None
    exclude_market_regime: tuple[str, ...] | None = None


RISK_ORDER = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "VERY_HIGH": 4,
}


BUILT_IN_STRATEGIES: dict[str, StrategyRuleSet] = {
    "ai_momentum": StrategyRuleSet(
        name="ai_momentum",
        description="Momentum-biased AI strategy for higher-quality BUY/WATCH ideas.",
        min_score=70,
        allowed_decisions=("BUY_WATCH", "WATCH"),
        allowed_setups=("MOMENTUM", "BREAKOUT", "TREND_FOLLOW", "AI_MOMENTUM"),
        allowed_ml_buckets=("HIGH", "MEDIUM_HIGH", "POSITIVE"),
        max_risk_level="MEDIUM",
        min_catalyst_score=55,
        exclude_market_regime=("RISK_OFF",),
    ),
    "conservative_quality": StrategyRuleSet(
        name="conservative_quality",
        description="Lower-risk quality filter for cleaner watchlist candidates.",
        min_score=75,
        allowed_decisions=("BUY_WATCH", "WATCH"),
        max_risk_level="LOW",
        min_catalyst_score=50,
        exclude_market_regime=("RISK_OFF", "CAUTION"),
    ),
    "high_risk_growth_watch": StrategyRuleSet(
        name="high_risk_growth_watch",
        description="Aggressive growth watchlist only. For observation, not auto-buying.",
        min_score=60,
        allowed_decisions=("BUY_WATCH", "WATCH", "WATCH_ONLY"),
        allowed_setups=("GROWTH", "MOMENTUM", "BREAKOUT", "AI_MOMENTUM", "SPECULATIVE_GROWTH"),
        max_risk_level="HIGH",
        min_catalyst_score=40,
        exclude_market_regime=("RISK_OFF",),
    ),
}


def _normalise(value: Any) -> str:
    return str(value or "").strip().upper()


def _payload_dict(row: dict[str, Any]) -> dict[str, Any]:
    payload = row.get("payload")
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str) and payload.strip():
        try:
            return json.loads(payload)
        except json.JSONDecodeError:
            return {}
    return {}


def _payload_get(row: dict[str, Any], *keys: str, default: Any = None) -> Any:
    payload = _payload_dict(row)
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
        current: Any = payload
        for part in key.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                current = None
                break
        if current not in (None, ""):
            return current
    return default


def _risk_allowed(actual: Any, maximum: str | None) -> bool:
    if not maximum:
        return True
    actual_score = RISK_ORDER.get(_normalise(actual), 99)
    max_score = RISK_ORDER.get(_normalise(maximum), 99)
    return actual_score <= max_score


def _ml_bucket(row: dict[str, Any]) -> str:
    return _normalise(
        _payload_get(
            row,
            "ml_bucket",
            "ml.bucket",
            "ml_signal_bucket",
            "prediction.bucket",
            "prediction_bucket",
            default="",
        )
    )


def _catalyst_score(row: dict[str, Any]) -> float | None:
    raw = _payload_get(
        row,
        "catalyst_score",
        "catalyst.score",
        "news.catalyst_score",
        "catalyst_intelligence.score",
        default=None,
    )
    try:
        return None if raw in (None, "") else float(raw)
    except (TypeError, ValueError):
        return None


def _market_regime(row: dict[str, Any]) -> str:
    return _normalise(
        _payload_get(
            row,
            "market_regime",
            "regime",
            "market.regime",
            default="",
        )
    )


def _closed_rows(db_path: str | Path | None = None, limit: int = 10000) -> list[dict[str, Any]]:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if not path.exists():
        return []
    with sqlite3.connect(path) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            """
            SELECT * FROM signal_journal
            WHERE (
                UPPER(COALESCE(status, '')) IN ('CLOSED', 'WIN', 'LOSS', 'FLAT')
                OR exit_price IS NOT NULL
                OR pnl_pct IS NOT NULL
            )
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def row_matches_strategy(row: dict[str, Any], strategy: StrategyRuleSet) -> tuple[bool, list[str]]:
    reasons: list[str] = []

    score = float(_payload_get(row, "score", default=0) or 0)
    if strategy.min_score is not None and score < strategy.min_score:
        reasons.append(f"score {score:.1f} < min_score {strategy.min_score:.1f}")

    decision = _normalise(_payload_get(row, "decision", default=""))
    if strategy.allowed_decisions and decision not in {_normalise(x) for x in strategy.allowed_decisions}:
        reasons.append(f"decision {decision or '-'} not allowed")

    setup = _normalise(_payload_get(row, "setup_type", "setup", default=""))
    if strategy.allowed_setups and setup not in {_normalise(x) for x in strategy.allowed_setups}:
        reasons.append(f"setup {setup or '-'} not allowed")

    bucket = _ml_bucket(row)
    if strategy.allowed_ml_buckets and bucket and bucket not in {_normalise(x) for x in strategy.allowed_ml_buckets}:
        reasons.append(f"ml_bucket {bucket} not allowed")

    risk = _normalise(_payload_get(row, "risk_level", default=""))
    if not _risk_allowed(risk, strategy.max_risk_level):
        reasons.append(f"risk {risk or '-'} above max {strategy.max_risk_level}")

    catalyst = _catalyst_score(row)
    if strategy.min_catalyst_score is not None and catalyst is not None and catalyst < strategy.min_catalyst_score:
        reasons.append(f"catalyst_score {catalyst:.1f} < {strategy.min_catalyst_score:.1f}")

    regime = _market_regime(row)
    if strategy.exclude_market_regime and regime and regime in {_normalise(x) for x in strategy.exclude_market_regime}:
        reasons.append(f"market_regime {regime} excluded")

    return len(reasons) == 0, reasons


def strategy_catalog() -> list[dict[str, Any]]:
    return [asdict(strategy) for strategy in BUILT_IN_STRATEGIES.values()]


def run_strategy_lab(strategy_name: str, db_path: str | Path | None = None, limit: int = 10000) -> dict[str, Any]:
    if strategy_name not in BUILT_IN_STRATEGIES:
        return {
            "status": "UNKNOWN_STRATEGY",
            "message": f"Unknown strategy '{strategy_name}'.",
            "available_strategies": sorted(BUILT_IN_STRATEGIES),
        }

    strategy = BUILT_IN_STRATEGIES[strategy_name]
    rows = _closed_rows(db_path=db_path, limit=limit)
    if not rows:
        return {
            "status": "NOT_ENOUGH_DATA",
            "strategy": asdict(strategy),
            "message": "No closed journal samples found yet. Journal signals and close/update them first.",
            "sample_count": 0,
            "matched_count": 0,
            "metrics": {},
            "matches": [],
        }

    matches: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for row in rows:
        ok, reasons = row_matches_strategy(row, strategy)
        item = {
            "id": row.get("id"),
            "symbol": row.get("symbol"),
            "decision": row.get("decision"),
            "setup_type": row.get("setup_type"),
            "score": row.get("score"),
            "risk_level": row.get("risk_level"),
            "pnl_pct": row.get("pnl_pct"),
            "outcome": row.get("outcome"),
            "created_at": row.get("created_at"),
            "closed_at": row.get("closed_at"),
            "reject_reasons": reasons,
        }
        (matches if ok else rejected).append(item)

    pnls = [float(x["pnl_pct"]) for x in matches if x.get("pnl_pct") is not None]
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x < 0]
    metrics = {
        "sample_count": len(rows),
        "matched_count": len(matches),
        "rejected_count": len(rejected),
        "win_rate_pct": round((len(wins) / len(pnls) * 100.0) if pnls else 0.0, 2),
        "avg_pnl_pct": round((sum(pnls) / len(pnls)) if pnls else 0.0, 2),
        "avg_win_pct": round((sum(wins) / len(wins)) if wins else 0.0, 2),
        "avg_loss_pct": round((sum(losses) / len(losses)) if losses else 0.0, 2),
    }

    return {
        "status": "OK" if matches else "NO_MATCHES",
        "strategy": asdict(strategy),
        "sample_count": len(rows),
        "matched_count": len(matches),
        "metrics": metrics,
        "matches": matches[:250],
        "rejected_preview": rejected[:25],
        "safety": "Read-only evaluation. This endpoint does not place trades or modify broker state.",
    }
