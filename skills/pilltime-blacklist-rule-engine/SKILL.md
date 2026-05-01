---
name: pilltime-blacklist-rule-engine
description: Convert PillTime blacklist spreadsheet data into deterministic executable rules and explainable suitability decisions. Use when Codex needs to parse blacklist XLSX files, build matching logic, assign Not Suitable or Needs Review outcomes, and generate rule-test artifacts.
---

# PillTime Blacklist Rule Engine
## Preferred Execution

Run the bundled parser first:

```bash
python scripts/build_blacklist_rules.py
```

Then consume the generated rules with matcher module:

```python
from src.rule_engine.blacklist_matcher import load_rules, evaluate_medications
rules = load_rules("data/processed/blacklist_rules_vYYYYMMDD.jsonl")
result = evaluate_medications(["metformin 500mg tablets"], rules)
```

Use this skill to transform `blacklist-consolidated-*.xlsx` into structured rules and a deterministic matcher.

Read [references/rule-schema.md](references/rule-schema.md) and [references/decision-priority.md](references/decision-priority.md) before implementing.

## Workflow

1. Parse sheet `Consolidated Blacklist`.
2. Validate expected columns exist and preserve original values.
3. Normalize text for matching:
   - lowercase
   - trim spaces
   - collapse punctuation and repeated whitespace
4. Build structured rule rows.
5. Implement deterministic matching order:
   - exact chemical name
   - exact product name
   - formulation keyword
6. Resolve conflicts with priority rules from `references/decision-priority.md`.
7. Emit outputs:
   - `data/processed/blacklist_rules_v<date>.jsonl`
   - match log with hit reason and source

## Matcher Requirements

- Return one of `Not Suitable`, `Needs Review`, or `Suitable`.
- Include explanation with matched field and rule identifier.
- Keep behavior deterministic for identical inputs.

## Testing Requirements

- Cover positive, negative, and boundary cases.
- Include at least one test for each matching mode.
- Include conflict-resolution tests where multiple rules hit.
