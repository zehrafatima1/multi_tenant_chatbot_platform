/**
 * preview.js — Live chatbot test window (inside dashboard)
 */

const Preview = (() => {

  let sessionId = generateSessionId();
  let isThinking = false;

  function generateSessionId() {
    return 'prev-' + Math.random().toString(36).slice(2, 11);
  }

  function init() {
    const tenant = Auth.getTenant();
    applyTenantTheme(tenant);
    renderWelcome(tenant?.welcome_message || 'Hi! How can I help you today?');
    bindInput();
  }

  // ── Apply tenant colours to the preview chat ─────────────────────
  function applyTenantTheme(tenant) {
    if (!tenant) return;
    const header  = document.getElementById('preview-chat-header');
    const sendBtn = document.getElementById('preview-send-btn');
    const nameEl  = document.getElementById('preview-chat-name');

    if (header)  header.style.background = tenant.primary_color || '#6366f1';
    if (sendBtn) sendBtn.style.background = tenant.primary_color || '#6366f1';
    if (nameEl)  nameEl.textContent       = tenant.bot_name      || 'Assistant';
  }

  // ── Render welcome bubble ─────────────────────────────────────────
  function renderWelcome(msg) {
    const messages = document.getElementById('preview-messages');
    if (!messages) return;
    messages.innerHTML = '';
    appendBotMsg(msg);
  }

  // ── Input binding ─────────────────────────────────────────────────
  function bindInput() {
    const form  = document.getElementById('preview-chat-form');
    const input = document.getElementById('preview-chat-input');

    form?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text || isThinking) return;
      input.value = '';
      await sendMessage(text);
    });

    // Enter to send, Shift+Enter for newline
    input?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        form.requestSubmit();
      }
    });

    document.getElementById('preview-new-session')?.addEventListener('click', () => {
      sessionId = generateSessionId();
      renderWelcome(Auth.getTenant()?.welcome_message || 'Hi! How can I help you today?');
    });
  }

  // ── Send a message ────────────────────────────────────────────────
  async function sendMessage(text) {
    appendUserMsg(text);
    isThinking = true;

    const typingEl = appendTypingIndicator();
    try {
      const res = await api.chat.send(sessionId, text);
      typingEl.remove();
      appendBotMsg(res.message);
    } catch (err) {
      typingEl.remove();
      appendBotMsg('Sorry, something went wrong. Please try again.');
      toast(err.message, 'error');
    } finally {
      isThinking = false;
      scrollToBottom();
    }
  }

  // ── DOM helpers ───────────────────────────────────────────────────
  function appendUserMsg(text) {
    const tenant = Auth.getTenant();
    const color  = tenant?.primary_color || '#6366f1';
    appendMsg('user', text, color);
  }

  function appendBotMsg(text) {
    appendMsg('bot', text);
  }

  function appendMsg(role, text, bgColor) {
    const messages = document.getElementById('preview-messages');
    if (!messages) return;

    const div = document.createElement('div');
    div.className = `chat-msg ${role}`;
    if (role === 'user' && bgColor) div.style.background = bgColor;

    // Basic markdown: **bold**, `code`, newlines
    div.innerHTML = text
      .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/`(.+?)`/g, '<code>$1</code>')
      .replace(/\n/g, '<br>');

    messages.appendChild(div);
    scrollToBottom();
  }

  function appendTypingIndicator() {
    const messages = document.getElementById('preview-messages');
    const div = document.createElement('div');
    div.className = 'chat-msg bot';
    div.innerHTML = `<span style="letter-spacing:.2rem">
      <span style="animation:blink 1s infinite .0s">●</span>
      <span style="animation:blink 1s infinite .2s">●</span>
      <span style="animation:blink 1s infinite .4s">●</span>
    </span>`;

    // add blink keyframes once
    if (!document.getElementById('blink-style')) {
      const style = document.createElement('style');
      style.id = 'blink-style';
      style.textContent = `@keyframes blink{0%,100%{opacity:.2}50%{opacity:1}}`;
      document.head.appendChild(style);
    }

    messages.appendChild(div);
    scrollToBottom();
    return div;
  }

  function scrollToBottom() {
    const messages = document.getElementById('preview-messages');
    if (messages) messages.scrollTop = messages.scrollHeight;
  }

  return { init };
})();
