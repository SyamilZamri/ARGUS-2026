from __future__ import annotations
import random
from argus_core.adapters.base import MarketDataProvider
from argus_core.models import MarketSnapshot

DEFAULT_SYMBOLS = [
    "NVDA", "AMD", "AVGO", "TSM", "ASML", "ARM", "MU", "QCOM", "MRVL", "SMCI",
    "MSFT", "GOOGL", "META", "AMZN", "PLTR", "SNOW", "CRWD", "DDOG", "NET", "NOW",
    "TSLA", "SHOP", "COIN", "UBER", "RBLX", "SOFI", "HOOD"
]

SECTORS = {
    "NVDA": "Semiconductors", "AMD": "Semiconductors", "AVGO": "Semiconductors", "TSM": "Semiconductors",
    "ASML": "Semiconductors", "ARM": "Semiconductors", "MU": "Semiconductors", "QCOM": "Semiconductors",
    "MRVL": "Semiconductors", "SMCI": "AI Infrastructure", "MSFT": "Software", "GOOGL": "Technology Services",
    "META": "Technology Services", "AMZN": "Consumer/Cloud", "PLTR": "AI Software", "SNOW": "Software",
    "CRWD": "Cybersecurity", "DDOG": "Software", "NET": "Cloud Infrastructure", "NOW": "Software",
    "TSLA": "EV/AI", "SHOP": "E-commerce", "COIN": "Crypto Infrastructure", "UBER": "Platform",
    "RBLX": "Gaming", "SOFI": "Fintech", "HOOD": "Fintech",
}

class DemoProvider(MarketDataProvider):
    name = "demo"

    def fetch_us_stocks(self, limit: int = 50, symbols: list[str] | None = None) -> list[MarketSnapshot]:
        universe = symbols or DEFAULT_SYMBOLS
        random.seed(42)
        rows: list[MarketSnapshot] = []
        for i, symbol in enumerate(universe[:limit]):
            base = 20 + (i * 7.5) + random.random() * 40
            price = round(base, 2)
            ema20 = price * random.uniform(0.96, 1.04)
            ema50 = price * random.uniform(0.93, 1.03)
            ema200 = price * random.uniform(0.85, 1.02)
            rows.append(MarketSnapshot(
                symbol=symbol,
                name=symbol,
                market="US",
                sector=SECTORS.get(symbol, "Growth"),
                industry=SECTORS.get(symbol, "Growth"),
                price=price,
                change_pct=round(random.uniform(-4, 7), 2),
                volume=round(random.uniform(800_000, 90_000_000), 0),
                rel_volume=round(random.uniform(0.6, 3.6), 2),
                market_cap=round(random.uniform(5e9, 2.5e12), 0),
                rsi14=round(random.uniform(42, 82), 2),
                macd=round(random.uniform(-2, 5), 2),
                macd_signal=round(random.uniform(-2, 4), 2),
                ema20=round(ema20, 2),
                ema50=round(ema50, 2),
                ema200=round(ema200, 2),
                pe_ttm=round(random.uniform(18, 95), 2),
                atr14=round(price * random.uniform(0.025, 0.08), 2),
                raw={"source": "demo"},
            ))
        return rows
