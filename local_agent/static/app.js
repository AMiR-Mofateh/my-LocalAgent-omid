/* =========================================================================
   Omid (امید) — front-end (no build step, works fully offline)
   ========================================================================= */
'use strict';

/* ------------------------------------------------------------- helpers */
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const ICONS = {
  plus: '<path d="M5 12h14M12 5v14"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  send: '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
  paperclip: '<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
  brain: '<path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z"/><path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z"/><path d="M15 13a4.5 4.5 0 0 1-3-4 4.5 4.5 0 0 1-3 4M12 5v13"/>',
  sparkles: '<path d="M9.94 15.5A2 2 0 0 0 8.5 14.06l-6.14-1.58a.5.5 0 0 1 0-.96L8.5 9.94A2 2 0 0 0 9.94 8.5l1.58-6.14a.5.5 0 0 1 .96 0l1.58 6.14a2 2 0 0 0 1.44 1.44l6.14 1.58a.5.5 0 0 1 0 .96l-6.14 1.58a2 2 0 0 0-1.44 1.44l-1.58 6.14a.5.5 0 0 1-.96 0z"/>',
  book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
  cards: '<rect x="3" y="7" width="14" height="14" rx="2"/><path d="M7 3h12a2 2 0 0 1 2 2v12"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20M2 12h20"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  file: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
  folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  calculator: '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01M16 18h.01M8 10h.01M12 10h.01M16 10h.01"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  save: '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7M7 3v4a1 1 0 0 0 1 1h7"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  copy: '<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  volume: '<path d="M11 5 6 9H2v6h4l5 4V5z"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
  trash: '<path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
  cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
  image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.09-3.09a2 2 0 0 0-2.82 0L6 21"/>',
  subtitles: '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M7 15h4M15 15h2M7 11h2M13 11h4"/>',
  library: '<path d="m16 6 4 14M12 6v14M8 8v12M4 4v16"/>',
  pin: '<path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
  edit: '<path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  zap: '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
  code: '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
  languages: '<path d="m5 8 6 6M4 14l6-6 2-3M2 5h12M7 2h1M22 22l-5-10-5 10M14 18h6"/>',
  cap: '<path d="M22 10 12 5 2 10l10 5 10-5Z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
  shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
  external: '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  play: '<path d="m6 3 14 9-14 9V3z"/>',
  mic: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v3"/>',
  eye: '<path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0"/><circle cx="12" cy="12" r="3"/>',
};
const MODE_ICONS = { assistant: 'sparkles', study: 'cap', english: 'languages', writer: 'edit', coder: 'code' };

function icon(name, cls = '') {
  return `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ICONS.wrench}</svg>`;
}
function hydrateIcons(root = document) {
  $$('i[data-icon]', root).forEach((el) => { el.outerHTML = icon(el.dataset.icon); });
}
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmtBytes(bytes) {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / 1024 ** i).toFixed(i >= 3 ? 1 : 0)} ${units[i]}`;
}
function timeAgo(ts) {
  const s = Date.now() / 1000 - ts;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(ts * 1000).toLocaleDateString();
}
function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}
async function api(path, options = {}) {
  const init = { ...options, headers: { ...(options.body && !(options.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...(options.headers || {}) } };
  if (init.body && typeof init.body === 'object' && !(init.body instanceof FormData)) init.body = JSON.stringify(init.body);
  const response = await fetch(path, init);
  if (!response.ok) {
    let detail = response.statusText;
    try { detail = (await response.json()).detail || detail; } catch { /* ignore */ }
    throw new Error(detail);
  }
  const type = response.headers.get('content-type') || '';
  return type.includes('json') ? response.json() : response.text();
}
function toast(message, kind = '') {
  const el = document.createElement('div');
  el.className = `toast ${kind}`;
  el.textContent = message;
  $('#toasts').appendChild(el);
  setTimeout(() => el.remove(), 3800);
}
async function readNdjson(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, index).trim();
      buffer = buffer.slice(index + 1);
      if (line) onEvent(JSON.parse(line));
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer));
}

/* --------------------------------------------------------------- state */
const state = {
  meta: { modes: [], tools: [] },
  settings: {},
  models: [],
  status: null,
  conversations: [],
  conversationId: null,
  mode: localStorage.getItem('mode') || 'assistant',
  think: localStorage.getItem('think') === '1',
  fast: localStorage.getItem('fast') === '1',
  attachments: [],
  running: null,
  panel: null,
};
const toolInfo = (name) => state.meta.tools.find((t) => t.name === name) || { label: name, icon: 'wrench' };
const currentModel = () => (state.fast ? state.settings.fast_model : state.settings.chat_model);

/* ------------------------------------------------------------ markdown */
marked.use({ gfm: true, breaks: true });
DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  if (node.tagName === 'A' && node.getAttribute('href')) {
    node.setAttribute('target', '_blank');
    node.setAttribute('rel', 'noopener noreferrer');
  }
});

function renderTex(tex, displayMode) {
  try {
    return katex.renderToString(tex, { displayMode, throwOnError: false, output: 'html' });
  } catch {
    return esc(tex);
  }
}

function renderMarkdown(source) {
  const codes = [];
  const math = [];
  const keep = (html) => `@@M${math.push(html) - 1}@@`;
  let text = source.replace(/(```[\s\S]*?(?:```|$)|`[^`\n]+`)/g, (m) => `@@C${codes.push(m) - 1}@@`);
  text = text.replace(/\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]/g, (m, a, b) => `\n\n${keep(renderTex(a ?? b, true))}\n\n`);
  text = text.replace(/\\\(([\s\S]+?)\\\)/g, (m, a) => keep(renderTex(a, false)));
  text = text.replace(/(^|[^\\$\w])\$(?!\s)([^$\n]+?)(?<!\s)\$(?![\w$])/g, (m, pre, a) => pre + keep(renderTex(a, false)));
  text = text.replace(/@@C(\d+)@@/g, (m, i) => codes[Number(i)]);
  let html = DOMPurify.sanitize(marked.parse(text));
  html = html.replace(/@@M(\d+)@@/g, (m, i) => math[Number(i)]);
  return html;
}

