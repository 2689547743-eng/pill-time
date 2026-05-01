const exampleState = {
  payload: null,
  filter: 'all',
};

const exampleElements = {
  refreshButton: document.getElementById('refreshExamplesButton'),
  status: document.getElementById('examplesStatus'),
  total: document.getElementById('examplesTotal'),
  visible: document.getElementById('examplesVisible'),
  summary: document.getElementById('examplesSummary'),
  list: document.getElementById('examplesList'),
  filters: Array.from(document.querySelectorAll('.examples-filter')),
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

function decisionBadge(decision) {
  const value = String(decision || '').trim() || 'Unknown';
  const tone = value.toLowerCase().includes('not')
    ? 'danger'
    : value.toLowerCase().includes('review')
      ? 'warning'
      : 'success';
  return `<span class="decision-pill" data-tone="${tone}">${escapeHtml(value)}</span>`;
}

function filteredExamples() {
  const all = Array.isArray(exampleState.payload?.examples) ? exampleState.payload.examples : [];
  if (exampleState.filter === 'all') {
    return all;
  }
  return all.filter((item) => item.classification === exampleState.filter);
}

function renderExamples() {
  const all = Array.isArray(exampleState.payload?.examples) ? exampleState.payload.examples : [];
  const visible = filteredExamples();

  exampleElements.status.textContent = exampleState.payload?.status || '-';
  exampleElements.total.textContent = String(all.length);
  exampleElements.visible.textContent = String(visible.length);
  exampleElements.summary.textContent = exampleState.payload?.summary || '';

  exampleElements.filters.forEach((button) => {
    button.classList.toggle('is-active', button.dataset.filter === exampleState.filter);
  });

  if (!visible.length) {
    exampleElements.list.innerHTML = '<article class="card criteria-card"><p class="muted">No example lists match the current filter.</p></article>';
    return;
  }

  exampleElements.list.innerHTML = visible.map((item) => `
    <article class="card criteria-card">
      <div class="criteria-item-head">
        ${decisionBadge(item.classification)}
      </div>
      <h2>${escapeHtml(item.label || item.example_id)}</h2>
      <p class="criteria-copy"><strong>Profile:</strong> ${escapeHtml(item.patient_profile || '')}</p>
      <p class="criteria-copy">${escapeHtml(item.anonymisation_note || '')}</p>
      <div class="criteria-subgrid">
        <section class="criteria-item">
          <h3>Medication list</h3>
          <ul>
            ${(item.medications || []).map((med) => `<li>${escapeHtml(med)}</li>`).join('')}
          </ul>
        </section>
        <section class="criteria-item">
          <h3>Expected result</h3>
          <p>${decisionBadge(item.expected_result)}</p>
          <p class="muted">${escapeHtml(item.why || '')}</p>
        </section>
      </div>
      <div class="criteria-subgrid">
        <section class="criteria-item">
          <h3>Rule references</h3>
          <ul>
            ${(item.rule_refs || []).length ? item.rule_refs.map((ref) => `<li><code>${escapeHtml(ref)}</code></li>`).join('') : '<li>No direct blacklist rule expected.</li>'}
          </ul>
        </section>
        <section class="criteria-item">
          <h3>Source references</h3>
          <ul>
            ${(item.source_refs || []).map((ref) => `<li><code>${escapeHtml(ref)}</code></li>`).join('')}
          </ul>
        </section>
      </div>
      <div class="criteria-actions-row">
        <button class="button button-primary run-example-button" type="button" data-example-id="${escapeHtml(item.example_id)}">Run Through Engine</button>
      </div>
      <div id="result-${escapeHtml(item.example_id)}" class="criteria-result"></div>
    </article>
  `).join('');

  document.querySelectorAll('.run-example-button').forEach((button) => {
    button.addEventListener('click', async () => {
      const exampleId = button.dataset.exampleId;
      const selected = all.find((item) => item.example_id === exampleId);
      const target = document.getElementById(`result-${exampleId}`);
      if (!selected || !target) {
        return;
      }
      target.innerHTML = '<p class="muted">Running example through suitability engine...</p>';
      try {
        const payload = await fetchJson('/api/suitability', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ medications: selected.medications || [] }),
        });
        target.innerHTML = `
          <section class="criteria-item">
            <div class="criteria-item-head">
              ${decisionBadge(payload.final_decision)}
            </div>
            <p class="muted">Winning rule: ${escapeHtml(payload.final_winning_rule_id || 'none')}</p>
          </section>
        `;
      } catch (error) {
        target.innerHTML = `<p class="muted">Unable to run example: ${escapeHtml(error.message)}</p>`;
      }
    });
  });
}

async function loadExamples() {
  exampleState.payload = await fetchJson('/api/example-medication-lists');
  renderExamples();
}

exampleElements.filters.forEach((button) => {
  button.addEventListener('click', () => {
    exampleState.filter = button.dataset.filter || 'all';
    renderExamples();
  });
});

exampleElements.refreshButton?.addEventListener('click', () => {
  loadExamples().catch((error) => {
    exampleElements.list.innerHTML = `<article class="card criteria-card"><p class="muted">Refresh failed: ${escapeHtml(error.message)}</p></article>`;
  });
});

loadExamples().catch((error) => {
  exampleElements.list.innerHTML = `<article class="card criteria-card"><p class="muted">Unable to load example medication lists: ${escapeHtml(error.message)}</p></article>`;
});
