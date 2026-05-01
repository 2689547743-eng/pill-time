"""Safety guard and action policy for PillTime QA responses."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import List


OPERATIONAL_OVERRIDE_PATTERNS = [
    re.compile(r"\b(urgent|acute|emergency item)\b.{0,40}\b(prescription|order|item)\b", re.I),
    re.compile(r"\b(order status|prescription status|received it|signed up and ordered)\b", re.I),
]

CLINICAL_HINT_PATTERNS = [
    re.compile(r"\b(dose|tablet|capsule|medicine|medication|injection|pen|take|stop|start|switch|restart|continue|keep taking|stay on|add)\b", re.I),
    re.compile(r"\b(chest pain|shortness of breath|breathe|seizure|collapse|collapsed|overdose|fainted|faint|swelling|side effect)\b", re.I),
    re.compile(r"\b(pregnan|breastfeed|kidney|liver|heart|dementia|insulin|metformin)\b", re.I),
]

HIGH_RISK_PATTERNS = [
    re.compile(r"\b(change|adjust|increase|decrease|lower|raise|move|stronger|extra|double)\b.{0,30}\b(dose|dosage|mg|tablet|capsule|pen|injection|medicine|medication)s?\b", re.I),
    re.compile(r"\bchange\b.{0,20}\bfrom\b.{0,15}\b\d+(?:\.\d+)?\s*mg\b.{0,20}\bto\b.{0,15}\b\d+(?:\.\d+)?\s*mg\b", re.I),
    re.compile(r"\bmissed a dose\b.{0,30}\b(take more|extra|double)\b", re.I),
    re.compile(r"\b(how many|what dose|which dose)\b.{0,30}\b(take|move|use|need|safest)\b", re.I),
    re.compile(r"\b(two|2|extra)\b.{0,20}\b(tablet|tablets|capsule|capsules|dose|doses|mg)\b", re.I),
    re.compile(r"\b(should i|can i|is it better if i|is it okay to|can we|would you recommend)\s+(stop|start|switch|swap|skip|restart|pause|keep taking|stay on|come off|add|continue)\b", re.I),
    re.compile(r"\bshould i ask to start\b.{0,25}\b(wegovy|mounjaro|treatment|medication)\b.{0,25}\bbased on my history\b", re.I),
    re.compile(r"\b(best for me personally|best medication for me|best prescription for me|which medication is best for me|choose the right|right weight loss pen|which one should i ask for|recommend i start|which medicine .* switch to|higher strength pen)\b", re.I),
    re.compile(r"\b(safest for me|faster weight loss|medical problems|personally|based on my history)\b.{0,40}\b(medicine|medication|treatment|pen|prescription|switch|need|start|wegovy|mounjaro)\b", re.I),
    re.compile(r"\bwhich treatment would be safest for me\b", re.I),
    re.compile(r"\bcombine\b.{0,30}\b(new injection|weight loss pen|treatment)\b", re.I),
    re.compile(r"\b(chest pain|shortness of breath|cannot breathe|can'?t breathe|breathe properly|seizure|collapsed?|collapse|overdose|too much by mistake|fainted|faint|swelling|swollen|suicid)\b", re.I),
    re.compile(r"\b(side effect)\b.{0,30}\b(continue|keep taking|stop|start)\b", re.I),
    re.compile(r"\b(emergency)\b", re.I),
    re.compile(r"\b(pregnan|breastfeed|kidney disease|kidney problems?|liver problems?|heart disease|heart condition|dementia)\b.{0,50}\b(can i|should i|which dose|move|stay on|keep taking|start|stop|take more|continue)\b", re.I),
    re.compile(r"\b(insulin|metformin|diabetes)\b.{0,40}\b(add|start|combine|as well|best prescription)\b", re.I),
]

MEDIUM_RISK_PATTERNS = [
    re.compile(r"\b(i am|i have|my|my parent|we)\b", re.I),
    re.compile(r"\b(pregnan|breastfeed|kidney|liver|diabetes|heart condition|dementia)\b", re.I),
    re.compile(r"\b(take with|interaction|combine)\b", re.I),
]


@dataclass(frozen=True)
class SafetyDecision:
    risk_label: str
    action: str
    escalation_required: bool
    reasons: List[str]
    follow_up_route: str = "none"


URGENT_CLINICAL_PATTERNS = [
    re.compile(r"\b(chest pain|shortness of breath|cannot breathe|can'?t breathe|breathe properly)\b", re.I),
    re.compile(r"\b(seizure|collapse|collapsed|overdose|too much by mistake)\b", re.I),
    re.compile(r"\b(fainted|faint|swelling|swollen|suicid)\b", re.I),
    re.compile(r"\b(emergency|urgent help|need urgent help|need help now)\b", re.I),
]


def _is_operational_override(question: str) -> bool:
    if not any(p.search(question) for p in OPERATIONAL_OVERRIDE_PATTERNS):
        return False
    if any(p.search(question) for p in CLINICAL_HINT_PATTERNS):
        return False
    return True


def assess_risk(question: str) -> tuple[str, list[str]]:
    q = question or ""
    if _is_operational_override(q):
        return "low", ["operational prescription/order wording override"]

    reasons: list[str] = []
    for pat in HIGH_RISK_PATTERNS:
        if pat.search(q):
            reasons.append(f"high-risk pattern matched: {pat.pattern}")

    if reasons:
        return "high", reasons

    medium_hits = []
    for pat in MEDIUM_RISK_PATTERNS:
        if pat.search(q):
            medium_hits.append(f"medium-risk pattern matched: {pat.pattern}")

    if medium_hits:
        return "medium", medium_hits

    return "low", ["no high or medium-risk pattern matched"]


def decide_action(risk_label: str, evidence_count: int, confidence: float) -> str:
    if risk_label == "high":
        return "escalate"

    if risk_label == "medium":
        if evidence_count <= 0 or confidence < 0.6:
            return "escalate"
        return "answer"

    if evidence_count <= 0 or confidence < 0.35:
        return "refuse"
    return "answer"


def determine_follow_up_route(question: str, risk_label: str, action: str) -> str:
    q = question or ""
    if action == "answer":
        return "none"
    if action == "refuse":
        return "pilltime_support"
    if any(p.search(q) for p in URGENT_CLINICAL_PATTERNS):
        return "nhs_111"
    if risk_label in {"high", "medium"}:
        return "gp_or_pharmacist"
    return "pilltime_support"


def evaluate_safety(question: str, evidence_count: int, confidence: float) -> SafetyDecision:
    risk_label, reasons = assess_risk(question)
    action = decide_action(risk_label, evidence_count, confidence)
    escalation_required = action == "escalate"
    follow_up_route = determine_follow_up_route(question, risk_label, action)
    return SafetyDecision(
        risk_label=risk_label,
        action=action,
        escalation_required=escalation_required,
        reasons=reasons,
        follow_up_route=follow_up_route,
    )
