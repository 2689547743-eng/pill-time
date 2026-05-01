# Retrieval Evaluation Report

- KB: `data/processed/kb_v20260305.jsonl`
- Eval set: `auto-from-kb(faq+weight_loss_faq)`
- Queries: **50**

## Overall Metrics

| K | Recall@K | 95% CI | Precision@K | MRR | N |
|---|---:|---:|---:|---:|---:|
| 5 | 1.0000 | +/-0.0000 | 0.2000 | 0.9700 | 50 |
| 8 | 1.0000 | +/-0.0000 | 0.1250 | 0.9700 | 50 |
| 10 | 1.0000 | +/-0.0000 | 0.1000 | 0.9700 | 50 |

## Per-Intent (Recall@5, MRR)

| Intent | N | Recall@5 | MRR | Caveat |
|---|---:|---:|---:|---|
| faq | 22 | 1.0000 | 0.9318 |  |
| weight_loss_faq | 28 | 1.0000 | 1.0000 |  |

## Failure Buckets (Top-5 misses)

- No top-5 failures in this run.

## K-Sensitivity Summary

- Recall improves from K=5 (1.0000) to K=10 (1.0000).

## Notes

- This run has no before/after tuning baseline; metrics are single-snapshot.
