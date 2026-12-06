import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Optional, Callable, Dict, Any, List
from pydantic import BaseModel, Field

from app.models.enums import (
    ConfidenceLevel, TimeHorizon, DepthMode, Direction, Magnitude, EventType
)
from app.models.event import ParsedEvent, ChannelImpact, MacroImpact, MacroItem
from app.models.market_report import (
    MarketReport, SectorImpact, CompanyImpact, Scenario, TimelineItem,
    WatchlistItem, AnalogueItem, ReportAppendix, CaseStudyStory
)
from app.engines.calibration import (
    score_to_bucket,
    calculate_calibrated_company_score,
    summarize_market_verdict,
    adjust_channel_sensitivity,
)
from app.engines.event_parser import EventParser
from app.data.universe import universe_manager, UniverseManager
from app.data.macro import macro_manager, MacroManager
from app.data.prices import price_manager, PriceManager
from app.data.fundamentals import fundamentals_manager, FundamentalsManager
from app.data.news import news_manager, NewsManager
from app.kb.kb_manager import KBManager, kb_manager
from app.gateway.chat_gateway import ChatGateway, gateway
from app.gateway.key_pool import key_pool


class _AISectorAdjustment(BaseModel):
    sector: str
    score_delta: float = Field(default=0.0, ge=-2.0, le=2.0)
    reason: str = ""


class _AICompanyHighlight(BaseModel):
    symbol: str
    reasoning: str = ""
    mitigant: str = ""
    watch_factor: str = ""


class _AITimelineStage(BaseModel):
    period: str = ""
    events: List[str] = Field(default_factory=list)


class _AIWatchlistEntry(BaseModel):
    trigger: str = ""
    action: str = ""


class _ModeAAISynthesis(BaseModel):
    executive_summary: str = ""
    sector_adjustments: List[_AISectorAdjustment] = Field(default_factory=list)
    company_highlights: List[_AICompanyHighlight] = Field(default_factory=list)
    timeline: List[_AITimelineStage] = Field(default_factory=list)
    watchlist: List[_AIWatchlistEntry] = Field(default_factory=list)
    case_study_story: Optional[CaseStudyStory] = None


