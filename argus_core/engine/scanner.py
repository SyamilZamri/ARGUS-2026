from __future__ import annotations
from argus_core.adapters.factory import get_provider
from argus_core.engine.scoring import GrowthMomentumScorer
from argus_core.engine.risk import RiskEngine
from argus_core.storage.sqlite_store import SQLiteStore
from argus_core.utils.config import load_yaml
from argus_core.utils.watchlists import get_watchlist_symbols
from argus_core.engine.regime import MarketRegimeAnalyzer, apply_regime_gate

class ArgusScanner:
    def __init__(self, source: str = 'demo', persist: bool = True):
        self.provider = get_provider(source)
        strategy_cfg = load_yaml('configs/strategy.yml')
        risk_cfg = load_yaml('configs/risk.yml')
        self.scorer = GrowthMomentumScorer(strategy_cfg, RiskEngine(risk_cfg))
        self.store = SQLiteStore() if persist else None

    def scan_us(self, limit: int = 50, symbols: list[str] | None = None, universe: str | None = None, use_regime_gate: bool = True):
        universe_symbols = get_watchlist_symbols(universe)
        final_symbols = symbols or universe_symbols
        snapshots = self.provider.fetch_us_stocks(limit=limit, symbols=final_symbols)
        scored = [self.scorer.score(s) for s in snapshots]
        scored.sort(key=lambda x: x.score, reverse=True)
        if use_regime_gate:
            try:
                regime = MarketRegimeAnalyzer(source=self.provider.name).analyze()
                scored = apply_regime_gate(scored, regime)
            except Exception as exc:
                for r in scored:
                    r.market_regime = 'UNKNOWN'
                    r.decision_gate_reason = f'Regime gate unavailable: {type(exc).__name__}: {exc}'
        if self.store:
            self.store.save_scan(scored, source=self.provider.name)
        return scored

    def market_regime(self):
        return MarketRegimeAnalyzer(source=self.provider.name).analyze()
