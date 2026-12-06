import { 
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell 
} from 'recharts';
import { Activity, AlertTriangle, ShieldCheck, TrendingDown, DollarSign } from 'lucide-react';
import { Card } from './Card';
import { Badge } from './Badge';
import type { MonteCarloSimulation } from '@/types';

interface MonteCarloChartProps {
  simulation?: MonteCarloSimulation;
  symbol?: string;
}

export function MonteCarloChart({ simulation, symbol }: MonteCarloChartProps) {
  if (!simulation || !simulation.distribution_bins || simulation.distribution_bins.length === 0) {
    return null;
  }

  const simCount = Number.isFinite(simulation.simulations_count) ? simulation.simulations_count : 10000;
  const bps = Number.isFinite(simulation.margin_contraction_bps) ? simulation.margin_contraction_bps : 0;
  const drawdownP5Cr = Number.isFinite(simulation.ebitda_drawdown_p5_cr) ? Math.round(simulation.ebitda_drawdown_p5_cr) : 0;
  const var95 = Number.isFinite(simulation.var_95_drawdown_pct) ? simulation.var_95_drawdown_pct : 0;
  const breachProb = Number.isFinite(simulation.prob_covenant_breach_pct) ? simulation.prob_covenant_breach_pct : 0;
  const runwayMo = Number.isFinite(simulation.cash_runway_months_p5) ? simulation.cash_runway_months_p5 : 0;
  const isExpansion = bps < 0;

  return (
    <Card className="p-6 mb-8 border border-border bg-surface">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-border gap-2">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-brand/10 text-brand">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-text">
              Parametric Monte Carlo Earnings & Margin Simulation{symbol ? ` — ${symbol}` : ''}
            </h3>
            <p className="text-xs text-text-muted">
              {simCount.toLocaleString()} stochastic shock iterations modeling commodity inflation, FX drift, and price pass-through
            </p>
          </div>
        </div>
        <Badge variant="subtle" className="self-start sm:self-center">
          {simCount.toLocaleString()} Paths Vectorized
        </Badge>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 my-5">
        <div className="p-3.5 rounded-lg bg-surface-2 border border-border">
          <span className="text-[11px] font-medium text-text-muted flex items-center gap-1">
            <TrendingDown className="h-3.5 w-3.5 text-bucket-negative" />
            Expected Margin Shift
          </span>
          <div className="text-lg font-bold mt-1 text-text text-mono">
            {simulation.expected_margin_pct}%
            <span className="text-xs font-normal text-text-muted ml-1.5">
              (from {simulation.base_margin_pct}%)
            </span>
          </div>
          <span className={`text-[11px] font-medium mt-0.5 block ${isExpansion ? 'text-bucket-positive' : 'text-bucket-danger'}`}>
            {isExpansion ? `+${Math.abs(bps)} bps expansion` : `${-bps} bps contraction`}
          </span>
        </div>

        <div className="p-3.5 rounded-lg bg-surface-2 border border-border">
          <span className="text-[11px] font-medium text-text-muted flex items-center gap-1">
            <AlertTriangle className="h-3.5 w-3.5 text-bucket-danger" />
            Value at Risk (95% VaR)
          </span>
          <div className="text-lg font-bold mt-1 text-bucket-danger text-mono">
            {var95 > 0 ? `-${var95}%` : `${var95}%`}
          </div>
          <span className="text-[11px] text-text-muted mt-0.5 block">
            P5 EBITDA drawdown: ₹{drawdownP5Cr.toLocaleString()} Cr
          </span>
        </div>

        <div className="p-3.5 rounded-lg bg-surface-2 border border-border">
          <span className="text-[11px] font-medium text-text-muted flex items-center gap-1">
            <ShieldCheck className="h-3.5 w-3.5 text-brand" />
            Covenant Breach Risk
          </span>
          <div className={`text-lg font-bold mt-1 text-mono ${
            breachProb > 10 ? 'text-bucket-danger' : 'text-bucket-positive'
          }`}>
            {breachProb}%
          </div>
          <span className="text-[11px] text-text-muted mt-0.5 block">
            P(Interest Coverage &lt; 1.5x)
          </span>
        </div>

        <div className="p-3.5 rounded-lg bg-surface-2 border border-border">
          <span className="text-[11px] font-medium text-text-muted flex items-center gap-1">
            <DollarSign className="h-3.5 w-3.5 text-bucket-positive" />
            Stressed Cash Buffer
          </span>
          <div className="text-lg font-bold mt-1 text-text text-mono">
            {runwayMo} mo
          </div>
          <span className="text-[11px] text-text-muted mt-0.5 block">
            Runway at 95th %ile stress
          </span>
        </div>
      </div>

      {/* Histogram of Margin Outcomes */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs text-text-muted mb-1">
          <span>Stressed Operating Margin Distribution (Probability Density)</span>
          <span>Baseline Margin: {simulation.base_margin_pct}%</span>
        </div>

        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={simulation.distribution_bins} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
              <XAxis 
                dataKey="bin_label" 
                tick={{ fontSize: 9, fill: 'var(--color-text-muted)' }} 
                interval={1}
                angle={-15}
                textAnchor="end"
              />
              <YAxis 
                tick={{ fontSize: 10, fill: 'var(--color-text-muted)' }} 
                unit="%" 
              />
              <Tooltip 
                content={({ active, payload }) => {
                  if (active && payload && payload.length) {
                    const data = payload[0].payload as MonteCarloSimulation['distribution_bins'][number];
                    return (
                      <div className="bg-surface border border-border p-2 rounded shadow text-xs">
                        <p className="font-semibold text-text">{data.bin_label}</p>
                        <p className="text-brand">Probability: {data.probability_pct}%</p>
                        <p className="text-text-muted">{data.count.toLocaleString()} paths</p>
                      </div>
                    );
                  }
                  return null;
                }}
              />
              <Bar dataKey="probability_pct" radius={[3, 3, 0, 0]}>
                {simulation.distribution_bins.map((entry, index) => {
                  const isLow = entry.bin_center < simulation.base_margin_pct * 0.7;
                  return (
                    <Cell 
                      key={`cell-${index}`} 
                      fill={isLow ? '#ef4444' : '#3b82f6'} 
                      opacity={0.85} 
                    />
                  );
                })}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Interpretation footer */}
      {simulation.summary_interpretation && (
        <div className="mt-4 p-3.5 rounded-lg bg-surface-2 border border-border text-xs text-text leading-relaxed">
          <span className="font-semibold text-brand mr-1.5">Simulation Interpretation:</span>
          {simulation.summary_interpretation}
        </div>
      )}
    </Card>
  );
}
