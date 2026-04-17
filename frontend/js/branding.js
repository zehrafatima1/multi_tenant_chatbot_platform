/**
 * branding.js — Branding & live widget preview
 */

const Branding = (() => {

  const DEFAULTS = {
    bot_name:        'Assistant',
    primary_color:   '#6366f1',
    secondary_color: '#ffffff',
    welcome_message: 'Hi! How can I help you today?',
    placeholder_text:'Type your message…',
    bot_avatar_url:  '',
  };

  let state = { ...DEFAULTS };

  // ── Init ───────────────────────────────────────────────────────────
  function init() {
    const tenant = Auth.getTenant();
    if (tenant) {
      state = {
        bot_name:        tenant.bot_name        || DEFAULTS.bot_name,
        primary_color:   tenant.primary_color   || DEFAULTS.primary_color,
        secondary_color: tenant.secondary_color || DEFAULTS.secondary_color,
        welcome_message: tenant.welcome_message || DEFAULTS.welcome_message,
        placeholder_text:tenant.placeholder_text|| DEFAULTS.placeholder_text,
        bot_avatar_url:  tenant.bot_avatar_url  || '',
      };
    }

    populateForm();
    bindLivePreview();
    bindColorPickers();
    bindSaveForm();
  }

  // ── Populate form with current values ─────────────────────────────
  function populateForm() {
    setVal('brand-bot-name',        state.bot_name);
    setVal('brand-avatar-url',      state.bot_avatar_url);
    setVal('brand-welcome',         state.welcome_message);
    setVal('brand-placeholder',     state.placeholder_text);
    setColorSwatch('primary-swatch', 'primary-color-input', state.primary_color);
    setColorSwatch('secondary-swatch', 'secondary-color-input', state.secondary_color);
    renderPreview();
  }

  function setVal(id, val) {
    const el = document.getElementById(id);
    if (el) el.value = val;
  }

  // ── Color picker helpers ───────────────────────────────────────────
  function setColorSwatch(swatchId, inputId, color) {
    const swatch = document.getElementById(swatchId);
    const input  = document.getElementById(inputId);
    if (swatch) swatch.style.background = color;
    if (input)  input.value = color;
  }

  function bindColorPickers() {
    bindColorPicker('primary-color-input',   'primary-swatch',   'primary_color');
    bindColorPicker('secondary-color-input', 'secondary-swatch', 'secondary_color');
  }

  function bindColorPicker(inputId, swatchId, key) {
    const wrap  = document.getElementById(swatchId)?.closest('.color-picker-wrap');
    const input = document.getElementById(inputId);
    const swatch= document.getElementById(swatchId);
    if (!input || !swatch) return;

    // Click on swatch → open color picker
    wrap?.addEventListener('click', () => input.click());

    input.addEventListener('input', () => {
      swatch.style.background = input.value;
      state[key] = input.value;
      renderPreview();
    });
  }

  // ── Live preview binding ───────────────────────────────────────────
  function bindLivePreview() {
    [
      ['brand-bot-name',    'bot_name'],
      ['brand-welcome',     'welcome_message'],
      ['brand-placeholder', 'placeholder_text'],
      ['brand-avatar-url',  'bot_avatar_url'],
    ].forEach(([id, key]) => {
      document.getElementById(id)?.addEventListener('input', (e) => {
        state[key] = e.target.value;
        renderPreview();
      });
    });
  }

  // ── Live preview render ────────────────────────────────────────────
  function renderPreview() {
    const { bot_name, primary_color, secondary_color, welcome_message, placeholder_text } = state;

    // Header
    const header = document.getElementById('preview-header');
    if (header) header.style.background = primary_color;

    const nameEl = document.getElementById('preview-bot-name');
    if (nameEl) nameEl.textContent = bot_name;

    // Welcome bubble
    const welcome = document.getElementById('preview-welcome-msg');
    if (welcome) {
      welcome.textContent = welcome_message;
      welcome.style.background = `${primary_color}22`;
      welcome.style.color       = primary_color;
    }

    // Background
    const msgArea = document.getElementById('preview-messages');
    if (msgArea) msgArea.style.background = secondary_color;

    // Placeholder
    const ph = document.getElementById('preview-input');
    if (ph) ph.placeholder = placeholder_text;

    // Send button
    const sendBtn = document.getElementById('preview-send');
    if (sendBtn) sendBtn.style.background = primary_color;

    // User bubble color
    document.querySelectorAll('.preview-user-bubble').forEach(b => {
      b.style.background = primary_color;
    });
  }

  // ── Save form ──────────────────────────────────────────────────────
  function bindSaveForm() {
    document.getElementById('branding-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('branding-save-btn');
      btn.classList.add('btn-loading'); btn.disabled = true;

      try {
        const updated = await api.tenant.updateBranding({ ...state });
        Auth.setTenant(updated);
        toast('Branding saved ✓', 'success');
      } catch (err) {
        toast(err.message || 'Save failed', 'error');
      } finally {
        btn.classList.remove('btn-loading'); btn.disabled = false;
      }
    });
  }

  return { init };
})();
