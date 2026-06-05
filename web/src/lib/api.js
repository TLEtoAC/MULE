/**
 * Centralized API Client for DETECTRA Platform
 * All backend calls go through here.
 */

const API = 'http://localhost:5001';

let authToken = localStorage.getItem('detectra_token') || '';

export function setToken(token) {
    authToken = token;
    localStorage.setItem('detectra_token', token);
}

export function clearToken() {
    authToken = '';
    localStorage.removeItem('detectra_token');
}

export function getToken() { return authToken; }

async function request(path, options = {}) {
    const headers = { 'Content-Type': 'application/json', ...options.headers };
    if (authToken) headers['Authorization'] = `Bearer ${authToken}`;

    const res = await fetch(`${API}${path}`, { headers, ...options });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ error: res.statusText }));
        throw new Error(err.error || `Request failed: ${res.statusText}`);
    }
    return res.json();
}

// ── Auth / RBAC ────────────────────────────────────────────
export const auth = {
    login: (username, password) => request('/api/auth/login', {
        method: 'POST', body: JSON.stringify({ username, password }),
    }),
    profile: () => request('/api/auth/profile'),
    logout: () => request('/api/auth/logout', { method: 'POST' }),
    users: () => request('/api/auth/users'),
};

// ── Banks ──────────────────────────────────────────────────
export const banks = {
    list: () => request('/api/banks/list'),
    summary: (name) => request(`/api/banks/${encodeURIComponent(name)}/summary`),
    exposure: (name) => request(`/api/banks/${encodeURIComponent(name)}/exposure`),
    trend: (name) => request(`/api/banks/${encodeURIComponent(name)}/trend`),
};

// ── Network ────────────────────────────────────────────────
export const network = {
    chains: () => request('/api/network/chains'),
    chainDetail: (id) => request(`/api/network/chains/${id}`),
    typologies: () => request('/api/network/typologies'),
    graphData: () => request('/api/network/graph-data'),
    crossBankFlow: () => request('/api/network/cross-bank-flow'),
    velocityHeatmap: () => request('/api/network/velocity-heatmap'),
    pathFinder: (from, to) => request('/api/network/path-finder', {
        method: 'POST', body: JSON.stringify({ from_account: from, to_account: to }),
    }),
    accountDeepDive: (id) => request(`/api/network/account-deepdive/${encodeURIComponent(id)}`),
    stats: () => request('/api/network/stats'),
};

// ── Enforcement ────────────────────────────────────────────
export const enforcement = {
    cases: (params = {}) => {
        const q = new URLSearchParams(params).toString();
        return request(`/api/enforcement/cases${q ? '?' + q : ''}`);
    },
    caseDetail: (id) => request(`/api/enforcement/cases/${id}`),
    sarQueue: () => request('/api/enforcement/sar-queue'),
    generateSummary: (chainId) => request('/api/enforcement/generate-summary', {
        method: 'POST', body: JSON.stringify({ chain_id: chainId }),
    }),
    generateEscalation: (chainId) => request('/api/enforcement/generate-escalation', {
        method: 'POST', body: JSON.stringify({ chain_id: chainId }),
    }),
};

// ── RBI ────────────────────────────────────────────────────
export const rbi = {
    docs: () => request('/api/rbi/docs'),
    complianceScore: () => request('/api/rbi/compliance-score'),
    thresholdAlerts: () => request('/api/rbi/threshold-alerts'),
    ask: (question) => request('/api/rbi/ask', {
        method: 'POST', body: JSON.stringify({ question }),
    }),
    ruleMap: (chainId) => request('/api/rbi/rule-map', {
        method: 'POST', body: JSON.stringify({ chain_id: chainId }),
    }),
};

// ── User ───────────────────────────────────────────────────
export const user = {
    scanTransaction: (txData) => request('/api/user/scan-transaction', {
        method: 'POST', body: JSON.stringify(txData),
    }),
    alerts: () => request('/api/user/alerts'),
};

// ── Customer Verification ──────────────────────────────────
export const customer = {
    verify: (phoneNumber, aadhaar) => request('/api/customer/verify', {
        method: 'POST', body: JSON.stringify({ phone_number: phoneNumber, aadhaar }),
    }),
};

// ── Core Pipeline ──────────────────────────────────────────
export const core = {
    health: () => request('/health'),
    statistics: () => request('/statistics'),
    chain: (id) => request(`/chain/${id}`),
    account: (id) => request(`/account/${encodeURIComponent(id)}`),
};

// ── Spiral Tracking ────────────────────────────────────────
export const spiral = {
    run: () => request('/api/spiral/run', { method: 'POST' }),
    results: () => request('/api/spiral/results'),
    networkDetail: (idx) => request(`/api/spiral/network/${idx}`),
    checkAccount: (accountId) => request(`/api/spiral/check-account/${encodeURIComponent(accountId)}`),
    upload: (formData) => {
        const headers = {};
        if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
        return fetch(`${API}/api/spiral/upload`, {
            method: 'POST',
            headers,
            body: formData
        }).then(async res => {
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                throw new Error(data.error || `Upload failed: ${res.statusText}`);
            }
            return data;
        });
    }
};

// ── Alert Management ───────────────────────────────────────
export const alerts = {
    list: (params = {}) => {
        const q = new URLSearchParams(params).toString();
        return request(`/api/alerts/list${q ? '?' + q : ''}`);
    },
    acknowledge: (id, user) => request(`/api/alerts/${id}/acknowledge`, {
        method: 'POST', body: JSON.stringify({ user }),
    }),
    dismiss: (id, user, note) => request(`/api/alerts/${id}/dismiss`, {
        method: 'POST', body: JSON.stringify({ user, note }),
    }),
    escalate: (id, user, note) => request(`/api/alerts/${id}/escalate`, {
        method: 'POST', body: JSON.stringify({ user, note }),
    }),
    addNote: (id, user, note) => request(`/api/alerts/${id}/note`, {
        method: 'POST', body: JSON.stringify({ user, note }),
    }),
};

// ── Audit Trail ────────────────────────────────────────────
export const audit = {
    logs: (params = {}) => {
        const q = new URLSearchParams(params).toString();
        return request(`/api/audit/logs${q ? '?' + q : ''}`);
    },
};

// ── Account Timeline ───────────────────────────────────────
export const timeline = {
    get: (accountId) => request(`/api/account/${encodeURIComponent(accountId)}/timeline`),
};

// ── SAR Export ─────────────────────────────────────────────
export const sarExport = {
    download: (jobId, format = 'json') => `${API}/api/sar/export/${jobId}?format=${format}`,
};

// ── AI Services ────────────────────────────────────────────
export const ai = {
    chat: (messages) => request('/api/ai/chat', {
        method: 'POST', body: JSON.stringify({ messages }),
    }),
};

