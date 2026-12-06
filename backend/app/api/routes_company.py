import asyncio
import uuid
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.enums import DepthMode
from app.models.event import ParsedEvent, ChannelImpact
from app.engines.mode_b import ModeBEngine
from app.api.websocket import broadcaster
from app.data.fundamentals import fundamentals_manager
from app.enrichment.resilience import calculate_resilience_breakdown
from app.db import save_report

router = APIRouter()
mode_b_engine = ModeBEngine()


def _clean_symbol(symbol: str) -> str:
    return (symbol or "").strip().upper().replace(".NS", "").replace(".BO", "")


class CompanyAnalysisRequest(BaseModel):
    symbol: str
    event_text: str
    category: Optional[str] = "macro"
    depth: Optional[str] = "standard"
    synchronous: Optional[bool] = True
    parsed_event_override: Optional[ParsedEvent] = None
    channels_override: Optional[List[ChannelImpact]] = None


async def _run_mode_b_task(run_id: str, req: CompanyAnalysisRequest, raise_on_error: bool = True):
    depth_map = {
        "quick": DepthMode.QUICK,
        "standard": DepthMode.STANDARD,
        "deep": DepthMode.DEEP,
    }
    clean_sym = _clean_symbol(req.symbol)

    async def callback(step_data: Dict[str, Any]):
        state = await broadcaster.get_run_state(run_id)
        if state and state.get("status") == "cancelled":
            raise asyncio.CancelledError("Run cancelled by user")
        await broadcaster.broadcast(run_id, step_data)

    try:
        report = await mode_b_engine.run(
            symbol=clean_sym,
            event_text=req.event_text.strip(),
            category=req.category,
            depth=depth_map.get((req.depth or "standard").lower(), DepthMode.STANDARD),
            stream_callback=callback,
            parsed_event_override=req.parsed_event_override,
            channels_override=req.channels_override,
        )

        state = await broadcaster.get_run_state(run_id)
        if state and state.get("status") == "cancelled":
            return None

        await save_report(
            report_id=report.id,
            report_type="company",
            title=f"Company Strategy: {clean_sym} - {report.event.title}",
            symbol=clean_sym,
            data_json=report.model_dump_json(),
            depth=req.depth or "standard",
        )

        await broadcaster.broadcast(run_id, {
            "step_id": "COMPLETE",
            "status": "completed",
            "report_id": report.id,
            "report": report.model_dump(),
        })
        return report
    except asyncio.CancelledError:
        await broadcaster.broadcast(run_id, {
            "step_id": "CANCELLED",
            "status": "cancelled",
            "summary": "Analysis stopped by user.",
        })
        return None
    except Exception as exc:
        await broadcaster.broadcast(run_id, {
            "step_id": "ERROR",
            "status": "error",
            "summary": str(exc),
        })
        if raise_on_error:
            raise
        return None


@router.post("/analyze/company")
async def analyze_company(req: CompanyAnalysisRequest):
    if not _clean_symbol(req.symbol):
        raise HTTPException(status_code=400, detail="symbol cannot be empty.")
    if not req.event_text or not req.event_text.strip():
        raise HTTPException(status_code=400, detail="event_text cannot be empty.")

    run_id = f"RUN-CO-{uuid.uuid4().hex[:8]}"
    await broadcaster.init_run(run_id)
    if req.synchronous:
        report = await _run_mode_b_task(run_id, req, raise_on_error=True)
        if report is None:
            raise HTTPException(status_code=409, detail="Run was cancelled.")
        return {
            "run_id": run_id,
            "report_id": report.id,
            "report": report,
        }
    else:
        task = asyncio.create_task(_run_mode_b_task(run_id, req, raise_on_error=False))
        await broadcaster.register_task(run_id, task)
        return {
            "run_id": run_id,
            "status": "processing",
            "message": "Company strategy deep-dive started. Stream events at /api/v1/runs/{run_id}/stream",
        }


@router.get("/companies/{symbol}/ratios")
async def get_company_ratios(symbol: str):
    clean = _clean_symbol(symbol)
    fh = await fundamentals_manager.get_financial_health(clean)
    breakdown = calculate_resilience_breakdown(fh)
    return {
        "symbol": clean,
        "financial_health": fh.model_dump(),
        "resilience_breakdown": breakdown,
    }
