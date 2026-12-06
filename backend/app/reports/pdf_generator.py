import html
from typing import Dict, Any, List


def _safe_str(val: Any, default: str = "") -> str:
    return default if val is None else str(val)


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


def _format_verdict(verdict: Any) -> str:
    if isinstance(verdict, dict):
        bias = _safe_str(verdict.get("overall_bias"), "Neutral")
        net = _safe_float(verdict.get("net_market_impact"), 0.0)
        neg = int(_safe_float(verdict.get("negative_sectors_count"), 0))
        pos = int(_safe_float(verdict.get("positive_sectors_count"), 0))
        regime = _safe_str(verdict.get("regime"), "")
        text = f"{bias} ({net:+.2f} out of 5) — {neg} industries hurt vs. {pos} industries helped"
        if regime:
            text += f" | Spread: {regime}"
        return html.escape(text)
    return html.escape(_safe_str(verdict, "Market summary unavailable."))


def _render_case_study_html(story: Any, section_num: str = "4") -> str:
    if not isinstance(story, dict) or not story.get("the_problem"):
        return ""
    title = html.escape(_safe_str(story.get("title"), "Complete Story & Case-Study Summary"))
    prob = html.escape(_safe_str(story.get("the_problem")))
    who = html.escape(_safe_str(story.get("who_gets_hit_or_helped")))
    nxt = html.escape(_safe_str(story.get("what_will_happen_next")))
    ex = html.escape(_safe_str(story.get("everyday_example")))
    actions = story.get("what_you_should_do") or []
    actions_li = "".join(f"<li>{html.escape(_safe_str(a))}</li>" for a in actions)
    return f"""
    <h2>{section_num}. {title}</h2>
    <div class="alert-box">
        <p><strong>1. What the Problem Is:</strong> {prob}</p>
        <p><strong>2. Who Gets Hurt or Helped Most:</strong> {who}</p>
        <p><strong>3. What Will Happen Next:</strong> {nxt}</p>
        <p><strong>4. Real-Life Case Study:</strong> {ex}</p>
        <p><strong>5. What You Should Do &amp; Watch Next:</strong></p>
        <ul>{actions_li}</ul>
    </div>
    """


