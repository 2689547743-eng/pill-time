# PillTime Requirement Coverage Check v1

- Status: `draft-for-review`
- Scope: `requirement 1-3 coverage for the local web product`
- Last updated: `2026-04-03`

## Purpose

This document maps the first three stakeholder requirements to the actual product surfaces, APIs, data files, and supporting documents inside the local PillTime web app.

The goal is to make the coverage auditable. A reviewer should be able to see:

- which page satisfies each requirement
- which API backs that page
- which source file holds the structured content
- which document explains the product intent

## Coverage Summary

For the current local MVP baseline:

- Requirement 1: `Met`
- Requirement 2: `Met`
- Requirement 3: `Met`

This assessment applies to the local website version that runs on `http://127.0.0.1:8020/`.

## Requirement Map

| Requirement | Status | Product surface | API | Data file | Supporting doc | Notes |
|---|---|---|---|---|---|---|
| `1. Defined suitability criteria for pouchable medication, including operational constraints and draft definitions of "suitable", "requires review", and "not suitable".` | `Met` | `/criteria` | `GET /api/suitability-criteria` | `data/product/suitability_criteria_v1.json` | `docs/specs/SUITABILITY_CRITERIA_v1.md` | The page exposes the three definitions, operational constraints, decision matrix, source traceability, and a quick suitability check that runs the deterministic engine. |
| `2. A few example medication lists (synthetic or fully anonymised), covering clearly suitable, borderline, and clearly unsuitable cases.` | `Met` | `/examples` | `GET /api/example-medication-lists` | `data/product/example_medication_lists_v1.json` | `docs/specs/EXAMPLE_MEDICATION_LISTS_v1.md` | The page shows six synthetic or anonymised multi-medication lists: two suitable, two requires review, and two not suitable. Each list includes expected result, rationale, rule refs, and source refs. |
| `3. A list of common customer support queries, ideally with current standard responses and escalation triggers (e.g. Q&A bank).` | `Met` | `/support-bank` | `GET /api/support-qa-bank` | `data/product/support_qa_bank_v1.jsonl` | `docs/specs/SUPPORT_QA_BANK_v1.md` | The page exposes a searchable and filterable support bank with category, canonical question, standard response, source link, escalation trigger, trigger reason, fallback action, and status. |

## Cross-Page Visibility

The structured requirement surfaces are now directly reachable from the product UI:

- the chat homepage includes a `Structured Resources` section
- `/criteria`, `/examples`, `/support-bank`, and `/review` cross-link to one another
- a reviewer does not need to discover these resources by asking the chat bot first

Relevant files:

- `web/chat/index.html`
- `web/chat/criteria.html`
- `web/chat/examples.html`
- `web/chat/support_bank.html`
- `web/chat/review.html`

## Evidence Pointers

Primary evidence bundle:

- `output/doc/requirement_coverage/coverage_api_snapshot_v1.json`
- `output/doc/requirement_coverage/README.md`

Automated verification already in the repo:

- `tests/test_web_backend.py`

Recent verification outcome:

- `python -m unittest discover -s tests -q`
- Result: `54 tests passed`

## Local Verification Steps

1. Start the local product:

```powershell
.\start_local_web.ps1
```

2. Open these pages in a browser:

- `http://127.0.0.1:8020/criteria`
- `http://127.0.0.1:8020/examples`
- `http://127.0.0.1:8020/support-bank`

3. Confirm the expected visible coverage:

- `/criteria`
  - definitions for `Suitable`, `Requires Review`, and `Not Suitable`
  - operational constraints
  - source traceability
- `/examples`
  - visible multi-medication example lists
  - classifications across all three decision groups
  - per-example rationale
- `/support-bank`
  - common support queries
  - standard responses
  - escalation triggers
  - source links

## Boundary

This document only covers stakeholder requirements `1-3`.

The separate safety boundary requirement is still governed by:

- `docs/specs/SAFETY_SPEC_v1.md`
- `docs/specs/ANSWER_POLICY_v1.md`

