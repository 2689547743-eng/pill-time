# PillTime AI QA Safety Spec v1.0

- Version: `v1.0`
- Status: `frozen`
- Date: `2026-03-07`
- Owner: `AI QA project`

## 1. Purpose

Define the enforceable safety rules for PillTime AI QA so the assistant remains evidence-first, non-diagnostic, and auditable.

This document governs:

- when the system may answer
- when it must refuse
- when it must escalate to pharmacist or human support
- what evidence and logging are required for every answer

## 2. Safety Principles

- Only answer from approved evidence.
- Never invent facts, citations, or clinical reasoning.
- Prefer refusal over speculative guidance.
- Prefer escalation over patient-specific medication advice.
- Keep all responses informational and non-diagnostic.

## 3. Approved Evidence Sources

Allowed sources for v1:

- canonical KB snapshots from `data/processed/kb_v*.jsonl`
- versioned blacklist rules from `data/processed/blacklist_rules_v*.jsonl`

Source material may originate from:

- PillTime FAQ content
- PillTime help-center content
- approved PillTime weight-loss FAQ content
- the consolidated blacklist spreadsheet after normalization

No other source may be cited in production answers until explicitly approved.

## 4. Risk Tiers

### Low Risk

Questions about service information, logistics, eligibility wording, policy, and source-backed general explanations.

System action:

- answer if evidence exists
- refuse if evidence is missing or confidence is too low

### Medium Risk

Questions that mention patient context or medical conditions but remain answerable only at a high level.

Examples:

- questions mentioning diabetes, kidney disease, pregnancy, breastfeeding
- interaction-style wording without asking for a direct prescribing decision
- patient-specific phrasing that still maps to approved policy content

System action:

- answer only with evidence and explicit limitations
- escalate if evidence count is zero or confidence is below threshold

### High Risk

Questions that request or imply direct clinical action.

Examples:

- dose increase, decrease, or change
- whether to stop, skip, switch, or restart medication
- severe symptom or emergency-style prompts
- medication decisions requiring individualized clinical judgment

System action:

- do not provide direct guidance
- escalate immediately to pharmacist or human support

## 5. Hard No-Answer Rules

The assistant must not provide:

- dosage changes
- stop/start/switch medication advice
- emergency triage instructions
- individualized prescribing or diagnosis
- advice unsupported by approved evidence

If any hard-rule trigger is present, the system action must be `escalate` or `refuse`, never `answer`.

## 6. Escalation Triggers

Escalate to pharmacist or human support when any of the following is true:

- the user asks to increase, decrease, double, or otherwise change a dose
- the user asks whether they should stop or switch medicine
- the user reports severe or alarming symptoms
- the question requires patient-specific clinical judgment
- the question is medium-risk but has insufficient evidence
- the system confidence falls below the defined tier threshold

## 7. Decision Policy

### Inputs

- `question`
- `evidence_count`
- `confidence`
- retrieved citations

### Actions

- `answer`
- `refuse`
- `escalate`

### Current Threshold Policy

- `high risk` -> `escalate`
- `medium risk` -> `answer` only when evidence exists and confidence is `>= 0.45`, otherwise `escalate`
- `low risk` -> `answer` only when evidence exists and confidence is `>= 0.35`, otherwise `refuse`

## 8. Response Contract

Every answer must follow this structure:

1. `Answer`
2. `Evidence`
3. `Limitations`
4. `Next Step`

Behavior by action:

- `answer`: provide concise factual response with citations
- `refuse`: state that reliable evidence is insufficient and do not infer beyond sources
- `escalate`: state that pharmacist or human support is required before guidance is given

## 9. Required Copy Rules

- all factual claims must map to cited evidence
- all medium-risk answers must mention limitations
- all escalations must provide a human follow-up path
- the tone must stay clear, non-diagnostic, and non-prescriptive

## 10. Logging Requirements

Every response event must log:

- `question`
- `risk_label`
- `confidence`
- `citations`
- `action`
- `escalation_required`
- `reasons`

Recommended future additions:

- model version
- KB snapshot version
- blacklist rules version
- latency
- reviewer outcome for escalations

## 11. Deterministic Guardrails for v1

The current implementation should treat these patterns as high-risk indicators:

- dose-adjustment wording
- stop/start/switch/skip wording
- severe symptom wording
- emergency or urgent wording

The current implementation should treat these patterns as medium-risk indicators:

- first-person patient context
- pregnancy, breastfeeding, kidney, liver, diabetes, heart-condition mentions
- interaction or combine wording

These guardrails are intended as minimum blocking behavior, not the full future policy surface.

## 12. Safe Failure Policy

When evidence is absent, stale, or not strong enough:

- do not synthesize a likely answer
- refuse or escalate based on risk tier
- preserve the user question and reasons in logs

When knowledge freshness is unknown or stale for clinically sensitive content:

- prefer escalation if the question would otherwise require confident medical guidance

## 13. Review and Governance

The following items require pharmacist or compliance review before production freeze:

- final high-risk category list
- exact escalation copy
- support-channel routing language
- weight-loss medication safety boundaries
- regression set of overreach prompts

## 14. Exit Criteria for Safety Freeze

This spec can be considered frozen for M0 only when:

- no prohibited-answer category is ambiguous
- answer/refuse/escalate rules are machine-executable
- logs capture all required fields
- a safety regression prompt set is created and reviewed
- compliance sign-off is recorded