function enhanceMarkdown(root) {
  $$('pre > code', root).forEach((code) => {
    const pre = code.parentElement;
    if (pre.parentElement.classList.contains('codeblock')) return;
    const language = (code.className.match(/language-([\w+#-]+)/) || [])[1] || 'text';
    const wrap = document.createElement('div');
    wrap.className = 'codeblock';
    wrap.innerHTML = `<div class="code-head"><span>${esc(language)}</span><button>${icon('copy')}Copy</button></div>`;
    pre.replaceWith(wrap);
    wrap.appendChild(pre);
    wrap.querySelector('button').onclick = async () => {
      await navigator.clipboard.writeText(code.textContent);
      toast('Code copied', 'ok');
    };
    try { if (window.hljs && language !== 'text') hljs.highlightElement(code); } catch { /* unknown language */ }
  });
}

/* ------------------------------------------------------------- chat UI */
const chatEl = () => $('#chat');
function nearBottom() {
  const el = chatEl();
  return el.scrollHeight - el.scrollTop - el.clientHeight < 160;
}
function scrollToBottom(force = false) {
  if (force || nearBottom()) chatEl().scrollTop = chatEl().scrollHeight;
}
function showWelcome(show) {
  $('#welcome').classList.toggle('hidden', !show);
}

function addUserMessage(text, images = []) {
  const el = document.createElement('div');
  el.className = 'msg user';
  const imgs = images.length ? `<div class="imgs">${images.map((src) => `<img src="${esc(src)}" alt="attachment"/>`).join('')}</div>` : '';
  el.innerHTML = `<div class="bubble" dir="auto">${imgs}${esc(text)}</div>`;
  $('#messages').appendChild(el);
  scrollToBottom(true);
  return el;
}

function argsSummary(args) {
  const values = Object.values(args || {}).map((v) => (typeof v === 'string' ? v : JSON.stringify(v)));
  return values.join(' · ').replace(/\s+/g, ' ').slice(0, 140);
}

class AssistantTurn {
  constructor() {
    this.el = document.createElement('div');
    this.el.className = 'msg assistant';
    this.el.innerHTML = `<div class="avatar"><div class="orb tiny"></div></div>
      <div class="body"><div class="blocks"></div>
      <div class="msg-actions">
        <button data-act="copy" title="Copy">${icon('copy')}</button>
        <button data-act="speak" title="Read aloud">${icon('volume')}</button>
        <button data-act="regen" title="Regenerate">${icon('refresh')}</button>
        <span class="stats"></span>
      </div></div>`;
    this.blocks = $('.blocks', this.el);
    this.text = null;
    this.textBuffer = '';
    this.thinking = null;
    this.thinkStart = 0;
    this.cards = new Map();
    this.renderPending = false;
    $('#messages').appendChild(this.el);
    this.el.querySelector('[data-act=copy]').onclick = () => {
      navigator.clipboard.writeText(this.plainText());
      toast('Copied', 'ok');
    };
    this.el.querySelector('[data-act=speak]').onclick = () => speak(this.plainText());
    this.el.querySelector('[data-act=regen]').onclick = () => regenerate(this);
  }

  plainText() {
    return $$('.md', this.blocks).map((md) => md.innerText).join('\n\n').trim();
  }

  setBusy(busy) {
    $('.orb', this.el).classList.toggle('busy', busy);
    if (!busy && this.text) this.text.classList.remove('cursor');
  }

  appendThinking(delta, done = false) {
    if (!this.thinking) {
      this.thinking = document.createElement('details');
      this.thinking.className = 'thinking';
      this.thinking.innerHTML = `<summary>${icon('brain')}<span class="label shimmer">Thinking…</span></summary><div class="content" dir="auto"></div>`;
      this.blocks.appendChild(this.thinking);
      this.thinkStart = performance.now();
      this.text = null;
    }
    $('.content', this.thinking).textContent += delta;
    if (done) this.closeThinking();
    scrollToBottom();
  }

  closeThinking() {
    if (!this.thinking || this.thinking.dataset.closed) return;
    const seconds = this.thinkStart ? ((performance.now() - this.thinkStart) / 1000).toFixed(1) : null;
    const label = $('.label', this.thinking);
    label.classList.remove('shimmer');
    label.textContent = seconds && !this.restored ? `Thought for ${seconds}s` : 'Reasoning';
    this.thinking.dataset.closed = '1';
  }

  appendToken(delta) {
    if (this.thinking) this.closeThinking();
    if (!this.text) {
      this.text = document.createElement('div');
      this.text.className = 'md cursor';
      this.text.setAttribute('dir', 'auto');
      this.blocks.appendChild(this.text);
      this.textBuffer = '';
    }
    this.textBuffer += delta;
    this.scheduleRender();
  }

  scheduleRender() {
    if (this.renderPending) return;
    this.renderPending = true;
    requestAnimationFrame(() => {
      this.renderPending = false;
      if (!this.text) return;
      const stick = nearBottom();
      this.text.innerHTML = renderMarkdown(this.textBuffer);
      enhanceMarkdown(this.text);
      if (stick) scrollToBottom(true);
    });
  }

  addText(markdown) {
    this.text = null;
    this.appendToken(markdown);
    this.text.innerHTML = renderMarkdown(this.textBuffer);
    enhanceMarkdown(this.text);
    this.text.classList.remove('cursor');
    this.text = null;
  }

  addTool(event) {
    if (this.thinking) this.closeThinking();
    if (this.text) this.text.classList.remove('cursor');
    this.text = null;
    this.thinking = null;
    const info = toolInfo(event.name);
    const card = document.createElement('div');
    card.className = 'tool';
    card.innerHTML = `<div class="tool-head">
        <span class="t-ico">${icon(event.icon || info.icon || 'wrench')}</span>
        <span class="t-label">${esc(event.label || info.label || event.name)}</span>
        <span class="t-args" dir="auto">${esc(argsSummary(event.args))}</span>
        <span class="t-status"><span class="spinner"></span></span>
      </div>
      <div class="tool-extra"></div>
      <div class="tool-body"><pre></pre></div>`;
    $('.tool-head', card).onclick = () => card.classList.toggle('open');
    $('pre', card).textContent = `${event.name}(${JSON.stringify(event.args || {}, null, 2)})`;
    this.blocks.appendChild(card);
    this.cards.set(event.id, card);
    scrollToBottom();
    return card;
  }

  approval(event) {
    const card = this.cards.get(event.id);
    if (!card) return;
    card.classList.add('approval', 'open');
    const code = event.args.code || event.args.content || '';
    const box = document.createElement('div');
    box.className = 'approval-box';
    box.innerHTML = `<p>${icon('shield')} <b>${esc(toolInfo(event.name).label)}</b> needs your permission${event.args.path ? ` → <code>${esc(event.args.path)}</code>` : ''}.</p>
      ${code ? `<div class="codeblock"><div class="code-head"><span>${event.name === 'run_python' ? 'python' : 'content'}</span></div><pre><code class="${event.name === 'run_python' ? 'language-python' : ''}"></code></pre></div>` : ''}
      <div class="approval-actions">
        <button class="btn primary" data-a="yes">${icon('check')}Allow</button>
        <button class="btn danger" data-a="no">${icon('x')}Deny</button>
        <button class="btn small" data-a="always" title="Stop asking (can be changed in Settings)">Always allow</button>
      </div>`;
    if (code) {
      const codeEl = $('code', box);
      codeEl.textContent = code;
      try { if (event.name === 'run_python') hljs.highlightElement(codeEl); } catch { /* ignore */ }
    }
    $('.tool-body', card).before(box);
    const answer = async (approve, always = false) => {
      box.remove();
      card.classList.remove('approval');
      if (always) {
        state.settings = await api('/api/settings', { method: 'PUT', body: { auto_approve: true } });
        toast('Actions will no longer ask for approval', 'ok');
      }
      await api(`/api/approvals/${event.id}`, { method: 'POST', body: { approve } });
    };
    $('[data-a=yes]', box).onclick = () => answer(true);
    $('[data-a=no]', box).onclick = () => answer(false);
    $('[data-a=always]', box).onclick = () => answer(true, true);
    scrollToBottom(true);
  }

  toolResult(event) {
    const card = this.cards.get(event.id);
    if (!card) return;
    const display = event.display || {};
    const ms = display.ms != null ? `${display.ms < 1000 ? display.ms + ' ms' : (display.ms / 1000).toFixed(1) + ' s'}` : '';
    $('.t-status', card).innerHTML = display.declined
      ? '<span class="t-bad">declined</span>'
      : `${ms ? `<span>${ms}</span>` : ''}${event.ok ? icon('check', 't-ok') : icon('x', 't-bad')}`;
    const pre = $('pre', card);
    pre.textContent += `\n\n→ ${event.preview || ''}`;
    const extra = $('.tool-extra', card);
    if (display.kind === 'sources') {
      extra.innerHTML = display.items.map((s) => `<a class="source" href="#" data-path="${esc(s.path)}" title="${esc(s.snippet)}">${icon('file')}<span>${esc(s.name)} · p.${s.page}</span></a>`).join('');
      $$('a', extra).forEach((a) => { a.onclick = (e) => { e.preventDefault(); openLocal(a.dataset.path); }; });
    } else if (display.kind === 'links') {
      extra.innerHTML = display.items.slice(0, 8).map((l) => `<a class="source" href="${esc(l.url)}" target="_blank" rel="noopener">${icon('globe')}<span>${esc(l.title || l.url)}</span></a>`).join('');
    } else if (display.kind === 'code' && display.images?.length) {
      extra.innerHTML = display.images.map((src) => `<a href="${esc(src)}" target="_blank"><img class="plot" src="${esc(src)}" alt="plot"/></a>`).join('');
    } else if (display.kind === 'flashcards') {
      extra.innerHTML = `<button class="btn small">${icon('cards')}Review “${esc(display.deck)}”</button>`;
      $('button', extra).onclick = () => openPanel('flashcards', { deck: display.deck });
      refreshBadges();
    } else if (display.kind === 'tasks') {
      extra.innerHTML = `<button class="btn small">${icon('calendar')}Open planner</button>`;
      $('button', extra).onclick = () => openPanel('planner');
      refreshBadges();
    } else if (display.kind === 'translate') {
      extra.innerHTML = `<button class="btn small">${icon('languages')}Follow progress</button>`;
      $('button', extra).onclick = () => openPanel('translate');
      refreshBadges();
    } else if (display.kind === 'file') {
      extra.innerHTML = `<a class="source" href="#">${icon('file')}<span>${esc(display.path)}</span></a>`;
      $('a', extra).onclick = (e) => { e.preventDefault(); openLocal(display.path); };
    }
    if (state.panel && ['tasks', 'flashcards', 'memory'].includes(display.kind)) renderPanel();
  }

  notice(message) {
    const el = document.createElement('div');
    el.className = 'notice';
    el.textContent = message;
    this.blocks.appendChild(el);
  }

  error(message) {
    const el = document.createElement('div');
    el.className = 'error-box';
    el.textContent = message;
    this.blocks.appendChild(el);
    scrollToBottom(true);
  }

  finish(stats) {
    if (this.thinking) this.closeThinking();
    if (this.text) {
      this.text.innerHTML = renderMarkdown(this.textBuffer);
      enhanceMarkdown(this.text);
      this.text.classList.remove('cursor');
    }
    if (stats) {
      const parts = [stats.model];
      if (stats.tokens_per_second) parts.push(`${stats.tokens_per_second} tok/s`);
      if (stats.total_seconds != null) parts.push(`${stats.total_seconds}s`);
      if (stats.cancelled) parts.push('stopped');
      $('.stats', this.el).textContent = parts.filter(Boolean).join(' · ');
    }
    $('.msg-actions', this.el).classList.add('show');
  }
}

function speak(text) {
  if (!('speechSynthesis' in window)) return toast('Speech is not supported in this browser', 'bad');
  if (speechSynthesis.speaking) { speechSynthesis.cancel(); return; }
  const clean = text.replace(/[#*_`>|]/g, ' ').replace(/\s+/g, ' ').slice(0, 4000);
  const utterance = new SpeechSynthesisUtterance(clean);
  utterance.lang = /[\u0600-\u06FF]/.test(clean) ? 'fa-IR' : 'en-US';
  const voice = speechSynthesis.getVoices().find((v) => v.lang.startsWith(utterance.lang.slice(0, 2)));
  if (voice) utterance.voice = voice;
  speechSynthesis.speak(utterance);
}

async function openLocal(path) {
  try {
    await api('/api/open', { method: 'POST', body: { path } });
  } catch (error) {
    toast(error.message, 'bad');
  }
}

/* ---------------------------------------------------------- history */
function renderHistory(rows) {
  $('#messages').innerHTML = '';
  let turn = null;
  const pending = [];
  for (const row of rows) {
    if (row.role === 'user') {
      if (turn) turn.finish(turn.stats);
      turn = null;
      addUserMessage(row.content, (row.images || []).map((name) => `/images/${name}`));
    } else if (row.role === 'assistant') {
      if (!turn) { turn = new AssistantTurn(); turn.restored = true; }
      if (row.thinking) { turn.thinking = null; turn.appendThinking(row.thinking, true); }
      if (row.content) turn.addText(row.content);
      for (const call of row.tool_calls || []) {
        const id = `h${Math.random().toString(36).slice(2, 9)}`;
        turn.addTool({ id, name: call.function.name, args: call.function.arguments });
        pending.push(id);
      }
      if (row.meta?.stats) turn.stats = row.meta.stats;
    } else if (row.role === 'tool' && turn) {
      const id = pending.shift();
      turn.toolResult({ id, name: row.tool_name, ok: !row.content.startsWith('Error'), preview: row.content, display: row.meta?.display });
    }
  }
  if (turn) turn.finish(turn.stats);
  showWelcome(rows.length === 0);
  scrollToBottom(true);
}

/* --------------------------------------------------------- conversations */
async function loadConversations() {
  state.conversations = await api(`/api/conversations?q=${encodeURIComponent($('#search').value.trim())}`);
  renderConversations();
}

function renderConversations() {
  const nav = $('#conversations');
  if (!state.conversations.length) {
    nav.innerHTML = `<div class="conv-empty">${$('#search').value ? 'No matching chats' : 'No chats yet — say hi! 👋'}</div>`;
    return;
  }
  const groups = { Pinned: [], Today: [], 'Previous 7 days': [], Older: [] };
  const now = Date.now() / 1000;
  const startOfDay = new Date().setHours(0, 0, 0, 0) / 1000;
  for (const c of state.conversations) {
    if (c.pinned) groups.Pinned.push(c);
    else if (c.updated_at >= startOfDay) groups.Today.push(c);
    else if (now - c.updated_at < 7 * 86400) groups['Previous 7 days'].push(c);
    else groups.Older.push(c);
  }
  nav.innerHTML = Object.entries(groups).filter(([, list]) => list.length).map(([name, list]) => `
    <div class="conv-group">${name}</div>
    ${list.map((c) => `<div class="conv ${c.id === state.conversationId ? 'active' : ''}" data-id="${c.id}">
        <span class="mode-ico">${icon(MODE_ICONS[c.mode] || 'sparkles')}</span>
        <span class="title" dir="auto">${esc(c.title)}</span>
        <span class="actions">
          <button data-a="pin" title="${c.pinned ? 'Unpin' : 'Pin'}">${icon('pin')}</button>
          <button data-a="rename" title="Rename">${icon('edit')}</button>
          <button data-a="delete" title="Delete">${icon('trash')}</button>
        </span></div>`).join('')}`).join('');
  $$('.conv', nav).forEach((el) => {
    el.onclick = (event) => {
      const action = event.target.closest('button')?.dataset.a;
      const id = el.dataset.id;
      const conversation = state.conversations.find((c) => c.id === id);
      if (action === 'delete') {
        if (confirm(`Delete “${conversation.title}”?`)) {
          api(`/api/conversations/${id}`, { method: 'DELETE' }).then(() => {
            if (id === state.conversationId) newChat();
            loadConversations();
          });
        }
      } else if (action === 'rename') {
        const title = prompt('Rename chat', conversation.title);
        if (title) api(`/api/conversations/${id}`, { method: 'PATCH', body: { title } }).then(loadConversations);
      } else if (action === 'pin') {
        api(`/api/conversations/${id}`, { method: 'PATCH', body: { pinned: conversation.pinned ? 0 : 1 } }).then(loadConversations);
      } else {
        openConversation(id);
      }
    };
  });
}

async function openConversation(id) {
  if (state.running) return toast('Wait for the current answer to finish (or stop it).');
  try {
    const data = await api(`/api/conversations/${id}`);
    state.conversationId = id;
    history.replaceState(null, '', `#${id}`);
    if (data.conversation.mode && data.conversation.mode !== state.mode) setMode(data.conversation.mode, false);
    renderHistory(data.messages);
    renderConversations();
    $('#sidebar').classList.remove('open');
  } catch {
    newChat();
  }
}

function newChat() {
  if (state.running) return;
  state.conversationId = null;
  history.replaceState(null, '', '#');
  $('#messages').innerHTML = '';
  showWelcome(true);
  renderConversations();
  $('#input').focus();
  $('#sidebar').classList.remove('open');
}

/* --------------------------------------------------------------- sending */
function setSending(running) {
  const button = $('#send-btn');
  button.classList.toggle('stop', running);
  button.innerHTML = icon(running ? 'stop' : 'send');
  button.title = running ? 'Stop' : 'Send (Enter)';
}

async function send(textOverride = null, { regenerate = false } = {}) {
  if (state.running) return;
  const input = $('#input');
  const text = textOverride ?? input.value.trim();
  const images = state.attachments.filter((a) => a.kind === 'image');
  const docs = state.attachments.filter((a) => a.kind === 'doc');
  if (!regenerate && !text && !images.length && !docs.length) return;

  if (docs.length) {
    await uploadDocuments(docs.map((d) => d.file));
    if (!text && !images.length) { clearAttachments(); return; }
  }
  showWelcome(false);
  if (!regenerate) addUserMessage(text, images.map((i) => i.dataUrl));
  input.value = '';
  autosize();
  clearAttachments();

  const turn = new AssistantTurn();
  turn.setBusy(true);
  const controller = new AbortController();
  state.running = { controller, runId: null, turn };
  setSending(true);
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        conversation_id: state.conversationId,
        message: text || '',
        images: images.map((i) => i.dataUrl),
        mode: state.mode,
        model: currentModel(),
        think: state.think,
        regenerate,
      }),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(await response.text());
    await readNdjson(response, (event) => handleEvent(event, turn));
  } catch (error) {
    if (error.name !== 'AbortError') turn.error(error.message);
  } finally {
    turn.setBusy(false);
    state.running = null;
    setSending(false);
    loadConversations();
  }
}

function handleEvent(event, turn) {
  switch (event.type) {
    case 'start':
      state.conversationId = event.conversation_id;
      if (state.running) state.running.runId = event.run_id;
      history.replaceState(null, '', `#${event.conversation_id}`);
      break;
    case 'thinking': turn.appendThinking(event.delta); break;
    case 'token': turn.appendToken(event.delta); break;
    case 'tool_call': turn.addTool(event); break;
    case 'approval': turn.approval(event); break;
    case 'tool_result': turn.toolResult(event); break;
    case 'notice': turn.notice(event.message); break;
    case 'error': turn.error(event.message); break;
    case 'title': loadConversations(); break;
    case 'done': turn.finish(event.stats); break;
    default: break;
  }
}

async function stop() {
  const run = state.running;
  if (!run) return;
  if (run.runId) {
    await api(`/api/runs/${run.runId}/stop`, { method: 'POST' }).catch(() => run.controller.abort());
  } else {
    run.controller.abort();
  }
}

async function regenerate(turn) {
  if (state.running) return;
  const all = $$('#messages .msg');
  if (all[all.length - 1] !== turn.el) return toast('Only the last answer can be regenerated');
  turn.el.remove();
  await send('', { regenerate: true });
}

/* -------------------------------------------------------------- composer */
function autosize() {
  const input = $('#input');
  input.style.height = 'auto';
  input.style.height = `${Math.min(input.scrollHeight, 220)}px`;
}

const SLASH = [
  { cmd: '/summarize', text: 'Summarize the document "" in 10 bullet points with page references.', mode: 'study', label: 'Summarize a document from your knowledge base' },
  { cmd: '/quiz', text: 'Make a 10-question quiz (multiple-choice + short answer) about: ', mode: 'study', label: 'Practice quiz from your material' },
  { cmd: '/explain', text: 'Explain simply, step by step, with an example: ', mode: 'study', label: 'Explain a concept like a tutor' },
  { cmd: '/flashcards', text: 'Create flashcards for the key terms of: ', mode: 'study', label: 'Turn a topic into flashcards' },
  { cmd: '/fix', text: 'Fix my English and make it sound natural, then list the corrections:\n\n', mode: 'english', label: 'Grammar & style correction' },
  { cmd: '/friends', text: 'Find the English subtitles of Friends S01E01 and teach me the 8 most useful expressions with Persian meanings and examples, then make flashcards.', mode: 'english', label: 'Learn English from Friends' },
  { cmd: '/translate', text: 'Translate into natural Persian (keep technical terms in English):\n\n', mode: 'assistant', label: 'Translate EN ↔ FA' },
  { cmd: '/email', text: 'Write a short, polite email to a professor about: ', mode: 'writer', label: 'Draft an email to a professor' },
  { cmd: '/plan', text: 'Make a day-by-day study plan until my exam on  for: ', mode: 'study', label: 'Study plan + planner tasks' },
  { cmd: '/web', text: 'Search the web and give me a short, sourced summary about: ', mode: 'assistant', label: 'Web research with sources' },
  { cmd: '/plot', text: 'Write and run Python to plot ', mode: 'coder', label: 'Chart or calculation with Python' },
  { cmd: '/remember', text: 'Remember that ', mode: null, label: 'Save a fact to long-term memory' },
];
let slashIndex = 0;

function updateSlashMenu() {
  const input = $('#input');
  const menu = $('#slash-menu');
  const value = input.value;
  if (!value.startsWith('/') || value.includes(' ') || value.includes('\n')) {
    menu.classList.remove('open');
    return;
  }
  const matches = SLASH.filter((s) => s.cmd.startsWith(value.toLowerCase()));
  if (!matches.length) { menu.classList.remove('open'); return; }
  slashIndex = Math.min(slashIndex, matches.length - 1);
  menu.innerHTML = matches.map((s, i) => `<div class="slash-item ${i === slashIndex ? 'sel' : ''}" data-cmd="${s.cmd}"><b>${s.cmd}</b><span>${esc(s.label)}</span></div>`).join('');
  menu.classList.add('open');
  $$('.slash-item', menu).forEach((el) => { el.onmousedown = (e) => { e.preventDefault(); applySlash(el.dataset.cmd); }; });
}

function applySlash(cmd) {
  const item = SLASH.find((s) => s.cmd === cmd);
  if (!item) return;
  const input = $('#input');
  input.value = item.text;
  if (item.mode) setMode(item.mode);
  $('#slash-menu').classList.remove('open');
  input.focus();
  const quote = item.text.indexOf('""');
  const pos = quote >= 0 ? quote + 1 : (item.text.includes('on  for') ? item.text.indexOf('on  for') + 3 : item.text.length);
  input.setSelectionRange(pos, pos);
  autosize();
}

function renderAttachments() {
  $('#attachments').innerHTML = state.attachments.map((a, i) => (a.kind === 'image'
    ? `<div class="att"><img src="${a.dataUrl}" alt=""/><button data-i="${i}">${icon('x')}</button></div>`
    : `<div class="att">${icon('file')}<span>${esc(a.file.name)}</span><button data-i="${i}">${icon('x')}</button></div>`)).join('');
  $$('#attachments button').forEach((b) => { b.onclick = () => { state.attachments.splice(Number(b.dataset.i), 1); renderAttachments(); }; });
}
function clearAttachments() { state.attachments = []; renderAttachments(); }

async function addFiles(files) {
  for (const file of files) {
    if (file.type.startsWith('image/')) {
      const dataUrl = await downscaleImage(file);
      state.attachments.push({ kind: 'image', dataUrl, name: file.name });
    } else {
      state.attachments.push({ kind: 'doc', file });
    }
  }
  renderAttachments();
  const docs = state.attachments.filter((a) => a.kind === 'doc').length;
  if (docs) toast(`${docs} document(s) will be added to your knowledge base when you send`, '');
}

function downscaleImage(file, max = 1600) {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, max / Math.max(img.width, img.height));
        if (scale === 1 && file.size < 1.5e6) return resolve(reader.result);
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL('image/jpeg', 0.9));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

async function uploadDocuments(files, collection = 'Uploads') {
  const form = new FormData();
  files.forEach((f) => form.append('files', f));
  form.append('collection', collection);
  try {
    await api('/api/knowledge/upload', { method: 'POST', body: form });
    toast(`Indexing ${files.length} file(s)… they will be searchable in a moment`, 'ok');
    refreshBadges();
  } catch (error) {
    toast(error.message, 'bad');
  }
}

/* ---------------------------------------------------------------- topbar */
function renderModes() {
  $('#modes').innerHTML = state.meta.modes.map((m) => `<button class="mode ${m.id === state.mode ? 'active' : ''}" data-mode="${m.id}" title="${esc(m.description)}">${icon(MODE_ICONS[m.id] || 'sparkles')}<span>${esc(m.label)}</span></button>`).join('');
  $$('.mode').forEach((b) => { b.onclick = () => setMode(b.dataset.mode); });
  const mode = state.meta.modes.find((m) => m.id === state.mode);
  $('#mode-hint').textContent = mode ? mode.description : '';
}
function setMode(mode, announce = true) {
  if (!state.meta.modes.find((m) => m.id === mode)) return;
  state.mode = mode;
  localStorage.setItem('mode', mode);
  renderModes();
  if (announce) $('#input').focus();
}

function modelLabel() {
  const name = currentModel() || 'no model';
  $('#model-name').textContent = name;
  const installed = state.models.some((m) => m.name === name || m.name === `${name}:latest`);
  $('#model-btn').title = installed ? 'Choose model' : `${name} is not installed — open Settings to download it`;
  $('#model-btn').style.borderColor = installed || !state.models.length ? '' : 'var(--warn)';
}

function renderModelMenu() {
  const chatModels = state.models.filter((m) => !m.capabilities.includes('embedding') || m.capabilities.includes('completion'));
  const caps = (m) => ['vision', 'tools', 'thinking'].filter((c) => m.capabilities.includes(c)).map((c) => `<span class="cap ${c}">${c}</span>`).join('');
  $('#model-menu').innerHTML = `<div class="menu-sep">Smart model (default)</div>${chatModels.map((m) => `
      <div class="model-item ${m.name === state.settings.chat_model ? 'active' : ''}" data-name="${esc(m.name)}">
        <div><div class="name">${esc(m.name)}</div><div class="meta">${esc(m.parameters || '')} · ${esc(m.quantization || '')} · ${fmtBytes(m.size)}</div></div>
        <div class="caps">${caps(m)}</div>
      </div>`).join('') || '<div class="empty">No models installed</div>'}
    <div class="menu-sep">Fast model: ${esc(state.settings.fast_model || '—')} (toggle ⚡ Fast)</div>`;
  $$('.model-item').forEach((el) => {
    el.onclick = async () => {
      state.settings = await api('/api/settings', { method: 'PUT', body: { chat_model: el.dataset.name } });
      state.fast = false;
      localStorage.setItem('fast', '0');
      $('#fast-btn').classList.remove('on');
      $('#model-menu').classList.remove('open');
      modelLabel();
      toast(`Loading ${el.dataset.name}…`, 'ok');
    };
  });
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem('theme', theme);
  $('#theme-toggle').innerHTML = icon(theme === 'dark' ? 'sun' : 'moon');
  $('#hljs-theme').href = `/static/vendor/highlight/styles/${theme === 'dark' ? 'github-dark' : 'github'}.min.css`;
}

/* ---------------------------------------------------------------- status */
async function pollStatus() {
  try {
    const status = await api('/api/status');
    state.status = status;
    const online = status.ollama.online;
    $('#ollama-dot').className = `dot ${online ? 'ok' : 'bad'}`;
    const running = status.running[0];
    $('#ollama-label').textContent = online
      ? (running ? `${running.name} · ready` : `Ollama ${status.ollama.version} · idle`)
      : 'Ollama offline — start Ollama';
    const gpu = status.gpu;
    if (gpu) {
      $('#gpu-label').textContent = `${gpu.name.replace('NVIDIA GeForce ', '')}${gpu.temperature != null ? ` · ${gpu.temperature}°C` : ''}`;
      $('#vram-bar').style.width = `${Math.min(100, (gpu.vram_used_mb / gpu.vram_total_mb) * 100)}%`;
      const onGpu = running && running.size ? Math.round((running.size_vram / running.size) * 100) : null;
      $('#vram-label').textContent = `VRAM ${(gpu.vram_used_mb / 1024).toFixed(1)} / ${(gpu.vram_total_mb / 1024).toFixed(1)} GB${onGpu != null ? ` · model ${onGpu}% on GPU` : ''}`;
    } else {
      $('#gpu-label').textContent = 'No NVIDIA GPU detected';
    }
    renderHeroChips();
  } catch {
    $('#ollama-dot').className = 'dot bad';
    $('#ollama-label').textContent = 'Server unreachable';
  }
}

function renderHeroChips() {
  const s = state.status;
  const chips = [
    ['cpu', s?.gpu ? s.gpu.name.replace('NVIDIA GeForce ', '') : 'CPU mode'],
    ['sparkles', currentModel() || 'model'],
    ['wrench', `${state.meta.tools.length} tools`],
    ['database', `${s?.knowledge?.documents ?? 0} documents`],
    ['shield', '100% private'],
  ];
  $('#hero-chips').innerHTML = chips.map(([i, t]) => `<span class="chip">${icon(i)}${esc(t)}</span>`).join('');
}

const STARTERS = [
  { icon: 'cap', mode: 'study', title: 'Study from my slides', text: 'Explain the main ideas of my Software Engineering chapter 1 slides, with page references.', tag: 'Study' },
  { icon: 'languages', mode: 'english', title: 'Learn English with Friends', text: 'Find the English subtitles of Friends S01E01 and teach me the 8 most useful expressions with Persian meanings, then make flashcards.', tag: 'English' },
  { icon: 'calendar', mode: 'study', title: 'Plan my exams', text: 'My Operating Systems exam is on 1405/10/10. Add it to my planner and make a day-by-day study plan until then.', tag: 'Planner' },
  { icon: 'code', mode: 'coder', title: 'Plot & compute', text: 'Plot sin(x)/x from -20 to 20 with Python and tell me the value at x = 0.5.', tag: 'Code' },
  { icon: 'edit', mode: 'writer', title: 'Email a professor', text: 'Write a short, polite email to a professor asking about research opportunities in machine learning for UAVs.', tag: 'Writer' },
  { icon: 'globe', mode: 'assistant', title: 'Research the web', text: 'Search the web: what are the newest open-source LLMs that run well on an 8 GB GPU?', tag: 'Web' },
];
function renderStarters() {
  $('#starters').innerHTML = STARTERS.map((s, i) => `<div class="starter" data-i="${i}">
      <span class="tag">${s.tag}</span>
      <div class="ico">${icon(s.icon)}</div>
      <h3>${esc(s.title)}</h3><p>${esc(s.text)}</p></div>`).join('');
  $$('.starter').forEach((el) => {
    el.onclick = () => {
      const s = STARTERS[Number(el.dataset.i)];
      setMode(s.mode);
      send(s.text);
    };
  });
}

async function renderToday() {
  try {
    const [tasks, decks] = await Promise.all([api('/api/tasks?include_done=false'), api('/api/decks')]);
    const items = [];
    tasks.filter((t) => t.days_left != null && t.days_left <= 14).slice(0, 3).forEach((t) => {
      const when = t.days_left < 0 ? `${-t.days_left} days overdue` : t.days_left === 0 ? 'today' : t.days_left === 1 ? 'tomorrow' : `in ${t.days_left} days`;
      items.push({ icon: 'calendar', title: t.title, sub: `${when}${t.jalali ? ` · ${t.jalali}` : ''}`, urgent: t.days_left <= 3, panel: 'planner' });
    });
    const due = decks.reduce((n, d) => n + (d.due || 0), 0);
    if (due) items.push({ icon: 'cards', title: `${due} flashcard${due > 1 ? 's' : ''} to review`, sub: decks.filter((d) => d.due).map((d) => d.deck).slice(0, 2).join(', '), panel: 'flashcards' });
    $('#today').innerHTML = items.map((item, i) => `<div class="today-item ${item.urgent ? 'urgent' : ''}" data-i="${i}">
        <span class="ti-ico">${icon(item.icon)}</span><div><b dir="auto">${esc(item.title)}</b><span class="sub" dir="auto">${esc(item.sub)}</span></div></div>`).join('');
    $$('.today-item').forEach((el) => { el.onclick = () => openPanel(items[Number(el.dataset.i)].panel); });
  } catch { /* optional */ }
}

async function refreshBadges() {
  try {
    const [decks, tasks, knowledge, translate] = await Promise.all([
      api('/api/decks'), api('/api/tasks?include_done=false'), api('/api/knowledge'), api('/api/translate'),
    ]);
    const translating = translate.jobs.filter((j) => j.status === 'running' || j.status === 'queued').length;
    setBadge('#badge-translate', translating ? '…' : '');
    translate.jobs.forEach((job) => {
      if (trSeen[job.id] && trSeen[job.id] !== 'finished' && job.status === 'finished') toast(`Persian PDF ready: ${job.name}`, 'ok');
      trSeen[job.id] = job.status;
    });
    if (translating) setTimeout(refreshBadges, 4000);
    const due = decks.reduce((n, d) => n + (d.due || 0), 0);
    const urgent = tasks.filter((t) => t.days_left != null && t.days_left <= 3).length;
    const running = knowledge.jobs.filter((j) => j.status === 'running' || j.status === 'queued').length;
    setBadge('#badge-cards', due);
    setBadge('#badge-planner', urgent);
    setBadge('#badge-knowledge', running ? '…' : '');
    renderToday();
    if (running) setTimeout(refreshBadges, 3000);
  } catch { /* server may be restarting */ }
}
function setBadge(selector, value) {
  const el = $(selector);
  el.textContent = value || '';
  el.classList.toggle('show', Boolean(value));
}

/* ---------------------------------------------------------------- panels */
const PANELS = {
  knowledge: { title: 'Knowledge base', render: renderKnowledge },
  translate: { title: 'Translate PDF → Persian', render: renderTranslate },
  planner: { title: 'Planner', render: renderPlanner },
  flashcards: { title: 'Flashcards', render: renderFlashcards },
  memory: { title: 'Memory', render: renderMemory },
  settings: { title: 'Settings', render: renderSettings },
};
let panelArgs = {};
let panelTimer = null;

function openPanel(name, args = {}) {
  if (state.panel === name && !Object.keys(args).length) return closePanel();
  state.panel = name;
  panelArgs = args;
  $('#drawer').classList.add('open');
  $('#drawer-title').textContent = PANELS[name].title;
  $$('.nav-panels button').forEach((b) => b.classList.toggle('active', b.dataset.panel === name));
  renderPanel();
}
function closePanel() {
  state.panel = null;
  clearTimeout(panelTimer);
  $('#drawer').classList.remove('open');
  $$('.nav-panels button').forEach((b) => b.classList.remove('active'));
}
async function renderPanel() {
  clearTimeout(panelTimer);
  if (!state.panel) return;
  const body = $('#drawer-body');
  try {
    await PANELS[state.panel].render(body, panelArgs);
  } catch (error) {
    body.innerHTML = `<div class="error-box">${esc(error.message)}</div>`;
  }
}

/* knowledge */
async function renderKnowledge(body) {
  const data = await api('/api/knowledge');
  const active = data.jobs.filter((j) => j.status === 'running' || j.status === 'queued');
  const byCollection = {};
  data.documents.forEach((d) => { (byCollection[d.collection] ||= []).push(d); });
  body.innerHTML = `
    <div class="section">
      <div class="dropzone" id="kb-drop">${icon('upload')}<div><b>Drop files</b> or click to upload</div><small class="muted">PDF (scanned pages are OCR'd), DOCX, PPTX, TXT, MD, SRT, code</small></div>
      <input type="file" id="kb-file" multiple hidden />
    </div>
    <div class="section"><h3>Index a folder from your PC</h3>
      <div class="field"><input class="input" id="kb-path" placeholder="D:\\Courses\\Software Engineering" /></div>
      <div class="row"><input class="input" id="kb-collection" placeholder="Collection name (optional)" /><button class="btn primary" id="kb-index">${icon('database')}Index</button></div>
    </div>
    ${data.jobs.length ? `<div class="section"><h3>Indexing jobs</h3>${data.jobs.slice(0, 6).map((j) => `
      <div class="list-item"><div class="grow"><div class="ellipsis" title="${esc(j.target)}">${esc(j.target.split(/[\\/]/).pop())}</div>
        <div class="sub ellipsis">${esc(j.status)} · ${esc(j.message)}</div>
        <div class="progress"><div style="width:${j.total ? (j.done / j.total) * 100 : (j.status === 'finished' ? 100 : 5)}%"></div></div></div></div>`).join('')}</div>` : ''}
    <div class="section"><h3>Documents <span>${data.stats.documents} docs · ${data.stats.chunks} chunks</span></h3>
      ${Object.keys(byCollection).length ? Object.entries(byCollection).map(([name, docs]) => `<div class="collection-name">${esc(name)}</div>${docs.map((d) => `
        <div class="list-item">${icon('file')}<div class="grow"><div class="ellipsis" dir="auto" title="${esc(d.path)}">${esc(d.name)}</div>
          <div class="sub">${d.pages} page${d.pages === 1 ? '' : 's'} · ${d.chunks} chunk${d.chunks === 1 ? '' : 's'} · ${timeAgo(d.indexed_at)}</div></div>
          <button class="del" data-id="${d.id}" title="Remove from knowledge base">${icon('trash')}</button></div>`).join('')}`).join('') : '<div class="empty">No documents yet. Upload slides, notes or books to chat with them.</div>'}
    </div>
    <div class="section"><h3>Test search</h3>
      <div class="row"><input class="input" id="kb-q" placeholder="e.g. what is a Sprint?" dir="auto" /><button class="btn" id="kb-search">${icon('search')}</button></div>
      <div id="kb-results"></div></div>`;
  const drop = $('#kb-drop', body);
  const fileInput = $('#kb-file', body);
  drop.onclick = () => fileInput.click();
  fileInput.onchange = async () => { await uploadDocuments([...fileInput.files]); renderPanel(); };
  drop.ondragover = (e) => { e.preventDefault(); e.stopPropagation(); drop.classList.add('hover'); };
  drop.ondragleave = () => drop.classList.remove('hover');
  drop.ondrop = async (e) => {
    e.preventDefault(); e.stopPropagation(); drop.classList.remove('hover');
    $('#drop-overlay').classList.remove('show');
    await uploadDocuments([...e.dataTransfer.files]);
    renderPanel();
  };
  $('#kb-index', body).onclick = async () => {
    const path = $('#kb-path', body).value.trim();
    if (!path) return;
    try {
      await api('/api/knowledge/index', { method: 'POST', body: { path, collection: $('#kb-collection', body).value.trim() || null } });
      toast('Indexing started', 'ok');
      refreshBadges();
      renderPanel();
    } catch (error) { toast(error.message, 'bad'); }
  };
  $$('.del', body).forEach((b) => { b.onclick = async () => { await api(`/api/knowledge/${b.dataset.id}`, { method: 'DELETE' }); renderPanel(); }; });
  const search = async () => {
    const q = $('#kb-q', body).value.trim();
    if (!q) return;
    $('#kb-results', body).innerHTML = '<div class="empty"><span class="spinner"></span></div>';
    const hits = await api('/api/knowledge/search', { method: 'POST', body: { query: q, top_k: 5 } });
    $('#kb-results', body).innerHTML = hits.map((h) => `<div class="list-item"><div class="grow"><div class="sub">${esc(h.name)} · p.${h.page} · sim ${h.similarity}</div><div dir="auto" style="font-size:13px">${esc(h.text.slice(0, 260))}…</div></div></div>`).join('') || '<div class="empty">No results</div>';
  };
  $('#kb-search', body).onclick = search;
  $('#kb-q', body).onkeydown = (e) => { if (e.key === 'Enter') search(); };
  if (active.length) panelTimer = setTimeout(renderPanel, 2000);
}

/* translate */
const trOptions = { fast: false, bilingual: false };
const trSeen = {};
function fmtEta(seconds) {
  if (seconds == null) return '';
  return seconds < 60 ? `~${seconds}s left` : `~${Math.round(seconds / 60)} min left`;
}
async function renderTranslate(body) {
  const data = await api('/api/translate');
  const active = data.jobs.filter((j) => j.status === 'queued' || j.status === 'running');
  const jobHtml = (job) => {
    const pct = job.total ? Math.round((job.done / job.total) * 100) : 0;
    const badge = { finished: 'green', error: 'red', cancelled: 'amber' }[job.status] || '';
    const stamp = job.finished_at ? Math.round(job.finished_at) : job.done;
    const ready = job.status === 'finished' || (job.status === 'cancelled' && job.done > 0);
    return `<div class="tjob">
      <div class="top">${icon('file')}<b dir="auto" title="${esc(job.source)}">${esc(job.name)}</b><span class="badge ${badge}">${esc(job.status)}</span></div>
      <div class="sub">${job.done}/${job.total} pages · ${esc(job.model)}${job.ocr_pages ? ` · ${job.ocr_pages} scanned` : ''}${job.bilingual ? ' · bilingual' : ''}${job.status === 'running' ? ` · ${fmtEta(job.eta_seconds)}` : ''}${job.seconds ? ` · ${job.seconds}s` : ''}</div>
      ${job.status === 'running' || job.status === 'queued' ? `<div class="progress"><div style="width:${Math.max(3, pct)}%"></div></div><div class="sub" dir="auto">${esc(job.message)}</div>` : ''}
      ${job.status === 'error' ? `<div class="sub" style="color:var(--bad)">${esc(job.message)}</div>` : ''}
      ${ready ? `<div class="previews">
          <figure><img src="/api/translate/${job.id}/preview?which=original&v=${stamp}" data-open="${esc(job.source)}" alt="original"/><figcaption>Original</figcaption></figure>
          <figure><img src="/api/translate/${job.id}/preview?v=${stamp}" data-open="${esc(job.output)}" alt="Persian"/><figcaption>Persian</figcaption></figure>
        </div>` : ''}
      <div class="actions">
        ${ready ? `<button class="btn small primary" data-open="${esc(job.output)}">${icon('eye')}Open</button>
          <a class="btn small" href="/api/translate/${job.id}/file" download>${icon('download')}Download</a>` : ''}
        ${job.status === 'running' || job.status === 'queued' ? `<button class="btn small danger" data-cancel="${job.id}">${icon('x')}Cancel</button>` : ''}
      </div></div>`;
  };
  body.innerHTML = `
    <div class="section">
      <p class="muted small" style="margin-top:0">Makes a Persian version of a PDF: the text is translated in place, while images, figures and the layout stay exactly as they are. Scanned slides are read with OCR. Runs on your GPU (about 10–20 s per page).</p>
      <div class="dropzone" id="tr-drop">${icon('upload')}<div><b>Drop a PDF</b> or click to choose</div></div>
      <input type="file" id="tr-file" accept=".pdf,application/pdf" hidden />
    </div>
    <div class="section"><h3>…or a PDF you already have</h3>
      <select class="input" id="tr-pick"><option value="">From your knowledge base…</option>${data.pdfs.map((p) => `<option value="${esc(p.path)}">${esc(p.name)} (${p.pages} p.)</option>`).join('')}</select>
      <div class="field" style="margin-top:8px"><input class="input" id="tr-path" placeholder="…or a path: D:\\Courses\\OS\\chapter3.pdf" /></div>
    </div>
    <div class="section"><h3>Options</h3>
      <div class="field"><label>Pages</label><input class="input" id="tr-pages" placeholder="All pages — or e.g. 1-10, 15" /></div>
      <div class="switch"><div>Fast mode<small>Fast model: about 2× quicker, slightly lower quality</small></div><button class="toggle-sw ${trOptions.fast ? 'on' : ''}" data-opt="fast"></button></div>
      <div class="switch"><div>Bilingual PDF<small>Each original page followed by its Persian version</small></div><button class="toggle-sw ${trOptions.bilingual ? 'on' : ''}" data-opt="bilingual"></button></div>
      <button class="btn primary" id="tr-start" style="margin-top:12px">${icon('languages')}Translate</button>
    </div>
    <div class="section"><h3>Translations <span>${data.jobs.length}</span></h3>
      ${data.jobs.map(jobHtml).join('') || '<div class="empty">No translations yet.</div>'}</div>`;
  const start = async (payload) => {
    try {
      await api('/api/translate', { method: 'POST', body: payload });
      toast('Translation started — it runs in the background', 'ok');
      refreshBadges();
      renderPanel();
    } catch (error) { toast(error.message, 'bad'); }
  };
  const upload = async (file) => {
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) return toast('Please choose a PDF file', 'bad');
    const form = new FormData();
    form.append('file', file);
    form.append('pages', $('#tr-pages', body).value.trim());
    form.append('fast', trOptions.fast);
    form.append('bilingual', trOptions.bilingual);
    try {
      await api('/api/translate/upload', { method: 'POST', body: form });
      toast(`Translating ${file.name}…`, 'ok');
      refreshBadges();
      renderPanel();
    } catch (error) { toast(error.message, 'bad'); }
  };
  const drop = $('#tr-drop', body);
  drop.onclick = () => $('#tr-file', body).click();
  $('#tr-file', body).onchange = (e) => upload(e.target.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); e.stopPropagation(); drop.classList.add('hover'); };
  drop.ondragleave = () => drop.classList.remove('hover');
  drop.ondrop = (e) => {
    e.preventDefault(); e.stopPropagation(); drop.classList.remove('hover');
    $('#drop-overlay').classList.remove('show');
    upload(e.dataTransfer.files[0]);
  };
  $$('[data-opt]', body).forEach((b) => {
    b.onclick = () => { trOptions[b.dataset.opt] = !trOptions[b.dataset.opt]; b.classList.toggle('on', trOptions[b.dataset.opt]); };
  });
  $('#tr-start', body).onclick = () => {
    const path = $('#tr-path', body).value.trim() || $('#tr-pick', body).value;
    if (!path) return toast('Choose a PDF first (drop one, pick from the list, or paste a path)');
    start({ path, pages: $('#tr-pages', body).value.trim(), fast: trOptions.fast, bilingual: trOptions.bilingual });
  };
  $$('[data-open]', body).forEach((el) => { el.onclick = () => openLocal(el.dataset.open); });
  $$('[data-cancel]', body).forEach((el) => {
    el.onclick = async () => { await api(`/api/translate/${el.dataset.cancel}/cancel`, { method: 'POST' }); renderPanel(); };
  });
  if (active.length) panelTimer = setTimeout(renderPanel, 2500);
}

