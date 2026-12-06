import { useEffect, useState } from 'react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Badge, BucketBadge, Chip, ChannelChip, Tabs, TabsList, TabsTrigger, TabsContent, Skeleton, TableSkeleton, useToast, CaseStudyStoryCard } from '@/components';
import { MonteCarloChart } from '@/components/MonteCarloChart';
import { ArrowLeft, Download, RefreshCw, Share2, Building2, TrendingUp, AlertCircle, CheckCircle, Clock, Eye, FileText, BarChart2, DollarSign, Shield, Target, Zap, ChevronRight, CheckSquare, Square } from 'lucide-react';
import { RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts';
import { useParams, useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { getConsideredActions, toggleConsideredAction, saveCompanyDraft } from '@/utils/storage';
import type { CompanyReport, CompanyDimensionImpact, Scenario, ActionItem } from '@/types';

const CAPITALIZE_LEVER_KEYS = [
  'market_share_capture',
  'capacity_expansion',
  'product_premiumization',
  'export_diversification',
  'distressed_mna',
  'aggressive shelf space',
  'accelerated brownfield capacity',
  'high-margin & resilient product mix',
  'alternative geography export',
  'opportunistic consolidation',
];

const DEFEND_LEVER_KEYS = [
  'fx_hedging',
  'pricing_pass_through',
  'supplier_diversification',
  'inventory_buffer',
  'cost_containment',
  'liquidity_runway',
  'foreign exchange forward',
  'dynamic pricing',
  'alternate sourcing',
  'strategic inventory buffering',
  'discretionary cost rationalization',
  'working capital & credit line',
];

function classifyIsCapitalize(a: ActionItem): boolean {
  const leverNorm = (a.lever || '').toLowerCase();
  if (CAPITALIZE_LEVER_KEYS.some((k) => leverNorm.includes(k))) return true;
  if (DEFEND_LEVER_KEYS.some((k) => leverNorm.includes(k))) return false;
  const textNorm = `${a.action} ${a.lever} ${a.why}`.toLowerCase();
  return textNorm.includes('market share') || textNorm.includes('premiumiz') || textNorm.includes('brownfield') ||
    textNorm.includes('export penetration') || textNorm.includes('m&a') || textNorm.includes('opportunistic');
}

export function CompanyReport() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [report, setReport] = useState<CompanyReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [activePlanTab, setActivePlanTab] = useState<'all' | 'defend' | 'capitalize'>('all');
  const [consideredActions, setConsideredActions] = useState<Record<string, boolean>>({});

  const handlePlanTabChange = (value: string) => {
    setActivePlanTab(value as 'all' | 'defend' | 'capitalize');
  };

  useEffect(() => {
    let active = true;
    setLoading(true);
    setReport(null);
    setActivePlanTab('all');
    setConsideredActions({});

    const fetchReport = async () => {
      if (id) {
        try {
          const data = await apiClient.fetchReportById(id);
          if (active) {
            setReport(data);
            if (data?.id) setConsideredActions(getConsideredActions(data.id));
          }
        } catch (err) {
          console.error('Failed to load company report:', err);
          if (active) setReport(null);
        }
      }
      if (active) setLoading(false);
    };
    fetchReport();
    return () => {
      active = false;
    };
  }, [id]);

  const handleToggleConsidered = (actionKey: string) => {
    if (!report) return;
    const updated = toggleConsideredAction(report.id, actionKey);
    setConsideredActions(updated);
  };

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
              <ArrowLeft className="h-5 w-5" />
            </Button>
          </div>
        </div>
        <Skeleton variant="card" />
        <Skeleton variant="card" />
        <TableSkeleton rows={5} columns={6} />
        <TableSkeleton rows={5} columns={6} />
        <TableSkeleton rows={5} columns={6} />
      </div>
    );
  }

  if (!report) {
    return (
      <div className="max-w-6xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
              <ArrowLeft className="h-5 w-5" />
            </Button>
          </div>
        </div>
        <Card variant="default" padding="lg" className="text-center">
          <p className="text-text-muted">Report not found</p>
          <Button variant="primary" className="mt-4" onClick={() => navigate('/company')}>Back to Company Input</Button>
        </Card>
      </div>
    );
  }

  const impactColor = (impact: number) => {
    if (impact <= -3) return 'text-bucket-danger bg-bucket-danger-bg';
    if (impact < 0) return 'text-bucket-negative bg-bucket-negative-bg';
    if (impact === 0) return 'text-bucket-neutral bg-bucket-neutral-bg';
    if (impact <= 3) return 'text-bucket-positive bg-bucket-positive-bg';
    return 'text-bucket-gain bg-bucket-gain-bg';
  };

  const confidenceBadge = (level: 'high' | 'medium' | 'low') => {
    const config = {
      high: 'bg-bucket-positive-bg text-bucket-positive',
      medium: 'bg-bucket-negative-bg text-bucket-negative',
      low: 'bg-bucket-danger-bg text-bucket-danger',
    };
    const label = level || 'medium';
    return <Badge variant="subtle" size="sm" className={config[level] ?? config.medium}>{label.charAt(0).toUpperCase() + label.slice(1)}</Badge>;
  };

  const stanceConfig = {
    defend: { label: 'Defend', icon: <Shield className="h-5 w-5 mx-auto" />, color: 'text-bucket-negative bg-bucket-negative-bg', bg: 'bg-bucket-negative-bg/30 border-bucket-negative-border' },
    capitalize: { label: 'Capitalize', icon: <Target className="h-5 w-5 mx-auto" />, color: 'text-bucket-positive bg-bucket-positive-bg', bg: 'bg-bucket-positive-bg/30 border-bucket-positive-border' },
    both: { label: 'Both', icon: <Zap className="h-5 w-5 mx-auto" />, color: 'text-brand bg-brand-light', bg: 'bg-brand-light/30 border-brand/20' },
  };

  const stance = stanceConfig[report.strategy?.stance as keyof typeof stanceConfig] || stanceConfig.both;

  // Derive overall confidence from dimension confidences & event certainty
  const dimConfs = (report.dimensions ?? []).map((d) => d.confidence);
  const highCount = dimConfs.filter((c) => c === 'high').length;
  const lowCount = dimConfs.filter((c) => c === 'low').length;
  const overallConfidence: 'high' | 'medium' | 'low' =
    report.event?.certainty === 'low' || lowCount > Math.max(2, dimConfs.length / 2)
      ? 'low'
      : highCount >= Math.max(1, dimConfs.length / 2)
        ? 'high'
        : 'medium';

  const bandColor = report.resilience.band === 'high'
    ? 'text-bucket-positive'
    : report.resilience.band === 'medium'
      ? 'text-bucket-negative'
      : 'text-bucket-danger';

  const depthLabel = report.appendix?.depth
    ? report.appendix.depth.charAt(0).toUpperCase() + report.appendix.depth.slice(1)
    : 'Standard';

  // Normalize key financial ratios into 0-100 radar coordinates
  const numRatio = (key: string, fallback: number) => {
    const raw = report.resilience?.ratios?.[key];
    if (raw === undefined || raw === null) return fallback;
    const n = Number(String(raw).replace(/[%x,]/g, '').trim());
    return Number.isFinite(n) ? n : fallback;
  };
  const deVal = numRatio('Debt/Equity', 0.4);
  const icVal = numRatio('Interest Coverage', 10);
  const crVal = numRatio('Current Ratio', 1.5);
  const opmVal = numRatio('Operating Margin', 16);
  const roeVal = numRatio('ROE', 15);
  const radarData = [
    { metric: 'Low Leverage', score: Math.round(Math.max(15, Math.min(100, 100 - deVal * 45))) },
    { metric: 'Interest Cover', score: Math.round(Math.max(10, Math.min(100, (icVal / 15) * 100))) },
    { metric: 'Liquidity', score: Math.round(Math.max(15, Math.min(100, (crVal / 2.2) * 100))) },
    { metric: 'Margin Buffer', score: Math.round(Math.max(10, Math.min(100, (opmVal / 28) * 100))) },
    { metric: 'ROE Quality', score: Math.round(Math.max(10, Math.min(100, (roeVal / 25) * 100))) },
    { metric: 'Composite', score: Math.round(Math.max(0, Math.min(100, report.resilience.score))) },
  ];

  const handleShare = async () => {
    try {
      await navigator.clipboard?.writeText(window.location.href);
      addToast({ type: 'success', title: 'Link copied', message: 'Report link copied to clipboard.' });
    } catch {
      addToast({ type: 'error', title: 'Copy failed', message: 'Copy the URL directly from your browser address bar.' });
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <div className="flex items-center gap-2 mb-1">
              <Badge variant="outline" size="sm">Company Impact</Badge>
              <Badge variant="subtle" className="bg-brand-light text-brand">Depth: {depthLabel}</Badge>
              <span className="text-xs text-text-muted">
                {report.id} · {report.appendix?.generated_at ? new Date(report.appendix.generated_at).toLocaleDateString() : 'Live'}
              </span>
            </div>
            <h1 className="text-display text-2xl font-bold text-text">{report.company.name} + {report.event.headline} — Impact & Plan</h1>
          </div>
        </div>
        <div className="no-print flex items-center gap-2">
          <Button variant="outline" onClick={() => {
            if (id) {
              window.open(apiClient.getReportPdfUrl(id), '_blank', 'noopener,noreferrer');
            } else {
              window.print();
            }
          }}><Download className="h-4 w-4" /> Export PDF / Print</Button>
          <Button variant="outline" onClick={() => {
            saveCompanyDraft({
              symbol: report.company.symbol,
              eventText: report.event.raw_input || report.event.headline,
              depth: report.appendix?.depth || 'standard',
              parsedEvent: report.event,
              channels: report.channels,
            });
            navigate('/company/confirm');
          }}><RefreshCw className="h-4 w-4" /> Re-run</Button>
          <Button variant="outline" onClick={handleShare}><Share2 className="h-4 w-4" /> Share</Button>
        </div>
      </div>

      {/* At a Glance */}
      <div className="report-layout-grid grid gap-6 lg:grid-cols-4">
        <div className="lg:col-span-3 space-y-6">
          <Card variant="default" padding="lg" id="at-a-glance">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Target className="h-5 w-5" />
                At a Glance
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-4">
              <div className={`text-center p-4 rounded-lg ${impactColor(report.company.impact_score)}`}>
                <p className="text-3xl font-bold">{report.company.impact_score > 0 ? '+' : ''}{report.company.impact_score.toFixed(1)}</p>
                <p className="text-sm text-text-muted">Net Impact Score</p>
              </div>
              <div className="text-center p-4 bg-surface-2 rounded-lg">
                <p className={`text-3xl font-bold ${bandColor}`}>{report.resilience.band.charAt(0).toUpperCase() + report.resilience.band.slice(1)}</p>
                <p className="text-sm text-text-muted">Resilience Band ({report.resilience.score}/100)</p>
              </div>
              <div className={`text-center p-4 rounded-lg border ${stance.bg}`}>
                <p className="text-3xl font-bold">{stance.icon}</p>
                <p className="text-sm text-text-muted">Strategic Stance</p>
                <p className="font-medium capitalize">{report.strategy?.stance || 'both'}</p>
              </div>
              <div className="text-center p-4 bg-surface-2 rounded-lg">
                <p className={`text-3xl font-bold ${
                  overallConfidence === 'high' ? 'text-bucket-positive' :
                  overallConfidence === 'medium' ? 'text-bucket-negative' :
                  'text-bucket-danger'
                }`}>
                  {overallConfidence.charAt(0).toUpperCase() + overallConfidence.slice(1)}
                </p>
                <p className="text-sm text-text-muted">Confidence</p>
              </div>
            </CardContent>
          </Card>

          {/* Event & Channels */}
          <Card variant="default" padding="lg" id="event-channels">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertCircle className="h-5 w-5" />
                The Event
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Headline</label>
                  <p className="font-medium text-text">{report.event.headline}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Event Type</label>
                  <p className="font-medium text-text capitalize">{report.event.event_type.replace('_', ' ')}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Magnitude</label>
                  <p className="font-medium text-text capitalize">{report.event.magnitude}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Duration</label>
                  <p className="font-medium text-text capitalize">{report.event.duration}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Certainty</label>
                  <p className="font-medium text-text capitalize">{report.event.certainty}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Direction for India</label>
                  <p className="font-medium text-text capitalize">{report.event.direction_for_india}</p>
                </div>
              </div>

              <div className="pt-4 border-t border-border">
                <label className="block text-sm font-medium text-text-muted mb-2">Key Facts</label>
                <div className="flex flex-wrap gap-2">
                  {report.event.key_facts.map((fact, i) => (
                    <Chip key={i} variant="outline">{fact}</Chip>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-2">Unknowns</label>
                <div className="flex flex-wrap gap-2">
                  {report.event.unknowns.map((u, i) => (
                    <Chip key={i} variant="outline" className="bg-bucket-neutral-bg border-bucket-neutral-border text-bucket-neutral">
                      {u}
                    </Chip>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Channels Touching Company */}
          <Card variant="default" padding="lg">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <TrendingUp className="h-5 w-5" />
                Channels Touching This Company
              </CardTitle>
              <CardDescription>Only channels where the company has meaningful exposure</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap gap-3">
                {(report.channels ?? []).map((ch, i) => (
                  <ChannelChip
                    key={i}
                    channel={ch.channel}
                    strength={Math.max(1, Math.min(5, Math.round(ch.strength))) as 1 | 2 | 3 | 4 | 5}
                    direction={ch.direction}
                  />
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Company Snapshot */}
          <Card variant="default" padding="lg" id="company-snapshot">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="h-5 w-5" />
                Company Snapshot
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-text-muted mb-2">Business Summary</label>
                <p className="text-text-muted">{report.company.business_summary || `${report.company.name} operating in ${report.company.sector}.`}</p>
              </div>
              <div>
                <label className="block text-sm font-medium text-text-muted mb-2">Active Channel Exposure</label>
                <div className="flex flex-wrap gap-2">
                  {(report.channels ?? []).map((ch, i) => (
                    <Chip key={i} variant="outline">{ch.channel || ch.name || ch.channel_id}</Chip>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Impact by Dimension (13 rows) */}
          <Card variant="default" padding="lg" id="impact-dimension">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <BarChart2 className="h-5 w-5" />
                Impact by Dimension
              </CardTitle>
              <CardDescription>13 dimensions scored -3 to +3. Expand each row for explanation, evidence, magnitude, timing, confidence.</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-text-muted">
                      <th className="px-4 py-3 font-medium">Dimension</th>
                      <th className="px-4 py-3 font-medium text-center">Impact</th>
                      <th className="px-4 py-3 font-medium text-center">Confidence</th>
                      <th className="px-4 py-3 font-medium">Timing</th>
                      <th className="px-4 py-3 font-medium">Explanation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.dimensions.map((dim: CompanyDimensionImpact, i) => (
                      <tr key={i} className="border-b border-border hover:bg-surface-2">
                        <td className="px-4 py-3 font-medium text-text">{dim.dimension}</td>
                        <td className="px-4 py-3 text-center">
                          <span className={`inline-flex items-center justify-center w-10 h-10 rounded-full font-bold ${impactColor(dim.impact)}`}>
                            {dim.impact > 0 ? '+' : ''}{dim.impact}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-center">{confidenceBadge(dim.confidence)}</td>
                        <td className="px-4 py-3 text-center">
                          <Badge variant="subtle" size="sm" className="bg-brand-light text-brand">{dim.timing.charAt(0).toUpperCase() + dim.timing.slice(1)}</Badge>
                        </td>
                        <td className="px-4 py-3 text-text-muted max-w-xs truncate" title={dim.explanation}>{dim.explanation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="mt-4 space-y-3">
                {report.dimensions.map((dim: CompanyDimensionImpact, i) => (
                  <details key={i} className="group">
                    <summary className="flex items-center justify-between p-3 bg-surface-2 rounded-lg cursor-pointer">
                      <span className="font-medium text-text">{dim.dimension}</span>
                      <ChevronRight className="h-5 w-5 text-text-muted group-open:rotate-90 transition-transform" />
                    </summary>
                    <div className="p-3 border-t border-border space-y-3">
                      <div className="grid gap-3 md:grid-cols-3">
                        <div><p className="text-sm text-text-muted">Evidence</p><p className="text-text-muted">{dim.evidence}</p></div>
                        <div><p className="text-sm text-text-muted">Magnitude Estimate</p><p className="font-mono text-text">{dim.magnitude_estimate}</p></div>
                        <div><p className="text-sm text-text-muted">Confidence</p>{confidenceBadge(dim.confidence)}</div>
                      </div>
                    </div>
                  </details>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Financial Resilience */}
          <Card variant="default" padding="lg" id="financial-resilience">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-5 w-5" />
                Financial Resilience
              </CardTitle>
              <CardDescription>Score 0–100, band, key ratios, and financial radar chart</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="flex items-center gap-6 p-4 bg-surface-2 rounded-lg">
                <div className="text-center">
                  <p className={`text-4xl font-bold ${bandColor}`}>{report.resilience.score}</p>
                  <p className="text-sm text-text-muted">{report.resilience.band.charAt(0).toUpperCase() + report.resilience.band.slice(1)} Resilience</p>
                </div>
                <div className="flex-1">
                  <p className="font-medium text-text mb-2">Strengths</p>
                  <div className="flex flex-wrap gap-1">
                    {(report.resilience.strengths ?? []).map((s, i) => (
                      <Badge key={i} variant="subtle" size="sm" className="bg-bucket-positive-bg text-bucket-positive">{s}</Badge>
                    ))}
                  </div>
                  <p className="font-medium text-text mt-4">Weaknesses</p>
                  <div className="flex flex-wrap gap-1">
                    {(report.resilience.weaknesses ?? []).map((w, i) => (
                      <Badge key={i} variant="subtle" size="sm" className="bg-bucket-danger-bg text-bucket-danger">{w}</Badge>
                    ))}
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">Key Ratios</label>
                <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-6">
                  {Object.entries(report.resilience.ratios ?? {}).map(([key, val]) => (
                    <div key={key} className="p-3 bg-surface-2 rounded-lg">
                      <p className="text-sm text-text-muted">{key}</p>
                      <p className="font-mono font-medium text-text">{val}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">Resilience Radar (0–100 Normalized Sub-Scores)</label>
                <div className="h-72 bg-surface-2 rounded-lg border border-border p-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <RadarChart data={radarData} cx="50%" cy="50%" outerRadius="72%">
                      <PolarGrid stroke="var(--color-border)" />
                      <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11, fill: 'var(--color-text)' }} />
                      <PolarRadiusAxis domain={[0, 100]} tick={{ fontSize: 10, fill: 'var(--color-text-muted)' }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'var(--color-surface)',
                          borderColor: 'var(--color-border)',
                          borderRadius: '8px',
                          fontSize: '12px',
                        }}
                      />
                      <Radar
                        name={report.company.symbol}
                        dataKey="score"
                        stroke="var(--color-brand)"
                        fill="var(--color-brand)"
                        fillOpacity={0.3}
                      />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="p-4 bg-brand-light/30 border border-brand/20 rounded-lg">
                <p className="font-medium text-brand mb-1">Runway & Solvency View</p>
                <p className="text-text-muted">
                  {report.monte_carlo
                    ? `Under stressed conditions (P5 tail), estimated liquidity runway is ${report.monte_carlo.cash_runway_months_p5} months with ${report.monte_carlo.prob_covenant_breach_pct}% probability of interest coverage dipping below 1.5x.`
                    : 'Runway resilience derived from audited balance sheet coverage and working capital liquidity.'}
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Parametric Monte Carlo Simulation */}
          {report.monte_carlo && (
            <div id="monte-carlo">
              <MonteCarloChart simulation={report.monte_carlo} symbol={report.company.symbol} />
            </div>
          )}

          {/* Market View */}
          <Card variant="default" padding="lg" id="market-view">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <DollarSign className="h-5 w-5" />
                Market View
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">Technical Posture & Moving Averages</label>
                <div className="flex flex-wrap gap-3">
                  {(report.market_view?.technicals || []).map((tv, idx) => (
                    <div key={idx} className="p-3 bg-surface-2 rounded-lg border border-border flex flex-wrap items-center gap-3">
                      <Badge variant="subtle" size="sm">{tv.period}</Badge>
                      <Badge variant="subtle" size="sm" className="bg-brand-light text-brand capitalize">Bias: {tv.bias}</Badge>
                      {tv.key_levels?.dma_50 && (
                        <span className="text-xs font-mono text-text-muted">50-DMA: ₹{Number(tv.key_levels.dma_50).toFixed(1)}</span>
                      )}
                      {tv.key_levels?.dma_200 && (
                        <span className="text-xs font-mono text-text-muted">200-DMA: ₹{Number(tv.key_levels.dma_200).toFixed(1)}</span>
                      )}
                    </div>
                  ))}
                  <div className="p-3 bg-surface-2 rounded-lg border border-border">
                    <span className="text-xs text-text-muted">Current Spot: </span>
                    <span className="text-sm font-mono font-bold text-text">₹{Number(report.company.price || 0).toLocaleString('en-IN')}</span>
                  </div>
                </div>
              </div>

              <div className="p-4 bg-brand-light/30 border border-brand/20 rounded-lg">
                <p className="font-medium text-brand mb-2">Priced-In Assessment</p>
                <p className="text-text-muted">{report.market_view?.priced_in_note || 'Valuation and momentum assessment completed against trailing DMA bands.'}</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">
                  Recent News & Media Sentiment ({report.market_view?.news_sentiment?.length || 0} headlines)
                </label>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-text-muted">
                        <th className="px-4 py-2">Date</th>
                        <th className="px-4 py-2">Headline</th>
                        <th className="px-4 py-2">Source</th>
                        <th className="px-4 py-2">Sentiment</th>
                        <th className="px-4 py-2">Materiality</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(report.market_view?.news_sentiment || []).map((item, i) => (
                        <tr key={i} className="border-b border-border hover:bg-surface-2">
                          <td className="px-4 py-3 text-text-muted">{item.date}</td>
                          <td className="px-4 py-3 text-text max-w-md">{item.headline}</td>
                          <td className="px-4 py-3 text-text-muted">{item.source}</td>
                          <td className="px-4 py-3">
                            <Badge variant="subtle" size="sm" className={
                              item.sentiment === 'positive' ? 'bg-bucket-positive-bg text-bucket-positive' :
                              item.sentiment === 'negative' ? 'bg-bucket-danger-bg text-bucket-danger' :
                              'bg-bucket-neutral-bg text-bucket-neutral'
                            }>
                              {item.sentiment}
                            </Badge>
                          </td>
                          <td className="px-4 py-3">
                            <Badge variant="subtle" size="sm" className={
                              item.materiality === 'high' ? 'bg-bucket-danger-bg text-bucket-danger' :
                              item.materiality === 'medium' ? 'bg-bucket-negative-bg text-bucket-negative' :
                              'bg-bucket-neutral-bg text-bucket-neutral'
                            }>
                              {item.materiality}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Macro Backdrop */}
          <Card variant="default" padding="lg" id="macro-backdrop">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5" />
                Macro Backdrop
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  { label: 'Nifty 50', value: Number(report.macro_backdrop?.nifty50 ?? 0).toLocaleString('en-IN') },
                  { label: 'Sensex', value: Number(report.macro_backdrop?.sensex ?? 0).toLocaleString('en-IN') },
                  { label: 'India VIX', value: Number(report.macro_backdrop?.vix ?? 0).toFixed(2) },
                  { label: 'USD/INR', value: `₹${Number(report.macro_backdrop?.usdinr ?? 0).toFixed(2)}` },
                  { label: 'Brent Crude', value: `$${Number(report.macro_backdrop?.brent_crude ?? 0).toFixed(2)}` },
                  { label: 'Gold (COMEX)', value: `$${Number(report.macro_backdrop?.gold ?? 0).toLocaleString()}` },
                  { label: 'US 10Y', value: `${Number(report.macro_backdrop?.us_10y ?? 0).toFixed(2)}%` },
                  { label: 'Repo Rate', value: `${Number(report.macro_backdrop?.repo_rate ?? 6.5).toFixed(2)}%` },
                ].map((item, i) => (
                  <Card key={i} variant="outlined" padding="md" className="text-center">
                    <p className="text-sm text-text-muted">{item.label}</p>
                    <p className="text-xl font-bold text-text">{item.value}</p>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Peer Comparison */}
          <Card variant="default" padding="lg" id="peer-comparison">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <CheckCircle className="h-5 w-5" />
                Peer Comparison ({report.company.sector})
              </CardTitle>
            </CardHeader>
            <CardContent>
              {report.peers && report.peers.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-text-muted">
                        <th className="px-4 py-3">Peer</th>
                        <th className="px-4 py-3 text-center">Impact Score</th>
                        <th className="px-4 py-3 text-center">Bucket</th>
                        <th className="px-4 py-3 text-center">vs {report.company.symbol}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.peers.map((peer, i) => (
                        <tr key={i} className="border-b border-border hover:bg-surface-2">
                          <td className="px-4 py-3">
                            <div className="font-medium text-text">{peer.name}</div>
                            <div className="text-xs text-text-muted">{peer.symbol}</div>
                          </td>
                          <td className="px-4 py-3 text-center">
                            <span className="font-mono text-nums">{peer.impact_score > 0 ? '+' : ''}{Number(peer.impact_score).toFixed(2)}</span>
                          </td>
                          <td className="px-4 py-3 text-center">
                            <BucketBadge bucket={peer.bucket} size="sm" />
                          </td>
                          <td className="px-4 py-3 text-center">
                            <Badge variant="subtle" size="sm" className={peer.better_than_subject ? 'bg-bucket-positive-bg text-bucket-positive' : 'bg-bucket-negative-bg text-bucket-negative'}>
                              {peer.better_than_subject ? 'More Resilient' : 'More Exposed'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-sm text-text-muted">No direct peer entities found in {report.company.sector}.</p>
              )}
            </CardContent>
          </Card>

          {/* Strategic Plan — Defend / Capitalize with Interactive Consideration Tracker */}
          <Card variant="default" padding="lg" id="strategic-plan">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Zap className="h-5 w-5 text-brand" />
                    Strategic Action Plan & Decision Tracker
                  </CardTitle>
                  <CardDescription>
                    Actionable roadmap across horizons. Mark initiatives as considered to track strategic deliberation.
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="subtle" className={
                    report.strategy.stance === 'defend' ? 'bg-bucket-negative-bg text-bucket-negative' :
                    report.strategy.stance === 'capitalize' ? 'bg-bucket-positive-bg text-bucket-positive' :
                    'bg-brand-light text-brand'
                  }>
                    Recommended Stance: {report.strategy.stance.toUpperCase()}
                  </Badge>
                </div>
              </div>

              {/* Progress Consideration Banner */}
              {(() => {
                const allList = [
                  ...report.strategy.immediate_0_30d.map(a => ({ ...a, period: 'immediate' })),
                  ...report.strategy.short_term_1_6m.map(a => ({ ...a, period: 'short_term' })),
                  ...report.strategy.long_term_6_24m.map(a => ({ ...a, period: 'long_term' })),
                ];
                const total = allList.length;
                const consideredCount = allList.filter(a => consideredActions[`${a.period}_${a.action}`]).length;
                const pct = total > 0 ? Math.round((consideredCount / total) * 100) : 0;

                return (
                  <div className="mt-4 p-3.5 bg-surface-2 rounded-lg border border-border">
                    <div className="flex items-center justify-between text-xs font-medium text-text mb-1.5">
                      <span className="flex items-center gap-1.5">
                        <CheckSquare className="h-4 w-4 text-brand" />
                        Executive Decision Tracker: <strong>{consideredCount} of {total}</strong> actions evaluated
                      </span>
                      <span className="font-mono text-nums text-text-muted">{pct}%</span>
                    </div>
                    <div className="h-2 bg-surface rounded-full overflow-hidden border border-border">
                      <div
                        className="h-full bg-brand transition-all duration-300"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })()}
            </CardHeader>
            <CardContent className="space-y-6">
              <Tabs defaultValue="all" value={activePlanTab} onChange={handlePlanTabChange} variant="pills" className="mb-6">
                <TabsList aria-label="Plan category filters" className="flex-wrap">
                  <TabsTrigger value="all">
                    <Zap className="h-4 w-4 mr-1.5" />
                    All Initiatives
                  </TabsTrigger>
                  <TabsTrigger value="defend">
                    <Shield className="h-4 w-4 mr-1.5 text-bucket-negative" />
                    Defend (Risk Mitigation)
                  </TabsTrigger>
                  <TabsTrigger value="capitalize">
                    <Target className="h-4 w-4 mr-1.5 text-bucket-positive" />
                    Capitalize (Upside Capture)
                  </TabsTrigger>
                </TabsList>

                {(['all', 'defend', 'capitalize'] as const).map((tabMode) => {
                  const filterByTab = (actions: ActionItem[]) => {
                    if (tabMode === 'all') return actions;
                    if (tabMode === 'capitalize') return actions.filter(classifyIsCapitalize);
                    return actions.filter(a => !classifyIsCapitalize(a));
                  };

                  const immediateFiltered = filterByTab(report.strategy.immediate_0_30d ?? []);
                  const shortTermFiltered = filterByTab(report.strategy.short_term_1_6m ?? []);
                  const longTermFiltered = filterByTab(report.strategy.long_term_6_24m ?? []);

                  const periods = [
                    { label: 'Immediate (0–30 Days)', periodKey: 'immediate', actions: immediateFiltered },
                    { label: 'Short-Term (1–6 Months)', periodKey: 'short_term', actions: shortTermFiltered },
                    { label: 'Long-Term (6–24 Months)', periodKey: 'long_term', actions: longTermFiltered },
                  ];

                  return (
                    <TabsContent key={tabMode} value={tabMode}>
                      <div className="grid gap-6 md:grid-cols-3">
                        {periods.map(({ label, periodKey, actions }) => (
                          <div key={periodKey} className="bg-surface-2/70 rounded-xl p-4 border border-border/80 flex flex-col">
                            <div className="flex items-center justify-between mb-3 pb-2 border-b border-border">
                              <p className="font-semibold text-text text-sm">{label}</p>
                              <Badge variant="subtle" size="sm" className="font-mono text-[11px]">
                                {actions.length} {actions.length === 1 ? 'task' : 'tasks'}
                              </Badge>
                            </div>

                            {actions.length === 0 ? (
                              <p className="text-xs text-text-muted py-6 text-center italic">No {tabMode} actions in this timeframe.</p>
                            ) : (
                              <div className="space-y-3.5 flex-1">
                                {actions.map((action: ActionItem, i) => {
                                  const actionKey = `${periodKey}_${action.action}`;
                                  const isConsidered = !!consideredActions[actionKey];
                                  const capitalizeAction = classifyIsCapitalize(action);

                                  return (
                                    <Card
                                      key={i}
                                      variant="outlined"
                                      padding="md"
                                      className={`transition-all ${
                                        isConsidered
                                          ? 'border-bucket-positive-border bg-bucket-positive-bg/20 shadow-sm'
                                          : 'border-border bg-surface'
                                      }`}
                                    >
                                      <div className="space-y-2.5">
                                        <div className="flex items-start justify-between gap-2">
                                          <div className="flex-1">
                                            <div className="flex items-center gap-1.5 mb-1 flex-wrap">
                                              <Badge variant="subtle" size="sm" className={
                                                capitalizeAction
                                                  ? 'bg-bucket-positive-bg text-bucket-positive text-[10px]'
                                                  : 'bg-brand-light text-brand text-[10px]'
                                              }>
                                                {capitalizeAction ? 'Capitalize' : 'Defend'} · {action.lever}
                                              </Badge>
                                            </div>
                                            <p className={`font-semibold text-sm leading-snug ${isConsidered ? 'text-bucket-positive' : 'text-text'}`}>
                                              {action.action}
                                            </p>
                                          </div>
                                        </div>

                                        <p className="text-xs text-text-muted leading-relaxed">{action.why}</p>

                                        <div className="flex flex-wrap gap-1.5 text-[11px] text-text-muted">
                                          <span className="px-2 py-0.5 bg-surface-2 rounded border border-border">
                                            Owner: <strong className="text-text">{action.owner}</strong>
                                          </span>
                                          <span className="px-2 py-0.5 bg-surface-2 rounded border border-border capitalize">
                                            Effort: <strong className="text-text">{action.cost_effort}</strong>
                                          </span>
                                        </div>

                                        <div className="pt-2 border-t border-border/80 text-xs space-y-1">
                                          <div>
                                            <span className="text-text-muted font-medium">Effect: </span>
                                            <span className="text-text">{action.expected_effect}</span>
                                          </div>
                                          <div>
                                            <span className="text-text-muted font-medium">Risk: </span>
                                            <span className="text-text">{action.risk}</span>
                                          </div>
                                        </div>

                                        <div className="pt-2">
                                          <button
                                            type="button"
                                            onClick={() => handleToggleConsidered(actionKey)}
                                            className={`w-full flex items-center justify-center gap-1.5 py-1.5 px-3 rounded text-xs font-semibold transition-colors ${
                                              isConsidered
                                                ? 'bg-bucket-positive text-white'
                                                : 'bg-surface-2 text-text-muted hover:text-text hover:bg-surface border border-border'
                                            }`}
                                          >
                                            {isConsidered ? <CheckSquare className="h-3.5 w-3.5" /> : <Square className="h-3.5 w-3.5" />}
                                            {isConsidered ? 'Evaluated & Considered ✓' : 'Mark as Considered'}
                                          </button>
                                        </div>
                                      </div>
                                    </Card>
                                  );
                                })}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </TabsContent>
                  );
                })}
              </Tabs>
            </CardContent>
          </Card>

          {/* KPIs & Trigger Points */}
          <Card variant="default" padding="lg" id="kpis-triggers">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Target className="h-5 w-5" />
                KPIs & Trigger Points
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">KPIs to Track</label>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-text-muted">
                        <th className="px-4 py-2">KPI</th>
                        <th className="px-4 py-2">Target</th>
                        <th className="px-4 py-2">Frequency</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.strategy.kpis_to_track.map((kpi, i) => (
                        <tr key={i} className="border-b border-border hover:bg-surface-2">
                          <td className="px-4 py-3 font-medium text-text">{kpi.kpi}</td>
                          <td className="px-4 py-3 font-mono text-text">{kpi.target}</td>
                          <td className="px-4 py-3 text-text-muted">{kpi.frequency}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-3">Trigger Points (If X → Switch to Y)</label>
                <div className="space-y-2">
                  {report.strategy.trigger_points.map((trigger, i) => (
                    <Card key={i} variant="outlined" padding="md" className="bg-bucket-negative-bg/30 border-bucket-negative-border">
                      <div className="flex items-center gap-3">
                        <AlertCircle className="h-5 w-5 text-bucket-negative" />
                        <div className="flex-1">
                          <p className="font-medium text-text">{trigger.condition}</p>
                          <p className="text-sm text-text-muted">→ Switch plan: {trigger.then_switch_to}</p>
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Plan Risks & Assumptions */}
          <Card variant="default" padding="lg" id="plan-risks">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertCircle className="h-5 w-5" />
                Plan Risks & Assumptions
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-6 md:grid-cols-2">
              <div>
                <p className="font-medium text-text mb-2">Plan Risks</p>
                <ul className="list-disc list-inside space-y-1 text-text-muted">
                  {report.strategy.plan_risks.map((r, i) => <li key={i}>{r}</li>)}
                </ul>
              </div>
              <div>
                <p className="font-medium text-text mb-2">Key Assumptions</p>
                <ul className="list-disc list-inside space-y-1 text-text-muted">
                  {report.strategy.assumptions.map((a, i) => <li key={i}>{a}</li>)}
                </ul>
              </div>
            </CardContent>
          </Card>

          {/* Scenarios */}
          <Card variant="default" padding="lg" id="scenarios">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Eye className="h-5 w-5" />
                Plan Scenarios
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {(report.scenarios ?? []).map((scenario: Scenario, i) => {
                const sName = (scenario.name || 'base').toLowerCase();
                const isBest = sName.includes('best') || sName.includes('bull');
                const isWorst = sName.includes('worst') || sName.includes('bear');
                return (
                  <Card key={i} variant="outlined" padding="md" className={
                    isBest ? 'border-bucket-positive-border bg-bucket-positive-bg/30' :
                    isWorst ? 'border-bucket-danger-border bg-bucket-danger-bg/30' :
                    'border-border'
                  }>
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <Badge variant="subtle" size="sm" className={
                            isBest ? 'bg-bucket-positive-bg text-bucket-positive' :
                            isWorst ? 'bg-bucket-danger-bg text-bucket-danger' :
                            'bg-brand-light text-brand'
                          }>
                            {scenario.name.charAt(0).toUpperCase() + scenario.name.slice(1)} Case
                          </Badge>
                        </div>
                        <p className="text-text-muted">{scenario.narrative}</p>
                        {(scenario.triggers ?? []).length > 0 && (
                          <div className="mt-2">
                            <p className="text-sm font-medium text-text mb-1">Triggers:</p>
                            <div className="flex flex-wrap gap-1">
                              {(scenario.triggers ?? []).map((t, ti) => (
                                <Chip key={ti} variant="outline" size="sm">{t}</Chip>
                              ))}
                            </div>
                          </div>
                        )}
                        {(scenario.bucket_shifts ?? []).length > 0 && (
                          <div className="mt-2">
                            <p className="text-sm font-medium text-text mb-1">Bucket Shifts:</p>
                            <div className="flex flex-wrap gap-1">
                              {(scenario.bucket_shifts ?? []).map((shift, si) => (
                                <Chip key={si} variant="outline" size="sm">
                                  {shift.symbol ? `${shift.symbol}: ` : ''}{shift.from} {'\u2192'} {shift.to}
                                </Chip>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </Card>
                );
              })}
            </CardContent>
          </Card>

          {/* Historical Analogues */}
          <Card variant="default" padding="lg" id="analogues">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5" />
                Historical Analogues
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {(report.analogues ?? []).map((analogue, i) => (
                <Card key={i} variant="outlined" padding="md">
                  <p className="font-medium text-text">{analogue.event}</p>
                  <p className="text-sm text-text-muted">{analogue.date}</p>
                  <p className="text-text-muted mt-1">{analogue.outcome}</p>
                </Card>
              ))}
            </CardContent>
          </Card>

          {/* Limitations */}
          <Card variant="default" padding="lg" id="limitations" className="bg-bucket-negative-bg border-bucket-negative-border">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertCircle className="h-5 w-5" />
                Limitations
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="list-disc list-inside space-y-1 text-text-muted">
                {(report.limitations ?? []).map((l, i) => <li key={i}>{l}</li>)}
              </ul>
            </CardContent>
          </Card>

          {/* Case Study & Story Summary */}
          <CaseStudyStoryCard
            story={
              report.case_study_story ?? {
                title: `The Complete Story for ${report.company.name} (${report.company.symbol})`,
                the_problem: `This report explains how '${report.event.headline}' reaches ${report.company.name} in the ${report.company.sector} industry.`,
                who_gets_hit_or_helped: `${report.company.name} scores ${report.company.impact_score > 0 ? '+' : ''}${report.company.impact_score.toFixed(1)} out of 5 with a financial strength score of ${report.resilience.score}/100.`,
                what_will_happen_next: report.monte_carlo
                  ? `Even under a tougher downside stress scenario, ${report.company.name} has roughly ${report.monte_carlo.cash_runway_months_p5} months of cash runway while adapting costs and prices.`
                  : `Over the next few weeks and quarters, ${report.company.name} will adjust pricing, costs, and customer delivery schedules.`,
                everyday_example: `Case Study — Inside ${report.company.name}: The top near-term step is '${report.strategy.immediate_0_30d?.[0]?.action || 'Protect cash flow and watch costs'}', while keeping peers in ${report.company.sector} in view.`,
                what_you_should_do: (report.strategy.trigger_points ?? []).length > 0
                  ? report.strategy.trigger_points.slice(0, 3).map((tp) => `Watch for: ${tp.condition} — then expect ${tp.then_switch_to}.`)
                  : [`Follow ${report.company.symbol}'s upcoming updates on sales, costs, and official announcements.`],
              }
            }
          />

          {/* Appendix */}
          <Card variant="default" padding="lg" id="appendix">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Appendix
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <p className="font-medium text-text mb-2">Models Used</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    {(report.appendix?.models_used ?? []).map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-text mb-2">Prompt Versions</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    {(report.appendix?.prompt_versions ?? []).map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-text mb-2">Generation Stats</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    <li>LLM Calls: {report.appendix?.call_count ?? 0}</li>
                    <li>Generation Time: {report.appendix?.generation_time_seconds ?? 0}s</li>
                    <li>Depth: {report.appendix?.depth ?? 'standard'}</li>
                    <li>Generated: {report.appendix?.generated_at ? new Date(report.appendix.generated_at).toLocaleString() : 'N/A'}</li>
                  </ul>
                </div>
              </div>
              <div className="pt-4 border-t border-border p-4 bg-surface-2 rounded-lg text-sm text-text-muted">
                <strong>Disclaimer:</strong> Automated macro & equity scenario modeling for research and educational use only — not SEBI-registered investment advice. See Help for methodology & caveats.
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Sticky TOC */}
        <div className="hidden lg:block no-print">
          <Card variant="default" padding="lg" className="sticky top-24 h-fit">
            <CardTitle className="text-sm">Table of Contents</CardTitle>
            <nav className="mt-4 space-y-1.5 text-sm" aria-label="Company report sections">
              {[
                { label: 'At a Glance', id: 'at-a-glance' },
                { label: 'Event & Channels', id: 'event-channels' },
                { label: 'Company Snapshot', id: 'company-snapshot' },
                { label: 'Impact by Dimension', id: 'impact-dimension' },
                { label: 'Financial Resilience', id: 'financial-resilience' },
                ...(report.monte_carlo ? [{ label: 'Monte Carlo', id: 'monte-carlo' }] : []),
                { label: 'Market View', id: 'market-view' },
                { label: 'Macro Backdrop', id: 'macro-backdrop' },
                { label: 'Peer Comparison', id: 'peer-comparison' },
                { label: 'Strategic Action Plan', id: 'strategic-plan' },
                { label: 'KPIs & Triggers', id: 'kpis-triggers' },
                { label: 'Plan Risks', id: 'plan-risks' },
                { label: 'Scenarios', id: 'scenarios' },
                { label: 'Analogues', id: 'analogues' },
                { label: 'Limitations', id: 'limitations' },
                { label: 'Story & Case Study', id: 'case-study-story' },
                { label: 'Appendix', id: 'appendix' },
              ].map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => document.getElementById(item.id)?.scrollIntoView({ behavior: 'smooth' })}
                  className="block w-full text-left py-1 text-text-muted hover:text-brand transition-colors"
                >
                  {item.label}
                </button>
              ))}
            </nav>
          </Card>
        </div>
      </div>
    </div>
  );
}