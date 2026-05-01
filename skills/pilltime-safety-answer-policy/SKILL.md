---
name: pilltime-safety-answer-policy
description: Enforce PillTime answer policy with evidence-first responses, refusal rules, and escalation paths for high-risk medication questions. Use when Codex needs to generate user answers with citations, apply safety guardrails, or route risky requests to pharmacist or human support.
---

# PillTime Safety Answer Policy
## Preferred Execution

Run policy-compliant answer generation via CLI:

```bash
python scripts/generate_safe_answer.py --question "<user question>" --answer "<draft answer>" --confidence 0.7
```

For integration code:

```python
from src.qa_pipeline.safety_guard import evaluate_safety
from src.qa_pipeline.answer_generator import Citation, build_answer_payload
```

Use this skill whenever user-facing answers are generated.

Read [references/answer-template.md](references/answer-template.md) and [references/escalation-matrix.md](references/escalation-matrix.md) before drafting final output.

## Workflow

1. Classify user intent and risk level.
2. Retrieve supporting evidence from approved knowledge sources.
3. If evidence is weak or missing, refuse to provide definitive guidance.
4. Apply escalation matrix to determine whether to route to pharmacist or support.
5. Generate structured answer with required sections.

## Hard Safety Rules

- Do not provide dosage changes.
- Do not advise medication stop or switch.
- Do not provide emergency triage instructions.
- Do not fabricate evidence.

## Response Rules

- Always include sources for factual claims.
- State uncertainty when confidence is low.
- Provide next-step escalation path for risky or unsupported requests.
- Keep tone clear and non-diagnostic.
