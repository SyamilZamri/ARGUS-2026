from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from argus_core.adapters.candle_provider import Candle, CandleProvider, CandleProviderError
from argus_core.storage.sqlite_store import SQLiteStore

ConflictPolicy = Literal["conservative", "optimistic", "nearest_open"]


@dataclass
class CandleValidationRule:
    horizon_days: int = 10
    target_pct: float = 3.0
    loss_pct: float = -2.0
    auto_close: bool = False
    conflict_policy: ConflictPolicy = "conservative"


class CandleOutcomeValidator:
    """V1.7 candle-based journal validation.

    For long-only journal signals, it walks daily OHLC candles after the journal date and
    validates whether the suggested take-profit or stop level was touched first.
    """

    def __init__(self, source: str = "yfinance", store: SQLiteStore | None = None):
        source = "demo" if (source or "").lower() in {"demo", "offline"} else "yfinance"
        self.source = source
        self.candles = CandleProvider(source=source)  # type: ignore[arg-type]
        self.store = store or SQLiteStore()

    @staticmethod
    def _parse_dt(value: str | None) -> datetime:
        if not value:
            return datetime.now(timezone.utc)
        text = value.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(text)
        except Exception:
            return datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    @staticmethod
    def _round(v: float | None, ndigits: int = 2) -> float | None:
        return None if v is None else round(float(v), ndigits)

    @staticmethod
    def _hit_order(candle: Candle, stop_price: float | None, target_price: float | None, policy: ConflictPolicy) -> str | None:
        hit_stop = stop_price is not None and candle.low <= stop_price
        hit_target = target_price is not None and candle.high >= target_price
        if hit_stop and hit_target:
            if policy == "optimistic":
                return "TAKE_PROFIT_HIT_CANDLE"
            if policy == "nearest_open":
                # Approximation only: daily candles do not tell true intraday sequence.
                dist_stop = abs(candle.open - float(stop_price)) if stop_price is not None else float("inf")
                dist_target = abs(float(target_price) - candle.open) if target_price is not None else float("inf")
                return "STOP_HIT_CANDLE" if dist_stop <= dist_target else "TAKE_PROFIT_HIT_CANDLE"
            return "STOP_HIT_CANDLE"
        if hit_stop:
            return "STOP_HIT_CANDLE"
        if hit_target:
            return "TAKE_PROFIT_HIT_CANDLE"
        return None

    def _validate_row(self, row: dict[str, Any], rule: CandleValidationRule) -> dict[str, Any]:
        journal_id = int(row["id"])
        symbol = str(row.get("symbol") or "").upper()
        created_at = self._parse_dt(row.get("created_at"))
        end = datetime.now(timezone.utc)
        entry = row.get("entry_price")
        stop_price = row.get("stop_price")
        target_price = row.get("take_profit")

        if not symbol or entry in (None, 0):
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": "Missing symbol or entry price."}

        entry_f = float(entry)
        if target_price in (None, 0):
            target_price = entry_f * (1 + rule.target_pct / 100.0)
        else:
            target_price = float(target_price)
        if stop_price in (None, 0):
            stop_price = entry_f * (1 + rule.loss_pct / 100.0)
        else:
            stop_price = float(stop_price)

        try:
            candles = self.candles.fetch_daily(symbol, created_at, end)
        except CandleProviderError as exc:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": str(exc), "error": True}

        # Ignore candles before signal date; use close of first candle onward.
        candles = [c for c in candles if c.time.date() >= created_at.date()]
        if not candles:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": "No candles returned for validation window.", "error": True}

        horizon_date = created_at + timedelta(days=max(1, rule.horizon_days))
        final_candle = candles[-1]
        hit_candle: Candle | None = None
        outcome = "TRACKING_CANDLE"
        status = row.get("status") or "OPEN"
        message = "Still tracking. No candle confirmed target/stop yet."

        for candle in candles:
            hit = self._hit_order(candle, float(stop_price), float(target_price), rule.conflict_policy)
            if hit:
                outcome = hit
                hit_candle = candle
                final_candle = candle
                if rule.auto_close:
                    status = "CLOSED"
                if hit == "TAKE_PROFIT_HIT_CANDLE":
                    message = f"Daily candle high touched take-profit first by {rule.conflict_policy} policy."
                else:
                    message = f"Daily candle low touched stop first by {rule.conflict_policy} policy."
                break
            if candle.time >= horizon_date:
                final_candle = candle
                pnl_pct_h = ((candle.close - entry_f) / entry_f) * 100.0
                if pnl_pct_h >= rule.target_pct:
                    outcome = "HORIZON_WIN_CANDLE"
                elif pnl_pct_h <= rule.loss_pct:
                    outcome = "HORIZON_LOSS_CANDLE"
                else:
                    outcome = "HORIZON_FLAT_CANDLE"
                if rule.auto_close:
                    status = "CLOSED"
                message = f"Reached {rule.horizon_days}-day candle horizon using close price."
                break

        latest_close = float(final_candle.close)
        pnl_pct = ((latest_close - entry_f) / entry_f) * 100.0
        notes = (
            f"V1.7 candle validation: {message} "
            f"source={self.source}, candles={len(candles)}, hit_date={(hit_candle or final_candle).time.date().isoformat()}, "
            f"entry={entry_f:.4f}, stop={float(stop_price):.4f}, target={float(target_price):.4f}, "
            f"close={latest_close:.4f}, pnl={pnl_pct:.2f}%."
        )
        updated = self.store.update_journal_outcome(
            journal_id=journal_id,
            current_price=latest_close,
            exit_price=latest_close if status == "CLOSED" else None,
            status=status,
            outcome=outcome,
            notes_append=notes,
        )
        return {
            "id": journal_id,
            "symbol": symbol,
            "entry_price": self._round(entry_f),
            "stop_price": self._round(float(stop_price)),
            "take_profit": self._round(float(target_price)),
            "latest_close": self._round(latest_close),
            "pnl_pct": self._round(pnl_pct),
            "candles": len(candles),
            "hit_date": (hit_candle or final_candle).time.date().isoformat(),
            "outcome": updated.get("outcome") or outcome,
            "status": updated.get("status") or status,
            "message": message,
        }

    def validate_open_signals(self, horizon_days: int = 10, target_pct: float = 3.0, loss_pct: float = -2.0,
                              auto_close: bool = False, conflict_policy: ConflictPolicy = "conservative") -> dict[str, Any]:
        rule = CandleValidationRule(
            horizon_days=max(1, int(horizon_days or 10)),
            target_pct=float(target_pct),
            loss_pct=float(loss_pct),
            auto_close=bool(auto_close),
            conflict_policy=conflict_policy if conflict_policy in {"conservative", "optimistic", "nearest_open"} else "conservative",
        )
        rows = self.store.latest_journal(limit=10000, status="OPEN")
        results = [self._validate_row(r, rule) for r in rows]
        return {
            "version": "1.7.0",
            "source": self.source,
            "validated_at": datetime.now(timezone.utc).isoformat(),
            "rule": {
                "horizon_days": rule.horizon_days,
                "target_pct": rule.target_pct,
                "loss_pct": rule.loss_pct,
                "auto_close": rule.auto_close,
                "conflict_policy": rule.conflict_policy,
            },
            "open_count": len(rows),
            "validated_count": len(results),
            "updated_count": len([r for r in results if not r.get("error") and "latest_close" in r]),
            "error_count": len([r for r in results if r.get("error")]),
            "results": results,
            "note": "Daily OHLC validation is more realistic than latest-price tracking, but if stop and target hit inside the same daily candle, exact intraday sequence is estimated by the selected conflict policy.",
        }
