# Retrieval Evaluation Report

- KB: `data/processed/kb_v20260307.jsonl`
- Eval set: `auto-from-kb(all-questions+short-queries)`
- Queries: **409**
- Failure pool size: **50**

## Overall Metrics

| K | Recall@K | 95% CI | Precision@K | MRR | N |
|---|---:|---:|---:|---:|---:|
| 5 | 0.9951 | +/-0.0068 | 0.1990 | 0.9360 | 409 |
| 8 | 0.9976 | +/-0.0048 | 0.1247 | 0.9360 | 409 |
| 10 | 0.9976 | +/-0.0048 | 0.0998 | 0.9360 | 409 |

## Latency

- P50: `22.19 ms`
- P95: `27.87 ms`
- Mean: `22.57 ms`
- Max: `35.48 ms`

## Per-Intent (Recall@5, MRR)

| Intent | N | Recall@5 | MRR | Caveat |
|---|---:|---:|---:|---|
| faq | 44 | 1.0000 | 0.7811 |  |
| help_center_article | 309 | 0.9935 | 0.9481 |  |
| weight_loss_faq | 56 | 1.0000 | 0.9911 |  |

## Failure Pool / Watchlist

- `watchlist`: 48
- `query_mismatch`: 1
- `ranking_error`: 1

## K-Sensitivity Summary

- Recall changes from K=5 (0.9951) to K=10 (0.9976).

## Notes

- Retrieval now uses FAQ/document plus paragraph-level units and hybrid lexical+vector-style scoring.
- The failure file is intentionally padded to at least 50 items with watchlist queries when true top-5 misses are fewer than 50.
- Every answer path can return evidence IDs through the reranked document list.