/* voice input */
const voice = { state: 'idle', recorder: null, stream: null, chunks: [], started: 0, cancelled: false, ctx: null, analyser: null, raf: 0 };

function renderVoice() {
  const button = $('#mic-btn');
  const indicator = $('#rec-indicator');
  button.classList.toggle('recording', voice.state === 'recording');
  button.classList.toggle('busy', voice.state === 'busy');
  button.innerHTML = voice.state === 'busy' ? '<span class="spinner"></span>' : icon('mic');
  indicator.classList.toggle('show', voice.state !== 'idle');
  if (voice.state === 'recording') {
    indicator.innerHTML = '<span class="rec-dot"></span><span id="rec-time">0:00</span><span class="lvl"><div id="rec-level"></div></span><span class="muted">click to stop · Esc cancels</span>';
  } else if (voice.state === 'busy') {
    indicator.innerHTML = '<span>Transcribing…</span>';
  }
}

function voiceTick() {
  if (voice.state !== 'recording') return;
  const seconds = Math.floor((performance.now() - voice.started) / 1000);
  const timeEl = $('#rec-time');
  if (timeEl) timeEl.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  if (voice.analyser) {
    const data = new Float32Array(voice.analyser.fftSize);
    voice.analyser.getFloatTimeDomainData(data);
    const rms = Math.sqrt(data.reduce((sum, v) => sum + v * v, 0) / data.length);
    const level = $('#rec-level');
    if (level) level.style.width = `${Math.min(100, rms * 400)}%`;
  }
  if (seconds >= 120) { stopVoice(false); return; }
  voice.raf = requestAnimationFrame(voiceTick);
}

