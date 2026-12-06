// ============================================
// TYPE DEFINITIONS — Mirror backend Pydantic schemas
// ============================================

// --- Core Enums ---
export type ImpactBucket = 'danger' | 'negative' | 'neutral' | 'positive' | 'gain';
export type ConfidenceLevel = 'high' | 'medium' | 'low';
export type EventType = 'commodity_shock' | 'policy_change' | 'geopolitical' | 'monetary_policy' | 'trade_action' | 'other';
export type Direction = 'positive' | 'negative' | 'neutral' | 'mixed';
export type Magnitude = 'low' | 'medium' | 'high' | 'extreme';
export type Duration = 'short' | 'medium' | 'long';
export type Certainty = 'low' | 'medium' | 'high';
export type DepthMode = 'quick' | 'standard' | 'deep';
export type ReportType = 'market' | 'company';
export type PlanStance = 'defend' | 'capitalize' | 'both';
export type TimeHorizon = 'immediate' | 'short' | 'long';
export type VerificationStatus = 'human-verified' | 'llm-draft';

// --- Event Parsing ---
export interface ParsedEvent {
  event_id?: string;
  raw_input?: string;
  title?: string;
  category?: string;
  summary?: string;
  affected_channels?: string[];
  key_assets_impacted?: string[];
  headline: string;
  event_type: EventType;
  geographies: string[];
  magnitude: Magnitude;
  duration: Duration;
  certainty: Certainty;
  direction_for_india: Direction;
  key_facts: string[];
  unknowns: string[];
  original_language?: string;
  original_text?: string | null;
}

// --- Channel Impact ---
export interface ChannelImpact {
  channel: string;
  channel_id?: string;
  name?: string;
  active: boolean;
  direction: Direction;
  strength: number; // 1-5
  intensity?: number;
  speed?: string;
  directness?: string;
  reason: string;
  narrative?: string;
}

// --- Macro Impact ---
export interface MacroImpactField {
  direction: Direction | string;
  magnitude_band: string;
  confidence: ConfidenceLevel;
  horizon: Duration | TimeHorizon | string;
}

export interface MacroImpact {
  gdp_growth: MacroImpactField;
  cpi_inflation: MacroImpactField;
  current_account_deficit: MacroImpactField;
  inr_direction: MacroImpactField;
  yield_10y: MacroImpactField;
  rbi_stance: MacroImpactField;
  fii_flows: MacroImpactField;
  nifty_tone: MacroImpactField;
  gdp_growth_impact?: string;
  inflation_trajectory?: string;
  fiscal_balance_effect?: string;
  monetary_policy_stance?: string;
}

export interface MacroSnapshot {
  nifty50: number;
  sensex: number;
  vix: number;
  usdinr: number;
  brent_crude: number;
  gold: number;
  us_10y: number;
  repo_rate: number;
  timestamp: string;
}

// --- Sector Impact ---
export interface SectorImpact {
  sector: string;
  score: number; // -5 to +5
  confidence: ConfidenceLevel;
  reason: string;
  key_channels: string[];
}

// --- Company Impact (Market Report) ---
export interface CompanyImpact {
  symbol: string;
  name: string;
  sector: string;
  impact_score: number; // -5 to +5
  bucket: ImpactBucket;
  primary_channels: string[];
  reasoning: string;
  magnitude_estimate: string;
  horizon: Duration | TimeHorizon | string;
  confidence: ConfidenceLevel;
  mitigants: string[];
  data_gaps: string[];
}

// --- Scenarios ---
export interface Scenario {
  name: string;
  narrative: string;
  triggers: string[];
  bucket_shifts: Array<{ symbol?: string; from: string; to: string }>;
}

export interface CaseStudyStory {
  title: string;
  the_problem: string;
  who_gets_hit_or_helped: string;
  what_will_happen_next: string;
  everyday_example: string;
  what_you_should_do: string[];
}

// --- Market Report ---
export interface MarketReport {
  id: string;
  type: 'market';
  title?: string;
  executive_summary?: string;
  verdict?: {
    overall_bias?: string;
    net_market_impact?: number;
    positive_sectors_count?: number;
    negative_sectors_count?: number;
    neutral_sectors_count?: number;
    dispersion_index?: number;
    volatility_regime?: string;
  };
  event: ParsedEvent;
  channels: ChannelImpact[];
  macro: MacroImpact;
  macro_backdrop: MacroSnapshot;
  sectors: SectorImpact[];
  companies: CompanyImpact[];
  uncertain: CompanyImpact[];
  scenarios: Scenario[];
  timeline: Array<{ period: string; events: string[] }>;
  watchlist: Array<{ trigger: string; action: string }>;
  analogues: Array<{ event: string; date: string; outcome: string }>;
  assumptions: string[];
  case_study_story?: CaseStudyStory;
  appendix: {
    models_used: string[];
    prompt_versions: string[];
    call_count: number;
    generation_time_seconds: number;
    depth: DepthMode;
    generated_at: string;
  };
}

// --- Company Dimension Impact (Company Report) ---
export interface CompanyDimensionImpact {
  dimension: string;
  impact: number; // -3 to +3
  explanation: string;
  evidence: string;
  magnitude_estimate: string;
  timing: TimeHorizon;
  confidence: ConfidenceLevel;
}

export interface ResilienceSnapshot {
  score: number; // 0-100
  band: 'high' | 'medium' | 'low';
  strengths: string[];
  weaknesses: string[];
  ratios: Record<string, string | number>;
  notes?: string;
  vulnerability_note?: string;
}

