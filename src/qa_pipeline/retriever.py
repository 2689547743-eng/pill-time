"""Hybrid dual-granularity retriever for PillTime QA corpus."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import math
import re
from typing import Iterable


_TOKEN_RE = re.compile(r"[a-z0-9]+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
QUERY_EXPANSION_RULES = [
    (re.compile(r"^pilltime$", re.I), "who are pilltime pharmacy service"),
    (re.compile(r"\bfree\b.*\bpaid\b|\bpaid\b.*\bfree\b", re.I), "cost charge fee pricing free of charge"),
    (re.compile(r"\bmanual\b.*\bpouch|\bpouch\b.*\bmanual\b", re.I), "pouching process how do you pouch"),
    (re.compile(r"\bwho\b.*\bget\b.*\binjections\b", re.I), "eligible weight loss medication bmi access"),
    (re.compile(r"\bhow\b.*\binjections\b.*\bwork\b", re.I), "injectable weight loss meds work"),
    (re.compile(r"\burgent\b.*\bprescription\b", re.I), "acute prescription order support"),
    (re.compile(r"\bdelivery\b.*\bdamaged\b|\bdamaged\b.*\bdelivery\b", re.I), "damaged parcel support tracking"),
    (re.compile(r"\beligible\b.*\bsign\b.*\bup\b", re.I), "sign up right for me england eligibility"),
]


@dataclass(frozen=True)
class RetrievedDoc:
    id: str
    score: float
    source_type: str | None
    question: str
    answer: str
    granularity: str | None = None
    matched_text: str | None = None


@dataclass(frozen=True)
class _IndexUnit:
    unit_id: str
    evidence_id: str
    source_type: str | None
    question: str
    answer: str
    category: str | None
    granularity: str
    text: str


def tokenize(text: str) -> list[str]:
    if not text:
        return []
    return _TOKEN_RE.findall(text.lower())


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    text = value.lower().strip()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def expand_query_text(query: str) -> str:
    expanded = query or ""
    for pattern, addition in QUERY_EXPANSION_RULES:
        if pattern.search(query or ""):
            expanded = f"{expanded} {addition}".strip()
    return expanded


def _char_ngrams(text: str, n: int = 3) -> list[str]:
    compact = normalize_text(text).replace(" ", "")
    if len(compact) < n:
        return [compact] if compact else []
    return [compact[i : i + n] for i in range(len(compact) - n + 1)]


def _feature_counts(text: str) -> Counter[str]:
    features = Counter()
    for token in tokenize(text):
        features[f"tok:{token}"] += 1
    for gram in _char_ngrams(text, n=3):
        features[f"tri:{gram}"] += 1
    return features


class SimpleRetriever:
    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75) -> None:
        self.docs = docs
        self.k1 = k1
        self.b = b
        self.docs_by_id = {str(doc.get("id") or ""): doc for doc in docs}
        self.units = self._build_units(docs)

        self.doc_term_freqs: list[Counter[str]] = []
        self.doc_lengths: list[int] = []
        self.doc_freq: dict[str, int] = defaultdict(int)

        self.feature_freqs: list[Counter[str]] = []
        self.feature_doc_freq: dict[str, int] = defaultdict(int)
        self.feature_norms: list[float] = []

        for unit in self.units:
            toks = Counter(tokenize(unit.text))
            self.doc_term_freqs.append(toks)
            self.doc_lengths.append(sum(toks.values()))
            for term in toks:
                self.doc_freq[term] += 1

            feats = _feature_counts(unit.text)
            self.feature_freqs.append(feats)
            for feature in feats:
                self.feature_doc_freq[feature] += 1

        self.doc_count = len(self.units)
        self.avgdl = (sum(self.doc_lengths) / self.doc_count) if self.doc_count else 0.0

        for feats in self.feature_freqs:
            norm_sq = 0.0
            for feature, freq in feats.items():
                weight = (1.0 + math.log(freq)) * self.feature_idf(feature)
                norm_sq += weight * weight
            self.feature_norms.append(math.sqrt(norm_sq) if norm_sq > 0 else 1.0)

    def _split_answer_chunks(self, answer: str, max_sentences: int = 2) -> list[str]:
        cleaned = re.sub(r"\s+", " ", (answer or "").strip())
        if not cleaned:
            return []
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(cleaned) if s.strip()]
        if len(sentences) <= max_sentences:
            return [cleaned]
        chunks: list[str] = []
        for i in range(0, len(sentences), max_sentences):
            chunks.append(" ".join(sentences[i : i + max_sentences]))
        return chunks

    def _build_units(self, docs: list[dict]) -> list[_IndexUnit]:
        units: list[_IndexUnit] = []
        for doc in docs:
            evidence_id = str(doc.get("id") or "")
            question = str(doc.get("question") or "")
            answer = str(doc.get("answer") or "")
            source_type = doc.get("source_type")
            category = doc.get("category")
            base_granularity = "faq" if source_type in {"faq", "weight_loss_faq"} else "document"
            base_text = " ".join(part for part in [question, answer, str(category or "")] if part)
            units.append(
                _IndexUnit(
                    unit_id=f"{evidence_id}::doc",
                    evidence_id=evidence_id,
                    source_type=source_type,
                    question=question,
                    answer=answer,
                    category=category,
                    granularity=base_granularity,
                    text=base_text,
                )
            )

            for idx, chunk in enumerate(self._split_answer_chunks(answer), start=1):
                if normalize_text(chunk) == normalize_text(answer):
                    continue
                chunk_text = " ".join(part for part in [question, chunk, str(category or "")] if part)
                units.append(
                    _IndexUnit(
                        unit_id=f"{evidence_id}::p{idx}",
                        evidence_id=evidence_id,
                        source_type=source_type,
                        question=question,
                        answer=chunk,
                        category=category,
                        granularity="paragraph",
                        text=chunk_text,
                    )
                )
        return units

    def idf(self, term: str) -> float:
        df = self.doc_freq.get(term, 0)
        if df == 0:
            return 0.0
        return math.log(1 + ((self.doc_count - df + 0.5) / (df + 0.5)))

    def feature_idf(self, feature: str) -> float:
        df = self.feature_doc_freq.get(feature, 0)
        return math.log((self.doc_count + 1) / (df + 1)) + 1.0

    def _bm25_score(self, query_tokens: list[str], doc_index: int) -> float:
        tf = self.doc_term_freqs[doc_index]
        dl = self.doc_lengths[doc_index] if self.doc_lengths else 0
        if dl == 0:
            return 0.0

        score = 0.0
        for term in query_tokens:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            idf = self.idf(term)
            denom = freq + self.k1 * (1 - self.b + self.b * (dl / max(self.avgdl, 1e-9)))
            score += idf * ((freq * (self.k1 + 1)) / max(denom, 1e-9))
        return score

    def _vector_score(self, query_features: Counter[str], query_norm: float, doc_index: int) -> float:
        if not query_features:
            return 0.0
        feats = self.feature_freqs[doc_index]
        dot = 0.0
        for feature, qfreq in query_features.items():
            dfreq = feats.get(feature, 0)
            if not dfreq:
                continue
            idf = self.feature_idf(feature)
            q_weight = (1.0 + math.log(qfreq)) * idf
            d_weight = (1.0 + math.log(dfreq)) * idf
            dot += q_weight * d_weight
        denom = query_norm * self.feature_norms[doc_index]
        return dot / denom if denom > 0 else 0.0

    def retrieve(self, query: str, top_k: int = 10) -> list[RetrievedDoc]:
        expanded_query = expand_query_text(query)
        q_tokens = tokenize(expanded_query)
        q_features = _feature_counts(expanded_query)
        if not q_tokens and not q_features:
            return []

        q_norm_sq = 0.0
        for feature, freq in q_features.items():
            weight = (1.0 + math.log(freq)) * self.feature_idf(feature)
            q_norm_sq += weight * weight
        q_norm = math.sqrt(q_norm_sq) if q_norm_sq > 0 else 1.0

        ranked_units: list[tuple[int, float]] = []
        query_norm = normalize_text(query)
        for i, unit in enumerate(self.units):
            bm25_score = self._bm25_score(q_tokens, i)
            vector_score = self._vector_score(q_features, q_norm, i)
            phrase_bonus = 0.0
            question_norm = normalize_text(unit.question)
            answer_norm = normalize_text(unit.answer)
            if query_norm and query_norm in question_norm:
                phrase_bonus += 0.8
            elif query_norm and query_norm in answer_norm:
                phrase_bonus += 0.4

            granularity_bonus = 0.1 if unit.granularity in {"faq", "document"} else 0.0
            score = bm25_score + (2.5 * vector_score) + phrase_bonus + granularity_bonus
            if score > 0:
                ranked_units.append((i, score))

        ranked_units.sort(key=lambda x: x[1], reverse=True)

        best_by_evidence: dict[str, dict[str, object]] = {}
        for idx, score in ranked_units:
            unit = self.units[idx]
            record = best_by_evidence.setdefault(
                unit.evidence_id,
                {
                    "best_index": idx,
                    "best_score": score,
                    "granularities": {unit.granularity},
                },
            )
            record["granularities"].add(unit.granularity)
            if float(record["best_score"]) < score:
                record["best_index"] = idx
                record["best_score"] = score

        scored_docs: list[tuple[float, _IndexUnit]] = []
        for record in best_by_evidence.values():
            best_index = int(record["best_index"])
            best_unit = self.units[best_index]
            support_bonus = 0.05 * max(len(record["granularities"]) - 1, 0)
            scored_docs.append((float(record["best_score"]) + support_bonus, best_unit))

        scored_docs.sort(key=lambda item: item[0], reverse=True)

        output: list[RetrievedDoc] = []
        for score, unit in scored_docs[:top_k]:
            output.append(
                RetrievedDoc(
                    id=unit.evidence_id,
                    score=float(score),
                    source_type=unit.source_type,
                    question=unit.question,
                    answer=unit.answer,
                    granularity=unit.granularity,
                    matched_text=unit.answer,
                )
            )
        return output


def first_relevant_rank(retrieved_ids: Iterable[str], gold_ids: set[str]) -> int | None:
    for rank, rid in enumerate(retrieved_ids, start=1):
        if rid in gold_ids:
            return rank
    return None
