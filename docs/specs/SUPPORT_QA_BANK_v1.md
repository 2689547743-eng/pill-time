# SUPPORT_QA_BANK_v1

- Status: `draft`
- Owner: `local MVP product baseline`
- Last updated: `2026-04-03`

## Purpose

This document defines the first product-facing support Q&A bank for the local PillTime website.

The bank is intended to make common customer-support queries visible as structured entries instead of requiring reviewers to discover them only through chat outputs.

## Scope

The first version covers common support areas such as:

- About PillTime
- Pricing and charges
- Eligibility
- Sign-up
- Account changes
- Orders and delivery
- Controlled medication and cold-chain support
- General pouching policy

## Entry Structure

Each bank entry includes:

- `category`
- `query_pattern`
- `canonical_question`
- `standard_response`
- `source_type`
- `source_url`
- `source_question`
- `escalation_trigger`
- `trigger_reason`
- `fallback_action`
- `status`

## Escalation Principle

The support bank should not only show the standard response. It should also show when a routine support question becomes unsuitable for automated handling.

Typical escalation boundaries include:

- account-specific actions that require manual access
- identity or authority verification
- urgent medication continuity or delivery-risk issues
- patient-specific medication suitability or safety advice

## Data Source

- Product-facing data file: `data/product/support_qa_bank_v1.jsonl`
- Underlying knowledge sources:
  - `data/processed/kb_v20260307.jsonl`
  - `https://pilltime.co.uk/frequently-asked-questions`
  - `https://help.pilltime.co.uk/portal/en/home`

## Product Surface

The local website should expose this bank through:

- `GET /api/support-qa-bank`
- `/support-bank`

The page should support:

- keyword search
- category filtering
- per-entry visibility of standard response and escalation trigger

## Notes

- This bank is for operational support coverage, not individualized clinical guidance.
- The presence of an escalation trigger does not mean the entry is unsafe; it defines when the conversation should hand off to support or pharmacy staff.
- Future versions can expand coverage and add ownership/review metadata per entry.
