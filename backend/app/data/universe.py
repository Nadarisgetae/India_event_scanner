import asyncio
import json
import sqlite3
from pathlib import Path
from typing import List, Optional, Dict
from app.models.profile import UniverseCompany
from app.config import settings

# 25 Sector Taxonomy Mapping
SECTOR_TAXONOMY = {
    "Consumer Durables": ["Paints", "Tiles", "Appliances", "Jewellery"],
    "IT Services": ["IT Consulting", "Software", "BPO"],
    "Aviation": ["Airlines", "Airports"],
    "Banking": ["Private Banks", "PSU Banks"],
    "Oil & Gas": ["Integrated Oil & Gas", "Refining", "Marketing", "Petrochemicals"],
    "Oil & Gas Upstream": ["Crude Exploration", "Offshore Drilling"],
    "Oil Marketing Cos": ["Fuel Retail", "Refining"],
    "Automobile": ["Passenger Vehicles", "Commercial Vehicles", "2-Wheelers", "Auto Components"],
    "Pharmaceuticals": ["Generics", "Specialty Pharma", "APIs", "Formulations"],
    "Financial Services": ["Insurance", "NBFCs", "Housing Finance", "Broking"],
    "Consumer Staples": ["FMCG", "Packaged Food", "Personal Care", "Edible Oils"],
    "Telecom": ["Telecom Services", "Towers", "Optical Fibre"],
    "Capital Goods": ["Industrial Machinery", "Engineering", "Heavy Electricals"],
    "Cement": ["Cement", "Building Materials"],
    "Retail": ["Hypermarkets", "Fashion Retail", "E-Commerce"],
    "Internet": ["Quick Commerce", "Food Delivery", "Fintech", "Online Marketplaces"],
    "Logistics": ["Express Logistics", "Freight Forwarding", "Warehousing", "Rail Freight"],
    "Healthcare": ["Hospitals", "Diagnostics", "Pharmacy Retail"],
    "Tyres": ["Tyres & Rubber"],
    "Metals & Mining": ["Steel", "Aluminium", "Zinc", "Mining"],
    "Textiles": ["Apparel Export", "Denim", "Spinning"],
    "Real Estate": ["Residential Real Estate", "Commercial REITs"],
    "Power": ["Power Generation", "Renewable Energy", "Transmission"],
    "Chemicals": ["Specialty Chemicals", "Agrochemicals", "Fluorochemicals"],
    "Defence": ["Aerospace", "Shipbuilding", "Defence Electronics"]
}

class UniverseManager:
    def __init__(self):
        self._universe: List[UniverseCompany] = []
        self._load_cached_live_universe()

    def _load_cached_live_universe(self):
        """Loads previously fetched live Indian equities from local SQLite (no static/mock seed data)."""
        db_path = Path(settings.SQLITE_PATH)
        if not db_path.exists():
            return
        try:
            with sqlite3.connect(str(db_path), timeout=2.0) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.execute(
                    """
                    SELECT symbol, yf_symbol, name, exchange, sector, industry, sub_industry,
                           market_cap_bucket, resilience_band, tags_json, isin
                    FROM resolved_companies
                    ORDER BY market_cap DESC, symbol ASC
                    """
                )
                rows = cur.fetchall()
                loaded: List[UniverseCompany] = []
                for r in rows:
                    try:
                        tags = json.loads(r["tags_json"] or "[]")
                    except Exception:
                        tags = []
                    loaded.append(
                        UniverseCompany(
                            symbol=r["symbol"],
                            name=r["name"],
                            sector=r["sector"],
                            market_cap_bucket=r["market_cap_bucket"] or "mid",
                            resilience_band=r["resilience_band"] or "medium",
                            tags=tags,
                            isin=r["isin"],
                            industry=r["industry"],
                            sub_industry=r["sub_industry"] or r["industry"] or "",
                            exchange=r["exchange"] or "NSE",
                            yf_symbol=r["yf_symbol"] or f"{r['symbol']}.NS",
                            source="cached",
                        )
                    )
                if loaded:
                    self._universe = loaded
        except Exception:
            pass

    async def ensure_loaded(self, force_refresh: bool = False) -> List[UniverseCompany]:
        """Populates live Indian equities from NSE / Yahoo Finance if not yet loaded."""
        if self._universe and not force_refresh:
            return self._universe

        from app.data.company_lookup import company_lookup

        live_companies = await company_lookup.bootstrap_live_universe(limit=50, force_refresh=force_refresh)
        if live_companies:
            self._universe = live_companies
        else:
            self._load_cached_live_universe()
        return self._universe

    def upsert_company(self, company: UniverseCompany) -> None:
        """Adds or updates a live-resolved company in the in-memory index."""
        clean = company.symbol.upper().strip()
        for idx, existing in enumerate(self._universe):
            if existing.symbol.upper() == clean:
                self._universe[idx] = company
                return
        self._universe.append(company)

    def get_all(self) -> List[UniverseCompany]:
        if not self._universe:
            self._load_cached_live_universe()
        return self._universe

    def get_all_companies(self) -> List[UniverseCompany]:
        return self.get_all()

    def get_company(self, symbol: str) -> Optional[UniverseCompany]:
        clean = symbol.upper().replace(".NS", "").replace(".BO", "").strip()
        for c in self._universe:
            if c.symbol.upper() == clean:
                return c
        return None

    def get_by_symbol(self, symbol: str) -> Optional[UniverseCompany]:
        return self.get_company(symbol)

    def get_by_sector(self, sector: str) -> List[UniverseCompany]:
        sec_lower = sector.lower().strip()
        return [c for c in self._universe if c.sector.lower() == sec_lower]

    def search(self, query: str) -> List[UniverseCompany]:
        if not query or not query.strip():
            return self._universe
        q = query.lower().strip()
        return [
            c for c in self._universe
            if q in c.symbol.lower() or q in c.name.lower() or q in c.sector.lower()
        ]

universe_manager = UniverseManager()
