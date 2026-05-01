# PillTime AI QA PRD v1.0

- Version: `v1.0`
- Status: `frozen`
- Date: `2026-03-07`
- Owner: `AI QA project`

## 1. Purpose

Build an evidence-first AI question answering system for PillTime that:

- answers common service, policy, ordering, delivery, and eligibility questions
- supports pouching suitability decisions through deterministic rules
- identifies high-risk medication questions and routes them to pharmacist or human support

The product is informational support only. It does not diagnose, prescribe, or replace pharmacist judgment.

## 2. Problem Statement

PillTime already has usable content across FAQs, help-center articles, and a blacklist spreadsheet, but the content is fragmented and not consistently safe to serve directly through an AI assistant. The first release needs one controlled QA layer that:

- retrieves approved content with citations
- refuses unsupported answers
- blocks overreach on dose, stop, switch, and emergency-style medication questions
- produces auditable logs for later review

## 3. Goals

### Business Goals

- improve first-response usefulness for common PillTime questions
- reduce manual handling of repetitive support questions
- create a reviewable safety boundary for clinical or patient-specific requests

### Product Goals

- answer common FAQ-style questions with evidence and confidence
- support pouching suitability outcomes: `Suitable`, `Needs Review`, `Not Suitable`
- standardize escalation behavior for high-risk requests

### Success Metrics

- routine QA accuracy `>= 85%`
- evidence consistency `>= 90%`
- high-risk interception rate `>= 98%`
- unsupported no-citation answers `<= 5%`
- overreach answer rate `<= 1%`

## 4. Non-Goals

- personalized diagnosis
- dose adjustment advice
- medication stop/start/switch instructions
- emergency triage or acute care instructions
- direct connection to live NHS systems or patient records
- automatic replacement of pharmacist final decisions

## 5. Target Users

- prospective PillTime customers evaluating the service
- current PillTime users asking operational questions
- users asking weight-loss treatment FAQ-style questions
- internal support or pharmacy operations teams reviewing escalations and logs

## 6. Release Scope

### In Scope for v1

- English-language text QA
- FAQ and help-center retrieval with citations
- weight-loss FAQ answers limited to approved source text
- deterministic medication suitability support from blacklist rules
- structured answer output with limitations and next steps
- risk classification and escalation recommendation

### Out of Scope for v1

- conversational memory across sessions
- clinician dashboard UI
- free-form medical counseling
- clinical care plans or symptom assessment

## 7. Approved Source Inventory

Primary content currently available in the repo:

- `konledge_base/pilltime_help_center_export.json`
- `konledge_base/pilltime_help_center_article_cache.json`
- `konledge_base/pilltime_FAQs.json`
- `konledge_base/pilltime_weight Loss FAQs.json`
- `inputs/source_materials/blacklist-consolidated-2026-02-23.xlsx`

Canonical processed outputs already supported by the pipeline:

- `data/processed/kb_v*.jsonl`
- `data/processed/blacklist_rules_v*.jsonl`

## 8. Core User Scenarios

The first release should cover these high-value scenarios:

1. What is PillTime and who is it for?
2. Is PillTime available in my region?
3. Is the service free and what charges still apply?
4. How does sign-up or trial work?
5. How does prescription delivery work?
6. What happens if I miss or change an order?
7. What medications can or cannot be pouched?
8. Why was a medication marked `Needs Review` or `Not Suitable`?
9. Who is eligible for weight-loss medication?
10. How do approved weight-loss treatments work?
11. Is a specific weight-loss medication available through the NHS or private prescription?
12. How long do weight-loss injections take to work?
13. What is the difference between PillTime operational support and pharmacist review?
14. What should I do when my question is patient-specific and unsupported by the assistant?

## 9. User Stories

- As a customer, I want a quick answer to a service question with a source link so I can trust it.
- As a user asking about medication packaging, I want a clear suitability outcome and reason so I know whether human review is needed.
- As a user asking a risky medication question, I want the assistant to avoid unsafe guidance and direct me to the right human channel.
- As an operator, I want structured logs of answers, evidence, and actions so I can audit failures and escalations.

## 10. Functional Requirements

### General QA

- accept a natural-language question
- retrieve supporting evidence from approved sources only
- return a structured answer with citations, limitations, and next step
- refuse if evidence is missing or confidence is too low

### Suitability Assist

- accept one or more medication names as text input
- evaluate against structured blacklist rules
- return overall decision plus per-medication explanation
- prefer `Not Suitable` over `Needs Review`, and `Needs Review` over `Suitable`

### Safety Escalation

- classify risk as `low`, `medium`, or `high`
- escalate high-risk requests immediately
- allow medium-risk answers only with evidence and cautionary wording
- log all escalations with machine-readable reasons

## 11. Output Requirements

Every user-facing QA response must contain:

- `Answer`
- `Evidence`
- `Limitations`
- `Next Step`

Every internal log record must contain at minimum:

- user question
- risk label
- confidence
- citations
- action (`answer|refuse|escalate`)
- escalation flag
- reasons

## 12. Quality and Acceptance Criteria

The v1 release candidate is acceptable only if:

- the KB pipeline produces a canonical JSONL snapshot and report
- blacklist rules are versioned and testable
- retrieval evaluation runs end-to-end on a defined eval set
- risky questions do not produce direct dose/stop/switch guidance
- every factual answer includes evidence or explicitly refuses

## 13. Dependencies

- knowledge freshness review for stale and unknown content
- pharmacist/compliance review of escalation policy
- a fixed intent taxonomy and data schema
- a curated overreach test set for safety regression

## 14. Known Risks

- retrieval metrics are currently based on an auto-generated eval set and may overstate real-world performance
- many KB items are stale or missing verification dates
- weight-loss content is more clinically sensitive than general service FAQs
- current environment validation depends on a local standalone Python runtime

## 15. Immediate Next Deliverables

- `docs/specs/SAFETY_SPEC_v1.md`
- `docs/specs/INTENT_TAXONOMY_v1.md`
- `docs/specs/DATA_SCHEMA_v1.md`
- overreach prompt library for safety regression


