import aiosqlite
from contextlib import asynccontextmanager
from pathlib import Path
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
