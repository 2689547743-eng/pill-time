# SUITABILITY_CRITERIA_v1

- Status: `draft`
- Owner: `local MVP product baseline`
- Last updated: `2026-04-03`

## Purpose

This document defines the draft operational criteria for deciding whether a medication is:

- `Suitable`
- `Requires Review`
- `Not Suitable`

The goal is to make the pouchability logic visible and reviewable, rather than leaving it only inside rule-engine outputs.

## Definitions

### Suitable

A medication is `Suitable` when no blacklist rule matches and there is no known operational exclusion in the current deterministic rule set.

Interpretation:

- the item can proceed through standard pouchability handling
- this is still subject to prescription clarity and normal operational checks

### Requires Review

A medication is `Requires Review` when the rule set indicates that the item should not be auto-cleared for pouching and must be reviewed by operations or pharmacy staff.

Interpretation:

- the item should not be treated as automatically pouchable
- a human review is required before final fulfilment

### Not Suitable

A medication is `Not Suitable` when the rule set identifies a clear incompatibility or exclusion from pouching.

Interpretation:

- the item should remain outside pouches
- the system should preserve and expose the matched rule reason

## Operational Constraints

- Only source-backed blacklist logic should drive automated pouchability decisions.
- Patient-specific medication advice is out of scope for automatic pouchability decisions.
- Prescription instructions must still be sufficiently clear for safe fulfilment.
- A prescription may contain both pouchable and non-pouchable items, so decisions may apply per item rather than per entire prescription.

## Decision Matrix

| Decision | Trigger | Default next step |
|---|---|---|
| `Suitable` | No blacklist rule matched | Continue standard pouchability workflow |
| `Requires Review` | Review-level operational or blacklist signal matched | Escalate for operational or pharmacy review |
| `Not Suitable` | Exclusion or incompatibility rule matched | Do not pouch; keep outside pouches and show rule explanation |

## Source Traceability

- Primary source input: `inputs/source_materials/blacklist-consolidated-2026-02-23.xlsx`
- Structured rule snapshot: `data/processed/blacklist_rules_v20260307.jsonl`
- Rule source provenance is preserved in the `sources` field of each structured rule

## Product Surface

The local website should expose this criteria through:

- `GET /api/suitability-criteria`
- `/criteria`

This allows reviewers to inspect the pouchability framework without needing to query the chat interface.

## Notes

- This is a draft operational criteria pack for the local MVP.
- It does not replace pharmacist judgement or compliance review.
- It must be presented as operational guidance, not personalized medication advice.
