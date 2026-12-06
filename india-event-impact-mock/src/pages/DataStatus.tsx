import { Card, Button, Badge, Skeleton } from '@/components';
import { ArrowLeft, RefreshCw, Database, HardDrive, Globe, FileText, AlertTriangle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { useState, useEffect } from 'react';

export function DataStatus() {
  const navigate = useNavigate();
  const [dataStatus, setDataStatus] = useState<any>(null);
  const [refreshing, setRefreshing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setError(null);
    try {
      const data = await apiClient.fetchDataStatus();
      setDataStatus(data);
    } catch (e: any) {
      setError(e.message || 'Failed to load data status from FastAPI backend.');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRefresh = async (sourceName: string) => {
    setRefreshing(sourceName);
    try {
      await apiClient.refreshDataSource(sourceName);
      await loadData();
    } catch (e: any) {
      setError(e.message || `Refresh failed for ${sourceName}`);
    } finally {
      setRefreshing(null);
    }
  };

  const dataCategories = [
    { key: 'prices', label: 'Prices', icon: Database, desc: 'NSE/BSE OHLCV via yfinance + Parquet cache' },
    { key: 'fundamentals', label: 'Fundamentals', icon: HardDrive, desc: 'Balance sheet, leverage & sector ratios' },
    { key: 'news', label: 'News Feeds', icon: Globe, desc: 'Indian financial RSS streams & sentiment' },
    { key: 'macro', label: 'Macro Indicators', icon: FileText, desc: 'Nifty, Sensex, VIX, USD/INR, Brent, Gold' },
    { key: 'knowledge_base', label: 'Knowledge Base', icon: Database, desc: 'Sector × 12-channel prior matrix' },
  ];

  if (!dataStatus && !error) {
    return (
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="flex items-center gap-4 mb-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back"><ArrowLeft className="h-5 w-5" /></Button>
          <div><h1 className="text-display text-2xl font-bold text-text">Data Status</h1><p className="text-text-muted">Live backend cache, SQLite database & feed health</p></div>
        </div>
        <Card variant="default" padding="lg"><Skeleton variant="card" /></Card>
      </div>
    );
  }

  const sources = dataStatus?.sources || {};

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)} aria-label="Go back"><ArrowLeft className="h-5 w-5" /></Button>
          <div>
            <h1 className="text-display text-2xl font-bold text-text">Data Status</h1>
            <p className="text-text-muted">Live backend storage, SQLite database & feed freshness</p>
          </div>
        </div>
        <Button variant="outline" onClick={loadData} disabled={!!refreshing}>
          <RefreshCw className={`h-4 w-4 mr-1 ${refreshing ? 'animate-spin' : ''}`} /> Refresh View
        </Button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-sm flex items-center gap-2">
          <AlertTriangle className="h-4 w-4" /> {error}
        </div>
      )}

      {dataStatus && (
        <Card variant="outlined" padding="md">
          <div className="grid gap-4 sm:grid-cols-3 text-sm">
            <div>
              <p className="text-text-muted text-xs">SQLite Database Size</p>
              <p className="font-mono font-semibold text-text">{dataStatus.sqlite_size_kb} KB</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">Cached Price Parquet Files</p>
              <p className="font-mono font-semibold text-text">{dataStatus.cached_price_tickers_count} tickers</p>
            </div>
            <div>
              <p className="text-text-muted text-xs">Default Free LLM Model</p>
              <p className="font-mono text-xs font-semibold text-brand truncate">{dataStatus.free_model_default || 'N/A'}</p>
            </div>
          </div>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {dataCategories.map((cat) => {
          const info = sources[cat.key] || {};
          const isStale = Boolean(info.stale_warning);
          const coverage = info.coverage_pct ?? 100;
          return (
            <Card key={cat.key} variant="default" padding="lg">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <cat.icon className="h-6 w-6 text-brand" />
                  <div>
                    <h3 className="font-medium text-text">{cat.label}</h3>
                    <p className="text-xs text-text-muted">{cat.desc}</p>
                  </div>
                </div>
                <Badge
                  variant="subtle"
                  className={isStale
                    ? 'bg-bucket-negative-bg text-bucket-negative'
                    : 'bg-bucket-positive-bg text-bucket-positive'}
                >
                  {isStale ? 'Pending Sync' : 'Live'}
                </Badge>
              </div>
              <div className="space-y-2 text-xs">
                <div>
                  <p className="text-text-muted">Source</p>
                  <p className="font-medium text-text">{info.source || 'FastAPI Service'}</p>
                </div>
                <div>
                  <p className="text-text-muted">Last Sync</p>
                  <p className="font-mono">{info.last_refresh ? new Date(info.last_refresh).toLocaleTimeString() : 'Not yet synced'}</p>
                </div>
                <div>
                  <p className="text-text-muted">Coverage</p>
                  <p className="font-mono">{coverage}% · {info.detail || ''}</p>
                </div>
              </div>
              <Button variant="outline" size="sm" className="mt-4 w-full" onClick={() => handleRefresh(cat.key)} disabled={refreshing === cat.key}>
                <RefreshCw className={`h-3.5 w-3.5 mr-1 ${refreshing === cat.key ? 'animate-spin' : ''}`} />
                Refresh {cat.label}
              </Button>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
