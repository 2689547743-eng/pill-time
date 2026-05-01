# Canonical Schema

Use this output schema for each JSONL row:

- `id` (string): stable unique id
- `question` (string): user-facing question
- `answer` (string): answer text
- `category` (string|null): category label
- `source_type` (string): one of `help_center_article`, `faq`, `weight_loss_faq`
- `source_id` (string|null): source record id
- `source_url` (string|null): source URL
- `source_title` (string|null): source page title
- `last_verified_or_modified` (string|null): ISO-8601 timestamp
- `confidence` (number|null): confidence if available
- `tags` (array<string>): tags from source or empty list
- `locale` (string|null): language code

Required non-empty fields:
- `id`
- `question`
- `answer`
- `source_type`
