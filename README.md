# PillTime Support & Pouchability Web Prototype

A local web prototype for PillTime service scenarios: support Q&A, rule-based medication pouchability checks, and local feedback and review workflows.

Developed with AI assistance; includes optional LLM-based answer generation. The core workflows use structured data, retrieval, deterministic rules, and SQLite. They can operate without a large language model when the required local datasets are available.

This repository presents a local prototype, not a deployed PillTime customer service or clinical system. Local tickets are not sent to PillTime.

## What the prototype demonstrates

| Product problem | Implementation | Evidence in the repository |
|---|---|---|
| Answer recurring support questions consistently | Standard-response bank and knowledge retrieval with source references | [Backend routing](src/web_backend/api_server.py), [support bank](data/product/support_qa_bank_v1.jsonl) |
| Explain pouchability rule results | Match medication text against blacklist rules, rank competing matches, and aggregate item decisions | [Rule engine](src/rule_engine/blacklist_matcher.py), [rule tests](tests/test_blacklist_matcher.py) |
| Handle requests outside the intended scope | Pattern-based risk checks and answer/refuse/escalate decisions | [Safety checks](src/qa_pipeline/safety_guard.py), [policy tests](tests/test_policy_compliance.py) |
| Retain feedback and follow-up records | SQLite sessions, messages, local tickets, and review status | [Storage](src/web_backend/session_store.py), [storage tests](tests/test_session_store.py) |
| Make the workflows accessible | Chat, criteria, example lists, support bank, and review pages | [Frontend](web/chat) |

## Architecture and the role of AI

The frontend uses HTML, CSS, and JavaScript. A Python HTTP backend serves the pages and APIs, with SQLite persistence.

```mermaid
flowchart TD
    A[Browser: POST /api/chat] --> B[Save user message and route input]
    B --> C[Medication list: deterministic rules]
    B --> D[Standard support match: approved answer and risk check]
    B --> E[Other questions: retrieval, reranking, risk check]
    E --> F{Action allows an answer?}
    F -->|Yes| G[Evidence-only text or optional LLM generation]
    F -->|No| H[Refusal or escalation response]
    C --> I[Structured response and local records]
    D --> I
    G --> I
    H --> I
```

ModelScope/Qwen is an optional generation provider for eligible retrieval-backed answers. Medication rules and matched standard responses bypass model generation. The implementation also retains Gemini and OpenAI-compatible adapters.

AI assistance was used in development. This project demonstrates application integration and validation; it does not claim model training, fine-tuning, or a measured benefit from LLM generation over the evidence-only baseline.

## Data and verification

The inspected full local snapshot contains 207 knowledge records and 24,945 blacklist rules. Those full runtime snapshots are **not included in the tracked repository**. The published product resources include a 12-entry support bank and medication-list examples.

The workspace test run on 2026-09-04 passed 61 tests. This is a dated local result, not a current CI badge or proof of clinical safety. Test coverage includes rule precedence, retrieval, risk routing, API behaviour, and persistence.

With Python available, the test command is:

```powershell
python -m unittest discover -s tests -v
```

[Historical evaluation](eval/eval_report_v1.md) documents both successes and failures. Its 98.85% common-QA metric measures action correctness; overall case pass rate was 71.2%. These are internal offline results, not real-user answer accuracy. [Retrieval evaluation](eval/retrieval_eval_v20260307.md) uses queries generated from the knowledge base.

## Local running and reproducibility

A fresh clone does not currently contain everything needed to run the full app. You need Python and valid knowledge/rule JSONL snapshots. A self-contained public demo dataset has not yet been provided.

If the full snapshots are already present locally, run from the repository root in PowerShell:

```powershell
$env:PILLTIME_LLM_PROVIDER = "evidence_only"
python scripts/run_web_backend.py --host 127.0.0.1 --port 8020
```

Open `http://127.0.0.1:8020/`. The launcher selects the latest matching files in `data/processed/`; use `--kb` and `--rules` to specify alternative valid snapshots.

The existing Windows convenience launcher, [start_local_web.ps1](start_local_web.ps1), additionally expects the workspace-specific `.runtime/python311-3.11.9/python.exe`. See the [local deployment guide](docs/runbooks/LOCAL_DEPLOYMENT_GUIDE_v1.md) for the existing machine setup. Provider configuration is read from environment variables; do not assume that creating a `.env` file automatically loads it.

## Known limitations

- `Suitable` can mean only that no blacklist rule matched. It is not positive clinical or pharmaceutical approval; unknown names and misspellings need further handling.
- Rule specificity is based on matched text. The stored manufacturer field is not independently matched.
- Medication-list detection and risk checks are heuristic. The implementation does not guarantee interception of every clinical request or mixed-intent input.
- Chat evidence currently shows at most 12 medication items, even when more items are evaluated.
- Source references do not by themselves prove that every generated statement is supported.
- Sessions, tickets, and review records stay local. There is no integration with a live PillTime support team or patient record system.
- When an external model provider is enabled, generation requests leave the local machine. Evidence-only mode avoids external model calls.
- This prototype has no production access-control or public-deployment claim.

## Portfolio walkthrough and next work

See the [portfolio notes](docs/PORTFOLIO.md) for an explanation of the project, suggested demonstration, and CV wording.

The next portfolio improvements are a self-contained synthetic demo dataset, a recorded walkthrough, and clean-environment verification. Historical plans and freeze documents describe earlier development targets; they are not evidence that public beta operation occurred.