async function toggleVoice() {
  if (voice.state === 'recording') return stopVoice(false);
  if (voice.state === 'busy') return;
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return toast('Voice input is not supported in this browser', 'bad');
  try {
    voice.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
  } catch {
    return toast('Microphone permission was denied', 'bad');
  }
  api('/api/speech/preload', { method: 'POST' }).catch(() => {});  // load Whisper while the user speaks
  voice.chunks = [];
  voice.cancelled = false;
  voice.recorder = new MediaRecorder(voice.stream);
  voice.recorder.ondataavailable = (e) => { if (e.data.size) voice.chunks.push(e.data); };
  voice.recorder.onstop = finishVoice;
  voice.recorder.start(250);
  voice.started = performance.now();
  voice.state = 'recording';
  try {
    voice.ctx = new AudioContext();
    voice.analyser = voice.ctx.createAnalyser();
    voice.analyser.fftSize = 1024;
    voice.ctx.createMediaStreamSource(voice.stream).connect(voice.analyser);
  } catch { voice.analyser = null; }
  renderVoice();
  voiceTick();
}

function stopVoice(cancel) {
  if (voice.state !== 'recording') return;
  voice.cancelled = cancel;
  voice.state = cancel ? 'idle' : 'busy';
  cancelAnimationFrame(voice.raf);
  try { voice.recorder.stop(); } catch { /* already stopped */ }
  voice.stream?.getTracks().forEach((track) => track.stop());
  voice.ctx?.close().catch(() => {});
  renderVoice();
}

