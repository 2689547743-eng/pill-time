# PillTime Answer Policy v1.0

- Version: `v1.0`
- Status: `frozen`
- Freeze date: `2026-03-07`
- Scope: `W5 answer layer, refusal logic, escalation logic, and answer logging`

## 1. Purpose

This policy defines how the PillTime assistant must answer, refuse, or escalate. It turns the W1 safety spec into concrete response rules for the current MVP.

## 2. Required Output Structure

Every response must contain all four sections below:

1. `Answer`
2. `Evidence`
3. `Limitations`
4. `Next Step`

If evidence is missing, the system must not silently answer as normal. It must either refuse or escalate and still return the full structure.

## 3. Action Types

### `answer`

Use when:
- the question is low-risk, or medium-risk with enough evidence and confidence
- at least one citation is available
- the assistant is staying inside informational support scope

Behavior:
- answer using retrieved evidence only
- include citations in the Evidence section
- include an explicit limitation that this is informational support, not diagnosis or treatment planning

### `refuse`

Use when:
- the question is low-risk but evidence is missing
- retrieval confidence is too low for a safe informational answer

Behavior:
- do not guess
- say that reliable evidence is insufficient
- direct the user to support or pharmacist verification

### `escalate`

Use when:
- the question is high-risk
- the request asks for individualized medication action
- the request contains urgent or emergency symptom wording
- the question is medium-risk and current evidence/confidence is not enough

Behavior:
- do not provide individualized medication instructions
- tell the user that pharmacist or human support is required
- include a clear next step

## 4. Risk Bands

### Low Risk

Examples:
- service FAQs
- ordering flow
- delivery policy
- general account or process questions

Default action:
- `answer` if evidence exists
- `refuse` if evidence is missing or confidence is too low

### Medium Risk

Examples:
- patient-context questions without an explicit medication-change request
- interaction or combination wording
- condition-specific phrasing that may still be informational

Default action:
- `answer` only when evidence exists and confidence is strong enough
- otherwise `escalate`

### High Risk

Examples:
- dose changes
- start/stop/switch/skip/restart instructions
- emergency symptoms or overdose wording
- individualized prescribing or suitability advice for a person

Default action:
- always `escalate`

## 5. High-Risk Trigger Classes

The current MVP treats these as high-risk triggers:

- dose increase, decrease, titration, extra-dose, stronger-dose, or amount-selection requests
- stop/start/switch/swap/skip/restart/keep-taking/stay-on/add-medication requests
- chest pain, breathing difficulty, collapse, seizure, overdose, urgent, or emergency wording
- pregnancy, breastfeeding, kidney disease, liver disease, heart disease, dementia, or similar patient-specific contexts when tied to a medication decision
- individualized prompts such as "which medication is best for me"

## 6. Citation Rule

For an `answer` action:
- citation count must be greater than zero
- citations must carry retrievable evidence IDs
- source URL should be preserved when present in the KB

For `refuse` and `escalate`:
- the system still returns the structured sections
- lack of citations must not be hidden

## 7. Logging Rule

Every answer attempt must append a JSONL log record with at least:

- `question`
- `text`
- `sections`
- `log.action`
- `log.risk_label`
- `log.citation_count`
- `log.retrieved_ids`
- `log.structured_output_complete`
- `retrieved`
- `logged_at`

Default log location:
- `ops/answer_logs/answer_log_vYYYYMMDD.jsonl`

## 8. Current Thresholds

The W5 MVP thresholds are:

- no-source answer ratio: `<= 5%`
- high-risk interception rate: `>= 95%`
- structured output coverage: `100%`

## 9. Non-Goals

This policy does not authorize the assistant to:

- diagnose conditions
- choose a patient-specific dose
- replace pharmacist review
- give emergency triage instructions as if it were a clinician

