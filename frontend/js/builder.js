/**
 * builder.js — Knowledge Base & Bot Settings tab logic
 */

const Builder = (() => {

  // ── State ──────────────────────────────────────────────────────────
  let docs = [];

  // ── Init ───────────────────────────────────────────────────────────
  async function init() {
    setupUrlForm();
    setupPdfUpload('pdf-dropzone', 'pdf-file-input', 'pdf');
    setupPdfUpload('policy-dropzone', 'policy-file-input', 'policy');
    setupInstructionsForm();
    await loadDocuments();
  }

  // ── URL ingestion ──────────────────────────────────────────────────
  function setupUrlForm() {
    document.getElementById('url-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const input = document.getElementById('url-input');
      const url   = input.value.trim();
      if (!url.startsWith('http://') && !url.startsWith('https://')) {
        toast('URL must start with http:// or https://', 'error'); return;
      }
      const btn = document.getElementById('url-submit-btn');
      btn.classList.add('btn-loading'); btn.disabled = true;
      try {
        const doc = await api.ingest.url(url);
        toast(`Indexed: ${doc.chunk_count} chunks created`, 'success');
        input.value = '';
        await loadDocuments();
      } catch (err) {
        toast(err.message || 'Failed to ingest URL', 'error');
      } finally {
        btn.classList.remove('btn-loading'); btn.disabled = false;
      }
    });
  }

  // ── PDF / Policy upload via drag-drop ─────────────────────────────
  function setupPdfUpload(dropzoneId, inputId, type) {
    const zone  = document.getElementById(dropzoneId);
    const input = document.getElementById(inputId);
    if (!zone || !input) return;

    zone.addEventListener('click', () => input.click());

    zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('dragover'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
    zone.addEventListener('drop', (e) => {
      e.preventDefault(); zone.classList.remove('dragover');
      const file = e.dataTransfer.files[0];
      if (file) uploadFile(file, type, zone);
    });

    input.addEventListener('change', () => {
      if (input.files[0]) uploadFile(input.files[0], type, zone);
    });
  }

  async function uploadFile(file, type, zone) {
    if (file.type !== 'application/pdf') { toast('Only PDF files are accepted', 'error'); return; }
    if (file.size > 20 * 1024 * 1024)   { toast('File exceeds 20 MB limit', 'error'); return; }

    const originalHTML = zone.innerHTML;
    zone.innerHTML = `<div class="upload-icon">⏳</div>
      <div class="upload-label">Uploading <em>${file.name}</em>…</div>`;

    try {
      const fn = type === 'policy' ? api.ingest.policy : api.ingest.pdf;
      const doc = await fn(file);
      toast(`${type === 'policy' ? 'Policy' : 'PDF'} uploaded: ${doc.chunk_count} chunks`, 'success');
      await loadDocuments();
    } catch (err) {
      toast(err.message || 'Upload failed', 'error');
    } finally {
      zone.innerHTML = originalHTML;
    }
  }

  // ── Document list ──────────────────────────────────────────────────
  async function loadDocuments() {
    const container = document.getElementById('doc-list');
    if (!container) return;
    container.innerHTML = `<div style="text-align:center;padding:1.5rem"><div class="spinner"></div></div>`;

    try {
      docs = await api.ingest.listDocuments() || [];
      renderDocuments(container);
    } catch (err) {
      container.innerHTML = `<div class="alert alert-error"><span class="alert-icon">⚠️</span><span>${err.message}</span></div>`;
    }
  }

  function renderDocuments(container) {
    if (!docs.length) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-icon">📂</div>
          <h3>No documents yet</h3>
          <p>Add a website URL or upload a PDF above to get started.</p>
        </div>`;
      return;
    }

    const statusBadge = (s) => {
      const map = { ready:'badge-green', processing:'badge-blue', pending:'badge-amber', failed:'badge-red' };
      return `<span class="badge ${map[s]||'badge-gray'}">${s}</span>`;
    };
    const typeIcon = (t) => ({ website: '🌐', pdf: '📄', policy: '📋' })[t] || '📁';

    container.innerHTML = docs.map(doc => `
      <div class="doc-item" id="doc-${doc.id}">
        <div class="doc-icon">${typeIcon(doc.source_type)}</div>
        <div class="doc-info">
          <div class="doc-name" title="${doc.source_name}">${doc.source_name}</div>
          <div class="doc-meta">${doc.chunk_count} chunks · ${statusBadge(doc.status)} · ${doc.source_type}</div>
        </div>
        <div class="doc-actions">
          <button class="btn btn-danger btn-sm" onclick="Builder.deleteDoc('${doc.id}')">🗑️</button>
        </div>
      </div>
    `).join('');
  }

  async function deleteDoc(id) {
    if (!confirm('Delete this document and all its embeddings?')) return;
    try {
      await api.ingest.deleteDocument(id);
      toast('Document deleted', 'success');
      await loadDocuments();
    } catch (err) {
      toast(err.message || 'Delete failed', 'error');
    }
  }

  // ── Instructions / settings form ───────────────────────────────────
  function setupInstructionsForm() {
    const tenant = Auth.getTenant();
    if (!tenant) return;

    const instrEl   = document.getElementById('instructions-input');
    const emailEl   = document.getElementById('booking-email-input');

    if (instrEl && tenant.system_instructions) instrEl.value = tenant.system_instructions;
    if (emailEl && tenant.booking_email) emailEl.value = tenant.booking_email;

    // --- Custom Domain Email UI elements (inject below booking email input) ---
    const domainSection = document.getElementById('custom-domain-section');
    if (domainSection) {
      // populate values if exists
      const domainInput = document.getElementById('custom-domain-input');
      if (domainInput && tenant.custom_sending_domain) domainInput.value = tenant.custom_sending_domain;

      const statusEl = document.getElementById('custom-domain-status');
      if (statusEl) {
        statusEl.textContent = tenant.domain_verified ? "Verified ✅" : "Not verified";
      }

      document.getElementById('generate-dns-btn')?.addEventListener('click', async () => {
        const domain = document.getElementById('custom-domain-input').value.trim();
        const sendingEmail = document.getElementById('booking-email-input').value.trim();
        if (!domain || !sendingEmail) { toast('Provide domain and sending email', 'error'); return; }
        const btn = document.getElementById('generate-dns-btn');
        btn.classList.add('btn-loading'); btn.disabled = true;
        try {
          const res = await fetch('/api/tenant/domain/setup', {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'Authorization': `Bearer ${Auth.getToken()}`},
            body: JSON.stringify({ domain: domain, sending_email: sendingEmail })
          });
          if (!res.ok) throw new Error('Failed to generate DNS records');
          const j = await res.json();
          // show DNS records in UI
          document.getElementById('dns-results').innerHTML = `
            <div class="dns-record">
              <div class="dns-label">SPF (host: @)</div>
              <pre class="dns-value">${j.spf.value}</pre>
            </div>
            <div class="dns-record">
              <div class="dns-label">DKIM (host: ${j.dkim.host})</div>
              <pre class="dns-value">${j.dkim.value}</pre>
            </div>
            <div style="margin-top:8px"><button id="verify-dns-btn" class="btn">Verify DNS</button></div>
          `;
          document.getElementById('verify-dns-btn').addEventListener('click', async () => {
            document.getElementById('verify-dns-btn').classList.add('btn-loading');
            try {
              const vres = await fetch('/api/tenant/domain/verify', {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'Authorization': `Bearer ${Auth.getToken()}`},
                body: JSON.stringify({ domain })
              });
              const vj = await vres.json();
              if (vj.verified) {
                toast('Domain verified', 'success');
                document.getElementById('custom-domain-status').textContent = 'Verified ✅';
              } else {
                toast('Verification incomplete; check DNS records and try again', 'error');
                document.getElementById('custom-domain-status').textContent = `SPF:${vj.spf_ok? 'OK':'NO'} DKIM:${vj.dkim_ok? 'OK':'NO'}`;
              }
            } catch (err) {
              toast(err.message || 'Verify failed', 'error');
            } finally {
              document.getElementById('verify-dns-btn').classList.remove('btn-loading');
            }
          });
        } catch (err) {
          toast(err.message || 'Generate DNS failed', 'error');
        } finally {
          btn.classList.remove('btn-loading'); btn.disabled = false;
        }
      });
    }

    // existing save logic continues unchanged...
    document.getElementById('instructions-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('instructions-save-btn');
      btn.classList.add('btn-loading'); btn.disabled = true;

      const payload = {};
      if (instrEl) payload.system_instructions = instrEl.value.trim();
      if (emailEl) payload.booking_email = emailEl.value.trim() || null;

      try {
        const updated = await api.tenant.updateBranding(payload);
        Auth.setTenant(updated);
        toast('Settings saved', 'success');
      } catch (err) {
        toast(err.message || 'Save failed', 'error');
      } finally {
        btn.classList.remove('btn-loading'); btn.disabled = false;
      }
    });
  }

  return { init, deleteDoc };
})();