from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from argus_core.adapters.candle_provider import Candle, CandleProvider, CandleProviderError
from argus_core.storage.sqlite_store import SQLiteStore

ConflictPolicy = Literal["conservative", "optimistic", "nearest_open"]


@dataclass
class IntradayValidationRule:
    horizon_days: int = 10
    target_pct: float = 3.0
    loss_pct: float = -2.0
    interval: str = "60m"
    auto_close: bool = False
    conflict_policy: ConflictPolicy = "conservative"


class IntradayOutcomeValidator:
    """V1.8 intraday candle validator and chart data builder.

    Uses OHLC intraday candles to estimate whether take-profit or stop-loss was touched first.
    This is stronger than V1.7 daily validation, but still an approximation because a candle
    does not reveal the exact path inside that candle.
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
                return "TAKE_PROFIT_HIT_INTRADAY"
            if policy == "nearest_open":
                dist_stop = abs(candle.open - float(stop_price)) if stop_price is not None else float("inf")
                dist_target = abs(float(target_price) - candle.open) if target_price is not None else float("inf")
                return "STOP_HIT_INTRADAY" if dist_stop <= dist_target else "TAKE_PROFIT_HIT_INTRADAY"
            return "STOP_HIT_INTRADAY"
        if hit_stop:
            return "STOP_HIT_INTRADAY"
        if hit_target:
            return "TAKE_PROFIT_HIT_INTRADAY"
        return None

    def _levels(self, row: dict[str, Any], rule: IntradayValidationRule) -> tuple[float, float, float]:
        entry = row.get("entry_price")
        if entry in (None, 0):
            raise ValueError("Missing entry price")
        entry_f = float(entry)
        target_price = row.get("take_profit")
        stop_price = row.get("stop_price")
        target_f = float(target_price) if target_price not in (None, 0) else entry_f * (1 + rule.target_pct / 100.0)
        stop_f = float(stop_price) if stop_price not in (None, 0) else entry_f * (1 + rule.loss_pct / 100.0)
        return entry_f, stop_f, target_f

    def _validate_row(self, row: dict[str, Any], rule: IntradayValidationRule) -> dict[str, Any]:
        journal_id = int(row["id"])
        symbol = str(row.get("symbol") or "").upper()
        created_at = self._parse_dt(row.get("created_at"))
        end = min(datetime.now(timezone.utc), created_at + timedelta(days=max(1, rule.horizon_days) + 1))
        if not symbol:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": "Missing symbol."}
        try:
            entry_f, stop_price, target_price = self._levels(row, rule)
        except Exception as exc:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": str(exc)}

        try:
            candles = self.candles.fetch_intraday(symbol, created_at, end, interval=rule.interval)
        except CandleProviderError as exc:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": str(exc), "error": True}
        candles = [c for c in candles if c.time >= created_at]
        if not candles:
            return {"id": journal_id, "symbol": symbol, "status": row.get("status"), "outcome": row.get("outcome") or "TRACKING", "message": "No intraday candles returned for validation window.", "error": True}

        horizon_dt = created_at + timedelta(days=max(1, rule.horizon_days))
        final_candle = candles[-1]
        hit_candle: Candle | None = None
        outcome = "TRACKING_INTRADAY"
        status = row.get("status") or "OPEN"
        message = "Still tracking. No intraday candle confirmed target/stop yet."

        for candle in candles:
            hit = self._hit_order(candle, stop_price, target_price, rule.conflict_policy)
            if hit:
                outcome = hit
                hit_candle = candle
                final_candle = candle
                if rule.auto_close:
                    status = "CLOSED"
                message = "Intraday candle touched take-profit first." if "TAKE_PROFIT" in hit else "Intraday candle touched stop first."
                break
            if candle.time >= horizon_dt:
                final_candle = candle
                pnl_pct_h = ((candle.close - entry_f) / entry_f) * 100.0
                if pnl_pct_h >= rule.target_pct:
                    outcome = "HORIZON_WIN_INTRADAY"
                elif pnl_pct_h <= rule.loss_pct:
                    outcome = "HORIZON_LOSS_INTRADAY"
                else:
                    outcome = "HORIZON_FLAT_INTRADAY"
                if rule.auto_close:
                    status = "CLOSED"
                message = f"Reached {rule.horizon_days}-day intraday horizon using close price."
                break

        latest_close = float(final_candle.close)
        pnl_pct = ((latest_close - entry_f) / entry_f) * 100.0
        hit_time = (hit_candle or final_candle).time.isoformat()
        notes = (
            f"V1.8 intraday validation: {message} "
            f"source={self.source}, interval={rule.interval}, candles={len(candles)}, hit_time={hit_time}, "
            f"entry={entry_f:.4f}, stop={stop_price:.4f}, target={target_price:.4f}, "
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
            "stop_price": self._round(stop_price),
            "take_profit": self._round(target_price),
            "latest_close": self._round(latest_close),
            "pnl_pct": self._round(pnl_pct),
            "candles": len(candles),
            "hit_time": hit_time,
            "outcome": updated.get("outcome") or outcome,
            "status": updated.get("status") or status,
            "message": message,
        }

    def validate_open_signals(self, horizon_days: int = 10, target_pct: float = 3.0, loss_pct: float = -2.0,
                              interval: str = "60m", auto_close: bool = False, conflict_policy: ConflictPolicy = "conservative") -> dict[str, Any]:
        interval = (interval or "60m").lower().replace("1h", "60m")
        if interval not in {"15m", "30m", "60m", "90m"}:
            interval = "60m"
        rule = IntradayValidationRule(
            horizon_days=max(1, int(horizon_days or 10)),
            target_pct=float(target_pct),
            loss_pct=float(loss_pct),
            interval=interval,
            auto_close=bool(auto_close),
            conflict_policy=conflict_policy if conflict_policy in {"conservative", "optimistic", "nearest_open"} else "conservative",
        )
        rows = self.store.latest_journal(limit=10000, status="OPEN")
        results = [self._validate_row(r, rule) for r in rows]
        return {
            "version": "1.8.0",
            "source": self.source,
            "validated_at": datetime.now(timezone.utc).isoformat(),
            "rule": {
                "horizon_days": rule.horizon_days,
                "target_pct": rule.target_pct,
                "loss_pct": rule.loss_pct,
                "interval": rule.interval,
                "auto_close": rule.auto_close,
                "conflict_policy": rule.conflict_policy,
            },
            "open_count": len(rows),
            "validated_count": len(results),
            "updated_count": len([r for r in results if not r.get("error") and "latest_close" in r]),
            "error_count": len([r for r in results if r.get("error")]),
            "results": results,
            "note": "Intraday OHLC validation is more precise than daily validation. Same-candle TP/SL conflicts still require a policy because OHLC candles do not reveal exact tick sequence.",
        }

    def chart_for_journal(self, journal_id: int, source: str | None = None, interval: str = "60m", horizon_days: int = 10,
                          target_pct: float = 3.0, loss_pct: float = -2.0) -> dict[str, Any]:
        rows = self.store.latest_journal(limit=10000)
        row = next((r for r in rows if int(r.get("id")) == int(journal_id)), None)
        if not row:
            raise KeyError(f"Journal entry {journal_id} not found")
        symbol = str(row.get("symbol") or "").upper()
        created_at = self._parse_dt(row.get("created_at"))
        rule = IntradayValidationRule(horizon_days=horizon_days, target_pct=target_pct, loss_pct=loss_pct, interval=interval)
        entry_f, stop_price, target_price = self._levels(row, rule)
        provider = CandleProvider(source=(source or self.source))  # type: ignore[arg-type]
        end = min(datetime.now(timezone.utc), created_at + timedelta(days=max(1, horizon_days) + 1))
        candles = provider.fetch_intraday(symbol, created_at, end, interval=interval)
        candles = [c for c in candles if c.time >= created_at]
        data = [{"time": c.time.isoformat(), "open": c.open, "high": c.high, "low": c.low, "close": c.close, "volume": c.volume} for c in candles]
        return {
            "id": int(journal_id),
            "symbol": symbol,
            "source": source or self.source,
            "interval": interval,
            "created_at": created_at.isoformat(),
            "entry_price": round(entry_f, 4),
            "stop_price": round(stop_price, 4),
            "take_profit": round(target_price, 4),
            "candles": data,
            "count": len(data),
        }
