const CONSIDERED_ACTIONS_KEY = 'india_event_scanner_considered_actions';
const MARKET_DRAFT_KEY = 'india_event_scanner_market_draft';
const COMPANY_DRAFT_KEY = 'india_event_scanner_company_draft';

const memoryStorage: Record<'local' | 'session', Record<string, string>> = {
  local: {},
  session: {},
};

function safeGet(storage: 'local' | 'session', key: string): string | null {
  try {
    const store = storage === 'local'
      ? (typeof localStorage !== 'undefined' ? localStorage : null)
      : (typeof sessionStorage !== 'undefined' ? sessionStorage : null);
    if (store) return store.getItem(key);
  } catch {
    // ignore
  }
  return memoryStorage[storage][key] ?? null;
}

function safeSet(storage: 'local' | 'session', key: string, value: string): void {
  try {
    const store = storage === 'local'
      ? (typeof localStorage !== 'undefined' ? localStorage : null)
      : (typeof sessionStorage !== 'undefined' ? sessionStorage : null);
    if (store) {
      store.setItem(key, value);
      return;
    }
  } catch {
    // ignore
  }
  memoryStorage[storage][key] = value;
}

export function getConsideredActions(reportId: string): Record<string, boolean> {
  try {
    const raw = safeGet('local', `${CONSIDERED_ACTIONS_KEY}_${reportId}`);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

export function toggleConsideredAction(reportId: string, actionKey: string): Record<string, boolean> {
  const current = getConsideredActions(reportId);
  const updated = { ...current };
  if (updated[actionKey]) {
    delete updated[actionKey];
  } else {
    updated[actionKey] = true;
  }
  safeSet('local', `${CONSIDERED_ACTIONS_KEY}_${reportId}`, JSON.stringify(updated));
  return updated;
}

export interface MarketRunDraft {
  eventText: string;
  depth: 'quick' | 'standard' | 'deep';
  parsedEvent?: any;
  channels?: any[];
  parseSource?: string;
  activeRunId?: string;
}

export interface CompanyRunDraft {
  symbol: string;
  eventText: string;
  depth: 'quick' | 'standard' | 'deep';
  parsedEvent?: any;
  channels?: any[];
  parseSource?: string;
  activeRunId?: string;
}

export function getMarketDraft(): MarketRunDraft | null {
  try {
    const raw = safeGet('session', MARKET_DRAFT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveMarketDraft(draft: MarketRunDraft): void {
  safeSet('session', MARKET_DRAFT_KEY, JSON.stringify(draft));
}

export function getCompanyDraft(): CompanyRunDraft | null {
  try {
    const raw = safeGet('session', COMPANY_DRAFT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveCompanyDraft(draft: CompanyRunDraft): void {
  safeSet('session', COMPANY_DRAFT_KEY, JSON.stringify(draft));
}
