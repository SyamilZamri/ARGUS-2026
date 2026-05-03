from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal
import math
import random


@dataclass
class Candle:
    symbol: str
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class CandleProviderError(RuntimeError):
    pass


class CandleProvider:
    """Small candle adapter used by ARGUS V1.8.

    TradingView screener is excellent for snapshots, but ARGUS V1.7 needs OHLC candles
    to validate whether a stop or take-profit was touched after a journal signal.
    The live implementation uses yfinance because it is simple for US daily candles.
    """

    def __init__(self, source: Literal["demo", "yfinance"] = "yfinance"):
        self.source = (source or "yfinance").lower()

    @staticmethod
    def _ensure_utc(dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    def fetch_daily(self, symbol: str, start: datetime, end: datetime | None = None) -> list[Candle]:
        symbol = symbol.upper().strip()
        start = self._ensure_utc(start)
        end = self._ensure_utc(end or datetime.now(timezone.utc))
        if self.source == "demo":
            return self._fetch_demo(symbol, start, end)
        if self.source == "yfinance":
            return self._fetch_yfinance(symbol, start, end)
        raise CandleProviderError(f"Unknown candle source: {self.source}")


    def fetch_intraday(self, symbol: str, start: datetime, end: datetime | None = None, interval: str = "60m") -> list[Candle]:
        """Fetch intraday candles for V1.8 validation.

        Supported yfinance intervals are intentionally limited to practical values.
        Yahoo generally returns 1m/2m/5m/15m/30m data only for recent periods, while
        60m is more stable for several weeks. Demo mode works for all intervals.
        """
        symbol = symbol.upper().strip()
        start = self._ensure_utc(start)
        end = self._ensure_utc(end or datetime.now(timezone.utc))
        interval = (interval or "60m").lower().strip()
        allowed = {"15m", "30m", "60m", "90m", "1h"}
        if interval == "1h":
            interval = "60m"
        if interval not in allowed:
            interval = "60m"
        if self.source == "demo":
            return self._fetch_demo_intraday(symbol, start, end, interval)
        if self.source == "yfinance":
            return self._fetch_yfinance_intraday(symbol, start, end, interval)
        raise CandleProviderError(f"Unknown candle source: {self.source}")

    def _fetch_demo_intraday(self, symbol: str, start: datetime, end: datetime, interval: str) -> list[Candle]:
        minutes = {"15m": 15, "30m": 30, "60m": 60, "90m": 90}.get(interval, 60)
        total_steps = max(8, min(500, int(((end - start).total_seconds() // 60) // minutes) + 1))
        seed = sum(ord(c) for c in symbol) + int(start.strftime('%Y%m%d%H')) + minutes
        rng = random.Random(seed)
        base = 100 + (sum(ord(c) for c in symbol) % 80)
        price = float(base)
        candles: list[Candle] = []
        for i in range(total_steps):
            dt = start + timedelta(minutes=i * minutes)
            # Demo intraday path: smaller volatility than daily, but enough to test TP/SL.
            ret = rng.uniform(-0.006, 0.0075) + (0.0005 if i % 13 else -0.0008)
            o = price
            c = max(1.0, price * (1 + ret))
            spread = abs(rng.uniform(0.0015, 0.009))
            h = max(o, c) * (1 + spread)
            l = min(o, c) * (1 - spread * rng.uniform(0.5, 1.0))
            candles.append(Candle(symbol=symbol, time=dt, open=o, high=h, low=l, close=c, volume=250_000 + i * 500))
            price = c
        return candles

    def _fetch_yfinance_intraday(self, symbol: str, start: datetime, end: datetime, interval: str) -> list[Candle]:
        try:
            import yfinance as yf  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise CandleProviderError("yfinance is not installed. Run INSTALL_ARGUS_REQUIREMENTS.bat or pip install yfinance.") from exc

        # Yahoo intraday data has lookback limits. Keep requests practical and add a small buffer.
        start_dt = start - timedelta(days=1)
        end_dt = end + timedelta(days=1)
        try:
            hist = yf.Ticker(symbol).history(start=start_dt, end=end_dt, interval=interval, auto_adjust=False)
        except Exception as exc:
            raise CandleProviderError(f"yfinance intraday failed for {symbol}: {exc}") from exc
        if hist is None or hist.empty:
            return []

        candles: list[Candle] = []
        for idx, row in hist.iterrows():
            try:
                dt = idx.to_pydatetime() if hasattr(idx, 'to_pydatetime') else datetime.fromisoformat(str(idx))
                dt = self._ensure_utc(dt)
                if dt < start or dt > end_dt:
                    continue
                o = float(row.get('Open'))
                h = float(row.get('High'))
                l = float(row.get('Low'))
                c = float(row.get('Close'))
                v_raw = row.get('Volume')
                if not all(math.isfinite(x) for x in [o, h, l, c]):
                    continue
                candles.append(Candle(symbol=symbol, time=dt, open=o, high=h, low=l, close=c, volume=float(v_raw) if v_raw is not None else None))
            except Exception:
                continue
        return candles

    def _fetch_demo(self, symbol: str, start: datetime, end: datetime) -> list[Candle]:
        # Deterministic-ish demo candles so dashboard testing works offline.
        days = max(1, min(90, (end.date() - start.date()).days + 1))
        seed = sum(ord(c) for c in symbol) + int(start.strftime('%Y%m%d'))
        rng = random.Random(seed)
        base = 100 + (sum(ord(c) for c in symbol) % 80)
        candles: list[Candle] = []
        price = float(base)
        for i in range(days):
            d = start + timedelta(days=i)
            # Demo mode intentionally includes weekends so a fresh test journaled today
            # can still produce candles even when the real US market is closed.
            drift = 0.0015 if i % 5 != 0 else -0.001
            ret = drift + rng.uniform(-0.025, 0.028)
            o = price
            c = max(1.0, price * (1 + ret))
            spread = abs(rng.uniform(0.006, 0.035))
            h = max(o, c) * (1 + spread)
            l = min(o, c) * (1 - spread * rng.uniform(0.5, 1.0))
            candles.append(Candle(symbol=symbol, time=d, open=o, high=h, low=l, close=c, volume=1_000_000 + i * 1000))
            price = c
        return candles

    def _fetch_yfinance(self, symbol: str, start: datetime, end: datetime) -> list[Candle]:
        try:
            import yfinance as yf  # type: ignore
        except Exception as exc:  # pragma: no cover - user PC dependency path
            raise CandleProviderError("yfinance is not installed. Run INSTALL_ARGUS_REQUIREMENTS.bat or pip install yfinance.") from exc

        # Add buffer because yfinance end is exclusive and market holidays exist.
        start_date = (start - timedelta(days=3)).date().isoformat()
        end_date = (end + timedelta(days=2)).date().isoformat()
        try:
            hist = yf.Ticker(symbol).history(start=start_date, end=end_date, interval="1d", auto_adjust=False)
        except Exception as exc:
            raise CandleProviderError(f"yfinance failed for {symbol}: {exc}") from exc
        if hist is None or hist.empty:
            return []

        candles: list[Candle] = []
        for idx, row in hist.iterrows():
            try:
                dt = idx.to_pydatetime() if hasattr(idx, 'to_pydatetime') else datetime.fromisoformat(str(idx))
                dt = self._ensure_utc(dt)
                o = float(row.get('Open'))
                h = float(row.get('High'))
                l = float(row.get('Low'))
                c = float(row.get('Close'))
                v_raw = row.get('Volume')
                if not all(math.isfinite(x) for x in [o, h, l, c]):
                    continue
                candles.append(Candle(symbol=symbol, time=dt, open=o, high=h, low=l, close=c, volume=float(v_raw) if v_raw is not None else None))
            except Exception:
                continue
        return candles
