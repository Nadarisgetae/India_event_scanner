export interface HelpContentMap {
  quick_start: {
    title: string;
    sections: Array<{ heading: string; content: string }>;
  };
  how_to_write_event: {
    title: string;
    good_examples: string[];
    bad_examples: string[];
    tips: string[];
  };
  how_to_read_market_report: {
    title: string;
    sections: Array<{ heading: string; content: string }>;
  };
  how_to_read_company_report: {
    title: string;
    sections: Array<{ heading: string; content: string }>;
  };
  depth_modes: {
    title: string;
    modes: Array<{ name: string; calls: string; time: string; companies: string; use_case: string }>;
  };
  key_rotation: {
    title: string;
    content: string;
  };
  faq: {
    title: string;
    questions: Array<{ q: string; a: string }>;
  };
  glossary: {
    title: string;
    terms: Array<{ term: string; def: string }>;
  };
  disclaimer: {
    title: string;
    content: string;
  };
}

export const helpContent: HelpContentMap = {
  quick_start: {
    title: 'Quick Start',
    sections: [
      {
        heading: '1. Choose Your Mode',
        content:
          'From the home page, pick either <strong>Market Impact</strong> (event → sector/company scores across all 25 Indian sectors) or <strong>Company Impact</strong> (company + event → Monte Carlo stress test + Defend/Capitalize plan).',
      },
      {
        heading: '2. Enter an Event (English, Hindi, or Article URL)',
        content:
          'Paste any news headline, corporate circular, Devanagari Hindi snippet, or article URL. The FastAPI engine parses your exact text into active transmission channels in real time.',
      },
      {
        heading: '3. Select Depth',
        content:
          '<strong>Quick</strong> (Top 15 universe companies) • <strong>Standard</strong> (Top 50 / Nifty 50) • <strong>Deep</strong> (Full tracked Indian universe)',
      },
      {
        heading: '4. Confirm Parsed Channels & Stream Live Execution',
        content:
          'Review and adjust the parsed event fields and active channels on the Confirmation screen, then hit <strong>Run Analysis</strong> to watch real-time progress streamed via WebSocket from the backend.',
      },
      {
        heading: '5. Inspect & Export Report',
        content:
          'Reports include executive summary, 25-sector heatmap, 5-tier company buckets, scenarios, watchlists, and Monte Carlo EBITDA drawdown distributions (Mode B), with 1-click printable PDF export.',
      },
    ],
  },
  how_to_write_event: {
    title: 'How to Write a Good Event',
    good_examples: [
      'Crude oil spikes to $110 after OPEC+ announces 2M bpd supply cut extension through Q1 2027. Brent futures jump 15% in a week. India imports 85% of crude.',
      'US imposes 25% tariff on Indian textiles ($8B), auto parts ($2B), gems & jewellery ($2B). Effective immediately.',
      "RBI MPC cuts repo rate by 25 bps to 6.25%; stance changes to 'accommodative'. CPI at 4.2%. GDP forecast 7.0%.",
    ],
    bad_examples: [
      'Oil prices up',
      'Trade war getting worse',
      'RBI does something with rates',
    ],
    tips: [
      'Include specific numbers (prices, percentages, bps, volumes)',
      'Name the geographies or regulators affected (India, USFDA, RBI, SEBI)',
      'Mention the source or trigger (OPEC+, Union Budget, US govt)',
      'State the expected duration if known (temporary vs structural)',
      'Devanagari Hindi inputs are supported and automatically translated while preserving tickers',
    ],
  },
  how_to_read_market_report: {
    title: 'How to Read the Market Impact Report',
    sections: [
      {
        heading: 'Executive Summary + Verdict Box',
        content: 'Dynamic market tone assessment, net sector score dispersion, and bucket breakdown across scored equities.',
      },
      {
        heading: 'Event & Channels',
        content: 'Parsed event classification and active transmission paths across the 12 canonical Indian macro channels (strength 1–5 and direction).',
      },
      {
        heading: 'Macro Impact Table',
        content: 'GDP growth, CPI inflation, CAD, INR, 10Y yields, RBI stance, FII flows, and Nifty tone with direction, magnitude band, confidence, and horizon.',
      },
      {
        heading: 'Sector Heatmap',
        content: '25 Indian sectors scored from -5.0 to +5.0 using empirical priors. Click any sector row to filter the company impact buckets below.',
      },
      {
        heading: 'Company Buckets (5 Tiers)',
        content:
          "<span class='text-bucket-danger'>■ High Danger</span> ≤ -3.0 | <span class='text-bucket-negative'>■ Moderate Negative</span> -3.0 to -0.5 | <span class='text-bucket-neutral'>■ Little/No Effect</span> -0.5 to +0.5 | <span class='text-bucket-positive'>■ Moderate Positive</span> +0.5 to +3.0 | <span class='text-bucket-gain'>■ Massive Gain</span> ≥ +3.0. Click any row for full reasoning and balance-sheet mitigants.",
      },
      {
        heading: 'Scenarios, Timeline & Watchlist',
        content: 'Alternative evolution pathways, staged market propagation milestones (0–48h, 1–4w, 1–6m), and concrete triggers to monitor.',
      },
    ],
  },
  how_to_read_company_report: {
    title: 'How to Read the Company Impact Report',
    sections: [
      {
        heading: 'At-a-Glance Box & Monte Carlo Simulation',
        content: 'Net calibrated company impact score, financial resilience score (0–100), strategic stance (Defend/Capitalize/Both), and 10,000-iteration parametric EBITDA VaR simulation.',
      },
      {
        heading: 'Operational Dimensions',
        content: 'Margin, demand, and working capital sensitivity breakdown calibrated from live balance-sheet leverage and sector priors.',
      },
      {
        heading: 'Financial Resilience',
        content: 'Net Debt/EBITDA, Interest Coverage, Operating Margin, ROE, strengths, and vulnerabilities sourced from company fundamentals.',
      },
      {
        heading: 'Market View & Peers',
        content: 'Live technical bias (20/50/200 DMA, RSI-14), priced-in check, recent financial media headlines, and sector peer comparison.',
      },
      {
        heading: 'Strategic Plan — Defend | Capitalize',
        content: 'Actionable levers across Immediate (0–30d), Short-term (1–6m), and Long-term (6–24m) horizons with owners, cost/effort, expected effect, and KPI triggers.',
      },
    ],
  },
  depth_modes: {
    title: 'Depth Modes',
    modes: [
      { name: 'Quick', calls: 'Minimal', time: '< 5s', companies: 'Top 15 universe constituents', use_case: 'Rapid event triage and screening' },
      { name: 'Standard', calls: 'Balanced', time: '5–15s', companies: 'Top 50 (Nifty 50 scope)', use_case: 'Primary market & strategy research' },
      { name: 'Deep', calls: 'Full', time: '15–40s', companies: 'Complete tracked Indian universe', use_case: 'Comprehensive institutional audit' },
    ],
  },
  key_rotation: {
    title: 'Zero-Cost Key Rotation & Cache Architecture',
    content:
      'India Event Scanner runs on OpenRouter free-tier LLM endpoints backed by persistent SQLite response caching and sliding-window RPM key rotation. When a key reaches per-minute limits (429), it enters automatic cooldown and rotates to the next available key. When API keys are unconfigured or exhausted, quantitative analysis seamlessly runs on the deterministic 12-channel Indian Knowledge Base calibrator so analysis never stalls.',
  },
  faq: {
    title: 'FAQ',
    questions: [
      {
        q: 'How does the engine process custom news headlines?',
        a: 'Every submitted event is sent directly to POST /api/v1/analyze/parse on the FastAPI backend. When OpenRouter API keys are configured, an LLM extracts structured fields and active channels; otherwise the deterministic Indian macro KB parser maps multi-channel shocks directly without canned templates.',
      },
      {
        q: 'Are corporate fundamentals and macro indicators fetched live?',
        a: 'Yes. Nifty 50, Sensex, India VIX, USD/INR, Brent Crude, Gold, and company financials/technicals are retrieved via yfinance with local Parquet caching in backend/storage.',
      },
      {
        q: 'Where are reports persisted?',
        a: 'All completed Mode A and Mode B reports are persisted in the backend SQLite database (scanner.db) via /api/v1/reports and remain accessible across browser refreshes.',
      },
      {
        q: 'How does Mode B differ from Mode A?',
        a: 'Mode A maps an event across all 25 Indian sectors and universe constituents. Mode B stress-tests a specific company across financial resilience, 10,000-iteration Monte Carlo EBITDA VaR, peers, and Defend/Capitalize strategic levers.',
      },
    ],
  },
  glossary: {
    title: 'Glossary',
    terms: [
      { term: 'Transmission Channel', def: 'A causal economic pathway (e.g., Crude Oil, Currency/INR, Interest Rates) linking an event to company margins.' },
      { term: 'Impact Score', def: 'Calibrated score (-5 to +5) combining multi-channel sensitivities, financial resilience, and pricing power.' },
      { term: 'Impact Bucket', def: 'One of 5 tiers (High Danger, Moderate Negative, Neutral, Moderate Positive, Massive Gain) mapped from calibrated scores.' },
      { term: 'Monte Carlo VaR (95%/99%)', def: 'Worst-case EBITDA drawdown percentiles across 10,000 stochastic commodity/FX shock simulations.' },
      { term: 'Resilience Score', def: 'Balance sheet health score (0–100) derived from Net Debt/EBITDA, Interest Coverage, Operating Margin, and ROE.' },
      { term: 'Defend / Capitalize', def: 'Strategic stance: Defend = protect margins and liquidity; Capitalize = capture market share or pricing upside.' },
      { term: 'ATF', def: 'Aviation Turbine Fuel — primary operating cost driver (~35–40%) for Indian airlines.' },
      { term: 'NIM', def: 'Net Interest Margin — core banking spread profitability metric.' },
      { term: 'PLI', def: 'Production Linked Incentive — Government of India manufacturing incentive program.' },
    ],
  },
  disclaimer: {
    title: 'SEBI Compliance & Research Disclaimer',
    content:
      'India Event Scanner is an educational and quantitative scenario-modeling intelligence platform. Outputs, impact scores, Monte Carlo distributions, and strategic playbooks are analytical estimates for research and stress-testing purposes only and do <strong>not</strong> constitute personalized investment advice or recommendations under SEBI (Research Analysts) Regulations, 2014. Consult a SEBI-registered investment advisor before making financial or trading decisions.',
  },
};
