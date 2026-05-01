---
name: pilltime-kb-freshness-audit
description: Audit PillTime knowledge freshness and identify stale or unverified entries using last-modified and last-verified timestamps. Use when Codex needs expiry checks, stale-content reports, or update-priority queues for knowledge maintenance.
---

# PillTime KB Freshness Audit
## Preferred Execution

Run freshness audit CLI:

```bash
python scripts/audit_kb_freshness.py --kb data/processed/kb_vYYYYMMDD.jsonl
```

Core module:

```python
from src.qa_pipeline.freshness_audit import classify_record, summarize_tiers
```

Use this skill to monitor freshness of FAQ and help-center knowledge records.

Read [references/freshness-policy.md](references/freshness-policy.md) and [references/report-template.md](references/report-template.md) before producing audit output.

## Workflow

1. Load KB sources and parse available timestamps.
2. Normalize to UTC ISO-8601.
3. Assign freshness tier per record using policy thresholds.
4. Flag records with missing timestamps as highest-risk stale items.
5. Build update-priority queue by risk, traffic relevance, and category.
6. Emit freshness audit report and machine-readable stale list.

## Output Artifacts

- `ops/kb_freshness_report_<date>.md`
- `ops/kb_stale_items_<date>.jsonl`

## Audit Rules

- Never silently drop rows with missing dates.
- Keep source ids in all stale-item rows.
- Include summary counts by tier and by category.
- Include explicit remediation owner or suggested owner when possible.
