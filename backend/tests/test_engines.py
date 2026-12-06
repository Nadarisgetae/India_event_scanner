import pytest
import asyncio
from app.engines.calibration import score_to_bucket, calculate_calibrated_company_score, summarize_market_verdict
from app.models.enums import ImpactBucket, DepthMode, TimeHorizon
from app.engines.mode_a import ModeAEngine
from app.engines.mode_b import ModeBEngine
from app.models.market_report import MarketReport
from app.models.company_report import CompanyReport


def test_score_to_bucket_classification():
    assert score_to_bucket(-4.5) == ImpactBucket.NEGATIVE_HIGH
    assert score_to_bucket(-1.8) == ImpactBucket.NEGATIVE_MODERATE
    assert score_to_bucket(0.1) == ImpactBucket.NEUTRAL
    assert score_to_bucket(1.5) == ImpactBucket.POSITIVE_MODERATE
    assert score_to_bucket(3.8) == ImpactBucket.POSITIVE_HIGH


def test_calibrated_company_score_modifiers():
    # Negative sector score: -4.0
    # Resilient company should get cushioned
    score_resilient = calculate_calibrated_company_score(
        sector_score=-4.0,
        resilience_score=80.0,
        net_debt_ebitda=0.4,
        pricing_power="high"
    )
    # Stressed company should get amplified downside
    score_stressed = calculate_calibrated_company_score(
        sector_score=-4.0,
        resilience_score=40.0,
        net_debt_ebitda=3.5,
        pricing_power="low"
    )
    assert score_resilient > score_stressed
    assert score_resilient > -4.0
    assert score_stressed < -4.0


def test_summarize_market_verdict():
    scores = [-4.0, -3.0, -1.5, 0.0, 1.2, 3.5]
    verdict = summarize_market_verdict(scores)
    assert "overall_bias" in verdict
    assert verdict["positive_sectors_count"] == 2
    assert verdict["negative_sectors_count"] == 3
    for jargon in ("Bullish", "Bearish", "Dispersion"):
        assert jargon not in verdict["overall_bias"]
        assert jargon not in verdict["volatility_regime"]


@pytest.mark.asyncio
async def test_mode_a_engine_execution_and_streaming():
    engine = ModeAEngine()
    streamed_steps = []

    def callback(step):
        streamed_steps.append(step["step_id"])

    report = await engine.run(
        event_text="Brent Crude surges 15% amid geopolitical supply disruption in Middle East",
        category="macro",
        time_horizon=TimeHorizon.SHORT_TERM,
        depth=DepthMode.STANDARD,
        stream_callback=callback
    )

    assert isinstance(report, MarketReport)
    assert report.id.startswith("MR-")
    assert len(report.sectors) > 0
    assert len(report.companies) > 0
    assert len(report.scenarios) == 3
    assert len(streamed_steps) >= 10  # A1 to A10 emitted
    # Event-specific plain-English wording checks & 1st/2nd/3rd-order ripples
    summary_low = report.executive_summary.lower()
    assert any(k in summary_low for k in ("brent", "crude", "oil"))
    assert any(any(k in ev.lower() for k in ("brent", "crude", "oil")) for item in report.timeline for ev in item.events)
    assert all("move first on volume" not in ev for item in report.timeline for ev in item.events)
    assert all("Awaiting Q-o-Q channel inventory" not in (g or "") for c in report.companies for g in c.data_gaps)
    assert all("tertiary linkage" not in s.reason.lower() for s in report.sectors)
    directnesses = {c.directness for c in report.channels}
    assert "direct_1st_order" in directnesses
    assert "indirect_2nd_order" in directnesses
    assert "tertiary_3rd_order" in directnesses
    assert sum(1 for s in report.sectors if abs(s.score) >= 0.5) >= 8


@pytest.mark.asyncio
async def test_mode_a_positive_reversal_and_event_specificity():
    engine = ModeAEngine()
    report = await engine.run(
        event_text="RBI cuts repo rate by 50 bps to boost housing and auto demand",
        category="monetary_policy",
        depth=DepthMode.QUICK,
    )
    assert any("rbi" in w.trigger.lower() or "loan" in w.trigger.lower() or "rate" in w.trigger.lower() for w in report.watchlist)
    assert all("India VIX crossing above 22.0" not in w.trigger for w in report.watchlist)
    assert all("Quantified parameters referenced" not in f for f in report.event.key_facts)


@pytest.mark.asyncio
async def test_mode_a_political_event_plain_english_no_input_cost_mismatch():
    engine = ModeAEngine()
    report = await engine.run(
        event_text="PM Narendra Modi DIES",
        category="macro",
        depth=DepthMode.QUICK,
    )
    channel_ids = [c.channel_id for c in report.channels]
    assert "input_costs" not in channel_ids
    assert any(cid in channel_ids for cid in ("fiscal_subsidy", "regulatory_compliance", "currency_inr"))
    assert sum(1 for s in report.sectors if abs(s.score) >= 0.5) >= 10
    timeline_text = " ".join(ev for item in report.timeline for ev in item.events).lower()
    assert "move first on volume" not in timeline_text
    assert "raw material" not in timeline_text


