from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from typing import Any

from argus_core.adapters.base import MarketDataProvider
from argus_core.models import MarketSnapshot


class TVScreenerProvider(MarketDataProvider):
    """Live TradingView Screener adapter for ARGUS Core.

    V1.2.1 stability notes:
    - Exact symbol mode is batched so watchlist/universe scans do not overload the
      TradingView screener request.
    - If exact mode fails, ARGUS raises a useful error instead of silently returning
      an empty table.
    - NaN/inf values from pandas are converted to None before Pydantic/FastAPI JSON.
    """

    name = "tvscreener"
    US_EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
    SYMBOL_BATCH_SIZE = 8

    def __init__(self) -> None:
        self._ensure_tvscreener_importable()
        try:
            from tvscreener import StockScreener, StockField, Market, SymbolType  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "tvscreener is not importable. Run START_ARGUS_APP.bat from the ARGUS folder, "
                "or keep vendor/tvscreener-argus-integrated.zip inside the project."
            ) from exc

        self.StockScreener = StockScreener
        self.StockField = StockField
        self.Market = Market
        self.SymbolType = SymbolType

    @staticmethod
    def _ensure_tvscreener_importable() -> None:
        try:
            import tvscreener  # noqa: F401
            return
        except Exception:
            pass
        project_root = Path(__file__).resolve().parents[2]
        bundled = project_root / "vendor" / "tvscreener-argus-integrated.zip"
        if bundled.exists() and str(bundled) not in sys.path:
            sys.path.insert(0, str(bundled))

    def fetch_us_stocks(self, limit: int = 50, symbols: list[str] | None = None) -> list[MarketSnapshot]:
        clean_symbols = self._clean_symbol_list(symbols)
        if clean_symbols:
            return self._fetch_exact_symbols_batched(clean_symbols, limit=limit)
        return self._fetch_broad_market(limit=limit)

    def _new_screener(self):
        screener = self.StockScreener()
        if hasattr(self.Market, "AMERICA"):
            try:
                screener.set_markets(self.Market.AMERICA)
            except Exception:
                pass
        try:
            screener.set_symbol_types(self.SymbolType.COMMON_STOCK)
        except Exception:
            pass
        fields = self._stock_fields()
        if fields:
            screener.select(*fields)
        return screener

    def _fetch_exact_symbols_batched(self, symbols: list[str], limit: int = 50) -> list[MarketSnapshot]:
        snapshots: list[MarketSnapshot] = []
        seen: set[str] = set()
        errors: list[str] = []

        for start in range(0, len(symbols), self.SYMBOL_BATCH_SIZE):
            chunk = symbols[start : start + self.SYMBOL_BATCH_SIZE]
            try:
                screener = self._new_screener()
                tickers = self._build_us_tickers(chunk)
                screener.symbols = {"query": {"types": []}, "tickers": tickers}
                screener.set_range(0, min(max(len(tickers), len(chunk)), 100))
                df = screener.get()
                df = self._filter_symbols(df, set(chunk))
                for _, row in df.iterrows():
                    snapshot = self._row_to_snapshot(row.to_dict())
                    if not snapshot.symbol or snapshot.symbol == "UNKNOWN" or snapshot.symbol in seen:
                        continue
                    seen.add(snapshot.symbol)
                    snapshots.append(snapshot)
                    if len(snapshots) >= limit:
                        return snapshots
            except Exception as exc:
                errors.append(f"{','.join(chunk)} => {type(exc).__name__}: {exc}")

        if snapshots:
            return snapshots[:limit]

        # Last attempt: broad market pull. This keeps the app usable if exact tickers
        # are temporarily rejected by TradingView.
        try:
            broad = self._fetch_broad_market(limit=max(limit, 50))
            allowed = set(symbols)
            filtered = [s for s in broad if s.symbol in allowed]
            if filtered:
                return filtered[:limit]
        except Exception as exc:
            errors.append(f"broad fallback => {type(exc).__name__}: {exc}")

        detail = " | ".join(errors[-4:]) if errors else "TradingView returned no rows for the requested symbols."
        raise RuntimeError(
            "TradingView live scan returned no usable rows. Try fewer symbols or Demo mode first. "
            f"Details: {detail}"
        )

    def _fetch_broad_market(self, limit: int = 50) -> list[MarketSnapshot]:
        screener = self._new_screener()
        screener.set_range(0, max(limit, 25))
        try:
            screener.sort_by(self.StockField.RELATIVE_VOLUME, ascending=False)
        except Exception:
            try:
                screener.sort_by(self.StockField.VOLUME, ascending=False)
            except Exception:
                pass
        df = screener.get()
        snapshots: list[MarketSnapshot] = []
        seen: set[str] = set()
        for _, row in df.iterrows():
            snapshot = self._row_to_snapshot(row.to_dict())
            if not snapshot.symbol or snapshot.symbol == "UNKNOWN" or snapshot.symbol in seen:
                continue
            seen.add(snapshot.symbol)
            snapshots.append(snapshot)
            if len(snapshots) >= limit:
                break
        if not snapshots:
            raise RuntimeError("TradingView broad market scan returned an empty dataset.")
        return snapshots

    @staticmethod
    def _clean_symbol_list(symbols: list[str] | None) -> list[str]:
        if not symbols:
            return []
        cleaned = []
        for s in symbols:
            raw = str(s).upper().strip()
            if not raw:
                continue
            raw = raw.split(":")[-1].strip()
            raw = re.sub(r"[^A-Z0-9.\-]", "", raw)
            if raw and raw not in cleaned:
                cleaned.append(raw)
        return cleaned

    def _build_us_tickers(self, symbols: list[str]) -> list[str]:
        tickers: list[str] = []
        for sym in symbols:
            if ":" in sym:
                tickers.append(sym)
                continue
            for exch in self.US_EXCHANGES:
                tickers.append(f"{exch}:{sym}")
        return tickers

    def _stock_fields(self):
        names = [
            "NAME", "DESCRIPTION", "EXCHANGE", "SECTOR", "INDUSTRY", "PRICE",
            "CHANGE_PERCENT", "VOLUME", "RELATIVE_VOLUME", "MARKET_CAPITALIZATION",
            "PRICE_TO_EARNINGS_RATIO_TTM", "RELATIVE_STRENGTH_INDEX_14",
            "MACD_LEVEL_12_26", "MACD_SIGNAL_12_26",
            "EXPONENTIAL_MOVING_AVERAGE_20", "EXPONENTIAL_MOVING_AVERAGE_50",
            "EXPONENTIAL_MOVING_AVERAGE_200", "AVERAGE_TRUE_RANGE_14",
        ]
        return [getattr(self.StockField, name) for name in names if hasattr(self.StockField, name)]

    @staticmethod
    def _norm_key(value: Any) -> str:
        return re.sub(r"[^a-z0-9]+", "", str(value).lower())

    @staticmethod
    def _plain_symbol(value: Any) -> str:
        text = str(value or "").upper().strip()
        text = text.split(":")[-1]
        return text.replace("NASDAQ:", "").replace("NYSE:", "").replace("AMEX:", "")

    @classmethod
    def _pick(cls, d: dict[str, Any], *names: str) -> Any:
        lookup = {cls._norm_key(k): v for k, v in d.items()}
        for name in names:
            key = cls._norm_key(name)
            if key in lookup:
                return lookup[key]
        return None

    @classmethod
    def _num(cls, d: dict[str, Any], *names: str) -> float | None:
        v = cls._pick(d, *names)
        if v is None or v == "":
            return None
        try:
            if isinstance(v, str):
                v = v.replace("%", "").replace(",", "").strip()
            value = float(v)
            if not math.isfinite(value):
                return None
            return value
        except Exception:
            return None

    @classmethod
    def _filter_symbols(cls, df, allowed: set[str]):
        if not allowed:
            return df
        possible_cols = [c for c in df.columns if cls._norm_key(c) in {"symbol", "name", "ticker"}]
        if not possible_cols:
            return df
        col = possible_cols[0]
        return df[df[col].map(cls._plain_symbol).isin(allowed)]

    def _row_to_snapshot(self, d: dict[str, Any]) -> MarketSnapshot:
        symbol_raw = self._pick(d, "Symbol", "symbol", "Name", "name", "Ticker", "ticker") or "UNKNOWN"
        symbol = self._plain_symbol(symbol_raw)
        return MarketSnapshot(
            symbol=symbol,
            name=self._pick(d, "Description", "description", "Name"),
            market="US",
            sector=self._pick(d, "Sector", "sector"),
            industry=self._pick(d, "Industry", "industry"),
            price=self._num(d, "Price", "price", "close"),
            change_pct=self._num(d, "Change %", "Change Percent", "change"),
            volume=self._num(d, "Volume", "volume"),
            rel_volume=self._num(d, "Relative Volume", "relative_volume_10d_calc", "Relative Volume 10d"),
            market_cap=self._num(d, "Market Capitalization", "Market Cap", "market_cap_basic"),
            rsi14=self._num(d, "Relative Strength Index (14)", "RSI", "RSI14"),
            macd=self._num(d, "MACD Level (12, 26)", "MACD.macd", "MACD"),
            macd_signal=self._num(d, "MACD Signal (12, 26)", "MACD.signal", "MACD Signal"),
            ema20=self._num(d, "Exponential Moving Average (20)", "EMA20"),
            ema50=self._num(d, "Exponential Moving Average (50)", "EMA50"),
            ema200=self._num(d, "Exponential Moving Average (200)", "EMA200"),
            pe_ttm=self._num(d, "Price to Earnings Ratio (TTM)", "PE TTM", "price_earnings_ttm"),
            atr14=self._num(d, "Average True Range (14)", "ATR"),
            raw=d,
        )
