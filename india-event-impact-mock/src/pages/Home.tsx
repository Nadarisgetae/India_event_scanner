import { Card, EmptyStates, Badge } from '@/components';
import { Link } from 'react-router-dom';
import { Zap, TrendingUp, Building2, FileText, ArrowRight, Activity } from 'lucide-react';
import { useEffect, useState } from 'react';
import { apiClient } from '@/api/client';
import type { SavedReport, MacroSnapshot } from '@/types';

export function Home() {
  const [recentReports, setRecentReports] = useState<SavedReport[]>([]);
  const [loadingReports, setLoadingReports] = useState(true);
  const [macro, setMacro] = useState<MacroSnapshot | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .fetchReports(5)
      .then((list) => {
        if (!active) return;
        setRecentReports(
          (list || []).map((r: any) => ({
            id: r.id,
            type: r.type,
            title: r.title,
            symbol: r.symbol,
            created_at: r.created_at || '',
            date: r.created_at ? String(r.created_at).split(/[T ]/)[0] : 'Recent',
            depth: r.depth || 'standard',
          }))
        );
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoadingReports(false);
      });

    apiClient
      .fetchMacroSnapshot()
      .then((snap) => {
        if (active) setMacro(snap);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-8">
      {/* Hero */}
      <section className="text-center py-12 md:py-16">
        <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-brand-light text-brand text-sm font-medium mb-6">
          <Activity className="h-4 w-4" />
          <span>Live FastAPI Engine · Zero-Cost Deterministic Macro Scanner</span>
        </div>
        <h1 className="text-display text-4xl md:text-5xl font-bold text-text mb-4">
          Event → Market Impact → Company Action Plan
        </h1>
        <p className="text-lg text-text-muted max-w-2xl mx-auto mb-8">
          Enter any macroeconomic event, regulatory circular, or Hindi news snippet. Trace transmission across 25 Indian sectors and run Monte Carlo corporate stress tests.
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
          <Link
            to="/market"
            className="inline-flex items-center justify-center gap-2 px-6 py-3 text-base rounded-md font-medium bg-brand text-white hover:bg-brand-hover shadow-sm transition-all duration-150"
          >
            <TrendingUp className="h-5 w-5" />
            <span>Market Impact Analysis</span>
            <ArrowRight className="h-5 w-5" />
          </Link>
          <Link
            to="/company"
            className="inline-flex items-center justify-center gap-2 px-6 py-3 text-base rounded-md font-medium bg-surface-2 text-text hover:bg-surface border border-border transition-all duration-150"
          >
            <Building2 className="h-5 w-5" />
            <span>Company Impact + Plan</span>
            <ArrowRight className="h-5 w-5" />
          </Link>
        </div>
      </section>

      {/* How it works */}
      <section>
        <h2 className="text-display text-xl font-semibold mb-6">How it works</h2>
        <div className="grid gap-4 md:grid-cols-4">
          {[
            { icon: Zap, title: '1. Live Event Parse', desc: 'Parses custom English, Hindi, or URL text via FastAPI' },
            { icon: TrendingUp, title: '2. 12-Channel Mapping', desc: 'Maps shock vectors onto canonical Indian macro channels' },
            { icon: Building2, title: '3. Sector & Equity Scoring', desc: 'Calibrated across 25 sectors & balance sheet resilience' },
            { icon: FileText, title: '4. Strategy & Monte Carlo', desc: '10k-path EBITDA VaR & Defend/Capitalize playbook' },
          ].map((step, i) => (
            <Card key={i} variant="default" padding="lg" className="text-center">
              <div className="inline-flex items-center justify-center w-12 h-12 rounded-lg bg-brand-light text-brand mb-4">
                <step.icon className="h-6 w-6" />
              </div>
              <h3 className="font-medium text-text mb-1">{step.title}</h3>
              <p className="text-sm text-text-muted">{step.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Recent Reports from SQLite */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-display text-xl font-semibold">Recent Saved Reports</h2>
          <Link to="/reports" className="text-sm text-brand hover:underline">View all →</Link>
        </div>
        {loadingReports ? (
          <Card variant="outlined" padding="md">
            <p className="text-sm text-text-muted">Loading saved reports from backend...</p>
          </Card>
        ) : recentReports.length > 0 ? (
          <div className="space-y-3">
            {recentReports.map((report) => (
              <Link
                key={report.id}
                to={report.type === 'market' ? `/market/report/${report.id}` : `/company/report/${report.id}`}
                className="block"
              >
                <Card variant="outlined" padding="md" className="hover:bg-surface-2 transition-colors">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <Badge variant="outline" size="sm" className="capitalize">{report.type}</Badge>
                        {report.symbol && <Badge variant="subtle" size="sm">{report.symbol}</Badge>}
                        <span className="text-sm text-text-muted">{report.date}</span>
                      </div>
                      <h3 className="font-medium text-text truncate">{report.title}</h3>
                    </div>
                    <ArrowRight className="h-5 w-5 text-text-muted flex-shrink-0" />
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        ) : (
          EmptyStates.noReports()
        )}
      </section>

      {/* Live Macro Snapshot */}
      <section>
        <h2 className="text-display text-xl font-semibold mb-4">Live Macro Snapshot</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: 'Nifty 50', value: macro && Number.isFinite(Number(macro.nifty50)) ? Number(macro.nifty50).toLocaleString('en-IN') : '—' },
            { label: 'USD / INR', value: macro && Number.isFinite(Number(macro.usdinr)) ? `₹${Number(macro.usdinr).toFixed(2)}` : '—' },
            { label: 'Brent Crude', value: macro && Number.isFinite(Number(macro.brent_crude)) ? `$${Number(macro.brent_crude).toFixed(2)}` : '—' },
            { label: 'RBI Repo Rate', value: macro && Number.isFinite(Number(macro.repo_rate)) ? `${Number(macro.repo_rate).toFixed(2)}%` : '—' },
          ].map((item, i) => (
            <Card key={i} variant="default" padding="md" className="text-center">
              <p className="text-sm text-text-muted">{item.label}</p>
              <p className="text-2xl font-bold text-text mt-1">{item.value}</p>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
