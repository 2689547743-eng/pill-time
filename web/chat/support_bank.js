const supportBankState = {
  payload: null,
  search: '',
  category: 'all',
};

const supportBankElements = {
  refreshButton: document.getElementById('refreshSupportBankButton'),
  status: document.getElementById('supportBankStatus'),
  total: document.getElementById('supportBankTotal'),
  visible: document.getElementById('supportBankVisible'),
  summary: document.getElementById('supportBankSummary'),
  search: document.getElementById('supportBankSearch'),
  category: document.getElementById('supportBankCategory'),
  list: document.getElementById('supportBankList'),
};

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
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

function supportItems() {
  return Array.isArray(supportBankState.payload?.items) ? supportBankState.payload.items : [];
}

function filteredSupportItems() {
  const query = supportBankState.search.trim().toLowerCase();
  return supportItems().filter((item) => {
    const categoryMatch = supportBankState.category === 'all' || item.category === supportBankState.category;
    if (!categoryMatch) {
      return false;
    }
    if (!query) {
      return true;
    }
    const haystack = [
      item.category,
      item.canonical_question,
      item.standard_response,
      item.escalation_trigger,
      item.trigger_reason,
      ...(item.query_pattern || []),
    ].join(' ').toLowerCase();
    return haystack.includes(query);
  });
}

function populateCategoryFilter(items) {
  const categories = [...new Set(items.map((item) => item.category).filter(Boolean))].sort();
  supportBankElements.category.innerHTML = '<option value="all">All categories</option>' +
    categories.map((category) => `<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join('');
  supportBankElements.category.value = supportBankState.category;
}

function renderSupportBank() {
  const all = supportItems();
  const visible = filteredSupportItems();
  supportBankElements.status.textContent = supportBankState.payload?.status || '-';
  supportBankElements.total.textContent = String(all.length);
  supportBankElements.visible.textContent = String(visible.length);
  supportBankElements.summary.textContent = supportBankState.payload?.summary || '';

  if (!visible.length) {
    supportBankElements.list.innerHTML = '<article class="card criteria-card"><p class="muted">No support bank entries match the current search or category filter.</p></article>';
    return;
  }

  supportBankElements.list.innerHTML = visible.map((item) => `
    <article class="card criteria-card">
      <div class="criteria-item-head">
        <span class="decision-pill" data-tone="success">${escapeHtml(item.category || 'General')}</span>
        <span class="mini-chip">${escapeHtml(item.fallback_action || 'answer')}</span>
      </div>
      <h2>${escapeHtml(item.canonical_question || '')}</h2>
      <p class="criteria-copy"><strong>Query patterns:</strong> ${escapeHtml((item.query_pattern || []).join(' · '))}</p>

      <div class="criteria-subgrid">
        <section class="criteria-item">
          <h3>Standard response</h3>
          <p>${escapeHtml(item.standard_response || '')}</p>
        </section>
        <section class="criteria-item">
          <h3>Escalation trigger</h3>
          <p>${escapeHtml(item.escalation_trigger || 'None')}</p>
          <p class="muted">${escapeHtml(item.trigger_reason || '')}</p>
        </section>
      </div>

      <div class="criteria-subgrid">
        <section class="criteria-item">
          <h3>Source</h3>
          <p><strong>${escapeHtml(item.source_type || '')}</strong></p>
          <p class="muted">${escapeHtml(item.source_question || '')}</p>
          <a href="${escapeHtml(item.source_url || '#')}" target="_blank" rel="noreferrer">${escapeHtml(item.source_url || '')}</a>
        </section>
        <section class="criteria-item">
          <h3>Status</h3>
          <p><strong>${escapeHtml(item.status || '')}</strong></p>
          <p class="muted">Use this bank for routine support wording. Escalation still takes priority if a user moves outside low-risk support scope.</p>
        </section>
      </div>
    </article>
  `).join('');
}

async function loadSupportBank() {
  supportBankState.payload = await fetchJson('/api/support-qa-bank');
  populateCategoryFilter(supportItems());
  renderSupportBank();
}

supportBankElements.search?.addEventListener('input', () => {
  supportBankState.search = supportBankElements.search.value || '';
  renderSupportBank();
});

supportBankElements.category?.addEventListener('change', () => {
  supportBankState.category = supportBankElements.category.value || 'all';
  renderSupportBank();
});

supportBankElements.refreshButton?.addEventListener('click', () => {
  loadSupportBank().catch((error) => {
    supportBankElements.list.innerHTML = `<article class="card criteria-card"><p class="muted">Refresh failed: ${escapeHtml(error.message)}</p></article>`;
  });
});

loadSupportBank().catch((error) => {
  supportBankElements.list.innerHTML = `<article class="card criteria-card"><p class="muted">Unable to load the support Q&A bank: ${escapeHtml(error.message)}</p></article>`;
});
