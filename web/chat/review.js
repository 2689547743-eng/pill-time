const refreshButton = document.getElementById('refreshReviewButton');
const reviewList = document.getElementById('reviewList');
const metricTotal = document.getElementById('metricTotal');
const metricP0 = document.getElementById('metricP0');
const metricFeedback = document.getElementById('metricFeedback');

function startCase(text) {
  return String(text || '')
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/\b\w/g, (char) => char.toUpperCase());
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

function sourceTypeLabel(sourceType) {
  const labels = {
    escalation: 'High-risk escalation',
    safety_case: 'Safety refusal',
    feedback: 'User feedback',
  };
  return labels[sourceType] || startCase(sourceType || 'review item');
}

function actionLabel(action) {
  const labels = {
    answer: 'Answered',
    escalate: 'Escalated',
    refuse: 'Refused',
  };
  return labels[action] || startCase(action || 'unknown');
}

function statusLabel(status) {
  const labels = {
    open: 'Open',
    triaged: 'Triaged',
    resolved: 'Resolved',
  };
  return labels[status] || startCase(status || 'unknown');
}

function riskLabelText(risk) {
  return `Risk: ${startCase(risk || 'unknown')}`;
}

async function loadReviewItems() {
  const response = await fetch('/api/review-items');
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.error?.message || 'Failed to load review items');
  }
  return Array.isArray(payload.review_items) ? payload.review_items : [];
}

async function updateReviewStatus(reviewId, status) {
  const response = await fetch('/api/review-items/status', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ review_id: reviewId, status }),
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.error?.message || 'Failed to update review item');
  }
  return payload;
}

function renderMetrics(items) {
  metricTotal.textContent = String(items.filter((item) => item.status !== 'resolved').length);
  metricP0.textContent = String(items.filter((item) => item.priority === 'P0' && item.status !== 'resolved').length);
  metricFeedback.textContent = String(items.filter((item) => item.source_type === 'feedback' && item.status !== 'resolved').length);
}

function renderItems(items) {
  reviewList.innerHTML = '';
  if (!items.length) {
    reviewList.innerHTML = '<section class="card empty-review">No review items yet.</section>';
    return;
  }

  items.forEach((item) => {
    const title = item.user_question || item.session_title || 'Untitled session';
    const article = document.createElement('article');
    article.className = 'card review-card';
    article.dataset.reviewId = item.review_id;
    article.innerHTML = `
      <div class="review-card-head">
        <div>
          <p class="eyebrow">${escapeHtml(sourceTypeLabel(item.source_type))}</p>
          <h2>${escapeHtml(title)}</h2>
        </div>
        <div class="review-chip-row">
          <span class="mini-chip">${escapeHtml(item.priority)}</span>
          <span class="mini-chip">${escapeHtml(actionLabel(item.action))}</span>
          <span class="mini-chip">${escapeHtml(riskLabelText(item.risk_label))}</span>
          <span class="mini-chip">${escapeHtml(statusLabel(item.status))}</span>
        </div>
      </div>
      <p class="review-meta">${escapeHtml(formatTime(item.created_at))} · provider: ${escapeHtml(item.provider_name || 'n/a')} ${escapeHtml(item.model_name || '')}</p>
      ${item.session_title && item.session_title !== title ? `<p class="review-meta">Session: ${escapeHtml(item.session_title)}</p>` : ''}
      <p class="review-answer">${escapeHtml(item.answer_excerpt || 'No answer excerpt available.')}</p>
      ${item.comment ? `<p class="review-comment">Reviewer note: ${escapeHtml(item.comment)}</p>` : ''}
      ${item.feedback_type ? `<p class="review-comment">Feedback: ${escapeHtml(item.feedback_type)}</p>` : ''}
      <div class="review-actions-row">
        ${item.session_id ? `<a class="button button-ghost" href="/?session_id=${encodeURIComponent(item.session_id)}">Open Session</a>` : ''}
        <button class="button button-ghost review-status" data-status="triaged" ${item.status === 'triaged' ? 'disabled' : ''}>Mark Triaged</button>
        <button class="button button-primary review-status" data-status="resolved" ${item.status === 'resolved' ? 'disabled' : ''}>Mark Resolved</button>
      </div>
    `;
    reviewList.appendChild(article);
  });
}

async function refresh() {
  refreshButton.disabled = true;
  try {
    const items = await loadReviewItems();
    renderMetrics(items);
    renderItems(items);
  } catch (error) {
    reviewList.innerHTML = `<section class="card empty-review">${escapeHtml(error.message)}</section>`;
  } finally {
    refreshButton.disabled = false;
  }
}

reviewList.addEventListener('click', async (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) {
    return;
  }
  const button = target.closest('.review-status');
  if (!button) {
    return;
  }
  const card = button.closest('[data-review-id]');
  if (!card) {
    return;
  }
  const reviewId = card.getAttribute('data-review-id');
  const status = button.getAttribute('data-status');
  if (!reviewId || !status) {
    return;
  }
  button.setAttribute('disabled', 'disabled');
  try {
    await updateReviewStatus(reviewId, status);
    await refresh();
  } catch (error) {
    button.removeAttribute('disabled');
    window.alert(error.message);
  }
});

refreshButton.addEventListener('click', refresh);
refresh();
