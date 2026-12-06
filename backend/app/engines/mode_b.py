import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Optional, Callable, Dict, Any, List
from pydantic import BaseModel, Field

from app.models.enums import (
    ConfidenceLevel, TimeHorizon, DepthMode, Direction, PlanStance
)
from app.models.event import ParsedEvent, ChannelImpact
from app.models.profile import ResilienceSnapshot
from app.models.market_report import Scenario, AnalogueItem, ReportAppendix, CaseStudyStory
from app.models.company_report import (
    CompanyReport, CompanySubject, CompanyDimensionImpact, ActionItem,
    KPITracker, TriggerPoint, StrategyPlan, TechnicalView, NewsSentimentItem,
    PeerComparison, MarketView
)
from app.engines.calibration import (
    score_to_bucket,
    calculate_calibrated_company_score,
    adjust_channel_sensitivity,
)
from app.enrichment.resilience import calculate_resilience_breakdown
from app.enrichment.technicals import analyze_technicals_and_priced_in
from app.enrichment.sentiment import extract_sector_or_company_sentiment
from app.data.universe import UniverseManager, universe_manager
from app.data.company_lookup import company_lookup
from app.data.macro import MacroManager, macro_manager
from app.data.prices import PriceManager, price_manager
from app.data.fundamentals import FundamentalsManager, fundamentals_manager
from app.data.news import NewsManager, news_manager
from app.kb.kb_manager import KBManager, kb_manager
from app.gateway.chat_gateway import ChatGateway, gateway
from app.gateway.key_pool import key_pool
from app.engines.monte_carlo import MonteCarloEngine
from app.engines.event_parser import EventParser


class _ModeBAIDimension(BaseModel):
    dimension: str
    explanation: str = ""
    evidence: str = ""


class _ModeBATrigger(BaseModel):
    condition: str = ""
    then_switch_to: str = ""


class _ModeBASynthesis(BaseModel):
    dimensions: List[_ModeBAIDimension] = Field(default_factory=list)
    triggers: List[_ModeBATrigger] = Field(default_factory=list)
    plan_risks: List[str] = Field(default_factory=list)
    business_summary: str = ""
    case_study_story: Optional[CaseStudyStory] = None


