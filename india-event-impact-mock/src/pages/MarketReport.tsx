import { useEffect, useMemo, useState } from 'react';
import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Badge, BucketBadge, BucketDot, Chip, ChannelChip, Tabs, TabsList, TabsTrigger, TabsContent, Skeleton, TableSkeleton, Drawer, useToast, CaseStudyStoryCard } from '@/components';
import { ArrowLeft, Download, RefreshCw, Share2, ChevronRight, BarChart2, TrendingUp, AlertCircle, CheckCircle, Shield, Clock, Eye, FileText, Building2, Filter, X, ExternalLink } from 'lucide-react';
import { useParams, useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { saveCompanyDraft, saveMarketDraft } from '@/utils/storage';
import type { MarketReport, SectorImpact, CompanyImpact, CaseStudyStory } from '@/types';

const scoreCircleClass = (score: number) => {
  if (score <= -3.0) return 'bg-bucket-danger-bg text-bucket-danger';
  if (score <= -0.5) return 'bg-bucket-negative-bg text-bucket-negative';
  if (score < 0.5) return 'bg-bucket-neutral-bg text-bucket-neutral';
  if (score < 3.0) return 'bg-bucket-positive-bg text-bucket-positive';
  return 'bg-bucket-gain-bg text-bucket-gain';
};

const EVENT_TYPE_LABELS: Record<string, string> = {
  commodity_shock: 'Fuel, Metal & Farm Prices',
  monetary_policy: 'Interest Rates & Bank Loans',
  policy_change: 'Government Rules & Spending',
  trade_action: 'Import / Export Taxes & Trade',
  geopolitical: 'World News & Politics',
  corporate: 'Company News',
  other: 'General Economy & Business',
};

const MAGNITUDE_LABELS: Record<string, string> = {
  extreme: 'Very Big',
  high: 'Big',
  medium: 'Medium',
  low: 'Small',
};

const DURATION_LABELS: Record<string, string> = {
  short: 'Short-Term (Days to Weeks)',
  medium: 'Medium-Term (Weeks to Months)',
  long: 'Long-Term (Many Months)',
};

const CERTAINTY_LABELS: Record<string, string> = {
  high: 'Confirmed / Clear',
  medium: 'Partly Confirmed',
  low: 'Early / Still Unclear',
};

const DIRECTION_LABELS: Record<string, string> = {
  positive: 'Mostly Helpful',
  negative: 'Mostly Harmful',
  mixed: 'Mixed (Some Helped, Some Hurt)',
  neutral: 'Very Little Change',
};

const formatReadable = (map: Record<string, string>, raw?: string) => {
  const key = (raw || '').toLowerCase().trim();
  return map[key] || (raw ? raw.replace(/_/g, ' ') : 'General');
};

export function MarketReport() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [report, setReport] = useState<MarketReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedSector, setSelectedSector] = useState<string | null>(null);
  const [selectedCompany, setSelectedCompany] = useState<CompanyImpact | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setReport(null);
    setSelectedSector(null);
    setSelectedCompany(null);

    const fetchReport = async () => {
      if (id) {
        try {
          const data = await apiClient.fetchReportById(id);
          if (active) setReport(data);
        } catch (err) {
          console.error('Failed to load market report:', err);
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

  const allScoredCompanies = useMemo(() => {
    if (!report) return [];
    const seen = new Set<string>();
    const combined: CompanyImpact[] = [];
    for (const c of [...(report.companies ?? []), ...(report.uncertain ?? [])]) {
      const sym = (c.symbol || '').toUpperCase();
      if (!sym || !seen.has(sym)) {
        if (sym) seen.add(sym);
        combined.push(c);
      }
    }
    return combined;
  }, [report]);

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
          <Button variant="primary" className="mt-4" onClick={() => navigate('/market')}>Back to Market Input</Button>
        </Card>
      </div>
    );
  }

  const bucketCountsWithUncertain = allScoredCompanies.reduce((acc, c) => {
    acc[c.bucket] = (acc[c.bucket] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  const netMarketImpact = report.verdict?.net_market_impact ?? 0;
  const verdictBoxClass = netMarketImpact >= 0.3
    ? 'bg-bucket-positive-bg border-bucket-positive-border'
    : netMarketImpact <= -0.3
      ? 'bg-bucket-negative-bg border-bucket-negative-border'
      : 'bg-surface border-border';
  const verdictIconClass = netMarketImpact >= 0.3
    ? 'text-bucket-positive'
    : netMarketImpact <= -0.3
      ? 'text-bucket-negative'
      : 'text-text-muted';

  const handleShare = async () => {
    try {
      await navigator.clipboard?.writeText(window.location.href);
      addToast({ type: 'success', title: 'Link copied', message: 'Report link copied to clipboard.' });
    } catch {
      addToast({ type: 'error', title: 'Copy failed', message: 'Copy the URL directly from your browser address bar.' });
    }
  };

  const depthLabel = report.appendix?.depth
    ? report.appendix.depth.charAt(0).toUpperCase() + report.appendix.depth.slice(1)
    : 'Standard';

  const marketStory: CaseStudyStory = report.case_study_story ?? {
    title: `The Story in Simple Words: '${report.event.headline}'`,
    the_problem: report.executive_summary || report.event.summary || `This report explains how '${report.event.headline}' affects everyday Indian businesses.`,
    who_gets_hit_or_helped: (() => {
      const hurt = (report.sectors ?? []).filter((s) => s.score <= -0.5).slice(0, 3).map((s) => s.sector);
      const gain = [...(report.sectors ?? [])].reverse().filter((s) => s.score >= 0.5).slice(0, 3).map((s) => s.sector);
      if (hurt.length && gain.length) {
        return `Industries facing pressure include ${hurt.join(', ')}, while ${gain.join(', ')} stand to benefit or hold steadier.`;
      }
      if (hurt.length) return `Industries most under pressure from this news are ${hurt.join(', ')}.`;
      if (gain.length) return `Industries best placed to benefit from this news are ${gain.join(', ')}.`;
      return 'Most Indian industries experience only mild day-to-day changes from this news.';
    })(),
    what_will_happen_next: (report.timeline ?? []).map((t) => `${t.period}: ${(t.events ?? []).join(' ')}`).join(' ') || 'Initial market swings tend to settle as companies and officials release clearer updates over the following weeks.',
    everyday_example: allScoredCompanies[0]
      ? `Case Study — ${allScoredCompanies[0].name} (${allScoredCompanies[0].symbol}, ${allScoredCompanies[0].sector}): ${allScoredCompanies[0].reasoning}`
      : `An everyday Indian business affected by '${report.event.headline}' watches its daily bills, customer demand, and borrowing costs before updating prices.`,
    what_you_should_do: (report.watchlist ?? []).length > 0
      ? report.watchlist.slice(0, 3).map((w) => `${w.trigger}: ${w.action}`)
      : ['Wait for clear follow-up updates before making big changes, and focus on financially steady businesses with low debt.'],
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
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <Badge variant="outline" size="sm">Market Impact</Badge>
              <Badge variant="subtle" className="bg-brand-light text-brand">Depth: {depthLabel}</Badge>
              <Badge
                variant="subtle"
                className={
                  (report.appendix?.call_count ?? 0) > 0 ||
                  (report.appendix?.models_used ?? []).some((m) => !m.includes('deterministic'))
                    ? 'bg-bucket-positive-bg text-bucket-positive'
                    : 'bg-surface-2 text-text-muted'
                }
              >
                {(report.appendix?.call_count ?? 0) > 0 ||
                (report.appendix?.models_used ?? []).some((m) => !m.includes('deterministic'))
                  ? `Live AI Research (${report.appendix?.call_count ?? 0} calls)`
                  : 'Offline Knowledge Base'}
              </Badge>
              <span className="text-xs text-text-muted">
                {report.id} · {report.appendix?.generated_at ? new Date(report.appendix.generated_at).toLocaleDateString() : 'Live'}
              </span>
            </div>
            <h1 className="text-display text-2xl font-bold text-text">{report.event.headline} — Market Impact Report</h1>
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
            saveMarketDraft({
              eventText: report.event.raw_input || report.event.headline,
              depth: report.appendix?.depth || 'standard',
            });
            navigate('/market/confirm');
          }}><RefreshCw className="h-4 w-4" /> Re-run</Button>
          <Button variant="outline" onClick={handleShare}><Share2 className="h-4 w-4" /> Share</Button>
        </div>
      </div>

      {/* Executive Summary + Verdict */}
      <div className="report-layout-grid grid gap-6 lg:grid-cols-4">
        <div className="lg:col-span-3 space-y-6">
          {/* Executive Summary */}
          <Card variant="default" padding="lg" id="executive-summary">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Quick Summary
              </CardTitle>
            </CardHeader>
            <CardContent className="prose text-text-muted space-y-2">
              <p>{report.executive_summary || report.event.summary || `How "${report.event.headline}" may affect Indian businesses and industries.`}</p>
              {report.verdict && (
                <p className="text-sm">
                  <strong>Overall Score (-5 to +5):</strong> {netMarketImpact > 0 ? '+' : ''}{netMarketImpact.toFixed(2)} ·{' '}
                  <strong>Industries Helped:</strong> {report.verdict.positive_sectors_count ?? 0} ·{' '}
                  <strong>Industries Hurt:</strong> {report.verdict.negative_sectors_count ?? 0} ·{' '}
                  <strong>Spread:</strong> {report.verdict.volatility_regime || 'Varies by Industry'}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Verdict Box */}
          <Card variant="default" padding="lg" id="verdict-box" className={verdictBoxClass}>
            <div className="grid gap-4 md:grid-cols-4">
              <div className="text-center">
                <p className={`text-3xl font-bold ${verdictIconClass}`}>
                  {netMarketImpact >= 0.3 ? '▲' : netMarketImpact <= -0.3 ? '▼' : '●'}
                </p>
                <p className="text-sm text-text-muted">Overall Outlook</p>
                <p className="font-medium text-text">{report.verdict?.overall_bias || 'Balanced'}</p>
              </div>
              <div className="text-center">
                <p className="text-3xl font-bold text-text">{allScoredCompanies.length}</p>
                <p className="text-sm text-text-muted">Companies Checked</p>
              </div>
              <div className="text-center">
                <p className="text-3xl font-bold text-text">{bucketCountsWithUncertain.danger || 0}</p>
                <p className="text-sm text-text-muted">High Danger</p>
              </div>
              <div className="text-center">
                <p className="text-3xl font-bold text-text">{bucketCountsWithUncertain.gain || 0}</p>
                <p className="text-sm text-text-muted">Massive Gain</p>
              </div>
            </div>
            <div className="mt-4 flex flex-wrap gap-3">
              <BucketBadge bucket="danger" size="sm" />
              <BucketBadge bucket="negative" size="sm" />
              <BucketBadge bucket="neutral" size="sm" />
              <BucketBadge bucket="positive" size="sm" />
              <BucketBadge bucket="gain" size="sm" />
            </div>
          </Card>

          {/* Event Details */}
          <Card variant="default" padding="lg" id="event-details">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertCircle className="h-5 w-5" />
                About This News
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Headline</label>
                  <p className="font-medium text-text">{report.event.headline}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Topic</label>
                  <p className="font-medium text-text">{formatReadable(EVENT_TYPE_LABELS, report.event.event_type)}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Regions Affected</label>
                  <div className="flex flex-wrap gap-2">
                    {report.event.geographies.map((g, i) => (
                      <Chip key={i} variant="outline">{g}</Chip>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Size of Impact</label>
                  <p className="font-medium text-text">{formatReadable(MAGNITUDE_LABELS, report.event.magnitude)}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">How Long It Could Last</label>
                  <p className="font-medium text-text">{formatReadable(DURATION_LABELS, report.event.duration)}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">How Clear This News Is</label>
                  <p className="font-medium text-text">{formatReadable(CERTAINTY_LABELS, report.event.certainty)}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-text-muted mb-1">Overall Effect on India</label>
                  <p className="font-medium text-text">{formatReadable(DIRECTION_LABELS, report.event.direction_for_india)}</p>
                </div>
              </div>

              <div className="pt-4 border-t border-border">
                <label className="block text-sm font-medium text-text-muted mb-2">Main Facts from This News</label>
                <div className="flex flex-wrap gap-2">
                  {(report.event.key_facts ?? []).map((fact, i) => (
                    <Chip key={i} variant="outline">{fact}</Chip>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-text-muted mb-2">Questions Still Unanswered</label>
                <div className="flex flex-wrap gap-2">
                  {(report.event.unknowns ?? []).map((u, i) => (
                    <Chip key={i} variant="outline" className="bg-bucket-neutral-bg border-bucket-neutral-border text-bucket-neutral">
                      {u}
                    </Chip>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Transmission Channels */}
          <Card variant="default" padding="lg" id="transmission-channels">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <TrendingUp className="h-5 w-5" />
                How This News Affects Businesses
              </CardTitle>
              <CardDescription>Main everyday business areas affected (more dots = stronger impact)</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {([
                { key: 'direct_1st_order', title: 'Direct Impact (1st-Order)', fallback: true },
                { key: 'indirect_2nd_order', title: 'Follow-On Economy Effects (2nd-Order)', fallback: false },
                { key: 'tertiary_3rd_order', title: 'Wider Market Ripple (3rd-Order)', fallback: false },
              ] as const).map((tier) => {
                const tierChannels = (report.channels ?? []).filter((ch) =>
                  tier.fallback
                    ? !ch.directness || ch.directness === tier.key || (ch.directness !== 'indirect_2nd_order' && ch.directness !== 'tertiary_3rd_order')
                    : ch.directness === tier.key
                );
                if (tierChannels.length === 0) return null;
                return (
                  <div key={tier.key} className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wider text-text-muted">{tier.title}</p>
                    <div className="flex flex-wrap gap-2.5">
                      {tierChannels.map((ch, i) => (
                        <ChannelChip
                          key={i}
                          channel={ch.channel}
                          strength={Math.max(1, Math.min(5, Math.round(ch.strength))) as 1 | 2 | 3 | 4 | 5}
                          direction={ch.direction}
                        />
                      ))}
                    </div>
                  </div>
                );
              })}
              {(report.channels ?? []).some((ch) => ch.reason) && (
                <div className="pt-3 space-y-1.5 border-t border-border text-sm text-text-muted">
                  {(report.channels ?? []).map((ch, i) => ch.reason ? (
                    <p key={i}>
                      <strong className="text-text">{ch.channel}:</strong> {ch.reason}
                    </p>
                  ) : null)}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Market & Economy Numbers */}
          <Card variant="default" padding="lg" id="macro-backdrop">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5" />
                Today's Market &amp; Economy Numbers {report.macro_backdrop?.timestamp ? `(updated ${new Date(report.macro_backdrop.timestamp).toLocaleString()})` : ''}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  { label: 'Nifty 50', hint: 'Top 50 Indian stocks', value: Number(report.macro_backdrop?.nifty50 ?? 0).toLocaleString('en-IN'), icon: TrendingUp },
                  { label: 'Sensex', hint: 'Top 30 BSE stocks', value: Number(report.macro_backdrop?.sensex ?? 0).toLocaleString('en-IN'), icon: TrendingUp },
                  { label: 'India VIX', hint: 'Market fear & swings meter', value: Number(report.macro_backdrop?.vix ?? 0).toFixed(2), icon: BarChart2 },
                  { label: 'US Dollar Rate', hint: '1 US Dollar in Rupees', value: `₹${Number(report.macro_backdrop?.usdinr ?? 0).toFixed(2)}`, icon: TrendingUp },
                  { label: 'Global Oil Price', hint: 'Brent oil per barrel', value: `$${Number(report.macro_backdrop?.brent_crude ?? 0).toFixed(2)}`, icon: TrendingUp },
                  { label: 'Gold Price', hint: 'Global gold rate', value: `$${Number(report.macro_backdrop?.gold ?? 0).toLocaleString()}`, icon: TrendingUp },
                  { label: 'US 10-Yr Rate', hint: 'US govt borrowing rate', value: `${Number(report.macro_backdrop?.us_10y ?? 0).toFixed(2)}%`, icon: TrendingUp },
                  { label: 'RBI Base Rate', hint: 'India bank lending rate', value: `${Number(report.macro_backdrop?.repo_rate ?? 6.5).toFixed(2)}%`, icon: Clock },
                ].map((item, i) => (
                  <Card key={i} variant="outlined" padding="md" className="text-center">
                    <p className="text-sm font-medium text-text">{item.label}</p>
                    <p className="text-xs text-text-muted">{item.hint}</p>
                    <div className="flex items-center justify-center gap-1 mt-1.5">
                      <item.icon className="h-4 w-4 text-brand" />
                      <span className="text-xl font-bold text-text">{item.value}</span>
                    </div>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Sector Heatmap */}
          <Card variant="default" padding="lg" id="sector-heatmap">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <BarChart2 className="h-5 w-5" />
                    Industries Most Hurt &amp; Helped
                  </CardTitle>
                  <CardDescription>
                    Score from -5 (big hit) to +5 (big boost). Click any industry to filter the companies below.
                  </CardDescription>
                </div>
                {selectedSector && (
                  <Button variant="outline" size="sm" onClick={() => setSelectedSector(null)} className="flex items-center gap-1.5 text-xs">
                    <X className="h-3.5 w-3.5" /> Clear Industry Filter ({selectedSector})
                  </Button>
                )}
              </div>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-text-muted">
                      <th className="px-4 py-3 font-medium">Industry</th>
                      <th className="px-4 py-3 font-medium text-center">Score</th>
                      <th className="px-4 py-3 font-medium text-center">Confidence</th>
                      <th className="px-4 py-3 font-medium">Main Reason</th>
                      <th className="px-4 py-3 font-medium">Why It Is Affected</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.sectors.map((sector: SectorImpact, i) => {
                      const isSelected = selectedSector === sector.sector;
                      return (
                        <tr
                          key={i}
                          onClick={() => setSelectedSector(prev => prev === sector.sector ? null : sector.sector)}
                          className={`border-b border-border cursor-pointer transition-colors ${
                            isSelected ? 'bg-brand/10 border-l-4 border-l-brand' : 'hover:bg-surface-2'
                          }`}
                        >
                          <td className="px-4 py-3 font-medium text-text flex items-center gap-2">
                            {sector.sector}
                            {isSelected && <Badge variant="subtle" size="sm" className="bg-brand-light text-brand text-[10px]">Active Filter</Badge>}
                          </td>
                          <td className="px-4 py-3 text-center">
                            <span className={`inline-flex items-center justify-center w-10 h-10 rounded-full font-bold ${scoreCircleClass(sector.score)}`}>
                              {sector.score > 0 ? '+' : ''}{Number(sector.score).toFixed(1)}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-center">
                            <Badge variant="subtle" size="sm" className={
                              sector.confidence === 'high' ? 'bg-bucket-positive-bg text-bucket-positive' :
                              sector.confidence === 'medium' ? 'bg-bucket-negative-bg text-bucket-negative' :
                              'bg-bucket-danger-bg text-bucket-danger'
                            }>
                              {sector.confidence}
                            </Badge>
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-1">
                              {sector.key_channels.map((ch, ci) => (
                                <Chip key={ci} variant="outline" size="sm">{ch}</Chip>
                              ))}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-text-muted max-w-md">{sector.reason}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {/* Company Buckets - 5 tabs */}
          <Card variant="default" padding="lg" id="company-buckets">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <CheckCircle className="h-5 w-5" />
                    Companies Affected (Grouped by Impact)
                  </CardTitle>
                  <CardDescription>
                    Companies sorted from most hurt to biggest winners. Click any company for simple details.
                  </CardDescription>
                </div>
                {selectedSector && (
                  <Badge variant="subtle" className="bg-brand-light text-brand flex items-center gap-1.5 py-1 px-2.5">
                    <Filter className="h-3.5 w-3.5" />
                    Industry: {selectedSector}
                    <button type="button" onClick={() => setSelectedSector(null)} className="ml-1 hover:text-text font-bold" aria-label="Clear filter">×</button>
                  </Badge>
                )}
              </div>
            </CardHeader>
            <CardContent>
              <Tabs defaultValue="danger" variant="pills" className="mb-6">
                <TabsList aria-label="Impact buckets" className="flex-wrap">
                  {(['danger', 'negative', 'neutral', 'positive', 'gain'] as const).map((b) => {
                    const count = allScoredCompanies.filter(
                      c => c.bucket === b && (!selectedSector || c.sector === selectedSector)
                    ).length;
                    const labels: Record<string, string> = {
                      danger: 'High Danger',
                      negative: 'Moderate Negative',
                      neutral: 'Little/No Effect',
                      positive: 'Moderate Positive',
                      gain: 'Massive Gain',
                    };
                    return (
                      <TabsTrigger key={b} value={b}>
                        <BucketDot bucket={b} size="sm" />
                        {labels[b]}
                        <Badge variant="subtle" size="sm" className={`ml-1 ${
                          b === 'danger' ? 'bg-bucket-danger-bg text-bucket-danger' :
                          b === 'negative' ? 'bg-bucket-negative-bg text-bucket-negative' :
                          b === 'neutral' ? 'bg-bucket-neutral-bg text-bucket-neutral' :
                          b === 'positive' ? 'bg-bucket-positive-bg text-bucket-positive' :
                          'bg-bucket-gain-bg text-bucket-gain'
                        }`}>
                          {count}
                        </Badge>
                      </TabsTrigger>
                    );
                  })}
                </TabsList>

                {(['danger', 'negative', 'neutral', 'positive', 'gain'] as const).map((bucket) => {
                  const bucketCompanies = allScoredCompanies.filter(
                    c => c.bucket === bucket && (!selectedSector || c.sector === selectedSector)
                  );

                  return (
                    <TabsContent key={bucket} value={bucket}>
                      {bucketCompanies.length === 0 ? (
                        <div className="py-8 text-center text-text-muted">
                          <p>No companies found in this bucket{selectedSector ? ` for sector "${selectedSector}"` : ''}.</p>
                          {selectedSector && (
                            <Button variant="ghost" size="sm" onClick={() => setSelectedSector(null)} className="mt-2 text-brand">
                              Clear sector filter
                            </Button>
                          )}
                        </div>
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="border-b border-border text-left text-text-muted">
                                <th className="px-4 py-2">Company</th>
                                <th className="px-4 py-2">Industry</th>
                                <th className="px-4 py-2 text-center">Score</th>
                                <th className="px-4 py-2">Main Reason</th>
                                <th className="px-4 py-2">Confidence</th>
                                <th className="px-4 py-2">Why It Is Affected</th>
                                <th className="px-4 py-2 text-right">Details</th>
                              </tr>
                            </thead>
                            <tbody>
                              {bucketCompanies.map((company: CompanyImpact, i) => (
                                <tr
                                  key={i}
                                  onClick={() => setSelectedCompany(company)}
                                  className="border-b border-border hover:bg-surface-2 cursor-pointer transition-colors"
                                >
                                  <td className="px-4 py-3">
                                    <div className="font-medium text-text">{company.name}</div>
                                    <div className="text-xs text-text-muted">{company.symbol}</div>
                                  </td>
                                  <td className="px-4 py-3 text-text-muted">{company.sector}</td>
                                  <td className="px-4 py-3 text-center">
                                    <span className={`inline-flex items-center justify-center w-10 h-10 rounded-full font-bold ${scoreCircleClass(company.impact_score)}`}>
                                      {company.impact_score > 0 ? '+' : ''}{company.impact_score.toFixed(1)}
                                    </span>
                                  </td>
                                  <td className="px-4 py-3">
                                    <div className="flex flex-wrap gap-1">
                                      {company.primary_channels.slice(0, 3).map((ch, ci) => (
                                        <Chip key={ci} variant="outline" size="sm">{ch}</Chip>
                                      ))}
                                      {company.primary_channels.length > 3 && (
                                        <Chip variant="outline" size="sm">+{company.primary_channels.length - 3}</Chip>
                                      )}
                                    </div>
                                  </td>
                                  <td className="px-4 py-3 text-center">
                                    <Badge variant="subtle" size="sm" className={
                                      company.confidence === 'high' ? 'bg-bucket-positive-bg text-bucket-positive' :
                                      company.confidence === 'medium' ? 'bg-bucket-negative-bg text-bucket-negative' :
                                      'bg-bucket-danger-bg text-bucket-danger'
                                    }>
                                      {company.confidence}
                                    </Badge>
                                  </td>
                                  <td className="px-4 py-3 text-text-muted max-w-md">{company.reasoning}</td>
                                  <td className="px-4 py-3 text-right">
                                    <Button variant="ghost" size="sm" className="h-7 text-xs text-brand hover:text-brand-hover">
                                      View <ChevronRight className="h-3.5 w-3.5 ml-1" />
                                    </Button>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </TabsContent>
                  );
                })}
              </Tabs>
            </CardContent>
          </Card>

          {/* Uncertain / Low Confidence */}
          {report.uncertain.length > 0 && (
            <Card variant="default" padding="lg" className="bg-bucket-negative-bg border-bucket-negative-border" id="uncertain-list">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <AlertCircle className="h-5 w-5" />
                  Companies Harder to Predict
                </CardTitle>
                <CardDescription>Companies where key details are still missing, so the exact effect could change</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-text-muted">
                        <th className="px-4 py-2">Company</th>
                        <th className="px-4 py-2">Industry</th>
                        <th className="px-4 py-2">Score</th>
                        <th className="px-4 py-2">What Is Still Unclear</th>
                        <th className="px-4 py-2 text-right">Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.uncertain.map((company: CompanyImpact, i) => (
                        <tr
                          key={i}
                          onClick={() => setSelectedCompany(company)}
                          className="border-b border-border hover:bg-surface-2 cursor-pointer transition-colors"
                        >
                          <td className="px-4 py-3 font-medium text-text">{company.name} <span className="text-xs text-text-muted">({company.symbol})</span></td>
                          <td className="px-4 py-3 text-text-muted">{company.sector}</td>
                          <td className="px-4 py-3 text-center">
                            <span className="font-mono text-nums">{company.impact_score > 0 ? '+' : ''}{company.impact_score.toFixed(1)}</span>
                          </td>
                          <td className="px-4 py-3 text-text-muted">
                            <ul className="list-disc list-inside space-y-1">
                              {company.data_gaps.map((gap, gi) => <li key={gi}>{gap}</li>)}
                            </ul>
                          </td>
                          <td className="px-4 py-3 text-right">
                            <Button variant="ghost" size="sm" className="h-7 text-xs text-brand hover:text-brand-hover">
                              View <ChevronRight className="h-3.5 w-3.5 ml-1" />
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Timeline */}
          <Card variant="default" padding="lg" id="timeline">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5" />
                How Impact Plays Out Over Time
              </CardTitle>
              <CardDescription>What usually happens first, over the next few weeks, and later—explained in everyday words</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {(report.timeline ?? []).map((item, i) => (
                <Card key={i} variant="outlined" padding="md">
                  <div className="flex flex-col sm:flex-row gap-4">
                    <div className="flex-shrink-0 sm:w-44 font-medium text-text">{item.period}</div>
                    <div className="flex-1">
                      <ul className="list-disc list-inside space-y-1 text-text-muted">
                        {(item.events ?? []).map((e, ei) => <li key={ei}>{e}</li>)}
                      </ul>
                    </div>
                  </div>
                </Card>
              ))}
            </CardContent>
          </Card>

          {/* Watch-list & Triggers */}
          <Card variant="default" padding="lg" id="watch-list">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Eye className="h-5 w-5" />
                What to Watch Next
              </CardTitle>
              <CardDescription>Everyday news signs to follow next and what they mean for Indian businesses</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-text-muted">
                      <th className="px-4 py-3">Signal to Watch</th>
                      <th className="px-4 py-3">Why It Matters</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(report.watchlist ?? []).map((item, i) => (
                      <tr key={i} className="border-b border-border hover:bg-surface-2">
                        <td className="px-4 py-3 text-text">{item.trigger}</td>
                        <td className="px-4 py-3 text-text-muted">{item.action}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {/* Similar Past News */}
          <Card variant="default" padding="lg" id="historical-analogues">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Clock className="h-5 w-5" />
                Similar Past News &amp; What Happened
              </CardTitle>
              <CardDescription>How Indian markets reacted to similar news in the past</CardDescription>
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

          {/* Case Study & Story Summary */}
          <CaseStudyStoryCard story={marketStory} />

          {/* Appendix */}
          <Card variant="default" padding="lg" id="appendix">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                About This Report
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <p className="font-medium text-text mb-2">How It Was Analyzed</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    {(report.appendix?.models_used ?? []).map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-text mb-2">Report Version</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    {(report.appendix?.prompt_versions ?? []).map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
                <div>
                  <p className="font-medium text-text mb-2">Run Summary</p>
                  <ul className="list-disc list-inside space-y-1 text-text-muted text-sm">
                    <li>AI Checks Run: {report.appendix?.call_count ?? 0}</li>
                    <li>Time Taken: {report.appendix?.generation_time_seconds ?? 0}s</li>
                    <li>Detail Level: {report.appendix?.depth ?? 'standard'}</li>
                    <li>Created On: {report.appendix?.generated_at ? new Date(report.appendix.generated_at).toLocaleString() : 'N/A'}</li>
                  </ul>
                </div>
              </div>
              <div className="pt-4 border-t border-border p-4 bg-surface-2 rounded-lg text-sm text-text-muted">
                <strong>Note:</strong> This report is for learning and research only, not personal investment advice from a SEBI-registered advisor.
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Sticky TOC */}
        <div className="hidden lg:block no-print">
          <Card variant="default" padding="lg" className="sticky top-24 h-fit">
            <CardTitle className="text-sm">In This Report</CardTitle>
            <nav className="mt-4 space-y-1.5 text-sm" aria-label="Report sections">
              {[
                { label: 'Quick Summary', id: 'executive-summary' },
                { label: 'Overall Outlook', id: 'verdict-box' },
                { label: 'About This News', id: 'event-details' },
                { label: 'Business Impact Areas', id: 'transmission-channels' },
                { label: 'Market & Economy Numbers', id: 'macro-backdrop' },
                { label: 'Industries Hurt & Helped', id: 'sector-heatmap' },
                { label: 'Companies Affected', id: 'company-buckets' },
                ...((report.uncertain ?? []).length > 0 ? [{ label: 'Harder to Predict', id: 'uncertain-list' }] : []),
                { label: 'How Impact Plays Out', id: 'timeline' },
                { label: 'What to Watch Next', id: 'watch-list' },
                { label: 'Similar Past News', id: 'historical-analogues' },
                { label: 'Story & Case Study', id: 'case-study-story' },
                { label: 'About This Report', id: 'appendix' },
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

      {/* Company Detail Drawer (Journey J5) */}
      <Drawer
        isOpen={selectedCompany !== null}
        onClose={() => setSelectedCompany(null)}
        title={selectedCompany?.name || 'Company Impact Breakdown'}
        description={selectedCompany ? `${selectedCompany.symbol} · ${selectedCompany.sector}` : ''}
        size="lg"
      >
        {selectedCompany && (
          <div className="space-y-6">
            {/* Score & Bucket Hero */}
            <Card variant="outlined" padding="md" className="bg-surface-2/60">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs text-text-muted uppercase tracking-wider font-semibold">Impact Summary</p>
                  <div className="flex items-center gap-2 mt-1">
                    <BucketBadge bucket={selectedCompany.bucket} size="md" />
                    <Badge variant="subtle" size="sm" className={
                      selectedCompany.confidence === 'high' ? 'bg-bucket-positive-bg text-bucket-positive' :
                      selectedCompany.confidence === 'medium' ? 'bg-bucket-negative-bg text-bucket-negative' :
                      'bg-bucket-danger-bg text-bucket-danger'
                    }>
                      {selectedCompany.confidence.toUpperCase()} CONFIDENCE
                    </Badge>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-xs text-text-muted">Impact Score (-5 to +5)</p>
                  <span className={`text-2xl font-bold font-mono text-nums ${
                    selectedCompany.impact_score > 0 ? 'text-bucket-positive' :
                    selectedCompany.impact_score < 0 ? 'text-bucket-danger' :
                    'text-text'
                  }`}>
                    {selectedCompany.impact_score > 0 ? '+' : ''}{selectedCompany.impact_score.toFixed(1)}
                  </span>
                </div>
              </div>
            </Card>

            {/* Transmission Channels */}
            <div>
              <h4 className="text-xs uppercase font-semibold text-text-muted tracking-wider mb-2">How This News Reaches the Company</h4>
              <div className="flex flex-wrap gap-2">
                {selectedCompany.primary_channels.map((ch, idx) => (
                  <Chip key={idx} variant="outline" size="sm" className="bg-surface font-medium">
                    {ch}
                  </Chip>
                ))}
              </div>
            </div>

            {/* Detailed Reasoning */}
            <div>
              <h4 className="text-xs uppercase font-semibold text-text-muted tracking-wider mb-2">Why This Company Is Affected</h4>
              <div className="p-3.5 rounded-lg bg-surface border border-border text-sm text-text leading-relaxed">
                {selectedCompany.reasoning}
              </div>
            </div>

            {/* Protective Factors / Mitigants */}
            {selectedCompany.mitigants && selectedCompany.mitigants.length > 0 && (
              <div>
                <h4 className="text-xs uppercase font-semibold text-bucket-positive tracking-wider mb-2 flex items-center gap-1.5">
                  <Shield className="h-3.5 w-3.5" /> What Helps Protect This Company
                </h4>
                <div className="p-3.5 rounded-lg bg-bucket-positive-bg/30 border border-bucket-positive-border text-xs text-text-muted">
                  <ul className="list-disc list-inside space-y-1">
                    {selectedCompany.mitigants.map((m, mi) => (
                      <li key={mi}>{m}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* Open Factors / Data Gaps (if present) */}
            {selectedCompany.data_gaps && selectedCompany.data_gaps.length > 0 && (
              <div>
                <h4 className="text-xs uppercase font-semibold text-bucket-danger tracking-wider mb-2 flex items-center gap-1.5">
                  <AlertCircle className="h-3.5 w-3.5" /> What Could Still Change
                </h4>
                <div className="p-3.5 rounded-lg bg-bucket-danger-bg/40 border border-bucket-danger-border text-xs text-text-muted space-y-1">
                  <ul className="list-disc list-inside space-y-1">
                    {selectedCompany.data_gaps.map((gap, gi) => (
                      <li key={gi}>{gap}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* Quick Actions */}
            <div className="pt-4 border-t border-border space-y-3">
              <Button
                variant="primary"
                className="w-full justify-center gap-2 py-2.5"
                onClick={() => {
                  saveCompanyDraft({
                    symbol: selectedCompany.symbol,
                    eventText: report.event.raw_input || report.event.headline,
                    depth: report.appendix.depth || 'standard',
                    parsedEvent: report.event,
                    channels: report.channels,
                  });
                  navigate('/company/confirm');
                }}
              >
                <Building2 className="h-4 w-4" />
                Open Full Report for {selectedCompany.symbol}
              </Button>

              <Button
                variant="outline"
                className="w-full justify-center gap-2"
                onClick={() => {
                  navigate(`/knowledge/companies/${encodeURIComponent(selectedCompany.symbol)}`);
                }}
              >
                <ExternalLink className="h-4 w-4" />
                See Company Details
              </Button>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}