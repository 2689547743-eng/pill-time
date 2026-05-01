# MANUAL_REVIEW_WORKFLOW_v1

- Version: `v1`
- Status: `draft-for-business-review`
- Last updated: `2026-04-03`
- Scope: `current local web chatbot workflow, manual review points, and typical delay points`

## 1. Purpose

This document describes the current workflow of the local PillTime chatbot product, with a specific focus on:

- where automated handling stops
- where manual review begins
- where delays are most likely to occur

It is intended to satisfy the stakeholder request for a brief workflow outline, while clearly separating:

- what is already implemented in the current local MVP
- what still requires confirmation from `Karen Park` and `Malita Chimuzi-Piekarz`

## 2. Current Product Surfaces In Scope

The current local product uses these main surfaces:

- chat UI: `web/chat/index.html`
- structured product surfaces:
  - `web/chat/criteria.html`
  - `web/chat/examples.html`
  - `web/chat/support_bank.html`
- internal review queue: `web/chat/review.html`

The main backend workflow currently runs through:

- `POST /api/chat`
- `POST /api/suitability`
- `POST /api/feedback`
- `GET /api/review-items`
- `POST /api/review-items/status`
- `POST /api/support-ticket`

Persistent local state is currently stored in:

- session and workflow state: `ops/runtime/local_web_state.sqlite3`
- answer logs: `ops/answer_logs/local_web_answer_log.jsonl`

## 3. High-Level Workflow

### 3.1 Routine support question

1. User sends a question in the chat UI.
2. The backend checks whether the question matches an approved support-bank entry.
3. If matched, the product returns the approved standard response instead of relying on freeform model generation.
4. If not matched, the backend uses grounded retrieval plus safety routing.
5. The answer is saved to session history and answer logs.
6. The user can optionally submit feedback.

### 3.2 Clinical or urgent question

1. User asks a medication, dose, symptom, or patient-specific question.
2. Safety rules classify the prompt as `high` or `medium` risk.
3. The chatbot does not answer clinically.
4. The chatbot routes the user to:
   - `GP`
   - `pharmacist`
   - `NHS 111` when urgency or symptoms are involved
5. The case is logged and typically appears in the review queue.

### 3.3 Human-support or operational question

1. User asks for something that requires manual operational follow-up, such as:
   - callback
   - refund review
   - delivery investigation
   - account-specific change
2. The product does not make a direct fulfillment promise.
3. The system creates a local support ticket and returns a ticket reference number.
4. The user is told to keep the reference for follow-up.
5. The case is logged to the local state store.

## 4. Current Step-by-Step System Flow

### Stage A: Intake

- The user enters a message in the chat interface.
- The product creates or reuses a local session.
- The user message is persisted to session history immediately.

### Stage B: Decision Routing

The backend currently routes the request through this order:

1. support-bank match
2. retrieval + reranking
3. safety evaluation
4. provider generation only when allowed
5. ticket attachment when support follow-up is required

### Stage C: Response Handling

The assistant always returns a structured response shape:

- `Answer`
- `Evidence`
- `Limitations`
- `Next Step`

Depending on the route:

- routine support questions return an approved or grounded answer
- unsafe questions return refusal or escalation language
- operational follow-up questions may include a support ticket reference number

### Stage D: Logging and State Updates

Each assistant reply is written into:

- local session history
- answer log
- response record storage

Additional workflow state may also be created:

- review item
- support ticket
- feedback record

## 5. Where Manual Review Currently Happens

### 5.1 Review queue cases

The current review queue is the main manual review surface for the local MVP.

Cases enter the review queue when:

- the chatbot escalates a high-risk case
- the chatbot refuses a risky or unsupported question
- the user submits negative feedback such as `not_helpful` or `unsafe`

Current queue statuses:

- `open`
- `triaged`
- `resolved`

This queue is intended for internal review of chatbot outputs and handling decisions.

### 5.2 Suitability review

The suitability workflow supports:

- `Suitable`
- `Requires Review`
- `Not Suitable`

The `Requires Review` decision is a manual review point by design.

The current local product can surface the decision, but the downstream business handling of that review still needs formal operational confirmation.

### 5.3 Support ticket follow-up

Operational requests that need human resolution can now create a local support ticket reference.

Examples:

- callback request
- refund review
- late or damaged delivery follow-up
- account-specific correction

This is a manual review point because the chatbot does not complete the action itself.

## 6. Where Delays Typically Occur

Based on the current local implementation, delays are most likely at the following points.

### 6.1 Human handoff delay

Once a case requires:

- PillTime support
- pharmacist review
- GP follow-up
- NHS 111 contact

the chatbot can route correctly, but it cannot complete that human step itself.

### 6.2 Review queue backlog

If internal reviewers do not move cases from `open` to `triaged` or `resolved`, the queue becomes a backlog and flagged outputs remain unresolved.

### 6.3 Ticket handling delay

The local MVP can generate ticket references, but it is not yet integrated with a real external support platform.

That means:

- ticket creation is formalized locally
- downstream human handling is still dependent on operational follow-through outside the chatbot

### 6.4 Account-specific or identity-dependent cases

Requests involving:

- account closure
- refund correction
- delivery investigation
- personal account details

typically need manual access or identity verification, which the chatbot does not have.

### 6.5 Content gap delay

If a question is outside the approved support bank and not clearly answerable from source-backed content, the system refuses or escalates rather than improvising.

This is intentional for safety, but it can create a perceived delay because resolution then depends on:

- human review
- knowledge-base update
- support follow-up

## 7. Current Local Workflow State Map

### Review queue

Current local review queue state progression:

- `open`
- `triaged`
- `resolved`

### Support tickets

Current local support ticket behavior:

- ticket is created
- reference number is returned
- status is currently stored as `open`

Current limitation:

- there is not yet a full ticket lifecycle UI with assignment, ownership, or closure tracking

## 8. Current Boundaries of the Local MVP

The current local product can already do the following:

- route clinical questions away from unsafe automated advice
- route urgent questions to `NHS 111`
- create local support ticket references for operational follow-up
- surface risky answers and negative feedback in the review queue
- persist workflow state locally

The current local product does not yet do the following:

- connect to a real external ticketing platform
- assign tickets to named staff
- track business SLA timers
- prove real-world callback, refund, or delivery resolution
- encode business-reviewed ownership rules for every case type

## 9. Business Inputs Still Needed

The following points still require confirmation from `Karen Park` and `Malita Chimuzi-Piekarz`.

### Ownership questions

- Which team owns each case type:
  - callback
  - refund review
  - account closure
  - delivery investigation
  - pouch suitability review

### Operational timing questions

- What is the expected response time for:
  - standard support tickets
  - urgent delivery investigations
  - pharmacist-related operational review

### Workflow state questions

- Should support tickets have statuses beyond `open`
- Should review items require reviewer name, note, or owner
- Should some ticket types automatically create a review queue item even when the assistant gave a routine answer

### Escalation destination questions

- Which operational requests should go to PillTime support
- Which should go directly to pharmacist review
- Which should be routed outside PillTime entirely

## 10. Recommended Next Business Review

To finalize this workflow into a reviewed v1, the next review should confirm:

- case ownership
- expected handling times
- ticket lifecycle states
- whether the local ticket reference format is acceptable
- where actual manual delays are most common in live operations

## 11. Current Summary

In the current local MVP, the workflow is already structured enough to show:

- where the chatbot can answer safely
- where it must refuse or escalate
- where manual review starts
- where operational delays are expected

What remains is not the existence of a workflow, but business confirmation of:

- ownership
- timing
- downstream handling rules
