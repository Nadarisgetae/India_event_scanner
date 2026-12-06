import json
import re
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from app.db import get_reports, get_report_by_id, delete_report
from app.reports.pdf_generator import render_report_printable_html

router = APIRouter()


def _parse_report_data(rep: dict, report_id: str) -> dict:
    try:
        return json.loads(rep["data_json"])
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Stored report '{report_id}' has invalid JSON payload: {exc}",
        )


@router.get("/reports")
async def list_saved_reports(limit: int = Query(50, ge=1, le=200)):
    reports = await get_reports(limit=limit)
    return {
        "count": len(reports),
        "reports": reports
    }


@router.get("/reports/{report_id}")
async def fetch_report(report_id: str):
    rep = await get_report_by_id(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")
    data = _parse_report_data(rep, report_id)
    return {
        "id": rep["id"],
        "type": rep["type"],
        "title": rep["title"],
        "symbol": rep.get("symbol"),
        "depth": rep["depth"],
        "created_at": rep["created_at"],
        "data": data
    }


@router.delete("/reports/{report_id}")
async def remove_report(report_id: str):
    deleted = await delete_report(report_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")
    return {"status": "deleted", "report_id": report_id}


@router.get("/reports/{report_id}/export-html", response_class=HTMLResponse)
async def export_report_html(report_id: str, auto_print: bool = False):
    rep = await get_report_by_id(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")
    data = _parse_report_data(rep, report_id)
    html_content = render_report_printable_html(data, auto_print=auto_print)
    return HTMLResponse(content=html_content)


@router.get("/reports/{report_id}/pdf", response_class=HTMLResponse)
async def export_report_pdf(report_id: str):
    rep = await get_report_by_id(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"Report {report_id} not found.")
    data = _parse_report_data(rep, report_id)
    html_content = render_report_printable_html(data, auto_print=True)
    safe_id = re.sub(r"[^A-Za-z0-9._-]", "_", report_id)
    return HTMLResponse(
        content=html_content,
        headers={"Content-Disposition": f'inline; filename="India-Event-Impact-{safe_id}.html"'}
    )
