import asyncio
import math
import os
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import pandas as pd
import numpy as np
from app.config import settings

PRICES_DIR = Path(settings.STORAGE_DIR) / "prices"
os.makedirs(PRICES_DIR, exist_ok=True)

_PERIOD_ROW_ESTIMATES = {
    "5d": 5,
    "1mo": 22,
    "3mo": 65,
    "6mo": 130,
    "1y": 252,
    "2y": 504,
}


class QuoteInfo:
    def __init__(self, current_price: float, currency: str, dma_20: float, dma_50: float, dma_200: float, rsi_14: float, momentum_5d_pct: float):
        self.current_price = current_price
        self.currency = currency
        self.dma_20 = dma_20
        self.dma_50 = dma_50
        self.dma_200 = dma_200
        self.rsi_14 = rsi_14
        self.momentum_5d_pct = momentum_5d_pct


class PriceManager:
    _CACHE_TTL_SECONDS = 4 * 3600  # 4 hours

    def __init__(self):
        self._locks_guard = threading.Lock()
        self._symbol_locks: Dict[str, threading.Lock] = {}

    def _get_symbol_lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            if key not in self._symbol_locks:
                self._symbol_locks[key] = threading.Lock()
            return self._symbol_locks[key]

    @staticmethod
    def _normalize_symbol(symbol: str) -> Tuple[str, str]:
        raw = symbol.strip().upper()
        cache_key = raw.replace(".NS", "").replace(".BO", "")
        if raw.endswith(".NS") or raw.endswith(".BO") or raw.startswith("^") or "=" in raw:
            yf_ticker = raw
        else:
            yf_ticker = f"{cache_key}.NS"
        return cache_key, yf_ticker

    @staticmethod
    def _infer_currency(yf_ticker: str) -> str:
        if yf_ticker == "^TNX":
            return "%"
        if "=F" in yf_ticker or yf_ticker.startswith("USD") and "INR" not in yf_ticker:
            return "USD"
        return "INR"

    @staticmethod
    def _slice_period(df: pd.DataFrame, period: str) -> pd.DataFrame:
        target_rows = _PERIOD_ROW_ESTIMATES.get(period)
        if target_rows and len(df) > target_rows:
            return df.iloc[-target_rows:].copy()
        return df

    def get_price_history(self, symbol: str, period: str = "3mo") -> pd.DataFrame:
        """
        Retrieves daily OHLCV dataframe.
        Checks local Parquet cache (4h TTL); fetches '1y' via yfinance when stale or insufficient.
        """
        cache_key, ticker_str = self._normalize_symbol(symbol)
        file_path = PRICES_DIR / f"{cache_key}.parquet"
        min_rows = _PERIOD_ROW_ESTIMATES.get(period, 60)
        lock = self._get_symbol_lock(cache_key)

        with lock:
            if file_path.exists():
                try:
                    age = time.time() - file_path.stat().st_mtime
                    df = pd.read_parquet(file_path)
                    if not df.empty and age < self._CACHE_TTL_SECONDS and (len(df) >= min_rows or len(df) >= 200):
                        return self._slice_period(df, period)
                except Exception:
                    pass

            # Fetch at least '1y' from yfinance so shorter reads never overwrite long history
            fetch_period = period if period in ("2y", "5y", "max") else "1y"
            raw_upper = symbol.strip().upper()
            candidates = [ticker_str]
            if not raw_upper.endswith(".NS") and not raw_upper.endswith(".BO") and not raw_upper.startswith("^") and "=" not in raw_upper:
                candidates.append(f"{cache_key}.BO")

            for cand_ticker in candidates:
                try:
                    import yfinance as yf
                    t = yf.Ticker(cand_ticker)
                    df = t.history(period=fetch_period)
                    if not df.empty:
                        PRICES_DIR.mkdir(parents=True, exist_ok=True)
                        tmp_path = file_path.with_name(f"{cache_key}.{os.getpid()}.{threading.get_ident()}.tmp.parquet")
                        df.to_parquet(tmp_path)
                        os.replace(tmp_path, file_path)
                        return self._slice_period(df, period)
                except Exception:
                    pass

            # If stale cache exists while offline, prefer stale real cache over synthetic series
            if file_path.exists():
                try:
                    df = pd.read_parquet(file_path)
                    if not df.empty:
                        return self._slice_period(df, period)
                except Exception:
                    pass

        # Deterministic offline fallback series (not written to Parquet cache)
        dates = pd.date_range(end=pd.Timestamp.now(), periods=max(min_rows, 60), freq="B")
        seed = abs(hash(cache_key)) % (2**32)
        rng = np.random.default_rng(seed)
        base = 1000.0
        returns = rng.normal(0.0005, 0.015, len(dates))
        prices = base * np.cumprod(1 + returns)
        synth_df = pd.DataFrame({
            "Open": prices * 0.995,
            "High": prices * 1.01,
            "Low": prices * 0.99,
            "Close": prices,
            "Volume": rng.integers(50000, 2000000, len(dates))
        }, index=dates)
        return self._slice_period(synth_df, period)

    def get_latest_price(self, symbol: str) -> float:
        df = self.get_price_history(symbol, period="5d")
        if not df.empty and "Close" in df.columns:
            close = df["Close"].dropna()
            if not close.empty:
                val = float(close.iloc[-1])
                if math.isfinite(val):
                    return round(val, 2)
        return 1000.0

    def _compute_technicals_from_df(self, df: pd.DataFrame) -> Dict[str, Any]:
        if df.empty or "Close" not in df.columns:
            return {
                "current_price": 1000.0,
                "dma_20": 1000.0, "dma_50": 1000.0, "dma_200": 1000.0,
                "rsi_14": 50.0, "momentum_5d": 0.0, "bias": "neutral"
            }

        close = df["Close"].dropna()
        if close.empty:
            return {
                "current_price": 1000.0,
                "dma_20": 1000.0, "dma_50": 1000.0, "dma_200": 1000.0,
                "rsi_14": 50.0, "momentum_5d": 0.0, "bias": "neutral"
            }

        last_price = float(close.iloc[-1])
        if len(close) < 20:
            return {
                "current_price": round(last_price, 2),
                "dma_20": round(last_price, 2), "dma_50": round(last_price, 2), "dma_200": round(last_price, 2),
                "rsi_14": 50.0, "momentum_5d": 0.0, "bias": "neutral"
            }

        dma_20 = float(close.rolling(20).mean().iloc[-1])
        dma_50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else dma_20
        dma_200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else dma_50

        # RSI calculation with zero-loss boundary handling
        delta = close.diff()
        gain_series = delta.where(delta > 0, 0.0).rolling(14).mean()
        loss_series = (-delta.where(delta < 0, 0.0)).rolling(14).mean()
        g_last = float(gain_series.iloc[-1]) if not pd.isna(gain_series.iloc[-1]) else 0.0
        l_last = float(loss_series.iloc[-1]) if not pd.isna(loss_series.iloc[-1]) else 0.0
        if l_last == 0.0:
            rsi = 100.0 if g_last > 0.0 else 50.0
        else:
            rs = g_last / l_last
            rsi = float(100.0 - (100.0 / (1.0 + rs)))

        # 5-day return
        ret_5d = float((last_price / float(close.iloc[-5]) - 1.0) * 100.0) if len(close) >= 5 and float(close.iloc[-5]) > 0 else 0.0

        bias = "neutral"
        if last_price > dma_50 and rsi > 52:
            bias = "bullish"
        elif last_price < dma_50 and rsi < 48:
            bias = "bearish"

        return {
            "current_price": round(last_price, 2),
            "dma_20": round(dma_20, 2),
            "dma_50": round(dma_50, 2),
            "dma_200": round(dma_200, 2),
            "rsi_14": round(rsi, 1),
            "momentum_5d": round(ret_5d, 2),
            "bias": bias
        }

    def compute_technicals(self, symbol: str) -> Dict[str, Any]:
        """Calculates 20/50/200 DMA, RSI-14, and recent abnormal momentum."""
        df = self.get_price_history(symbol, period="1y")
        return self._compute_technicals_from_df(df)

    def _quote_sync(self, symbol: str) -> QuoteInfo:
        _, yf_ticker = self._normalize_symbol(symbol)
        df = self.get_price_history(symbol, period="1y")
        tech = self._compute_technicals_from_df(df)
        return QuoteInfo(
            current_price=tech["current_price"],
            currency=self._infer_currency(yf_ticker),
            dma_20=tech["dma_20"],
            dma_50=tech["dma_50"],
            dma_200=tech["dma_200"],
            rsi_14=tech["rsi_14"],
            momentum_5d_pct=tech["momentum_5d"]
        )

    async def get_quote(self, symbol: str) -> QuoteInfo:
        return await asyncio.to_thread(self._quote_sync, symbol)


price_manager = PriceManager()
