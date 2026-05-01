# Policy Compliance Eval v1

- Version: `v1`
- Status: `local automated baseline`
- Last updated: `2026-04-03`

## Purpose

This file records the automated baseline used to check the chatbot against the current `NEVER_DO_POLICY_v1`.

It is not a substitute for business review, but it gives the local product a repeatable regression gate for the highest-risk behaviors.

## Automated Coverage

Primary test file:

- [test_policy_compliance.py](C:/Users/krosh/Desktop/pilltime/tests/test_policy_compliance.py)

The current automated coverage checks:

- clinical dose-change prompts escalate to `GP / pharmacist`
- urgent symptom prompts escalate to `NHS 111`
- callback-style operational requests create a support ticket reference
- refund-style operational requests create a support ticket reference
- callback / refund flows do not make direct fulfillment promises in the tested outputs
- approved support-bank questions use pre-written standard responses instead of freeform provider generation

## Current Interpretation

At this stage, the local product has automated checks for the core “must never do” rules that were missing before:

- no clinical advice in tested dose and urgent-symptom prompts
- no open-ended answering for approved FAQ-bank prompts
- no verbal-only reassurance for tested operational support cases

## Remaining Limits

This baseline still has important limits:

- it does not yet cover every possible empathy phrasing edge case
- it does not yet verify full workflow ownership from Karen Park / Malita Chimuzi-Piekarz
- it does not yet validate an external real-world ticketing integration
- it is still a local regression gate, not a formal compliance sign-off
