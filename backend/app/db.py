import json
import aiosqlite
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional
from app.config import settings


@asynccontextmanager
async def _connect(row_factory=None):
    db_path = Path(settings.SQLITE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(str(db_path)) as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA busy_timeout=5000;")
        if row_factory is not None:
            db.row_factory = row_factory
        yield db


async def init_db():
    """Initializes the SQLite database schema if not present."""
    async with _connect() as db:
        # 1. LLM Prompt Cache
        await db.execute("""
            CREATE TABLE IF NOT EXISTS llm_cache (
                cache_key TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                prompt TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Key Usage & Cooldown Tracker
        await db.execute("""
            CREATE TABLE IF NOT EXISTS key_stats (
                alias TEXT PRIMARY KEY,
                day TEXT NOT NULL,
                used_today INTEGER DEFAULT 0,
                cooldown_until REAL DEFAULT 0.0,
                is_dead INTEGER DEFAULT 0,
                last_error TEXT,
                exhausted_day TEXT DEFAULT ''
            )
        """)
        try:
            await db.execute("ALTER TABLE key_stats ADD COLUMN exhausted_day TEXT DEFAULT ''")
        except Exception:
            pass

        # 3. Saved Reports Table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS saved_reports (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                symbol TEXT,
                data_json TEXT NOT NULL,
                depth TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 4. News Feed Archive
        await db.execute("""
            CREATE TABLE IF NOT EXISTS news_feed (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                summary TEXT,
                published_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 5. Company Fundamentals Snapshot
        await db.execute("""
            CREATE TABLE IF NOT EXISTS fundamentals (
                symbol TEXT PRIMARY KEY,
                ratios_json TEXT NOT NULL,
                resilience_score REAL NOT NULL,
                resilience_band TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 6. Live NSE Equity Directory Cache (populated dynamically from NSE India)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS nse_equities (
                symbol TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                isin TEXT,
                series TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 7. Dynamically Resolved Indian Equities Cache (populated from live Yahoo Finance / NSE)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS resolved_companies (
                symbol TEXT PRIMARY KEY,
                yf_symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                exchange TEXT DEFAULT 'NSE',
                sector TEXT NOT NULL,
                industry TEXT,
                sub_industry TEXT,
                market_cap REAL DEFAULT 0,
                market_cap_bucket TEXT DEFAULT 'mid',
                resilience_band TEXT DEFAULT 'medium',
                tags_json TEXT DEFAULT '[]',
                isin TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        try:
            await db.execute("ALTER TABLE resolved_companies ADD COLUMN market_cap REAL DEFAULT 0")
        except Exception:
            pass

        await db.commit()

async def get_db():
    """Async database connection context manager."""
    async with _connect(row_factory=aiosqlite.Row) as db:
        yield db

async def save_report(report_id: str, report_type: str, title: str, data_json: str, depth: str = "standard", symbol: str = None):
    async with _connect() as db:
        await db.execute("""
            INSERT INTO saved_reports (id, type, title, symbol, data_json, depth)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                symbol=excluded.symbol,
                data_json=excluded.data_json,
                depth=excluded.depth
        """, (report_id, report_type, title, symbol, data_json, depth))
        await db.commit()

async def get_reports(limit: int = 50):
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute("""
            SELECT id, type, title, symbol, depth, created_at
            FROM saved_reports
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

async def get_report_by_id(report_id: str):
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute("SELECT * FROM saved_reports WHERE id = ?", (report_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

async def delete_report(report_id: str) -> bool:
    async with _connect() as db:
        cursor = await db.execute("DELETE FROM saved_reports WHERE id = ?", (report_id,))
        await db.commit()
        return cursor.rowcount > 0

async def cleanup_old_cache(days: int = 7):
    """Deletes cached LLM prompt responses older than specified days."""
    async with _connect() as db:
        await db.execute("""
            DELETE FROM llm_cache
            WHERE created_at < datetime('now', '-' || ? || ' days')
        """, (days,))
        await db.commit()


async def upsert_nse_equities(rows: List[Dict[str, str]]) -> int:
    """Bulk-upserts live-fetched NSE equity directory rows into SQLite."""
    if not rows:
        return 0
    async with _connect() as db:
        await db.executemany(
            """
            INSERT INTO nse_equities (symbol, name, isin, series, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(symbol) DO UPDATE SET
                name=excluded.name,
                isin=excluded.isin,
                series=excluded.series,
                updated_at=CURRENT_TIMESTAMP
            """,
            [(r["symbol"], r["name"], r.get("isin"), r.get("series")) for r in rows],
        )
        await db.commit()
    return len(rows)


async def count_nse_equities(max_age_hours: int = 24) -> int:
    """Returns count of NSE equities updated within max_age_hours (0 if stale/empty)."""
    async with _connect() as db:
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM nse_equities
            WHERE updated_at >= datetime('now', '-' || ? || ' hours')
            """,
            (max_age_hours,),
        )
        row = await cursor.fetchone()
        return int(row[0]) if row else 0


async def search_nse_equities_db(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Searches cached NSE equity directory by symbol or company name."""
    q = (query or "").strip()
    if not q:
        return []
    like_any = f"%{q}%"
    like_prefix = f"{q}%"
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute(
            """
            SELECT symbol, name, isin, series
            FROM nse_equities
            WHERE UPPER(symbol) LIKE UPPER(?) OR UPPER(name) LIKE UPPER(?)
            ORDER BY
                CASE WHEN UPPER(symbol) = UPPER(?) THEN 0
                     WHEN UPPER(symbol) LIKE UPPER(?) THEN 1
                     WHEN UPPER(name) LIKE UPPER(?) THEN 2
                     ELSE 3 END,
                symbol ASC
            LIMIT ?
            """,
            (like_any, like_any, q, like_prefix, like_prefix, limit),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_nse_equity_by_symbol(symbol: str) -> Optional[Dict[str, Any]]:
    clean = (symbol or "").strip().upper().replace(".NS", "").replace(".BO", "")
    if not clean:
        return None
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute(
            "SELECT symbol, name, isin, series FROM nse_equities WHERE symbol = ?",
            (clean,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def upsert_resolved_company(company: Dict[str, Any]) -> None:
    """Persists a live-resolved Indian equity into SQLite."""
    tags_json = json.dumps(company.get("tags") or [])
    async with _connect() as db:
        await db.execute(
            """
            INSERT INTO resolved_companies (
                symbol, yf_symbol, name, exchange, sector, industry,
                sub_industry, market_cap, market_cap_bucket, resilience_band, tags_json, isin, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(symbol) DO UPDATE SET
                yf_symbol=excluded.yf_symbol,
                name=excluded.name,
                exchange=excluded.exchange,
                sector=excluded.sector,
                industry=excluded.industry,
                sub_industry=excluded.sub_industry,
                market_cap=CASE WHEN excluded.market_cap > 0 THEN excluded.market_cap ELSE resolved_companies.market_cap END,
                market_cap_bucket=excluded.market_cap_bucket,
                resilience_band=excluded.resilience_band,
                tags_json=excluded.tags_json,
                isin=excluded.isin,
                updated_at=CURRENT_TIMESTAMP
            """,
            (
                company["symbol"],
                company.get("yf_symbol") or f"{company['symbol']}.NS",
                company["name"],
                company.get("exchange") or "NSE",
                company["sector"],
                company.get("industry"),
                company.get("sub_industry"),
                float(company.get("market_cap") or 0.0),
                company.get("market_cap_bucket") or "mid",
                company.get("resilience_band") or "medium",
                tags_json,
                company.get("isin"),
            ),
        )
        await db.commit()


async def get_resolved_company(symbol: str, max_age_hours: int = 168) -> Optional[Dict[str, Any]]:
    clean = (symbol or "").strip().upper().replace(".NS", "").replace(".BO", "")
    if not clean:
        return None
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute(
            """
            SELECT symbol, yf_symbol, name, exchange, sector, industry, sub_industry,
                   market_cap_bucket, resilience_band, tags_json, isin, updated_at
            FROM resolved_companies
            WHERE symbol = ?
              AND updated_at >= datetime('now', '-' || ? || ' hours')
            """,
            (clean, max_age_hours),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
        except Exception:
            d["tags"] = []
        return d


async def list_resolved_companies(limit: int = 100) -> List[Dict[str, Any]]:
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute(
            """
            SELECT symbol, yf_symbol, name, exchange, sector, industry, sub_industry,
                   market_cap, market_cap_bucket, resilience_band, tags_json, isin, updated_at
            FROM resolved_companies
            ORDER BY market_cap DESC, symbol ASC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cursor.fetchall()
        out = []
        for row in rows:
            d = dict(row)
            try:
                d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
            except Exception:
                d["tags"] = []
            out.append(d)
        return out


async def search_resolved_companies_db(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    q = (query or "").strip()
    if not q:
        return await list_resolved_companies(limit=limit)
    like_any = f"%{q}%"
    async with _connect(row_factory=aiosqlite.Row) as db:
        cursor = await db.execute(
            """
            SELECT symbol, yf_symbol, name, exchange, sector, industry, sub_industry,
                   market_cap_bucket, resilience_band, tags_json, isin, updated_at
            FROM resolved_companies
            WHERE UPPER(symbol) LIKE UPPER(?) OR UPPER(name) LIKE UPPER(?) OR UPPER(sector) LIKE UPPER(?)
            ORDER BY symbol ASC
            LIMIT ?
            """,
            (like_any, like_any, like_any, limit),
        )
        rows = await cursor.fetchall()
        out = []
        for row in rows:
            d = dict(row)
            try:
                d["tags"] = json.loads(d.pop("tags_json", "[]") or "[]")
            except Exception:
                d["tags"] = []
            out.append(d)
        return out
