import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Chip, ChannelChip, Badge } from '@/components';
import { ArrowLeft, Loader2, Edit, X, AlertCircle, Cpu, RefreshCw } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useState, useEffect } from 'react';
import { apiClient } from '@/api/client';
import { getMarketDraft, saveMarketDraft } from '@/utils/storage';
import type { ChannelImpact, ParsedEvent } from '@/types';

export function MarketConfirm() {
  const navigate = useNavigate();
  const draft = getMarketDraft();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [parseSource, setParseSource] = useState<string>(draft?.parseSource || 'deterministic_kb');
  const [channels, setChannels] = useState<ChannelImpact[]>(draft?.channels || []);
  const [baseEvent, setBaseEvent] = useState<ParsedEvent | null>(draft?.parsedEvent || null);
  const [submitting, setSubmitting] = useState(false);
  const [reParsing, setReParsing] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Editable Form states
  const [headline, setHeadline] = useState(draft?.parsedEvent?.headline || '');
  const [eventType, setEventType] = useState(draft?.parsedEvent?.event_type || 'other');
  const [magnitude, setMagnitude] = useState(draft?.parsedEvent?.magnitude || 'medium');
  const [duration, setDuration] = useState(draft?.parsedEvent?.duration || 'medium');
  const [certainty, setCertainty] = useState(draft?.parsedEvent?.certainty || 'high');
  const [direction, setDirection] = useState(draft?.parsedEvent?.direction_for_india || 'mixed');

  const depth = draft?.depth || 'standard';
  const eventText = draft?.eventText || '';

  useEffect(() => {
    let active = true;
    if (!eventText) {
      navigate('/market');
      return;
    }

    // If parsed data already came from MarketInput, populate immediately
    if (draft?.parsedEvent && draft?.channels) {
      setLoading(false);
      return;
    }

    // Otherwise call live parse endpoint directly (e.g. after browser refresh)
    apiClient
      .parseEvent({ event_text: eventText, category: 'macro' })
      .then((res) => {
        if (!active) return;
        const pe = res.parsed_event;
        setBaseEvent(pe);
        setChannels(res.channels || []);
        setParseSource(res.parse_source || 'deterministic_kb');
        setHeadline(pe.headline || '');
        setEventType(pe.event_type || 'other');
        setMagnitude(pe.magnitude || 'medium');
        setDuration(pe.duration || 'medium');
        setCertainty(pe.certainty || 'high');
        setDirection(pe.direction_for_india || 'mixed');
        saveMarketDraft({
          eventText,
          depth,
          parsedEvent: pe,
          channels: res.channels || [],
          parseSource: res.parse_source,
        });
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to parse event with backend.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [eventText]);

  const depthInfo = {
    quick: { companies: 'Top 15 universe companies', est: '< 5s' },
    standard: { companies: 'Top 50 (Nifty coverage)', est: '5–15s' },
    deep: { companies: 'Complete tracked universe', est: '15–40s' },
  };
  const info = depthInfo[depth] || depthInfo.standard;

  const handleRun = async () => {
    setSubmitting(true);
    setSubmitError(null);
    const updatedEvent: ParsedEvent = {
      ...(baseEvent || ({} as ParsedEvent)),
      raw_input: eventText,
      title: headline,
      headline,
      event_type: eventType as any,
      magnitude: magnitude as any,
      duration: duration as any,
      certainty: certainty as any,
      direction_for_india: direction as any,
      geographies: baseEvent?.geographies || ['India'],
      key_facts: baseEvent?.key_facts || [],
      unknowns: baseEvent?.unknowns || [],
    };
    try {
      const res = await apiClient.runMarketAnalysis({
        event_text: eventText,
        category: 'macro',
        time_horizon: 'short',
        depth,
        synchronous: false,
        parsed_event_override: updatedEvent,
        channels_override: channels,
      });
      saveMarketDraft({
        eventText,
        depth,
        parsedEvent: updatedEvent,
        channels,
        parseSource,
        activeRunId: res.run_id,
      });
      navigate(`/market/run/${encodeURIComponent(res.run_id)}`);
    } catch (err: any) {
      setSubmitError(err?.message || 'Failed to launch live analysis on backend.');
      setSubmitting(false);
    }
  };

  const handleReParse = async () => {
    if (!eventText) return;
    setReParsing(true);
    setError(null);
    try {
      const res = await apiClient.parseEvent({ event_text: eventText, category: 'macro' });
      const pe = res.parsed_event;
      setBaseEvent(pe);
      setChannels(res.channels || []);
      setParseSource(res.parse_source || 'deterministic_kb');
      setHeadline(pe.headline || '');
      setEventType(pe.event_type || 'other');
      setMagnitude(pe.magnitude || 'medium');
      setDuration(pe.duration || 'medium');
      setCertainty(pe.certainty || 'high');
      setDirection(pe.direction_for_india || 'mixed');
      saveMarketDraft({
        eventText,
        depth,
        parsedEvent: pe,
        channels: res.channels || [],
        parseSource: res.parse_source,
      });
    } catch (err: any) {
      setError(err?.message || 'Failed to refresh event analysis.');
    } finally {
      setReParsing(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto py-12 text-center text-text-muted">
        <Loader2 className="h-8 w-8 animate-spin mx-auto mb-2 text-brand" />
        <p>Parsing custom event via backend transmission engine...</p>
      </div>
    );
  }

  if (error || !baseEvent) {
    return (
      <div className="max-w-3xl mx-auto py-12 space-y-4">
        <div className="flex items-start gap-2.5 p-4 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm">
          <AlertCircle className="h-5 w-5 flex-shrink-0" />
          <span>{error || 'No parsed event found.'}</span>
        </div>
        <Button variant="outline" onClick={() => navigate('/market')}>Back to Event Input</Button>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-4 mb-4 flex-wrap">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-display text-2xl font-bold text-text">Confirm Parsed Event</h1>
            <p className="text-text-muted">Review and refine extracted parameters before launching live pipeline</p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Badge variant="subtle" className="bg-brand-light text-brand gap-1.5">
            <Cpu className="h-3.5 w-3.5" />
            {parseSource === 'llm' ? 'OpenRouter LLM Parse' : 'Deterministic Indian Macro KB Parse'}
          </Badge>
          <Button variant="outline" size="sm" onClick={handleReParse} disabled={reParsing}>
            <RefreshCw className={`h-3.5 w-3.5 ${reParsing ? 'animate-spin' : ''}`} />
            <span>{reParsing ? 'Re-analyzing...' : 'Re-analyze with AI'}</span>
          </Button>
        </div>
      </div>

      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle>Understood Event</CardTitle>
          <CardDescription>Original prompt: "{eventText}"</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Headline</label>
              <input
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Event Type</label>
              <select
                value={eventType}
                onChange={(e) => setEventType(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              >
                <option value="commodity_shock">Commodity Shock</option>
                <option value="policy_change">Policy Change</option>
                <option value="geopolitical">Geopolitical</option>
                <option value="monetary_policy">Monetary Policy</option>
                <option value="trade_action">Trade Action</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Geographies</label>
              <div className="flex flex-wrap gap-2">
                {(baseEvent.geographies || ['India']).map((g) => (
                  <Chip key={g} variant="outline">{g}</Chip>
                ))}
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Magnitude</label>
              <select
                value={magnitude}
                onChange={(e) => setMagnitude(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="extreme">Extreme</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Duration</label>
              <select
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              >
                <option value="short">{'Short-term (<3 months)'}</option>
                <option value="medium">{'Medium-term (3-12 months)'}</option>
                <option value="long">{'Long-term (>12 months)'}</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Certainty</label>
              <select
                value={certainty}
                onChange={(e) => setCertainty(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-text-muted mb-1">Direction for India</label>
              <select
                value={direction}
                onChange={(e) => setDirection(e.target.value)}
                className="w-full px-3 py-2 rounded-md border border-border bg-surface text-text focus:outline-none focus:ring-2 focus:ring-brand"
              >
                <option value="positive">Positive</option>
                <option value="neutral">Neutral</option>
                <option value="negative">Negative</option>
                <option value="mixed">Mixed</option>
              </select>
            </div>
          </div>

          <div className="pt-4 border-t border-border">
            <label className="block text-sm font-medium text-text-muted mb-2">Extracted Key Facts</label>
            <div className="flex flex-wrap gap-2">
              {(baseEvent.key_facts || []).map((fact, i) => (
                <Chip key={i} variant="outline">{fact}</Chip>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-text-muted mb-2">Open Unknowns</label>
            <div className="flex flex-wrap gap-2">
              {(baseEvent.unknowns || []).map((u, i) => (
                <Chip key={i} variant="outline" className="bg-bucket-neutral-bg border-bucket-neutral-border text-bucket-neutral">
                  {u}
                </Chip>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle>Active Transmission Channels</CardTitle>
          <CardDescription>Detected transmission vectors & intensity (1–5)</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-3">
            {channels.map((ch, i) => (
              <ChannelChip
                key={i}
                channel={ch.channel || ch.name || ch.channel_id || ''}
                strength={(ch.strength || 3) as 1 | 2 | 3 | 4 | 5}
                direction={ch.direction === 'mixed' ? 'neutral' : ch.direction}
              />
            ))}
          </div>
          <div className="space-y-1.5 pt-2 text-xs text-text-muted">
            {channels.map((ch, i) => (
              <p key={i}>
                <strong className="text-text">{ch.channel || ch.name}:</strong> {ch.reason || ch.narrative}
              </p>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card variant="outlined" padding="md" className="bg-brand-light/30 border-brand/20">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <p className="font-medium text-text">Ready for Live Run (Depth: {depth.charAt(0).toUpperCase() + depth.slice(1)})</p>
              <p className="text-sm text-text-muted">
                {info.companies} · Estimated execution: {info.est} · Real-time WebSocket stream
              </p>
            </div>
            <Button size="lg" onClick={handleRun} disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Launching Live Run...
                </>
              ) : (
                'Looks Right — Run Live Analysis'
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

      <div className="flex gap-3">
        <Button variant="outline" onClick={() => navigate('/market')}>
          <Edit className="h-4 w-4" /> Edit Event Text
        </Button>
        <Button variant="ghost" onClick={() => navigate('/')}>
          <X className="h-4 w-4" /> Cancel
        </Button>
      </div>
    </div>
  );
}
