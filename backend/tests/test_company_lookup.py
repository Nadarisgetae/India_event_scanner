import pytest
from fastapi.testclient import TestClient

from app.data.company_lookup import (
    CompanyLookupManager,
    clean_base_symbol,
    map_yf_sector_to_indian_taxonomy,
)
from app.db import (
    get_resolved_company,
    search_nse_equities_db,
    upsert_nse_equities,
    upsert_resolved_company,
)
from app.main import app


def test_clean_base_symbol():
    assert clean_base_symbol("trent.ns") == "TRENT"
    assert clean_base_symbol(" 500325.bo ") == "500325"
    assert clean_base_symbol("hal") == "HAL"


def test_map_yf_sector_to_indian_taxonomy():
    assert map_yf_sector_to_indian_taxonomy("Industrials", "Aerospace & Defense") == "Defence"
    assert map_yf_sector_to_indian_taxonomy("Financial Services", "Banks - Regional") == "Banking"
    assert map_yf_sector_to_indian_taxonomy("Basic Materials", "Specialty Chemicals") == "Chemicals"
    assert map_yf_sector_to_indian_taxonomy("Consumer Cyclical", "Auto Manufacturers") == "Automobile"
    assert map_yf_sector_to_indian_taxonomy("Industrials", "Airlines") == "Aviation"
    assert map_yf_sector_to_indian_taxonomy("Communication Services", "Internet Content & Information") == "Internet"
    assert map_yf_sector_to_indian_taxonomy("Consumer Cyclical", "Department Stores") == "Retail"
    assert map_yf_sector_to_indian_taxonomy("Basic Materials", "Building Materials") == "Cement"
    assert map_yf_sector_to_indian_taxonomy("Basic Materials", "Steel") == "Metals & Mining"
    assert map_yf_sector_to_indian_taxonomy("Healthcare", "Drug Manufacturers - Specialty & Generic") == "Pharmaceuticals"
    assert map_yf_sector_to_indian_taxonomy("Energy", "Oil & Gas Refining & Marketing") == "Oil Marketing Cos"
    assert map_yf_sector_to_indian_taxonomy("Technology", "Information Technology Services") == "IT Services"


@pytest.mark.asyncio
async def test_sqlite_nse_and_resolved_company_cache_roundtrip():
    await upsert_nse_equities([
        {"symbol": "TRENT", "name": "Trent Limited", "isin": "INE849A01020", "series": "EQ"},
        {"symbol": "HAL", "name": "Hindustan Aeronautics Limited", "isin": "INE066F01020", "series": "EQ"},
    ])
    hits = await search_nse_equities_db("Trent", limit=5)
    assert any(h["symbol"] == "TRENT" for h in hits)

    await upsert_resolved_company({
        "symbol": "HAL",
        "yf_symbol": "HAL.NS",
        "name": "Hindustan Aeronautics Limited",
        "exchange": "NSE",
        "sector": "Defence",
        "industry": "Aerospace & Defense",
        "sub_industry": "Aerospace & Defense",
        "market_cap_bucket": "large",
        "resilience_band": "high",
        "tags": ["aerospace_defense", "nse"],
        "isin": "INE066F01020",
    })
    cached = await get_resolved_company("HAL")
    assert cached is not None
    assert cached["sector"] == "Defence"
    assert cached["yf_symbol"] == "HAL.NS"

    mgr = CompanyLookupManager()
    resolved = await mgr.resolve_company("HAL")
    assert resolved is not None
    assert resolved.symbol == "HAL"
    assert resolved.sector == "Defence"

    client = TestClient(app)
    r_search = client.get("/api/v1/companies/search?q=HAL")
    assert r_search.status_code == 200
    assert any(c["symbol"] == "HAL" for c in r_search.json()["companies"])

    r_res = client.get("/api/v1/companies/resolve?symbol=HAL")
    assert r_res.status_code == 200
    assert r_res.json()["company"]["sector"] == "Defence"
