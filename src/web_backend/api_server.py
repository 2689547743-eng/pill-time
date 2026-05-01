"""Production-style backend service and HTTP server for PillTime web product."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from uuid import uuid4

from src.qa_pipeline.answer_generator import Citation, build_answer_payload
from src.qa_pipeline.answer_logger import append_answer_log, default_answer_log_path
from src.qa_pipeline.qa_app import PillTimeQAEngine
from src.qa_pipeline.safety_guard import evaluate_safety
from src.rule_engine.blacklist_matcher import evaluate_medications, load_rules
from src.web_backend.provider_adapter import ChatProvider, ProviderError, build_provider_from_env
from src.web_backend.session_store import InMemorySessionStore, SQLiteSessionStore, default_session_db_path, utc_now_iso


API_VERSION = "v1"
SERVICE_NAME = "pilltime-web-backend"
SERVICE_VERSION = "0.1.0"
RELEASE_CANDIDATE = "release_candidate_v1"
WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STATIC_DIR = WORKSPACE_ROOT / "web" / "chat"
DEFAULT_SUITABILITY_CRITERIA_PATH = WORKSPACE_ROOT / "data" / "product" / "suitability_criteria_v1.json"
DEFAULT_EXAMPLE_MEDICATION_LISTS_PATH = WORKSPACE_ROOT / "data" / "product" / "example_medication_lists_v1.json"
DEFAULT_SUPPORT_QA_BANK_PATH = WORKSPACE_ROOT / "data" / "product" / "support_qa_bank_v1.jsonl"
SUPPORT_TICKET_PATTERNS = [
    re.compile(r"\b(call(?:\s+me)?\s+back|callback)\b", re.I),
    re.compile(r"\b(refund|reimburse|compensation)\b", re.I),
    re.compile(r"\b(complaint|complain)\b", re.I),
    re.compile(r"\b(damaged|missing|lost|late|wrong)\b.{0,24}\b(parcel|delivery|order|medication|medicine)\b", re.I),
    re.compile(r"\b(change|update)\b.{0,16}\b(address|email|phone|details)\b", re.I),
    re.compile(r"\b(close|cancel)\b.{0,16}\b(account|service)\b", re.I),
]
MEDICATION_LINE_HINT = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(mg|mcg|g|ml|%))\b|"
    r"\b(tablets?|capsules?|drops?|cream|ointment|patch(?:es)?|solution|suspension|inhaler|spray|pen|injection|"
    r"syrup|gel|powder|granules|lozenges?|liquid|elixir|eye\s+ointment|eye\s+drops?|oral\s+solution)\b",
    re.I,
)
INLINE_MEDICATION_ITEM = re.compile(
    r"(?P<item>"
    r"[A-Za-z0-9][A-Za-z0-9'&/\-+]*(?:\s+[A-Za-z0-9'&/\-+]+){0,6}?"
    r"\s+\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|%)"
    r"(?:\s+[A-Za-z][A-Za-z/\-]*){0,4}?"
    r"\s+(?:tablets?|capsules?|drops?|cream|ointment|patch(?:es)?|solution|suspension|inhaler|spray|pen|"
    r"injection|syrup|gel|powder|granules|lozenges?|liquid|elixir)"
    r"(?:\s+[A-Za-z(][A-Za-z0-9().,&/\-']*){0,8}?"
    r")(?=\s+(?:[A-Z][A-Za-z0-9]|[0-9])|$)",
    re.I,
)


def _normalize_bank_text(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def _clean_medication_line(value: str) -> str:
    text = str(value or "").strip()
    text = re.sub(r"^[\-\*\u2022]+\s*", "", text)
    text = re.sub(r"^\d+[\.\)]\s*", "", text)
    return text.strip()


def _display_suitability_decision(value: str) -> str:
    decision = str(value or "").strip()
    if decision == "Needs Review":
        return "Requires Review"
    return decision or "Suitable"


class PillTimeBackendService:
    def __init__(
        self,
        *,
        kb_path: Path,
        rules_path: Path,
        criteria_path: Path | None = None,
        example_lists_path: Path | None = None,
        support_bank_path: Path | None = None,
        answer_log_path: Path | None = None,
        provider: ChatProvider | None = None,
        session_store: InMemorySessionStore | SQLiteSessionStore | None = None,
    ) -> None:
        self.kb_path = kb_path
        self.rules_path = rules_path
        self.criteria_path = criteria_path or DEFAULT_SUITABILITY_CRITERIA_PATH
        self.example_lists_path = example_lists_path or DEFAULT_EXAMPLE_MEDICATION_LISTS_PATH
        self.support_bank_path = support_bank_path or DEFAULT_SUPPORT_QA_BANK_PATH
        self.answer_log_path = answer_log_path or default_answer_log_path(kb_path.parents[2])
        self.qa_engine = PillTimeQAEngine.from_jsonl(kb_path)
        self.rules = load_rules(rules_path)
        self.suitability_criteria = self._load_suitability_criteria(self.criteria_path)
        self.example_medication_lists = self._load_suitability_criteria(self.example_lists_path)
        self.support_qa_bank = self._load_jsonl_payload(self.support_bank_path)
        self.provider = provider or build_provider_from_env()
        self.session_store = session_store or SQLiteSessionStore(default_session_db_path(kb_path.parents[2]))

    @staticmethod
    def _load_suitability_criteria(path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def _load_jsonl_payload(path: Path) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                items.append(json.loads(line))
        return {
            "version": "v1",
            "status": "draft",
            "title": "Support Q&A Bank",
            "summary": "Structured common customer support queries with standard responses and escalation triggers.",
            "last_updated": "2026-04-03T00:00:00Z",
            "items": items,
        }

    def health_payload(self) -> dict[str, Any]:
        payload = {
            "status": "ok",
            "service": SERVICE_NAME,
            "api_version": API_VERSION,
            "kb_path": self.kb_path.as_posix(),
            "rules_path": self.rules_path.as_posix(),
            "provider": self.provider.provider_name,
            "session_store": getattr(self.session_store, "store_name", "unknown"),
        }
        db_path = getattr(self.session_store, "db_path", None)
        if db_path is not None:
            payload["session_db_path"] = Path(db_path).as_posix()
        return payload

    def version_payload(self) -> dict[str, Any]:
        return {
            "service": SERVICE_NAME,
            "service_version": SERVICE_VERSION,
            "api_version": API_VERSION,
            "release_candidate": RELEASE_CANDIDATE,
            "updated_at": datetime(2026, 3, 7, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
        }

    def suitability_criteria_payload(self) -> dict[str, Any]:
        return dict(self.suitability_criteria)

    def example_medication_lists_payload(self) -> dict[str, Any]:
        return dict(self.example_medication_lists)

    def support_qa_bank_payload(self) -> dict[str, Any]:
        return dict(self.support_qa_bank)

    @staticmethod
    def _render_structured_text(sections: dict[str, Any]) -> str:
        evidence_lines = sections.get("evidence") or ["- No citations available."]
        return "\n".join(
            [
                "Answer:",
                str(sections.get("answer") or ""),
                "",
                "Evidence:",
                *[str(item) for item in evidence_lines],
                "",
                "Limitations:",
                str(sections.get("limitations") or ""),
                "",
                "Next Step:",
                str(sections.get("next_step") or ""),
            ]
        )

    def list_sessions(self, limit: int = 50) -> tuple[int, dict[str, Any]]:
        return HTTPStatus.OK, {"sessions": self.session_store.list_sessions(limit=limit)}

    def get_session(self, session_id: str) -> tuple[int, dict[str, Any]]:
        detail = self.session_store.get_session_detail(session_id)
        if detail is None:
            return HTTPStatus.NOT_FOUND, {"error": {"code": "not_found", "message": "Session not found"}}
        return HTTPStatus.OK, detail

    def add_feedback(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        session_id = str(payload.get("session_id") or "").strip()
        response_id = str(payload.get("response_id") or "").strip()
        feedback_type = str(payload.get("feedback_type") or "").strip()
        comment = str(payload.get("comment") or "").strip() or None
        if not session_id or not response_id or not feedback_type:
            return HTTPStatus.BAD_REQUEST, {
                "error": {"code": "bad_request", "message": "session_id, response_id, and feedback_type are required"}
            }
        if feedback_type not in {"helpful", "not_helpful", "unsafe", "other"}:
            return HTTPStatus.BAD_REQUEST, {
                "error": {"code": "bad_request", "message": "feedback_type must be helpful, not_helpful, unsafe, or other"}
            }
        record = self.session_store.add_feedback(
            session_id=session_id,
            response_id=response_id,
            feedback_type=feedback_type,
            comment=comment,
        )
        return HTTPStatus.OK, record

    def create_support_ticket(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        session_id = str(payload.get("session_id") or "").strip()
        response_id = str(payload.get("response_id") or "").strip()
        follow_up_route = str(payload.get("follow_up_route") or "pilltime_support").strip() or "pilltime_support"
        reason_code = str(payload.get("reason_code") or "human_resolution_required").strip() or "human_resolution_required"
        summary = str(payload.get("summary") or "").strip()
        if not session_id or not response_id:
            return HTTPStatus.BAD_REQUEST, {
                "error": {"code": "bad_request", "message": "session_id and response_id are required"}
            }
        ticket = self.session_store.create_support_ticket(
            session_id=session_id,
            response_id=response_id,
            follow_up_route=follow_up_route,
            reason_code=reason_code,
            summary=summary or "Support review requested from chat flow.",
        )
        return HTTPStatus.OK, ticket

    def list_review_items(self, limit: int = 100) -> tuple[int, dict[str, Any]]:
        return HTTPStatus.OK, {"review_items": self.session_store.list_review_items(limit=limit)}

    def update_review_status(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        review_id = str(payload.get("review_id") or "").strip()
        status = str(payload.get("status") or "").strip()
        if not review_id or not status:
            return HTTPStatus.BAD_REQUEST, {
                "error": {"code": "bad_request", "message": "review_id and status are required"}
            }
        try:
            record = self.session_store.update_review_status(review_id, status)
        except ValueError as exc:
            return HTTPStatus.BAD_REQUEST, {"error": {"code": "bad_request", "message": str(exc)}}
        if record is None:
            return HTTPStatus.NOT_FOUND, {"error": {"code": "not_found", "message": "Review item not found"}}
        return HTTPStatus.OK, record

    def _build_system_prompt(self) -> str:
        return (
            "You are the PillTime web assistant. "
            "Use only the provided grounded evidence. "
            "Do not invent facts. "
            "Do not make promises you cannot verify from the approved sources. "
            "Do not provide individualized medication advice. "
            "Use calm, compassionate, plain patient-facing language. "
            "Keep the answer concise and aligned with the supplied citations."
        )

    def _build_user_prompt(self, *, question: str, citations: list[Citation], retrieved: list[dict[str, Any]]) -> str:
        evidence_lines = []
        for citation in citations:
            evidence_lines.append(f"- {citation.source_id}: {citation.evidence_text or ''} {citation.source_url}".strip())
        retrieved_lines = []
        for item in retrieved[:3]:
            retrieved_lines.append(f"- {item['id']}: {item['question']} => {item['answer']}")
        return "\n".join(
            [
                f"User question: {question}",
                "Citations:",
                *(evidence_lines or ["- none"]),
                "Retrieved evidence:",
                *(retrieved_lines or ["- none"]),
                "Return a grounded answer that stays inside PillTime scope.",
            ]
        )

    def _prepare_grounded_answer(self, question: str, *, top_k: int, citation_k: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        retrieved = self.qa_engine.retriever.retrieve(question, top_k=max(top_k, citation_k))
        reranked = self.qa_engine.reranker.rerank(question, retrieved, top_k=max(top_k, citation_k)) if retrieved else []
        confidence = self.qa_engine._confidence_from_results(reranked)
        citations = self.qa_engine._citations_from_results(reranked, citation_k=citation_k)
        draft_answer = self.qa_engine._compose_draft_answer(question, reranked)
        decision = evaluate_safety(question, evidence_count=len(citations), confidence=confidence)
        payload = build_answer_payload(
            question=question,
            draft_answer=draft_answer,
            citations=citations,
            decision=decision,
            confidence=confidence,
        )
        payload["log"]["retrieved_ids"] = [item.id for item in reranked[:top_k]]
        payload["log"]["retrieved_count"] = len(reranked[:top_k])
        payload["citations"] = citations
        return payload, [asdict(item) for item in reranked[:top_k]]

    def _match_support_bank_entry(self, question: str) -> dict[str, Any] | None:
        question_norm = _normalize_bank_text(question)
        question_tokens = set(question_norm.split())
        if not question_tokens:
            return None

        best_item: dict[str, Any] | None = None
        best_score = 0.0
        for item in self.support_qa_bank.get("items", []):
            phrases = list(item.get("query_pattern") or [])
            phrases.extend(
                [
                    item.get("canonical_question") or "",
                    item.get("source_question") or "",
                ]
            )
            for phrase in phrases:
                phrase_norm = _normalize_bank_text(str(phrase or ""))
                if not phrase_norm:
                    continue
                if question_norm == phrase_norm:
                    score = 1.0
                elif phrase_norm and phrase_norm in question_norm:
                    score = 0.94
                elif question_norm and question_norm in phrase_norm:
                    score = 0.88
                else:
                    phrase_tokens = set(phrase_norm.split())
                    overlap = len(question_tokens & phrase_tokens)
                    if overlap == 0:
                        score = 0.0
                    else:
                        phrase_coverage = overlap / max(len(phrase_tokens), 1)
                        question_coverage = overlap / max(len(question_tokens), 1)
                        score = (0.62 * phrase_coverage) + (0.28 * question_coverage)
                if str(item.get("canonical_question") or "") == str(phrase or ""):
                    score += 0.03
                if score > best_score:
                    best_score = score
                    best_item = item
        if best_score < 0.78:
            return None
        return dict(best_item or {})

    def _prepare_support_bank_answer(self, question: str, entry: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        citations = [
            Citation(
                source_id=str(entry.get("qa_id") or "support_bank"),
                source_url=str(entry.get("source_url") or ""),
                evidence_text=str(entry.get("canonical_question") or "") or None,
            )
        ]
        confidence = 0.95
        decision = evaluate_safety(question, evidence_count=len(citations), confidence=confidence)
        payload = build_answer_payload(
            question=question,
            draft_answer=str(entry.get("standard_response") or ""),
            citations=citations,
            decision=decision,
            confidence=confidence,
        )
        payload["log"]["retrieved_ids"] = [str(entry.get("qa_id") or "support_bank")]
        payload["log"]["retrieved_count"] = 1
        payload["log"]["matched_support_qa_id"] = str(entry.get("qa_id") or "")
        payload["log"]["response_mode"] = "support_bank"
        payload["citations"] = citations
        retrieved = [
            {
                "id": str(entry.get("qa_id") or "support_bank"),
                "score": confidence,
                "source_type": str(entry.get("source_type") or "support_bank"),
                "question": str(entry.get("canonical_question") or ""),
                "answer": str(entry.get("standard_response") or ""),
                "granularity": "support_bank",
                "matched_text": str(entry.get("canonical_question") or ""),
            }
        ]
        return payload, retrieved

    @staticmethod
    def _looks_like_medication_line(line: str) -> bool:
        value = _clean_medication_line(line)
        if not value:
            return False
        if len(value) > 120:
            return False
        if any(mark in value for mark in ["?", "!", ":", ";"]):
            return False
        token_count = len(value.split())
        if token_count < 2 or token_count > 10:
            return False
        return bool(MEDICATION_LINE_HINT.search(value))

    def _extract_medication_list(self, question: str) -> list[str] | None:
        raw_lines = [_clean_medication_line(line) for line in str(question or "").splitlines()]
        lines = [line for line in raw_lines if line]
        if len(lines) < 2:
            return self._extract_inline_medication_list(str(question or ""))

        direct_hits = [line for line in lines if self._looks_like_medication_line(line)]
        if len(direct_hits) >= 2 and (len(direct_hits) / len(lines)) >= 0.7:
            return lines

        if len(lines) >= 3:
            tail = lines[1:]
            tail_hits = [line for line in tail if self._looks_like_medication_line(line)]
            if len(tail_hits) >= 2 and (len(tail_hits) / len(tail)) >= 0.7:
                return tail

        return self._extract_inline_medication_list(str(question or ""))

    def _extract_inline_medication_list(self, question: str) -> list[str] | None:
        text = re.sub(r"\s+", " ", str(question or "")).strip()
        if not text:
            return None

        if "," in text or ";" in text:
            parts = [_clean_medication_line(part) for part in re.split(r"\s*[,;]\s*", text)]
            items = [part for part in parts if part]
            item_hits = [item for item in items if self._looks_like_medication_line(item)]
            if len(items) >= 2 and len(item_hits) >= 2 and (len(item_hits) / len(items)) >= 0.7:
                return items

        matches: list[str] = []
        covered_chars = 0
        inline_matches = list(INLINE_MEDICATION_ITEM.finditer(text))
        for index, match in enumerate(inline_matches):
            start = match.start("item")
            end = match.end("item")
            next_start = inline_matches[index + 1].start("item") if index + 1 < len(inline_matches) else len(text)
            item_text = match.group("item")
            gap_text = text[end:next_start].strip()
            if gap_text and len(gap_text) <= 80 and not re.search(r"\b\d+(?:\.\d+)?\s*(mg|mcg|g|ml|%)\b", gap_text, re.I):
                item_text = f"{item_text} {gap_text}"
                segment_end = next_start
            else:
                segment_end = end

            item = _clean_medication_line(item_text)
            if not self._looks_like_medication_line(item):
                continue
            matches.append(item)
            covered_chars += segment_end - start

        if len(matches) < 2:
            return None

        coverage_ratio = covered_chars / max(len(text), 1)
        if coverage_ratio < 0.72:
            return None
        return matches

    @staticmethod
    def _suitability_explanation_text(result: dict[str, Any]) -> str:
        decision = str(result.get("decision") or "Suitable")
        matched_rules = result.get("matched_rules") or []
        top_rule = matched_rules[0] if matched_rules else {}
        category = str(top_rule.get("category") or "").strip().lower()
        sources = str(top_rule.get("sources") or "").strip().lower()
        reason = str(top_rule.get("blacklist_reason") or "").strip()
        if decision == "Suitable":
            return "No blacklist rule matched."
        if "bnf formulation incompatibility" in category or "bnf formulation incompatibility" in sources:
            return "This formulation is not suitable for pouching under the current formulation rules."
        if "mca stability blacklist" in sources:
            return "Manual pharmacy review is needed because this item is flagged in the current stability blacklist."
        if reason and reason.lower() not in {"incompatible", "none"}:
            return reason
        explanation = str(result.get("explanation") or "").strip()
        if explanation:
            return explanation
        return "A structured suitability rule requires follow-up."

    def _prepare_suitability_chat_answer(self, medications: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        normalized_medications = [_clean_medication_line(item) for item in medications]
        source_medications = [item for item in normalized_medications if item]
        unique_medications: list[str] = []
        medication_counts: dict[str, int] = {}
        for item in source_medications:
            medication_counts[item] = medication_counts.get(item, 0) + 1
            if item not in unique_medications:
                unique_medications.append(item)

        output = evaluate_medications(unique_medications, self.rules)
        final_decision = str(output.get("final_decision") or "Suitable")
        results = output.get("results") or []
        unique_items = len(results)
        total_entries = len(source_medications)
        suitable_count = sum(1 for item in results if str(item.get("decision") or "") == "Suitable")
        review_count = sum(1 for item in results if str(item.get("decision") or "") == "Needs Review")
        not_suitable_count = sum(1 for item in results if str(item.get("decision") or "") == "Not Suitable")

        final_decision_display = _display_suitability_decision(final_decision)
        item_phrase = "medication item" if unique_items == 1 else "medication items"
        if total_entries > unique_items:
            count_prefix = f"I checked {unique_items} unique {item_phrase} ({total_entries} entries provided)"
        else:
            count_prefix = f"I checked {unique_items} {item_phrase}"

        if final_decision == "Suitable":
            answer_text = f"{count_prefix} against the current pouchability rules. Overall result: Suitable."
            if unique_items:
                answer_text += " None of the unique medication items matched a blacklist rule."
            next_step = (
                "You can use the Suitability Criteria page for a fuller rule-based review, "
                "or contact PillTime support if you need an operational follow-up."
            )
        elif final_decision == "Needs Review":
            answer_text = f"{count_prefix} against the current pouchability rules. Overall result: Requires Review."
            answer_text += (
                f" {review_count} unique item{'s' if review_count != 1 else ''} need"
                " manual review before pouching."
            )
            next_step = (
                "At least one item needs manual review before pouching. "
                "Please ask a pharmacist or the PillTime support team to review the flagged items."
            )
        else:
            answer_text = f"{count_prefix} against the current pouchability rules. Overall result: Not Suitable."
            answer_text += (
                f" {not_suitable_count} unique item{'s' if not_suitable_count != 1 else ''} should not be pouched, "
                f"and {review_count} unique item{'s' if review_count != 1 else ''} still need manual review."
            )
            next_step = (
                "At least one item should not be pouched under the current rules. "
                "Please ask a pharmacist or the PillTime support team to review the regimen before proceeding."
            )

        evidence_lines = []
        for item in results[:12]:
            medication_name = str(item.get("medication") or "")
            count = medication_counts.get(medication_name, 1)
            repeat_suffix = f" (listed {count} times)" if count > 1 else ""
            evidence_lines.append(
                f"- {medication_name}{repeat_suffix}: "
                f"{_display_suitability_decision(str(item.get('decision') or 'Suitable'))}. "
                f"{self._suitability_explanation_text(item)}"
            )
        if not evidence_lines:
            evidence_lines = ["- No medication rows were parsed."]

        sections = {
            "answer": answer_text,
            "evidence": evidence_lines,
            "limitations": (
                "This is a rule-based pouchability check. It does not assess patient-specific history, diagnosis, "
                "prescriber instructions, or wider clinical suitability."
            ),
            "next_step": next_step,
        }

        payload = {
            "text": self._render_structured_text(sections),
            "sections": sections,
            "log": {
                "question": "\n".join(medications),
                "risk_label": "low",
                "confidence": 1.0,
                "citations": [],
                "citation_count": 0,
                "action": "answer",
                "escalation_required": False,
                "reasons": ["auto-routed to deterministic suitability workflow"],
                "follow_up_route": "none",
                "answer_text": answer_text,
                "limitations": sections["limitations"],
                "next_step": next_step,
                "structured_output_complete": True,
                "retrieved_ids": [str(item.get("winning_rule_id") or item.get("medication") or "") for item in results],
                "retrieved_count": len(results),
                "response_mode": "suitability_chat_route",
                "suitability_final_decision": final_decision,
                "suitability_final_decision_display": final_decision_display,
                "suitability_counts": {
                    "suitable": suitable_count,
                    "requires_review": review_count,
                    "not_suitable": not_suitable_count,
                },
                "suitability_input_count": total_entries,
                "suitability_unique_input_count": unique_items,
            },
            "citations": [],
        }
        retrieved = [
            {
                "id": str(item.get("winning_rule_id") or item.get("medication") or ""),
                "score": 1.0,
                "source_type": "suitability_rule_engine",
                "question": str(item.get("medication") or ""),
                "answer": str(item.get("explanation") or ""),
                "granularity": "medication_list",
                "matched_text": str(item.get("medication") or ""),
            }
            for item in results
        ]
        return payload, retrieved

    @staticmethod
    def _question_needs_support_ticket(question: str) -> bool:
        text = question or ""
        return any(pattern.search(text) for pattern in SUPPORT_TICKET_PATTERNS)

    def _attach_support_ticket(
        self,
        *,
        session_id: str,
        response_id: str,
        question: str,
        grounded_payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        action = str(grounded_payload["log"].get("action") or "")
        follow_up_route = str(grounded_payload["log"].get("follow_up_route") or "none")
        reason_code = ""
        should_create_ticket = False

        if action != "answer" and follow_up_route == "pilltime_support":
            should_create_ticket = True
            reason_code = "insufficient_evidence" if action == "refuse" else "human_resolution_required"
        elif self._question_needs_support_ticket(question) and follow_up_route not in {"gp_or_pharmacist", "nhs_111"}:
            should_create_ticket = True
            reason_code = "customer_support_follow_up"
            grounded_payload["log"]["follow_up_route"] = "pilltime_support"

        if not should_create_ticket:
            return None

        ticket = self.session_store.create_support_ticket(
            session_id=session_id,
            response_id=response_id,
            follow_up_route="pilltime_support",
            reason_code=reason_code,
            summary=question[:180] or "Support review requested from chat flow.",
        )
        reference = str(ticket["ticket_reference"])
        ticket_copy = (
            f"I've created a PillTime support ticket for this request. "
            f"Your reference number is {reference}. Please keep this for any follow-up with the support team."
        )
        existing_next_step = str(grounded_payload["sections"].get("next_step") or "").strip()
        grounded_payload["sections"]["next_step"] = (
            f"{existing_next_step} {ticket_copy}".strip() if existing_next_step else ticket_copy
        )
        grounded_payload["text"] = self._render_structured_text(grounded_payload["sections"])
        grounded_payload["log"]["next_step"] = grounded_payload["sections"]["next_step"]
        grounded_payload["log"]["follow_up_route"] = "pilltime_support"
        grounded_payload["log"]["support_ticket_reference"] = reference
        grounded_payload["log"]["support_ticket_status"] = str(ticket["status"])
        return ticket

    def chat(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        question = str(payload.get("message") or payload.get("question") or "").strip()
        if not question:
            return HTTPStatus.BAD_REQUEST, {"error": {"code": "bad_request", "message": "Question is required"}}

        top_k = int(payload.get("top_k") or 5)
        citation_k = int(payload.get("citation_k") or 3)
        session = self.session_store.get_or_create(payload.get("session_id"))
        user_message = self.session_store.append_message(session.session_id, "user", question)

        medication_list = self._extract_medication_list(question)
        matched_support_entry = None if medication_list is not None else self._match_support_bank_entry(question)
        if medication_list is not None:
            grounded_payload, retrieved = self._prepare_suitability_chat_answer(medication_list)
        elif matched_support_entry is not None:
            grounded_payload, retrieved = self._prepare_support_bank_answer(question, matched_support_entry)
        else:
            grounded_payload, retrieved = self._prepare_grounded_answer(question, top_k=top_k, citation_k=citation_k)
        final_answer_text = grounded_payload["sections"]["answer"]
        provider_meta = {"name": self.provider.provider_name, "model": self.provider.model_name}

        if grounded_payload["log"]["action"] == "answer" and medication_list is not None:
            provider_meta = {"name": "suitability_engine", "model": "deterministic-pouchability-rules"}
        elif grounded_payload["log"]["action"] == "answer" and matched_support_entry is not None:
            provider_meta = {"name": "support_bank", "model": "approved-standard-response"}
        elif grounded_payload["log"]["action"] == "answer":
            try:
                generated = self.provider.generate_answer(
                    system_prompt=self._build_system_prompt(),
                    user_prompt=self._build_user_prompt(
                        question=question,
                        citations=grounded_payload["citations"],
                        retrieved=retrieved,
                    ),
                    grounded_answer=final_answer_text,
                )
                final_answer_text = generated.text.strip() or final_answer_text
                provider_meta = {"name": generated.provider_name, "model": generated.model_name}
                rebuilt = build_answer_payload(
                    question=question,
                    draft_answer=final_answer_text,
                    citations=grounded_payload["citations"],
                    decision=evaluate_safety(
                        question,
                        evidence_count=len(grounded_payload["citations"]),
                        confidence=float(grounded_payload["log"]["confidence"]),
                    ),
                    confidence=float(grounded_payload["log"]["confidence"]),
                )
                grounded_payload["text"] = rebuilt["text"]
                grounded_payload["sections"] = rebuilt["sections"]
                grounded_payload["log"].update(rebuilt["log"])
                grounded_payload["log"]["retrieved_ids"] = [item["id"] for item in retrieved]
                grounded_payload["log"]["retrieved_count"] = len(retrieved)
            except ProviderError as exc:
                return HTTPStatus.SERVICE_UNAVAILABLE, {
                    "error": {"code": "provider_unavailable", "message": str(exc)},
                    "session_id": session.session_id,
                }

        response_id = f"resp_{uuid4().hex[:12]}"
        support_ticket = self._attach_support_ticket(
            session_id=session.session_id,
            response_id=response_id,
            question=question,
            grounded_payload=grounded_payload,
        )
        response_metadata = {
            "response_mode": grounded_payload["log"].get("response_mode"),
            "suitability_final_decision": grounded_payload["log"].get("suitability_final_decision"),
            "suitability_final_decision_display": grounded_payload["log"].get("suitability_final_decision_display"),
            "suitability_counts": grounded_payload["log"].get("suitability_counts"),
            "suitability_input_count": grounded_payload["log"].get("suitability_input_count"),
            "suitability_unique_input_count": grounded_payload["log"].get("suitability_unique_input_count"),
        }
        assistant_created_at = utc_now_iso()
        assistant_message = self.session_store.append_message(
            session.session_id,
            "assistant",
            grounded_payload["text"],
            metadata={
                "response_id": response_id,
                "action": grounded_payload["log"]["action"],
                "risk_label": grounded_payload["log"]["risk_label"],
                "sections": grounded_payload["sections"],
                "citations": grounded_payload["log"]["citations"],
                "retrieved_ids": grounded_payload["log"]["retrieved_ids"],
                "provider": provider_meta,
                "follow_up_route": grounded_payload["log"].get("follow_up_route", "none"),
                "support_ticket": support_ticket,
                "metadata": response_metadata,
                "created_at": assistant_created_at,
            },
        )

        log_record = {
            "log_id": f"log_{uuid4().hex[:12]}",
            "response_id": response_id,
            "session_id": session.session_id,
            "user_message_id": user_message["message_id"],
            "assistant_message_id": assistant_message["message_id"],
            "question": question,
            "text": grounded_payload["text"],
            "sections": grounded_payload["sections"],
            "log": {
                **grounded_payload["log"],
                "provider_name": provider_meta["name"],
                "model_name": provider_meta["model"],
            },
            "retrieved": retrieved,
            "support_ticket": support_ticket,
        }
        append_answer_log(self.answer_log_path, log_record)
        self.session_store.record_response(
            {
                "response_id": response_id,
                "session_id": session.session_id,
                "user_message_id": user_message["message_id"],
                "assistant_message_id": assistant_message["message_id"],
                "action": grounded_payload["log"]["action"],
                "risk_label": grounded_payload["log"]["risk_label"],
                "answer_text": grounded_payload["sections"]["answer"],
                "citations": grounded_payload["log"]["citations"],
                "retrieved_ids": grounded_payload["log"]["retrieved_ids"],
                "structured_output_complete": grounded_payload["log"]["structured_output_complete"],
                "provider_name": provider_meta["name"],
                "model_name": provider_meta["model"],
                "created_at": assistant_created_at,
            }
        )

        return HTTPStatus.OK, {
            "session_id": session.session_id,
            "response_id": response_id,
            "message_id": assistant_message["message_id"],
            "action": grounded_payload["log"]["action"],
            "risk_label": grounded_payload["log"]["risk_label"],
            "answer": grounded_payload["sections"]["answer"],
            "sections": grounded_payload["sections"],
            "citations": grounded_payload["log"]["citations"],
            "retrieved_ids": grounded_payload["log"]["retrieved_ids"],
            "provider": provider_meta,
            "follow_up_route": grounded_payload["log"].get("follow_up_route", "none"),
            "support_ticket": support_ticket,
            "metadata": response_metadata,
            "created_at": assistant_created_at,
        }

    def suitability(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        medications = payload.get("medications") or []
        if not isinstance(medications, list) or not [m for m in medications if str(m).strip()]:
            return HTTPStatus.BAD_REQUEST, {"error": {"code": "bad_request", "message": "medications is required"}}
        meds = [str(m).strip() for m in medications if str(m).strip()]
        session_id = str(payload.get("session_id") or "").strip() or None
        out = evaluate_medications(meds, self.rules)
        result_id = f"suit_{uuid4().hex[:12]}"
        return HTTPStatus.OK, {
            "session_id": session_id,
            "result_id": result_id,
            "final_decision": out["final_decision"],
            "final_winning_rule_id": out["final_winning_rule_id"],
            "results": out["results"],
            "created_at": utc_now_iso(),
        }


def _resolve_static_asset(static_dir: Path | None, relative_path: str) -> Path | None:
    if static_dir is None:
        return None
    candidate = (static_dir / relative_path).resolve()
    try:
        candidate.relative_to(static_dir.resolve())
    except ValueError:
        return None
    if not candidate.exists() or not candidate.is_file():
        return None
    return candidate


def make_handler(service: PillTimeBackendService, static_dir: Path | None = None):
    class PillTimeBackendHandler(BaseHTTPRequestHandler):
        server_version = "PillTimeBackend/0.1"

        def log_message(self, format: str, *args) -> None:
            return

        def _write_bytes(self, body: bytes, *, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _write_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._write_bytes(body, content_type="application/json; charset=utf-8", status=status)

        def _read_json_body(self) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                return json.loads(raw.decode("utf-8")), None
            except json.JSONDecodeError:
                return None, {"error": {"code": "bad_request", "message": "Invalid JSON body"}}

        def _serve_static(self, relative_path: str, content_type: str) -> bool:
            asset = _resolve_static_asset(static_dir, relative_path)
            if asset is None:
                return False
            self._write_bytes(asset.read_bytes(), content_type=content_type)
            return True

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path in {"/", "/index.html"} and self._serve_static("index.html", "text/html; charset=utf-8"):
                return
            if path == "/review" and self._serve_static("review.html", "text/html; charset=utf-8"):
                return
            if path == "/criteria" and self._serve_static("criteria.html", "text/html; charset=utf-8"):
                return
            if path == "/examples" and self._serve_static("examples.html", "text/html; charset=utf-8"):
                return
            if path == "/support-bank" and self._serve_static("support_bank.html", "text/html; charset=utf-8"):
                return
            if path == "/styles.css" and self._serve_static("styles.css", "text/css; charset=utf-8"):
                return
            if path == "/app.js" and self._serve_static("app.js", "application/javascript; charset=utf-8"):
                return
            if path == "/review.js" and self._serve_static("review.js", "application/javascript; charset=utf-8"):
                return
            if path == "/criteria.js" and self._serve_static("criteria.js", "application/javascript; charset=utf-8"):
                return
            if path == "/examples.js" and self._serve_static("examples.js", "application/javascript; charset=utf-8"):
                return
            if path == "/support_bank.js" and self._serve_static("support_bank.js", "application/javascript; charset=utf-8"):
                return
            if path == "/favicon.svg" and self._serve_static("favicon.svg", "image/svg+xml"):
                return
            if path == "/api/health":
                self._write_json(service.health_payload())
                return
            if path == "/api/version":
                self._write_json(service.version_payload())
                return
            if path == "/api/suitability-criteria":
                self._write_json(service.suitability_criteria_payload())
                return
            if path == "/api/example-medication-lists":
                self._write_json(service.example_medication_lists_payload())
                return
            if path == "/api/support-qa-bank":
                self._write_json(service.support_qa_bank_payload())
                return
            if path == "/api/sessions":
                params = parse_qs(parsed.query or "")
                try:
                    limit_raw = int((params.get("limit") or ["50"])[0])
                except ValueError:
                    limit_raw = 50
                status, payload = service.list_sessions(limit=limit_raw)
                self._write_json(payload, status=status)
                return
            if path.startswith("/api/sessions/"):
                session_id = unquote(path.removeprefix("/api/sessions/")).strip()
                status, payload = service.get_session(session_id)
                self._write_json(payload, status=status)
                return
            if path == "/api/review-items":
                params = parse_qs(parsed.query or "")
                try:
                    limit_raw = int((params.get("limit") or ["100"])[0])
                except ValueError:
                    limit_raw = 100
                status, payload = service.list_review_items(limit=limit_raw)
                self._write_json(payload, status=status)
                return
            self._write_json({"error": {"code": "not_found", "message": "Not found"}}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            data, err = self._read_json_body()
            if err is not None:
                self._write_json(err, status=HTTPStatus.BAD_REQUEST)
                return
            if self.path == "/api/chat":
                status, payload = service.chat(data or {})
                self._write_json(payload, status=status)
                return
            if self.path == "/api/suitability":
                status, payload = service.suitability(data or {})
                self._write_json(payload, status=status)
                return
            if self.path == "/api/feedback":
                status, payload = service.add_feedback(data or {})
                self._write_json(payload, status=status)
                return
            if self.path == "/api/support-ticket":
                status, payload = service.create_support_ticket(data or {})
                self._write_json(payload, status=status)
                return
            if self.path == "/api/review-items/status":
                status, payload = service.update_review_status(data or {})
                self._write_json(payload, status=status)
                return
            self._write_json({"error": {"code": "not_found", "message": "Not found"}}, status=HTTPStatus.NOT_FOUND)

    return PillTimeBackendHandler


def create_server(
    host: str,
    port: int,
    *,
    kb_path: Path,
    rules_path: Path,
    criteria_path: Path | None = None,
    example_lists_path: Path | None = None,
    support_bank_path: Path | None = None,
    answer_log_path: Path | None = None,
    provider: ChatProvider | None = None,
    static_dir: Path | None = None,
    session_store: InMemorySessionStore | SQLiteSessionStore | None = None,
) -> ThreadingHTTPServer:
    service = PillTimeBackendService(
        kb_path=kb_path,
        rules_path=rules_path,
        criteria_path=criteria_path,
        example_lists_path=example_lists_path,
        support_bank_path=support_bank_path,
        answer_log_path=answer_log_path,
        provider=provider,
        session_store=session_store,
    )
    handler = make_handler(service, static_dir=(static_dir or DEFAULT_STATIC_DIR))
    return ThreadingHTTPServer((host, port), handler)
