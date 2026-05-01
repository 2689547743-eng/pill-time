#!/usr/bin/env python3
"""Audit freshness of canonical KB JSONL and generate stale-item outputs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.freshness_audit import classify_record, summarize_tiers


def parse_args() -> argparse.Namespace:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    parser = argparse.ArgumentParser(description="Run KB freshness audit")
    parser.add_argument("--kb", default="data/processed/kb_v20260305.jsonl", help="KB JSONL path")
    parser.add_argument(
        "--report",
        default=f"ops/kb_freshness_report_{today}.md",
        help="Output report path",
    )
    parser.add_argument(
        "--stale-output",
        default=f"ops/kb_stale_items_{today}.jsonl",
        help="Output stale/review JSONL path",
    )
    parser.add_argument(
        "--run-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="Run date YYYY-MM-DD",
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


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_report(path: Path, report: dict) -> None:
    lines = [
        "# KB Freshness Audit Report",
        "",
        f"- Run date: `{report['run_date']}`",
        f"- KB path: `{report['kb_path']}`",
        f"- Total rows: **{report['total_rows']}**",
        "",
        "## Tier Distribution",
        "",
    ]

    for tier in ["fresh", "review_soon", "stale", "unknown"]:
        lines.append(f"- `{tier}`: {report['tier_counts'].get(tier, 0)}")

    lines.extend(["", "## Top Stale Categories", ""])
    if report["top_stale_categories"]:
        for category, count in report["top_stale_categories"]:
            lines.append(f"- `{category}`: {count}")
    else:
        lines.append("- None")

    lines.extend(["", "## Top Priority Queue", ""])
    if report["priority_preview"]:
        for row in report["priority_preview"]:
            lines.append(
                f"- `{row['id']}` | tier=`{row['freshness_tier']}` | age_days=`{row['age_days']}` | owner=`{row['owner_suggestion']}`"
            )
    else:
        lines.append("- No stale or review items.")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb)
    report_path = Path(args.report)
    stale_path = Path(args.stale_output)
    run_dt = datetime.fromisoformat(args.run_date).replace(tzinfo=timezone.utc)

    kb_rows = load_jsonl(kb_path)
    audited = [classify_record(r, run_dt) for r in kb_rows]

    non_fresh = [
        {
            "id": r.id,
            "source_type": r.source_type,
            "source_id": r.source_id,
            "category": r.category,
            "age_days": r.age_days,
            "freshness_tier": r.freshness_tier,
            "source_url": r.source_url,
            "recommended_action": r.recommended_action,
            "owner_suggestion": r.owner_suggestion,
        }
        for r in audited
        if r.freshness_tier in {"review_soon", "stale", "unknown"}
    ]

    # Priority: unknown first, then stale by age desc, then review_soon by age desc.
    tier_rank = {"unknown": 3, "stale": 2, "review_soon": 1}
    non_fresh.sort(
        key=lambda r: (
            tier_rank.get(r["freshness_tier"], 0),
            (r["age_days"] if isinstance(r["age_days"], int) else -1),
        ),
        reverse=True,
    )

    write_jsonl(stale_path, non_fresh)

    stale_categories = Counter((r.category or "UNKNOWN") for r in audited if r.freshness_tier in {"stale", "unknown"})
    report = {
        "run_date": args.run_date,
        "kb_path": kb_path.as_posix(),
        "total_rows": len(audited),
        "tier_counts": summarize_tiers(audited),
        "top_stale_categories": stale_categories.most_common(10),
        "priority_preview": non_fresh[:15],
    }
    write_report(report_path, report)

    print(f"Wrote report: {report_path}")
    print(f"Wrote stale list: {stale_path}")
    print(f"Rows audited: {len(audited)} | Non-fresh rows: {len(non_fresh)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())