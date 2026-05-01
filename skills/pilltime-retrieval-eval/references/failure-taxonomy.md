# Failure Taxonomy

Use these buckets for failed retrievals:

- `coverage_gap`: answer missing in KB
- `chunking_issue`: relevant content split poorly
- `query_mismatch`: query phrasing not aligned with indexed text
- `metadata_filter_error`: filtering removed relevant documents
- `ranking_error`: candidate found but ranked too low

For each failure, store:
- query id
- user question
- expected evidence id(s)
- retrieved ids
- bucket
- short remediation note