async function toWav16k(blob) {
  const context = new AudioContext();
  const decoded = await context.decodeAudioData(await blob.arrayBuffer());
  context.close().catch(() => {});
  const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * 16000)), 16000);
  const source = offline.createBufferSource();
  source.buffer = decoded;
  source.connect(offline.destination);
  source.start();
  const samples = (await offline.startRendering()).getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (offset, value) => { for (let i = 0; i < value.length; i += 1) view.setUint8(offset + i, value.charCodeAt(i)); };
  text(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); text(8, 'WAVE'); text(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true); view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([view], { type: 'audio/wav' });
}

async function finishVoice() {
  if (voice.cancelled) { voice.state = 'idle'; renderVoice(); return; }
  try {
    const wav = await toWav16k(new Blob(voice.chunks, { type: voice.recorder.mimeType || 'audio/webm' }));
    const language = state.settings.speech_language || 'auto';
    const response = await fetch(`/api/transcribe?language=${encodeURIComponent(language)}`, { method: 'POST', headers: { 'Content-Type': 'audio/wav' }, body: wav });
    if (!response.ok) {
      let detail = response.statusText;
      try { detail = (await response.json()).detail || detail; } catch { /* ignore */ }
      throw new Error(detail);
    }
    const result = await response.json();
    if (!result.text) {
      toast('No speech detected — try again a bit closer to the mic');
    } else {
      const input = $('#input');
      input.value = input.value.trim() ? `${input.value.trim()} ${result.text}` : result.text;
      autosize();
      input.focus();
      if (state.settings.voice_auto_send) send();
    }
  } catch (error) {
    toast(`Voice input failed: ${error.message}`, 'bad');
  } finally {
    voice.state = 'idle';
    renderVoice();
  }
}

