import asyncio
import ipaddress
import socket
import uuid
import re
from html.parser import HTMLParser
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse, urljoin
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.enums import TimeHorizon, DepthMode
from app.models.market_report import MarketReport
from app.models.event import MacroSnapshot, ParsedEvent, ChannelImpact
from app.engines.mode_a import ModeAEngine
from app.engines.event_parser import EventParser
from app.api.websocket import broadcaster
from app.data.macro import macro_manager
from app.data.universe import universe_manager
from app.data.company_lookup import company_lookup
from app.data.fundamentals import fundamentals_manager
from app.kb.kb_manager import kb_manager
from app.db import save_report

router = APIRouter()
mode_a_engine = ModeAEngine()
event_parser = EventParser(kb_mgr=kb_manager)


class MarketAnalysisRequest(BaseModel):
    event_text: str
    category: Optional[str] = "macro"
    time_horizon: Optional[str] = "short"
    depth: Optional[str] = "standard"
    synchronous: Optional[bool] = True
    parsed_event_override: Optional[ParsedEvent] = None
    channels_override: Optional[List[ChannelImpact]] = None


class EventParseRequest(BaseModel):
    event_text: str
    category: Optional[str] = "macro"
    symbol: Optional[str] = None


class FetchUrlRequest(BaseModel):
    url: str


async def _validate_public_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Please enter a valid http:// or https:// URL.")

    hostname = parsed.hostname.strip().lower()
    if hostname in ("localhost", "ip6-localhost") or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise HTTPException(status_code=400, detail="Internal or loopback URLs are not permitted.")

    try:
        addr_infos = await asyncio.to_thread(socket.getaddrinfo, hostname, None)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to resolve host '{hostname}': {exc}")

    if not addr_infos:
        raise HTTPException(status_code=400, detail=f"Host '{hostname}' did not resolve to any IP address.")

    for info in addr_infos:
        raw_ip = info[4][0].split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(raw_ip)
        except ValueError:
            raise HTTPException(status_code=400, detail="Resolved host address is invalid.")
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        ):
            raise HTTPException(status_code=400, detail="Access to private, loopback, or link-local IP addresses is blocked.")

    return parsed.geturl()


class _ArticleHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self._in_title = False
        self._in_p = False
        self._skip_depth = 0
        self.title_parts: List[str] = []
        self.paragraphs: List[str] = []
        self.meta_desc: str = ""

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style", "noscript", "nav", "footer", "header"):
            self._skip_depth += 1
        elif t == "title":
            self._in_title = True
        elif t == "p" and self._skip_depth == 0:
            self._in_p = True
        elif t == "meta":
            attr_dict = {k.lower(): (v or "") for k, v in attrs}
            if attr_dict.get("name", "").lower() in ("description", "og:description") or attr_dict.get("property", "").lower() == "og:description":
                if not self.meta_desc and attr_dict.get("content"):
                    self.meta_desc = attr_dict["content"].strip()

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style", "noscript", "nav", "footer", "header"):
            self._skip_depth = max(0, self._skip_depth - 1)
        elif t == "title":
            self._in_title = False
        elif t == "p":
            self._in_p = False

    def handle_data(self, data):
        if self._skip_depth > 0:
            return
        text = " ".join(data.split())
        if not text:
            return
        if self._in_title:
            self.title_parts.append(text)
        elif self._in_p and len(text) > 25:
            self.paragraphs.append(text)


@router.post("/analyze/parse")
async def parse_event(req: EventParseRequest):
    if not req.event_text or not req.event_text.strip():
        raise HTTPException(status_code=400, detail="event_text cannot be empty.")

    parsed_event, channels, parse_source = await event_parser.parse(
        event_text=req.event_text.strip(),
        category=req.category or "macro",
    )

    response: Dict[str, Any] = {
        "parsed_event": parsed_event.model_dump(),
        "channels": [c.model_dump() for c in channels],
        "parse_source": parse_source,
    }

    if req.symbol:
        clean_sym = req.symbol.strip().upper().replace(".NS", "").replace(".BO", "")
        comp = universe_manager.get_by_symbol(clean_sym)
        if comp is None:
            comp = await company_lookup.resolve_company(req.symbol)
            if comp is not None:
                universe_manager.upsert_company(comp)
        comp_name = comp.name if comp else clean_sym
        comp_sector = comp.sector if comp else "Capital Goods"
        sub_ind = (comp.sub_industry if comp and comp.sub_industry else "General Manufacturing")
        profile = kb_manager.build_company_exposure_profile(clean_sym, comp_name, comp_sector, sub_ind)
        fh = await fundamentals_manager.get_financial_health(clean_sym)
        profile.financial_health = fh

        intersecting = []
        untouched = []
        active_ids = {c.channel_id for c in channels if c.channel_id}
        for exp in profile.exposures:
            if exp.channel_id in active_ids:
                intersecting.append(exp.model_dump())
            else:
                untouched.append(exp.model_dump())

        response["company_profile"] = profile.model_dump()
        response["intersecting_channels"] = intersecting
        response["untouched_channels"] = untouched

    return response


