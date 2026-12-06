import numpy as np
from typing import List, Optional
from app.models.company_report import MonteCarloSimulation, MonteCarloBin
from app.models.profile import FinancialHealth, CompanyExposureProfile
from app.models.event import ChannelImpact, Direction


class MonteCarloEngine:
    """
    Parametric Monte Carlo Simulator for corporate earnings resilience.
    Simulates stochastic paths of commodity price, FX, and demand shocks to project
    EBITDA drawdown, Value-at-Risk (VaR), and debt covenant breach risk.
    """

    def simulate_company_shock(
        self,
        symbol: str,
        financial_health: Optional[FinancialHealth] = None,
        profile: Optional[CompanyExposureProfile] = None,
        channels: Optional[List[ChannelImpact]] = None,
        simulations_count: int = 10000,
    ) -> MonteCarloSimulation:
        rng = np.random.default_rng(42)

        # 1. Calibrate financial baseline (FinancialHealth.operating_margin is expressed as percentage, e.g., 18.0)
        base_revenue = 25000.0  # INR Cr representative baseline
        operating_margin = 0.18
        net_debt_ebitda = 1.0

        if financial_health:
            if getattr(financial_health, "operating_margin", None) is not None and financial_health.operating_margin != 0:
                operating_margin = max(-0.5, min(0.85, float(financial_health.operating_margin) / 100.0))
            if getattr(financial_health, "net_debt_ebitda", None) is not None:
                net_debt_ebitda = float(financial_health.net_debt_ebitda)

        base_ebitda = max(base_revenue * operating_margin, 100.0)
        base_cogs = base_revenue * max(0.25, 0.72 - max(0.0, operating_margin))
        base_opex = max(0.0, base_revenue - base_cogs - base_ebitda)

        debt_to_ebitda_gross = max(0.15, max(0.0, net_debt_ebitda) + 0.5)
        total_debt = base_ebitda * debt_to_ebitda_gross
        # Net-cash companies hold higher liquid reserves decoupled from gross debt
        cash_reserves = max(base_revenue * 0.12, base_ebitda * max(0.4, 1.2 - net_debt_ebitda))
        annual_interest_expense = max(total_debt * 0.085, 50.0)

        # 2. Calibrate shock parameters from active macro channels (only activate matched channels)
        comm_shock_mean = 0.0
        comm_shock_std = 0.03
        fx_shock_mean = 0.0
        fx_shock_std = 0.015
        demand_shock_mean = 0.0
        demand_shock_std = 0.025

        if channels:
            matched_any = False
            for ch in channels:
                ch_id = (getattr(ch, "channel_id", None) or getattr(ch, "channel", "") or "").lower()
                sev = float(getattr(ch, "strength", 3) or 3) / 5.0
                ch_dir = getattr(ch, "direction", Direction.NEUTRAL)
                is_pos = ch_dir == Direction.POSITIVE
                is_neg = ch_dir == Direction.NEGATIVE

                if any(k in ch_id for k in ("crude", "commodity", "input_cost")):
                    matched_any = True
                    comm_shock_mean += sev * (-0.18 if is_pos else 0.18)
                    comm_shock_std = max(comm_shock_std, abs(sev) * 0.07 + 0.03)
                elif any(k in ch_id for k in ("rupee", "currency", "fx")):
                    matched_any = True
                    fx_shock_mean += sev * (-0.04 if is_pos else 0.05)
                    fx_shock_std = max(fx_shock_std, 0.025)
                elif any(k in ch_id for k in ("rate", "demand", "export", "tariff", "fiscal", "supply")):
                    matched_any = True
                    sign = 1.0 if is_pos else (-1.0 if is_neg else -0.3)
                    demand_shock_mean += 0.04 * sev * sign
                    demand_shock_std = max(demand_shock_std, 0.035)

            if not matched_any:
                comm_shock_mean = 0.08
                demand_shock_mean = -0.02
        else:
            comm_shock_mean = 0.15
            fx_shock_mean = 0.03
            demand_shock_mean = -0.02

        # 3. Company elasticity from profile (pricing power + directional commodity/FX sign)
        pricing_power = 0.45
        import_share = 0.35
        export_revenue_fx_beta = 0.10
        comm_revenue_beta = 0.0

        if profile:
            pp_str = (getattr(profile, "pricing_power", "medium") or "medium").lower()
            pricing_power = 0.72 if pp_str == "high" else (0.25 if pp_str == "low" else 0.45)

            for exp in (getattr(profile, "exposures", []) or []):
                cid = (getattr(exp, "channel_id", "") or getattr(exp, "channel_name", "") or "").lower()
                sens = float(getattr(exp, "historical_sensitivity", 0.0) or 0.0)
                if "crude" in cid or "commodity" in cid:
                    if sens > 0:
                        comm_revenue_beta = min(0.65, sens * 0.12)
                        import_share = min(import_share, 0.15)
                    else:
                        import_share = max(import_share, min(0.85, abs(sens) * 0.15))
                elif "input_cost" in cid:
                    import_share = max(import_share, min(0.85, abs(sens) * 0.15))
                elif "currency" in cid or "export" in cid:
                    if sens > 0:
                        export_revenue_fx_beta = max(export_revenue_fx_beta, min(0.60, sens * 0.12))

        # 4. Generate N vectorized paths via thread-safe RNG
        comm_shocks = rng.normal(comm_shock_mean, comm_shock_std, size=simulations_count)
        fx_shocks = rng.normal(fx_shock_mean, fx_shock_std, size=simulations_count)
        demand_shocks = rng.normal(demand_shock_mean, demand_shock_std, size=simulations_count)

        shocked_cogs = base_cogs * (1.0 + (import_share * comm_shocks) + (0.25 * fx_shocks))
        cost_inflation = (shocked_cogs - base_cogs) / base_cogs

        shocked_revenue = base_revenue * (
            1.0
            + (pricing_power * cost_inflation)
            + (comm_revenue_beta * comm_shocks)
            + (export_revenue_fx_beta * fx_shocks)
            + demand_shocks
        )

        shocked_ebitda = shocked_revenue - shocked_cogs - base_opex
        shocked_margin_pct = (shocked_ebitda / np.maximum(shocked_revenue, 1.0)) * 100.0
        interest_coverage = shocked_ebitda / annual_interest_expense

        # 5. Summary statistics
        expected_ebitda = float(np.mean(shocked_ebitda))
        expected_margin = float(np.mean(shocked_margin_pct))
        base_margin = (base_ebitda / base_revenue) * 100.0
        margin_contraction_bps = int(round((base_margin - expected_margin) * 100.0))

        ebitda_p5 = float(np.percentile(shocked_ebitda, 5))
        ebitda_p1 = float(np.percentile(shocked_ebitda, 1))

        ebitda_drawdown_p5 = max(0.0, base_ebitda - ebitda_p5)
        ebitda_drawdown_p1 = max(0.0, base_ebitda - ebitda_p1)
        var_95_pct = float(ebitda_drawdown_p5 / base_ebitda * 100.0)
        var_99_pct = float(ebitda_drawdown_p1 / base_ebitda * 100.0)

        prob_negative_ebitda = float(np.mean(shocked_ebitda < 0) * 100.0)
        prob_covenant_breach = float(np.mean(interest_coverage < 1.5) * 100.0)

        ic_base = base_ebitda / annual_interest_expense
        ic_p5 = ebitda_p5 / annual_interest_expense

        # Dynamic cash runway factoring stressed P5 cash burn
        p5_net_annual_burn = max((annual_interest_expense - ebitda_p5), (base_opex + annual_interest_expense) * 0.25)
        monthly_burn_p5 = p5_net_annual_burn / 12.0
        cash_runway_p5 = round(float(cash_reserves / max(1.0, monthly_burn_p5)), 1)

        # 6. Build histogram bins
        counts, bin_edges = np.histogram(shocked_margin_pct, bins=12)
        distribution_bins: List[MonteCarloBin] = []
        for i in range(len(counts)):
            low = bin_edges[i]
            high = bin_edges[i + 1]
            center = (low + high) / 2.0
            prob = float(counts[i] / simulations_count * 100.0)
            distribution_bins.append(MonteCarloBin(
                bin_label=f"{round(low, 1)}% - {round(high, 1)}%",
                bin_center=round(center, 2),
                count=int(counts[i]),
                probability_pct=round(prob, 2)
            ))

        margin_verb = (
            f"contracts by {margin_contraction_bps} bps"
            if margin_contraction_bps >= 0
            else f"expands by {abs(margin_contraction_bps)} bps"
        )
        interpretation = (
            f"Under {simulations_count:,} simulated shock paths, {symbol}'s expected EBITDA margin {margin_verb} "
            f"(from {round(base_margin, 1)}% to {round(expected_margin, 1)}%). "
            f"Value-at-Risk at 95% confidence indicates a maximum EBITDA drawdown of {round(var_95_pct, 1)}% "
            f"(₹{round(ebitda_drawdown_p5, 1)} Cr). Probability of debt covenant breach (ICR < 1.5x) is "
            f"{round(prob_covenant_breach, 1)}% with an estimated {cash_runway_p5} months of P5 liquidity runway."
        )

        return MonteCarloSimulation(
            simulations_count=simulations_count,
            base_ebitda_cr=round(base_ebitda, 1),
            expected_ebitda_cr=round(expected_ebitda, 1),
            base_margin_pct=round(base_margin, 2),
            expected_margin_pct=round(expected_margin, 2),
            margin_contraction_bps=margin_contraction_bps,
            ebitda_drawdown_p5_cr=round(ebitda_drawdown_p5, 1),
            ebitda_drawdown_p1_cr=round(ebitda_drawdown_p1, 1),
            var_95_drawdown_pct=round(var_95_pct, 2),
            var_99_drawdown_pct=round(var_99_pct, 2),
            prob_negative_ebitda_pct=round(prob_negative_ebitda, 2),
            prob_covenant_breach_pct=round(prob_covenant_breach, 2),
            interest_coverage_base=round(ic_base, 2),
            interest_coverage_p5=round(ic_p5, 2),
            cash_runway_months_p5=cash_runway_p5,
            distribution_bins=distribution_bins,
            summary_interpretation=interpretation
        )