/* planner */
async function renderPlanner(body) {
  const tasks = await api('/api/tasks');
  const open = tasks.filter((t) => !t.done);
  const done = tasks.filter((t) => t.done);
  const badge = (t) => {
    if (t.days_left == null) return t.due ? `<span class="badge">${esc(t.due)}</span>` : '';
    const cls = t.days_left < 0 ? 'red' : t.days_left <= 3 ? 'amber' : 'green';
    const label = t.days_left < 0 ? `${-t.days_left}d overdue` : t.days_left === 0 ? 'today' : t.days_left === 1 ? 'tomorrow' : `${t.days_left} days`;
    return `<span class="badge ${cls}">${label}</span>`;
  };
  const item = (t) => `<div class="list-item ${t.done ? 'done' : ''}">
      <button class="check ${t.done ? 'on' : ''}" data-toggle="${t.id}">${t.done ? icon('check') : ''}</button>
      <div class="grow"><div class="ellipsis" dir="auto">${esc(t.title)}</div>
        <div class="sub">${t.due ? `${esc(t.due)}${t.jalali ? ` · ${esc(t.jalali)}` : ''}` : 'no date'}${t.notes ? ` · ${esc(t.notes)}` : ''}</div></div>
      ${t.done ? '' : badge(t)}
      <button class="del" data-del="${t.id}">${icon('trash')}</button></div>`;
  body.innerHTML = `
    <div class="section"><h3>Add task or exam</h3>
      <div class="field"><input class="input" id="t-title" placeholder="e.g. Operating Systems midterm" dir="auto" /></div>
      <div class="row"><input class="input" id="t-due" placeholder="Due: 2026-12-20 or 1405/09/29" /><button class="btn primary" id="t-add">${icon('plus')}Add</button></div>
      <small class="muted">Tip: just tell the agent “my OS exam is next Sunday” — it adds it for you.</small>
    </div>
    <div class="section"><h3>Upcoming <span>${open.length}</span></h3>${open.map(item).join('') || '<div class="empty">Nothing planned. Enjoy! ✨</div>'}</div>
    ${done.length ? `<div class="section"><h3>Completed <span>${done.length}</span></h3>${done.slice(0, 20).map(item).join('')}</div>` : ''}`;
  $('#t-add', body).onclick = async () => {
    const title = $('#t-title', body).value.trim();
    if (!title) return;
    await api('/api/tasks', { method: 'POST', body: { title, due: $('#t-due', body).value.trim() || null } });
    renderPanel();
    refreshBadges();
  };
  $$('[data-toggle]', body).forEach((b) => {
    b.onclick = async () => {
      const task = tasks.find((t) => t.id === Number(b.dataset.toggle));
      await api(`/api/tasks/${task.id}`, { method: 'PATCH', body: { done: !task.done } });
      renderPanel();
      refreshBadges();
    };
  });
  $$('[data-del]', body).forEach((b) => { b.onclick = async () => { await api(`/api/tasks/${b.dataset.del}`, { method: 'DELETE' }); renderPanel(); refreshBadges(); }; });
}

