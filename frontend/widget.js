/**
 * MUNTQ-CaaS Embeddable Chat Widget
 * ─────────────────────────────────
 * Drop-in one-line embed for any website (WordPress, Shopify, raw HTML, etc.)
 *
 * Usage:
 *   <script src="https://yourserver.com/widget.js"
 *           data-tenant="your-org-slug"
 *           data-position="bottom-right"
 *           data-open="false">
 *   </script>
 *
 * All styles are injected via Shadow DOM — zero conflict with host page CSS.
 */

(function () {
  'use strict';

  // ── Read config from script tag ──────────────────────────────────
  const scriptEl   = document.currentScript || document.querySelector('script[data-tenant]');
  const TENANT     = scriptEl?.getAttribute('data-tenant') || '';
  const POSITION   = scriptEl?.getAttribute('data-position') || 'bottom-right';
  const AUTO_OPEN  = scriptEl?.getAttribute('data-open') === 'true';
  const API_BASE   = scriptEl?.src
    ? new URL(scriptEl.src).origin
    : window.location.origin;

  if (!TENANT) {
    console.warn('[muntq-widget] data-tenant is required. Widget not loaded.');
    return;
  }

  // ── Session ID (persisted in sessionStorage) ──────────────────────
  const SESSION_KEY = `muntq_session_${TENANT}`;
  let sessionId = sessionStorage.getItem(SESSION_KEY);
  if (!sessionId) {
    sessionId = 'w-' + Math.random().toString(36).slice(2, 11);
    sessionStorage.setItem(SESSION_KEY, sessionId);
  }

  // ── Tenant config (fetched async) ─────────────────────────────────
  let tenantConfig = {
    bot_name:        'Assistant',
    primary_color:   '#6366f1',
    secondary_color: '#ffffff',
    welcome_message: 'Hi! How can I help you today?',
    placeholder_text:'Type your message…',
  };

  // ── State ─────────────────────────────────────────────────────────
  let isOpen     = false;
  let isThinking = false;
  let messages   = [];   // { role, content }

  // ── Inject styles via Shadow DOM ──────────────────────────────────
  const host = document.createElement('div');
  host.id = 'muntq-widget-host';
  host.style.cssText = `
    position: fixed;
    ${POSITION === 'bottom-left' ? 'left:20px' : 'right:20px'};
    bottom: 20px;
    z-index: 2147483647;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  `;
  document.body.appendChild(host);

  const shadow = host.attachShadow({ mode: 'open' });

  const style = document.createElement('style');
  style.textContent = `
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    /* ── Launcher button ── */
    #launcher {
      width: 56px; height: 56px;
      border-radius: 50%;
      background: var(--primary, #6366f1);
      border: none;
      cursor: pointer;
      display: flex; align-items: center; justify-content: center;
      font-size: 1.5rem;
      box-shadow: 0 4px 20px rgba(0,0,0,.25);
      transition: transform .2s, box-shadow .2s;
      margin-left: auto;
    }
    #launcher:hover { transform: scale(1.08); box-shadow: 0 6px 28px rgba(0,0,0,.3); }

    /* ── Chat panel ── */
    #chat-panel {
      width: 360px;
      max-height: 560px;
      border-radius: 16px;
      overflow: hidden;
      display: flex; flex-direction: column;
      box-shadow: 0 8px 40px rgba(0,0,0,.18);
      background: #fff;
      margin-bottom: 12px;
      transform-origin: bottom right;
      transition: transform .25s cubic-bezier(.34,1.56,.64,1), opacity .2s ease;
    }
    #chat-panel.hidden {
      transform: scale(.85) translateY(20px);
      opacity: 0;
      pointer-events: none;
    }

    /* ── Header ── */
    #chat-header {
      background: var(--primary, #6366f1);
      padding: .9rem 1.1rem;
      display: flex; align-items: center; gap: .7rem;
      flex-shrink: 0;
    }
    .h-avatar {
      width: 34px; height: 34px; border-radius: 50%;
      background: rgba(255,255,255,.22);
      display: flex; align-items: center; justify-content: center;
      font-size: 1rem;
    }
    .h-name   { font-weight: 700; color: #fff; font-size: .9rem; }
    .h-status { font-size: .68rem; color: rgba(255,255,255,.7); display: flex; align-items: center; gap: .3rem; }
    .h-dot    { width: 7px; height: 7px; border-radius: 50%; background: #4ade80; }
    .h-close  {
      margin-left: auto; background: rgba(255,255,255,.15); border: none;
      color: #fff; border-radius: 6px; padding: .25rem .5rem;
      cursor: pointer; font-size: .85rem; transition: background .15s;
    }
    .h-close:hover { background: rgba(255,255,255,.25); }

    /* ── Messages ── */
    #messages {
      flex: 1;
      overflow-y: auto;
      padding: .9rem 1rem;
      display: flex; flex-direction: column;
      gap: .5rem;
      background: var(--bg, #fff);
    }

    .msg {
      max-width: 80%;
      padding: .6rem .85rem;
      border-radius: 14px;
      font-size: .85rem;
      line-height: 1.5;
      word-break: break-word;
    }
    .msg.bot  { background: #f1f5f9; color: #1e293b; align-self: flex-start; border-bottom-left-radius: 3px; }
    .msg.user { background: var(--primary, #6366f1); color: #fff; align-self: flex-end; border-bottom-right-radius: 3px; }

    .typing-dots span {
      display: inline-block;
      animation: blink 1.2s infinite;
      font-size: 1rem;
      line-height: 1;
    }
    .typing-dots span:nth-child(2) { animation-delay: .2s; }
    .typing-dots span:nth-child(3) { animation-delay: .4s; }
    @keyframes blink { 0%,100%{opacity:.2} 50%{opacity:1} }

    /* ── Powered by ── */
    #powered-by {
      text-align: center;
      font-size: .65rem;
      color: #94a3b8;
      padding: .3rem;
      background: #f8fafc;
      border-top: 1px solid #e2e8f0;
      flex-shrink: 0;
    }
    #powered-by a { color: #6366f1; text-decoration: none; }

    /* ── Input bar ── */
    #input-bar {
      display: flex; gap: .45rem;
      padding: .65rem .8rem;
      border-top: 1px solid #e2e8f0;
      background: #f8fafc;
      flex-shrink: 0;
    }
    #msg-input {
      flex: 1;
      padding: .55rem .8rem;
      border: 1.5px solid #e2e8f0;
      border-radius: 999px;
      font-size: .85rem;
      outline: none;
      background: #fff;
      transition: border-color .15s;
      font-family: inherit;
    }
    #msg-input:focus { border-color: var(--primary, #6366f1); }
    #send-btn {
      width: 34px; height: 34px;
      border-radius: 50%; border: none;
      background: var(--primary, #6366f1);
      color: #fff; font-size: .85rem;
      cursor: pointer; flex-shrink: 0;
      display: flex; align-items: center; justify-content: center;
      transition: transform .15s, opacity .15s;
    }
    #send-btn:hover { transform: scale(1.08); }
    #send-btn:disabled { opacity: .5; cursor: not-allowed; transform: none; }

    /* ── Scrollbar ── */
    #messages::-webkit-scrollbar { width: 4px; }
    #messages::-webkit-scrollbar-track { background: transparent; }
    #messages::-webkit-scrollbar-thumb { background: #e2e8f0; border-radius: 2px; }
  `;
  shadow.appendChild(style);

  // ── HTML structure ─────────────────────────────────────────────────
  const wrapper = document.createElement('div');
  wrapper.innerHTML = `
    <div id="chat-panel" class="hidden">
      <div id="chat-header">
        <div class="h-avatar">🤖</div>
        <div>
          <div class="h-name" id="bot-name">Assistant</div>
          <div class="h-status"><div class="h-dot"></div> Online</div>
        </div>
        <button class="h-close" id="close-btn" aria-label="Close chat">✕</button>
      </div>

      <div id="messages"></div>

      <div id="powered-by">
        Powered by <a href="https://muntq.com" target="_blank">MUNTQ CaaS</a>
      </div>

      <form id="input-bar">
        <input type="text" id="msg-input" autocomplete="off" />
        <button type="submit" id="send-btn" aria-label="Send">➤</button>
      </form>
    </div>

    <button id="launcher" aria-label="Open chat">💬</button>
  `;
  shadow.appendChild(wrapper);

  // ── DOM refs ───────────────────────────────────────────────────────
  const panel     = shadow.getElementById('chat-panel');
  const launcher  = shadow.getElementById('launcher');
  const closeBtn  = shadow.getElementById('close-btn');
  const msgArea   = shadow.getElementById('messages');
  const inputForm = shadow.getElementById('input-bar');
  const msgInput  = shadow.getElementById('msg-input');
  const sendBtn   = shadow.getElementById('send-btn');
  const botName   = shadow.getElementById('bot-name');
  const header    = shadow.getElementById('chat-header');

  // ── Apply CSS variables ────────────────────────────────────────────
  function applyTheme(cfg) {
    host.style.setProperty('--primary', cfg.primary_color);
    shadow.host.style.setProperty('--bg', cfg.secondary_color);

    if (header)   header.style.background = cfg.primary_color;
    if (launcher) launcher.style.background = cfg.primary_color;
    if (botName)  botName.textContent = cfg.bot_name;
    if (msgInput) msgInput.placeholder = cfg.placeholder_text;
  }

  // ── Fetch tenant config + render welcome ──────────────────────────
  async function loadTenantConfig() {
    try {
      const res = await fetch(`${API_BASE}/api/widget/config/${TENANT}`);
      if (res.ok) {
        tenantConfig = await res.json();
        applyTheme(tenantConfig);
      }
    } catch { /* use defaults */ }

    if (!messages.length) {
      appendMsg('bot', tenantConfig.welcome_message);
    }
  }

  // ── Open / close ──────────────────────────────────────────────────
  function open() {
    isOpen = true;
    panel.classList.remove('hidden');
    launcher.innerHTML = '✕';
    msgInput.focus();
    scrollBottom();
  }

  function close() {
    isOpen = false;
    panel.classList.add('hidden');
    launcher.innerHTML = '💬';
  }

  launcher.addEventListener('click', () => isOpen ? close() : open());
  closeBtn.addEventListener('click', close);

  if (AUTO_OPEN) setTimeout(open, 600);

  // ── Send message ──────────────────────────────────────────────────
  inputForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = msgInput.value.trim();
    if (!text || isThinking) return;
    msgInput.value = '';
    await sendMessage(text);
  });

  async function sendMessage(text) {
    appendMsg('user', text);
    isThinking = true;
    sendBtn.disabled = true;

    const typingEl = appendTyping();
    try {
      const res = await fetch(`${API_BASE}/api/widget/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          message:    text,
          tenant_id:  TENANT,   // tenant slug, not UUID
        }),
      });

      typingEl.remove();

      if (!res.ok) {
        appendMsg('bot', "Sorry, I'm having trouble right now. Please try again shortly.");
      } else {
        const data = await res.json();
        appendMsg('bot', data.message);
      }
    } catch {
      typingEl.remove();
      appendMsg('bot', "I'm offline right now. Please try again later.");
    } finally {
      isThinking = false;
      sendBtn.disabled = false;
      msgInput.focus();
    }
  }

  // ── DOM helpers ───────────────────────────────────────────────────
  function appendMsg(role, text) {
    messages.push({ role, content: text });
    const div = document.createElement('div');
    div.className = `msg ${role}`;
    div.innerHTML = sanitize(text)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\n/g, '<br>');
    msgArea.appendChild(div);
    scrollBottom();
    return div;
  }

  function appendTyping() {
    const div = document.createElement('div');
    div.className = 'msg bot';
    div.innerHTML = `<span class="typing-dots">
      <span>●</span><span>●</span><span>●</span>
    </span>`;
    msgArea.appendChild(div);
    scrollBottom();
    return div;
  }

  function scrollBottom() {
    msgArea.scrollTop = msgArea.scrollHeight;
  }

  function sanitize(str) {
    return String(str)
      .replace(/&/g,'&amp;')
      .replace(/</g,'&lt;')
      .replace(/>/g,'&gt;')
      .replace(/"/g,'&quot;');
  }

  // ── Boot ──────────────────────────────────────────────────────────
  loadTenantConfig();

})();
