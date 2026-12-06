from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.data.universe import universe_manager
from app.data.company_lookup import company_lookup
from app.kb.kb_manager import kb_manager

router = APIRouter()


class ResolveCompanyRequest(BaseModel):
    symbol: str

@router.get("/universe")
async def get_universe(search: Optional[str] = None):
    await universe_manager.ensure_loaded()
    companies = universe_manager.search(search) if search else universe_manager.get_all()
    return {
        "count": len(companies),
        "companies": [c.model_dump() for c in companies]
    }


@router.get("/companies/search")
async def search_indian_companies(q: str = "", limit: int = 15):
    query = (q or "").strip()
    if not query:
        await universe_manager.ensure_loaded()
        companies = universe_manager.get_all()[:limit]
        return {
            "count": len(companies),
            "companies": [c.model_dump() for c in companies],
        }
    companies = await company_lookup.search_indian_companies(query, limit=limit)
    return {
        "count": len(companies),
        "companies": [c.model_dump() for c in companies],
    }


@router.get("/companies/resolve")
async def resolve_company_get(symbol: str):
    comp = await company_lookup.resolve_company(symbol)
    if not comp:
        raise HTTPException(status_code=404, detail=f"Could not resolve Indian equity for '{symbol}'.")
    universe_manager.upsert_company(comp)
    return {"company": comp.model_dump()}


@router.post("/companies/resolve")
async def resolve_company_post(req: ResolveCompanyRequest):
    comp = await company_lookup.resolve_company(req.symbol)
    if not comp:
        raise HTTPException(status_code=404, detail=f"Could not resolve Indian equity for '{req.symbol}'.")
    universe_manager.upsert_company(comp)
    return {"company": comp.model_dump()}

@router.get("/sectors")
async def get_sectors():
    matrix = kb_manager.get_all_sector_sensitivities()
    return {
        "count": len(matrix),
        "sectors": list(matrix.keys())
    }

@router.get("/sectors/matrix")
async def get_sector_matrix():
    return {
        "matrix": kb_manager.get_all_sector_sensitivities()
    }

@router.get("/channels")
async def get_transmission_channels():
    return {
        "channels": kb_manager.get_channels()
    }

@router.get("/levers")
async def get_strategic_levers(strategy: Optional[str] = None):
    return {
        "levers": kb_manager.get_levers(strategy_type=strategy)
    }

@router.get("/past-events")
async def get_past_events(category: Optional[str] = None):
    events = kb_manager.get_past_events(category=category)
    return {
        "count": len(events),
        "events": events
    }

@router.get("/companies/{symbol}/profile")
async def get_company_profile(symbol: str):
    clean = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
    comp = universe_manager.get_by_symbol(clean)
    if comp is None:
        comp = await company_lookup.resolve_company(symbol)
        if comp is not None:
            universe_manager.upsert_company(comp)
    name = comp.name if comp else clean
    sector = comp.sector if comp else "Capital Goods"
    sub_industry = comp.sub_industry if comp and comp.sub_industry else "Manufacturing"

    profile = kb_manager.build_company_exposure_profile(
        symbol=clean,
        name=name,
        sector=sector,
        sub_industry=sub_industry
    )
    return profile.model_dump()
