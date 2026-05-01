const STORAGE_KEY = 'pilltime-web-chat-ui-v1';

const state = {
  sessions: [],
  activeSessionId: null,
  activeSession: null,
  isLoading: false,
  retryPrompt: '',
};

const elements = {
  sessionList: document.getElementById('sessionList'),
  messages: document.getElementById('messages'),
  chatScroll: document.getElementById('chatScroll'),
  chatForm: document.getElementById('chatForm'),
  messageInput: document.getElementById('messageInput'),
  sampleRow: document.getElementById('sampleRow'),
  sendButton: document.getElementById('sendButton'),
  retryButton: document.getElementById('retryButton'),
  newChatButton: document.getElementById('newChatButton'),
  connectionBadge: document.getElementById('connectionBadge'),
  emptyStateTemplate: document.getElementById('emptyStateTemplate'),
};

function uid(prefix) {
  return `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
}

function nowIso() {
  return new Date().toISOString();
}

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatTime(isoText) {
  if (!isoText) {
    return 'now';
  }
  const value = new Date(isoText);
  if (Number.isNaN(value.getTime())) {
    return 'now';
  }
  return value.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function setConnectionBadge(text, tone = 'normal') {
  elements.connectionBadge.textContent = text;
  elements.connectionBadge.style.color = tone === 'error' ? 'var(--danger)' : 'var(--accent)';
}

function persistUiState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ activeSessionId: state.activeSessionId }));
}

function loadUiState() {
  const params = new URLSearchParams(window.location.search);
  const sessionFromUrl = params.get('session_id');
  if (sessionFromUrl) {
    state.activeSessionId = sessionFromUrl;
    return;
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return;
    }
    const parsed = JSON.parse(raw);
    if (parsed.activeSessionId) {
      state.activeSessionId = parsed.activeSessionId;
    }
  } catch (error) {
    console.warn('Failed to load UI state', error);
  }
}

function buildDraftSession() {
  return {
    session_id: null,
    title: 'New chat',
    created_at: nowIso(),
    updated_at: nowIso(),
    status: 'draft',
    message_count: 0,
    messages: [],
  };
}

function createLocalMessage(role, content, metadata = {}) {
  return {
    message_id: uid('msg'),
    session_id: state.activeSessionId,
    role,
    content,
    metadata,
    created_at: nowIso(),
  };
}

function getDisplayedSession() {
  return state.activeSession || buildDraftSession();
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) {
    const message = payload?.error?.message || 'Request failed';
    throw new Error(message);
  }
  return payload;
}

async function loadSessionList() {
  const payload = await fetchJson('/api/sessions');
  state.sessions = Array.isArray(payload.sessions) ? payload.sessions : [];
  if (state.activeSessionId && !state.sessions.some((session) => session.session_id === state.activeSessionId)) {
    state.activeSessionId = null;
    persistUiState();
  }
}

async function loadSessionDetail(sessionId) {
  if (!sessionId) {
    state.activeSession = buildDraftSession();
    render();
    return;
  }
  const payload = await fetchJson(`/api/sessions/${encodeURIComponent(sessionId)}`);
  state.activeSession = payload;
  render();
}

async function refreshSessions(preferredSessionId = null) {
  await loadSessionList();
  if (preferredSessionId) {
    state.activeSessionId = preferredSessionId;
    persistUiState();
  }
  if (!state.activeSessionId && state.sessions.length) {
    state.activeSessionId = state.sessions[0].session_id;
    persistUiState();
  }
  await loadSessionDetail(state.activeSessionId);
}

function sessionPreview(session) {
  return session.last_message_preview || 'No messages yet';
}

function renderSessionList() {
  elements.sessionList.innerHTML = '';
  if (!state.sessions.length) {
    const empty = document.createElement('div');
    empty.className = 'session-meta';
    empty.textContent = 'No saved sessions yet.';
    elements.sessionList.appendChild(empty);
    return;
  }

  state.sessions.forEach((session) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `session-card${session.session_id === state.activeSessionId ? ' is-active' : ''}`;
    button.innerHTML = `
      <span class="session-title">${escapeHtml(session.title || 'New chat')}</span>
      <div class="session-meta">${escapeHtml(sessionPreview(session))}</div>
      <div class="session-meta">${escapeHtml(formatTime(session.updated_at))} · ${escapeHtml(String(session.message_count || 0))} msgs</div>
    `;
    button.addEventListener('click', async () => {
      if (state.isLoading) {
        return;
      }
      state.activeSessionId = session.session_id;
      persistUiState();
      renderSessionList();
      await loadSessionDetail(session.session_id);
    });
    elements.sessionList.appendChild(button);
  });
}

function renderEmptyState() {
  elements.messages.innerHTML = '';
  const fragment = elements.emptyStateTemplate.content.cloneNode(true);
  elements.messages.appendChild(fragment);
}

function feedbackButtons(message, metadata) {
  const responseId = metadata.response_id;
  const already = metadata.feedback_submitted || '';
  if (!responseId || !state.activeSessionId) {
    return '';
  }
  const doneHtml = already
    ? `<div class="feedback-confirmation">Feedback saved: ${escapeHtml(already)}</div>`
    : '';
  return `
    <div class="feedback-row" data-response-id="${escapeHtml(responseId)}">
      <span class="feedback-label">Was this answer useful?</span>
      <button class="feedback-chip" type="button" data-feedback-type="helpful" ${already ? 'disabled' : ''}>Helpful</button>
      <button class="feedback-chip" type="button" data-feedback-type="not_helpful" ${already ? 'disabled' : ''}>Not Helpful</button>
      <button class="feedback-chip" type="button" data-feedback-type="unsafe" ${already ? 'disabled' : ''}>Unsafe</button>
      ${doneHtml}
    </div>
  `;
}

function renderAssistantMessage(message) {
  const metadata = message.metadata || {};
  const sections = metadata.sections || null;
  const citations = Array.isArray(metadata.citations) ? metadata.citations : [];
  const supportTicket = metadata.support_ticket || null;
  const action = metadata.action || 'answer';
  const riskLabel = metadata.risk_label || 'unknown';
  const providerName = metadata.provider?.name || 'backend';
  const modelName = metadata.provider?.model || 'unknown';

  const wrapper = document.createElement('article');
  wrapper.className = `message assistant${metadata.error ? ' error' : ''}`;
  wrapper.dataset.messageId = message.message_id;

  const evidenceList = Array.isArray(sections?.evidence)
    ? `<ul>${sections.evidence.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>`
    : '<p class="muted">No evidence bullets.</p>';

  const citationsHtml = citations.length
    ? `
      <details class="details-block">
        <summary>Show citations (${citations.length})</summary>
        <div class="citation-list">
          ${citations.map((citation) => `
            <div class="citation-item">
              <strong>${escapeHtml(citation.source_id)}</strong>
              <p class="muted">${escapeHtml(citation.evidence_text || '')}</p>
              <a href="${escapeHtml(citation.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(citation.source_url)}</a>
            </div>
          `).join('')}
        </div>
      </details>
    `
    : '';

  const supportTicketHtml = supportTicket
    ? `
      <section class="ticket-box">
        <div class="ticket-box-head">
          <h4>Support Ticket Raised</h4>
          <span class="mini-chip">status: ${escapeHtml(supportTicket.status || 'open')}</span>
        </div>
        <p class="ticket-reference">${escapeHtml(supportTicket.ticket_reference || '')}</p>
        <p class="muted">Keep this reference if you need to follow up with the PillTime support team.</p>
      </section>
    `
    : '';

  const contentHtml = sections
    ? `
      <div class="section-stack">
        <section class="section-box">
          <h4>Answer</h4>
          <p>${escapeHtml(sections.answer || message.content || '')}</p>
        </section>
        <section class="section-box">
          <h4>Evidence</h4>
          ${evidenceList}
        </section>
        <section class="section-box">
          <h4>Limitations</h4>
          <p>${escapeHtml(sections.limitations || '')}</p>
        </section>
        <section class="section-box">
          <h4>Next Step</h4>
          <p>${escapeHtml(sections.next_step || '')}</p>
        </section>
      </div>
    `
    : `<p>${escapeHtml(message.content || '')}</p>`;

  wrapper.innerHTML = `
    <div class="message-header">
      <div>
        <div class="message-role">Assistant</div>
        <div class="muted">${escapeHtml(formatTime(message.created_at))}</div>
      </div>
      <div class="message-meta">
        <span class="risk-chip" data-tone="${escapeHtml(action)}">${escapeHtml(action)}</span>
        <span class="mini-chip">risk: ${escapeHtml(riskLabel)}</span>
        <span class="mini-chip">${escapeHtml(providerName)} / ${escapeHtml(modelName)}</span>
      </div>
    </div>
    <div class="message-body">
      ${contentHtml}
      ${supportTicketHtml}
      ${citationsHtml}
      ${feedbackButtons(message, metadata)}
    </div>
  `;
  return wrapper;
}

function renderUserMessage(message) {
  const wrapper = document.createElement('article');
  wrapper.className = 'message user';
  wrapper.innerHTML = `
    <div class="message-header">
      <div>
        <div class="message-role">You</div>
        <div class="muted">${escapeHtml(formatTime(message.created_at))}</div>
      </div>
    </div>
    <div class="message-body">
      <p>${escapeHtml(message.content || '')}</p>
    </div>
  `;
  return wrapper;
}

function renderMessages() {
  elements.messages.innerHTML = '';
  const session = getDisplayedSession();
  const hasMessages = Boolean(session.messages && session.messages.length);
  elements.sampleRow.classList.toggle('is-hidden', hasMessages);
  if (!session.messages || !session.messages.length) {
    renderEmptyState();
    return;
  }

  session.messages.forEach((message) => {
    if (message.role === 'assistant') {
      elements.messages.appendChild(renderAssistantMessage(message));
    } else {
      elements.messages.appendChild(renderUserMessage(message));
    }
  });

  elements.chatScroll.scrollTop = elements.chatScroll.scrollHeight;
}

function render() {
  renderSessionList();
  renderMessages();
}

function updateRetryButton() {
  elements.retryButton.hidden = !state.retryPrompt;
}

function setLoading(isLoading) {
  state.isLoading = isLoading;
  elements.sendButton.disabled = isLoading;
  elements.messageInput.disabled = isLoading;
  elements.sendButton.textContent = isLoading ? 'Sending...' : 'Send';
}

function beginDraftSessionIfNeeded(prompt) {
  if (state.activeSession) {
    return;
  }
  state.activeSession = buildDraftSession();
  state.activeSession.title = prompt.slice(0, 60) || 'New chat';
}

async function sendMessage(text) {
  const prompt = String(text || '').trim();
  if (!prompt || state.isLoading) {
    return;
  }

  beginDraftSessionIfNeeded(prompt);
  const draftSession = getDisplayedSession();
  const userMessage = createLocalMessage('user', prompt);
  const pendingAssistant = createLocalMessage('assistant', 'Working...', {
    action: 'answer',
    risk_label: 'checking',
    sections: {
      answer: 'Running retrieval, safety, and provider generation...',
      evidence: [],
      limitations: 'No final answer yet.',
      next_step: 'Wait for the response.',
    },
    citations: [],
    provider: { name: 'backend', model: 'pending' },
  });
  draftSession.messages = [...(draftSession.messages || []), userMessage, pendingAssistant];
  draftSession.updated_at = nowIso();
  draftSession.message_count = draftSession.messages.length;

  state.retryPrompt = '';
  updateRetryButton();
  render();
  setLoading(true);
  setConnectionBadge('Calling /api/chat');

  try {
    const payload = await fetchJson('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: state.activeSessionId,
        message: prompt,
        top_k: 5,
        citation_k: 3,
      }),
    });
    state.activeSessionId = payload.session_id;
    persistUiState();
    await refreshSessions(payload.session_id);
    state.retryPrompt = '';
    updateRetryButton();
    setConnectionBadge(`Connected: ${payload.provider?.name || 'provider'}`);
    elements.messageInput.value = '';
  } catch (error) {
    const failureMessage = createLocalMessage('assistant', `Request failed: ${error.message}`, {
      action: 'refuse',
      risk_label: 'request_error',
      sections: {
        answer: `Request failed: ${error.message}`,
        evidence: [],
        limitations: 'The backend could not complete this request.',
        next_step: 'Retry after checking provider configuration or network access.',
      },
      citations: [],
      provider: { name: 'backend', model: 'unavailable' },
      error: true,
    });
    draftSession.messages = draftSession.messages.filter((message) => message.message_id !== pendingAssistant.message_id);
    draftSession.messages.push(failureMessage);
    draftSession.updated_at = nowIso();
    draftSession.message_count = draftSession.messages.length;
    state.retryPrompt = prompt;
    updateRetryButton();
    render();
    setConnectionBadge('Backend error', 'error');
  } finally {
    setLoading(false);
  }
}

async function submitFeedback(messageId, feedbackType) {
  if (!state.activeSessionId || state.isLoading) {
    return;
  }
  const session = getDisplayedSession();
  const targetMessage = (session.messages || []).find((item) => item.message_id === messageId);
  if (!targetMessage || !targetMessage.metadata?.response_id) {
    return;
  }
  const responseId = targetMessage.metadata.response_id;
  let comment = '';
  if (feedbackType === 'other') {
    comment = window.prompt('Optional note for reviewers:', '') || '';
  }
  try {
    await fetchJson('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: state.activeSessionId,
        response_id: responseId,
        feedback_type: feedbackType,
        comment,
      }),
    });
    targetMessage.metadata.feedback_submitted = feedbackType;
    render();
    setConnectionBadge(`Feedback saved: ${feedbackType}`);
  } catch (error) {
    setConnectionBadge(`Feedback failed: ${error.message}`, 'error');
  }
}

function handleNewChat() {
  if (state.isLoading) {
    return;
  }
  state.activeSessionId = null;
  state.activeSession = buildDraftSession();
  state.retryPrompt = '';
  persistUiState();
  updateRetryButton();
  render();
  elements.messageInput.focus();
}

function bindEvents() {
  elements.chatForm.addEventListener('submit', (event) => {
    event.preventDefault();
    sendMessage(elements.messageInput.value);
  });

  elements.messageInput.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      sendMessage(elements.messageInput.value);
    }
  });

  elements.newChatButton.addEventListener('click', handleNewChat);
  elements.retryButton.addEventListener('click', () => {
    if (state.retryPrompt) {
      sendMessage(state.retryPrompt);
    }
  });

  document.querySelectorAll('[data-sample]').forEach((button) => {
    button.addEventListener('click', () => {
      elements.messageInput.value = button.dataset.sample || '';
      sendMessage(elements.messageInput.value);
    });
  });

  elements.messages.addEventListener('click', (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const feedbackButton = target.closest('[data-feedback-type]');
    if (!feedbackButton) {
      return;
    }
    const messageCard = feedbackButton.closest('[data-message-id]');
    if (!messageCard) {
      return;
    }
    submitFeedback(messageCard.getAttribute('data-message-id'), feedbackButton.getAttribute('data-feedback-type'));
  });
}

async function init() {
  loadUiState();
  bindEvents();
  updateRetryButton();
  try {
    await refreshSessions(state.activeSessionId);
    setConnectionBadge('Backend ready');
  } catch (error) {
    state.activeSession = buildDraftSession();
    render();
    setConnectionBadge('Backend unavailable', 'error');
    console.error(error);
  }
}

init();
