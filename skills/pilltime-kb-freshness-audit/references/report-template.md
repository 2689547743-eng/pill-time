# Report Template

Include these sections in each audit report:

1. Snapshot summary (record count, run date, sources)
2. Tier distribution table (`fresh`, `review_soon`, `stale`, `unknown`)
3. Top stale categories
4. Top stale records by priority
5. Recommended update queue for next cycle

Required stale-item JSONL fields:

- `id`
- `source_type`
- `source_id`
- `category`
- `age_days`
- `freshness_tier`
- `source_url`
- `recommended_action`
