from __future__ import annotations
from argus_core.models import MarketSnapshot

class RiskEngine:
    def __init__(self, risk_config: dict | None = None):
        self.cfg = (risk_config or {}).get('risk', risk_config or {})

    def evaluate(self, s: MarketSnapshot) -> tuple[str, list[str], float | None, float | None, float | None]:
        warnings: list[str] = []
        risk_points = 0
        price = s.price or 0
        rsi = s.rsi14 or 50
        volume = s.volume or 0
        atr = s.atr14 or (price * 0.04 if price else 0)
        atr_pct = (atr / price * 100) if price and atr else 0

        if price < float(self.cfg.get('avoid_if_price_below', 5)):
            warnings.append('Price below minimum safety threshold')
            risk_points += 2
        if volume < float(self.cfg.get('avoid_if_volume_below', 500000)):
            warnings.append('Volume too low; slippage risk')
            risk_points += 2
        if rsi > float(self.cfg.get('avoid_if_rsi_above', 82)):
            warnings.append('RSI very extended; chase risk')
            risk_points += 2
        if s.rel_volume is not None and s.rel_volume > 3.0:
            warnings.append('Very high relative volume; volatility may be elevated')
            risk_points += 1
        if s.ema200 and price and price < s.ema200:
            warnings.append('Price below EMA200; long-term trend not confirmed')
            risk_points += 1
        max_atr_pct = float(self.cfg.get('max_atr_pct', 8))
        if atr_pct > max_atr_pct:
            warnings.append(f'ATR is high ({atr_pct:.1f}%); position size must be smaller')
            risk_points += 1
        if s.ema20 and price:
            distance = ((price - s.ema20) / s.ema20) * 100
            max_distance = float(self.cfg.get('max_distance_from_ema20_pct', 12))
            if distance > max_distance:
                warnings.append(f'Price is extended {distance:.1f}% above EMA20; avoid chasing')
                risk_points += 1

        if risk_points >= 4:
            level = 'HIGH'
        elif risk_points >= 2:
            level = 'MEDIUM'
        else:
            level = 'LOW'

        stop = round(price - (atr * float(self.cfg.get('preferred_stop_atr_multiple', 2.0))), 2) if price else None
        rr = float(self.cfg.get('min_reward_risk', 2.0))
        take_profit = round(price + ((price - stop) * rr), 2) if price and stop else None
        position_risk_pct = float(self.cfg.get('max_position_risk_pct', 1.0))
        if level == 'MEDIUM':
            position_risk_pct = round(position_risk_pct * 0.5, 2)
        elif level == 'HIGH':
            position_risk_pct = 0.0
        return level, warnings, stop, take_profit, position_risk_pct
