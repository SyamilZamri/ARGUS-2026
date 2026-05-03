from __future__ import annotations
from abc import ABC, abstractmethod
from argus_core.models import MarketSnapshot

class MarketDataProvider(ABC):
    name: str

    @abstractmethod
    def fetch_us_stocks(self, limit: int = 50, symbols: list[str] | None = None) -> list[MarketSnapshot]:
        raise NotImplementedError