def render_report_printable_html(report_dict: Dict[str, Any], auto_print: bool = False) -> str:
    """
    Renders an institutional-grade, publication-ready printable HTML memo.
    Features @media print styling, SEBI compliance headers, and page break optimization.
    """
    rep_type = _safe_str(report_dict.get("type"), "market")
    rep_id = html.escape(_safe_str(report_dict.get("id"), "REPORT"))
    appendix = report_dict.get("appendix") or {}
    gen_time = html.escape(_safe_str(appendix.get("generated_at"), "")[:19].replace("T", " "))

    if rep_type == "company":
        company = report_dict.get("company") or {}
        comp_name = html.escape(_safe_str(company.get("name")))
        comp_sym = html.escape(_safe_str(company.get("symbol")))
        comp_sector = html.escape(_safe_str(company.get("sector")))
        event = report_dict.get("event") or {}
        headline = html.escape(_safe_str(event.get("headline") or event.get("raw_input")))
        strategy = report_dict.get("strategy") or {}
        resilience = report_dict.get("resilience") or {}
        dimensions = report_dict.get("dimensions") or []
        monte_carlo = report_dict.get("monte_carlo")

        res_score = _safe_str(resilience.get("score"), "N/A")
        res_band = html.escape(_safe_str(resilience.get("band"), "N/A").title())
        impact_score = _safe_float(company.get("impact_score"), 0.0)
        stance = html.escape(_safe_str(strategy.get("stance"), "DEFEND").upper())

        # HTML Body for Company Mode B
        content_html = f"""
        <div class="header-box">
            <div class="meta-tag">COMPANY STRATEGY REPORT (MODE B)</div>
            <h1>{comp_name} ({comp_sym})</h1>
            <p class="subtitle">Sector: {comp_sector} | Report ID: {rep_id} | Generated: {gen_time} UTC</p>
        </div>

        <div class="alert-box">
            <strong>MACRO SHOCK EVENT:</strong> {headline}
        </div>

        <h2>1. Executive Summary & Resilience Profile</h2>
        <table class="grid-table">
            <tr>
                <th>Resilience Score</th>
                <th>Resilience Band</th>
                <th>Net Impact Score</th>
                <th>Strategy Posture</th>
            </tr>
            <tr>
                <td class="bold">{html.escape(res_score)}/100</td>
                <td>{res_band}</td>
                <td class="bold">{impact_score:+.1f}</td>
                <td class="bold">{stance}</td>
            </tr>
        </table>
        """

        if isinstance(monte_carlo, dict) and monte_carlo:
            mc_iters = int(_safe_float(monte_carlo.get("simulations_count"), 10000))
            base_m = _safe_float(monte_carlo.get("base_margin_pct"), 0.0)
            exp_m = _safe_float(monte_carlo.get("expected_margin_pct"), 0.0)
            contraction_bps = _safe_float(monte_carlo.get("margin_contraction_bps"), 0.0)
            var95 = _safe_float(monte_carlo.get("var_95_drawdown_pct"), 0.0)
            breach = _safe_float(monte_carlo.get("prob_covenant_breach_pct"), 0.0)

            bps_label = f"{-contraction_bps:+.0f} bps"
            bps_class = "danger" if contraction_bps > 0 else "success"
            var_label = f"-{abs(var95):.1f}%" if var95 != 0 else "0.0%"

            content_html += f"""
            <h2>2. Parametric Monte Carlo Simulation ({mc_iters:,} Iterations)</h2>
            <p class="text-sm">{html.escape(_safe_str(monte_carlo.get('summary_interpretation')))}</p>
            <table class="grid-table">
                <tr>
                    <th>Base Margin</th>
                    <th>Expected Margin</th>
                    <th>Margin Impact</th>
                    <th>VaR (95% Drawdown)</th>
                    <th>Covenant Breach Risk</th>
                </tr>
                <tr>
                    <td>{base_m:.1f}%</td>
                    <td class="bold">{exp_m:.1f}%</td>
                    <td class="{bps_class}">{bps_label}</td>
                    <td class="danger">{var_label}</td>
                    <td>{breach:.1f}%</td>
                </tr>
            </table>
            """

        content_html += """
        <div class="page-break"></div>
        <h2>3. Dimension Impact Breakdown (-3 to +3)</h2>
        <table class="data-table">
            <thead>
                <tr>
                    <th>Dimension</th>
                    <th>Impact</th>
                    <th>Magnitude</th>
                    <th>Confidence</th>
                    <th>Explanation</th>
                </tr>
            </thead>
            <tbody>
        """
        for dim in dimensions[:8]:
            score = _safe_float(dim.get("impact"), 0.0)
            score_class = "danger" if score < 0 else ("success" if score > 0 else "neutral")
            conf_str = html.escape(_safe_str(dim.get("confidence")).title())
            content_html += f"""
                <tr>
                    <td class="bold">{html.escape(_safe_str(dim.get('dimension')))}</td>
                    <td class="{score_class} bold">{score:+.1f}</td>
                    <td>{html.escape(_safe_str(dim.get('magnitude_estimate')))}</td>
                    <td>{conf_str}</td>
                    <td>{html.escape(_safe_str(dim.get('explanation')))}</td>
                </tr>
            """
        content_html += """
            </tbody>
        </table>

        <h2>4. Strategic Action Plan (Defend & Capitalize)</h2>
        """
        for period, label in [("immediate_0_30d", "Immediate (0–30 Days)"), ("short_term_1_6m", "Short-Term (1–6 Months)"), ("long_term_6_24m", "Long-Term (6–24 Months)")]:
            items = strategy.get(period) or []
            if items:
                content_html += f"<h3>{label}</h3><ul>"
                for act in items:
                    content_html += (
                        f"<li><strong>{html.escape(_safe_str(act.get('action')))}</strong> "
                        f"(Lever: <em>{html.escape(_safe_str(act.get('lever')))}</em>) — "
                        f"Owner: {html.escape(_safe_str(act.get('owner')))}. "
                        f"Expected Effect: {html.escape(_safe_str(act.get('expected_effect')))}</li>"
                    )
                content_html += "</ul>"

        content_html += _render_case_study_html(report_dict.get("case_study_story"), section_num="5")

    else:
        # Mode A Market Report
        event = report_dict.get("event") or {}
        headline = html.escape(_safe_str(event.get("headline") or event.get("title")))
        summary = html.escape(_safe_str(report_dict.get("executive_summary")))
        verdict_html = _format_verdict(report_dict.get("verdict"))
        sectors: List[Dict[str, Any]] = report_dict.get("sectors") or []
        companies: List[Dict[str, Any]] = report_dict.get("companies") or []

        # Show both most-impaired and most-beneficiary sectors
        sectors_sorted = sorted(sectors, key=lambda s: _safe_float(s.get("score"), 0.0))
        if len(sectors_sorted) > 12:
            selected_sectors = sectors_sorted[:6] + list(reversed(sectors_sorted[-6:]))
        else:
            selected_sectors = sectors_sorted

        # Show both top negatively and positively impacted companies
        companies_sorted = sorted(companies, key=lambda c: _safe_float(c.get("impact_score"), 0.0))
        if len(companies_sorted) > 16:
            selected_companies = companies_sorted[:8] + list(reversed(companies_sorted[-8:]))
        else:
            selected_companies = companies_sorted

        content_html = f"""
        <div class="header-box">
            <div class="meta-tag">MARKET IMPACT REPORT</div>
            <h1>How This News Affects Indian Businesses</h1>
            <p class="subtitle">Report ID: {rep_id} | Generated: {gen_time} UTC</p>
        </div>

        <div class="alert-box">
            <strong>NEWS HEADLINE:</strong> {headline}
        </div>

        <h2>1. Quick Summary &amp; Overall Outlook</h2>
        <p class="lead">{summary}</p>
        <p><strong>Overall Outlook:</strong> {verdict_html}</p>

        <h2>2. Industries Most Hurt &amp; Helped</h2>
        <table class="data-table">
            <thead>
                <tr>
                    <th>Industry</th>
                    <th>Score (-5 to +5)</th>
                    <th>Confidence</th>
                    <th>Why It Is Affected</th>
                </tr>
            </thead>
            <tbody>
        """
        for sec in selected_sectors:
            sc = _safe_float(sec.get("score"), 0.0)
            sc_class = "danger" if sc < 0 else ("success" if sc > 0 else "neutral")
            sec_conf = html.escape(_safe_str(sec.get("confidence")).title())
            content_html += f"""
                <tr>
                    <td class="bold">{html.escape(_safe_str(sec.get('sector')))}</td>
                    <td class="{sc_class} bold">{sc:+.1f}</td>
                    <td>{sec_conf}</td>
                    <td>{html.escape(_safe_str(sec.get('reason')))}</td>
                </tr>
            """
        content_html += """
            </tbody>
        </table>

        <div class="page-break"></div>
        <h2>3. Companies Most Affected</h2>
        <table class="data-table">
            <thead>
                <tr>
                    <th>Symbol</th>
                    <th>Company Name</th>
                    <th>Industry</th>
                    <th>Impact Level</th>
                    <th>Score</th>
                    <th>Why It Is Affected</th>
                </tr>
            </thead>
            <tbody>
        """
        for co in selected_companies:
            bucket_str = html.escape(_safe_str(co.get("bucket"), "little_or_no_effect").replace("_", " ").title())
            co_score = _safe_float(co.get("impact_score"), 0.0)
            content_html += f"""
                <tr>
                    <td class="bold font-mono">{html.escape(_safe_str(co.get('symbol')))}</td>
                    <td>{html.escape(_safe_str(co.get('name')))}</td>
                    <td>{html.escape(_safe_str(co.get('sector')))}</td>
                    <td><span class="badge">{bucket_str}</span></td>
                    <td class="bold">{co_score:+.1f}</td>
                    <td>{html.escape(_safe_str(co.get('reasoning')))}</td>
                </tr>
            """
        content_html += "</tbody></table>"
        content_html += _render_case_study_html(report_dict.get("case_study_story"), section_num="4")

    # Assemble complete HTML with print styles
    print_script = "<script>window.onload = function() { window.print(); };</script>" if auto_print else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>India Event-Impact Intelligence — {rep_id}</title>
