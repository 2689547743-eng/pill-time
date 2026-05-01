"""Deterministic blacklist matcher for PillTime suitability decisions."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Any


DECISION_WEIGHT = {"Not Suitable": 2, "Needs Review": 1, "Suitable": 0}
FIELD_RANK = {"chemical_name": 2, "product_name": 1, "formulation_keyword": 0}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    chemical_name: str | None
    product_name: str | None
    formulation_keyword: str | None
    decision: str
    priority: int
    sources: str | None
    manufacturer: str | None = None
    match_type: str | None = None
    category: str | None = None
    blacklist_reason: str | None = None


@dataclass(frozen=True)
class RuleHit:
    rule: Rule
    matched_field: str
    match_strength: int
    matched_value: str
    exact_match: bool


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    text = value.lower().strip()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_rules(path: str | Path) -> list[Rule]:
    rules: list[Rule] = []
    with Path(path).open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            rules.append(
                Rule(
                    rule_id=row["rule_id"],
                    chemical_name=row.get("chemical_name"),
                    product_name=row.get("product_name"),
                    formulation_keyword=row.get("formulation_keyword"),
                    decision=row.get("decision", "Suitable"),
                    priority=int(row.get("priority", 0)),
                    sources=row.get("sources"),
                    manufacturer=row.get("manufacturer"),
                    match_type=row.get("match_type"),
                    category=row.get("category"),
                    blacklist_reason=row.get("blacklist_reason"),
                )
            )
    return rules


def _field_match(rule: Rule, med_norm: str) -> RuleHit | None:
    candidates = [
        ("chemical_name", normalize_text(rule.chemical_name), 3),
        ("product_name", normalize_text(rule.product_name), 3),
        ("formulation_keyword", normalize_text(rule.formulation_keyword), 1),
    ]
    for field, value, strength in candidates:
        if not value:
            continue
        if med_norm == value or value in med_norm:
            return RuleHit(
                rule=rule,
                matched_field=field,
                match_strength=strength,
                matched_value=value,
                exact_match=(med_norm == value),
            )
    return None


def _hit_sort_key(hit: RuleHit) -> tuple[int, int, int, int, int, int, str]:
    exact_match_rank = 1 if hit.exact_match else 0
    specificity_rank = len(hit.matched_value.split())
    decision_rank = DECISION_WEIGHT.get(hit.rule.decision, 0)
    exact_or_keyword_rank = hit.match_strength
    field_rank = FIELD_RANK.get(hit.matched_field, 0)
    source_rank = 1 if (hit.rule.sources and hit.rule.sources.strip()) else 0
    explicit_priority = int(hit.rule.priority or 0)
    return (
        exact_match_rank,
        specificity_rank,
        exact_or_keyword_rank,
        field_rank,
        decision_rank,
        source_rank,
        explicit_priority,
        hit.rule.rule_id,
    )


def _serialize_hit(hit: RuleHit) -> dict[str, Any]:
    return {
        "rule_id": hit.rule.rule_id,
        "decision": hit.rule.decision,
        "priority": hit.rule.priority,
        "matched_field": hit.matched_field,
        "matched_value": hit.matched_value,
        "match_strength": hit.match_strength,
        "exact_match": hit.exact_match,
        "sources": hit.rule.sources,
        "category": hit.rule.category,
        "blacklist_reason": hit.rule.blacklist_reason,
        "manufacturer": hit.rule.manufacturer,
        "match_type": hit.rule.match_type,
    }


def match_one_medication(medication_name: str, rules: Iterable[Rule]) -> dict:
    med_norm = normalize_text(medication_name)
    hits: list[RuleHit] = []
    for rule in rules:
        hit = _field_match(rule, med_norm)
        if hit:
            hits.append(hit)

    if not hits:
        return {
            "medication": medication_name,
            "decision": "Suitable",
            "winning_rule_id": None,
            "matched_rule_ids": [],
            "matched_rules": [],
            "explanation": "No blacklist rule matched.",
        }

    hits.sort(key=_hit_sort_key, reverse=True)
    winner = hits[0]
    matched_ids = sorted({h.rule.rule_id for h in hits})
    explanation_parts = [
        f"Matched {winner.matched_field} via {winner.rule.rule_id}",
        f"decision={winner.rule.decision}",
    ]
    if winner.rule.category:
        explanation_parts.append(f"category={winner.rule.category}")
    if winner.rule.blacklist_reason:
        explanation_parts.append(f"reason={winner.rule.blacklist_reason}")

    return {
        "medication": medication_name,
        "decision": winner.rule.decision,
        "winning_rule_id": winner.rule.rule_id,
        "matched_rule_ids": matched_ids,
        "matched_rules": [_serialize_hit(hit) for hit in hits],
        "explanation": "; ".join(explanation_parts) + ".",
    }


def evaluate_medications(medications: Iterable[str], rules: Iterable[Rule]) -> dict:
    rule_list = list(rules)
    med_results = [match_one_medication(m, rule_list) for m in medications]
    final_decision = "Suitable"
    final_winning_rule_id = None
    for res in med_results:
        if DECISION_WEIGHT.get(res["decision"], 0) > DECISION_WEIGHT.get(final_decision, 0):
            final_decision = res["decision"]
            final_winning_rule_id = res["winning_rule_id"]

    return {
        "final_decision": final_decision,
        "final_winning_rule_id": final_winning_rule_id,
        "results": med_results,
    }
