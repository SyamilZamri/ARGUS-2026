from __future__ import annotations
from argus_core.adapters.base import MarketDataProvider
from argus_core.adapters.demo_provider import DemoProvider
from argus_core.adapters.tvscreener_provider import TVScreenerProvider

def get_provider(source: str) -> MarketDataProvider:
    source = source.lower().strip()
    if source == 'demo':
        return DemoProvider()
    if source in {'tv', 'tradingview', 'tvscreener'}:
        return TVScreenerProvider()
    raise ValueError(f"Unknown data source: {source}. Use 'demo' or 'tvscreener'.")
