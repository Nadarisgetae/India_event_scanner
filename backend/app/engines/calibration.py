import math
from typing import List, Dict, Any
from app.models.enums import ImpactBucket, Direction

_TAILWIND_CHANNELS = {
    "fiscal_subsidy",
    "consumer_demand",
    "export_competitiveness",
    "substitution",
}


def adjust_channel_sensitivity(
    channel_id: str,
    raw_sensitivity: float,
    channel_direction: Direction,
    india_direction: Direction = Direction.MIXED,
    raw_text_lower: str = "",
) -> float:
    """
    Reconciles a KB matrix prior with event shock polarity across all 12 canonical channels:
    - Cost/friction/shock channels in sector_matrix.csv encode an escalation/adverse shock
      (e.g., crude spike, rate hike, tariff hike, INR depreciation, shipping disruption).
      Under beneficial reversals (Direction.POSITIVE or explicit easing/cut keywords), signs invert.
    - Demand/tailwind channels encode expansion (fiscal capex push, strong demand, AI transition).
      Under contraction shocks (Direction.NEGATIVE), signs invert.
    """
    cid = (channel_id or "").strip().lower()
    s = float(raw_sensitivity)

    if cid in _TAILWIND_CHANNELS:
        if channel_direction == Direction.NEGATIVE:
            return -s
        return s

    is_easing_rate = cid == "interest_rates" and ("cut" in raw_text_lower or "easing" in raw_text_lower or "accommodative" in raw_text_lower)
    is_crude_drop = cid == "crude_oil" and any(w in raw_text_lower for w in ("crash", "drop", "slump", "fall", "plunge", "soften"))
    if channel_direction == Direction.POSITIVE or (india_direction == Direction.POSITIVE and (is_easing_rate or is_crude_drop)):
        return -s
    return s


def score_to_bucket(score: float) -> ImpactBucket:
    """
    Classifies a numerical impact score (-5.0 to +5.0) into one of the 5 canonical buckets:
      - Negative High: score <= -3.0
      - Negative Moderate: -3.0 < score <= -0.5
      - Neutral: -0.5 < score < 0.5
      - Positive Moderate: 0.5 <= score < 3.0
      - Positive High: score >= 3.0
    """
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return ImpactBucket.NEUTRAL
    if score <= -3.0:
        return ImpactBucket.NEGATIVE_HIGH
    elif score <= -0.5:
        return ImpactBucket.NEGATIVE_MODERATE
    elif score < 0.5:
        return ImpactBucket.NEUTRAL
    elif score < 3.0:
        return ImpactBucket.POSITIVE_MODERATE
    else:
        return ImpactBucket.POSITIVE_HIGH


def calculate_calibrated_company_score(
    sector_score: float,
    resilience_score: float,
    net_debt_ebitda: float,
    pricing_power: str = "medium"
) -> float:
    """
    Adjusts the broad sector baseline score based on company-specific balance sheet resilience,
    debt burden, and pricing power:
    - If sector faces negative impact (sector_score < 0):
        - High resilience (>= 75) and low debt (<= 1.0x) cushions downside by 25%.
        - High debt (>= 3.0x) or low resilience (<= 45) amplifies downside by 1.25x.
        - High pricing power provides +0.5 buffer (clamped <= 0.0 so a headwind never turns into a gain).
    - If sector faces positive impact (sector_score > 0):
        - High resilience and low debt yields a 1.15x upside multiplier.
        - High debt caps upside by 0.8x.
    """
    adjusted = sector_score
    pp = (pricing_power or "medium").strip().lower()

    if sector_score < 0:
        if resilience_score >= 75.0 and net_debt_ebitda <= 1.0:
            adjusted = sector_score * 0.75
        elif net_debt_ebitda >= 3.0 or resilience_score <= 45.0:
            adjusted = sector_score * 1.25

        if pp == "high":
            adjusted = min(0.0, adjusted + 0.5)
        elif pp == "low":
            adjusted -= 0.3
    elif sector_score > 0:
        if resilience_score >= 75.0 and net_debt_ebitda <= 1.0:
            adjusted = min(5.0, sector_score * 1.15)
        elif net_debt_ebitda >= 3.0:
            adjusted = sector_score * 0.8

    return round(max(min(adjusted, 5.0), -5.0), 2)


def summarize_market_verdict(sector_scores: List[float]) -> Dict[str, Any]:
    """
    Computes market-level summary statistics and high-level market bias.
    """
    if not sector_scores:
        return {
            "overall_bias": "Neutral",
            "net_market_impact": 0.0,
            "positive_sectors_count": 0,
            "negative_sectors_count": 0,
            "neutral_sectors_count": 0,
            "dispersion_index": 0.0,
            "volatility_regime": "Normal"
        }

    pos = sum(1 for s in sector_scores if s >= 0.5)
    neg = sum(1 for s in sector_scores if s <= -0.5)
    neu = len(sector_scores) - pos - neg
    avg_score = round(sum(sector_scores) / len(sector_scores), 2)

    if avg_score >= 1.0:
        bias = "Clearly Positive"
    elif avg_score >= 0.3:
        bias = "Slightly Positive"
    elif avg_score <= -1.0:
        bias = "Clearly Negative"
    elif avg_score <= -0.3:
        bias = "Slightly Negative / Cautious"
    else:
        bias = "Mixed (Some Helped, Some Hurt)"

    diffs = [abs(s - avg_score) for s in sector_scores]
    dispersion = round(sum(diffs) / len(diffs), 2)
    volatility = "Big Gap Between Industries" if dispersion >= 2.0 else "Varies by Industry"

    return {
        "overall_bias": bias,
        "net_market_impact": avg_score,
        "positive_sectors_count": pos,
        "negative_sectors_count": neg,
        "neutral_sectors_count": neu,
        "dispersion_index": dispersion,
        "volatility_regime": volatility
    }
