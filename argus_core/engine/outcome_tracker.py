from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from argus_core.adapters.factory import get_provider
from argus_core.storage.sqlite_store import SQLiteStore


@dataclass
class OutcomeRule:
    horizon_days: int = 5
    target_pct: float = 3.0
    loss_pct: float = -2.0
    auto_close: bool = False


class OutcomeTracker:
    """V1.6 journal outcome tracker.

    It checks open journal entries against the latest available price. This is intentionally
    conservative: it does not execute trades and it does not pretend to know intraday stop/TP
    hits unless your data provider supplies only the current/last price.
    """

    def __init__(self, source: str = "demo", store: SQLiteStore | None = None):
        self.source = source
        self.provider = get_provider(source)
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
        return dt

    @staticmethod
    def _round(v: float | None, ndigits: int = 2) -> float | None:
        return None if v is None else round(float(v), ndigits)

    def _latest_prices(self, symbols: list[str]) -> dict[str, float]:
        if not symbols:
            return {}
        snapshots = self.provider.fetch_us_stocks(limit=max(len(symbols), 1), symbols=symbols)
        prices: dict[str, float] = {}
        for snap in snapshots:
            if snap.price is not None:
                prices[snap.symbol.upper()] = float(snap.price)
        return prices

    def refresh_open_signals(self, horizon_days: int = 5, target_pct: float = 3.0,
                             loss_pct: float = -2.0, auto_close: bool = False) -> dict[str, Any]:
        rule = OutcomeRule(
            horizon_days=max(1, int(horizon_days or 5)),
            target_pct=float(target_pct),
            loss_pct=float(loss_pct),
            auto_close=bool(auto_close),
        )
        open_rows = self.store.latest_journal(limit=10000, status="OPEN")
        symbols = sorted({str(r.get("symbol") or "").upper() for r in open_rows if r.get("symbol")})
        prices = self._latest_prices(symbols) if symbols else {}
        now = datetime.now(timezone.utc)
        results: list[dict[str, Any]] = []
        updated_count = 0
        missing_count = 0

        for row in open_rows:
            symbol = str(row.get("symbol") or "").upper()
            journal_id = int(row["id"])
            entry = row.get("entry_price")
            latest = prices.get(symbol)
            created_at = self._parse_dt(row.get("created_at"))
            days_held = max(0, (now - created_at).days)

            if latest is None or entry in (None, 0):
                missing_count += 1
                results.append({
                    "id": journal_id,
                    "symbol": symbol,
                    "days_held": days_held,
                    "entry_price": entry,
                    "latest_price": latest,
                    "pnl_pct": None,
                    "outcome": row.get("outcome") or "TRACKING",
                    "status": row.get("status") or "OPEN",
                    "message": "No latest price returned by provider.",
                })
                continue

            entry_f = float(entry)
            pnl_pct = ((float(latest) - entry_f) / entry_f) * 100.0
            take_profit = row.get("take_profit")
            stop_price = row.get("stop_price")
            outcome = "TRACKING"
            status = "OPEN"
            message = "Updated latest price."

            if take_profit is not None and float(latest) >= float(take_profit):
                outcome = "TAKE_PROFIT_HIT"
                message = "Latest price is at/above suggested take profit."
                if rule.auto_close:
                    status = "CLOSED"
            elif stop_price is not None and float(latest) <= float(stop_price):
                outcome = "STOP_HIT"
                message = "Latest price is at/below suggested stop."
                if rule.auto_close:
                    status = "CLOSED"
            elif days_held >= rule.horizon_days:
                if pnl_pct >= rule.target_pct:
                    outcome = "HORIZON_WIN"
                    message = f"Reached {rule.horizon_days}-day horizon with P/L >= {rule.target_pct:.2f}%."
                elif pnl_pct <= rule.loss_pct:
                    outcome = "HORIZON_LOSS"
                    message = f"Reached {rule.horizon_days}-day horizon with P/L <= {rule.loss_pct:.2f}%."
                else:
                    outcome = "HORIZON_FLAT"
                    message = f"Reached {rule.horizon_days}-day horizon but did not hit target/loss rule."
                if rule.auto_close:
                    status = "CLOSED"

            notes = f"V1.6 outcome refresh: {message} Latest={latest:.4f}, P/L={pnl_pct:.2f}%, days={days_held}."
            updated = self.store.update_journal_outcome(
                journal_id=journal_id,
                current_price=float(latest),
                exit_price=float(latest) if status == "CLOSED" else None,
                status=status,
                outcome=outcome,
                notes_append=notes,
            )
            updated_count += 1
            results.append({
                "id": journal_id,
                "symbol": symbol,
                "days_held": days_held,
                "entry_price": self._round(entry_f),
                "latest_price": self._round(float(latest)),
                "pnl_pct": self._round(pnl_pct),
                "outcome": outcome,
                "status": updated.get("status") or status,
                "message": message,
            })

        return {
            "version": "1.6.0",
            "source": self.provider.name,
            "checked_at": now.isoformat(),
            "rule": {
                "horizon_days": rule.horizon_days,
                "target_pct": rule.target_pct,
                "loss_pct": rule.loss_pct,
                "auto_close": rule.auto_close,
            },
            "open_count": len(open_rows),
            "checked_count": len(open_rows),
            "updated_count": updated_count,
            "missing_count": missing_count,
            "results": results,
            "note": "Uses latest/last price only. It cannot confirm intraday stop/take-profit sequence without candle data.",
        }
