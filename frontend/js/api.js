/**
 * api.js — Central API client
 * All communication with the FastAPI backend goes through here.
 * Reads API_BASE from window.QBOT_CONFIG or defaults to same origin.
 */

const API_BASE = window.QBOT_CONFIG?.apiBase || 'http://localhost:8000';

// ── Auth token storage ──────────────────────────────────────────────
const Auth = {
  getToken:  () => localStorage.getItem('muntq_token') || localStorage.getItem('qbot_token'),
  setToken:  (t) => localStorage.setItem('muntq_token', t),
  clear:     () => {
    localStorage.removeItem('muntq_token');
    localStorage.removeItem('muntq_tenant');
    localStorage.removeItem('qbot_token');
    localStorage.removeItem('qbot_tenant');
  },
  getTenant: () => JSON.parse(localStorage.getItem('muntq_tenant') || localStorage.getItem('qbot_tenant') || 'null'),
  setTenant: (t) => localStorage.setItem('muntq_tenant', JSON.stringify(t)),
  isLoggedIn:() => !!(localStorage.getItem('muntq_token') || localStorage.getItem('qbot_token')),
};

// ── Base fetch wrapper ──────────────────────────────────────────────
async function apiFetch(path, { method = 'GET', body, isForm = false } = {}) {
  const headers = {};
  const token = Auth.getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (!isForm && body) headers['Content-Type'] = 'application/json';

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: isForm ? body : (body ? JSON.stringify(body) : undefined),
  });

  if (res.status === 401) {
    Auth.clear();
    window.location.href = '/index.html';
    return null;
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }

  if (res.status === 204) return null;
  return res.json();
}

// ── Auth endpoints ──────────────────────────────────────────────────
const api = {
  auth: {
    register: (name, email, password) =>
      apiFetch('/api/auth/register', { method: 'POST', body: { name, email, password } }),

    login: (email, password) =>
      apiFetch('/api/auth/login', { method: 'POST', body: { email, password } }),
  },

  // ── Tenant ─────────────────────────────────────────────────────
  tenant: {
    me: () => apiFetch('/api/tenant/me'),

    updateBranding: (data) =>
      apiFetch('/api/tenant/branding', { method: 'PATCH', body: data }),
  },

  // ── Chat ───────────────────────────────────────────────────────
  chat: {
    send: (sessionId, message) =>
      apiFetch('/api/chat', { method: 'POST', body: { session_id: sessionId, message } }),

    history: (sessionId) =>
      apiFetch(`/api/chat/${sessionId}/history`),

    clearSession: (sessionId) =>
      apiFetch(`/api/chat/${sessionId}`, { method: 'DELETE' }),
  },

  // ── Ingestion ──────────────────────────────────────────────────
  ingest: {
    url: (url) =>
      apiFetch('/api/ingest/url', { method: 'POST', body: { url } }),

    pdf: (file) => {
      const form = new FormData();
      form.append('file', file);
      return apiFetch('/api/ingest/pdf', { method: 'POST', body: form, isForm: true });
    },

    policy: (file) => {
      const form = new FormData();
      form.append('file', file);
      return apiFetch('/api/ingest/policy', { method: 'POST', body: form, isForm: true });
    },

    listDocuments: () => apiFetch('/api/ingest/documents'),

    deleteDocument: (id) =>
      apiFetch(`/api/ingest/documents/${id}`, { method: 'DELETE' }),
  },

  // ── Dashboard ──────────────────────────────────────────────────
  dashboard: {
    stats: () => apiFetch('/api/dashboard/stats'),

    leads: (status) =>
      apiFetch('/api/dashboard/leads' + (status ? `?status=${status}` : '')),

    updateLead: (id, status) =>
      apiFetch(`/api/dashboard/leads/${id}`, { method: 'PATCH', body: { status } }),

    bookings: (status) =>
      apiFetch('/api/dashboard/bookings' + (status ? `?status=${status}` : '')),

    updateBooking: (id, status) =>
      apiFetch(`/api/dashboard/bookings/${id}`, { method: 'PATCH', body: { status } }),

    tickets: (status) =>
      apiFetch('/api/dashboard/tickets' + (status ? `?status=${status}` : '')),
  },
};

// ── Toast helper (used everywhere) ─────────────────────────────────
function toast(message, type = 'info', duration = 3500) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }

  const el = document.createElement('div');
  el.className = `toast ${type}`;
  const icons = { success: '✅', error: '❌', info: 'ℹ️' };
  el.innerHTML = `<span>${icons[type] || 'ℹ️'}</span><span>${message}</span>`;
  container.appendChild(el);

  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateX(100%)';
    el.style.transition = '0.3s ease';
    setTimeout(() => el.remove(), 300);
  }, duration);
}

// ── Tab switcher ────────────────────────────────────────────────────
function initTabs(containerSelector) {
  const container = document.querySelector(containerSelector);
  if (!container) return;

  container.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.tab;
      container.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      container.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      const panel = container.querySelector(`#tab-${target}`);
      if (panel) panel.classList.add('active');
    });
  });
}

// ── Copy to clipboard ───────────────────────────────────────────────
function copyToClipboard(text, btn) {
  navigator.clipboard.writeText(text).then(() => {
    const original = btn.textContent;
    btn.textContent = 'Copied!';
    btn.style.color = '#4ade80';
    setTimeout(() => { btn.textContent = original; btn.style.color = ''; }, 2000);
  });
}

// ── Guard: redirect to login if not authenticated ───────────────────
function requireAuth() {
  if (!Auth.isLoggedIn()) {
    window.location.href = '/index.html';
    return false;
  }
  return true;
}
