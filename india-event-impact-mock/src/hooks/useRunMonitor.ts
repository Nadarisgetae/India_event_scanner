import { useCallback, useEffect, useRef, useState } from 'react';
import { apiClient } from '@/api/client';

export type StepState = 'pending' | 'running' | 'done' | 'error';

interface UseRunMonitorOptions {
  runId: string;
  initialLogMessage: string;
  onCompleted: (reportId: string) => void;
}

export function useRunMonitor({ runId, initialLogMessage, onCompleted }: UseRunMonitorOptions) {
  const [stepStatus, setStepStatus] = useState<Record<string, StepState>>({});
  const [logs, setLogs] = useState<string[]>([initialLogMessage]);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [completed, setCompleted] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const onCompletedRef = useRef(onCompleted);
  onCompletedRef.current = onCompleted;

  const seenEventsRef = useRef<Set<string>>(new Set());
  const terminalRef = useRef(false);
  const activeRunIdRef = useRef(runId);
  activeRunIdRef.current = runId;
  const wsRef = useRef<WebSocket | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const navTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const stopConnections = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    if (wsRef.current) {
      try {
        wsRef.current.close();
      } catch {
        // ignore close errors
      }
      wsRef.current = null;
    }
    setWsConnected(false);
  }, []);

  // Elapsed timer — runs only while pipeline is active
  useEffect(() => {
    if (!runId || completed || cancelled || errorMsg) return;
    const t = setInterval(() => setElapsedSec((prev) => prev + 1), 1000);
    return () => clearInterval(t);
  }, [runId, completed, cancelled, errorMsg]);

  useEffect(() => {
    if (!runId) return;

    let active = true;
    terminalRef.current = false;
    seenEventsRef.current.clear();
    setStepStatus({});
    setLogs([initialLogMessage]);
    setElapsedSec(0);
    setCompleted(false);
    setCancelled(false);
    setStopping(false);
    setErrorMsg(null);
    setReportId(null);

    const scheduleCompletionRedirect = (finalReportId: string) => {
      if (navTimerRef.current) return;
      navTimerRef.current = setTimeout(() => {
        if (active) onCompletedRef.current(finalReportId);
      }, 1000);
    };

    const applyEvent = (msg: any) => {
      if (!active || !msg) return;

      const stepId = String(msg.step_id || '');
      const status = String(msg.status || '');
      const summary = msg.summary ? String(msg.summary) : '';
      const label = msg.label ? String(msg.label) : '';
      const timestamp = msg.timestamp ? String(msg.timestamp) : '';

      const dedupKey = `${timestamp}|${stepId}|${status}|${summary}`;
      if (!seenEventsRef.current.has(dedupKey)) {
        seenEventsRef.current.add(dedupKey);
        const line = summary
          ? `[${stepId || 'SYS'}] ${summary}`
          : label
            ? `[${stepId}] ${label} (${status})`
            : '';
        if (line) {
          setLogs((prev) => (prev.includes(line) ? prev : [...prev, line]));
        }
      }

      if (stepId && !['COMPLETE', 'CANCELLED', 'ERROR'].includes(stepId)) {
        const normalized: StepState =
          status === 'done' || status === 'completed'
            ? 'done'
            : status === 'error'
              ? 'error'
              : status === 'pending'
                ? 'pending'
                : 'running';
        setStepStatus((prev) => {
          if (prev[stepId] === 'done' && normalized === 'running') return prev;
          if (prev[stepId] === normalized) return prev;
          return { ...prev, [stepId]: normalized };
        });
      }

      if (stepId === 'COMPLETE' || (!stepId && status === 'completed')) {
        terminalRef.current = true;
        setCompleted(true);
        setStopping(false);
        stopConnections();
        if (msg.report_id) {
          setReportId(msg.report_id);
          scheduleCompletionRedirect(msg.report_id);
        }
        return;
      }

      if (stepId === 'CANCELLED' || (!stepId && status === 'cancelled')) {
        terminalRef.current = true;
        setCancelled(true);
        setStopping(false);
        stopConnections();
        return;
      }

      if (stepId === 'ERROR' || (!stepId && status === 'error')) {
        terminalRef.current = true;
        setErrorMsg(summary || msg.error || 'Pipeline execution failed.');
        setStopping(false);
        stopConnections();
      }
    };

    const syncRunState = async () => {
      if (!active || terminalRef.current) return;
      try {
        const state = await apiClient.getRunStatus(runId);
        if (!active) return;

        for (const ev of state.events || []) {
          applyEvent(ev);
        }

        if (state.status === 'completed') {
          terminalRef.current = true;
          setCompleted(true);
          stopConnections();
          if (state.report_id) {
            setReportId(state.report_id);
            scheduleCompletionRedirect(state.report_id);
          }
        } else if (state.status === 'cancelled') {
          terminalRef.current = true;
          setCancelled(true);
          setStopping(false);
          stopConnections();
        } else if (state.status === 'error') {
          terminalRef.current = true;
          setErrorMsg(state.error || 'Pipeline execution failed.');
          setStopping(false);
          stopConnections();
        }
      } catch {
        // Transient polling errors are retried on the next 2s tick
      }
    };

    const ws = apiClient.connectRunStream(
      runId,
      (msg) => applyEvent(msg),
      () => {
        if (active) setWsConnected(false);
      }
    );
    if (ws) {
      wsRef.current = ws;
      ws.onopen = () => {
        if (active) setWsConnected(true);
      };
      ws.onclose = () => {
        if (active) setWsConnected(false);
      };
    }

    syncRunState();
    pollRef.current = setInterval(syncRunState, 2000);

    return () => {
      active = false;
      stopConnections();
      if (navTimerRef.current) {
        clearTimeout(navTimerRef.current);
        navTimerRef.current = null;
      }
    };
  }, [runId, initialLogMessage, stopConnections]);

  const stopTask = useCallback(async () => {
    const targetRunId = runId;
    if (!targetRunId || stopping || terminalRef.current) return;
    setStopping(true);
    try {
      await apiClient.cancelRun(targetRunId);
      if (activeRunIdRef.current !== targetRunId) return;
      terminalRef.current = true;
      stopConnections();
      setCancelled(true);
      setLogs((prev) =>
        prev.includes('[User] Task stopped manually.')
          ? prev
          : [...prev, '[User] Task stopped manually.']
      );
    } catch (err: any) {
      if (activeRunIdRef.current !== targetRunId) return;
      try {
        const state = await apiClient.getRunStatus(targetRunId);
        if (activeRunIdRef.current !== targetRunId) return;
        if (state.status === 'completed' && state.report_id) {
          terminalRef.current = true;
          setCompleted(true);
          setReportId(state.report_id);
          stopConnections();
          onCompletedRef.current(state.report_id);
          return;
        }
        if (state.status === 'cancelled') {
          terminalRef.current = true;
          setCancelled(true);
          stopConnections();
          return;
        }
      } catch {
        // fall through to error message
      }
      setErrorMsg(err?.message || 'Failed to cancel running task.');
    } finally {
      if (activeRunIdRef.current === targetRunId) {
        setStopping(false);
      }
    }
  }, [runId, stopping, stopConnections]);

  return {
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
  };
}
