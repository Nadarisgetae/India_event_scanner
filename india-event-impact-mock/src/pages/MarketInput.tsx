import { Card, CardHeader, CardTitle, CardDescription, CardContent, Button } from '@/components';
import { Loader2, ArrowLeft, Zap, Globe, AlertCircle } from 'lucide-react';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { getMarketDraft, saveMarketDraft } from '@/utils/storage';

export function MarketInput() {
  const navigate = useNavigate();
  const existingDraft = getMarketDraft();

  const [eventText, setEventText] = useState(existingDraft?.eventText || '');
  const [depth, setDepth] = useState<'quick' | 'standard' | 'deep'>(existingDraft?.depth || 'standard');
  const [url, setUrl] = useState('');
  const [fetchingUrl, setFetchingUrl] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFetchUrl = async () => {
    if (!url.trim()) return;
    setFetchingUrl(true);
    setError(null);
    try {
      const res = await apiClient.fetchUrlText(url.trim());
      setEventText(res.extracted_text);
    } catch (err: any) {
      setError(err.message || 'Could not extract article text from URL.');
    } finally {
      setFetchingUrl(false);
    }
  };

  const handleAnalyse = async () => {
    let text = eventText.trim();
    if (!text && url.trim()) {
      setFetchingUrl(true);
      setError(null);
      try {
        const res = await apiClient.fetchUrlText(url.trim());
        text = res.extracted_text;
        setEventText(text);
      } catch (err: any) {
        setError(err.message || 'Could not fetch article text from URL.');
        setFetchingUrl(false);
        return;
      } finally {
        setFetchingUrl(false);
      }
    }

    if (!text) return;

    setParsing(true);
    setError(null);
    try {
      const parsed = await apiClient.parseEvent({ event_text: text, category: 'macro' });
      saveMarketDraft({
        eventText: text,
        depth,
        parsedEvent: parsed.parsed_event,
        channels: parsed.channels,
        parseSource: parsed.parse_source,
      });
      navigate('/market/confirm');
    } catch (err: any) {
      setError(err.message || 'Failed to reach FastAPI backend to parse event. Ensure backend is running on port 8000.');
    } finally {
      setParsing(false);
    }
  };

  const depthInfo = {
    quick: { scope: 'Top 15 leaders', time: '< 5s', mode: 'Fast triage' },
    standard: { scope: 'Top 50 (Nifty)', time: '5–15s', mode: 'Standard scan' },
    deep: { scope: 'All Universe', time: '15–40s', mode: 'Deep scan' },
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="flex items-center gap-4 mb-4">
        <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back">
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div>
          <h1 className="text-display text-2xl font-bold text-text">Market Impact Analysis</h1>
          <p className="text-text-muted">Analyze any macroeconomic, policy, or sector shock across Indian equities</p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm">
          <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <Card variant="default" padding="lg">
        <CardHeader>
          <CardTitle>Describe the Event</CardTitle>
          <CardDescription>Paste a custom headline, policy update, Hindi news text, or news article URL</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div>
            <label htmlFor="event-text" className="block text-sm font-medium text-text mb-2">
              Event Text
            </label>
            <textarea
              id="event-text"
              value={eventText}
              onChange={(e) => setEventText(e.target.value)}
              rows={6}
              className="w-full px-4 py-3 rounded-md border border-border bg-surface text-text placeholder-text-muted focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent transition-colors resize-y"
              placeholder="e.g., SEBI increases equity derivatives lot sizes and hikes STT on options. Or enter in Hindi (e.g. कच्चे तेल की कीमतों में 20% की बढ़ोतरी)..."
              aria-describedby="event-hint"
            />
            {/[\u0900-\u097F]/.test(eventText) && (
              <div className="flex items-center gap-1.5 text-xs text-brand font-medium mt-1.5 animate-fadeIn">
                <span className="px-1.5 py-0.5 rounded bg-brand/10 font-bold">हिंदी</span>
                <span>Devanagari detected — will auto-translate to English and preserve all tickers and figures.</span>
              </div>
            )}
            <p id="event-hint" className="text-sm text-text-muted mt-1">
              {eventText.length} characters · Live backend parsing supports arbitrary events
            </p>
          </div>

          <div>
            <label htmlFor="event-url" className="block text-sm font-medium text-text mb-2">
              Or extract text from a News URL
            </label>
            <div className="flex gap-2">
              <input
                id="event-url"
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="flex-1 px-4 py-2.5 rounded-md border border-border bg-surface text-text placeholder-text-muted focus:outline-none focus:ring-2 focus:ring-brand focus:border-transparent"
                placeholder="https://economictimes.indiatimes.com/..."
              />
              <Button variant="outline" onClick={handleFetchUrl} disabled={!url.trim() || fetchingUrl}>
                {fetchingUrl ? <Loader2 className="h-4 w-4 animate-spin" /> : <Globe className="h-4 w-4" />}
                <span>{fetchingUrl ? 'Fetching...' : 'Fetch Article'}</span>
              </Button>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-text mb-2">Depth Mode</label>
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Analysis depth">
              {(['quick', 'standard', 'deep'] as const).map((d) => (
                <label
                  key={d}
                  className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg border cursor-pointer transition-all ${
                    depth === d
                      ? 'border-brand bg-brand-light text-brand'
                      : 'border-border text-text-muted hover:border-brand/50'
                  }`}
                >
                  <input
                    type="radio"
                    name="depth"
                    value={d}
                    checked={depth === d}
                    onChange={() => setDepth(d)}
                    className="sr-only"
                    aria-label={d}
                  />
                  <span className="font-medium capitalize">{d}</span>
                  <span className="text-xs text-text-muted px-2 py-0.5 rounded bg-surface">
                    {depthInfo[d].mode} · {depthInfo[d].scope}
                  </span>
                </label>
              ))}
            </div>
          </div>

          <div className="pt-4 border-t border-border">
            <Button size="lg" fullWidth onClick={handleAnalyse} disabled={(!eventText.trim() && !url.trim()) || parsing || fetchingUrl}>
              {parsing ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
                  <span>Parsing Event & Channels...</span>
                </>
              ) : (
                <span>Analyse Event</span>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Guidance Panel */}
      <Card variant="outlined" padding="md">
        <CardTitle className="flex items-center gap-2 text-base">
          <Zap className="h-4 w-4 text-brand" />
          Input Guidance for High-Precision Parsing
        </CardTitle>
        <p className="text-sm text-text-muted mt-2">
          Specify quantitative magnitude (%, bps, price level), named regulators or geographies (RBI, SEBI, USFDA), expected horizon, or paste a live financial news URL / Hindi snippet.
        </p>
      </Card>
    </div>
  );
}
