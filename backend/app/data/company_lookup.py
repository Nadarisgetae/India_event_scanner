import asyncio
import csv
import io
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.db import (
    count_nse_equities,
    get_nse_equity_by_symbol,
    get_resolved_company,
    list_resolved_companies,
    search_nse_equities_db,
    search_resolved_companies_db,
    upsert_nse_equities,
    upsert_resolved_company,
)
from app.models.profile import UniverseCompany

logger = logging.getLogger(__name__)

NSE_EQUITY_CSV_URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
NSE_NIFTY50_URL = "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%2050"
_TICKER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9&.-]{0,18}$")


def clean_base_symbol(symbol: str) -> str:
    return (symbol or "").strip().upper().replace(".NS", "").replace(".BO", "")


def map_yf_sector_to_indian_taxonomy(yf_sector: Optional[str], yf_industry: Optional[str]) -> str:
    """
    Maps Yahoo Finance sector/industry labels onto the canonical 25 Indian sectors
    used in SECTOR_TAXONOMY and sector_matrix.csv.
    """
    ind = (yf_industry or "").lower().strip()
    sec = (yf_sector or "").lower().strip()

    # 1. Industry-first specific matches
    if any(k in ind for k in ("aerospace", "defense", "defence", "shipbuilding")):
        return "Defence"
    if any(k in ind for k in ("airline", "airport", "air freight")):
        return "Aviation" if "freight" not in ind else "Logistics"
    if any(k in ind for k in ("tire", "tyre", "rubber")):
        return "Tyres"
    if any(k in ind for k in ("paint", "home improvement", "furnishings", "appliances", "luxury goods", "jewelry", "jewellery", "consumer electronics")):
        return "Consumer Durables"
    if any(k in ind for k in ("cement", "building materials")):
        return "Cement"
    if any(k in ind for k in ("oil & gas e&p", "oil & gas drilling", "crude")):
        return "Oil & Gas Upstream"
    if any(k in ind for k in ("oil & gas refining", "oil & gas marketing")):
        return "Oil Marketing Cos"
    if "oil & gas" in ind:
        return "Oil & Gas"
    if any(k in ind for k in ("auto manufacturer", "auto parts", "motor", "recreational vehicles")):
        return "Automobile"
    if "bank" in ind:
        return "Banking"
    if any(k in ind for k in ("insurance", "credit services", "capital markets", "asset management", "mortgage", "financial data")):
        return "Financial Services"
    if any(k in ind for k in ("drug manufacturer", "biotech", "pharma")):
        return "Pharmaceuticals"
    if any(k in ind for k in ("medical", "hospital", "health care", "healthcare", "diagnostics")):
        return "Healthcare"
    if any(k in ind for k in ("internet content", "internet retail", "electronic gaming", "travel services")):
        return "Internet" if "apparel" not in ind else "Retail"
    if any(k in ind for k in ("department store", "discount store", "apparel retail", "grocery", "specialty retail")):
        return "Retail"
    if any(k in ind for k in ("software", "information technology", "it services", "computer hardware", "electronic components")):
        return "IT Services"
    if "telecom" in ind or "wireless" in ind:
        return "Telecom"
    if any(k in ind for k in ("chemical", "agrochemical", "agricultural inputs")):
        return "Chemicals"
    if any(k in ind for k in ("steel", "aluminum", "aluminium", "copper", "zinc", "gold", "silver", "coal", "mining", "metal")):
        return "Metals & Mining"
    if any(k in ind for k in ("textile", "apparel manufacturing", "footwear")):
        return "Textiles"
    if any(k in ind for k in ("freight", "logistics", "trucking", "railroad", "marine shipping")):
        return "Logistics"
    if any(k in ind for k in ("real estate", "reit")):
        return "Real Estate"
    if any(k in ind for k in ("utilities", "renewable", "solar", "independent power", "electric")):
        return "Power"
    if any(k in ind for k in ("packaged foods", "household", "personal products", "beverage", "tobacco", "confectioners")):
        return "Consumer Staples"
    if any(k in ind for k in ("machinery", "engineering", "construction", "industrial", "electrical equipment", "conglomerates")):
        return "Capital Goods"

    # 2. Broad Yahoo sector fallbacks
    sector_fallback = {
        "energy": "Oil & Gas",
        "basic materials": "Metals & Mining",
        "industrials": "Capital Goods",
        "consumer cyclical": "Retail",
        "consumer defensive": "Consumer Staples",
        "financial services": "Financial Services",
        "healthcare": "Healthcare",
        "technology": "IT Services",
        "communication services": "Telecom",
        "utilities": "Power",
        "real estate": "Real Estate",
    }
    return sector_fallback.get(sec, "Capital Goods")