<style>
    @page {{
        size: A4;
        margin: 1.5cm;
    }}
    body {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        color: #111827;
        line-height: 1.5;
        font-size: 11pt;
        background: #ffffff;
        margin: 0;
        padding: 20px;
    }}
    .header-box {{
        border-bottom: 2px solid #1e3a8a;
        padding-bottom: 12px;
        margin-bottom: 20px;
    }}
    .meta-tag {{
        font-size: 9pt;
        font-weight: 700;
        letter-spacing: 1px;
        color: #2563eb;
    }}
    h1 {{
        margin: 4px 0 6px 0;
        font-size: 18pt;
        color: #0f172a;
    }}
    .subtitle {{
        margin: 0;
        font-size: 9pt;
        color: #64748b;
    }}
    .alert-box {{
        background: #f1f5f9;
        border-left: 4px solid #2563eb;
        padding: 10px 14px;
        margin-bottom: 20px;
        font-size: 10pt;
    }}
    h2 {{
        font-size: 13pt;
        border-bottom: 1px solid #e2e8f0;
        padding-bottom: 4px;
        margin-top: 24px;
        margin-bottom: 10px;
        color: #1e293b;
    }}
    h3 {{
        font-size: 11pt;
        margin-top: 14px;
        margin-bottom: 6px;
        color: #334155;
    }}
    p {{
        margin: 6px 0 12px 0;
    }}
    .lead {{
        font-size: 11pt;
        color: #1e293b;
        font-weight: 500;
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 16px;
        font-size: 9.5pt;
    }}
    th, td {{
        border: 1px solid #cbd5e1;
        padding: 6px 10px;
        text-align: left;
    }}
    th {{
        background: #f8fafc;
        font-weight: 600;
    }}
    .grid-table td {{
        text-align: center;
        padding: 10px;
    }}
    .bold {{ font-weight: 700; }}
    .font-mono {{ font-family: Courier, monospace; }}
    .danger {{ color: #dc2626; }}
    .success {{ color: #16a34a; }}
    .badge {{
        display: inline-block;
        padding: 2px 6px;
        border-radius: 4px;
        background: #e2e8f0;
        font-size: 8pt;
    }}
    .page-break {{
        page-break-after: always;
        break-after: page;
    }}
    .footer-disclaimer {{
        margin-top: 30px;
        padding-top: 10px;
        border-top: 1px solid #cbd5e1;
        font-size: 8pt;
        color: #64748b;
        text-align: center;
    }}
    @media print {{
        body {{ padding: 0; }}
        .no-print {{ display: none; }}
    }}
</style>
{print_script}
</head>
<body>
    {content_html}
    <div class="footer-disclaimer">
        CONFIDENTIAL & PROPRIETARY — FOR RESEARCH AND EDUCATIONAL SCENARIO MODELING ONLY.<br>
        This report is generated by an automated intelligence model and does not constitute SEBI-registered investment advice or a buy/sell solicitation.
    </div>
</body>
</html>"""
