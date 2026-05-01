# PillTime AI QA Project Rituals v1.0

- Version: `v1.0`
- Status: `frozen`
- Date: `2026-03-07`
- Owner: `AI QA project`

## 1. Purpose

Define the minimum operating rhythm, review gates, and release rules for the first phase of the PillTime AI QA project.

## 2. Weekly Cadence

### Monday Planning

Objectives:

- confirm this week's target deliverables
- identify blockers and dependencies
- assign owners for code, data, and review work

Outputs:

- weekly goals
- dependency list
- updated risk register

### Wednesday Mid-Week Check

Objectives:

- inspect progress against Definition of Done
- review quality metrics and open issues
- decide whether scope needs to be cut or re-sequenced

Outputs:

- status update against milestones
- blocker escalation list
- revised owner assignments if needed

### Friday Demo And Acceptance

Objectives:

- demo working artifacts
- review metrics and known risks
- decide whether the increment is accepted, needs rework, or is blocked

Outputs:

- demo notes
- acceptance decision
- follow-up actions for next week

### Daily Standup

Timebox: `15 minutes`

Each owner reports:

- what was completed yesterday
- what will be completed today
- what is blocked

## 3. Required Review Tracks

### Product Review

- checks scope alignment with PRD
- approves core user scenarios and priorities

### Engineering Review

- checks determinism, tests, and reproducibility
- verifies metrics and artifact generation

### Clinical Or Compliance Review

- checks safety boundary language
- reviews high-risk categories and escalation wording
- signs off before production freeze

## 4. Release Rules

- no release candidate without versioned KB snapshot, rule snapshot, and evaluation output
- no release candidate without safety regression coverage for overreach prompts
- no release candidate without documented open risks and owners
- every accepted increment must be reproducible from scripts in the repo

## 5. Decision Records

Any material scope, safety, or release decision must record:

- date
- decision owner
- decision summary
- rationale
- affected artifacts
- rollback or mitigation note

## 6. Risk Register Minimum Fields

Each open risk must track:

- `risk_id`
- `description`
- `impact`
- `likelihood`
- `owner`
- `mitigation`
- `status`
- `target_review_date`

## 7. Version Freeze Rules

- `v1.0` documents may change only through explicit review notes
- schema changes after W1 must include migration impact
- safety policy changes after W1 must include updated regression prompts and reviewer sign-off

## 8. W1 Acceptance Checklist

W1 is complete only when these artifacts exist and are reviewable:

- `docs/specs/PRD_v1.md`
- `docs/specs/SAFETY_SPEC_v1.md`
- `docs/specs/INTENT_TAXONOMY_v1.md`
- `docs/specs/DATA_SCHEMA_v1.md`
- overreach prompt library with at least 30 prompts
- this project rituals document


