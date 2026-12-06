import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Badge, ChannelChip, Skeleton, Chip } from '@/components';
import { ArrowLeft, Building2, Shield, Zap, AlertCircle, Cpu, Loader2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { getCompanyDraft, saveCompanyDraft } from '@/utils/storage';
import type { UniverseCompany, ChannelImpact, ParsedEvent } from '@/types';

export function CompanyConfirm() {
  const navigate = useNavigate();
  const draft = getCompanyDraft();

  const symbol = draft?.symbol || '';
  const eventText = draft?.eventText || '';
  const depth = draft?.depth || 'standard';

  const [company, setCompany] = useState<UniverseCompany | null>(null);
  const [profile, setProfile] = useState<any>(null);
  const [ratios, setRatios] = useState<any>(null);
  const [parsedEvent, setParsedEvent] = useState<ParsedEvent | null>(draft?.parsedEvent || null);
  const [channels, setChannels] = useState<ChannelImpact[]>(draft?.channels || []);
  const [intersecting, setIntersecting] = useState<any[]>([]);
  const [untouched, setUntouched] = useState<any[]>([]);
  const [parseSource, setParseSource] = useState<string>(draft?.parseSource || 'deterministic_kb');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    if (!symbol || !eventText) {
      navigate('/company');
      return;
    }

    const init = async () => {
      setLoading(true);
      setError(null);
      try {
        const [compData, ratiosData, parseRes] = await Promise.all([
          apiClient.fetchCompany(symbol),
          apiClient.fetchCompanyRatios(symbol),
          apiClient.parseEvent({ event_text: eventText, category: 'macro', symbol }),
        ]);

        if (!active) return;
        setCompany(compData);
        setRatios(ratiosData);
        setProfile(parseRes.company_profile);
        setParsedEvent(parseRes.parsed_event);
        setChannels(parseRes.channels || []);
        setIntersecting(parseRes.intersecting_channels || []);
        setUntouched(parseRes.untouched_channels || []);
        setParseSource(parseRes.parse_source || 'deterministic_kb');

        saveCompanyDraft({
          symbol,
          eventText,
          depth,
          parsedEvent: parseRes.parsed_event,
          channels: parseRes.channels || [],
          parseSource: parseRes.parse_source,
        });
      } catch (err: any) {
        if (active) setError(err.message || 'Failed to load company confirmation data from FastAPI.');
      } finally {
        if (active) setLoading(false);
      }
    };
    init();
    return () => {
      active = false;
    };
  }, [symbol, eventText]);

  const handleRun = async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      const res = await apiClient.runCompanyAnalysis({
        symbol,
        event_text: eventText,
        category: 'macro',
        depth,
        synchronous: false,
        parsed_event_override: parsedEvent,
        channels_override: channels,
      });
      saveCompanyDraft({
        symbol,
        eventText,
        depth,
        parsedEvent,
        channels,
        parseSource,
        activeRunId: res.run_id,
      });
      navigate(`/company/run/${encodeURIComponent(res.run_id)}`);
    } catch (err: any) {
      setSubmitError(err?.message || 'Failed to launch live corporate analysis on backend.');
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <Skeleton variant="card" />
        <Skeleton variant="card" />
        <Skeleton variant="card" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-3xl mx-auto py-12 space-y-4">
        <div className="flex items-start gap-2.5 p-4 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm">
          <AlertCircle className="h-5 w-5 flex-shrink-0" />
          <span>{error}</span>
        </div>
        <Button variant="outline" onClick={() => navigate('/company')}>Back to Company Input</Button>
      </div>
    );
  }

  const fh = ratios?.financial_health || profile?.financial_health || {};
  const rb = ratios?.resilience_breakdown || {};

  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-12">
      <div className="flex items-center justify-between gap-4 mb-4 flex-wrap">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate('/company')} aria-label="Go back">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-display text-2xl font-bold text-text">Confirm Company Stress-Test</h1>
            <p className="text-text-muted">Live balance-sheet metrics and channel intersection before running Mode B</p>
          </div>
        </div>
        <Badge variant="subtle" className="bg-brand-light text-brand gap-1.5">
          <Cpu className="h-3.5 w-3.5" />
          {parseSource === 'llm' ? 'OpenRouter LLM Parse' : 'Deterministic Indian KB Parse'}
        </Badge>
      </div>

      {/* Company Snapshot */}
      <Card variant="default" padding="lg">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="h-5 w-5 text-brand" />
                {company?.name || profile?.company_name || symbol}
                <span className="font-mono text-sm text-text-muted">({symbol})</span>
              </CardTitle>
              <CardDescription>{company?.sector || profile?.sector}</CardDescription>
            </div>
            <Badge variant="subtle" className="bg-brand-light text-brand">
              Resilience: {Math.round(fh.resilience_score ?? rb.resilience_score ?? 65)}/100 ({rb.grade || 'B'})
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <div className="p-3 bg-surface-2 rounded-lg">
            <p className="text-xs text-text-muted">Net Debt / EBITDA</p>
            <p className="font-mono font-bold text-text mt-0.5">{Number(fh.net_debt_ebitda ?? 1.0).toFixed(2)}x</p>
          </div>
          <div className="p-3 bg-surface-2 rounded-lg">
            <p className="text-xs text-text-muted">Interest Coverage</p>
            <p className="font-mono font-bold text-text mt-0.5">{Number(fh.interest_coverage ?? 8.0).toFixed(1)}x</p>
          </div>
          <div className="p-3 bg-surface-2 rounded-lg">
            <p className="text-xs text-text-muted">Operating Margin</p>
            <p className="font-mono font-bold text-text mt-0.5">{Number(fh.operating_margin ?? 18.0).toFixed(1)}%</p>
          </div>
          <div className="p-3 bg-surface-2 rounded-lg">
            <p className="text-xs text-text-muted">Pricing Power</p>
            <p className="font-semibold capitalize text-text mt-0.5">{profile?.pricing_power || 'medium'}</p>
          </div>
        </CardContent>
      </Card>

      {/* Parsed Event */}
      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-brand" />
            Parsed Event Context
          </CardTitle>
          <CardDescription>{parsedEvent?.headline || eventText}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Chip variant="outline">Type: {(parsedEvent?.event_type || 'other').replace('_', ' ')}</Chip>
            <Chip variant="outline">Magnitude: {parsedEvent?.magnitude || 'medium'}</Chip>
            <Chip variant="outline">Direction: {parsedEvent?.direction_for_india || 'mixed'}</Chip>
          </div>
          <div className="flex flex-wrap gap-2">
            {channels.map((ch, idx) => (
              <ChannelChip
                key={idx}
                channel={ch.channel || ch.name || ''}
                strength={Math.max(1, Math.min(5, Math.round(ch.strength || 3))) as 1 | 2 | 3 | 4 | 5}
                direction={ch.direction}
              />
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Channel Intersection */}
      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-brand" />
            Company-Specific Channel Intersection
          </CardTitle>
          <CardDescription>Computed dynamically from {profile?.sector || 'sector'} sensitivity priors</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-text-muted mb-2">
              Directly Impacted Exposures ({intersecting.length})
            </p>
            {intersecting.length > 0 ? (
              <div className="space-y-2">
                {intersecting.map((exp: any, i: number) => (
                  <div key={i} className="p-3 rounded-lg bg-surface-2 border border-border flex items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-medium text-text">{exp.channel_name}</p>
                      <p className="text-xs text-text-muted mt-0.5">{exp.description}</p>
                    </div>
                    <Badge variant="subtle" size="sm">Sens: {exp.historical_sensitivity > 0 ? '+' : ''}{exp.historical_sensitivity}</Badge>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-text-muted">Event transmits primarily through indirect macro-demand and cost linkages for {symbol}.</p>
            )}
          </div>

          {untouched.length > 0 && (
            <div className="pt-2 border-t border-border">
              <p className="text-xs font-semibold uppercase tracking-wider text-text-muted mb-2">
                Other Tracked Exposures ({untouched.length})
              </p>
              <div className="flex flex-wrap gap-2">
                {untouched.map((exp: any, i: number) => (
                  <Chip key={i} variant="outline">{exp.channel_name}</Chip>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card variant="outlined" padding="md" className="bg-brand-light/30 border-brand/20">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <p className="font-medium text-text">Launch Live Mode B + Monte Carlo Stress Test</p>
              <p className="text-sm text-text-muted">Depth: {depth} · Streams real-time steps via WebSocket</p>
            </div>
            <Button size="lg" onClick={handleRun} disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Launching Deep-Dive...
                </>
              ) : (
                'Run Corporate Deep-Dive'
              )}
            </Button>
          </div>
          {submitError && (
            <div className="flex items-start gap-2 p-3 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-xs">
              <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
              <span>{submitError}</span>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