/* flashcards */
let review = null;
async function renderFlashcards(body, args = {}) {
  if (args.deck && !review) {
    await startReview(args.deck);
    panelArgs = {};
  }
  if (review) return renderReview(body);
  const decks = await api('/api/decks');
  body.innerHTML = `
    <div class="section"><h3>Your decks</h3>
      ${decks.map((d) => `<div class="list-item deck" data-deck="${esc(d.deck)}">${icon('cards')}
        <div class="grow"><div class="ellipsis" dir="auto">${esc(d.deck)}</div><div class="sub">${d.total} cards · ${d.new} new</div></div>
        ${d.due ? `<span class="badge amber">${d.due} due</span>` : '<span class="badge green">done</span>'}
        <button class="del" data-del="${esc(d.deck)}" title="Delete deck">${icon('trash')}</button></div>`).join('') || '<div class="empty">No decks yet. Ask the agent: “make flashcards from…”</div>'}
    </div>
    <div class="section"><h3>Add a card</h3>
      <div class="field"><input class="input" id="c-deck" placeholder="Deck" value="${esc(decks[0]?.deck || 'English')}" dir="auto" /></div>
      <div class="field"><input class="input" id="c-front" placeholder="Front (word / question)" dir="auto" /></div>
      <div class="field"><input class="input" id="c-back" placeholder="Back (meaning / answer)" dir="auto" /></div>
      <button class="btn primary" id="c-add">${icon('plus')}Add card</button>
    </div>`;
  $$('.deck', body).forEach((el) => {
    el.onclick = async (e) => {
      if (e.target.closest('[data-del]')) return;
      await startReview(el.dataset.deck);
      renderPanel();
    };
  });
  $$('[data-del]', body).forEach((b) => {
    b.onclick = async () => {
      if (!confirm(`Delete deck “${b.dataset.del}”?`)) return;
      await api(`/api/decks/${encodeURIComponent(b.dataset.del)}`, { method: 'DELETE' });
      renderPanel();
      refreshBadges();
    };
  });
  $('#c-add', body).onclick = async () => {
    const card = { deck: $('#c-deck', body).value.trim(), front: $('#c-front', body).value.trim(), back: $('#c-back', body).value.trim() };
    if (!card.deck || !card.front || !card.back) return;
    try { await api('/api/cards', { method: 'POST', body: card }); toast('Card added', 'ok'); renderPanel(); refreshBadges(); } catch (error) { toast(error.message, 'bad'); }
  };
}

async function startReview(deck) {
  let cards = await api(`/api/cards/due?deck=${encodeURIComponent(deck)}`);
  if (!cards.length) {
    cards = (await api(`/api/decks/${encodeURIComponent(deck)}/cards`)).slice(0, 20);
    if (cards.length) toast('Nothing due — practicing anyway');
  }
  review = { deck, cards, index: 0, flipped: false };
}

function renderReview(body) {
  const card = review.cards[review.index];
  if (!card) {
    body.innerHTML = `<div class="empty" style="padding:40px 10px"><div style="font-size:42px">🎉</div><h3>Deck complete!</h3><p>Come back later for the next review.</p><button class="btn primary" id="r-back">Back to decks</button></div>`;
    $('#r-back', body).onclick = () => { review = null; renderPanel(); refreshBadges(); };
    return;
  }
  body.innerHTML = `
    <div class="review-top"><button class="btn small" id="r-back">← Decks</button><span dir="auto">${esc(review.deck)} · ${review.index + 1}/${review.cards.length}</span>
      <button class="btn small" id="r-speak" title="Pronounce">${icon('volume')}</button></div>
    <div class="flash-wrap"><div class="flashcard ${review.flipped ? 'flipped' : ''}" id="r-card">
      <div class="face front"><div class="big" dir="auto">${esc(card.front)}</div><div class="hint2">click or press Space to flip</div></div>
      <div class="face back"><div class="big" dir="auto" style="font-size:19px">${esc(card.back)}</div>${card.example ? `<div class="ex" dir="auto">“${esc(card.example)}”</div>` : ''}</div>
    </div></div>
    <div class="grades">
      <button data-g="0">Again<small>&lt; 10 min</small></button>
      <button data-g="1">Hard<small>~${card.reps ? Math.max(1, Math.round(card.interval * 1.2)) : 0.5}d</small></button>
      <button data-g="2">Good<small>~${card.reps ? Math.max(1, Math.round(card.interval * card.ease)) : 1}d</small></button>
      <button data-g="3">Easy<small>~${card.reps ? Math.max(2, Math.round(card.interval * card.ease * 1.3)) : 3}d</small></button>
    </div>`;
  const flip = () => { review.flipped = !review.flipped; $('#r-card', body).classList.toggle('flipped', review.flipped); };
  $('#r-card', body).onclick = flip;
  $('#r-back', body).onclick = () => { review = null; renderPanel(); refreshBadges(); };
  $('#r-speak', body).onclick = () => speak(card.front);
  $$('[data-g]', body).forEach((b) => {
    b.onclick = async () => {
      await api(`/api/cards/${card.id}/review`, { method: 'POST', body: { grade: Number(b.dataset.g) } });
      if (Number(b.dataset.g) === 0) review.cards.push(card);
      review.index += 1;
      review.flipped = false;
      renderReview(body);
    };
  });
}

/* memory */
async function renderMemory(body) {
  const memories = await api('/api/memories');
  body.innerHTML = `
    <div class="section"><h3>About you</h3>
      <div class="field"><textarea class="input" id="m-about" rows="3" dir="auto" placeholder="e.g. 5th-term Computer Engineering student. I like short answers with examples.">${esc(state.settings.about_me || '')}</textarea>
      <small>Always included in the agent's context.</small></div>
      <button class="btn" id="m-save">${icon('save')}Save</button>
    </div>
    <div class="section"><h3>Teach me something</h3>
      <div class="row"><input class="input" id="m-new" placeholder="e.g. My favourite language is Python" dir="auto" /><button class="btn primary" id="m-add">${icon('plus')}</button></div>
    </div>
    <div class="section"><h3>Memories <span>${memories.length}</span></h3>
      ${memories.map((m) => `<div class="list-item">${icon('brain')}<div class="grow"><div dir="auto">${esc(m.content)}</div><div class="sub">#${m.id} · ${esc(m.category)} · ${timeAgo(m.created_at)}</div></div>
        <button class="del" data-del="${m.id}">${icon('trash')}</button></div>`).join('') || '<div class="empty">The agent saves important facts here as you chat.</div>'}
    </div>`;
  $('#m-save', body).onclick = async () => {
    state.settings = await api('/api/settings', { method: 'PUT', body: { about_me: $('#m-about', body).value } });
    toast('Saved', 'ok');
  };
  $('#m-add', body).onclick = async () => {
    const content = $('#m-new', body).value.trim();
    if (!content) return;
    await api('/api/memories', { method: 'POST', body: { content, category: 'profile' } });
    renderPanel();
  };
  $$('[data-del]', body).forEach((b) => { b.onclick = async () => { await api(`/api/memories/${b.dataset.del}`, { method: 'DELETE' }); renderPanel(); }; });
}

