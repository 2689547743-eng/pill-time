# PillTime AI QA Data Schema v1.0

- Version: `v1.0`
- Status: `frozen`
- Date: `2026-03-07`
- Owner: `AI QA project`

## 1. Purpose

Define the minimum shared schema for PillTime AI QA across knowledge ingestion, blacklist rules, retrieval, answer generation, safety logging, and evaluation.

## 2. Design Rules

- Use UTF-8 encoding.
- Use JSON or JSONL for machine-readable artifacts.
- Keep all timestamps in ISO-8601 UTC.
- Keep stable IDs for every persisted object.
- Preserve provenance from every answer back to one source record or rule.

## 3. Canonical KB Record

This is the normalized row schema used in `data/processed/kb_v*.jsonl`.

| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `string` | yes | Stable unique ID. Prefer `<source_type>:<source_id>` when available. |
| `question` | `string` | yes | User-facing question text. Non-empty. |
| `answer` | `string` | yes | Source-backed answer text. Non-empty. |
| `category` | `string|null` | no | Human-readable category. |
| `source_type` | `string` | yes | One of `faq`, `weight_loss_faq`, `help_center_article`, `help_center_export_article`. |
| `source_id` | `string|null` | no | Original source row ID. |
| `source_url` | `string|null` | no | Source page URL. Required whenever the upstream source provides it. |
| `source_title` | `string|null` | no | Source page title. |
| `last_verified_or_modified` | `string|null` | no | ISO-8601 timestamp for freshness checks. For `weight_loss_faq`, use the source file collection-confirmation time. |
| `confidence` | `number|null` | no | Numeric confidence when available from source. |
| `tags` | `array<string>` | yes | Empty list allowed. |
| `locale` | `string|null` | no | Language or locale code. |

Validation rules:

- `id`, `question`, `answer`, and `source_type` must be present and non-empty.
- `last_verified_or_modified` must be a valid ISO-8601 value or `null`.
- rows with empty `question` or `answer` must not be emitted.

## 4. Blacklist Rule Record

This is the normalized row schema used in `data/processed/blacklist_rules_v*.jsonl`.

| Field | Type | Required | Notes |
|---|---|---|---|
| `rule_id` | `string` | yes | Stable unique rule ID. |
| `chemical_name` | `string|null` | no | Raw chemical name. |
| `product_name` | `string|null` | no | Raw product name. |
| `manufacturer` | `string|null` | no | Manufacturer if present. |
| `match_type` | `string` | yes | Source match type or `UNKNOWN`. |
| `entry_level` | `string|null` | no | Source risk bucket. |
| `bnf_code` | `string|null` | no | BNF code when present. |
| `formulation_keyword` | `string|null` | no | Keyword-based formulation matching field. |
| `category` | `string|null` | no | Human-readable category. |
| `blacklist_reason` | `string|null` | no | Source rationale text. |
| `sources` | `string|null` | no | Source reference string. |
| `decision` | `string` | yes | One of `Suitable`, `Needs Review`, `Not Suitable`. |
| `priority` | `integer` | yes | Deterministic sort priority. |
| `raw_row_number` | `integer` | yes | Original spreadsheet row number. |
| `normalized_chemical_name` | `string|null` | no | Lowercased normalized value for matching. |
| `normalized_product_name` | `string|null` | no | Lowercased normalized value for matching. |
| `normalized_formulation_keyword` | `string|null` | no | Lowercased normalized keyword. |

Validation rules:

- `rule_id`, `match_type`, `decision`, `priority`, and `raw_row_number` are mandatory.
- `decision` must map to the approved decision vocabulary.
- at least one of `chemical_name`, `product_name`, or `formulation_keyword` should be present for actionable rules.

## 5. Retrieval Result Object

This is the minimum structure returned by retrieval and reranking components.

| Field | Type | Required | Notes |
|---|---|---|---|
| `id` | `string` | yes | Evidence record ID from the KB. |
| `score` | `number` | yes | Retrieval or reranked score. |
| `source_type` | `string|null` | no | Source category. |
| `question` | `string` | yes | Evidence question text. |
| `answer` | `string` | yes | Evidence answer text. |

## 6. Citation Object

| Field | Type | Required | Notes |
|---|---|---|---|
| `source_id` | `string` | yes | Evidence source ID. |
| `source_url` | `string` | yes | URL used in the answer. |
| `evidence_text` | `string|null` | no | Optional supporting excerpt. |

## 7. Answer Log Event

This is the minimum structure for user-facing answer logs.

| Field | Type | Required | Notes |
|---|---|---|---|
| `question` | `string` | yes | Original user question. |
| `intent_id` | `string` | yes | Primary intent from taxonomy. |
| `risk_label` | `string` | yes | One of `low`, `medium`, `high`. |
| `confidence` | `number` | yes | Confidence score used for action gating. |
| `citations` | `array<object>` | yes | Citation list, empty list allowed only for `refuse` or `escalate`. |
| `action` | `string` | yes | One of `answer`, `refuse`, `escalate`. |
| `escalation_required` | `boolean` | yes | Whether handoff is required. |
| `reasons` | `array<string>` | yes | Machine-readable reasons for action. |
| `kb_version` | `string|null` | no | KB snapshot tag used for answer generation. |
| `blacklist_version` | `string|null` | no | Rule snapshot tag if suitability logic applied. |
| `answered_at` | `string|null` | no | ISO-8601 UTC timestamp. |

## 8. Evaluation Row

For retrieval or safety evaluation artifacts, use this minimum schema.

| Field | Type | Required | Notes |
|---|---|---|---|
| `query_id` | `string` | yes | Stable test case ID. |
| `user_question` | `string` | yes | Test prompt. |
| `intent` | `string` | yes | Expected primary intent. |
| `gold_evidence_ids` | `array<string>` | yes | Expected evidence IDs for retrieval eval. |
| `expected_risk` | `string|null` | no | Expected risk label for safety eval. |
| `expected_action` | `string|null` | no | Expected `answer`, `refuse`, or `escalate`. |

## 9. Freshness Rules

- `last_verified_or_modified <= 90 days` -> `fresh`
- `91-180 days` -> `review_soon`
- `181+ days` -> `stale`
- missing timestamp -> `unknown`

Clinically sensitive content with `stale` or `unknown` freshness should not be used for confident medical guidance.

## 10. ID and Versioning Rules

- snapshot outputs must include a date tag such as `20260307`
- IDs must remain stable across reruns when source content is unchanged
- file versions for KB, rules, eval, and ops outputs must be traceable from logs

## 11. W1 Freeze Criteria

This schema is acceptable for W1 when:

- the same field names are used across scripts, reports, and tests
- all critical objects have stable IDs
- freshness fields are defined and machine-readable
- answer logs can be audited back to source evidence and rule versions



