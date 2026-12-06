import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button, Badge } from '@/components';
import { ArrowLeft, Search, Zap, Building2, CheckCircle2, Loader2, AlertCircle } from 'lucide-react';
import { useState, useEffect, useMemo } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { getCompanyDraft, saveCompanyDraft } from '@/utils/storage';
import type { UniverseCompany } from '@/types';

export function CompanyInput() {
  const navigate = useNavigate();
  const location = useLocation();
  const draft = getCompanyDraft();

  const [universe, setUniverse] = useState<UniverseCompany[]>([]);
  const [search, setSearch] = useState('');
  const [liveResults, setLiveResults] = useState<UniverseCompany[]>([]);
  const [searchingLive, setSearchingLive] = useState(false);
  const [resolvingSymbol, setResolvingSymbol] = useState<string | null>(null);
  const [selectedSymbol, setSelectedSymbol] = useState<string>(draft?.symbol || '');
  const [selectedResolvedCompany, setSelectedResolvedCompany] = useState<UniverseCompany | null>(null);
  const [eventText, setEventText] = useState(draft?.eventText || '');
  const [depth, setDepth] = useState<'quick' | 'standard' | 'deep'>(draft?.depth || 'standard');
  const [loadingUniverse, setLoadingUniverse] = useState(true);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const navState = location.state as { symbol?: string; eventText?: string } | null;
    const initialSymbol = navState?.symbol || draft?.symbol || '';
    if (navState?.symbol) setSelectedSymbol(navState.symbol);
    if (navState?.eventText) setEventText(navState.eventText);

    const load = async () => {
      try {
        const data = await apiClient.fetchUniverse();
        if (!active) return;
        setUniverse(data);
        if (initialSymbol && !data.some((c: UniverseCompany) => c.symbol === initialSymbol)) {
          try {
            const resolved = await apiClient.resolveCompany(initialSymbol);
            if (active && resolved) setSelectedResolvedCompany(resolved);
          } catch {
            // Non-blocking fallback
          }
        }
      } catch (err: any) {
        if (active) setError(err.message || 'Unable to load company universe from FastAPI backend.');
      } finally {
        if (active) setLoadingUniverse(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [location.state]);

  useEffect(() => {
    const q = search.trim();
    if (q.length < 2) {
      setLiveResults([]);
      setSearchingLive(false);
      return;
    }

    let active = true;
    setSearchingLive(true);
    const timer = setTimeout(async () => {
      try {
        const hits = await apiClient.searchIndianCompanies(q, 16);
        if (active) setLiveResults(hits || []);
      } catch {
        if (active) setLiveResults([]);
      } finally {
        if (active) setSearchingLive(false);
      }
    }, 350);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [search]);

  const selectedCompany = useMemo(() => {
    return (
      universe.find((c) => c.symbol === selectedSymbol) ||
      (selectedResolvedCompany?.symbol === selectedSymbol ? selectedResolvedCompany : null) ||
      liveResults.find((c) => c.symbol === selectedSymbol) ||
      null
    );
  }, [universe, selectedResolvedCompany, liveResults, selectedSymbol]);

  const filteredCompanies = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return universe.slice(0, 16);

    const localMatches = universe.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.symbol.toLowerCase().includes(q) ||
        c.sector.toLowerCase().includes(q)
    );

    const mergedMap = new Map<string, UniverseCompany>();
    for (const c of liveResults) {
      mergedMap.set(c.symbol.toUpperCase(), c);
    }
    for (const c of localMatches) {
      const key = c.symbol.toUpperCase();
      if (!mergedMap.has(key)) mergedMap.set(key, c);
    }
    return Array.from(mergedMap.values());
  }, [universe, liveResults, search]);

  const handleSelectCompany = async (company: UniverseCompany) => {
    setSelectedSymbol(company.symbol);
    setSelectedResolvedCompany(company);
    setError(null);
    if (company.sector === 'NSE Listed Equity') {
      setResolvingSymbol(company.symbol);
      try {
        const enriched = await apiClient.resolveCompany(company.symbol);
        if (enriched) {
          setSelectedResolvedCompany(enriched);
          setSelectedSymbol(enriched.symbol);
        }
      } catch {
        // Keep basic NSE identity even if Yahoo enrichment is temporarily unavailable
      } finally {
        setResolvingSymbol(null);
      }
    }
  };

  const handleDirectResolve = async () => {
    const raw = search.trim().toUpperCase();
    if (!raw) return;
    setResolvingSymbol(raw);
    setError(null);
    try {
      const resolved = await apiClient.resolveCompany(raw);
      if (resolved) {
        setSelectedResolvedCompany(resolved);
        setSelectedSymbol(resolved.symbol);
        setLiveResults((prev) =>
          prev.some((c) => c.symbol === resolved.symbol) ? prev : [resolved, ...prev]
        );
      }
    } catch (err: any) {
      setError(err?.message || `Could not find "${raw}" on NSE or BSE.`);
    } finally {
      setResolvingSymbol(null);
    }
  };

  const handleAnalyse = async () => {
    if (!selectedSymbol || !eventText.trim()) return;
    setParsing(true);
    setError(null);
    try {
      const parsed = await apiClient.parseEvent({
        event_text: eventText.trim(),
        category: 'macro',
        symbol: selectedSymbol,
      });
      saveCompanyDraft({
        symbol: selectedSymbol,
        eventText: eventText.trim(),
        depth,
        parsedEvent: parsed.parsed_event,
        channels: parsed.channels,
        parseSource: parsed.parse_source,
      });
      navigate('/company/confirm');
    } catch (err: any) {
      setError(err.message || 'Failed to parse event for company stress-test.');
    } finally {
      setParsing(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center gap-4 mb-4">
        <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div>
          <h1 className="text-display text-2xl font-bold text-text">Company Impact + Strategic Plan</h1>
          <p className="text-text-muted">Pick any tracked company, apply any event, and run Monte Carlo + Defend/Capitalize synthesis</p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm">
          <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Company Selection */}
      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-5 w-5" />
            1. Select Target Company
          </CardTitle>
          <CardDescription>
            {loadingUniverse
              ? 'Syncing live Indian equities from NSE & Yahoo Finance...'
              : `Search any NSE / BSE listed company by name or ticker (${universe.length} live equities loaded)`}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-text-muted" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search any NSE/BSE company by name or ticker (e.g., Trent, HAL, Zomato, BEL, BAJFINANCE)..."
              className="w-full px-4 py-3 pl-10 pr-10 rounded-md border border-border bg-surface text-text placeholder-text-muted focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent text-sm"
            />
            {searchingLive && (
              <Loader2 className="absolute right-3 top-1/2 -translate-y-1/2 h-4 w-4 animate-spin text-brand" />
            )}
          </div>

          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 max-h-64 overflow-y-auto pr-1">
            {filteredCompanies.map((c) => {
              const isSelected = selectedSymbol === c.symbol;
              return (
                <button
                  key={c.symbol}
                  type="button"
                  onClick={() => handleSelectCompany(c)}
                  className={`p-3 rounded-lg border text-left transition-all ${
                    isSelected
                      ? 'border-brand bg-brand-light/40 text-brand shadow-sm ring-1 ring-brand'
                      : 'border-border text-text hover:border-brand/40 hover:bg-surface-2'
                  }`}
                >
                  <div className="font-semibold text-sm truncate">{c.name}</div>
                  <div className="flex items-center justify-between gap-1 text-xs text-text-muted mt-1.5">
                    <span className="font-mono font-medium truncate">
                      {c.symbol}
                      {c.exchange ? <span className="ml-1 text-[10px] opacity-75">· {c.exchange}</span> : null}
                    </span>
                    <Badge variant="subtle" size="sm" className="text-[10px] truncate max-w-[110px]">{c.sector}</Badge>
                  </div>
                </button>
              );
            })}
          </div>

          {search.trim().length >= 2 && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-muted pt-1">
              <span>
                {searchingLive
                  ? 'Searching live NSE & BSE listings...'
                  : filteredCompanies.length === 0
                    ? `No quick match for "${search.trim()}" yet.`
                    : `Showing ${filteredCompanies.length} matching Indian ${filteredCompanies.length === 1 ? 'equity' : 'equities'}.`}
              </span>
              <button
                type="button"
                onClick={handleDirectResolve}
                disabled={Boolean(resolvingSymbol)}
                className="text-brand hover:underline font-medium inline-flex items-center gap-1 disabled:opacity-50"
              >
                {resolvingSymbol ? (
                  <>
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Resolving {resolvingSymbol}...
                  </>
                ) : (
                  <>Look up &ldquo;{search.trim().toUpperCase()}&rdquo; live on NSE/BSE</>
                )}
              </button>
            </div>
          )}

          {selectedCompany && (
            <div className="p-4 bg-surface-2 rounded-lg border border-border/80 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-brand" />
                  <span className="font-semibold text-text">{selectedCompany.name}</span>
                  <span className="font-mono text-xs text-text-muted">({selectedCompany.symbol})</span>
                </div>
                <p className="text-xs text-text-muted mt-1">
                  Sector: <strong>{selectedCompany.sector}</strong> · Cap: <span className="capitalize">{selectedCompany.market_cap_bucket}</span>
                </p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Event Input */}
      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5" />
            2. Describe Event or News
          </CardTitle>
          <CardDescription>What macro shock, tariff, commodity spike, or regulatory notice affects this business?</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div>
            <textarea
              value={eventText}
              onChange={(e) => setEventText(e.target.value)}
              rows={4}
              placeholder="e.g., Crude oil spikes to $110/bbl following Middle East conflict, or USFDA issues Form 483 observations. Hindi (हिंदी) text is also supported..."
              className="w-full px-4 py-3 rounded-md border border-border bg-surface text-text placeholder-text-muted focus:outline-none focus:ring-2 focus:ring-brand text-sm resize-y"
            />
            {/[\u0900-\u097F]/.test(eventText) && (
              <div className="flex items-center gap-1.5 text-xs text-brand font-medium mt-1.5 animate-fadeIn">
                <span className="px-1.5 py-0.5 rounded bg-brand/10 font-bold">हिंदी</span>
                <span>Devanagari detected — will auto-translate to English before corporate stress modeling.</span>
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-border">
            <label className="block text-sm font-medium text-text mb-2">Analysis Depth</label>
            <div className="flex flex-wrap gap-2 mb-5">
              {(['quick', 'standard', 'deep'] as const).map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDepth(d)}
                  className={`px-4 py-2 rounded-lg border text-sm font-medium capitalize transition-all ${
                    depth === d ? 'border-brand bg-brand-light text-brand' : 'border-border text-text-muted hover:border-brand/50'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>

            <Button size="lg" fullWidth onClick={handleAnalyse} disabled={!selectedSymbol || !eventText.trim() || parsing}>
              {parsing ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span>Parsing Company Exposure Intersection...</span>
                </>
              ) : (
                <span>Continue to Company Confirmation</span>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
