from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from argus_core.adapters.factory import get_provider
from argus_core.models import MarketRegimeReport, MarketSnapshot

REGIME_SYMBOLS = ["SPY", "QQQ", "SMH", "XLK", "IWM", "DIA"]


def _safe_pct(price: float | None, ref: float | None) -> float | None:
    if not price or not ref:
        return None
    try:
        return (float(price) - float(ref)) / float(ref) * 100.0
    except Exception:
        return None


@dataclass
class RegimeIndicator:
    symbol: str
    price: float | None
    change_pct: float | None
    rsi14: float | None
    above_ema20: bool | None
    above_ema50: bool | None
    above_ema200: bool | None
    dist_ema20_pct: float | None
    dist_ema50_pct: float | None
    dist_ema200_pct: float | None
    status: str

    def as_dict(self) -> dict:
        return self.__dict__.copy()


class MarketRegimeAnalyzer:
    """Classifies broad US market condition before ARGUS allows aggressive signals.

    V1.4 uses ETF proxies rather than fragile macro feeds:
    SPY = broad market, QQQ = Nasdaq/tech, SMH = semiconductors, XLK = tech,
    IWM = small caps, DIA = Dow. This is intentionally simple and explainable.
    """

    def __init__(self, source: str = "demo") -> None:
        self.source = source
        self.provider = get_provider(source)

    def analyze(self, symbols: list[str] | None = None) -> MarketRegimeReport:
        symbols = symbols or REGIME_SYMBOLS
        try:
            snapshots = self.provider.fetch_us_stocks(limit=len(symbols), symbols=symbols)
        except Exception as exc:
            # Fallback keeps dashboard usable if live provider blocks ETF fetch.
            if self.source != "demo":
                snapshots = get_provider("demo").fetch_us_stocks(limit=len(symbols), symbols=symbols)
                return self._build_report(snapshots, source="demo_fallback", warning=f"Live regime fetch failed: {type(exc).__name__}: {exc}")
            raise
        return self._build_report(snapshots, source=self.source)

    def _build_report(self, snapshots: Iterable[MarketSnapshot], source: str, warning: str | None = None) -> MarketRegimeReport:
        indicators: list[RegimeIndicator] = []
        score = 50.0
        reasons: list[str] = []
        warnings: list[str] = []
        if warning:
            warnings.append(warning)

        weighted = {"SPY": 1.5, "QQQ": 1.5, "SMH": 1.2, "XLK": 1.1, "IWM": 0.8, "DIA": 0.8}
        total_weight = 0.0
        raw_score = 0.0

        for s in snapshots:
            symbol = s.symbol.upper()
            w = weighted.get(symbol, 0.7)
            local = 50.0
            above20 = (s.price is not None and s.ema20 is not None and s.price > s.ema20) if s.price and s.ema20 else None
            above50 = (s.price is not None and s.ema50 is not None and s.price > s.ema50) if s.price and s.ema50 else None
            above200 = (s.price is not None and s.ema200 is not None and s.price > s.ema200) if s.price and s.ema200 else None
            if above20 is True: local += 10
            elif above20 is False: local -= 10
            if above50 is True: local += 14
            elif above50 is False: local -= 14
            if above200 is True: local += 12
            elif above200 is False: local -= 12
            if s.rsi14 is not None:
                if 50 <= s.rsi14 <= 70: local += 8
                elif s.rsi14 < 42: local -= 12
                elif s.rsi14 > 75: local -= 3
            if s.change_pct is not None:
                if s.change_pct > 0.5: local += 4
                elif s.change_pct < -1.2: local -= 8
            local = max(0.0, min(100.0, local))
            raw_score += local * w
            total_weight += w
            status = "BULLISH" if local >= 65 else "BEARISH" if local <= 40 else "MIXED"
            indicators.append(RegimeIndicator(
                symbol=symbol,
                price=s.price,
                change_pct=s.change_pct,
                rsi14=s.rsi14,
                above_ema20=above20,
                above_ema50=above50,
                above_ema200=above200,
                dist_ema20_pct=_safe_pct(s.price, s.ema20),
                dist_ema50_pct=_safe_pct(s.price, s.ema50),
                dist_ema200_pct=_safe_pct(s.price, s.ema200),
                status=status,
            ))
            if symbol in {"SPY", "QQQ"}:
                if above50 is True:
                    reasons.append(f"{symbol} above EMA50")
                elif above50 is False:
                    warnings.append(f"{symbol} below EMA50")
                if above200 is False:
                    warnings.append(f"{symbol} below EMA200")

        if total_weight:
            score = raw_score / total_weight

        if score >= 68:
            regime = "RISK_ON"
            action_bias = "Aggressive watchlist scanning allowed. BUY_WATCH can remain enabled if individual setup and risk are clean."
        elif score >= 52:
            regime = "NEUTRAL"
            action_bias = "Selective scanning only. Prefer clean leaders and smaller position size."
        elif score >= 38:
            regime = "CAUTION"
            action_bias = "Defensive mode. Downgrade weak BUY_WATCH signals to WATCH_ONLY and avoid chasing extended names."
        else:
            regime = "RISK_OFF"
            action_bias = "Capital protection mode. New long entries should generally be avoided unless there is a very special catalyst."

        if not indicators:
            regime = "NEUTRAL"
            action_bias = "No market regime data available. Use manual confirmation before acting."
            warnings.append("No regime indicators returned.")

        return MarketRegimeReport(
            regime=regime,
            score=round(score, 2),
            action_bias=action_bias,
            source=source,
            indicators=[i.as_dict() for i in indicators],
            reasons=reasons[:8],
            warnings=warnings[:10],
        )


def apply_regime_gate(rows: list, report: MarketRegimeReport) -> list:
    """Mutates scored opportunities to reflect market condition.

    Individual setup quality still matters, but broad-market risk controls the final aggressiveness.
    """
    for r in rows:
        r.market_regime = report.regime
        if report.regime == "RISK_OFF":
            if r.decision in {"BUY_WATCH", "WATCH"}:
                r.decision_gate_reason = "Market regime is RISK_OFF; long signals downgraded for capital protection."
                r.decision = "WATCH_ONLY" if r.score >= 70 and r.risk_level != "HIGH" else "AVOID"
                if r.decision_gate_reason not in r.warnings:
                    r.warnings.append(r.decision_gate_reason)
        elif report.regime == "CAUTION":
            if r.decision == "BUY_WATCH" and (r.score < 82 or r.risk_level != "LOW"):
                r.decision_gate_reason = "Market regime is CAUTION; only highest-quality low-risk leaders keep BUY_WATCH."
                r.decision = "WATCH_ONLY"
                if r.decision_gate_reason not in r.warnings:
                    r.warnings.append(r.decision_gate_reason)
        elif report.regime == "NEUTRAL":
            if r.decision == "BUY_WATCH" and r.risk_level == "MEDIUM" and r.score < 78:
                r.decision_gate_reason = "Market regime is NEUTRAL; medium-risk marginal setup downgraded."
                r.decision = "WATCH"
        else:
            r.decision_gate_reason = r.decision_gate_reason or "Market regime is RISK_ON; no broad-market downgrade applied."
    return rows
