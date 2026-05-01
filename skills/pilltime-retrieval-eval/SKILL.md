---
name: pilltime-retrieval-eval
description: Evaluate and improve PillTime retrieval quality for QA workflows using Recall at K, MRR, and failure analysis. Use when Codex needs retrieval benchmarks, top-K comparison, error buckets, or retrieval optimization reports.
---

# PillTime Retrieval Eval
## Preferred Execution

Run evaluation CLI:

```bash
python scripts/run_retrieval_eval.py --kb data/processed/kb_vYYYYMMDD.jsonl
```

Core modules:

```python
from src.qa_pipeline.retriever import SimpleRetriever
from src.qa_pipeline.reranker import SimpleReranker
```

Use this skill to evaluate retriever and reranker behavior before release decisions.

Read [references/metrics.md](references/metrics.md) and [references/failure-taxonomy.md](references/failure-taxonomy.md) before running experiments.

## Workflow

1. Build or load evaluation set with intent labels and gold evidence ids.
2. Run retrieval at `K in {5, 8, 10}`.
3. Compute core metrics from `references/metrics.md`.
4. Segment results by intent group.
5. Capture failed queries into a failure pool.
6. Write report with metric deltas and ranked remediation items.

## Output Artifacts

- `eval/retrieval_eval_v<date>.md`
- `eval/retrieval_failures_v<date>.jsonl`
- optional per-intent score table

## Reporting Rules

- Always include sample size per segment.
- Always include confidence limits or caveats for small buckets.
- Always show before/after comparison when tuning retriever settings.
