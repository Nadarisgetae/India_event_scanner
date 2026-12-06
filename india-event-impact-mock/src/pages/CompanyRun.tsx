import { Card, CardHeader, CardTitle, CardDescription, CardContent, Badge, Button } from '@/components';
import { ArrowLeft, CheckCircle2, Loader2, Circle, AlertCircle, Terminal, Square, RotateCcw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { apiClient } from '@/api/client';
import { getCompanyDraft, saveCompanyDraft } from '@/utils/storage';
import { useRunMonitor } from '@/hooks/useRunMonitor';

const PIPELINE_STEPS_B = [
  { id: 'B1', label: 'B1: Company Exposure Profile Ingestion' },
  { id: 'B2', label: 'B2: Live Fundamentals Ingestion' },
  { id: 'B3', label: 'B3: Price Action & Technicals Scan' },
  { id: 'B4', label: 'B4: Operational Transmission Mapping' },
  { id: 'B5', label: 'B5: Resilience & Solvency Stress-Testing' },
  { id: 'B6', label: 'B6: Defend Strategic Levers Formulation' },
  { id: 'B7', label: 'B7: Capitalize Strategic Levers Formulation' },
  { id: 'B8', label: 'B8: Executive Strategy Report Assembly' },
];

export function CompanyRun() {
  const navigate = useNavigate();
  const { runId: paramRunId } = useParams<{ runId?: string }>();
  const draft = getCompanyDraft();
  const resolvedRunId = paramRunId || draft?.activeRunId || '';

  const [rerunning, setRerunning] = useState(false);
  const [rerunError, setRerunError] = useState<string | null>(null);

  const symbol = draft?.symbol || 'COMPANY';
  const eventText = draft?.eventText || 'Corporate Deep-Dive Analysis';
  const depth = draft?.depth || 'standard';

  useEffect(() => {
    if (!resolvedRunId) {
      navigate(draft?.symbol && draft?.eventText ? '/company/confirm' : '/company', { replace: true });
    }
  }, [resolvedRunId, draft?.symbol, draft?.eventText, navigate]);

  const {
    stepStatus,
    logs,
    elapsedSec,
    completed,
    cancelled,
    stopping,
    errorMsg,
    reportId,
    wsConnected,
    stopTask,
  } = useRunMonitor({
    runId: resolvedRunId,
    initialLogMessage: resolvedRunId
      ? `[FastAPI] Connected to live Mode B run ${resolvedRunId} for ${symbol}`
      : '[FastAPI] Resolving live Mode B run session...',
    onCompleted: (finalId) => navigate(`/company/report/${encodeURIComponent(finalId)}`),
  });

  const handleRerun = async () => {
    if (!draft?.symbol || !draft?.eventText) {
      navigate('/company');
      return;
    }
    setRerunning(true);
    setRerunError(null);
    try {
      const res = await apiClient.runCompanyAnalysis({
        symbol: draft.symbol,
        event_text: draft.eventText,
        category: 'macro',
        depth: draft.depth || 'standard',
        synchronous: false,
        parsed_event_override: draft.parsedEvent,
        channels_override: draft.channels,
      });
      saveCompanyDraft({ ...draft, activeRunId: res.run_id });
      navigate(`/company/run/${encodeURIComponent(res.run_id)}`, { replace: true });
    } catch (err: any) {
      setRerunError(err?.message || 'Failed to restart corporate analysis. Return to Confirm to retry.');
    } finally {
      setRerunning(false);
    }
  };

  const doneCount = PIPELINE_STEPS_B.filter((s) => stepStatus[s.id] === 'done').length;
  const pct = completed ? 100 : Math.min(95, Math.round((doneCount / PIPELINE_STEPS_B.length) * 100));
  const mins = Math.floor(elapsedSec / 60);
  const secs = elapsedSec % 60;
  const elapsedLabel = `${mins}:${secs < 10 ? '0' : ''}${secs}`;
  const isRunning = !completed && !cancelled && !errorMsg;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={() => navigate('/company/confirm')} aria-label="Back to confirm">
            <ArrowLeft className="h-5 w-5" />
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-text">Running Corporate Deep-Dive · {symbol}</h1>
            <p className="text-sm text-text-muted mt-0.5 line-clamp-1">
              Mode B · Depth: {depth.charAt(0).toUpperCase() + depth.slice(1)} · Event: {eventText}
            </p>
          </div>
        </div>
        <div className="text-right">
          <p className="text-xs font-mono text-text-muted">Elapsed: {elapsedLabel}</p>
          <p className={`text-xs font-medium mt-0.5 ${cancelled ? 'text-bucket-warning' : 'text-brand'}`}>
            {cancelled
              ? 'Task Stopped'
              : wsConnected
                ? 'WebSocket Live Stream'
                : 'HTTP Live Sync (2s)'}
          </p>
        </div>
      </div>

      {/* Progress & Telemetry */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-4">
          <Card variant="outlined">
            <CardHeader>
              <CardTitle>Mode B Stress-Test Pipeline</CardTitle>
              <CardDescription>Live quantitative & fundamental synthesis for {symbol}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {PIPELINE_STEPS_B.map((step, i) => {
                const status = stepStatus[step.id] || 'pending';
                return (
                  <div
                    key={step.id}
                    className={`flex items-center justify-between p-3 rounded-lg border transition-colors ${
                      status === 'running'
                        ? 'bg-brand-light/40 border-brand/40'
                        : status === 'done'
                          ? 'bg-bucket-positive-bg/40 border-bucket-positive-border'
                          : 'bg-surface border-border opacity-70'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <span
                        className={`w-6 h-6 rounded-full text-xs flex items-center justify-center font-semibold ${
                          status === 'done'
                            ? 'bg-bucket-positive text-white'
                            : status === 'running'
                              ? 'bg-brand text-white animate-pulse'
                              : 'bg-surface-2 text-text-muted'
                        }`}
                      >
                        {status === 'done' ? <CheckCircle2 className="h-4 w-4" /> : i + 1}
                      </span>
                      <span className={`text-sm font-medium ${status === 'pending' ? 'text-text-muted' : 'text-text'}`}>
                        {step.label}
                      </span>
                    </div>
                    {status === 'done' && (
                      <Badge
                        variant="subtle"
                        size="sm"
                        className="bg-bucket-positive-bg text-bucket-positive border border-bucket-positive-border"
                      >
                        Complete
                      </Badge>
                    )}
                    {status === 'running' && (
                      <Badge variant="subtle" size="sm" className="gap-1 bg-brand-light text-brand border border-brand/30">
                        <Loader2 className="h-3 w-3 animate-spin" /> Processing
                      </Badge>
                    )}
                    {status === 'pending' && <Badge variant="default" size="sm">Pending</Badge>}
                  </div>
                );
              })}

              {/* Stop Task Button Bar directly below pipeline steps */}
              {isRunning && resolvedRunId && (
                <div className="pt-3 mt-2 border-t border-border flex items-center justify-between gap-3 flex-wrap">
                  <p className="text-xs text-text-muted">
                    Need to adjust target or abort this run?
                  </p>
                  <Button
                    variant="danger"
                    size="md"
                    onClick={stopTask}
                    loading={stopping}
                    disabled={stopping}
                  >
                    <Square className="h-3.5 w-3.5 fill-current" />
                    {stopping ? 'Stopping Task...' : 'Stop Task'}
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>

          <div className="space-y-1.5">
            <div className="flex justify-between text-xs text-text-muted font-medium">
              <span>Overall Progress</span>
              <span>{pct}%</span>
            </div>
            <div className="w-full h-2.5 bg-surface-2 rounded-full overflow-hidden border border-border">
              <div
                className={`h-full transition-all duration-500 ease-out rounded-full ${
                  cancelled ? 'bg-bucket-warning' : 'bg-brand'
                }`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        </div>

        {/* Live Log Feed */}
        <div className="lg:col-span-5">
          <Card variant="outlined" className="h-full flex flex-col">
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                {isRunning && <Loader2 className="h-4 w-4 animate-spin text-brand" />}
                {completed && <CheckCircle2 className="h-4 w-4 text-bucket-positive" />}
                {cancelled && <Square className="h-4 w-4 text-bucket-warning fill-current" />}
                {!isRunning && !completed && !cancelled && <Terminal className="h-4 w-4 text-text-muted" />}
                Backend Telemetry Feed
              </CardTitle>
              <CardDescription>Real-time step & Monte Carlo events</CardDescription>
            </CardHeader>
            <CardContent className="flex-1 flex flex-col justify-between space-y-4">
              <div className="space-y-2 text-xs font-mono max-h-[380px] overflow-y-auto pr-1">
                {logs.map((log, i) => (
                  <div key={i} className="flex items-start gap-2 text-text-muted">
                    <Circle className="h-1.5 w-1.5 mt-1.5 flex-shrink-0 text-brand fill-brand" />
                    <span className={i === logs.length - 1 ? 'text-text font-medium' : ''}>{log}</span>
                  </div>
                ))}
              </div>

              {completed && reportId && (
                <div className="space-y-2">
                  <div className="p-3 rounded-lg bg-bucket-positive-bg border border-bucket-positive-border text-bucket-positive text-xs font-medium text-center">
                    Deep-Dive Complete! Opening Corporate Dossier...
                  </div>
                  <Button
                    size="sm"
                    fullWidth
                    onClick={() => navigate(`/company/report/${encodeURIComponent(reportId)}`)}
                  >
                    Open Report Now
                  </Button>
                </div>
              )}

              {cancelled && (
                <div className="p-3.5 rounded-lg bg-surface-2 border border-bucket-warning text-text text-xs space-y-3">
                  <div className="flex items-start gap-2 text-bucket-warning">
                    <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold">Task Stopped by User</p>
                      <p className="text-text-muted mt-0.5">
                        Background simulation and gateway calls were terminated cleanly. No partial report was saved.
                      </p>
                    </div>
                  </div>
                  <div className="flex gap-2 flex-wrap">
                    <Button variant="primary" size="sm" onClick={handleRerun} loading={rerunning}>
                      <RotateCcw className="h-3.5 w-3.5" /> Re-run Analysis
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => navigate('/company/confirm')}>
                      Back to Confirm
                    </Button>
                  </div>
                  {rerunError && <p className="text-xs text-bucket-danger">{rerunError}</p>}
                </div>
              )}

              {errorMsg && (
                <div className="p-3 rounded-lg bg-bucket-danger-bg border border-bucket-danger-border text-bucket-danger text-xs space-y-2">
                  <div className="flex items-start gap-2">
                    <AlertCircle className="h-4 w-4 flex-shrink-0 mt-0.5" />
                    <span>{errorMsg}</span>
                  </div>
                  <Button variant="outline" size="sm" onClick={() => navigate('/company/confirm')}>
                    Return to Confirm
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
