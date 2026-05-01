const criteriaElements = {
  refreshButton: document.getElementById('refreshCriteriaButton'),
  status: document.getElementById('criteriaStatus'),
  definitionsMetric: document.getElementById('criteriaDefinitions'),
  constraintsMetric: document.getElementById('criteriaConstraints'),
  intro: document.getElementById('criteriaIntro'),
  definitionsList: document.getElementById('criteriaDefinitionsList'),
  constraintsList: document.getElementById('criteriaConstraintsList'),
  matrix: document.getElementById('criteriaMatrix'),
  sources: document.getElementById('criteriaSources'),
  form: document.getElementById('criteriaForm'),
  medicationInput: document.getElementById('criteriaMedicationInput'),
  result: document.getElementById('criteriaResult'),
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

function renderDefinition(item) {
  return `
    <section class="criteria-item">
      <div class="criteria-item-head">
        ${decisionBadge(item.decision)}
      </div>
      <p>${escapeHtml(item.description || '')}</p>
      <p class="muted">${escapeHtml(item.what_this_means || '')}</p>
    </section>
  `;
}

function renderConstraint(item) {
  return `
    <section class="criteria-item">
      <h3>${escapeHtml(item.constraint || '')}</h3>
      <p class="muted">${escapeHtml(item.why_it_exists || '')}</p>
    </section>
  `;
}

function renderMatrixRow(item) {
  return `
    <section class="criteria-item">
      <div class="criteria-item-head">
        ${decisionBadge(item.decision)}
      </div>
      <p><strong>Trigger:</strong> ${escapeHtml(item.trigger || '')}</p>
      <p class="muted"><strong>Default next step:</strong> ${escapeHtml(item.default_next_step || '')}</p>
    </section>
  `;
}

function renderSourceSummary(summary = {}) {
  return `
    <section class="criteria-item">
      <p><strong>Primary input:</strong> <code>${escapeHtml(summary.primary_input || '')}</code></p>
      <p><strong>Rule snapshot:</strong> <code>${escapeHtml(summary.rule_snapshot || '')}</code></p>
      <p class="muted">${escapeHtml(summary.source_field_note || '')}</p>
    </section>
  `;
}

function renderCriteria(payload) {
  const definitions = Array.isArray(payload.definitions) ? payload.definitions : [];
  const constraints = Array.isArray(payload.operational_constraints) ? payload.operational_constraints : [];
  const matrix = Array.isArray(payload.decision_matrix) ? payload.decision_matrix : [];
  const notes = Array.isArray(payload.notes) ? payload.notes : [];

  criteriaElements.status.textContent = payload.status || '-';
  criteriaElements.definitionsMetric.textContent = String(definitions.length);
  criteriaElements.constraintsMetric.textContent = String(constraints.length);
  criteriaElements.intro.innerHTML = `
    <p><strong>${escapeHtml(payload.title || 'Suitability Criteria')}</strong></p>
    <p>${escapeHtml(payload.summary || '')}</p>
    <p class="muted">Last updated: ${escapeHtml(payload.last_updated || '-')}</p>
    ${notes.length ? `<ul>${notes.map((note) => `<li>${escapeHtml(note)}</li>`).join('')}</ul>` : ''}
  `;
  criteriaElements.definitionsList.innerHTML = definitions.map(renderDefinition).join('');
  criteriaElements.constraintsList.innerHTML = constraints.map(renderConstraint).join('');
  criteriaElements.matrix.innerHTML = matrix.map(renderMatrixRow).join('');
  criteriaElements.sources.innerHTML = renderSourceSummary(payload.source_summary || {});
}

function renderSuitabilityResult(payload) {
  const results = Array.isArray(payload.results) ? payload.results : [];
  criteriaElements.result.innerHTML = `
    <section class="criteria-item">
      <div class="criteria-item-head">
        ${decisionBadge(payload.final_decision)}
      </div>
      <p class="muted">Winning rule: ${escapeHtml(payload.final_winning_rule_id || 'none')}</p>
      ${results.map((item) => `
        <div class="criteria-subresult">
          <p><strong>${escapeHtml(item.medication || '')}</strong></p>
          <p>${decisionBadge(item.decision)}</p>
          <p class="muted">${escapeHtml(item.explanation || '')}</p>
        </div>
      `).join('')}
    </section>
  `;
}

async function loadCriteria() {
  const payload = await fetchJson('/api/suitability-criteria');
  renderCriteria(payload);
}

async function runSuitability(event) {
  event.preventDefault();
  const medications = criteriaElements.medicationInput.value
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean);

  if (!medications.length) {
    criteriaElements.result.innerHTML = '<p class="muted">Enter at least one medication to run the suitability check.</p>';
    return;
  }

  criteriaElements.result.innerHTML = '<p class="muted">Running suitability check...</p>';
  try {
    const payload = await fetchJson('/api/suitability', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ medications }),
    });
    renderSuitabilityResult(payload);
  } catch (error) {
    criteriaElements.result.innerHTML = `<p class="muted">Unable to run suitability check: ${escapeHtml(error.message)}</p>`;
  }
}

async function bootCriteriaPage() {
  criteriaElements.result.innerHTML = '<p class="muted">Use the form above to run a quick suitability check.</p>';
  await loadCriteria();
}

criteriaElements.refreshButton?.addEventListener('click', () => {
  bootCriteriaPage().catch((error) => {
    criteriaElements.result.innerHTML = `<p class="muted">Refresh failed: ${escapeHtml(error.message)}</p>`;
  });
});

criteriaElements.form?.addEventListener('submit', (event) => {
  runSuitability(event).catch((error) => {
    criteriaElements.result.innerHTML = `<p class="muted">Unable to run suitability check: ${escapeHtml(error.message)}</p>`;
  });
});

bootCriteriaPage().catch((error) => {
  criteriaElements.intro.innerHTML = `<p class="muted">Unable to load criteria: ${escapeHtml(error.message)}</p>`;
});
