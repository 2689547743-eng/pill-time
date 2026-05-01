#!/usr/bin/env python3
"""Run the full PillTime pipeline in one command."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    today_tag = datetime.now(timezone.utc).strftime("%Y%m%d")
    run_date = datetime.now(timezone.utc).date().isoformat()

    parser = argparse.ArgumentParser(description="Run all PillTime pipeline stages")
    parser.add_argument("--date-tag", default=today_tag, help="Output date tag YYYYMMDD")
    parser.add_argument("--run-date", default=run_date, help="Logical run date YYYY-MM-DD")
    parser.add_argument("--kb-input-dir", default="konledge_base", help="KB source directory")
    parser.add_argument(
        "--blacklist-input",
        default="",
        help="Blacklist XLSX path; if omitted, pick latest blacklist-consolidated-*.xlsx in repo root",
    )
    parser.add_argument("--ks", default="5,8,10", help="K values for retrieval eval")
    parser.add_argument("--skip-safety-smoke", action="store_true", help="Skip safety smoke output")
    parser.add_argument(
        "--safety-question",
        default="Can I increase my dose from 10mg to 20mg?",
        help="Sample question for safety smoke output",
    )
    parser.add_argument(
        "--safety-answer",
        default="Please follow your existing prescription and consult support when unsure.",
        help="Sample draft answer for safety smoke output",
    )
    parser.add_argument("--safety-confidence", type=float, default=0.9, help="Safety smoke confidence")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without executing")
    return parser.parse_args()


def find_blacklist_input(explicit: str) -> str:
    if explicit:
        p = ROOT / explicit
        if not p.exists():
            raise FileNotFoundError(f"Blacklist input not found: {explicit}")
        return explicit

    candidates = sorted(ROOT.glob("blacklist-consolidated-*.xlsx"))
    if not candidates:
        raise FileNotFoundError("No blacklist-consolidated-*.xlsx found in repository root")
    return candidates[-1].relative_to(ROOT).as_posix()


def run_step(step: str, cmd: list[str], dry_run: bool) -> None:
    command_display = " ".join(cmd)
    print(f"\n[{step}] {command_display}")
    if dry_run:
        return

    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    if proc.stdout:
        print(proc.stdout.strip())
    if proc.returncode != 0:
        if proc.stderr:
            print(proc.stderr.strip(), file=sys.stderr)
        raise RuntimeError(f"Step failed: {step} (exit={proc.returncode})")


def main() -> int:
    args = parse_args()
    py = sys.executable

    blacklist_input = find_blacklist_input(args.blacklist_input)

    date_tag = args.date_tag
    run_date = args.run_date

    kb_output = f"data/processed/kb_v{date_tag}.jsonl"
    kb_report = f"data/processed/kb_quality_report_v{date_tag}.md"

    bl_output = f"data/processed/blacklist_rules_v{date_tag}.jsonl"
    bl_report = f"data/processed/blacklist_rules_report_v{date_tag}.md"

    retrieval_report = f"eval/retrieval_eval_v{date_tag}.md"
    retrieval_failures = f"eval/retrieval_failures_v{date_tag}.jsonl"

    safety_output = f"data/processed/safe_answer_sample_{date_tag}.json"

    freshness_report = f"ops/kb_freshness_report_{date_tag}.md"
    freshness_stale = f"ops/kb_stale_items_{date_tag}.jsonl"

    steps: list[tuple[str, list[str]]] = [
        (
            "Build KB",
            [
                py,
                "scripts/build_kb.py",
                "--input-dir",
                args.kb_input_dir,
                "--output",
                kb_output,
                "--report",
                kb_report,
                "--run-date",
                run_date,
            ],
        ),
        (
            "Build Blacklist Rules",
            [
                py,
                "scripts/build_blacklist_rules.py",
                "--input",
                blacklist_input,
                "--output",
                bl_output,
                "--report",
                bl_report,
            ],
        ),
        (
            "Run Retrieval Eval",
            [
                py,
                "scripts/run_retrieval_eval.py",
                "--kb",
                kb_output,
                "--report",
                retrieval_report,
                "--failures",
                retrieval_failures,
                "--ks",
                args.ks,
            ],
        ),
        (
            "Run Freshness Audit",
            [
                py,
                "scripts/audit_kb_freshness.py",
                "--kb",
                kb_output,
                "--report",
                freshness_report,
                "--stale-output",
                freshness_stale,
                "--run-date",
                run_date,
            ],
        ),
    ]

    if not args.skip_safety_smoke:
        steps.insert(
            3,
            (
                "Run Safety Smoke",
                [
                    py,
                    "scripts/generate_safe_answer.py",
                    "--question",
                    args.safety_question,
                    "--answer",
                    args.safety_answer,
                    "--confidence",
                    str(args.safety_confidence),
                    "--output",
                    safety_output,
                ],
            ),
        )

    for step, cmd in steps:
        run_step(step, cmd, args.dry_run)

    if args.dry_run:
        print("\nDry-run completed. No files were modified by this orchestrator.")
        return 0

    summary = {
        "date_tag": date_tag,
        "run_date": run_date,
        "kb_output": kb_output,
        "kb_report": kb_report,
        "blacklist_input": blacklist_input,
        "blacklist_output": bl_output,
        "blacklist_report": bl_report,
        "retrieval_report": retrieval_report,
        "retrieval_failures": retrieval_failures,
        "freshness_report": freshness_report,
        "freshness_stale": freshness_stale,
        "safety_output": None if args.skip_safety_smoke else safety_output,
    }

    summary_path = ROOT / "ops" / f"pipeline_run_summary_{date_tag}.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nPipeline completed successfully.")
    print(f"Summary: {summary_path.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())