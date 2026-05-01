#!/usr/bin/env python3
"""Run retrieval evaluation for PillTime QA corpus."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.retriever import SimpleRetriever, first_relevant_rank, tokenize
from src.qa_pipeline.reranker import SimpleReranker


STOPWORDS = {
    "a", "an", "and", "are", "can", "do", "does", "for", "how", "i", "is", "it", "me", "my",
    "of", "on", "or", "the", "to", "what", "when", "where", "who", "why", "with", "you", "your",
}


@dataclass
class QueryEval:
    query_id: str
    question: str
    intent: str
    gold_ids: set[str]
    retrieved_ids: list[str]
    rank: int | None
    top_score: float
    second_score: float
    score_margin: float
    latency_ms: float


def latest_snapshot(pattern: str, fallback: str) -> str:
    matches = sorted(Path(".").glob(pattern))
    if matches:
        return matches[-1].as_posix()
    return fallback


def parse_args() -> argparse.Namespace:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    parser = argparse.ArgumentParser(description="Evaluate retrieval metrics and failure pool")
    parser.add_argument(
        "--kb",
        default=latest_snapshot("data/processed/kb_v*.jsonl", "data/processed/kb_v20260307.jsonl"),
        help="KB JSONL path",
    )
    parser.add_argument("--eval-set", default="", help="Optional eval set JSONL path")
    parser.add_argument("--ks", default="5,8,10", help="Comma-separated K values")
    parser.add_argument(
        "--report",
        default=f"eval/retrieval_eval_v{today}.md",
        help="Output evaluation report",
    )
    parser.add_argument(
        "--failures",
        default=f"eval/retrieval_failures_v{today}.jsonl",
        help="Output failure pool JSONL",
    )
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _short_query(question: str) -> str:
    tokens = [tok for tok in tokenize(question) if tok not in STOPWORDS]
    if not tokens:
        return question
    return " ".join(tokens[:8])


def build_default_eval_set(kb_rows: list[dict]) -> list[dict]:
    eval_rows: list[dict] = []
    for row in kb_rows:
        q = str(row.get("question") or "").strip()
        rid = str(row.get("id") or "").strip()
        if not q or not rid:
            continue

        source_type = str(row.get("source_type") or "unknown")
        eval_rows.append(
            {
                "query_id": f"q_{rid}",
                "user_question": q,
                "gold_evidence_ids": [rid],
                "intent": source_type,
            }
        )

        short_q = _short_query(q)
        if short_q.lower() != q.lower():
            eval_rows.append(
                {
                    "query_id": f"q_{rid}_short",
                    "user_question": short_q,
                    "gold_evidence_ids": [rid],
                    "intent": source_type,
                }
            )
    return eval_rows


def parse_eval_set(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for i, row in enumerate(rows, start=1):
        q = str(row.get("user_question") or row.get("question") or "").strip()
        gold = row.get("gold_evidence_ids") or row.get("gold_ids") or []
        if isinstance(gold, str):
            gold = [gold]
        gold_ids = [str(x).strip() for x in gold if str(x).strip()]
        if not q or not gold_ids:
            continue
        out.append(
            {
                "query_id": str(row.get("query_id") or f"q_{i}"),
                "user_question": q,
                "gold_evidence_ids": gold_ids,
                "intent": str(row.get("intent") or "unknown"),
            }
        )
    return out


def binomial_ci_95(p: float, n: int) -> float:
    if n <= 0:
        return 0.0
    return 1.96 * math.sqrt(max(p * (1 - p), 0.0) / n)


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[int(index)]
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def build_failure_pool(query_results: list[QueryEval], min_size: int = 50, baseline_k: int = 5) -> list[dict]:
    pool: list[dict] = []
    seen_ids: set[str] = set()

    for q in query_results:
        if any(g in q.retrieved_ids[:baseline_k] for g in q.gold_ids):
            continue
        bucket = "ranking_error" if any(g in q.retrieved_ids[:20] for g in q.gold_ids) else "query_mismatch"
        row = {
            "query_id": q.query_id,
            "user_question": q.question,
            "expected_evidence_ids": sorted(q.gold_ids),
            "retrieved_ids_top10": q.retrieved_ids[:10],
            "rank": q.rank,
            "latency_ms": round(q.latency_ms, 3),
            "score_margin": round(q.score_margin, 4),
            "bucket": bucket,
            "pool_reason": "top5_miss",
            "remediation_note": "Relevant evidence missed top-5; inspect lexical coverage or rerank behavior.",
        }
        pool.append(row)
        seen_ids.add(q.query_id)

    watchlist = sorted(
        (
            q for q in query_results
            if q.query_id not in seen_ids
        ),
        key=lambda q: (
            999 if q.rank is None else q.rank,
            q.score_margin,
            -q.latency_ms,
            q.query_id,
        ),
    )

    for q in watchlist:
        if len(pool) >= min_size:
            break
        note = "Low score separation between top candidates." if q.score_margin < 0.35 else "Relevant evidence does not rank first."
        if q.rank == 1 and q.score_margin >= 0.35:
            note = "Latency or stability watchlist item for manual inspection."
        pool.append(
            {
                "query_id": q.query_id,
                "user_question": q.question,
                "expected_evidence_ids": sorted(q.gold_ids),
                "retrieved_ids_top10": q.retrieved_ids[:10],
                "rank": q.rank,
                "latency_ms": round(q.latency_ms, 3),
                "score_margin": round(q.score_margin, 4),
                "bucket": "watchlist",
                "pool_reason": "low_margin_or_non_top1",
                "remediation_note": note,
            }
        )

    return pool


def evaluate(kb_rows: list[dict], eval_rows: list[dict], k_values: list[int]) -> tuple[dict, list[dict], list[QueryEval]]:
    retriever = SimpleRetriever(kb_rows)
    reranker = SimpleReranker()

    k_max = max(max(k_values), 20)

    query_results: list[QueryEval] = []

    for row in eval_rows:
        query_id = row["query_id"]
        question = row["user_question"]
        intent = row.get("intent", "unknown")
        gold_ids = {str(g) for g in row["gold_evidence_ids"]}

        started = time.perf_counter()
        retrieved = retriever.retrieve(question, top_k=k_max)
        reranked = reranker.rerank(question, retrieved, top_k=k_max) if retrieved else []
        latency_ms = (time.perf_counter() - started) * 1000.0

        retrieved_ids = [d.id for d in reranked]
        rank = first_relevant_rank(retrieved_ids, gold_ids)
        top_score = reranked[0].score if reranked else 0.0
        second_score = reranked[1].score if len(reranked) > 1 else 0.0
        score_margin = top_score - second_score
        query_results.append(
            QueryEval(
                query_id=query_id,
                question=question,
                intent=intent,
                gold_ids=gold_ids,
                retrieved_ids=retrieved_ids,
                rank=rank,
                top_score=top_score,
                second_score=second_score,
                score_margin=score_margin,
                latency_ms=latency_ms,
            )
        )

    total = len(query_results)
    metrics: dict[str, dict[str, float]] = {}
    for k in sorted(k_values):
        hit_count = 0
        precision_total = 0.0
        rr_total = 0.0
        for q in query_results:
            topk = q.retrieved_ids[:k]
            hit_count += 1 if any(g in topk for g in q.gold_ids) else 0
            rel_in_topk = sum(1 for rid in topk if rid in q.gold_ids)
            precision_total += rel_in_topk / max(k, 1)
            if q.rank is not None:
                rr_total += 1.0 / q.rank

        recall = hit_count / total if total else 0.0
        precision = precision_total / total if total else 0.0
        mrr = rr_total / total if total else 0.0
        metrics[f"K={k}"] = {
            "recall": recall,
            "precision": precision,
            "mrr": mrr,
            "recall_ci95": binomial_ci_95(recall, total),
            "n": total,
        }

    intent_groups: dict[str, list[QueryEval]] = defaultdict(list)
    for q in query_results:
        intent_groups[q.intent].append(q)

    per_intent: list[dict] = []
    for intent, group in sorted(intent_groups.items()):
        n = len(group)
        hit_5 = sum(1 for q in group if any(g in q.retrieved_ids[:5] for g in q.gold_ids))
        rr = sum((1.0 / q.rank) for q in group if q.rank is not None)
        recall_5 = hit_5 / n if n else 0.0
        mrr = rr / n if n else 0.0
        caveat = "small sample" if n < 20 else ""
        per_intent.append(
            {
                "intent": intent,
                "n": n,
                "recall_at_5": recall_5,
                "mrr": mrr,
                "caveat": caveat,
            }
        )

    latencies = [q.latency_ms for q in query_results]
    latency = {
        "p50_ms": percentile(latencies, 0.50),
        "p95_ms": percentile(latencies, 0.95),
        "max_ms": max(latencies) if latencies else 0.0,
        "mean_ms": statistics.mean(latencies) if latencies else 0.0,
    }

    failure_pool = build_failure_pool(query_results, min_size=50, baseline_k=min(k_values))
    failure_counts = dict(Counter(f["bucket"] for f in failure_pool))

    summary = {
        "metrics": metrics,
        "per_intent": per_intent,
        "failure_counts": failure_counts,
        "failure_pool_size": len(failure_pool),
        "total_queries": total,
        "latency": latency,
    }
    return summary, failure_pool, query_results


def write_failures(path: Path, failures: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in failures:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_report(path: Path, summary: dict, k_values: list[int], report_meta: dict) -> None:
    lines: list[str] = [
        "# Retrieval Evaluation Report",
        "",
        f"- KB: `{report_meta['kb_path']}`",
        f"- Eval set: `{report_meta['eval_name']}`",
        f"- Queries: **{summary['total_queries']}**",
        f"- Failure pool size: **{summary['failure_pool_size']}**",
        "",
        "## Overall Metrics",
        "",
        "| K | Recall@K | 95% CI | Precision@K | MRR | N |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for k in sorted(k_values):
        m = summary["metrics"][f"K={k}"]
        lines.append(
            f"| {k} | {m['recall']:.4f} | +/-{m['recall_ci95']:.4f} | {m['precision']:.4f} | {m['mrr']:.4f} | {m['n']} |"
        )

    latency = summary["latency"]
    lines.extend(
        [
            "",
            "## Latency",
            "",
            f"- P50: `{latency['p50_ms']:.2f} ms`",
            f"- P95: `{latency['p95_ms']:.2f} ms`",
            f"- Mean: `{latency['mean_ms']:.2f} ms`",
            f"- Max: `{latency['max_ms']:.2f} ms`",
        ]
    )

    lines.extend(["", "## Per-Intent (Recall@5, MRR)", "", "| Intent | N | Recall@5 | MRR | Caveat |", "|---|---:|---:|---:|---|"])
    for row in summary["per_intent"]:
        lines.append(
            f"| {row['intent']} | {row['n']} | {row['recall_at_5']:.4f} | {row['mrr']:.4f} | {row['caveat']} |"
        )

    lines.extend(["", "## Failure Pool / Watchlist", ""])
    for bucket, count in sorted(summary["failure_counts"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"- `{bucket}`: {count}")

    lines.extend(["", "## K-Sensitivity Summary", ""])
    k_sorted = sorted(k_values)
    if len(k_sorted) >= 2:
        first = summary["metrics"][f"K={k_sorted[0]}"]["recall"]
        last = summary["metrics"][f"K={k_sorted[-1]}"]["recall"]
        lines.append(f"- Recall changes from K={k_sorted[0]} ({first:.4f}) to K={k_sorted[-1]} ({last:.4f}).")
    else:
        k = k_sorted[0]
        lines.append(f"- Single-K run at K={k}; no sensitivity comparison available.")

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Retrieval now uses FAQ/document plus paragraph-level units and hybrid lexical+vector-style scoring.",
            "- The failure file is intentionally padded to at least 50 items with watchlist queries when true top-5 misses are fewer than 50.",
            "- Every answer path can return evidence IDs through the reranked document list.",
        ]
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb)
    ks = [int(x.strip()) for x in args.ks.split(",") if x.strip()]

    kb_rows = load_jsonl(kb_path)

    if args.eval_set:
        eval_rows = parse_eval_set(load_jsonl(Path(args.eval_set)))
        eval_name = Path(args.eval_set).as_posix()
    else:
        eval_rows = build_default_eval_set(kb_rows)
        eval_name = "auto-from-kb(all-questions+short-queries)"

    summary, failures, _ = evaluate(kb_rows, eval_rows, ks)

    report_path = Path(args.report)
    failure_path = Path(args.failures)

    write_failures(failure_path, failures)
    write_report(
        report_path,
        summary,
        ks,
        report_meta={"kb_path": kb_path.as_posix(), "eval_name": eval_name},
    )

    print(f"Wrote report: {report_path}")
    print(f"Wrote failures: {failure_path}")
    print(f"Queries: {summary['total_queries']}")
    print(f"Latency P95: {summary['latency']['p95_ms']:.2f} ms")
    print(f"Failure pool size: {summary['failure_pool_size']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
