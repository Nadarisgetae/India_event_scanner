/**
 * Live Python FastAPI Backend Client for India Event Scanner
 * Connects to VITE_API_BASE_URL override or /api/v1 (http://127.0.0.1:8000/api/v1 in Node)
 */

const ENV_API_BASE = (typeof import.meta !== 'undefined' && (import.meta as any).env?.VITE_API_BASE_URL)
  ? String((import.meta as any).env.VITE_API_BASE_URL).replace(/\/+$/, '')
  : '';

const API_BASE = ENV_API_BASE
  || (typeof window !== 'undefined' ? '/api/v1' : 'http://127.0.0.1:8000/api/v1');

const WS_BASE = ENV_API_BASE && /^https?:\/\//i.test(ENV_API_BASE)
  ? ENV_API_BASE.replace(/^http/i, 'ws')
  : (typeof window !== 'undefined'
      ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/api/v1`
      : 'ws://127.0.0.1:8000/api/v1');

function normalizeSymbol(symbol: string): string {
  return symbol.trim().toUpperCase().replace(/\.(NS|BO)$/i, '');
}

async function fetchWithTimeout(url: string, init: RequestInit = {}, timeoutMs = 20000): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err: any) {
    if (err?.name === 'AbortError') {
      throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)}s. Ensure the backend server is running and responsive.`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  const rawText = await res.text();
  let parsed: any = null;
  if (rawText) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = null;
    }
  }

  if (!res.ok) {
    const detail = parsed
      ? (typeof parsed.detail === 'string' ? parsed.detail : JSON.stringify(parsed))
      : rawText;
    throw new Error(detail || `API Error [${res.status}]`);
  }

  if (parsed !== null) {
    return parsed as T;
  }
  return {} as T;
}

