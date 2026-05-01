#!/usr/bin/env python3
"""Generate a policy-compliant structured answer for PillTime QA."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_generator import Citation, build_answer_payload
from src.qa_pipeline.safety_guard import evaluate_safety


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate safe structured answers")
    parser.add_argument("--question", required=True, help="User question")
    parser.add_argument("--answer", default="", help="Draft answer text")
    parser.add_argument("--confidence", type=float, default=0.7, help="Confidence score 0..1")
    parser.add_argument("--citations-file", default="", help="JSON file with citation list")
    parser.add_argument("--output", default="", help="Optional output JSON path")
    return parser.parse_args()


def load_citations(path: str) -> list[Citation]:
    if not path:
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[Citation] = []
    for row in data:
        out.append(
            Citation(
                source_id=str(row.get("source_id") or row.get("id") or "unknown"),
                source_url=str(row.get("source_url") or row.get("url") or ""),
                evidence_text=row.get("evidence_text") or row.get("text"),
            )
        )
    return out


def main() -> int:
    args = parse_args()
    citations = load_citations(args.citations_file)
    decision = evaluate_safety(args.question, evidence_count=len(citations), confidence=args.confidence)

    payload = build_answer_payload(
        question=args.question,
        draft_answer=args.answer,
        citations=citations,
        decision=decision,
        confidence=args.confidence,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote: {out_path}")
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())