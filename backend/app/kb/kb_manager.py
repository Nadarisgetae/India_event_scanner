import csv
import re
import yaml
from pathlib import Path
from typing import List, Dict, Any, Optional

from app.models.profile import CompanyExposureProfile, TransmissionExposure, FinancialHealth
from app.models.enums import Direction, SpeedOfTransmission, DirectnessOfImpact

_SECTOR_ALIASES: Dict[str, str] = {
    "automobile": "Auto OEMs",
    "auto": "Auto OEMs",
    "consumer durables": "Paints",
    "oil & gas": "Oil & Gas Upstream",
    "industrial": "Capital Goods",
    "industrials": "Capital Goods",
    "general": "Capital Goods",
    "diversified": "Capital Goods",
}

_EVENT_TYPE_TO_CSV: Dict[str, set] = {
    "commodity_shock": {"macro", "supply_chain", "geopolitical"},
    "monetary_policy": {"monetary", "macro"},
    "policy_change": {"fiscal", "regulatory", "political"},
    "trade_action": {"trade", "geopolitical", "fiscal"},
    "geopolitical": {"geopolitical", "supply_chain"},
    "other": {"corporate", "health", "political", "regulatory", "macro"},
}

_STOPWORDS = {
    "with", "from", "into", "over", "amid", "after", "that", "this", "have", "will",
    "their", "about", "under", "across", "india", "indian", "equity", "equities", "market",
}


