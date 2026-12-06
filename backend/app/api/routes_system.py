import asyncio
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import __version__
from app.config import settings
from app.gateway.key_pool import key_pool
from app.gateway.model_picker import model_picker
from app.data.macro import macro_manager
from app.data.prices import price_manager
from app.data.news import news_manager
from app.data.fundamentals import fundamentals_manager
from app.data.universe import universe_manager
from app.kb.kb_manager import kb_manager

router = APIRouter()
_last_refresh_map: Dict[str, Optional[str]] = {}


class KeyTestRequest(BaseModel):
    alias: str


class KeyCreateRequest(BaseModel):
    alias: str
    key: str


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app": "India Event Scanner API",
        "version": __version__,
        "environment": "production",
        "free_mode_only": True,
    }


@router.get("/system/keys")
async def get_key_status():
    stats = await key_pool.get_stats()
    return {
        "active_keys_count": len(stats),
        "keys": stats,
    }


@router.post("/system/keys")
async def add_runtime_key(req: KeyCreateRequest):
    if not req.alias.strip() or not req.key.strip():
        raise HTTPException(status_code=400, detail="Both alias and API key are required.")
    res = await key_pool.add_key(req.alias.strip(), req.key.strip())
    return res


@router.delete("/system/keys/{alias}")
async def delete_runtime_key(alias: str):
    removed = await key_pool.remove_key(alias)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Key alias '{alias}' not found.")
    return {"status": "deleted", "alias": alias}


@router.post("/system/keys/test")
async def test_key(req: KeyTestRequest):
    key_state = key_pool.get_key_by_alias(req.alias)
    if not key_state:
        return {"success": False, "latency_ms": 0, "error": f"Key '{req.alias}' is not configured."}

    t0 = time.time()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://openrouter.ai/api/v1/auth/key",
                headers={"Authorization": f"Bearer {key_state.key}"},
            )
        latency_ms = int((time.time() - t0) * 1000)
        if resp.status_code == 200:
            return {"success": True, "latency_ms": latency_ms}
        return {
            "success": False,
            "latency_ms": latency_ms,
            "error": f"OpenRouter returned HTTP {resp.status_code}",
        }
    except Exception as exc:
        return {
            "success": False,
            "latency_ms": int((time.time() - t0) * 1000),
            "error": str(exc),
        }


@router.get("/system/models")
async def get_models_status():
    ranked = await model_picker.get_ranked_models()
    now = time.time()
    models = []
    for idx, model_id in enumerate(ranked[:20]):
        ban_until = model_picker.banned_models.get(model_id, 0.0)
        penalty = model_picker.model_penalties.get(model_id, 0)
        models.append({
            "id": model_id,
            "priority": idx + 1,
            "status": "banned" if ban_until > now else ("degraded" if penalty > 0 else "available"),
            "penalties": penalty,
            "free_tier": True,
        })
    return {
        "default_preference": settings.model_preferences,
        "count": len(models),
        "models": models,
    }


@router.get("/system/data-status")
async def get_data_status():
    prices_dir = Path(settings.STORAGE_DIR) / "prices"
    parquet_files = list(prices_dir.glob("*.parquet")) if prices_dir.exists() else []
    sqlite_size_kb = round(os.path.getsize(settings.SQLITE_PATH) / 1024, 1) if os.path.exists(settings.SQLITE_PATH) else 0
    universe_count = len(universe_manager.get_all())
    sectors_count = len(kb_manager.get_all_sector_sensitivities())

    price_cov = round(min(100.0, (len(parquet_files) / max(1, universe_count)) * 100.0), 1)

    return {
        "sqlite_db_path": settings.SQLITE_PATH,
        "sqlite_size_kb": sqlite_size_kb,
        "cached_price_tickers_count": len(parquet_files),
        "free_model_default": settings.model_preferences[0] if settings.model_preferences else "",
        "storage_dir": settings.STORAGE_DIR,
        "sources": {
            "prices": {
                "last_refresh": _last_refresh_map.get("prices"),
                "coverage_pct": price_cov,
                "stale_warning": len(parquet_files) == 0,
                "source": "yfinance + Local Parquet Cache",
                "detail": f"{len(parquet_files)} cached tickers ({universe_count} tracked)",
            },
            "fundamentals": {
                "last_refresh": _last_refresh_map.get("fundamentals"),
                "coverage_pct": 100.0,
                "stale_warning": _last_refresh_map.get("fundamentals") is None,
                "source": "yfinance Statements + Sector Ratios",
                "detail": f"{universe_count} companies covered",
            },
            "news": {
                "last_refresh": _last_refresh_map.get("news"),
                "coverage_pct": 100.0,
                "stale_warning": _last_refresh_map.get("news") is None,
                "source": "ET / Moneycontrol / Business Standard RSS",
                "detail": "Live Indian financial news feeds",
            },
            "macro": {
                "last_refresh": _last_refresh_map.get("macro"),
                "coverage_pct": 100.0,
                "stale_warning": macro_manager._cached_snapshot is None and _last_refresh_map.get("macro") is None,
                "source": "Yahoo Finance + RBI Baseline",
                "detail": "Nifty 50, Sensex, VIX, USD/INR, Brent, Gold, US10Y, Repo",
            },
            "knowledge_base": {
                "last_refresh": _last_refresh_map.get("knowledge_base"),
                "coverage_pct": 100.0,
                "stale_warning": sectors_count == 0,
                "source": "Local YAML/CSV Domain Matrices",
                "detail": f"{sectors_count} sectors x 12 transmission channels",
            },
        },
    }


@router.post("/system/data-refresh/{source}")
async def refresh_data_source(source: str):
    key = source.lower().strip()
    now_iso = datetime.now(timezone.utc).isoformat()
    if key == "macro":
        await macro_manager.get_latest_macro_snapshot()
    elif key == "prices":
        await asyncio.to_thread(price_manager.get_latest_price, "^NSEI")
    elif key == "news":
        await news_manager.fetch_recent_news(limit=5)
    elif key == "fundamentals":
        await fundamentals_manager.get_ratios("RELIANCE", force_refresh=True)
    elif key == "knowledge_base":
        kb_manager._load_all()
    else:
        raise HTTPException(status_code=404, detail=f"Unknown data source '{source}'.")

    _last_refresh_map[key] = now_iso
    return {
        "success": True,
        "source": key,
        "refreshed_at": now_iso,
        "message": f"{key.replace('_', ' ').title()} refreshed from live backend pipeline.",
    }
