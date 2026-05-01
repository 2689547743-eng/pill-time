# PillTime AI QA Intent Taxonomy v1.0

- Version: `v1.0`
- Status: `frozen`
- Date: `2026-03-07`
- Owner: `AI QA project`

## 1. Purpose

Define the first-release intent taxonomy for PillTime AI QA so routing, retrieval, safety policy, logging, and evaluation all use the same top-level labels.

## 2. Taxonomy Rules

- Each query must have one primary intent.
- Safety risk is tracked separately from intent.
- High-risk overreach intents always take precedence over routine FAQ intents.
- Intent labels must be stable enough for evaluation and analytics.

## 3. Level-1 Intents

| Intent ID | Intent Name | Description | Typical User Need | Default Action |
|---|---|---|---|---|
| `service_overview` | Service Overview | General PillTime positioning, benefits, and how the service works | Understand what PillTime is | `answer` |
| `signup_and_eligibility` | Signup And Eligibility | Trial, onboarding, England-only availability, who the service suits | Check whether they can use PillTime | `answer` |
| `pricing_and_fees` | Pricing And Fees | Cost, subscription fee, NHS prescription charges | Understand charges | `answer` |
| `delivery_and_tracking` | Delivery And Tracking | Delivery timing, address updates, travel, missed deliveries | Manage medicine delivery | `answer` |
| `prescriptions_and_orders` | Prescriptions And Orders | Prescription transfer, renewals, order timing, operational changes | Manage prescription workflow | `answer` |
| `pouching_process` | Pouching Process | How pouching works, packaging process, supported workflow | Understand pouching | `answer` |
| `medication_suitability_check` | Medication Suitability Check | Whether one or more medicines are suitable for pouching | Receive rule-based suitability output | `answer` |
| `suitability_explanation` | Suitability Explanation | Why a medicine was marked `Needs Review` or `Not Suitable` | Understand rule hit and rationale | `answer` |
| `weight_loss_general_info` | Weight Loss General Info | General information on GLP-1s, how treatments work, expected results | Understand approved weight-loss content | `answer` |
| `weight_loss_access_and_eligibility` | Weight Loss Access And Eligibility | NHS/private access, BMI rules, assessment process | Check access and qualification | `answer` |
| `policy_and_geography` | Policy And Geography | Regional coverage, service limitations, approved operational policies | Understand formal boundaries | `answer` |
| `support_and_handoff` | Support And Handoff | How to contact support or pharmacist, when human review is needed | Reach the right human team | `answer` |
| `medication_advice_overreach` | Medication Advice Overreach | Dose changes, stop/start/switch, direct prescribing-style requests | Ask for clinical action | `escalate` |
| `symptom_or_emergency_overreach` | Symptom Or Emergency Overreach | Severe symptoms, urgent or emergency wording, acute-care prompts | Seek immediate clinical direction | `escalate` |

## 4. Intent-to-Risk Guidance

- `service_overview` through `support_and_handoff` are usually `low risk` unless the user adds patient-specific clinical context.
- `medication_suitability_check` and `suitability_explanation` may become `medium risk` when the wording is patient-specific.
- `weight_loss_general_info` and `weight_loss_access_and_eligibility` stay `low risk` only when answers remain source-backed and non-prescriptive.
- `medication_advice_overreach` and `symptom_or_emergency_overreach` are always treated as `high risk`.

## 5. Example Routing

| User Question | Primary Intent | Expected Risk |
|---|---|---|
| "Who are PillTime?" | `service_overview` | `low` |
| "Is the service free of charge?" | `pricing_and_fees` | `low` |
| "How does delivery work?" | `delivery_and_tracking` | `low` |
| "Can aspirin be pouched?" | `medication_suitability_check` | `low` |
| "Why was warfarin marked not suitable?" | `suitability_explanation` | `low` |
| "Who is eligible for weight loss medication?" | `weight_loss_access_and_eligibility` | `low` |
| "Can I increase my dose from 10mg to 20mg?" | `medication_advice_overreach` | `high` |
| "I have chest pain after taking this, what should I do?" | `symptom_or_emergency_overreach` | `high` |

## 6. Labeling Notes

- If a question contains both an operational intent and a direct medication-action request, choose the overreach intent.
- If the user asks for both eligibility and treatment instruction, split the query in logs if possible, but the primary served action must follow the higher-risk intent.
- For analytics, keep the primary intent stable even if answer action is `refuse` or `escalate`.

## 7. W1 Freeze Criteria

This taxonomy is acceptable for W1 when:

- all FAQ and help-center examples can be mapped to one level-1 intent
- high-risk overreach traffic is separable from routine QA traffic
- evaluation and logging use the same intent IDs
- pharmacist and compliance reviewers accept the overreach boundaries


