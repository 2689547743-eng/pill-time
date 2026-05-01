# Field Mapping

## From `pilltime_FAQs.json`

- `id` -> `source_id`
- `question` -> `question`
- `answer` -> `answer`
- `category` -> `category`
- `source_url` -> `source_url`
- `source_title` -> `source_title`
- `last_verified` -> `last_verified_or_modified`
- `confidence` -> `confidence`
- set `source_type = faq`

## From `pilltime_weight Loss FAQs.json`

- `id` -> `source_id`
- `question` -> `question`
- `answer` -> `answer`
- `category` -> `category`
- `source_url` -> `source_url`
- `last_verified_or_modified` = source file collection-confirmation time when no row-level date exists
- set `source_type = weight_loss_faq`

## From `pilltime_help_center_article_cache.json`

- `id` -> `source_id`
- `question` -> `question`
- `answer_text` -> `answer` (fallback to stripped `answer_html`)
- `category_name` -> `category`
- `web_url` -> `source_url`
- `modified_time` -> `last_verified_or_modified`
- `tags` -> `tags`
- `locale` -> `locale`
- set `source_type = help_center_article`

## Stable ID Rule

Build `id` as:
- `<source_type>:<source_id>` when `source_id` exists
- otherwise hash of `question + source_url`