/* settings */
async function renderSettings(body) {
  const s = state.settings;
  const status = state.status || {};
  const chatModels = state.models.filter((m) => m.capabilities.includes('completion'));
  const embedModels = state.models.filter((m) => m.capabilities.includes('embedding'));
  const options = (list, selected) => {
    const names = list.map((m) => m.name);
    if (selected && !names.includes(selected) && !names.includes(`${selected}:latest`)) names.unshift(selected);
    return names.map((n) => `<option ${n === selected || n === `${selected}:latest` ? 'selected' : ''}>${esc(n)}</option>`).join('');
  };
  const sw = (key, label, hint, invert = false) => `<div class="switch"><div>${label}<small>${hint}</small></div>
      <button class="toggle-sw ${(invert ? !s[key] : s[key]) ? 'on' : ''}" data-key="${key}" data-invert="${invert ? 1 : 0}"></button></div>`;
  const rec = status.recommended;
  body.innerHTML = `
    <div class="section"><h3>Models</h3>
      ${rec ? `<div class="notice">${icon('cpu')} Recommended for your hardware: <b>${esc(rec.smart)}</b> (smart) + <b>${esc(rec.fast)}</b> (fast). ${esc(rec.note)}</div>` : ''}
      <div class="field"><label>Smart model (default)</label><select class="input" data-key="chat_model">${options(chatModels, s.chat_model)}</select></div>
      <div class="field"><label>Fast model (⚡ toggle)</label><select class="input" data-key="fast_model">${options(chatModels, s.fast_model)}</select></div>
      <div class="field"><label>Embedding model (knowledge base)</label><select class="input" data-key="embed_model">${options(embedModels, s.embed_model)}</select>
        <small>Changing it requires re-indexing your documents.</small></div>
      <div class="field"><label>Download a model from ollama.com</label>
        <div class="row"><input class="input" id="pull-name" placeholder="e.g. gemma4:e4b" /><button class="btn" id="pull-btn">${icon('download')}Pull</button></div>
        <div id="pull-progress"></div></div>
    </div>
    <div class="section"><h3>Performance</h3>
      <div class="field"><label>Context window: <b>${s.num_ctx}</b> tokens</label>
        <select class="input" data-key="num_ctx">${[4096, 8192, 16384, 24576, 32768, 65536].map((n) => `<option value="${n}" ${n === s.num_ctx ? 'selected' : ''}>${n.toLocaleString()} tokens${n === 24576 ? ' (recommended for 8 GB)' : ''}</option>`).join('')}</select>
        <small>Bigger = remembers more, but uses more VRAM. Keep the model 100% on GPU for best speed.</small></div>
      <div class="field"><label>Creativity (temperature): <b id="temp-v">${s.temperature}</b></label>
        <input type="range" min="0" max="1.2" step="0.1" value="${s.temperature}" data-key="temperature" /></div>
      ${sw('embed_on_cpu', 'Embeddings on CPU', 'Keeps all VRAM for the chat model (recommended on 8 GB GPUs)')}
    </div>
    <div class="section"><h3>Behaviour</h3>
      ${sw('auto_approve', 'Ask before running code or writing files', 'Safer: you approve every action', true)}
      ${sw('web_enabled', 'Web access', 'Allow web search and opening pages')}
      <div class="field" style="margin-top:12px"><label>Your name</label><input class="input" data-key="user_name" value="${esc(s.user_name || '')}" dir="auto" /></div>
    </div>
    <div class="section"><h3>Voice input</h3>
      <div class="field"><label>Language</label><select class="input" data-key="speech_language">
        ${[['auto', 'Auto-detect'], ['fa', 'Persian (فارسی)'], ['en', 'English']].map(([v, l]) => `<option value="${v}" ${s.speech_language === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
        <small>Choosing the language makes recognition a little faster and more accurate.</small></div>
      <div class="field"><label>Speech model</label><select class="input" data-key="speech_model">
        ${[['large-v3-turbo', 'Whisper large-v3-turbo — best for Persian (1.6 GB)'], ['small', 'Whisper small — lighter, weaker Persian']].map(([v, l]) => `<option value="${v}" ${s.speech_model === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      <div class="field"><label>Run on</label><select class="input" data-key="speech_device">
        ${[['auto', 'Auto — GPU when there is free VRAM'], ['cuda', 'GPU'], ['cpu', 'CPU']].map(([v, l]) => `<option value="${v}" ${s.speech_device === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      ${sw('voice_auto_send', 'Send automatically', 'Send the message right after it is transcribed')}
    </div>
    <div class="section"><h3>Allowed folders</h3>
      <small class="muted">The agent can read files only inside the workspace and these folders.</small>
      <div style="margin-top:8px">${(s.allowed_folders || []).map((f, i) => `<div class="list-item">${icon('folder')}<div class="grow ellipsis">${esc(f)}</div><button class="del" data-folder="${i}">${icon('trash')}</button></div>`).join('')}</div>
      <div class="row"><input class="input" id="folder-new" placeholder="D:\\Courses" /><button class="btn" id="folder-add">${icon('plus')}</button></div>
    </div>
    <div class="section"><h3>System</h3>
      <div class="list-item">${icon('cpu')}<div class="grow"><div>${esc(status.gpu?.name || 'No NVIDIA GPU')}</div>
        <div class="sub">${status.gpu ? `${(status.gpu.vram_total_mb / 1024).toFixed(1)} GB VRAM · ` : ''}${status.ram ? `${(status.ram.total_mb / 1024).toFixed(0)} GB RAM` : ''}</div></div></div>
      <div class="list-item">${icon('zap')}<div class="grow"><div>Ollama ${esc(status.ollama?.version || 'offline')}</div><div class="sub">Omid v${esc(status.app?.version || '')}</div></div></div>
    </div>`;
  const save = async (changes) => {
    state.settings = await api('/api/settings', { method: 'PUT', body: changes });
    modelLabel();
    renderHeroChips();
  };
  $$('select[data-key]', body).forEach((el) => { el.onchange = () => save({ [el.dataset.key]: el.dataset.key === 'num_ctx' ? Number(el.value) : el.value }).then(renderPanel); });
  $$('input[data-key]', body).forEach((el) => {
    if (el.type === 'range') {
      el.oninput = () => { $('#temp-v', body).textContent = el.value; };
      el.onchange = () => save({ temperature: Number(el.value) });
    } else {
      el.onchange = () => save({ [el.dataset.key]: el.value });
    }
  });
  $$('.toggle-sw', body).forEach((el) => {
    el.onclick = async () => {
      const invert = el.dataset.invert === '1';
      const current = state.settings[el.dataset.key];
      await save({ [el.dataset.key]: !current });
      el.classList.toggle('on', invert ? current : !current);
    };
  });
  $('#folder-add', body).onclick = async () => {
    const folder = $('#folder-new', body).value.trim();
    if (!folder) return;
    await save({ allowed_folders: [...(state.settings.allowed_folders || []), folder] });
    renderPanel();
  };
  $$('[data-folder]', body).forEach((b) => {
    b.onclick = async () => {
      const folders = [...state.settings.allowed_folders];
      folders.splice(Number(b.dataset.folder), 1);
      await save({ allowed_folders: folders });
      renderPanel();
    };
  });
  $('#pull-btn', body).onclick = async () => {
    const name = $('#pull-name', body).value.trim();
    if (!name) return;
    const box = $('#pull-progress', body);
    box.innerHTML = '<div class="sub">Starting…</div><div class="progress"><div style="width:0%"></div></div>';
    const response = await fetch('/api/models/pull', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name }) });
    await readNdjson(response, (event) => {
      if (event.error) { box.innerHTML = `<div class="error-box">${esc(event.error)}</div>`; return; }
      const pct = event.total ? Math.round((event.completed / event.total) * 100) : null;
      box.innerHTML = `<div class="sub">${esc(event.status)}${pct != null ? ` · ${pct}% of ${fmtBytes(event.total)}` : ''}</div><div class="progress"><div style="width:${pct ?? 2}%"></div></div>`;
      if (event.status === 'success') { toast(`${name} installed`, 'ok'); loadModels(); }
    });
  };
}

/* ------------------------------------------------------------------ init */
async function loadModels() {
  const data = await api('/api/models');
  state.models = data.models || [];
  renderModelMenu();
  modelLabel();
}

function bindEvents() {
  const input = $('#input');
  input.addEventListener('input', () => { autosize(); slashIndex = 0; updateSlashMenu(); });
  input.addEventListener('keydown', (e) => {
    const menu = $('#slash-menu');
    if (menu.classList.contains('open')) {
      const items = $$('.slash-item', menu);
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        slashIndex = (slashIndex + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
        updateSlashMenu();
        return;
      }
      if (e.key === 'Enter' || e.key === 'Tab') {
        e.preventDefault();
        applySlash(items[slashIndex].dataset.cmd);
        return;
      }
      if (e.key === 'Escape') { menu.classList.remove('open'); return; }
    }
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      send();
    }
  });
  input.addEventListener('paste', (e) => {
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); addFiles(files); }
  });
  $('#send-btn').onclick = () => (state.running ? stop() : send());
  $('#attach-btn').onclick = () => $('#file-input').click();
  $('#mic-btn').onclick = toggleVoice;
  $('#file-input').onchange = (e) => { addFiles([...e.target.files]); e.target.value = ''; };
  $('#think-btn').onclick = () => {
    state.think = !state.think;
    localStorage.setItem('think', state.think ? '1' : '0');
    $('#think-btn').classList.toggle('on', state.think);
    toast(state.think ? 'Deep thinking on: slower but smarter' : 'Deep thinking off: fast answers');
  };
  $('#fast-btn').onclick = () => {
    state.fast = !state.fast;
    localStorage.setItem('fast', state.fast ? '1' : '0');
    $('#fast-btn').classList.toggle('on', state.fast);
    modelLabel();
    renderHeroChips();
    toast(`Using ${currentModel()}`);
  };
  $('#new-chat').onclick = newChat;
  $('#search').addEventListener('input', debounce(loadConversations, 250));
  $('#model-btn').onclick = (e) => { e.stopPropagation(); $('#model-menu').classList.toggle('open'); };
  document.addEventListener('click', (e) => { if (!e.target.closest('#model-picker')) $('#model-menu').classList.remove('open'); });
  $('#theme-toggle').onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  $('#export-chat').onclick = () => {
    if (!state.conversationId) return toast('Open a chat first');
    window.open(`/api/conversations/${state.conversationId}/export`, '_blank');
  };
  $$('.nav-panels button').forEach((b) => { b.onclick = () => openPanel(b.dataset.panel); });
  $('#close-drawer').onclick = closePanel;
  $('#open-sidebar').onclick = () => $('#sidebar').classList.add('open');
  $('#close-sidebar').onclick = () => $('#sidebar').classList.remove('open');
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); newChat(); }
    if (e.key === 'Escape') {
      if (voice.state === 'recording') stopVoice(true);
      else if (state.running) stop();
      else if (state.panel) closePanel();
    }
    if (e.key === ' ' && review && state.panel === 'flashcards' && document.activeElement === document.body) {
      e.preventDefault();
      $('#r-card')?.click();
    }
  });
  const overlay = $('#drop-overlay');
  let dragDepth = 0;
  $('.main').addEventListener('dragenter', (e) => { if (e.dataTransfer?.types?.includes('Files')) { dragDepth += 1; overlay.classList.add('show'); } });
  $('.main').addEventListener('dragleave', () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) overlay.classList.remove('show'); });
  $('.main').addEventListener('dragover', (e) => e.preventDefault());
  $('.main').addEventListener('drop', (e) => {
    e.preventDefault();
    dragDepth = 0;
    overlay.classList.remove('show');
    addFiles([...(e.dataTransfer?.files || [])]);
  });
}

async function init() {
  hydrateIcons();
  applyTheme(localStorage.getItem('theme') || 'dark');
  $('#think-btn').classList.toggle('on', state.think);
  $('#fast-btn').classList.toggle('on', state.fast);
  setSending(false);
  bindEvents();
  try {
    [state.meta, state.settings] = await Promise.all([api('/api/meta'), api('/api/settings')]);
  } catch (error) {
    toast(`Cannot reach the Omid server: ${error.message}`, 'bad');
  }
  if (state.settings.user_name) $('#hello-name').textContent = ` ${state.settings.user_name}`;
  renderModes();
  renderStarters();
  modelLabel();
  await Promise.all([loadConversations(), pollStatus(), loadModels().catch(() => {})]);
  refreshBadges();
  setInterval(pollStatus, 5000);
  const id = location.hash.slice(1);
  if (id) openConversation(id);
  const panel = new URLSearchParams(location.search).get('panel');
  if (panel && PANELS[panel]) openPanel(panel);
  $('#input').focus();
}

init();
