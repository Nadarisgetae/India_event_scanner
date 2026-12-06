import { TrendingUp, Minus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { apiClient } from '@/api/client';

interface TickerItem {
  label: string;
  value: string;
}

export function MacroTicker() {
  const [items, setItems] = useState<TickerItem[]>([]);

  useEffect(() => {
    const style = document.createElement('style');
    style.textContent = `
      @keyframes ticker {
        0% { transform: translateX(0); }
        100% { transform: translateX(-50%); }
      }
      .animate-ticker {
        display: flex;
        animation: ticker 32s linear infinite;
        width: max-content;
      }
      .animate-ticker:hover {
        animation-play-state: paused;
      }
    `;
    document.head.appendChild(style);
    return () => {
      document.head.removeChild(style);
    };
  }, []);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const snap = await apiClient.fetchMacroSnapshot();
        if (!active || !snap) return;
        const fmtNum = (val: any, digits = 2, prefix = '', suffix = '') => {
          const n = Number(val);
          if (!Number.isFinite(n)) return '—';
          const str = digits === 0 ? n.toLocaleString('en-IN') : n.toFixed(digits);
          return `${prefix}${str}${suffix}`;
        };
        setItems([
          { label: 'Nifty 50', value: fmtNum(snap.nifty50, 0) },
          { label: 'Sensex', value: fmtNum(snap.sensex, 0) },
          { label: 'India VIX', value: fmtNum(snap.vix, 2) },
          { label: 'USD/INR', value: fmtNum(snap.usdinr, 2, '₹') },
          { label: 'Brent Crude', value: fmtNum(snap.brent_crude, 2, '$') },
          { label: 'Gold (COMEX)', value: Number.isFinite(Number(snap.gold)) ? `$${Number(snap.gold).toLocaleString()}` : '—' },
          { label: 'US 10Y', value: fmtNum(snap.us_10y, 2, '', '%') },
          { label: 'RBI Repo Rate', value: fmtNum(snap.repo_rate, 2, '', '%') },
        ]);
      } catch {
        // Keep empty on offline backend rather than showing stale mock data
      }
    };
    load();
    const timer = setInterval(load, 60000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  if (items.length === 0) {
    return null;
  }

  const renderGroup = (prefix: string) =>
    items.map((item, idx) => (
      <div key={`${prefix}-${item.label}-${idx}`} className="flex items-center gap-2 px-6 py-2 whitespace-nowrap shrink-0">
        <span className="font-medium text-text">{item.label}</span>
        <span className="text-mono text-nums font-medium text-text">{item.value}</span>
        {item.label.includes('Repo') ? (
          <Minus className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
        ) : (
          <TrendingUp className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
        )}
        <div className="w-px h-5 bg-border mx-3" aria-hidden="true" />
      </div>
    ));

  return (
    <div className="no-print bg-surface border-b border-border overflow-hidden" aria-label="Live macro indicators ticker">
      <div className="flex animate-ticker">
        {renderGroup('a')}
        {renderGroup('b')}
      </div>
    </div>
  );
}