class KBManager:
    """
    Manages Knowledge Base resources:
    - 12 Macro Transmission Channels (channels.yaml)
    - 25-Sector Sensitivity Prior Matrix (sector_matrix.csv)
    - Strategic Response Levers (lever_library.yaml)
    - 40 Historical Indian Macro Events (past_events.csv)
    """

    def __init__(self, kb_dir: Optional[Path] = None):
        self.kb_dir = kb_dir or Path(__file__).resolve().parent
        self._channels: List[Dict[str, Any]] = []
        self._sector_matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._defend_levers: List[Dict[str, Any]] = []
        self._capitalize_levers: List[Dict[str, Any]] = []
        self._past_events: List[Dict[str, Any]] = []

        self._load_all()

    def _load_all(self):
        self._load_channels()
        self._load_sector_matrix()
        self._load_levers()
        self._load_past_events()

    def _load_channels(self):
        self._channels = []
        ch_file = self.kb_dir / "channels.yaml"
        if ch_file.exists():
            with open(ch_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                self._channels = data.get("channels", [])

    def _load_sector_matrix(self):
        self._sector_matrix = {}
        sm_file = self.kb_dir / "sector_matrix.csv"
        if sm_file.exists():
            with open(sm_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    sec = (row.get("sector") or "").strip()
                    ch = (row.get("channel") or "").strip()
                    if not sec or not ch:
                        continue
                    try:
                        sens = float((row.get("sensitivity") or "0").strip())
                    except ValueError:
                        sens = 0.0
                    reasoning = (row.get("reasoning") or "").strip()

                    if sec not in self._sector_matrix:
                        self._sector_matrix[sec] = {}
                    self._sector_matrix[sec][ch] = {
                        "sensitivity": sens,
                        "reasoning": reasoning,
                    }

    def _load_levers(self):
        self._defend_levers = []
        self._capitalize_levers = []
        lv_file = self.kb_dir / "lever_library.yaml"
        if lv_file.exists():
            with open(lv_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                self._defend_levers = data.get("defend_levers", [])
                self._capitalize_levers = data.get("capitalize_levers", [])

    def _load_past_events(self):
        self._past_events = []
        pe_file = self.kb_dir / "past_events.csv"
        if pe_file.exists():
            with open(pe_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self._past_events.append({
                        "date": (row.get("date") or "").strip(),
                        "title": (row.get("title") or "").strip(),
                        "event_type": (row.get("event_type") or "").strip(),
                        "magnitude": (row.get("magnitude") or "").strip(),
                        "benchmark_outcome": (row.get("benchmark_outcome") or "").strip(),
                    })

    # Query APIs
    def get_channels(self) -> List[Dict[str, Any]]:
        return self._channels

    def get_channel_by_id(self, channel_id: str) -> Optional[Dict[str, Any]]:
        target = (channel_id or "").strip().lower()
        for ch in self._channels:
            if (ch.get("id") or "").lower() == target:
                return ch
        return None

    def resolve_sector_name(self, sector: str) -> str:
        raw = (sector or "").strip()
        if raw in self._sector_matrix:
            return raw
        for s_name in self._sector_matrix:
            if s_name.lower() == raw.lower():
                return s_name
        alias = _SECTOR_ALIASES.get(raw.lower())
        if alias and alias in self._sector_matrix:
            return alias
        return raw

    def get_sector_sensitivities(self, sector: str) -> Dict[str, Dict[str, Any]]:
        resolved = self.resolve_sector_name(sector)
        return self._sector_matrix.get(resolved, {})

    def get_all_sector_sensitivities(self) -> Dict[str, Dict[str, Dict[str, Any]]]:
        return self._sector_matrix

    def get_past_events(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        if not category:
            return self._past_events
        cat_lower = category.lower()
        allowed = _EVENT_TYPE_TO_CSV.get(cat_lower)
        if allowed:
            return [e for e in self._past_events if e.get("event_type", "").lower() in allowed]
        return [e for e in self._past_events if cat_lower in e.get("event_type", "").lower()]

    def find_similar_past_events(
        self,
        event_title: str,
        event_type: Optional[str] = None,
        limit: int = 3,
    ) -> List[Dict[str, Any]]:
        """Heuristic search for historically comparable events."""
        tokens = [
            tok for tok in re.findall(r"[a-z0-9]+", (event_title or "").lower())
            if len(tok) > 3 and tok not in _STOPWORDS
        ]
        target_type = (event_type or "").lower().strip()
        csv_types = _EVENT_TYPE_TO_CSV.get(target_type, {target_type} if target_type else set())
        matched = []

        for pe in self._past_events:
            score = 0
            pe_title_tokens = set(re.findall(r"[a-z0-9]+", pe["title"].lower()))
            pe_outcome_tokens = set(re.findall(r"[a-z0-9]+", pe["benchmark_outcome"].lower()))
            pe_type = pe["event_type"].lower()

            if csv_types and pe_type in csv_types:
                score += 3
            for token in tokens:
                if token in pe_title_tokens:
                    score += 3
                elif token in pe_outcome_tokens:
                    score += 1

            if score > 0:
                matched.append((score, pe))

        matched.sort(key=lambda x: x[0], reverse=True)
        results = [m[1] for m in matched[:limit]]
        if not results:
            # Prefer recent domain-matching events if available rather than arbitrary earliest rows
            results = self._past_events[-limit:] if len(self._past_events) >= limit else self._past_events[:limit]
        return results

    def get_levers(
        self,
        strategy_type: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Returns defend or capitalize levers, prioritized by channel relevance."""
        stype = (strategy_type or "").strip().lower()
        if stype == "defend":
            pool = list(self._defend_levers)
        elif stype == "capitalize":
            pool = list(self._capitalize_levers)
        else:
            pool = list(self._defend_levers + self._capitalize_levers)

        if channel:
            ch_low = channel.strip().lower()
            matching = [lv for lv in pool if ch_low in [c.lower() for c in lv.get("channels", [])]]
            non_matching = [lv for lv in pool if ch_low not in [c.lower() for c in lv.get("channels", [])]]
            return matching + non_matching if matching else pool
        return pool

    def build_company_exposure_profile(
        self,
        symbol: str,
        name: str,
        sector: str,
        sub_industry: Optional[str] = "",
        financial_health: Optional[FinancialHealth] = None,
        pricing_power: str = "medium",
    ) -> CompanyExposureProfile:
        """
        Synthesizes an exposure profile using sector sensitivity priors and financial health.
        """
        sub_industry = sub_industry or ""
        sens_map = self.get_sector_sensitivities(sector)
        exposures: List[TransmissionExposure] = []

        for ch_id, ch_info in sens_map.items():
            sens_val = ch_info["sensitivity"]
            reasoning = ch_info["reasoning"]
            ch_meta = self.get_channel_by_id(ch_id)
            ch_name = ch_meta["name"] if ch_meta and ch_meta.get("name") else ch_id.replace("_", " ").title()

            if sens_val > 0:
                dir_enum = Direction.POSITIVE
            elif sens_val < 0:
                dir_enum = Direction.NEGATIVE
            else:
                dir_enum = Direction.NEUTRAL

            abs_val = abs(sens_val)
            speed = SpeedOfTransmission.IMMEDIATE if abs_val >= 4 else SpeedOfTransmission.MEDIUM_TERM
            directness = DirectnessOfImpact.DIRECT_1ST_ORDER if abs_val >= 4 else DirectnessOfImpact.INDIRECT_2ND_ORDER

            exposures.append(TransmissionExposure(
                channel_id=ch_id,
                channel_name=ch_name,
                direction=dir_enum,
                historical_sensitivity=sens_val,
                speed=speed,
                directness=directness,
                description=reasoning,
            ))

        fh = financial_health or FinancialHealth(
            resilience_score=60.0,
            net_debt_ebitda=1.2,
            interest_coverage=5.5,
            operating_margin=18.0,
            roe=16.0,
            cash_flow_from_ops_cr=2500.0,
            capex_to_operating_cf=40.0,
        )

        return CompanyExposureProfile(
            symbol=symbol,
            company_name=name,
            sector=sector,
            sub_industry=sub_industry,
            pricing_power=pricing_power,
            exposures=exposures,
            financial_health=fh,
            strategic_posture="resilient" if fh.resilience_score >= 60 else "vulnerable",
        )


kb_manager = KBManager()
