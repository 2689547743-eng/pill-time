---
name: pilltime-kb-normalizer
description: Normalize and merge PillTime help-center and FAQ JSON sources into a canonical knowledge-base JSONL with provenance and quality metrics. Use when Codex needs to clean or merge knowledge data, generate kb_v files, deduplicate entries, or produce data-quality reports.
---

# PillTime KB Normalizer
## Preferred Execution

Run the bundled script first:

```bash
python scripts/build_kb.py
```

Optional flags:

```bash
python scripts/build_kb.py --input-dir konledge_base --output data/processed/kb_vYYYYMMDD.jsonl --report data/processed/kb_quality_report_vYYYYMMDD.md --run-date YYYY-MM-DD
```

Build a canonical KB dataset from:
- `konledge_base/pilltime_help_center_article_cache.json`
- `konledge_base/pilltime_help_center_export.json`
- `konledge_base/pilltime_FAQs.json`
- `konledge_base/pilltime_weight Loss FAQs.json`

Read [references/schema.md](references/schema.md) before writing outputs.
Read [references/mapping.md](references/mapping.md) before implementing field transforms.

## Workflow

1. Validate all input files are readable UTF-8 JSON.
2. Normalize records into the canonical schema from `references/schema.md`.
3. Clean answer text:
   - Prefer plain text fields when available.
   - Strip HTML tags if only HTML content exists.
   - Collapse repeated whitespace.
4. Add provenance and freshness fields (`source_type`, `source_id`, `source_url`, `last_verified_or_modified`).
5. Deduplicate with a deterministic key:
   - `dedup_key = lower(trim(question)) + "||" + lower(trim(source_url))`
   - If conflict occurs, keep the newest `last_verified_or_modified`.
6. Write canonical JSONL to `data/processed/kb_v<date>.jsonl`.
7. Generate a quality report `data/processed/kb_quality_report_v<date>.md` with:
   - Row count by source
   - Missing-field rates
   - Duplicate rate before and after merge
   - Freshness distribution

## Output Rules

- Keep one JSON object per line in JSONL output.
- Always include a stable `id`.
- Never emit records with empty `question` or empty `answer`.
- Keep `source_url` when present in source data; set to `null` only if truly unavailable.
- Preserve traceability so each answer can be traced to one original source record.

## Validation Checklist

- Confirm `question`, `answer`, `source_url`, and `last_verified_or_modified` exist in every row.
- Confirm duplicate rate after merge is below project threshold.
- Confirm all timestamps are ISO-8601.
- Confirm category fields remain human-readable.
