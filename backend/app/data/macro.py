import asyncio
import math
import time
from datetime import datetime, timezone
from typing import Optional
from app.models.event import MacroSnapshot
from app.data.prices import price_manager


def _finite_gt(val: float, min_val: float, default: float) -> float:
    return val if (isinstance(val, (int, float)) and math.isfinite(val) and val > min_val) else default


class MacroManager:
    def __init__(self):
        self._lock = asyncio.Lock()
        self._cached_snapshot: Optional[MacroSnapshot] = None
        self._cached_at: float = 0.0
        self._ttl_seconds: float = 60.0

    def _build_snapshot_from_values(self, vals: dict) -> MacroSnapshot:
        nifty = _finite_gt(vals.get("^NSEI", 0.0), 1000.0, 24850.0)
        sensex = _finite_gt(vals.get("^BSESN", 0.0), 5000.0, 81200.0)
        vix = _finite_gt(vals.get("^INDIAVIX", 0.0), 1.0, 13.8)
        usdinr = _finite_gt(vals.get("USDINR=X", 0.0), 50.0, 84.45)
        brent = _finite_gt(vals.get("BZ=F", 0.0), 10.0, 74.20)
        gold = _finite_gt(vals.get("GC=F", 0.0), 100.0, 2680.0)
        us10y = _finite_gt(vals.get("^TNX", 0.0), 0.5, 4.42)

        return MacroSnapshot(
            nifty50=nifty,
            sensex=sensex,
            vix=vix,
            usdinr=usdinr,
            brent_crude=brent,
            gold=gold,
            us_10y=us10y,
            repo_rate=6.50,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def get_snapshot(self) -> MacroSnapshot:
        """
        Synchronous fallback accessor for non-async callers.
        """
        symbols = ["^NSEI", "^BSESN", "^INDIAVIX", "USDINR=X", "BZ=F", "GC=F", "^TNX"]
        vals = {}
        for s in symbols:
            try:
                vals[s] = price_manager.get_latest_price(s)
            except Exception:
                vals[s] = 0.0
        return self._build_snapshot_from_values(vals)

    async def get_latest_macro_snapshot(self) -> MacroSnapshot:
        """
        Non-blocking concurrent macro indicator fetch with 60s TTL cache, lock, and 5s timeout guard.
        Retains previous cached snapshot with short retry backoff on transient fetch failures.
        """
        now = time.time()
        if self._cached_snapshot is not None and (now - self._cached_at) < self._ttl_seconds:
            return self._cached_snapshot

        async with self._lock:
            now = time.time()
            if self._cached_snapshot is not None and (now - self._cached_at) < self._ttl_seconds:
                return self._cached_snapshot

            symbols = ["^NSEI", "^BSESN", "^INDIAVIX", "USDINR=X", "BZ=F", "GC=F", "^TNX"]

            async def _fetch_one(sym: str):
                try:
                    return sym, await asyncio.to_thread(price_manager.get_latest_price, sym)
                except Exception:
                    return sym, 0.0

            vals = {}
            timed_out = False
            try:
                results = await asyncio.wait_for(
                    asyncio.gather(*(_fetch_one(s) for s in symbols), return_exceptions=True),
                    timeout=5.0,
                )
                for res in results:
                    if isinstance(res, tuple) and len(res) == 2:
                        vals[res[0]] = res[1]
            except asyncio.TimeoutError:
                timed_out = True

            has_live_values = any(
                isinstance(v, (int, float)) and math.isfinite(v) and v > 0
                for v in vals.values()
            )
            if (timed_out or not has_live_values) and self._cached_snapshot is not None:
                # Retain prior live snapshot with 15s backoff before next retry
                self._cached_at = time.time() - self._ttl_seconds + 15.0
                return self._cached_snapshot

            snap = self._build_snapshot_from_values(vals)
            self._cached_snapshot = snap
            self._cached_at = time.time() if has_live_values else (time.time() - self._ttl_seconds + 15.0)
            return snap


macro_manager = MacroManager()
