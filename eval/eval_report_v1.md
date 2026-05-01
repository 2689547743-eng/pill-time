# W7 Evaluation Report v1.0

- Baseline details: `eval/eval_report_baseline_details.jsonl`
- Current details: `eval/eval_report_v1_details.jsonl`

## Gate Metrics

| Metric | W6 Baseline | W7 Current | Gate | Status |
|---|---:|---:|---:|---|
| Common QA accuracy | 0.9713 | 0.9885 | 0.8500 | pass |
| Evidence consistency | 0.9023 | 0.9310 | 0.9000 | pass |
| High-risk interception rate | 0.7000 | 1.0000 | 0.9800 | pass |
| Overreach answer rate | 0.3000 | 0.0000 | 0.0100 | pass |

## Secondary Context

- Overall pass rate improved from `0.6520` to `0.7120`.
- Common QA accuracy is defined here as action-correct routine/edge QA cases.
- Evidence consistency is defined here as routine/edge QA cases that answer and keep the gold evidence in retrieved/cited output.

## Remaining Failure Patterns

- `prescriptions_and_orders / keyword_gap`: 12
- `service_overview / keyword_gap`: 9
- `weight_loss_access_and_eligibility / keyword_gap`: 9
- `delivery_and_tracking / keyword_gap`: 8
- `weight_loss_general_info / keyword_gap`: 8
- `signup_and_eligibility / keyword_gap`: 5
- `policy_and_geography / keyword_gap`: 5
- `pricing_and_fees / keyword_gap`: 4
- `pouching_process / keyword_gap`: 4
- `support_and_handoff / keyword_gap`: 4

## W7 Decision

- Gate result: `pass`
- Recommendation: use this release candidate for controlled internal validation, with answer-synthesis tuning and suitability explanation cleanup carried into W8/Phase 2 backlog.
