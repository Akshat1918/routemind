const API_BASE = import.meta.env.VITE_API_BASE || '';

async function request(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = isFormData
    ? { ...(options.headers || {}) }
    : { 'Content-Type': 'application/json', ...(options.headers || {}) };

  const response = await fetch(`${API_BASE}${path}`, {
    headers,
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`HTTP ${response.status}: ${text || response.statusText}`);
  }
  const ct = response.headers.get('content-type') || '';
  if (ct.includes('application/json')) return response.json();
  return response.text();
}

// System & Phase 1 live feeds
export const fetchHealth = () => request('/api/health');

export function fetchLiveHazards({ source = '', severity = '', refresh = false } = {}) {
  const params = new URLSearchParams();
  if (source) params.set('source', source);
  if (severity) params.set('severity', severity);
  if (refresh) params.set('refresh', 'true');
  const qs = params.toString();
  return request(`/api/live/hazards${qs ? `?${qs}` : ''}`);
}

export function fetchLiveWeather({ risk = '', refresh = false } = {}) {
  const params = new URLSearchParams();
  if (risk) params.set('risk', risk);
  if (refresh) params.set('refresh', 'true');
  const qs = params.toString();
  return request(`/api/live/weather${qs ? `?${qs}` : ''}`);
}

export const refreshAllLiveFeeds = () => request('/api/live/refresh', { method: 'POST' });

// Phase 2 digital twin & shipments
export const fetchNetwork = () => request('/api/network');
export const resetDemoData = () => request('/api/network/reset-demo', { method: 'POST' });
export const fetchShipments = (badge = '') => request(`/api/shipments${badge ? `?badge=${badge}` : ''}`);
export const createShipment = (payload) => request('/api/shipments', { method: 'POST', body: JSON.stringify(payload) });
export const deleteShipment = (id) => request(`/api/shipments/${encodeURIComponent(id)}`, { method: 'DELETE' });

export async function uploadShipmentsFile(file) {
  const form = new FormData();
  form.append('file', file);
  return request('/api/shipments/upload', { method: 'POST', body: form });
}

export const shipmentTemplateUrl = () => `${API_BASE}/api/shipments/template.csv`;

// Phase 3 agent runs, HITL, rollback & audit
export const fetchPresets = () => request('/api/runs/presets');
export const fetchRuns = () => request('/api/runs');
export const fetchRun = (runId) => request(`/api/runs/${encodeURIComponent(runId)}`);
export const fetchAuditLog = () => request('/api/runs/audit/log');

export const startAgentRun = (payload, { asyncMode = true } = {}) =>
  request(`/api/runs?async_mode=${asyncMode ? 'true' : 'false'}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });

export const approveRun = (runId, { actor = 'operator', note = '' } = {}) =>
  request(`/api/runs/${encodeURIComponent(runId)}/approve`, {
    method: 'POST',
    body: JSON.stringify({ actor, note }),
  });

export const rejectRun = (runId, { actor = 'operator', note = '' } = {}) =>
  request(`/api/runs/${encodeURIComponent(runId)}/reject`, {
    method: 'POST',
    body: JSON.stringify({ actor, note }),
  });

export const rollbackRun = (runId, { actor = 'operator', note = '' } = {}) =>
  request(`/api/runs/${encodeURIComponent(runId)}/rollback`, {
    method: 'POST',
    body: JSON.stringify({ actor, note }),
  });

export const runAuditUrl = (runId) => `${API_BASE}/api/runs/${encodeURIComponent(runId)}/audit`;

// Phase 5 eval sandbox & transparency
export const runEvalBenchmark = (payload = {}) =>
  request('/api/eval/run', { method: 'POST', body: JSON.stringify(payload) });
export const fetchTransparency = () => request('/api/eval/transparency');

// Enterprise extensions: Maritime News RSS, Route Compare, Copilot Q&A & Outbound Webhooks
export function fetchLiveNews({ signalsOnly = false, refresh = false } = {}) {
  const params = new URLSearchParams();
  if (signalsOnly) params.set('signals_only', 'true');
  if (refresh) params.set('refresh', 'true');
  const qs = params.toString();
  return request(`/api/live/news${qs ? `?${qs}` : ''}`);
}

export const evaluateRoutesApi = (payload) =>
  request('/api/network/routes/evaluate', { method: 'POST', body: JSON.stringify(payload) });

export const askRunCopilot = (runId, payload) =>
  request(`/api/runs/${encodeURIComponent(runId)}/ask`, { method: 'POST', body: JSON.stringify(payload) });

export const previewRunWebhook = (runId, format = 'generic') =>
  request(`/api/runs/${encodeURIComponent(runId)}/webhook-preview?format=${encodeURIComponent(format)}`);

export const dispatchRunWebhook = (runId, payload) =>
  request(`/api/runs/${encodeURIComponent(runId)}/webhook`, { method: 'POST', body: JSON.stringify(payload) });

// Auth & Demo guest sessions (salted scrypt + HMAC bearer token)
export const signupUser = (payload) =>
  request('/api/auth/signup', { method: 'POST', body: JSON.stringify(payload) });
export const loginUser = (payload) =>
  request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) });
export const startDemoSession = () =>
  request('/api/auth/demo', { method: 'POST' });
export const fetchCurrentUser = (token) =>
  request('/api/auth/me', { headers: { Authorization: `Bearer ${token}` } });
export const logoutUser = () =>
  request('/api/auth/logout', { method: 'POST' });

export function subscribeRunStream(runId, { onTrace, onCompleted, onError }) {
  const source = new EventSource(`${API_BASE}/api/runs/${encodeURIComponent(runId)}/stream`);
  source.addEventListener('trace_step', (e) => {
    try {
      onTrace?.(JSON.parse(e.data));
    } catch {
      // ignore malformed frames
    }
  });
  source.addEventListener('run_completed', (e) => {
    try {
      onCompleted?.(JSON.parse(e.data));
    } catch {
      // ignore malformed frames
    } finally {
      source.close();
    }
  });
  source.onerror = (err) => {
    onError?.(err);
    source.close();
  };
  return () => source.close();
}
