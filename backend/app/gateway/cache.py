import hashlib
import json
from typing import Optional, Any
import aiosqlite
from app.config import settings

def compute_cache_key(messages: list, schema_name: Optional[str] = None, temperature: Optional[float] = None) -> str:
    """Computes a deterministic SHA-256 hash for LLM prompt caching."""
    payload = {"m": messages, "s": schema_name or ""}
    if temperature is not None:
        payload["t"] = round(float(temperature), 3)
    serialized = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

async def get_cached_response(cache_key: str) -> Optional[str]:
    """Retrieves cached response from SQLite if present and within 7-day TTL."""
    try:
        async with aiosqlite.connect(settings.SQLITE_PATH) as db:
            cursor = await db.execute(
                "SELECT response_json FROM llm_cache WHERE cache_key = ? AND created_at >= datetime('now', '-7 days')",
                (cache_key,),
            )
            row = await cursor.fetchone()
            if row:
                return row[0]
    except Exception:
        pass
    return None

async def put_cached_response(cache_key: str, model: str, prompt: str, response_json: str):
    """Caches response in SQLite."""
    try:
        async with aiosqlite.connect(settings.SQLITE_PATH) as db:
            await db.execute("""
                INSERT INTO llm_cache (cache_key, model, prompt, response_json, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(cache_key) DO UPDATE SET
                    response_json=excluded.response_json,
                    model=excluded.model,
                    created_at=CURRENT_TIMESTAMP
            """, (cache_key, model, prompt[:500], response_json))
            await db.commit()
    except Exception:
        pass