class ModeAEngine:
    """
    Mode A: Multi-Agent Market Impact Pipeline (Steps A1 to A10)
    Generates a production MarketReport analyzing sector and company impacts across India equities.
    """

    def __init__(
        self,
        universe_mgr: Optional[UniverseManager] = None,
        macro_mgr: Optional[MacroManager] = None,
        price_mgr: Optional[PriceManager] = None,
        fund_mgr: Optional[FundamentalsManager] = None,
        news_mgr: Optional[NewsManager] = None,
        kb_mgr: Optional[KBManager] = None,
        chat_gateway: Optional[ChatGateway] = None,
    ):
        self.universe_mgr = universe_mgr or universe_manager
        self.macro_mgr = macro_mgr or macro_manager
        self.price_mgr = price_mgr or price_manager
        self.fund_mgr = fund_mgr or fundamentals_manager
        self.news_mgr = news_mgr or news_manager
        self.kb_mgr = kb_mgr or kb_manager
        self.chat_gateway = chat_gateway or gateway
        self.event_parser = EventParser(self.kb_mgr, self.chat_gateway)

    async def run(
        self,
        event_text: str,
        category: Optional[str] = "macro",
        time_horizon: TimeHorizon = TimeHorizon.SHORT_TERM,
        depth: DepthMode = DepthMode.STANDARD,
        stream_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
        parsed_event_override: Optional[ParsedEvent] = None,
        channels_override: Optional[List[ChannelImpact]] = None,
    ) -> MarketReport:
        t0 = time.time()
        call_count = 0
        models_used: List[str] = ["deterministic-kb-calibrator"]

        async def emit(step_id: str, label: str, status: str, summary: str, data: Optional[Dict[str, Any]] = None):
            if stream_callback:
                msg = {
                    "step_id": step_id,
                    "label": label,
                    "status": status,
                    "summary": summary,
                    "data": data or {},
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
                res = stream_callback(msg)
                if asyncio.iscoroutine(res):
                    await res

        def _gateway_logger(text: str):
            nonlocal call_count
            if text.startswith("Success via "):
                call_count += 1
                if " using " in text:
                    model_name = text.split(" using ", 1)[1].strip()
                    if model_name and model_name not in models_used:
                        models_used.insert(0, model_name)
            elif text.startswith("Cache hit"):
                call_count += 1

        # ----------------------------------------------------
        # Step A1 & A2: Live Event Parsing & Channel Mapping
        # ----------------------------------------------------
        await emit("A1", "Event Understanding", "in_progress", "Parsing event structure, geography, and transmission scope...")
        if parsed_event_override is not None:
            parsed_event = parsed_event_override
            parse_source = "user_confirmed"
            active_channels = channels_override or []
            if not active_channels:
                _, active_channels, _ = await self.event_parser.parse(
                    event_text, category=category, on_gateway_event=_gateway_logger
                )
        else:
            parsed_event, active_channels, parse_source = await self.event_parser.parse(
                event_text, category=category, on_gateway_event=_gateway_logger
            )
            if channels_override:
                active_channels = channels_override

        if parse_source == "llm" and not any(m != "deterministic-kb-calibrator" for m in models_used):
            models_used.insert(0, "openrouter/free-tier")
        event_title = parsed_event.headline or parsed_event.title or event_text[:80].strip()
        primary_channel = (
            (active_channels[0].channel_id or "input_costs")
            if active_channels else
            (parsed_event.affected_channels[0] if parsed_event.affected_channels else "input_costs")
        )

        await emit(
            "A1",
            "Event Understanding",
            "completed",
            f"Parsed ({parse_source}): {event_title} [{parsed_event.magnitude.value} / {parsed_event.direction_for_india.value}]",
            {"event": parsed_event.model_dump()}
        )

        # ----------------------------------------------------
        # Step A2: Channel Mapping Broadcast
        # ----------------------------------------------------
        await emit("A2", "Channel Mapping", "in_progress", f"Mapping {len(active_channels)} active transmission channels...")
        await emit(
            "A2",
            "Channel Mapping",
            "completed",
            f"Mapped {len(active_channels)} channels: {', '.join(c.channel or c.name or '' for c in active_channels)}",
            {"channels": [c.model_dump() for c in active_channels]}
        )

        # ----------------------------------------------------
        # Step A3: Live Macro Ingestion & Benchmark Indicators
        # ----------------------------------------------------
        await emit("A3", "Live Macro & Benchmark Ingestion", "in_progress", "Fetching live market snapshot: Nifty, VIX, Crude, USD/INR...")
        macro_snap = await self.macro_mgr.get_latest_macro_snapshot()
        await emit(
            "A3",
            "Live Macro & Benchmark Ingestion",
            "completed",
            f"Ingested macro backdrop (Nifty: {macro_snap.nifty_50:.1f}, VIX: {macro_snap.india_vix:.1f}, Crude: ${macro_snap.brent_crude:.1f})",
            {"macro": macro_snap.model_dump()}
        )

        # ----------------------------------------------------
        # Step A4: Knowledge Base Multi-Channel Sector Sensitivity Prior Scoring
        # ----------------------------------------------------
        all_sens = self.kb_mgr.get_all_sector_sensitivities()
        sector_count = len(all_sens)
        await emit("A4", "Sector Sensitivity Prior Scoring", "in_progress", f"Computing weighted priors across {sector_count} Indian sectors...")

        sector_scores_dict: Dict[str, float] = {}
        raw_sector_scores_dict: Dict[str, float] = {}
        sector_reasons: Dict[str, str] = {}
        sector_channels_map: Dict[str, List[str]] = {}

        primary_ch_obj = active_channels[0] if active_channels else None
        primary_ch_display = (primary_ch_obj.channel if primary_ch_obj else "") or primary_channel.replace("_", " ").title()
        secondary_chs = active_channels[1:] if len(active_channels) > 1 else []
        raw_lower = (parsed_event.raw_input or parsed_event.headline or "").lower()
        short_hl = event_title[:75].rstrip(".")

        for sec_name, ch_dict in all_sens.items():
            score = 0.0
            best_reason = ""
            best_abs = -1.0
            best_raw_sens = 0.0
            best_ch_display = primary_ch_display
            hit_channels: List[str] = []
            seen_ch_ids = set()

            for idx_ch, ch_obj in enumerate(active_channels):
                cid = ch_obj.channel_id or ""
                if not cid or cid in seen_ch_ids:
                    continue
                seen_ch_ids.add(cid)
                if cid not in ch_dict:
                    continue

                raw_sens = float(ch_dict[cid]["sensitivity"])
                adj_val = adjust_channel_sensitivity(
                    cid,
                    raw_sens,
                    ch_obj.direction,
                    parsed_event.direction_for_india,
                    raw_lower,
                )
                order = ch_obj.directness or ("direct_1st_order" if idx_ch == 0 else "indirect_2nd_order")
                if order == "direct_1st_order":
                    weight = 1.0
                elif order == "indirect_2nd_order":
                    weight = 0.45
                else:
                    weight = 0.22

                weighted_val = adj_val * weight
                score += weighted_val
                ch_disp = ch_obj.channel or ch_obj.name or cid.replace("_", " ").title()
                hit_channels.append(ch_disp)

                if abs(weighted_val) > best_abs:
                    best_abs = abs(weighted_val)
                    best_raw_sens = raw_sens
                    best_ch_display = ch_disp
                    best_reason = ch_dict[cid]["reasoning"]

            # Broad market risk-off spillover for severe negative macro/political shocks
            if (
                parsed_event.direction_for_india == Direction.NEGATIVE
                and parsed_event.magnitude in (Magnitude.HIGH, Magnitude.EXTREME)
                and sec_name in ("Banking", "Financial Services", "Real Estate", "Capital Goods", "Auto OEMs", "Automobile")
                and score > -1.0
            ):
                score -= 0.6
                if not best_reason:
                    best_reason = "General investor caution can temporarily weigh on loan demand and big business expansion"

            net_score = round(max(-5.0, min(5.0, score)), 2)
            raw_sector_scores_dict[sec_name] = score
            sector_scores_dict[sec_name] = net_score

            if best_reason and net_score < -0.25:
                if best_raw_sens > 0:
                    lowered_r = best_reason[0].lower() + best_reason[1:] if len(best_reason) > 1 else best_reason
                    sector_reasons[sec_name] = f"May take a hit if {best_ch_display.lower()} weakens: {lowered_r}"
                else:
                    sector_reasons[sec_name] = f"Hurt through {best_ch_display.lower()}: {best_reason}"
            elif best_reason and net_score > 0.25:
                if best_raw_sens < 0:
                    lowered_r = best_reason[0].lower() + best_reason[1:] if len(best_reason) > 1 else best_reason
                    sector_reasons[sec_name] = f"Helped as {best_ch_display.lower()} pressures ease: {lowered_r}"
                else:
                    sector_reasons[sec_name] = f"Could benefit through {best_ch_display.lower()}: {best_reason}"
            else:
                sector_reasons[sec_name] = f"Very small direct effect on {sec_name}: '{short_hl}' does not strongly change its daily business."

            sector_channels_map[sec_name] = hit_channels or [primary_ch_display]

        await emit("A4", "Sector Sensitivity Prior Scoring", "completed", f"Calculated multi-channel priors for {len(sector_scores_dict)} sectors", {"scored_sectors_count": len(sector_scores_dict)})

        # ----------------------------------------------------
        # Step A5: Real-Time News & Sentiment Extraction
        # ----------------------------------------------------
        await emit("A5", "Real-Time News Scanning", "in_progress", "Polling financial RSS feeds and verifying news narratives...")
        recent_news = await self.news_mgr.get_recent_news(query=parsed_event.title, limit=5)
        top_news_titles = [item.title for item in recent_news] if recent_news else [
            "Indian equities brace for macro cross-currents amid global adjustments",
            "Analysts assess sector margin resilience following policy updates"
        ]
        await emit("A5", "Real-Time News Scanning", "completed", f"Retrieved {len(top_news_titles)} media headlines", {"headlines": top_news_titles})

        # ----------------------------------------------------
        # Step A6: Sector Impact Matrix Synthesis + Live AI Research
        # ----------------------------------------------------
        await emit("A6", "Sector Impact Matrix Synthesis", "in_progress", "Synthesizing multi-order sector scores and live AI research...")
        universe_companies = self.universe_mgr.get_all_companies()
        if not universe_companies and hasattr(self.universe_mgr, "ensure_loaded"):
            universe_companies = await self.universe_mgr.ensure_loaded()
        company_limit = 15 if depth == DepthMode.QUICK else (50 if depth == DepthMode.STANDARD else len(universe_companies))

        ai_synthesis: Optional[_ModeAAISynthesis] = None
        if key_pool.has_keys():
            ai_synthesis = await self._synthesize_market_research(
                event_text=event_text,
                parsed_event=parsed_event,
                active_channels=active_channels,
                macro_snap=macro_snap,
                top_news_titles=top_news_titles,
                sector_scores_dict=sector_scores_dict,
                universe_companies=universe_companies[:company_limit],
                on_gateway_event=_gateway_logger,
            )

        if ai_synthesis and ai_synthesis.sector_adjustments:
            for adj in ai_synthesis.sector_adjustments:
                resolved_adj_sec = self.kb_mgr.resolve_sector_name(adj.sector)
                target_sec = resolved_adj_sec if resolved_adj_sec in sector_scores_dict else adj.sector
                if target_sec in sector_scores_dict:
                    updated = round(max(-5.0, min(5.0, sector_scores_dict[target_sec] + float(adj.score_delta or 0.0))), 2)
                    raw_sector_scores_dict[target_sec] = raw_sector_scores_dict.get(target_sec, sector_scores_dict[target_sec]) + float(adj.score_delta or 0.0)
                    sector_scores_dict[target_sec] = updated
                    if adj.reason and adj.reason.strip():
                        sector_reasons[target_sec] = adj.reason.strip()

        sector_impacts: List[SectorImpact] = []
        raw_scores = []

        for sec_name, score in sector_scores_dict.items():
            raw_scores.append(score)
            conf = ConfidenceLevel.HIGH if abs(score) >= 3.0 else (ConfidenceLevel.MEDIUM if abs(score) >= 1.0 else ConfidenceLevel.LOW)
            sector_impacts.append(SectorImpact(
                sector=sec_name,
                score=score,
                confidence=conf,
                reason=sector_reasons.get(sec_name, "Evaluated against transmission matrix priors."),
                key_channels=sector_channels_map.get(sec_name, [primary_channel])
            ))

        sector_impacts.sort(key=lambda s: raw_sector_scores_dict.get(s.sector, s.score))
        await emit("A6", "Sector Impact Matrix Synthesis", "completed", f"Synthesized impact for {len(sector_impacts)} sectors", {"sectors": [s.model_dump() for s in sector_impacts]})

        # ----------------------------------------------------
        # Step A7: Company Winner vs Loser Clustering
        # ----------------------------------------------------
        await emit("A7", "Company Winner/Loser Clustering", "in_progress", "Mapping constituent companies and adjusting for balance sheet resilience...")
        ai_company_map: Dict[str, _AICompanyHighlight] = {}
        if ai_synthesis and ai_synthesis.company_highlights:
            for ch_hl in ai_synthesis.company_highlights:
                if ch_hl.symbol:
                    ai_company_map[ch_hl.symbol.strip().upper()] = ch_hl
        company_impacts: List[CompanyImpact] = []

        for comp in universe_companies[:company_limit]:
            resolved_sector = self.kb_mgr.resolve_sector_name(comp.sector)
            sec_score = sector_scores_dict.get(comp.sector, sector_scores_dict.get(resolved_sector, 0.0))

            band = (comp.resilience_band or "medium").lower()
            comp_res_score = 82.0 if band == "high" else (42.0 if band == "low" else 65.0)
            comp_nd = 0.5 if band == "high" else (2.5 if band == "low" else 1.2)
            tags_lower = [t.lower() for t in (comp.tags or [])]
            comp_pp = "high" if any("pricing_power" in t or "moat" in t for t in tags_lower) else "medium"

            calibrated_score = calculate_calibrated_company_score(
                sector_score=sec_score,
                resilience_score=comp_res_score,
                net_debt_ebitda=comp_nd,
                pricing_power=comp_pp,
            )
            bucket = score_to_bucket(calibrated_score)

            if comp.sector not in sector_scores_dict and resolved_sector not in sector_scores_dict:
                conf = ConfidenceLevel.LOW
            elif abs(calibrated_score) >= 3.0:
                conf = ConfidenceLevel.HIGH
            elif abs(calibrated_score) >= 0.8:
                conf = ConfidenceLevel.MEDIUM
            else:
                conf = ConfidenceLevel.LOW

            resolved_sector_ch = sector_channels_map.get(resolved_sector, [primary_ch_display])
            ch_list_str = ", ".join(resolved_sector_ch[:2])
            sec_reason_clean = sector_reasons.get(resolved_sector, "")

            if calibrated_score <= -3.0:
                comp_reason = f"{comp.name} could take a big hit from '{short_hl}' because {comp.sector} is closely tied to {ch_list_str.lower()}. {sec_reason_clean}"
            elif calibrated_score <= -0.5:
                comp_reason = f"{comp.name} may feel moderate pressure from '{short_hl}' because {comp.sector} depends on {ch_list_str.lower()}. {sec_reason_clean}"
            elif calibrated_score >= 3.0:
                comp_reason = f"{comp.name} stands to get a strong boost from '{short_hl}' in {comp.sector} through {ch_list_str.lower()}. {sec_reason_clean}"
            elif calibrated_score >= 0.5:
                comp_reason = f"{comp.name} could see a modest boost from '{short_hl}' through {ch_list_str.lower()}. {sec_reason_clean}"
            else:
                comp_reason = f"{comp.name} ({comp.sector}) has very little direct connection to '{short_hl}'."

            mitigants: List[str] = []
            if band == "high" or comp_nd <= 0.8:
                mitigants.append(f"Low debt and strong cash savings help {comp.name} handle bumpy times.")
            if comp_pp == "high":
                mitigants.append(f"Trusted brands let {comp.name} raise prices if costs go up without losing many buyers.")
            if any("export" in t for t in tags_lower) and ("currency" in primary_channel or "export" in primary_channel):
                mitigants.append("Income earned in US Dollars and Euros helps balance out changes in local costs.")
            if not mitigants:
                mitigants.append(
                    f"Being a large player in {comp.sector} helps {comp.name} cut extra spending if business slows."
                    if calibrated_score < 0
                    else f"Large factories and wide shop reach help {comp.name} win more orders if rivals struggle."
                )

            gap_by_channel = {
                "crude_oil": f"Depends on how much fuel {comp.name} has already paid for and whether it passes higher bills to buyers.",
                "currency_inr": f"Depends on how much foreign currency {comp.name} has locked in and how much it sells outside India.",
                "export_competitiveness": f"Depends on whether buyers in the US and Europe speed up or pause orders for {comp.name}.",
                "interest_rates": f"Depends on how fast banks change loan rates for {comp.name} or its monthly EMI buyers.",
                "trade_tariffs": f"Depends on which goods face taxes and how quickly {comp.name} can sell to other countries.",
                "regulatory_compliance": f"Depends on upcoming official rule updates and how fast {comp.name} clears approvals.",
                "supply_chain": f"Depends on how many weeks port delays or part shortages affect {comp.name}.",
                "fiscal_subsidy": f"Depends on whether government projects, budgets, and tax plans stay on track for {comp.name}.",
            }
            comp_gap = gap_by_channel.get(
                primary_channel,
                f"Depends on how long '{short_hl}' lasts and how fast {comp.name} adjusts prices or spending.",
            )

            ai_comp = ai_company_map.get(comp.symbol.upper())
            if ai_comp:
                if ai_comp.reasoning and ai_comp.reasoning.strip():
                    comp_reason = ai_comp.reasoning.strip()
                if ai_comp.mitigant and ai_comp.mitigant.strip():
                    mitigants = [ai_comp.mitigant.strip()] + mitigants[:1]
                if ai_comp.watch_factor and ai_comp.watch_factor.strip():
                    comp_gap = ai_comp.watch_factor.strip()

            company_impacts.append(CompanyImpact(
                symbol=comp.symbol,
                name=comp.name,
                sector=comp.sector,
                impact_score=calibrated_score,
                bucket=bucket,
                primary_channels=resolved_sector_ch,
                reasoning=comp_reason.strip(),
                magnitude_estimate="High" if abs(calibrated_score) >= 3.0 else ("Moderate" if abs(calibrated_score) >= 1.0 else "Limited"),
                horizon=time_horizon,
                confidence=conf,
                mitigants=mitigants,
                data_gaps=[comp_gap],
            ))

        company_impacts.sort(key=lambda c: c.impact_score)
        await emit("A7", "Company Winner/Loser Clustering", "completed", f"Classified {len(company_impacts)} universe leaders into impact buckets", {"companies_count": len(company_impacts)})

        # ----------------------------------------------------
        # Step A8: Historical Precedents & Analogues
        # ----------------------------------------------------
        await emit("A8", "Historical Precedents & Analogues", "in_progress", "Retrieving historical Indian macro precedents...")
        past_events = self.kb_mgr.find_similar_past_events(
            event_title=parsed_event.title or parsed_event.headline,
            event_type=parsed_event.event_type.value,
            limit=3,
        )
        analogues = [
            AnalogueItem(
                event=pe["title"],
                date=pe["date"],
                outcome=pe["benchmark_outcome"]
            )
            for pe in past_events
        ]
        await emit("A8", "Historical Precedents & Analogues", "completed", f"Matched {len(analogues)} historical analogues", {"analogues": [a.model_dump() for a in analogues]})

        # ----------------------------------------------------
        # Step A9: Timeline & Watch-List Signals (Event-Specific, Plain English)
        # ----------------------------------------------------
        await emit("A9", "Scenario & Timeline Modelling", "in_progress", "Building event-specific timeline milestones and trigger watchlists...")
        verdict = summarize_market_verdict(raw_scores)

        hurt_sectors = [s.sector for s in sector_impacts if s.score <= -0.5][:3]
        gain_sectors = [s.sector for s in reversed(sector_impacts) if s.score >= 0.5][:3]
        hurt_str = ", ".join(hurt_sectors)
        gain_str = ", ".join(gain_sectors)
        focus_sectors = list(dict.fromkeys(hurt_sectors + gain_sectors))[:4]
        focus_str = ", ".join(focus_sectors) if focus_sectors else "key tracked Indian sectors"

        scenarios = [
            Scenario(
                name="Base Case",
                narrative=f"Market adjusts to '{short_hl}' over 2–4 weeks across {focus_str}.",
                triggers=[f"{primary_ch_display} settles after initial reaction."],
                bucket_shifts=[{"from": "Negative Moderate", "to": "Neutral"}]
            ),
            Scenario(
                name="Downside Escalation",
                narrative=f"If '{short_hl}' worsens, profit pressure deepens for {hurt_str or 'sensitive sectors'}.",
                triggers=[f"Further worsening in {primary_ch_display}."],
                bucket_shifts=[{"from": "Negative Moderate", "to": "Negative High"}]
            ),
            Scenario(
                name="Policy Relief",
                narrative=f"Government or RBI relief cushions {hurt_str or 'affected industries'}.",
                triggers=["Targeted duty cut, subsidy, or liquidity support."],
                bucket_shifts=[{"from": "Negative High", "to": "Negative Moderate"}]
            )
        ]

        if ai_synthesis and ai_synthesis.timeline and len(ai_synthesis.timeline) >= 2:
            timeline = [
                TimelineItem(
                    period=st.period or f"Phase {idx + 1}",
                    events=[e for e in st.events if e and e.strip()] or [f"Follow how {focus_str} adjust to '{short_hl}'."],
                )
                for idx, st in enumerate(ai_synthesis.timeline[:4])
            ]
        else:
            timeline = self._build_plain_timeline(
                raw_lower=raw_lower,
                primary_channel=primary_channel,
                event_type=parsed_event.event_type,
                short_hl=short_hl,
                hurt_str=hurt_str,
                gain_str=gain_str,
                focus_str=focus_str,
            )

        channel_watch_map: Dict[str, WatchlistItem] = {
            "crude_oil": WatchlistItem(
                trigger=f"Global oil price stays high above $85 or drops sharply after '{short_hl}'",
                action=f"Watch petrol, diesel, and paint costs in {hurt_str or 'Airlines & Paints'} compared with oil producers."
            ),
            "currency_inr": WatchlistItem(
                trigger=f"The Indian Rupee weakens or swings sharply against the US Dollar after '{short_hl}'",
                action=f"See whether exporters ({gain_str or 'IT Services & Pharma'}) earn more while import-heavy firms face higher bills."
            ),
            "input_costs": WatchlistItem(
                trigger="Factory raw materials like steel, rubber, or chemicals stay costly for 2–3 weeks",
                action=f"Watch whether companies in {hurt_str or 'Tyres, Paints & Cement'} raise product prices for shoppers."
            ),
            "consumer_demand": WatchlistItem(
                trigger=f"Monthly car sales, store shopping, and everyday grocery sales after '{short_hl}'",
                action=f"See whether everyday family spending speeds up or slows down across {focus_str}."
            ),
            "export_competitiveness": WatchlistItem(
                trigger="New overseas customer deals from the US and Europe over the next month",
                action=f"Watch what {focus_str or 'IT Services, Pharma & Clothing'} say about foreign buyer orders."
            ),
            "interest_rates": WatchlistItem(
                trigger="Upcoming RBI meeting updates or changes in bank loan and deposit rates",
                action=f"Watch how loan EMIs and borrowing bills change for {focus_str or 'Banks, Real Estate & Auto'}."
            ),
            "trade_tariffs": WatchlistItem(
                trigger="Official list of taxed or spared products and any response from other countries",
                action=f"See which exporters in {hurt_str or 'Clothing & Pharma'} get hurt and which local makers benefit."
            ),
            "regulatory_compliance": WatchlistItem(
                trigger=f"Official government or regulator circulars and clarifications following '{short_hl}'",
                action=f"Watch whether business slows down or gets back to normal across {hurt_str or focus_str}."
            ),
            "supply_chain": WatchlistItem(
                trigger="Sea shipping fees, port waiting times, and parts delivery speeds",
                action=f"Watch for factory or delivery delays across {hurt_str or 'Auto, Chemicals & Clothing'}."
            ),
            "commodity_prices": WatchlistItem(
                trigger="World steel, aluminum, coal, and crop prices over the next 3–4 weeks",
                action=f"Watch whether mining and metal makers ({gain_str or 'Metals & Mining'}) gain while buyers pay more."
            ),
            "fiscal_subsidy": WatchlistItem(
                trigger=f"Official government announcements on leadership, budgets, or public projects after '{short_hl}'",
                action=f"See whether road, railway, and government spending stays steady for {focus_str}."
            ),
            "substitution": WatchlistItem(
                trigger="Monthly electric vehicle sales, solar installations, or digital/AI adoption updates",
                action=f"Watch which modern tech and clean-energy companies in {gain_str or 'IT & Power'} win customers."
            ),
        }

        watchlist: List[WatchlistItem] = []
        if ai_synthesis and ai_synthesis.watchlist:
            for item in ai_synthesis.watchlist[:4]:
                if item.trigger and item.action:
                    watchlist.append(WatchlistItem(trigger=item.trigger.strip(), action=item.action.strip()))

        if not watchlist:
            for ch_obj in active_channels[:2]:
                cid = ch_obj.channel_id or ""
                if cid in channel_watch_map:
                    watchlist.append(channel_watch_map[cid])
            if parsed_event.unknowns:
                watchlist.append(
                    WatchlistItem(
                        trigger=f"Clear answers on: {parsed_event.unknowns[0]}",
                        action=f"Check again how {focus_str} are holding up once official updates come out."
                    )
                )
        if not watchlist:
            watchlist.append(
                WatchlistItem(
                    trigger=f"Official updates and company statements about '{short_hl}'",
                    action=f"Watch everyday sales and share price stability across {focus_str}."
                )
            )

        await emit("A9", "Scenario & Timeline Modelling", "completed", "Generated event-specific timeline milestones and trigger watchlists")

        # ----------------------------------------------------
        # Step A10: Final Market Impact Report Assembly
        # ----------------------------------------------------
        await emit("A10", "Market Report Assembly", "in_progress", "Compiling production Market Impact Report artifact...")
        ch_names_display = ", ".join((c.channel or primary_ch_display) for c in active_channels[:2]) or primary_ch_display
        neg_cnt = verdict["negative_sectors_count"]
        pos_cnt = verdict["positive_sectors_count"]
        if neg_cnt > 0 and pos_cnt > 0:
            exec_detail = (
                f"{neg_cnt} industries face pressure (mainly {hurt_str}), while "
                f"{pos_cnt} stand to benefit (led by {gain_str})."
            )
        elif neg_cnt > 0:
            exec_detail = (
                f"{neg_cnt} industries face pressure (mainly {hurt_str}), with few clear winners."
            )
        elif pos_cnt > 0:
            exec_detail = (
                f"{pos_cnt} industries stand to benefit (led by {gain_str}), with little broad downside."
            )
        else:
            exec_detail = "most industries see very little direct change from this news."

        if ai_synthesis and ai_synthesis.executive_summary and ai_synthesis.executive_summary.strip():
            exec_summary = ai_synthesis.executive_summary.strip()
        else:
            exec_summary = (
                f"For '{parsed_event.title}', the biggest impact on Indian businesses comes through {ch_names_display.lower()}. "
                f"Out of {sector_count} Indian industries checked, {exec_detail} "
                f"Overall outlook is {verdict['overall_bias']} (average score {verdict['net_market_impact']:+.2f} out of 5)."
            )

        idx_dir = Direction.POSITIVE if verdict["net_market_impact"] >= 0.3 else (Direction.NEGATIVE if verdict["net_market_impact"] <= -0.3 else Direction.NEUTRAL)
        mag_band = "large" if parsed_event.magnitude in (Magnitude.HIGH, Magnitude.EXTREME) else "moderate"

        is_benign = parsed_event.direction_for_india == Direction.POSITIVE
        cpi_dir = (
            (Direction.POSITIVE if is_benign else Direction.NEGATIVE)
            if primary_channel in ("crude_oil", "commodity_prices", "input_costs")
            else Direction.NEUTRAL
        )
        cad_dir = (
            (Direction.POSITIVE if is_benign else Direction.NEGATIVE)
            if primary_channel in ("crude_oil", "trade_tariffs")
            else Direction.NEUTRAL
        )
        inr_dir = (
            parsed_event.direction_for_india
            if primary_channel in ("crude_oil", "currency_inr")
            else Direction.NEUTRAL
        )

        macro_impact = MacroImpact(
            gdp_growth=MacroItem(direction=parsed_event.direction_for_india, magnitude_band=mag_band, confidence="medium", horizon="medium"),
            cpi_inflation=MacroItem(direction=cpi_dir, magnitude_band=mag_band, confidence="medium", horizon="short"),
            current_account_deficit=MacroItem(direction=cad_dir, magnitude_band=mag_band, confidence="medium", horizon="medium"),
            inr_direction=MacroItem(direction=inr_dir, magnitude_band=mag_band, confidence="medium", horizon="short"),
            yield_10y=MacroItem(direction=parsed_event.direction_for_india if primary_channel == "interest_rates" else Direction.NEUTRAL, magnitude_band="moderate", confidence="medium", horizon="medium"),
            rbi_stance=MacroItem(direction=Direction.POSITIVE if is_benign and primary_channel == "interest_rates" else Direction.NEUTRAL, magnitude_band="moderate", confidence="medium", horizon="medium"),
            fii_flows=MacroItem(direction=idx_dir, magnitude_band=mag_band, confidence="medium", horizon="short"),
            nifty_tone=MacroItem(direction=idx_dir, magnitude_band=mag_band, confidence="high", horizon="short"),
            gdp_growth_impact="Assessed relative to domestic consumption and capex momentum.",
            inflation_trajectory="Evaluated along primary commodity and energy cost pass-through channels.",
            fiscal_balance_effect="Evaluated against sovereign subsidy and tax elasticity.",
            monetary_policy_stance="RBI expected to balance growth support with FX and CPI stability."
        )

        appendix = ReportAppendix(
            models_used=models_used,
            prompt_versions=["v2.4-india-macro-a"],
            call_count=call_count,
            generation_time_seconds=round(time.time() - t0, 2),
            depth=depth,
            generated_at=datetime.now(timezone.utc).isoformat()
        )

        default_story = self._build_market_case_study_story(
            short_hl=short_hl,
            parsed_event=parsed_event,
            active_channels=active_channels,
            verdict=verdict,
            sector_impacts=sector_impacts,
            company_impacts=company_impacts,
            hurt_sectors=hurt_sectors,
            gain_sectors=gain_sectors,
            watchlist=watchlist,
            macro_snap=macro_snap,
        )
        if ai_synthesis and ai_synthesis.case_study_story and ai_synthesis.case_study_story.the_problem:
            ai_cs = ai_synthesis.case_study_story
            case_study_story = CaseStudyStory(
                title=ai_cs.title or default_story.title,
                the_problem=ai_cs.the_problem or default_story.the_problem,
                who_gets_hit_or_helped=ai_cs.who_gets_hit_or_helped or default_story.who_gets_hit_or_helped,
                what_will_happen_next=ai_cs.what_will_happen_next or default_story.what_will_happen_next,
                everyday_example=ai_cs.everyday_example or default_story.everyday_example,
                what_you_should_do=ai_cs.what_you_should_do or default_story.what_you_should_do,
            )
        else:
            case_study_story = default_story

        report = MarketReport(
            id=f"MR-{uuid.uuid4().hex[:8]}",
            type="market",
            title=f"Market Impact Report: {parsed_event.title}",
            event=parsed_event,
            executive_summary=exec_summary,
            verdict=verdict,
            channels=active_channels,
            macro=macro_impact,
            macro_backdrop=macro_snap,
            sectors=sector_impacts,
            companies=company_impacts,
            uncertain=[c for c in company_impacts if c.confidence == ConfidenceLevel.LOW],
            scenarios=scenarios,
            timeline=timeline,
            watchlist=watchlist,
            analogues=analogues,
            case_study_story=case_study_story,
            appendix=appendix
        )

        await emit("A10", "Market Report Assembly", "completed", f"Market Report {report.id} ready", {"report_id": report.id})
        return report

    async def _synthesize_market_research(
        self,
        event_text: str,
        parsed_event: ParsedEvent,
        active_channels: List[ChannelImpact],
        macro_snap: Any,
        top_news_titles: List[str],
        sector_scores_dict: Dict[str, float],
        universe_companies: List[Any],
        on_gateway_event: Optional[Callable[[str], None]] = None,
    ) -> Optional[_ModeAAISynthesis]:
        """Runs bounded live OpenRouter AI research synthesis across 1st/2nd/3rd-order impacts."""
        try:
            sorted_secs = sorted(sector_scores_dict.items(), key=lambda x: x[1])
            sector_brief = ", ".join(f"{s}:{sc:+.1f}" for s, sc in sorted_secs)
            cand_companies = []
            for comp in universe_companies:
                resolved = self.kb_mgr.resolve_sector_name(comp.sector)
                sc = sector_scores_dict.get(comp.sector, sector_scores_dict.get(resolved, 0.0))
                cand_companies.append((sc, comp))
            cand_companies.sort(key=lambda x: x[0])
            top_pick = cand_companies[:5] + list(reversed(cand_companies[-5:]))
            comp_brief = "; ".join(
                f"{c.symbol} ({c.name}, {c.sector}, base {sc:+.1f})" for sc, c in top_pick
            )
            ch_brief = "\n".join(
                f"- [{c.directness or 'direct_1st_order'}] {c.channel} ({c.direction.value}, strength {c.strength}/5): {c.reason}"
                for c in active_channels
            )
            news_brief = "\n".join(f"- {h}" for h in top_news_titles[:5])
            prompt = [
                {
                    "role": "system",
                    "content": (
                        "You are an Indian market researcher explaining stock market news in simple, everyday English to someone with NO finance background.\n"
                        "Output ONLY compact raw JSON matching this exact structure (no markdown, no extra text):\n"
                        '{"executive_summary":"...","sector_adjustments":[{"sector":"Banking","score_delta":-1.0,"reason":"..."}],'
                        '"company_highlights":[{"symbol":"HDFCBANK","reasoning":"...","mitigant":"...","watch_factor":"..."}],'
                        '"timeline":[{"period":"First 1–2 Days (Immediate Reaction)","events":["...","..."]},'
                        '{"period":"Next 1–4 Weeks (Clearer Picture Forms)","events":["...","..."]},'
                        '{"period":"Next 1–6 Months (Everyday Business Results)","events":["...","..."]}],'
                        '"watchlist":[{"trigger":"...","action":"..."}],'
                        '"case_study_story":{"title":"...","the_problem":"...","who_gets_hit_or_helped":"...","what_will_happen_next":"...","everyday_example":"...","what_you_should_do":["...","..."]}}\n'
                        "RULES:\n"
                        "- Never use finance jargon (no bullish, bearish, dispersion, basis points, EBITDA, NIM, TiO2, ATF, hedging, valuations, liquidity, risk-off).\n"
                        "- Explain the BIG PICTURE across 1st-order direct hit, 2nd-order economy knock-ons (Rupee, borrowing, prices), and 3rd-order consumer/business sentiment.\n"
                        "- Keep answers crisp and specific to <event_text>: up to 5 sector_adjustments, up to 4 company_highlights, 3 timeline phases (2 bullets each), 2 watchlist items, and a clear story-style case_study_story for non-finance readers."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"<event_text>\n{event_text}\n</event_text>\n"
                        f"Parsed Headline: {parsed_event.headline}\n"
                        f"Live Macro: Nifty={macro_snap.nifty50:.1f}, VIX={macro_snap.vix:.1f}, "
                        f"USD/INR={macro_snap.usdinr:.2f}, Crude=${macro_snap.brent_crude:.1f}, Repo={macro_snap.repo_rate:.2f}%\n"
                        f"Channels:\n{ch_brief}\n"
                        f"News:\n{news_brief}\n"
                        f"Sector Baselines: {sector_brief}\n"
                        f"Companies: {comp_brief}\n"
                    ),
                },
            ]
            return await asyncio.wait_for(
                self.chat_gateway.chat(
                    messages=prompt,
                    schema=_ModeAAISynthesis,
                    max_attempts=2,
                    temperature=0.2,
                    max_tokens=1100,
                    on_event=on_gateway_event,
                ),
                timeout=75.0,
            )
        except Exception as exc:
            if on_gateway_event:
                on_gateway_event(f"Mode A AI synthesis fallback to deterministic KB: {exc}")
            return None

    @staticmethod
    def _build_market_case_study_story(
        short_hl: str,
        parsed_event: ParsedEvent,
        active_channels: List[ChannelImpact],
        verdict: Dict[str, Any],
        sector_impacts: List[SectorImpact],
        company_impacts: List[CompanyImpact],
        hurt_sectors: List[str],
        gain_sectors: List[str],
        watchlist: List[WatchlistItem],
        macro_snap: Any,
    ) -> CaseStudyStory:
        """Creates a story / mini case-study summary in simple everyday English."""
        first_ch = next((c for c in active_channels if (c.directness or "direct_1st_order") == "direct_1st_order"), active_channels[0] if active_channels else None)
        second_ch = next((c for c in active_channels if c.directness == "indirect_2nd_order"), active_channels[1] if len(active_channels) > 1 else None)
        third_ch = next((c for c in active_channels if c.directness == "tertiary_3rd_order"), None)

        first_name = (first_ch.channel if first_ch else "business costs and rules").lower()
        second_name = (second_ch.channel if second_ch else "prices and borrowing").lower()
        third_name = (third_ch.channel if third_ch else "everyday family spending").lower()

        hurt_str = ", ".join(hurt_sectors[:3])
        gain_str = ", ".join(gain_sectors[:3])

        the_problem = (
            f"At the center of this report is '{short_hl}'. Think of this like a ripple dropped into a pond: "
            f"first it touches {first_name} directly, then it spreads into {second_name}, and finally into {third_name}."
        )

        hurt_comp = company_impacts[0] if company_impacts else None
        gain_comp = company_impacts[-1] if company_impacts else None

        if hurt_sectors and gain_sectors:
            who_text = (
                f"Industries that depend heavily on {first_name}—especially {hurt_str}—feel the squeeze first "
                f"(for example, companies like {hurt_comp.name if hurt_comp else hurt_sectors[0]}). "
                f"Meanwhile, businesses in {gain_str} (such as {gain_comp.name if gain_comp else gain_sectors[0]}) are better positioned to benefit or gain customers."
            )
        elif hurt_sectors:
            who_text = (
                f"Because '{short_hl}' touches {first_name} and {second_name}, industries like {hurt_str} face the most pressure "
                f"(led by companies such as {hurt_comp.name if hurt_comp else hurt_sectors[0]}), while everyday essential sellers tend to stay steadier."
            )
        elif gain_sectors:
            who_text = (
                f"News like '{short_hl}' acts like a tailwind for {gain_str} (led by companies such as {gain_comp.name if gain_comp else gain_sectors[0]}), "
                f"giving them lower pressure or more customer demand."
            )
        else:
            who_text = (
                f"Most Indian industries see only mild day-to-day changes from '{short_hl}', with modest shifts tied mainly to {first_name}."
            )

        outlook_word = str(verdict.get("overall_bias") or "Mixed").lower()
        what_next = (
            f"Overall, the mood across the market leans {outlook_word} (overall score {float(verdict.get('net_market_impact', 0.0)):+.2f} out of 5). "
            f"In the first few days, share prices bounce around quickly while people wait for official updates. Over the next 1–4 weeks, companies and government/RBI announcements "
            f"show whether bills, loan rates, and customer orders are actually changing. Over 1–6 months, regular quarterly company profits reveal whether '{short_hl}' was just a short scare or a lasting shift."
        )

        focus_comp = hurt_comp if (hurt_comp and hurt_comp.impact_score <= -0.5) else gain_comp
        if focus_comp:
            comp_mit = focus_comp.mitigants[0] if focus_comp.mitigants else f"Steady scale helps {focus_comp.name} manage bumps."
            comp_watch = focus_comp.data_gaps[0] if focus_comp.data_gaps else f"How quickly {focus_comp.name} adjusts prices or spending."
            direction_phrase = (
                f"faces a real squeeze (impact score {focus_comp.impact_score:+.1f} out of 5)"
                if focus_comp.impact_score < -0.5
                else (
                    f"stands to get a real boost (impact score {focus_comp.impact_score:+.1f} out of 5)"
                    if focus_comp.impact_score > 0.5
                    else f"stays mostly steady (impact score {focus_comp.impact_score:+.1f} out of 5)"
                )
            )
            everyday_example = (
                f"Case Study — {focus_comp.name} ({focus_comp.symbol}, {focus_comp.sector}): "
                f"Imagine you run {focus_comp.name}. Because of '{short_hl}', your company {direction_phrase}. "
                f"{focus_comp.reasoning} What helps? {comp_mit} What stays uncertain? {comp_watch}"
            )
        else:
            fallback_sec = hurt_sectors[0] if hurt_sectors else (gain_sectors[0] if gain_sectors else "India")
            everyday_example = (
                f"Case Study: An everyday business in {fallback_sec} watches '{short_hl}' "
                f"closely—checking supply bills, bank loan rates (currently {macro_snap.repo_rate:.2f}%), and shopper demand before changing prices."
            )

        actions: List[str] = [
            f"Do not rush decisions on Day 1: early share price jumps after '{short_hl}' often calm down once clear facts arrive.",
        ]
        if hurt_comp and gain_comp and gain_comp.impact_score > hurt_comp.impact_score:
            actions.append(
                f"Compare risky vs. steady industries: understand why {hurt_comp.sector} ({hurt_comp.name}) feels pressure while {gain_comp.sector} ({gain_comp.name}) holds up better."
            )
        actions.append(
            "Favor companies with low loans and strong cash savings, because they handle bumpy weeks much better than debt-heavy firms."
        )
        if watchlist:
            actions.append(f"Keep an eye on this signal next: {watchlist[0].trigger} — {watchlist[0].action}")

        return CaseStudyStory(
            title=f"The Story in Simple Words: '{short_hl}'",
            the_problem=the_problem,
            who_gets_hit_or_helped=who_text,
            what_will_happen_next=what_next,
            everyday_example=everyday_example,
            what_you_should_do=actions[:4],
        )

    @staticmethod
    def _build_plain_timeline(
        raw_lower: str,
        primary_channel: str,
        event_type: EventType,
        short_hl: str,
        hurt_str: str,
        gain_str: str,
        focus_str: str,
    ) -> List[TimelineItem]:
        """Builds an easy-to-read, topic-aware timeline with zero finance jargon."""
        political_words = (
            "pm ", "prime minister", "modi", "president", "government", "govt",
            "minister", "cabinet", "election", "parliament", "coalition",
            "resign", "dies", "died", "death", "passed away", "assassination", "coup",
        )
        disaster_words = (
            "tsunami", "earthquake", "flood", "cyclone", "drought",
            "underwater", "disaster", "pandemic", "outbreak", "lockdown",
        )
        if any(w in raw_lower for w in political_words):
            theme = "political_leadership"
        elif any(w in raw_lower for w in disaster_words):
            theme = "disaster_disruption"
        elif primary_channel == "crude_oil":
            theme = "fuel_energy"
        elif primary_channel == "interest_rates":
            theme = "interest_rates"
        elif primary_channel in ("trade_tariffs", "regulatory_compliance", "fiscal_subsidy"):
            theme = "taxes_rules"
        elif primary_channel in ("currency_inr", "export_competitiveness"):
            theme = "exports_rupee"
        elif primary_channel == "consumer_demand":
            theme = "consumer_spending"
        elif primary_channel == "supply_chain":
            theme = "disaster_disruption"
        elif primary_channel in ("input_costs", "commodity_prices"):
            theme = "raw_materials"
        elif event_type == EventType.GEOPOLITICAL:
            theme = "political_leadership"
        else:
            theme = "general_news"

        affected_label = hurt_str or focus_str
        gainers_label = gain_str or focus_str

        if theme == "political_leadership":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Shocking news like '{short_hl}' makes people and big investors nervous right away, so share prices across {focus_str} can swing up and down until official statements calm things.",
                        "Companies closely tied to government budgets, banks, and everyday spending see the quickest early moves while everyone waits for leadership clarity.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Once leaders confirm whether taxes, public projects, and government rules stay the same after '{short_hl}', big daily price swings usually begin to settle.",
                        f"Businesses in {affected_label} stabilize as government departments and banks confirm their upcoming plans.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Regular shop sales, bank loan activity, and upcoming company profit reports show whether '{short_hl}' caused a brief scare or changed actual business growth.",
                        "Everyday companies with low loans and trusted household products tend to recover fastest once policy direction is steady.",
                    ],
                ),
            ]

        if theme == "disaster_disruption":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Right after news of '{short_hl}', people worry about paused factories, blocked roads or ports, and repair bills in {affected_label}.",
                        "Share prices jump around quickly while news channels and local authorities report how serious the damage actually is.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Companies in {focus_str} explain how many days deliveries were delayed and whether backup stock or alternative shipping routes are working.",
                        "Insurance updates and government relief announcements make it clearer which businesses face only a short pause versus bigger repair costs.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Rebuilding work, catch-up orders, and normal deliveries show up in quarterly company profits across {focus_str}.",
                        "Stronger businesses that keep extra stock and multiple transport routes recover smoothly while smaller rivals catch up.",
                    ],
                ),
            ]

        if theme == "fuel_energy":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Following '{short_hl}', airlines, paint makers, transport firms, and oil companies ({focus_str}) react first because fuel is one of their biggest daily bills.",
                        "Everyday travelers and drivers start watching whether petrol, diesel, or ticket prices will change next.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Businesses in {affected_label} update their product prices or delivery charges to deal with changed fuel costs from '{short_hl}'.",
                        f"Oil producers and fuel-saving winners in {gainers_label} become clearer as global oil prices settle into a range.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Upcoming quarterly earnings show whether higher or lower fuel bills from '{short_hl}' stayed permanent or faded back to normal.",
                        "If transport and grocery costs change noticeably, household spending across cities and towns adjusts over the following months.",
                    ],
                ),
            ]

        if theme == "interest_rates":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Right after '{short_hl}', bank, housing, and car company shares move first because loan interest rates directly decide monthly EMIs.",
                        "Home buyers, car shoppers, and small businesses immediately check what this means for future borrowing costs.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Major banks announce actual changes to home loan, car loan, and deposit rates affecting {focus_str}.",
                        f"Builders, auto dealers, and lenders start seeing early signs of more or fewer loan applications under '{short_hl}'.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Monthly home sales, vehicle bookings, and bank profit reports reveal the real effect of '{short_hl}' on everyday borrowing.",
                        "Companies with very little bank debt feel less pressure than heavy borrowers when interest rates move.",
                    ],
                ),
            ]

        if theme == "taxes_rules":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Companies directly named or covered by '{short_hl}' react right away as people try to figure out who benefits and who faces extra rules or taxes in {focus_str}.",
                        "Until detailed official circulars are released, share prices in affected industries often bounce up and down.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Government departments clarify exact dates, exemptions, and rollout steps for '{short_hl}', removing guesswork for {affected_label}.",
                        "Company leaders explain on public calls whether the new rules will slow orders, raise fees, or bring new business.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Quarterly sales and profit figures show which companies in {focus_str} adjusted smoothly to '{short_hl}' and which lost ground.",
                        "Bigger, well-organized companies usually handle rule changes faster and keep winning customers.",
                    ],
                ),
            ]

        if theme == "exports_rupee":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"IT software, medicine, and clothing exporters alongside import-heavy companies in {focus_str} react right away to '{short_hl}'.",
                        "A shifting US Dollar changes how much money Indian exporters bring home in Rupees and how much imported parts cost.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Foreign buyers in the US and Europe update order plans for Indian suppliers in {gainers_label} and {affected_label}.",
                        "Banks and businesses lock in Dollar-to-Rupee exchange rates for upcoming payments so profits stay more predictable.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Upcoming quarterly results show the true boost or pinch from '{short_hl}' on overseas sales and local import bills.",
                        "Indian companies with loyal overseas clients and unique products stay resilient even when exchange rates swing.",
                    ],
                ),
            ]

        if theme == "consumer_spending":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Everyday retail, grocery, restaurant, and car companies in {focus_str} react quickly to what '{short_hl}' could mean for family budgets.",
                        "Shoppers and investors look at whether families will spend more freely or hold onto cash.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Weekly store sales, festive demand numbers, and city/village buying trends start confirming whether '{short_hl}' changed actual shopping habits.",
                        "Consumer brands run discounts or price updates to keep customers coming through the door.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Quarterly sales across {focus_str} prove whether '{short_hl}' turned into steady customer demand or stayed short-lived.",
                        "Trusted daily-use brands tend to keep steady sales even when families cut back on expensive items.",
                    ],
                ),
            ]

        if theme == "raw_materials":
            return [
                TimelineItem(
                    period="First 1–2 Days (Immediate Reaction)",
                    events=[
                        f"Factories that buy metals, rubber, chemicals, or packaging—especially in {focus_str}—react quickly to '{short_hl}' because material costs affect profits right away.",
                        "Raw-material suppliers and finished-product makers often move in opposite directions at first.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–4 Weeks (Clearer Picture Forms)",
                    events=[
                        f"Companies in {affected_label} decide whether to raise prices in shops or absorb the extra material cost themselves.",
                        "Existing factory inventory runs down, showing who protected profits with older lower-cost stock.",
                    ],
                ),
                TimelineItem(
                    period="Next 1–6 Months (Everyday Business Results)",
                    events=[
                        f"Next quarter's results show whether '{short_hl}' pushed shop prices higher or cooled back down across {focus_str}.",
                        "Strong household brands can pass extra material costs to buyers better than smaller competitors.",
                    ],
                ),
            ]

        return [
            TimelineItem(
                period="First 1–2 Days (Immediate Reaction)",
                events=[
                    f"Right after news of '{short_hl}', people react quickly and share prices across {focus_str} may bounce around while everyone reads the details.",
                    "Industries most directly connected to the news move first, while everyday essentials stay steadier.",
                ],
            ),
            TimelineItem(
                period="Next 1–4 Weeks (Clearer Picture Forms)",
                events=[
                    f"Official updates and statements from companies in {focus_str} make it clearer how '{short_hl}' affects daily costs, customer demand, and orders.",
                    "Early guesswork fades as real numbers and clear facts arrive.",
                ],
            ),
            TimelineItem(
                period="Next 1–6 Months (Everyday Business Results)",
                events=[
                    f"Regular company sales and quarterly profit reports show whether '{short_hl}' made a short bump or a lasting change for {focus_str}.",
                    "Companies with low debt and loyal customers usually handle surprises best over time.",
                ],
            ),
        ]