@router.post("/events/fetch-url")
async def fetch_event_from_url(req: FetchUrlRequest):
    current_url = await _validate_public_url(req.url)
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; IndiaEventScanner/2.4)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
    }

    resp: Optional[httpx.Response] = None
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
            for _ in range(4):
                r = await client.get(current_url, headers=headers)
                if r.status_code in (301, 302, 303, 307, 308):
                    location = r.headers.get("location")
                    if not location:
                        raise HTTPException(status_code=502, detail="Redirect response missing Location header.")
                    current_url = await _validate_public_url(urljoin(current_url, location))
                    continue
                resp = r
                break
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Unable to fetch URL: {exc}")

    if resp is None:
        raise HTTPException(status_code=502, detail="Too many redirects while fetching URL.")

    if resp.status_code >= 400:
        raise HTTPException(
            status_code=502,
            detail=f"Target URL returned HTTP {resp.status_code}. Paste the article headline/text directly.",
        )

    ctype = (resp.headers.get("content-type") or "").lower()
    if ctype and not any(allowed in ctype for allowed in ("text/html", "application/xhtml", "text/plain")):
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported content type '{ctype.split(';')[0]}'. Please paste the article text directly.",
        )

    raw_bytes = resp.content[:2_000_000]
    encoding = resp.encoding or "utf-8"
    html_body = raw_bytes.decode(encoding, errors="replace")

    if "text/plain" in ctype:
        combined = re.sub(r"\s+", " ", html_body).strip()
        title = ""
    else:
        parser = _ArticleHTMLParser()
        parser.feed(html_body)
        title = " ".join(parser.title_parts).strip()
        body_snippet = " ".join(parser.paragraphs[:6]).strip()
        combined = " — ".join([part for part in [title, parser.meta_desc, body_snippet] if part])
        combined = re.sub(r"\s+", " ", combined).strip()

    if len(combined) < 20:
        raise HTTPException(
            status_code=422,
            detail="Could not extract readable article text from that URL (site may require JavaScript). Please paste the headline/summary directly.",
        )

    return {
        "url": current_url,
        "title": title,
        "extracted_text": combined[:2000],
    }


async def _run_mode_a_task(run_id: str, req: MarketAnalysisRequest, raise_on_error: bool = True):
    horizon_map = {
        "immediate": TimeHorizon.IMMEDIATE,
        "short": TimeHorizon.SHORT,
        "long": TimeHorizon.LONG,
    }
    depth_map = {
        "quick": DepthMode.QUICK,
        "standard": DepthMode.STANDARD,
        "deep": DepthMode.DEEP,
    }

    async def callback(step_data: Dict[str, Any]):
        state = await broadcaster.get_run_state(run_id)
        if state and state.get("status") == "cancelled":
            raise asyncio.CancelledError("Run cancelled by user")
        await broadcaster.broadcast(run_id, step_data)

    try:
        report = await mode_a_engine.run(
            event_text=req.event_text.strip(),
            category=req.category,
            time_horizon=horizon_map.get((req.time_horizon or "short").lower(), TimeHorizon.SHORT),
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
            report_type="market",
            title=report.title,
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


@router.post("/analyze/market")
async def analyze_market(req: MarketAnalysisRequest):
    if not req.event_text or not req.event_text.strip():
        raise HTTPException(status_code=400, detail="event_text cannot be empty.")

    run_id = f"RUN-MKT-{uuid.uuid4().hex[:8]}"
    await broadcaster.init_run(run_id)
    if req.synchronous:
        report = await _run_mode_a_task(run_id, req, raise_on_error=True)
        if report is None:
            raise HTTPException(status_code=409, detail="Run was cancelled.")
        return {
            "run_id": run_id,
            "report_id": report.id,
            "report": report,
        }
    else:
        task = asyncio.create_task(_run_mode_a_task(run_id, req, raise_on_error=False))
        await broadcaster.register_task(run_id, task)
        return {
            "run_id": run_id,
            "status": "processing",
            "message": "Analysis started in background. Stream events at /api/v1/runs/{run_id}/stream",
        }


@router.get("/macro/snapshot", response_model=MacroSnapshot)
async def get_macro_snapshot():
    return await macro_manager.get_latest_macro_snapshot()