def _market_cap_to_bucket(market_cap: Any) -> str:
    try:
        mc = float(market_cap or 0)
    except (TypeError, ValueError):
        return "mid"
    # Indian INR thresholds (~Rs 20,000 Cr large, ~Rs 5,000 Cr mid)
    if mc >= 200_000_000_000:
        return "large"
    if mc >= 50_000_000_000:
        return "mid"
    if mc > 0:
        return "small"
    return "mid"


def _row_to_universe_company(row: Dict[str, Any], source: str = "cached") -> UniverseCompany:
    return UniverseCompany(
        symbol=row["symbol"],
        name=row["name"],
        sector=row["sector"],
        market_cap_bucket=row.get("market_cap_bucket") or "mid",
        resilience_band=row.get("resilience_band") or "medium",
        tags=row.get("tags") or [],
        isin=row.get("isin"),
        industry=row.get("industry"),
        sub_industry=row.get("sub_industry") or row.get("industry") or "",
        exchange=row.get("exchange") or "NSE",
        yf_symbol=row.get("yf_symbol") or f"{row['symbol']}.NS",
        source=source,
    )


class CompanyLookupManager:
    """
    Live NSE + Yahoo Finance Indian equity search and on-demand metadata resolver.
    Maintains zero static/mock seed data; caches live market results in SQLite.
    """

    def __init__(self):
        self._nse_sync_lock = asyncio.Lock()
        self._bootstrap_lock = asyncio.Lock()

    async def sync_nse_master(self, force: bool = False) -> int:
        """Fetches the official NSE equity master CSV (EQUITY_L.csv) into SQLite."""
        async with self._nse_sync_lock:
            if not force:
                existing = await count_nse_equities(max_age_hours=24)
                if existing > 100:
                    return existing

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept": "text/csv,text/plain,*/*",
                "Referer": "https://www.nseindia.com/",
            }
            try:
                async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, headers=headers) as client:
                    resp = await client.get(NSE_EQUITY_CSV_URL)
                    resp.raise_for_status()
                    text = resp.text

                reader = csv.DictReader(io.StringIO(text))
                rows: List[Dict[str, str]] = []
                for rec in reader:
                    norm = {k.strip().upper(): (v or "").strip() for k, v in rec.items() if k}
                    sym = clean_base_symbol(norm.get("SYMBOL", ""))
                    name = norm.get("NAME OF COMPANY", "")
                    series = norm.get("SERIES", "")
                    isin = norm.get("ISIN NUMBER", "") or norm.get("ISIN", "")
                    if sym and name and series in ("EQ", "BE", "BZ", "SM", "ST", ""):
                        rows.append({"symbol": sym, "name": name, "isin": isin or None, "series": series or "EQ"})
                if rows:
                    await upsert_nse_equities(rows)
                    logger.info("Synced %d live NSE equities into SQLite.", len(rows))
                    return len(rows)
            except Exception as exc:
                logger.warning("Live NSE EQUITY_L.csv sync skipped/unavailable: %s", exc)
            return 0

    def _fetch_yf_ticker_sync(self, raw_symbol: str) -> Optional[Dict[str, Any]]:
        """Blocking Yahoo Finance single-symbol lookup (.NS first, then .BO fallback)."""
        try:
            import yfinance as yf
        except Exception:
            return None

        raw_upper = (raw_symbol or "").strip().upper()
        base = clean_base_symbol(raw_upper)
        if not base:
            return None

        if raw_upper.endswith(".BO"):
            candidates = [(raw_upper, "BSE")]
        elif raw_upper.endswith(".NS"):
            candidates = [(raw_upper, "NSE")]
        else:
            candidates = [(f"{base}.NS", "NSE"), (f"{base}.BO", "BSE")]

        for yf_sym, exchange in candidates:
            try:
                ticker = yf.Ticker(yf_sym)
                info = ticker.info or {}
                has_identity = bool(info.get("shortName") or info.get("longName"))
                has_quote = any(
                    info.get(k) is not None
                    for k in ("regularMarketPrice", "currentPrice", "previousClose", "marketCap", "sector", "industry")
                )
                if not (has_identity and has_quote):
                    continue

                yf_sector = info.get("sector") or ""
                yf_industry = info.get("industry") or ""
                mapped_sector = map_yf_sector_to_indian_taxonomy(yf_sector, yf_industry)
                name = str(info.get("longName") or info.get("shortName") or base).strip()
                # Clean common corporate suffix clutter only slightly? Keep authentic full name.
                cap_bucket = _market_cap_to_bucket(info.get("marketCap"))
                dte = info.get("debtToEquity")
                res_band = "medium"
                try:
                    if dte is not None:
                        dte_val = float(dte) / 100.0
                        res_band = "high" if dte_val < 0.4 else ("low" if dte_val > 1.2 else "medium")
                except (TypeError, ValueError):
                    pass

                tags: List[str] = []
                if yf_industry:
                    tags.append(re.sub(r"[^a-z0-9]+", "_", yf_industry.lower()).strip("_"))
                if exchange:
                    tags.append(exchange.lower())

                return {
                    "symbol": base,
                    "yf_symbol": yf_sym,
                    "name": name,
                    "exchange": exchange,
                    "sector": mapped_sector,
                    "industry": yf_industry or yf_sector or mapped_sector,
                    "sub_industry": yf_industry or yf_sector or mapped_sector,
                    "market_cap": float(info.get("marketCap") or 0.0),
                    "market_cap_bucket": cap_bucket,
                    "resilience_band": res_band,
                    "tags": [t for t in tags if t],
                    "isin": None,
                }
            except Exception:
                continue
        return None

    def _search_yf_sync(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        """Blocking Yahoo Finance Search filtered to Indian (.NS / .BO) equities."""
        try:
            import yfinance as yf
            sr = yf.Search(
                query,
                max_results=max_results,
                news_count=0,
                lists_count=0,
                enable_fuzzy_query=True,
                raise_errors=False,
            )
            quotes = getattr(sr, "quotes", None) or []
        except Exception as exc:
            logger.debug("Yahoo Search failed for '%s': %s", query, exc)
            return []

        dedup: Dict[str, Dict[str, Any]] = {}
        for q in quotes:
            sym = str(q.get("symbol") or "").strip().upper()
            qtype = str(q.get("quoteType") or "").upper()
            if not (sym.endswith(".NS") or sym.endswith(".BO")):
                continue
            if qtype and qtype not in ("EQUITY", "ETF"):
                continue

            base = clean_base_symbol(sym)
            exchange = "NSE" if sym.endswith(".NS") else "BSE"
            # Prefer NSE over BSE if both appear for the same base symbol
            if base in dedup and dedup[base]["exchange"] == "NSE":
                continue

            yf_sector = q.get("sectorDisp") or q.get("sector") or ""
            yf_industry = q.get("industryDisp") or q.get("industry") or ""
            mapped_sector = map_yf_sector_to_indian_taxonomy(yf_sector, yf_industry)
            name = str(q.get("longname") or q.get("shortname") or base).strip()
            dedup[base] = {
                "symbol": base,
                "yf_symbol": sym,
                "name": name,
                "exchange": exchange,
                "sector": mapped_sector,
                "industry": yf_industry or yf_sector or mapped_sector,
                "sub_industry": yf_industry or yf_sector or mapped_sector,
                "market_cap_bucket": "large" if exchange == "NSE" else "mid",
                "resilience_band": "medium",
                "tags": [exchange.lower()],
                "isin": None,
                "source": "live_yahoo",
            }
        return list(dedup.values())

    def _screen_top_indian_sync(self, size: int = 50) -> List[Dict[str, Any]]:
        """Fetches top Indian equities live via Yahoo Finance EquityQuery screener (region='in')."""
        try:
            import yfinance as yf
            eq = yf.EquityQuery("eq", ["region", "in"])
            res = yf.screen(eq, size=size, sortField="intradaymarketcap", sortAsc=False)
            quotes = (res or {}).get("quotes") or []
        except Exception as exc:
            logger.warning("Yahoo Finance Indian market screener failed: %s", exc)
            return []

        results: List[Dict[str, Any]] = []
        seen = set()
        for q in quotes:
            sym = str(q.get("symbol") or "").strip().upper()
            if not (sym.endswith(".NS") or sym.endswith(".BO")):
                continue
            base = clean_base_symbol(sym)
            if not base or base in seen:
                continue
            seen.add(base)
            exchange = "NSE" if sym.endswith(".NS") else "BSE"
            yf_sector = q.get("sectorDisp") or q.get("sector") or ""
            yf_industry = q.get("industryDisp") or q.get("industry") or ""
            mapped_sector = map_yf_sector_to_indian_taxonomy(yf_sector, yf_industry)
            name = str(q.get("longName") or q.get("shortName") or base).strip()
            cap_bucket = _market_cap_to_bucket(q.get("marketCap"))
            results.append({
                "symbol": base,
                "yf_symbol": sym,
                "name": name,
                "exchange": exchange,
                "sector": mapped_sector,
                "industry": yf_industry or yf_sector or mapped_sector,
                "sub_industry": yf_industry or yf_sector or mapped_sector,
                "market_cap": float(q.get("marketCap") or 0.0),
                "market_cap_bucket": cap_bucket,
                "resilience_band": "medium",
                "tags": [exchange.lower()],
                "isin": None,
            })
        return results

    async def bootstrap_live_universe(self, limit: int = 50, force_refresh: bool = False) -> List[UniverseCompany]:
        """
        Ensures the live Indian universe is populated from live Yahoo Finance screener
        and live NSE master directory (zero static seed data).
        """
        async with self._bootstrap_lock:
            if not force_refresh:
                cached = await list_resolved_companies(limit=limit)
                if len(cached) >= 15:
                    return [_row_to_universe_company(r, source="cached") for r in cached]

            # Fetch top Indian equities live via Yahoo Finance EquityQuery screener
            screened = await asyncio.to_thread(self._screen_top_indian_sync, limit)
            for row in screened:
                try:
                    await upsert_resolved_company(row)
                except Exception:
                    pass

            # Also kick off live NSE directory sync in the same bootstrap if empty
            await self.sync_nse_master(force=False)

            all_rows = await list_resolved_companies(limit=max(limit, 50))
            return [_row_to_universe_company(r, source="live_yahoo") for r in all_rows]

    async def resolve_company(self, symbol: str) -> Optional[UniverseCompany]:
        """
        Resolves any Indian NSE/BSE stock symbol live via SQLite cache + Yahoo Finance + NSE directory.
        """
        raw = (symbol or "").strip().upper()
        base = clean_base_symbol(raw)
        if not base:
            return None

        # 1. Fresh SQLite cache hit
        cached = await get_resolved_company(base)
        if cached:
            # Prefer exact suffix if user asked explicitly for .BO while NSE is cached only when matching
            if not raw.endswith(".BO") or cached.get("exchange") == "BSE":
                return _row_to_universe_company(cached, source="cached")

        # 2. Live Yahoo Finance ticker lookup
        live_row = await asyncio.to_thread(self._fetch_yf_ticker_sync, raw)
        nse_row = await get_nse_equity_by_symbol(base)

        if live_row:
            if nse_row:
                live_row["isin"] = nse_row.get("isin") or live_row.get("isin")
                if not live_row.get("name") or live_row["name"] == base:
                    live_row["name"] = nse_row["name"]
            try:
                await upsert_resolved_company(live_row)
            except Exception:
                pass
            return _row_to_universe_company(live_row, source="live_yahoo")

        # 3. If Yahoo Ticker info failed/rate-limited, check if NSE equity directory knows it
        if nse_row:
            fallback_row = {
                "symbol": nse_row["symbol"],
                "yf_symbol": f"{nse_row['symbol']}.NS",
                "name": nse_row["name"],
                "exchange": "NSE",
                "sector": "Capital Goods",
                "industry": "Indian Listed Equity",
                "sub_industry": "Indian Listed Equity",
                "market_cap_bucket": "mid",
                "resilience_band": "medium",
                "tags": ["nse"],
                "isin": nse_row.get("isin"),
            }
            return _row_to_universe_company(fallback_row, source="live_nse")

        return None

    async def search_indian_companies(self, query: str, limit: int = 15) -> List[UniverseCompany]:
        """
        Searches across ALL Indian NSE/BSE stocks live using:
        1. Live-resolved SQLite cache
        2. Live-synced NSE official EQUITY_L.csv directory in SQLite
        3. Live Yahoo Finance yf.Search (.NS / .BO)
        4. Direct live ticker probe if query looks like a ticker symbol
        """
        q = (query or "").strip()
        if not q:
            rows = await list_resolved_companies(limit=limit)
            return [_row_to_universe_company(r, source="cached") for r in rows]

        q_clean = clean_base_symbol(q)
        merged: Dict[str, UniverseCompany] = {}

        # Kick off NSE CSV sync on demand if stale/empty, and run Yahoo live search concurrently
        async def _nse_branch() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
            if await count_nse_equities(max_age_hours=24) == 0:
                await self.sync_nse_master(force=False)
            resolved_hits = await search_resolved_companies_db(q, limit=limit)
            nse_hits = await search_nse_equities_db(q, limit=limit)
            return resolved_hits, nse_hits

        (resolved_hits, nse_hits), yf_hits = await asyncio.gather(
            _nse_branch(),
            asyncio.to_thread(self._search_yf_sync, q, limit),
        )

        # Priority 1: Already resolved companies (full sector/cap metadata)
        for r in resolved_hits:
            merged[r["symbol"]] = _row_to_universe_company(r, source="cached")

        # Priority 2: Live Yahoo Finance search hits (have mapped Indian sector)
        for r in yf_hits:
            sym = r["symbol"]
            if sym not in merged:
                merged[sym] = _row_to_universe_company(r, source="live_yahoo")

        # Priority 3: Official NSE directory hits (every ~2,000+ NSE stock)
        for r in nse_hits:
            sym = r["symbol"]
            if sym not in merged:
                merged[sym] = UniverseCompany(
                    symbol=sym,
                    name=r["name"],
                    sector="NSE Listed Equity",
                    market_cap_bucket="mid",
                    resilience_band="medium",
                    tags=["nse"],
                    isin=r.get("isin"),
                    exchange="NSE",
                    yf_symbol=f"{sym}.NS",
                    source="live_nse",
                )
            elif r.get("isin") and not merged[sym].isin:
                merged[sym].isin = r["isin"]

        # Priority 4: If exact ticker query and still not matched (or needs direct probe), try direct resolution
        if q_clean not in merged and _TICKER_RE.match(q_clean) and len(q_clean) >= 2:
            direct = await self.resolve_company(q)
            if direct:
                merged[direct.symbol] = direct

        # Sort: exact symbol match first, then prefix matches, then others
        ordered = list(merged.values())
        ordered.sort(
            key=lambda c: (
                0 if c.symbol.upper() == q_clean else (1 if c.symbol.upper().startswith(q_clean) or c.name.upper().startswith(q.upper()) else 2),
                0 if c.source == "cached" else (1 if c.source == "live_yahoo" else 2),
                c.symbol,
            )
        )
        return ordered[:limit]


company_lookup = CompanyLookupManager()
