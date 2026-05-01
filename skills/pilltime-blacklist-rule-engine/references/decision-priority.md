# Decision Priority

Use this conflict order:

1. `Not Suitable` (highest)
2. `Needs Review`
3. `Suitable` (default fallback, no rule hit)

Tie-breakers:

1. Exact match beats keyword match.
2. Chemical-level rule beats product-level rule.
3. Rule with explicit source beats rule without source.
4. If still tied, use stable lexical order of `rule_id`.

Always return:
- final decision
- winning rule id
- all matched rule ids
- human-readable explanation