export const apiClient = {
  // --- Live Event Pre-Parse & URL Extraction ---
  async parseEvent(payload: { event_text: string; category?: string; symbol?: string }) {
    return handleResponse<{
      parsed_event: any;
      channels: any[];
      parse_source: string;
      company_profile?: any;
      intersecting_channels?: any[];
      untouched_channels?: any[];
    }>(
      await fetchWithTimeout(
        `${API_BASE}/analyze/parse`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        45000
      )
    );
  },

  async fetchUrlText(url: string) {
    return handleResponse<{ url: string; title: string; extracted_text: string }>(
      await fetchWithTimeout(
        `${API_BASE}/events/fetch-url`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url }),
        },
        20000
      )
    );
  },

  // --- Universe & Knowledge Base ---
  async fetchUniverse(search?: string) {
    const url = search ? `${API_BASE}/universe?search=${encodeURIComponent(search)}` : `${API_BASE}/universe`;
    const data = await handleResponse<{ count: number; companies: any[] }>(await fetchWithTimeout(url, {}, 15000));
    return data.companies;
  },

  async fetchCompany(symbol: string) {
    const clean = normalizeSymbol(symbol);
    const companies = await this.fetchUniverse(clean);
    return companies.find((c: any) => normalizeSymbol(c.symbol || '') === clean) || null;
  },

  async searchIndianCompanies(query: string, limit: number = 15) {
    const url = `${API_BASE}/companies/search?q=${encodeURIComponent(query)}&limit=${limit}`;
    const data = await handleResponse<{ count: number; companies: any[] }>(
      await fetchWithTimeout(url, {}, 20000)
    );
    return data.companies;
  },

  async resolveCompany(symbol: string) {
    const url = `${API_BASE}/companies/resolve?symbol=${encodeURIComponent(symbol.trim())}`;
    const data = await handleResponse<{ company: any }>(
      await fetchWithTimeout(url, {}, 20000)
    );
    return data.company;
  },

  async fetchMacroSnapshot() {
    return handleResponse<any>(await fetchWithTimeout(`${API_BASE}/macro/snapshot`, {}, 15000));
  },

  async fetchSectors() {
    const data = await handleResponse<{ count: number; sectors: string[] }>(await fetchWithTimeout(`${API_BASE}/sectors`, {}, 15000));
    return data.sectors;
  },

  async fetchSectorMatrix() {
    const data = await handleResponse<{ matrix: Record<string, Record<string, any>> }>(
      await fetchWithTimeout(`${API_BASE}/sectors/matrix`, {}, 15000)
    );
    const cells: any[] = [];
    for (const [sector, channels] of Object.entries(data.matrix)) {
      for (const [channel, info] of Object.entries(channels)) {
        cells.push({
          sector,
          channel,
          sensitivity: info.sensitivity,
          reasoning: info.reasoning,
        });
      }
    }
    return cells;
  },

  async fetchChannels() {
    const data = await handleResponse<{ channels: any[] }>(await fetchWithTimeout(`${API_BASE}/channels`, {}, 15000));
    return data.channels;
  },

  async fetchLevers(strategy?: string) {
    const url = strategy ? `${API_BASE}/levers?strategy=${encodeURIComponent(strategy)}` : `${API_BASE}/levers`;
    const data = await handleResponse<{ levers: any[] }>(await fetchWithTimeout(url, {}, 15000));
    return data.levers;
  },

  async fetchPastEvents(category?: string) {
    const url = category ? `${API_BASE}/past-events?category=${encodeURIComponent(category)}` : `${API_BASE}/past-events`;
    const data = await handleResponse<{ count: number; events: any[] }>(await fetchWithTimeout(url, {}, 15000));
    return data.events;
  },

  async fetchCompanyProfile(symbol: string) {
    const clean = normalizeSymbol(symbol);
    return handleResponse<any>(await fetchWithTimeout(`${API_BASE}/companies/${encodeURIComponent(clean)}/profile`, {}, 15000));
  },

  async fetchCompanyRatios(symbol: string) {
    const clean = normalizeSymbol(symbol);
    return handleResponse<any>(await fetchWithTimeout(`${API_BASE}/companies/${encodeURIComponent(clean)}/ratios`, {}, 15000));
  },

  // --- Reports CRUD ---
  async fetchReports(limit: number = 50) {
    const data = await handleResponse<{ count: number; reports: any[] }>(
      await fetchWithTimeout(`${API_BASE}/reports?limit=${limit}`, {}, 15000)
    );
    return data.reports;
  },

  async fetchReportById(reportId: string) {
    const data = await handleResponse<{ id: string; type: string; title: string; data: any }>(
      await fetchWithTimeout(`${API_BASE}/reports/${encodeURIComponent(reportId)}`, {}, 15000)
    );
    return data.data;
  },

  async deleteReport(reportId: string) {
    return handleResponse<{ status: string; report_id: string }>(
      await fetchWithTimeout(`${API_BASE}/reports/${encodeURIComponent(reportId)}`, {
        method: 'DELETE',
      }, 15000)
    );
  },

  getReportPdfUrl(reportId: string) {
    return `${API_BASE}/reports/${encodeURIComponent(reportId)}/pdf`;
  },

  // --- Real-Time Execution ---
  async runMarketAnalysis(payload: {
    event_text: string;
    category?: string;
    time_horizon?: string;
    depth?: string;
    synchronous?: boolean;
    parsed_event_override?: any;
    channels_override?: any[];
  }) {
    return handleResponse<{ run_id: string; status?: string; report_id?: string; report?: any }>(
      await fetchWithTimeout(
        `${API_BASE}/analyze/market`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        payload.synchronous ? 45000 : 30000
      )
    );
  },

  async runCompanyAnalysis(payload: {
    symbol: string;
    event_text: string;
    category?: string;
    depth?: string;
    synchronous?: boolean;
    parsed_event_override?: any;
    channels_override?: any[];
  }) {
    return handleResponse<{ run_id: string; status?: string; report_id?: string; report?: any }>(
      await fetchWithTimeout(
        `${API_BASE}/analyze/company`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        },
        payload.synchronous ? 45000 : 30000
      )
    );
  },

  async getRunStatus(runId: string) {
    return handleResponse<{
      run_id: string;
      status: 'running' | 'completed' | 'cancelled' | 'error';
      report_id?: string | null;
      error?: string | null;
      events: any[];
    }>(await fetchWithTimeout(`${API_BASE}/runs/${encodeURIComponent(runId)}`, {}, 10000));
  },

  async cancelRun(runId: string) {
    return handleResponse<{ run_id: string; status: string; report_id?: string | null }>(
      await fetchWithTimeout(
        `${API_BASE}/runs/${encodeURIComponent(runId)}/cancel`,
        { method: 'POST' },
        10000
      )
    );
  },

  // --- System & Gateway Settings ---
  async fetchKeyStats() {
    const data = await handleResponse<{ active_keys_count: number; keys: any[] }>(
      await fetchWithTimeout(`${API_BASE}/system/keys`, {}, 15000)
    );
    return data.keys;
  },

  async addKey(alias: string, key: string) {
    return handleResponse<{ alias: string; status: string }>(
      await fetchWithTimeout(`${API_BASE}/system/keys`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ alias, key }),
      }, 15000)
    );
  },

  async deleteKey(alias: string) {
    return handleResponse<{ status: string; alias: string }>(
      await fetchWithTimeout(`${API_BASE}/system/keys/${encodeURIComponent(alias)}`, {
        method: 'DELETE',
      }, 15000)
    );
  },

  async testKey(alias: string) {
    return handleResponse<{ success: boolean; latency_ms: number; error?: string }>(
      await fetchWithTimeout(`${API_BASE}/system/keys/test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ alias }),
      }, 15000)
    );
  },

  async fetchModels() {
    return handleResponse<{ default_preference: string[]; count: number; models: any[] }>(
      await fetchWithTimeout(`${API_BASE}/system/models`, {}, 15000)
    );
  },

  async fetchDataStatus() {
    return handleResponse<any>(await fetchWithTimeout(`${API_BASE}/system/data-status`, {}, 15000));
  },

  async refreshDataSource(source: string) {
    return handleResponse<{ success: boolean; source: string; refreshed_at: string; message: string }>(
      await fetchWithTimeout(`${API_BASE}/system/data-refresh/${encodeURIComponent(source)}`, {
        method: 'POST',
      }, 20000)
    );
  },

  // --- WebSocket Streaming ---
  connectRunStream(runId: string, onEvent: (msg: any) => void, onError?: (err: any) => void) {
    const wsUrl = `${WS_BASE}/runs/${encodeURIComponent(runId)}/stream`;
    try {
      const ws = new WebSocket(wsUrl);
      let pingTimer: ReturnType<typeof setInterval> | null = null;
      ws.onopen = () => {
        pingTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            try {
              ws.send('ping');
            } catch {
              // ignore send error on closing socket
            }
          }
        }, 25000);
      };
      ws.onclose = () => {
        if (pingTimer) {
          clearInterval(pingTimer);
          pingTimer = null;
        }
      };
      ws.onmessage = (event) => {
        if (event.data === 'pong') return;
        try {
          const parsed = JSON.parse(event.data);
          onEvent(parsed);
        } catch (e) {
          console.error('Failed to parse websocket message', e);
        }
      };
      if (onError) {
        ws.onerror = onError;
      }
      return ws;
    } catch (e) {
      if (onError) onError(e);
      return null;
    }
  },
};
