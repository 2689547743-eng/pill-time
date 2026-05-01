# Rule Schema

Each rule row should include:

- `rule_id` (string)
- `chemical_name` (string|null)
- `product_name` (string|null)
- `manufacturer` (string|null)
- `match_type` (string)
- `entry_level` (string|null)
- `bnf_code` (string|null)
- `formulation_keyword` (string|null)
- `category` (string|null)
- `blacklist_reason` (string|null)
- `sources` (string|null)
- `decision` (string): `Not Suitable` or `Needs Review`
- `priority` (integer)

Keep original spreadsheet values in `raw_*` fields when normalization changes text.