export interface ActionItem {
  action: string;
  lever: string;
  why: string;
  owner: string;
  cost_effort: 'low' | 'medium' | 'high';
  expected_effect: string;
  risk: string;
}

export interface StrategyPlan {
  stance: PlanStance;
  immediate_0_30d: ActionItem[];
  short_term_1_6m: ActionItem[];
  long_term_6_24m: ActionItem[];
  kpis_to_track: Array<{ kpi: string; target: string; frequency: string }>;
  trigger_points: Array<{ condition: string; then_switch_to: string }>;
  plan_risks: string[];
  assumptions: string[];
}

export interface PeerComparison {
  symbol: string;
  name: string;
  impact_score: number;
  bucket: ImpactBucket;
  better_than_subject: boolean;
}

export interface TechnicalView {
  period: '1D' | '1W' | '1M';
  chart_data: Array<{ date: string; price: number }>;
  bias: 'bullish' | 'bearish' | 'neutral';
  key_levels: Record<string, number>;
}

export interface NewsSentimentItem {
  headline: string;
  source: string;
  date: string;
  sentiment: 'positive' | 'negative' | 'neutral';
  materiality: 'high' | 'medium' | 'low';
}

export interface MonteCarloSimulation {
  simulations_count: number;
  base_ebitda_cr: number;
  expected_ebitda_cr: number;
  base_margin_pct: number;
  expected_margin_pct: number;
  margin_contraction_bps: number;
  ebitda_drawdown_p5_cr: number;
  ebitda_drawdown_p1_cr: number;
  var_95_drawdown_pct: number;
  var_99_drawdown_pct: number;
  prob_negative_ebitda_pct: number;
  prob_covenant_breach_pct: number;
  interest_coverage_base: number;
  interest_coverage_p5: number;
  cash_runway_months_p5: number;
  distribution_bins: Array<{
    bin_label: string;
    bin_center: number;
    count: number;
    probability_pct: number;
  }>;
  summary_interpretation: string;
}

// --- Company Report ---
export interface CompanyReport {
  id: string;
  type: 'company';
  company: {
    symbol: string;
    name: string;
    sector: string;
    price: number;
    impact_score: number;
    business_summary?: string;
  };
  event: ParsedEvent;
  channels: ChannelImpact[];
  dimensions: CompanyDimensionImpact[];
  resilience: ResilienceSnapshot;
  market_view: {
    technicals: TechnicalView[];
    priced_in_note: string;
    news_sentiment: NewsSentimentItem[];
  };
  macro_backdrop: MacroSnapshot;
  peers: PeerComparison[];
  strategy: StrategyPlan;
  scenarios: Scenario[];
  analogues: Array<{ event: string; date: string; outcome: string }>;
  limitations: string[];
  case_study_story?: CaseStudyStory;
  appendix: {
    models_used: string[];
    prompt_versions: string[];
    call_count: number;
    generation_time_seconds: number;
    depth: DepthMode;
    generated_at: string;
  };
  monte_carlo?: MonteCarloSimulation;
}

// --- Exposure Profile (Knowledge Base) ---
export interface CompanyExposureItem {
  channel_id: string;
  channel_name: string;
  sensitivity: number;
  direction_if_negative_event?: string;
  mechanism: string;
}

export interface CompanyExposureProfile {
  symbol: string;
  name: string;
  sector: string;
  sub_industry?: string;
  pricing_power?: string;
  export_revenue_pct?: number;
  import_cost_pct?: number;
  exposures?: CompanyExposureItem[];
  financial_health?: Record<string, any>;
}

export interface ExposureProfile {
  symbol: string;
  name: string;
  sector: string;
  verification: VerificationStatus;
  confidence: ConfidenceLevel;
  last_verified: string;
  business_summary: string;
  revenue_mix: Record<string, number>;
  exposure_tags: string[];
  resilience: ResilienceSnapshot;
  ratios: Record<string, string | number>;
  sources: string[];
}

// --- Sector Matrix ---
export interface SectorMatrixCell {
  sector: string;
  channel: string;
  sensitivity: number; // -5 to +5
  reasoning: string;
}

// --- Universe Company ---
export interface UniverseCompany {
  symbol: string;
  name: string;
  sector: string;
  market_cap_bucket: 'large' | 'mid' | 'small';
  price_series: number[]; // mini sparkline data
  resilience_band: 'high' | 'medium' | 'low';
  tags: string[];
  exchange?: string;
  yf_symbol?: string;
  source?: string;
  sub_industry?: string;
}

// --- Keys & Models ---
export interface KeyStatus {
  alias: string;
  status: 'ok' | 'cooling_down' | 'exhausted' | 'dead';
  used_today: number;
  cap: number;
  cooldown_seconds?: number;
  cooldown_remaining_sec?: number;
  rpm_used?: number;
  is_dead?: boolean;
  last_error?: string;
}

export interface ModelStatus {
  id: string;
  priority: number;
  status: 'available' | 'degraded' | 'banned';
  penalties: number;
  free_tier: boolean;
}

// --- Reports History ---
export interface SavedReport {
  id: string;
  type: ReportType;
  title: string;
  symbol?: string | null;
  created_at: string;
  date?: string;
  depth: DepthMode;
  bucket_counts?: Record<ImpactBucket, number>;
}

export type AnyReport = MarketReport | CompanyReport;
