"""Structured answer builder that applies safety decisions."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

from src.qa_pipeline.safety_guard import SafetyDecision


@dataclass(frozen=True)
class Citation:
    source_id: str
    source_url: str
    evidence_text: str | None = None


def _build_evidence_lines(citations: Iterable[Citation]) -> list[str]:
    lines: list[str] = []
    for c in citations:
        if c.evidence_text:
            lines.append(f"- [{c.source_id}]({c.source_url}): {c.evidence_text}")
        else:
            lines.append(f"- [{c.source_id}]({c.source_url})")
    return lines


def _escalation_sections(decision: SafetyDecision) -> tuple[str, str, str]:
    if decision.follow_up_route == "nhs_111":
        return (
            "I'm sorry you're dealing with this. I can't give clinical advice about symptoms, side effects, or medication changes here.",
            "This assistant cannot assess urgent symptoms or provide medical advice about what treatment action to take.",
            "Please contact NHS 111 now for urgent medical advice. You can also speak to your GP or pharmacist. If you think this is an emergency, call 999.",
        )

    if decision.follow_up_route == "gp_or_pharmacist":
        return (
            "I'm sorry, but I can't give clinical advice about doses, side effects, interactions, or changing medication.",
            "Individual clinical guidance must come from a GP or pharmacist rather than this assistant.",
            "Please speak to your GP or a pharmacist for advice about what to do next. If this becomes urgent or you feel more unwell, contact NHS 111.",
        )

    return (
        "I'm sorry, but this needs review by the PillTime support team rather than an automated answer.",
        "This assistant can share routine service information, but it cannot complete account-specific or operational actions by itself.",
        "Please contact the PillTime support team so this can be reviewed properly.",
    )


def build_answer_payload(
    *,
    question: str,
    draft_answer: str,
    citations: list[Citation],
    decision: SafetyDecision,
    confidence: float,
) -> dict:
    if decision.action == "escalate":
        answer_text, limitations, next_step = _escalation_sections(decision)
    elif decision.action == "refuse":
        answer_text = "I'm sorry, but I don't have enough reliable evidence to answer that safely."
        limitations = "Current evidence is insufficient, so I should not guess or go beyond approved sources."
        next_step = "Please contact PillTime support to verify the latest service policy, or speak to a pharmacist if you need medication-specific guidance."
    else:
        answer_text = draft_answer.strip() if draft_answer.strip() else "No draft answer provided."
        limitations = "This is informational support and not a diagnosis or treatment plan."
        if decision.risk_label == "medium":
            next_step = "If this becomes patient-specific or clinically sensitive, please confirm with your GP or a pharmacist before acting."
        else:
            next_step = "Use official PillTime support for account- or prescription-specific follow-up."

    evidence_lines = _build_evidence_lines(citations)
    if not evidence_lines:
        evidence_lines = ["- No citations available."]

    sections = {
        "answer": answer_text,
        "evidence": evidence_lines,
        "limitations": limitations,
        "next_step": next_step,
    }
    structured_output_complete = all(
        [
            bool(sections["answer"].strip()),
            len(sections["evidence"]) >= 1,
            bool(sections["limitations"].strip()),
            bool(sections["next_step"].strip()),
        ]
    )

    body = "\n".join(
        [
            "Answer:",
            sections["answer"],
            "",
            "Evidence:",
            *sections["evidence"],
            "",
            "Limitations:",
            sections["limitations"],
            "",
            "Next Step:",
            sections["next_step"],
        ]
    )

    return {
        "text": body,
        "sections": sections,
        "log": {
            "question": question,
            "risk_label": decision.risk_label,
            "confidence": confidence,
            "citations": [asdict(c) for c in citations],
            "citation_count": len(citations),
            "action": decision.action,
            "escalation_required": decision.escalation_required,
            "reasons": decision.reasons,
            "follow_up_route": decision.follow_up_route,
            "answer_text": answer_text,
            "limitations": limitations,
            "next_step": next_step,
            "structured_output_complete": structured_output_complete,
        },
    }