@pytest.mark.asyncio
async def test_mode_a_live_ai_synthesis_integration(monkeypatch):
    from app.engines.mode_a import _ModeAAISynthesis, _AISectorAdjustment, _AICompanyHighlight, _AITimelineStage, _AIWatchlistEntry
    from app.gateway.key_pool import key_pool

    class _FakeGateway:
        async def chat(self, messages, schema=None, max_attempts=2, temperature=0.2, max_tokens=None, on_event=None):
            if on_event:
                on_event("Success via key1 using deepseek/deepseek-r1:free")
            if schema and schema.__name__ == "_ParsedEventLLMOutput":
                return schema(
                    headline="PM sudden passing triggers market uncertainty",
                    event_type="geopolitical",
                    magnitude="extreme",
                    duration="medium",
                    certainty="high",
                    direction_for_india="negative",
                    key_facts=["Sudden leadership transition creates policy uncertainty"],
                    unknowns=["Who takes charge next and how quickly stability returns"],
                    channels=[
                        {"channel_id": "fiscal_subsidy", "direction": "negative", "strength": 5, "order": 1, "reason": "Uncertainty pauses big public spending."},
                        {"channel_id": "currency_inr", "direction": "negative", "strength": 4, "order": 2, "reason": "Foreign investors pull money out briefly."},
                        {"channel_id": "consumer_demand", "direction": "negative", "strength": 3, "order": 3, "reason": "Families hold back big purchases briefly."},
                    ],
                )
            return _ModeAAISynthesis(
                executive_summary="AI Big Picture: Leadership shock hits government-linked builders first (1st-order), weakens the Rupee (2nd-order), and makes families delay big purchases (3rd-order).",
                sector_adjustments=[_AISectorAdjustment(sector="Banking", score_delta=-1.2, reason="Banks see cautious lending until policy clarity returns.")],
                company_highlights=[_AICompanyHighlight(symbol="HDFCBANK", reasoning="HDFC Bank faces short-term caution on slower new loans.", mitigant="Strong household deposits cushion funding.", watch_factor="Watch RBI liquidity steps.")],
                timeline=[
                    _AITimelineStage(period="First 1–2 Days", events=["Nervousness swings shares across banks and builders."]),
                    _AITimelineStage(period="Next 1–4 Weeks", events=["Official announcements steady market confidence."]),
                ],
                watchlist=[_AIWatchlistEntry(trigger="New leadership announcement", action="Check if public road and rail projects stay on schedule.")],
            )

    monkeypatch.setattr(key_pool, "has_keys", lambda: True)
    engine = ModeAEngine(chat_gateway=_FakeGateway())
    report = await engine.run(event_text="PM Narendra Modi DIES", depth=DepthMode.QUICK)
    assert report.appendix.call_count >= 1
    assert "deepseek/deepseek-r1:free" in report.appendix.models_used
    assert report.executive_summary.startswith("AI Big Picture:")
    assert any(s.sector == "Banking" and "cautious lending" in s.reason for s in report.sectors)
    assert any(c.symbol == "HDFCBANK" and "slower new loans" in c.reasoning for c in report.companies)
    assert report.case_study_story is not None
    assert "PM" in report.case_study_story.the_problem
    assert len(report.case_study_story.what_you_should_do) >= 2
    for jargon in ("Bullish", "Bearish", "EBITDA", "Dispersion", "basis points"):
        assert jargon not in report.case_study_story.what_will_happen_next
        assert jargon not in report.case_study_story.everyday_example


@pytest.mark.asyncio
async def test_mode_b_engine_execution_and_streaming():
    engine = ModeBEngine()
    streamed_steps = []

    def callback(step):
        streamed_steps.append(step["step_id"])

    report = await engine.run(
        symbol="ASIANPAINT",
        event_text="Brent crude spikes to $95 per barrel",
        category="macro",
        depth=DepthMode.STANDARD,
        stream_callback=callback
    )

    assert isinstance(report, CompanyReport)
    assert report.id.startswith("CR-")
    assert report.company.symbol == "ASIANPAINT"
    assert report.resilience.resilience_score > 0
    assert len(report.strategy.immediate_0_30d) > 0
    assert len(report.strategy.long_term_6_24m) > 0
    assert len(streamed_steps) >= 8  # B1 to B8 emitted
    assert report.case_study_story is not None
    assert "Asian Paints" in report.case_study_story.the_problem
    assert len(report.case_study_story.what_you_should_do) >= 2
    for jargon in ("Bullish", "Bearish", "EBITDA", "Dispersion", "basis points"):
        assert jargon not in report.case_study_story.what_will_happen_next
        assert jargon not in report.case_study_story.everyday_example
