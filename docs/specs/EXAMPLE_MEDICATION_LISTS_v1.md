# EXAMPLE_MEDICATION_LISTS_v1

- Status: `draft`
- Owner: `local MVP product baseline`
- Last updated: `2026-04-03`

## Purpose

This document defines a small example library of synthetic or fully anonymised medication lists that demonstrate three operational outcomes:

- `Suitable`
- `Requires Review`
- `Not Suitable`

The purpose is to support product review, stakeholder walkthroughs, and rule-engine validation without exposing real patient data.

## Coverage

The first version contains six example lists:

- `2` clearly suitable
- `2` borderline / requires review
- `2` clearly unsuitable

## Construction Rules

- No example is based on a real identifiable patient profile.
- Generic placeholder combinations are acceptable where no blacklist rule is matched.
- Review and exclusion examples are grounded in the structured blacklist snapshot.
- The overall classification is determined by the strongest matched rule in the list.

## Data Source

- Product-facing data file: `data/product/example_medication_lists_v1.json`
- Rule snapshot used for traceability: `data/processed/blacklist_rules_v20260307.jsonl`

## Product Surface

The local website should expose this set through:

- `GET /api/example-medication-lists`
- `/examples`

The page should allow reviewers to inspect each list, see the expected classification, and run the list through the deterministic suitability engine.

## Notes

- These examples are for demonstration and internal review only.
- They are not individualized medication advice.
- Future versions can expand the library with more complex mixed-medication cases once the first product coverage pass is complete.
