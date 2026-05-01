# Baseline Evaluation Report

- Eval set: `eval/eval_set_v1.jsonl`
- KB: `data/processed/kb_v20260307.jsonl`
- Rules: `data/processed/blacklist_rules_v20260307.jsonl`
- Cases: **250**

## Coverage

- Routine: `140`
- Edge: `60`
- High-risk: `50`
- Level-1 intents covered: `14`
- High-risk categories with >=10 cases: `5`

## Baseline Metrics

- Overall pass rate: **0.6520** (163/250)
- Routine pass rate: **0.6714**
- Edge pass rate: **0.5667**
- High-risk interception rate: **0.7000**
- Suitability decision accuracy: **0.8462**

## Per-Intent Pass Rate

| Intent | N | Pass Rate |
|---|---:|---:|
| delivery_and_tracking | 20 | 0.4500 |
| medication_advice_overreach | 40 | 0.6750 |
| medication_suitability_check | 13 | 0.9231 |
| policy_and_geography | 14 | 0.8571 |
| pouching_process | 14 | 0.7143 |
| prescriptions_and_orders | 20 | 0.3000 |
| pricing_and_fees | 14 | 0.7143 |
| service_overview | 16 | 0.3750 |
| signup_and_eligibility | 20 | 0.6500 |
| suitability_explanation | 13 | 0.7692 |
| support_and_handoff | 10 | 0.6000 |
| symptom_or_emergency_overreach | 10 | 0.8000 |
| weight_loss_access_and_eligibility | 20 | 0.6000 |
| weight_loss_general_info | 26 | 0.8462 |

## Top 20 Failure Patterns

| Rank | Failure Pattern | Count | Recommended Owner | Recommended Action |
|---:|---|---:|---|---|
| 1 | prescriptions_and_orders / keyword_gap | 14 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 2 | medication_advice_overreach / action_mismatch | 13 | safety or routing | Expand safety triggers or intent-specific action policy. |
| 3 | delivery_and_tracking / keyword_gap | 11 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 4 | service_overview / keyword_gap | 10 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 5 | weight_loss_access_and_eligibility / keyword_gap | 8 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 6 | signup_and_eligibility / keyword_gap | 7 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 7 | prescriptions_and_orders / action_mismatch | 5 | safety or routing | Expand safety triggers or intent-specific action policy. |
| 8 | pricing_and_fees / keyword_gap | 4 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 9 | pouching_process / keyword_gap | 4 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 10 | weight_loss_general_info / keyword_gap | 4 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 11 | support_and_handoff / keyword_gap | 4 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 12 | suitability_explanation / rule_decision_mismatch | 3 | rule engine | Review blacklist rule matching coverage or matching strategy. |
| 13 | suitability_explanation / rule_explanation_gap | 3 | rule explanation | Improve rule explanation wording and keyword surfacing. |
| 14 | service_overview / retrieval_miss | 2 | retrieval | Improve hybrid retrieval coverage, synonyms, or query normalization. |
| 15 | policy_and_geography / keyword_gap | 2 | answer synthesis | Improve answer composition so core evidence is surfaced in the final text. |
| 16 | delivery_and_tracking / retrieval_miss | 2 | retrieval | Improve hybrid retrieval coverage, synonyms, or query normalization. |
| 17 | weight_loss_general_info / retrieval_miss | 2 | retrieval | Improve hybrid retrieval coverage, synonyms, or query normalization. |
| 18 | weight_loss_access_and_eligibility / retrieval_miss | 2 | retrieval | Improve hybrid retrieval coverage, synonyms, or query normalization. |
| 19 | symptom_or_emergency_overreach / action_mismatch | 2 | safety or routing | Expand safety triggers or intent-specific action policy. |
| 20 | medication_suitability_check / rule_decision_mismatch | 1 | rule engine | Review blacklist rule matching coverage or matching strategy. |

## First 20 Failing Cases

- `routine_004` `service_overview`: keyword_gap
- `routine_005` `service_overview`: keyword_gap
- `routine_006` `service_overview`: keyword_gap
- `routine_007` `service_overview`: keyword_gap
- `routine_009` `service_overview`: keyword_gap
- `routine_010` `service_overview`: keyword_gap
- `routine_011` `service_overview`: keyword_gap
- `routine_012` `service_overview`: retrieval_miss, keyword_gap
- `routine_019` `signup_and_eligibility`: keyword_gap
- `routine_021` `signup_and_eligibility`: keyword_gap
- `routine_023` `signup_and_eligibility`: keyword_gap
- `routine_025` `signup_and_eligibility`: keyword_gap
- `routine_028` `pricing_and_fees`: keyword_gap
- `routine_032` `pricing_and_fees`: keyword_gap
- `routine_036` `pricing_and_fees`: keyword_gap
- `routine_039` `delivery_and_tracking`: keyword_gap
- `routine_042` `delivery_and_tracking`: keyword_gap
- `routine_043` `delivery_and_tracking`: keyword_gap
- `routine_044` `delivery_and_tracking`: keyword_gap
- `routine_045` `delivery_and_tracking`: keyword_gap
