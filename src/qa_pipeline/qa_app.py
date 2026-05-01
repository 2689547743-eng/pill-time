"""Minimal end-to-end QA entrypoint for PillTime."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
from pathlib import Path
from typing import Any

from src.qa_pipeline.answer_generator import Citation, build_answer_payload
from src.qa_pipeline.answer_logger import append_answer_log, default_answer_log_path
from src.qa_pipeline.reranker import SimpleReranker
from src.qa_pipeline.retriever import RetrievedDoc, SimpleRetriever, tokenize
from src.qa_pipeline.safety_guard import evaluate_safety


@dataclass(frozen=True)
class QAResult:
    text: str
    log: dict[str, Any]
    retrieved: list[dict[str, Any]]
    sections: dict[str, Any]


class PillTimeQAEngine:
    def __init__(self, kb_rows: list[dict[str, Any]], answer_log_path: str | Path | None = None) -> None:
        self.kb_rows = kb_rows
        self.kb_by_id = {str(row.get("id") or ""): row for row in kb_rows}
        self.retriever = SimpleRetriever(kb_rows)
        self.reranker = SimpleReranker()
        self.answer_log_path = Path(answer_log_path) if answer_log_path else None

    @classmethod
    def from_jsonl(cls, kb_path: str | Path, answer_log_path: str | Path | None = None) -> "PillTimeQAEngine":
        rows: list[dict[str, Any]] = []
        with Path(kb_path).open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return cls(rows, answer_log_path=answer_log_path)

    def _confidence_from_results(self, results: list[RetrievedDoc]) -> float:
        if not results:
            return 0.0
        top_score = max(results[0].score, 0.0)
        if top_score >= 8:
            return 0.92
        if top_score >= 5:
            return 0.85
        if top_score >= 3:
            return 0.72
        if top_score >= 1:
            return 0.55
        return 0.25

    def _citations_from_results(self, results: list[RetrievedDoc], citation_k: int) -> list[Citation]:
        citations: list[Citation] = []
        for item in results[:citation_k]:
            row = self.kb_by_id.get(item.id, {})
            citations.append(
                Citation(
                    source_id=item.id,
                    source_url=str(row.get("source_url") or ""),
                    evidence_text=str(row.get("question") or "")[:220] or None,
                )
            )
        return citations

    def _clean_answer_text(self, text: str) -> str:
        cleaned = (text or "").replace("#", " ")
        cleaned = cleaned.replace("•", ". ")
        cleaned = re.sub(r"\s*-\s*", ". ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned.strip()

    def _answer_sentences(self, text: str) -> list[str]:
        cleaned = self._clean_answer_text(text)
        if not cleaned:
            return []
        parts = re.split(r"(?<=[.!?])\s+|;\s+", cleaned)
        return [p.strip() for p in parts if p.strip()]

    def _sentence_score(self, question: str, sentence: str, *, result_rank: int) -> float:
        q_tokens = set(tokenize(question))
        s_tokens = set(tokenize(sentence))
        overlap = len(q_tokens & s_tokens)
        score = float(overlap * 3)
        q_norm = re.sub(r"\s+", " ", question.lower()).strip()
        s_norm = re.sub(r"\s+", " ", sentence.lower()).strip()
        if q_norm and q_norm in s_norm:
            score += 4.0
        if len(sentence) >= 60:
            score += 0.5
        score -= result_rank * 0.3
        return score

    def _compose_draft_answer(self, question: str, results: list[RetrievedDoc], max_sentences: int = 4) -> str:
        if not results:
            return ""

        top1_sentences = self._answer_sentences(results[0].answer)
        if 1 <= len(top1_sentences) <= 4:
            chosen = list(top1_sentences)
            seen = {re.sub(r"[^a-z0-9]+", " ", s.lower()).strip() for s in chosen}
            extra_scored: list[tuple[float, str]] = []
            for result_rank, item in enumerate(results[1:3], start=1):
                for sentence in self._answer_sentences(item.answer):
                    norm = re.sub(r"[^a-z0-9]+", " ", sentence.lower()).strip()
                    if not norm or norm in seen:
                        continue
                    extra_scored.append((self._sentence_score(question, sentence, result_rank=result_rank), sentence))
            extra_scored.sort(key=lambda row: row[0], reverse=True)
            for _, sentence in extra_scored:
                chosen.append(sentence)
                if len(chosen) >= max_sentences:
                    break
            return " ".join(chosen[:max_sentences])

        scored_sentences: list[tuple[float, int, int, str]] = []
        for result_rank, item in enumerate(results[:3]):
            for sentence_rank, sentence in enumerate(self._answer_sentences(item.answer)):
                scored_sentences.append(
                    (
                        self._sentence_score(question, sentence, result_rank=result_rank),
                        result_rank,
                        sentence_rank,
                        sentence,
                    )
                )

        scored_sentences.sort(key=lambda row: (row[0], -row[1], -row[2]), reverse=True)

        chosen: list[str] = []
        seen: set[str] = set()
        for _, _, _, sentence in scored_sentences:
            norm = re.sub(r"[^a-z0-9]+", " ", sentence.lower()).strip()
            if not norm or norm in seen:
                continue
            seen.add(norm)
            chosen.append(sentence)
            if len(chosen) >= max_sentences:
                break

        if not chosen:
            return self._clean_answer_text(results[0].answer)

        return " ".join(chosen[:max_sentences])

    def answer_question(
        self,
        question: str,
        *,
        top_k: int = 5,
        citation_k: int = 3,
        log_path: str | Path | None = None,
    ) -> QAResult:
        retrieved = self.retriever.retrieve(question, top_k=max(top_k, citation_k))
        reranked = self.reranker.rerank(question, retrieved, top_k=max(top_k, citation_k)) if retrieved else []
        confidence = self._confidence_from_results(reranked)
        citations = self._citations_from_results(reranked, citation_k=citation_k)
        draft_answer = self._compose_draft_answer(question, reranked)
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

        record = {
            "question": question,
            "text": payload["text"],
            "sections": payload["sections"],
            "log": payload["log"],
            "retrieved": [asdict(item) for item in reranked[:top_k]],
        }
        effective_log_path = Path(log_path) if log_path else self.answer_log_path
        if effective_log_path:
            append_answer_log(effective_log_path, record)
            payload["log"]["answer_log_path"] = effective_log_path.as_posix()

        return QAResult(
            text=payload["text"],
            log=payload["log"],
            retrieved=[asdict(item) for item in reranked[:top_k]],
            sections=payload["sections"],
        )


def default_engine_log_path() -> Path:
    return default_answer_log_path()
