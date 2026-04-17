/**
 * dashboard.js — Analytics: stats, leads, bookings, tickets
 */

const Dashboard = (() => {

  async function init() {
    await Promise.all([loadStats(), loadLeads(), loadBookings(), loadTickets()]);
  }

  // ── Stats ──────────────────────────────────────────────────────────
  async function loadStats() {
    try {
      const s = await api.dashboard.stats();
      setStatCard('stat-documents',       s.total_documents);
      setStatCard('stat-leads',           s.total_leads);
      setStatCard('stat-new-leads',       s.new_leads);
      setStatCard('stat-bookings',        s.total_bookings);
      setStatCard('stat-pending-bookings',s.pending_bookings);
      setStatCard('stat-tickets',         s.open_tickets);
    } catch { /* non-critical */ }
  }

  function setStatCard(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val ?? '—';
  }

  // ── Leads ──────────────────────────────────────────────────────────
  async function loadLeads() {
    const container = document.getElementById('leads-table-body');
    if (!container) return;
    container.innerHTML = loadingRow(6);

    try {
      const leads = await api.dashboard.leads() || [];
      if (!leads.length) {
        container.innerHTML = emptyRow(6, '👥', 'No leads yet');
        return;
      }
      container.innerHTML = leads.map(l => `
        <tr>
          <td>
            <div style="font-weight:500">${esc(l.name)}</div>
            <div class="text-muted">${esc(l.email)}</div>
          </td>
          <td>${esc(l.phone || '—')}</td>
          <td style="max-width:220px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"
              title="${esc(l.message||'')}">
            ${esc(l.message || '—')}
          </td>
          <td>${statusBadge(l.status, LEAD_COLORS)}</td>
          <td>${formatDate(l.created_at)}</td>
          <td>
            <select class="form-select" style="padding:.3rem .5rem;font-size:.78rem;width:auto"
                    onchange="Dashboard.updateLead('${l.id}', this.value)">
              ${LEAD_STATUSES.map(s => `<option value="${s}" ${s===l.status?'selected':''}>${s}</option>`).join('')}
            </select>
          </td>
        </tr>`).join('');
    } catch (err) {
      container.innerHTML = errorRow(6, err.message);
    }
  }

  async function updateLead(id, status) {
    try {
      await api.dashboard.updateLead(id, status);
      toast('Lead status updated', 'success');
      await loadLeads();
    } catch (err) { toast(err.message, 'error'); }
  }

  // ── Bookings ───────────────────────────────────────────────────────
  async function loadBookings() {
    const container = document.getElementById('bookings-table-body');
    if (!container) return;
    container.innerHTML = loadingRow(6);

    try {
      const bookings = await api.dashboard.bookings() || [];
      if (!bookings.length) {
        container.innerHTML = emptyRow(6, '📅', 'No bookings yet');
        return;
      }
      container.innerHTML = bookings.map(b => `
        <tr>
          <td>
            <div style="font-weight:500">${esc(b.customer_name)}</div>
            <div class="text-muted">${esc(b.customer_email)}</div>
          </td>
          <td>${esc(b.service_type)}</td>
          <td>${formatDateTime(b.scheduled_at)}</td>
          <td style="max-width:180px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"
              title="${esc(b.notes||'')}">
            ${esc(b.notes || '—')}
          </td>
          <td>${statusBadge(b.status, BOOKING_COLORS)}</td>
          <td>
            <select class="form-select" style="padding:.3rem .5rem;font-size:.78rem;width:auto"
                    onchange="Dashboard.updateBooking('${b.id}', this.value)">
              ${BOOKING_STATUSES.map(s => `<option value="${s}" ${s===b.status?'selected':''}>${s}</option>`).join('')}
            </select>
          </td>
        </tr>`).join('');
    } catch (err) {
      container.innerHTML = errorRow(6, err.message);
    }
  }

  async function updateBooking(id, status) {
    try {
      await api.dashboard.updateBooking(id, status);
      toast('Booking status updated', 'success');
      await loadBookings();
    } catch (err) { toast(err.message, 'error'); }
  }

  // ── Tickets ────────────────────────────────────────────────────────
  async function loadTickets() {
    const container = document.getElementById('tickets-table-body');
    if (!container) return;
    container.innerHTML = loadingRow(5);

    try {
      const tickets = await api.dashboard.tickets() || [];
      if (!tickets.length) {
        container.innerHTML = emptyRow(5, '🎫', 'No support tickets yet');
        return;
      }
      const PRIORITY_COLORS = { urgent:'badge-red', high:'badge-amber', medium:'badge-blue', low:'badge-green' };
      container.innerHTML = tickets.map(t => `
        <tr>
          <td><code style="font-size:.78rem">#${t.id.slice(0,8).toUpperCase()}</code></td>
          <td style="max-width:260px">${esc(t.issue_description)}</td>
          <td>${esc(t.customer_email || '—')}</td>
          <td><span class="badge ${PRIORITY_COLORS[t.priority]||'badge-gray'}">${t.priority}</span></td>
          <td>${statusBadge(t.status, TICKET_COLORS)}</td>
          <td>${formatDate(t.created_at)}</td>
        </tr>`).join('');
    } catch (err) {
      container.innerHTML = errorRow(5, err.message);
    }
  }

  // ── Constants ──────────────────────────────────────────────────────
  const LEAD_STATUSES    = ['new','contacted','converted','closed'];
  const BOOKING_STATUSES = ['pending','confirmed','cancelled'];

  const LEAD_COLORS    = { new:'badge-blue', contacted:'badge-amber', converted:'badge-green', closed:'badge-gray' };
  const BOOKING_COLORS = { pending:'badge-amber', confirmed:'badge-green', cancelled:'badge-red' };
  const TICKET_COLORS  = { open:'badge-red', in_progress:'badge-amber', resolved:'badge-green', closed:'badge-gray' };

  // ── Shared helpers ─────────────────────────────────────────────────
  function statusBadge(s, map) {
    return `<span class="badge ${map[s]||'badge-gray'}">${s}</span>`;
  }

  function formatDate(iso) {
    if (!iso) return '—';
    return new Date(iso).toLocaleDateString('en-GB', { day:'2-digit', month:'short', year:'numeric' });
  }

  function formatDateTime(iso) {
    if (!iso) return '—';
    return new Date(iso).toLocaleString('en-GB', {
      day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'
    });
  }

  function esc(str) {
    return String(str || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function loadingRow(cols) {
    return `<tr><td colspan="${cols}" style="text-align:center;padding:2rem">
      <div class="spinner" style="margin:0 auto"></div></td></tr>`;
  }

  function emptyRow(cols, icon, msg) {
    return `<tr><td colspan="${cols}">
      <div class="empty-state"><div class="empty-state-icon">${icon}</div>
      <h3>${msg}</h3></div></td></tr>`;
  }

  function errorRow(cols, msg) {
    return `<tr><td colspan="${cols}">
      <div class="alert alert-error"><span class="alert-icon">⚠️</span><span>${msg}</span></div>
    </td></tr>`;
  }

  return { init, updateLead, updateBooking };
})();
