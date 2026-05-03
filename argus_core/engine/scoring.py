from __future__ import annotations
from argus_core.models import MarketSnapshot, ScoredOpportunity, SetupType
from argus_core.engine.risk import RiskEngine

class GrowthMomentumScorer:
    def __init__(self, strategy_config: dict | None = None, risk_engine: RiskEngine | None = None):
        self.cfg = (strategy_config or {}).get('strategy', strategy_config or {})
        self.risk_engine = risk_engine or RiskEngine()

    def score(self, s: MarketSnapshot) -> ScoredOpportunity:
        reasons: list[str] = []
        component_scores = {
            'trend': 0.0,
            'momentum': 0.0,
            'volume_liquidity': 0.0,
            'theme_quality': 0.0,
            'valuation_sanity': 0.0,
            'risk_adjustment': 0.0,
        }

        price = s.price or 0
        rsi = s.rsi14 or 50
        rel_volume = s.rel_volume or 1
        change = s.change_pct or 0

        # Trend component, max around 35
        if price and s.ema20 and s.ema50 and price > s.ema20 > s.ema50:
            component_scores['trend'] += 22
            reasons.append('Bullish trend: price > EMA20 > EMA50')
        elif price and s.ema20 and price > s.ema20:
            component_scores['trend'] += 10
            reasons.append('Price above EMA20')
        if price and s.ema200 and price > s.ema200:
            component_scores['trend'] += 10
            reasons.append('Price above EMA200')
        if price and s.ema20 and s.ema50 and s.ema20 > s.ema50:
            component_scores['trend'] += 3

        # Momentum component, max around 30
        if 55 <= rsi <= 72:
            component_scores['momentum'] += 18
            reasons.append('RSI in healthy momentum zone')
        elif 72 < rsi <= 78:
            component_scores['momentum'] += 10
            reasons.append('RSI strong but slightly extended')
        elif rsi > 78:
            component_scores['momentum'] -= 8
            reasons.append('RSI extended; avoid chasing')
        elif rsi < 45:
            component_scores['momentum'] -= 8
            reasons.append('Weak momentum; RSI below 45')

        if s.macd is not None and s.macd_signal is not None and s.macd > s.macd_signal:
            component_scores['momentum'] += 8
            reasons.append('MACD above signal')
        if change > 0:
            component_scores['momentum'] += min(change * 1.5, 8)
            reasons.append('Positive daily momentum')
        elif change < -3:
            component_scores['momentum'] -= 7
            reasons.append('Large negative daily move')

        # Volume/liquidity component, max around 20
        if rel_volume >= float(self.cfg.get('high_rel_volume', 1.5)):
            component_scores['volume_liquidity'] += 10
            reasons.append('Relative volume expansion')
        elif rel_volume >= 1.1:
            component_scores['volume_liquidity'] += 4
        if s.volume and s.volume >= float(self.cfg.get('min_liquidity_volume', 5_000_000)):
            component_scores['volume_liquidity'] += 8
            reasons.append('Strong liquidity')
        elif s.volume and s.volume >= 1_000_000:
            component_scores['volume_liquidity'] += 4

        # Theme component, max around 12
        sector = ((s.sector or '') + ' ' + (s.industry or '') + ' ' + (s.name or '')).lower()
        theme_keywords = self.cfg.get('theme_keywords') or ['semi', 'ai', 'software', 'technology', 'cloud', 'cyber']
        if any(str(k).lower() in sector for k in theme_keywords):
            component_scores['theme_quality'] += 10
            reasons.append('Aligned with AI/growth technology theme')

        # Valuation sanity: not a value model, just avoids extreme chasing.
        if s.pe_ttm and s.pe_ttm > 120:
            component_scores['valuation_sanity'] -= 5
            reasons.append('Very high PE; valuation risk')
        elif s.pe_ttm and 0 < s.pe_ttm < 80:
            component_scores['valuation_sanity'] += 2

        risk_level, warnings, stop, take_profit, position_risk_pct = self.risk_engine.evaluate(s)
        if risk_level == 'HIGH':
            component_scores['risk_adjustment'] -= 22
        elif risk_level == 'MEDIUM':
            component_scores['risk_adjustment'] -= 9
        else:
            component_scores['risk_adjustment'] += 3

        score = round(max(0, min(100, sum(component_scores.values()))), 2)
        setup_type = self._classify_setup(s, risk_level)
        decision = self._decision(score, risk_level, rsi)
        return ScoredOpportunity(
            snapshot=s,
            score=score,
            decision=decision,
            risk_level=risk_level,
            setup_type=setup_type,
            component_scores={k: round(v, 2) for k, v in component_scores.items()},
            reasons=reasons[:10],
            warnings=warnings,
            suggested_stop=stop,
            suggested_take_profit=take_profit,
            position_risk_pct=position_risk_pct,
        )

    def _classify_setup(self, s: MarketSnapshot, risk_level: str) -> SetupType:
        if risk_level == 'HIGH':
            return 'RISK_OFF'
        price = s.price or 0
        rsi = s.rsi14 or 50
        rel_volume = s.rel_volume or 1
        if price and s.ema20 and s.ema50 and price > s.ema20 > s.ema50 and 55 <= rsi <= 78:
            return 'MOMENTUM_CONTINUATION'
        if rel_volume >= 1.5 and (s.change_pct or 0) > 1.5 and rsi >= 55:
            return 'BREAKOUT_WATCH'
        if price and s.ema20 and s.ema50 and s.ema20 > s.ema50 and abs((price - s.ema20) / s.ema20) <= 0.03:
            return 'PULLBACK_WATCH'
        if 45 <= rsi <= 55:
            return 'BASE_BUILDING'
        return 'UNCLASSIFIED'

    def _decision(self, score: float, risk_level: str, rsi: float) -> str:
        buy_t = float(self.cfg.get('buy_watch_threshold', 72))
        watch_t = float(self.cfg.get('watch_threshold', 55))
        wait_t = float(self.cfg.get('wait_threshold', 35))
        extended = float(self.cfg.get('extended_rsi', 78))
        if risk_level == 'HIGH':
            return 'AVOID'
        if score >= buy_t and rsi <= extended:
            return 'BUY_WATCH'
        if score >= watch_t:
            return 'WATCH'
        if score >= wait_t:
            return 'WAIT'
        return 'AVOID'
