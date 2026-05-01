"""Lightweight reranker for hybrid retrieval candidates."""

from __future__ import annotations

import re

from src.qa_pipeline.retriever import RetrievedDoc, normalize_text, tokenize


class SimpleReranker:
    def rerank(self, query: str, candidates: list[RetrievedDoc], top_k: int) -> list[RetrievedDoc]:
        q_norm = normalize_text(query)
        q_tokens = set(tokenize(query))

        rescored: list[tuple[float, RetrievedDoc]] = []
        for c in candidates:
            question_norm = normalize_text(c.question)
            answer_norm = normalize_text(c.answer)
            doc_tokens = set(tokenize(c.question + " " + c.answer))

            token_overlap = len(q_tokens & doc_tokens) / max(len(q_tokens), 1)
            phrase_bonus = 0.0
            if q_norm and q_norm in question_norm:
                phrase_bonus += 0.45
            elif q_norm and q_norm in answer_norm:
                phrase_bonus += 0.25

            starts_with_bonus = 0.15 if question_norm.startswith(q_norm) and q_norm else 0.0
            granularity_bonus = 0.08 if c.granularity in {"faq", "document"} else 0.04

            new_score = c.score + (0.35 * token_overlap) + phrase_bonus + starts_with_bonus + granularity_bonus
            rescored.append((new_score, c))

        rescored.sort(key=lambda x: x[0], reverse=True)

        out: list[RetrievedDoc] = []
        for score, doc in rescored[:top_k]:
            out.append(
                RetrievedDoc(
                    id=doc.id,
                    score=score,
                    source_type=doc.source_type,
                    question=doc.question,
                    answer=doc.answer,
                    granularity=doc.granularity,
                    matched_text=doc.matched_text,
                )
            )
        return out
