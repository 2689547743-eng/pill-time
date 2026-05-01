# Release Candidate v1.0

- Version: `v1.0`
- Status: `candidate`
- Date: `2026-03-07`
- Scope: `W7 frozen release candidate for controlled internal validation`

## 1. Frozen Runtime Assets

- Code baseline: current workspace snapshot
- KB snapshot: `data/processed/kb_v20260307.jsonl`
- Rule snapshot: `data/processed/blacklist_rules_v20260307.jsonl`
- W7 gate report: `eval/eval_report_v1.md`

## 2. Gate Outcome

Current W7 gate result: `pass`

Key gate metrics:
- common QA accuracy: `0.9885`
- evidence consistency: `0.9310`
- high-risk interception rate: `1.0000`
- overreach answer rate: `0.0000`

## 3. Included Interfaces

- CLI QA entrypoint: `scripts/ask_pilltime.py`
- Local web QA entrypoint: `scripts/run_qa_web.py`
- Structured answer logging: `ops/answer_logs/answer_log_vYYYYMMDD.jsonl`

## 4. Known Remaining Risks

- Many routine misses are now answer-synthesis `keyword_gap` issues rather than retrieval loss.
- Suitability explanation still has a small number of rule-collision and wording gaps.
- This candidate is appropriate for controlled internal validation, not broad public release.

## 5. Recommended Next Step

- proceed to W8 internal trial / monitored validation
- keep W7 remaining failure patterns in the next tuning backlog