class ModeBEngine:
    """
    Mode B: Company Deep-Dive Strategy Pipeline (Steps B1 to B8)
    Synthesizes an executive Defend & Capitalize strategy report for an Indian enterprise.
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
        self.mc_engine = MonteCarloEngine()
        self.event_parser = EventParser(self.kb_mgr, self.chat_gateway)

    async def run(
        self,
        symbol: str,
        event_text: str,
        category: Optional[str] = "macro",
        depth: DepthMode = DepthMode.STANDARD,
        stream_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
        parsed_event_override: Optional[ParsedEvent] = None,
        channels_override: Optional[List[ChannelImpact]] = None,
    ) -> CompanyReport:
        t0 = time.time()
        call_count = 0
        models_used: List[str] = ["deterministic-company-calibrator"]
        clean_symbol = symbol.upper().replace(".NS", "").replace(".BO", "").strip()

        def _gateway_logger(msg: str):
            nonlocal call_count
            if msg.startswith("Success via "):
                call_count += 1
                if " using " in msg:
                    m_name = msg.split(" using ", 1)[1].strip()
                    if m_name and m_name not in models_used:
                        models_used.insert(0, m_name)
            elif msg.startswith("Cache hit"):
                call_count += 1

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

        # ----------------------------------------------------
        # Step B1: Company Exposure Profile Loading
        # ----------------------------------------------------
        await emit("B1", "Company Exposure Profile Ingestion", "in_progress", f"Resolving metadata and sector priors for {clean_symbol}...")
        comp_meta = self.universe_mgr.get_by_symbol(clean_symbol)
        if comp_meta is None:
            comp_meta = await company_lookup.resolve_company(symbol)
            if comp_meta is not None and hasattr(self.universe_mgr, "upsert_company"):
                self.universe_mgr.upsert_company(comp_meta)
        comp_name = comp_meta.name if comp_meta else clean_symbol
        comp_sector = comp_meta.sector if comp_meta else "Capital Goods"
        comp_sub = (comp_meta.sub_industry if comp_meta and comp_meta.sub_industry else "Core Operations")
        tags_lower = [t.lower() for t in (comp_meta.tags or [])] if comp_meta else []
        comp_pricing_power = "high" if any("pricing_power" in t or "moat" in t for t in tags_lower) else "medium"

        profile = self.kb_mgr.build_company_exposure_profile(
            symbol=clean_symbol,
            name=comp_name,
            sector=comp_sector,
            sub_industry=comp_sub,
            pricing_power=comp_pricing_power,
        )
        await emit("B1", "Company Exposure Profile Ingestion", "completed", f"Loaded profile for {comp_name} ({comp_sector})", {"profile": profile.model_dump()})

        # ----------------------------------------------------
        # Step B2: Live Fundamentals & Balance Sheet Ingestion
        # ----------------------------------------------------
        await emit("B2", "Live Fundamentals Ingestion", "in_progress", f"Querying balance sheet and leverage ratios for {clean_symbol}...")
        fh = await self.fund_mgr.get_financial_health(clean_symbol)
        profile.financial_health = fh
        await emit("B2", "Live Fundamentals Ingestion", "completed", f"Retrieved fundamentals: Net Debt/EBITDA={fh.net_debt_ebitda:.2f}x, OPM={fh.operating_margin:.1f}%, Int Cov={fh.interest_coverage:.1f}x", {"financials": fh.model_dump()})

        # ----------------------------------------------------
        # Step B3: Price Action, Technicals & Priced-in Scan
        # ----------------------------------------------------
        await emit("B3", "Price Action & Technicals Scan", "in_progress", f"Scanning price momentum and priced-in indicators for {clean_symbol}...")
        tech_data = await analyze_technicals_and_priced_in(clean_symbol, self.price_mgr)
        current_price = tech_data.get("current_price", 1000.0)
        priced_in_note = tech_data.get("priced_in_reason", "Price action reflects balanced baseline expectations.")
        await emit("B3", "Price Action & Technicals Scan", "completed", f"Technical scan complete: {tech_data.get('technical_posture', 'Neutral')} (RSI: {tech_data.get('rsi_14', 50):.1f})", {"technicals": tech_data})

        # ----------------------------------------------------
        # Step B4: Operational Transmission Channel Mapping
        # ----------------------------------------------------
        await emit("B4", "Operational Transmission Mapping", "in_progress", f"Mapping event transmission into {clean_symbol}'s P&L dimensions...")
        if parsed_event_override is not None:
            parsed_event = parsed_event_override
            parse_source = "user_confirmed"
            parsed_channels = channels_override or []
            if not parsed_channels:
                _, parsed_channels, parse_source = await self.event_parser.parse(
                    event_text, category=category, on_gateway_event=_gateway_logger
                )
        else:
            parsed_event, parsed_channels, parse_source = await self.event_parser.parse(
                event_text, category=category, on_gateway_event=_gateway_logger
            )
            if channels_override:
                parsed_channels = channels_override

        if parse_source == "llm":
            models_used.insert(0, "openrouter/free-tier")

        # Weighted sector sensitivity across active event channels
        sens_map = self.kb_mgr.get_sector_sensitivities(comp_sector)
        raw_lower = (parsed_event.raw_input or parsed_event.headline or "").lower()
        sens_vals: List[float] = []
        primary_cid = (parsed_channels[0].channel_id or "input_costs") if parsed_channels else "input_costs"

        for idx, ch in enumerate(parsed_channels):
            cid = ch.channel_id or ""
            if cid in sens_map:
                adj = adjust_channel_sensitivity(
                    cid,
                    sens_map[cid]["sensitivity"],
                    ch.direction,
                    parsed_event.direction_for_india,
                    raw_lower,
                )
                order = ch.directness or ("direct_1st_order" if idx == 0 else "indirect_2nd_order")
                weight = 1.0 if order == "direct_1st_order" else (0.45 if order == "indirect_2nd_order" else 0.22)
                sens_vals.append(adj * weight)

        primary_sens = round(max(-5.0, min(5.0, sum(sens_vals))), 2) if sens_vals else 0.0

        # Build intersecting company channels
        profile_exp_map = {e.channel_id: e for e in profile.exposures}
        channels: List[ChannelImpact] = []
        for ch in parsed_channels:
            cid = ch.channel_id or ""
            exp = profile_exp_map.get(cid)
            if exp or len(channels) == 0:
                strength = max(1, min(5, int(round(abs(exp.historical_sensitivity))) if exp else ch.strength))
                channels.append(
                    ChannelImpact(
                        channel=ch.channel or ch.name or cid,
                        channel_id=cid,
                        name=ch.name or ch.channel,
                        active=True,
                        direction=ch.direction,
                        strength=strength,
                        intensity=exp.historical_sensitivity if exp else ch.intensity,
                        speed=ch.speed or "immediate",
                        directness=ch.directness or "direct_1st_order",
                        reason=exp.description if exp else ch.reason,
                        narrative=exp.description if exp else ch.narrative,
                    )
                )

        # Unified 5-factor resilience score used across calibration and report output
        res_breakdown = calculate_resilience_breakdown(fh)
        r_score_float = float(res_breakdown["resilience_score"])
        r_score = int(round(r_score_float))
        r_band = "high" if r_score >= 70 else ("medium" if r_score >= 50 else "low")

        # Calculate calibrated company impact score
        comp_score = calculate_calibrated_company_score(
            sector_score=primary_sens,
            resilience_score=r_score_float,
            net_debt_ebitda=fh.net_debt_ebitda,
            pricing_power=profile.pricing_power
        )

        margin_tone = "tailwind" if comp_score > 0.2 else ("headwind" if comp_score < -0.2 else "variance")
        dimensions = [
            CompanyDimensionImpact(
                dimension="Gross Margin & Input Cost Spread",
                impact=round(max(min(comp_score * 0.6, 3.0), -3.0), 1),
                explanation=f"Direct transmission in {comp_sector} via {primary_cid.replace('_', ' ')}. Pass-through subject to competitive intensity.",
                evidence=f"Calibrated sector sensitivity of {primary_sens:+0.1f} against active event channels.",
                magnitude_estimate=f"Estimated {abs(comp_score)*30:.0f} to {abs(comp_score)*50:.0f} bps margin {margin_tone}",
                timing=TimeHorizon.IMMEDIATE,
                confidence=ConfidenceLevel.HIGH
            ),
            CompanyDimensionImpact(
                dimension="Revenue & End-User Demand",
                impact=round(max(min(comp_score * 0.4, 3.0), -3.0), 1),
                explanation="End-market consumption elasticity and volume growth across distribution touchpoints.",
                evidence=f"Market positioning in {comp_sub} governs demand elasticity.",
                magnitude_estimate="Moderate volume sensitivity",
                timing=TimeHorizon.SHORT_TERM,
                confidence=ConfidenceLevel.MEDIUM
            ),
            CompanyDimensionImpact(
                dimension="Working Capital & Liquidity",
                impact=round(max(min(comp_score * 0.3, 3.0), -3.0), 1),
                explanation=f"Inventory holding cost and credit terms. Balance sheet leverage at {fh.net_debt_ebitda:.2f}x.",
                evidence=f"Interest coverage of {fh.interest_coverage:.1f}x frames solvency buffer.",
                magnitude_estimate="Working capital cycle variance +/- 10 days",
                timing=TimeHorizon.SHORT_TERM,
                confidence=ConfidenceLevel.HIGH
            )
        ]
        await emit("B4", "Operational Transmission Mapping", "completed", f"Mapped {len(dimensions)} core operational dimensions", {"dimensions": [d.model_dump() for d in dimensions]})

        # ----------------------------------------------------
        # Step B5: Resilience Score & Solvency Stress-Testing
        # ----------------------------------------------------
        await emit("B5", "Resilience & Solvency Stress-Testing", "in_progress", "Calculating explainable resilience breakdown and capital buffer...")
        res_snapshot = ResilienceSnapshot(
            score=r_score,
            band=r_band,
            strengths=res_breakdown["strengths"],
            weaknesses=res_breakdown["vulnerabilities"],
            ratios={
                "Net Debt/EBITDA": f"{fh.net_debt_ebitda:.2f}x",
                "Interest Coverage": f"{fh.interest_coverage:.1f}x",
                "Operating Margin": f"{fh.operating_margin:.1f}%",
                "ROE": f"{fh.roe:.1f}%"
            },
            resilience_score=r_score_float,
            financial_health_score=r_score_float,
            pricing_power_rating=profile.pricing_power,
            market_position="Leader / Tier-1 Established Franchise",
            key_strengths=res_breakdown["strengths"],
            key_vulnerabilities=res_breakdown["vulnerabilities"]
        )
        await emit("B5", "Resilience & Solvency Stress-Testing", "completed", f"Resilience score: {res_snapshot.resilience_score}/100 ({res_breakdown['grade']})", {"resilience": res_breakdown})

        # ----------------------------------------------------
        # Step B6 & B7: Defend & Capitalize Strategic Levers Formulation
        # ----------------------------------------------------
        await emit("B6", "Defend Strategic Levers Formulation", "in_progress", "Selecting channel-matched defensive levers from KB library...")
        stance = PlanStance.DEFEND if comp_score < -1.0 else (PlanStance.CAPITALIZE if comp_score > 1.0 else PlanStance.BALANCED)

        defend_raw = self.kb_mgr.get_levers(strategy_type="defend", channel=primary_cid)
        cap_raw = self.kb_mgr.get_levers(strategy_type="capitalize", channel=primary_cid)

        immediate_actions: List[ActionItem] = []
        short_term_actions: List[ActionItem] = []
        long_term_actions: List[ActionItem] = []

        if stance == PlanStance.CAPITALIZE:
            for item in cap_raw[:2]:
                immediate_actions.append(ActionItem(
                    action=f"Initiate {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Accelerates market share and pricing capture from tailwinds.",
                    risk="Execution bottlenecks or premature working capital commitment."
                ))
            for item in defend_raw[:2]:
                short_term_actions.append(ActionItem(
                    action=f"Deploy {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Locks in cost discipline while scaling volume.",
                    risk="Requires inter-departmental coordination."
                ))
            for item in cap_raw[2:5]:
                long_term_actions.append(ActionItem(
                    action=f"Scale {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Compounds structural advantage over weakened peers.",
                    risk="Capital allocation overrun risk."
                ))
        else:
            for item in defend_raw[:2]:
                immediate_actions.append(ActionItem(
                    action=f"Execute {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Preserves EBITDA margin by mitigating initial channel shock.",
                    risk="Short-term distributor friction or contractual lock-in."
                ))
            for item in defend_raw[2:4]:
                short_term_actions.append(ActionItem(
                    action=f"Deploy {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Protects liquidity runway and lowers fixed overheads.",
                    risk="Requires inter-departmental coordination."
                ))
            for item in cap_raw[:3]:
                long_term_actions.append(ActionItem(
                    action=f"Initiate {item['name']}",
                    lever=item["id"],
                    why=item["why"],
                    owner=item["owner"],
                    cost_effort=item["cost_effort"],
                    expected_effect="Captures incremental profitable market share once macro volatility normalizes.",
                    risk="Requires disciplined capital execution and milestone monitoring."
                ))

        await emit("B6", "Defend Strategic Levers Formulation", "completed", f"Formulated {len(immediate_actions) + len(short_term_actions)} near-term & operational levers")
        await emit("B7", "Capitalize Strategic Levers Formulation", "in_progress", "Formulating long-term competitive positioning and KPI triggers...")

        kpis = [
            KPITracker(kpi="Consolidated Gross Margin", target="> Maintain within -50 bps of baseline", frequency="Monthly"),
            KPITracker(kpi="Cash Flow from Operations Conversion", target="> 80% of reported EBITDA", frequency="Quarterly"),
            KPITracker(kpi="Net Debt to EBITDA Ratio", target=f"< {max(fh.net_debt_ebitda, 1.5):.2f}x", frequency="Quarterly")
        ]

        short_hl = (parsed_event.headline or parsed_event.title or event_text[:70]).rstrip(".")
        ch_trigger_map = {
            "crude_oil": ("Oil or fuel prices ease by more than 8%", "Step up production and pass savings into festive volume"),
            "currency_inr": ("Rupee stabilizes within 2% of recent levels", "Unwind costly extra foreign currency buffers"),
            "interest_rates": ("RBI cuts or pauses loan interest rates", "Offer easier EMI or customer financing schemes"),
            "fiscal_subsidy": ("Government confirms steady budget and project rollout", f"Lock in new public contracts for {comp_name}"),
            "regulatory_compliance": ("Regulators issue final rule clarity or approvals", f"Resume delayed launches and clearances at {comp_name}"),
            "supply_chain": ("Shipping times and parts availability normalize", "Trim expensive emergency buffer stock"),
        }
        trig_1_cond, trig_1_act = ch_trigger_map.get(
            primary_cid,
            (f"Conditions around '{short_hl}' stabilize cleanly", f"Shift {comp_name} from cautious defence to steady growth"),
        )
        triggers = [
            TriggerPoint(condition=trig_1_cond, then_switch_to=trig_1_act),
            TriggerPoint(condition=f"Secondary costs or demand tighten sharply after '{short_hl}'", then_switch_to=f"Activate backup suppliers and pause non-essential spending at {comp_name}"),
        ]

        plan_risks = [
            f"Situation in '{short_hl}' lasts longer than expected",
            f"Slow recovery in customer orders across {comp_sector}",
        ]

        strategy_plan = StrategyPlan(
            stance=stance,
            immediate_0_30d=immediate_actions,
            short_term_1_6m=short_term_actions,
            long_term_6_24m=long_term_actions,
            kpis_to_track=kpis,
            trigger_points=triggers,
            plan_risks=plan_risks,
            assumptions=["Operating supply lines remain functional without extended plant shutdowns", "Working capital lines remain unencumbered"]
        )
        await emit("B7", "Capitalize Strategic Levers Formulation", "completed", f"Synthesized strategy plan: {stance.value.upper()} stance with {len(kpis)} tracking KPIs")

        # ----------------------------------------------------
        # Step B8: Executive Strategy Report Assembly
        # ----------------------------------------------------
        await emit("B8", "Executive Strategy Report Assembly", "in_progress", f"Assembling final executive company report for {clean_symbol}...")
        macro_snap = await self.macro_mgr.get_latest_macro_snapshot()

        # Sector peers comparison calibrated by each peer's resilience band & tags
        peers: List[PeerComparison] = []
        all_comps = self.universe_mgr.get_by_sector(comp_sector)
        for p in all_comps:
            if p.symbol.upper() != clean_symbol:
                p_band = (p.resilience_band or "medium").lower()
                p_res = 82.0 if p_band == "high" else (42.0 if p_band == "low" else 65.0)
                p_nd = 0.5 if p_band == "high" else (2.5 if p_band == "low" else 1.2)
                p_tags = [t.lower() for t in (p.tags or [])]
                p_pp = "high" if any("pricing_power" in t or "moat" in t for t in p_tags) else "medium"
                p_score = calculate_calibrated_company_score(primary_sens, p_res, p_nd, p_pp)
                peers.append(PeerComparison(
                    symbol=p.symbol,
                    name=p.name,
                    impact_score=p_score,
                    bucket=score_to_bucket(p_score),
                    better_than_subject=(p_score > comp_score)
                ))
            if len(peers) >= 3:
                break

        # News sentiment
        sentiment_data = await extract_sector_or_company_sentiment(comp_name, self.news_mgr, limit=3)
        raw_sent_label = (sentiment_data.get("sentiment_label") or "").lower()
        mapped_sent = "positive" if "bullish" in raw_sent_label else ("negative" if "bearish" in raw_sent_label else "neutral")
        raw_sent_score = abs(float(sentiment_data.get("sentiment_score", 0.0) or 0.0))
        mapped_mat = "high" if raw_sent_score >= 0.4 else ("medium" if raw_sent_score >= 0.15 else "low")
        news_items = [
            NewsSentimentItem(
                headline=hl,
                source="Indian Financial Media",
                date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                sentiment=mapped_sent,
                materiality=mapped_mat,
            )
            for hl in sentiment_data.get("top_headlines", [])
        ]

        posture_lower = (tech_data.get("technical_posture") or "neutral").lower()
        canonical_bias = "bullish" if "bullish" in posture_lower else ("bearish" if "bearish" in posture_lower else "neutral")

        market_view = MarketView(
            technicals=[
                TechnicalView(
                    period="1D",
                    chart_data=[],
                    bias=canonical_bias,
                    key_levels={"dma_50": tech_data.get("dma_50") or current_price, "dma_200": tech_data.get("dma_200") or current_price}
                )
            ],
            priced_in_note=priced_in_note,
            news_sentiment=news_items
        )

        scenarios = [
            Scenario(
                name="Aggressive Mitigation",
                narrative="Management rapidly passes through 80%+ of cost increases; market valuation holds.",
                triggers=["Timely price hike announcement across distributor network"],
                bucket_shifts=[{"from": "Negative Moderate", "to": "Neutral"}]
            ),
            Scenario(
                name="Protracted Margin Squeeze",
                narrative="Intense peer price-cutting prevents pricing pass-through, eroding operating margins.",
                triggers=["Competitor initiates discount promotions"],
                bucket_shifts=[{"from": "Negative Moderate", "to": "Negative High"}]
            )
        ]

        analogues = [
            AnalogueItem(
                event=pe["title"],
                date=pe["date"],
                outcome=pe["benchmark_outcome"],
            )
            for pe in self.kb_mgr.find_similar_past_events(
                event_title=parsed_event.title or parsed_event.headline,
                event_type=parsed_event.event_type.value,
                limit=2,
            )
        ]

        business_summary = f"Leading Indian company in {comp_sector} ({comp_sub})."
        ai_b_story: Optional[CaseStudyStory] = None
        if key_pool.has_keys():
            try:
                ai_b: _ModeBASynthesis = await asyncio.wait_for(
                    self.chat_gateway.chat(
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "You are analyzing a single Indian company's reaction to news in simple everyday English (no finance jargon like EBITDA, margins, valuations, or basis points). "
                                    "Return ONLY valid JSON matching the schema with: "
                                    "business_summary (1-2 simple sentences on how this company fits the event), "
                                    "dimensions (matching explanations for Costs, Customer Demand, and Cash & Loans), "
                                    "triggers (2 concrete if/then business triggers specific to this company & event), "
                                    "plan_risks (2 plain-English risks), "
                                    "and case_study_story (with title, the_problem, who_gets_hit_or_helped, what_will_happen_next, everyday_example, and what_you_should_do list written as a relatable case study for non-financial readers)."
                                ),
                            },
                            {
                                "role": "user",
                                "content": (
                                    f"Company: {comp_name} ({clean_symbol}), Industry: {comp_sector}\n"
                                    f"Event: {parsed_event.headline}\n"
                                    f"Impact Score: {comp_score:+.1f}/5 | Stance: {stance.value}\n"
                                    f"Live Macro: Nifty={macro_snap.nifty50:.1f}, USD/INR={macro_snap.usdinr:.2f}, Crude=${macro_snap.brent_crude:.1f}\n"
                                    f"Recent News: {'; '.join(sentiment_data.get('top_headlines', [])[:3])}"
                                ),
                            },
                        ],
                        schema=_ModeBASynthesis,
                        max_attempts=2,
                        temperature=0.2,
                        on_event=_gateway_logger,
                    ),
                    timeout=35.0,
                )
                if ai_b.business_summary:
                    business_summary = ai_b.business_summary.strip()
                if ai_b.triggers and len(ai_b.triggers) >= 2:
                    strategy_plan.trigger_points = [
                        TriggerPoint(condition=t.condition, then_switch_to=t.then_switch_to)
                        for t in ai_b.triggers[:3]
                        if t.condition and t.then_switch_to
                    ]
                if ai_b.plan_risks:
                    strategy_plan.plan_risks = [r for r in ai_b.plan_risks[:3] if r]
                for idx_d, dim in enumerate(dimensions):
                    if idx_d < len(ai_b.dimensions) and ai_b.dimensions[idx_d].explanation:
                        dim.explanation = ai_b.dimensions[idx_d].explanation.strip()
                        if ai_b.dimensions[idx_d].evidence:
                            dim.evidence = ai_b.dimensions[idx_d].evidence.strip()
                if ai_b.case_study_story and ai_b.case_study_story.the_problem:
                    ai_b_story = ai_b.case_study_story
            except Exception as exc:
                _gateway_logger(f"Mode B AI synthesis fallback: {exc}")

        mc_sim = self.mc_engine.simulate_company_shock(
            symbol=clean_symbol,
            financial_health=fh,
            profile=profile,
            channels=channels,
            simulations_count=10000
        )

        default_b_story = self._build_company_case_study_story(
            comp_name=comp_name,
            clean_symbol=clean_symbol,
            comp_sector=comp_sector,
            short_hl=short_hl,
            comp_score=comp_score,
            stance=stance,
            channels=channels,
            r_score=r_score,
            r_band=r_band,
            fh=fh,
            peers=peers,
            strategy_plan=strategy_plan,
            mc_sim=mc_sim,
        )
        if ai_b_story:
            company_story = CaseStudyStory(
                title=ai_b_story.title or default_b_story.title,
                the_problem=ai_b_story.the_problem or default_b_story.the_problem,
                who_gets_hit_or_helped=ai_b_story.who_gets_hit_or_helped or default_b_story.who_gets_hit_or_helped,
                what_will_happen_next=ai_b_story.what_will_happen_next or default_b_story.what_will_happen_next,
                everyday_example=ai_b_story.everyday_example or default_b_story.everyday_example,
                what_you_should_do=ai_b_story.what_you_should_do or default_b_story.what_you_should_do,
            )
        else:
            company_story = default_b_story

        appendix = ReportAppendix(
            models_used=models_used,
            prompt_versions=["v2.4-company-b"],
            call_count=call_count,
            generation_time_seconds=round(time.time() - t0, 2),
            depth=depth,
            generated_at=datetime.now(timezone.utc).isoformat()
        )

        report = CompanyReport(
            id=f"CR-{uuid.uuid4().hex[:8]}",
            type="company",
            company=CompanySubject(
                symbol=clean_symbol,
                name=comp_name,
                sector=comp_sector,
                price=current_price,
                impact_score=comp_score,
                business_summary=business_summary
            ),
            event=parsed_event,
            channels=channels,
            dimensions=dimensions,
            resilience=res_snapshot,
            market_view=market_view,
            macro_backdrop=macro_snap,
            peers=peers,
            strategy=strategy_plan,
            scenarios=scenarios,
            analogues=analogues,
            limitations=[
                "Sensitivity estimates rely on trailing 12-month balance sheet disclosures and 12-channel sector priors.",
                "Unannounced intra-quarter pricing hikes or hedging gains may dampen modeled impact."
            ],
            case_study_story=company_story,
            appendix=appendix,
            monte_carlo=mc_sim
        )

        await emit("B8", "Executive Strategy Report Assembly", "completed", f"Company Report {report.id} ready", {"report_id": report.id})
        return report

    @staticmethod
    def _build_company_case_study_story(
        comp_name: str,
        clean_symbol: str,
        comp_sector: str,
        short_hl: str,
        comp_score: float,
        stance: PlanStance,
        channels: List[ChannelImpact],
        r_score: int,
        r_band: str,
        fh: Any,
        peers: List[PeerComparison],
        strategy_plan: StrategyPlan,
        mc_sim: Any,
    ) -> CaseStudyStory:
        """Builds a plain-English case study summarizing the full story for the selected company."""
        first_ch = channels[0].channel.lower() if channels else "industry costs and rules"
        ch_reason = channels[0].reason if channels and channels[0].reason else f"this news directly connects to {comp_sector}"

        the_problem = (
            f"This report looks at how '{short_hl}' affects {comp_name} ({clean_symbol}), which operates in India's {comp_sector} industry. "
            f"In everyday terms, the main link is {first_ch}—because {ch_reason[0].lower() + ch_reason[1:] if len(ch_reason) > 1 else ch_reason}"
        )

        cushion_desc = (
            "a strong financial cushion (manageable loans and healthy cash flow)"
            if r_band == "high" or r_score >= 70
            else ("a moderate financial cushion" if r_band == "medium" else "tighter financial breathing room due to higher loans or thinner profits")
        )
        direction_desc = (
            f"faces clear pressure (impact score {comp_score:+.1f} out of 5)"
            if comp_score <= -0.5
            else (
                f"stands to benefit (impact score {comp_score:+.1f} out of 5)"
                if comp_score >= 0.5
                else f"sees only mild direct impact (impact score {comp_score:+.1f} out of 5)"
            )
        )
        peer_names = ", ".join(p.name for p in peers[:2]) if peers else f"other {comp_sector} companies"
        who_text = (
            f"{comp_name} currently {direction_desc}, while carrying {cushion_desc} (strength score {r_score}/100). "
            f"Compared with peers like {peer_names}, a company's debt level and brand strength decide whether it bends or bounces back faster."
        )

        runway_months = round(float(getattr(mc_sim, "cash_runway_months_p5", 12.0)), 1) if mc_sim else 12.0
        what_next = (
            f"Over the next few weeks, {comp_name}'s daily costs, customer demand, and borrowing conditions will show the real effect of '{short_hl}'. "
            f"Even in a tougher stress scenario, our check estimates {comp_name} has roughly {runway_months} months of cash runway while it adjusts prices or spending. "
            f"If the news fades quickly, pressure eases; if it drags on, stronger leaders usually protect or grow market share."
        )

        first_step = (
            strategy_plan.immediate_0_30d[0].action
            if strategy_plan.immediate_0_30d
            else "Protect everyday cash flow and review supplier contracts"
        )
        later_step = (
            strategy_plan.long_term_6_24m[0].action
            if strategy_plan.long_term_6_24m
            else "Invest carefully once conditions clear up"
        )
        posture_word = (
            "play it safe and protect cash first"
            if stance == PlanStance.DEFEND
            else ("lean in and win new customers" if stance == PlanStance.CAPITALIZE else "stay balanced—watch costs while staying ready for growth")
        )
        everyday_example = (
            f"Case Study — Inside {comp_name}: Put yourself in the manager's chair at {comp_name} after '{short_hl}'. "
            f"The smart playbook right now is to {posture_word}. First (next 30 days), the team focuses on steps like '{first_step}'. "
            f"Later (6–24 months), as the dust settles, it shifts toward '{later_step}'."
        )

        actions: List[str] = [
            f"Watch how '{short_hl}' develops over the next 2–4 weeks before jumping to conclusions about {comp_name}.",
            f"Check {comp_name}'s quarterly announcements for signs of '{first_step}' or customer price changes.",
        ]
        if strategy_plan.trigger_points:
            tp = strategy_plan.trigger_points[0]
            actions.append(f"Key turning point to watch: if '{tp.condition}', expect {comp_name} to '{tp.then_switch_to}'.")
        if peers:
            actions.append(f"Compare {comp_name} alongside rivals like {peer_names} to see which business handles the news best.")

        return CaseStudyStory(
            title=f"The Complete Story for {comp_name} ({clean_symbol})",
            the_problem=the_problem,
            who_gets_hit_or_helped=who_text,
            what_will_happen_next=what_next,
            everyday_example=everyday_example,
            what_you_should_do=actions[:4],
        )
