#!/usr/bin/env python3
"""Build a canonical PillTime knowledge base JSONL and quality report."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


CONFIDENCE_MAP = {"high": 0.9, "medium": 0.6, "low": 0.3}


@dataclass
class BuildStats:
    total_input_rows: int
    total_output_rows: int
    duplicate_rate_before: float
    duplicate_rate_after: float
    source_counts: dict[str, int]
    missing_field_rates: dict[str, float]
    freshness_buckets: dict[str, int]


def parse_args() -> argparse.Namespace:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    parser = argparse.ArgumentParser(
        description="Normalize and merge PillTime knowledge sources into canonical JSONL."
    )
    parser.add_argument("--input-dir", default="konledge_base", help="Input directory")
    parser.add_argument(
        "--output",
        default=f"data/processed/kb_v{today}.jsonl",
        help="Output JSONL path",
    )
    parser.add_argument(
        "--report",
        default=f"data/processed/kb_quality_report_v{today}.md",
        help="Quality report path",
    )
    parser.add_argument(
        "--run-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="Run date in YYYY-MM-DD for freshness calculations",
    )
    return parser.parse_args()


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    text = html.unescape(value)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def iso_or_none(dt: datetime | None) -> str | None:
    if not dt:
        return None
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_question(value: str | None) -> str:
    return clean_text(value).lower()


def normalize_url(value: str | None) -> str:
    if not value:
        return ""
    return value.strip().lower()


def dedup_key(record: dict[str, Any]) -> str:
    return f"{normalize_question(record.get('question'))}||{normalize_url(record.get('source_url'))}"


def stable_id(source_type: str, source_id: str | None, question: str, source_url: str | None) -> str:
    if source_id:
        return f"{source_type}:{source_id}"
    fingerprint = hashlib.sha256(f"{question}||{source_url or ''}".encode("utf-8")).hexdigest()[:16]
    return f"{source_type}:h:{fingerprint}"


def confidence_to_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in CONFIDENCE_MAP:
            return CONFIDENCE_MAP[normalized]
        try:
            return float(normalized)
        except ValueError:
            return None
    return None


def canonical_record(
    *,
    source_type: str,
    source_id: str | None,
    question: str | None,
    answer: str | None,
    category: str | None,
    source_url: str | None,
    source_title: str | None,
    timestamp: str | None,
    confidence: Any = None,
    tags: list[str] | None = None,
    locale: str | None = None,
) -> dict[str, Any]:
    q = clean_text(question)
    a = clean_text(answer)
    parsed_ts = parse_timestamp(timestamp)
    sid = source_id.strip() if isinstance(source_id, str) else source_id

    return {
        "id": stable_id(source_type, sid, q, source_url),
        "question": q,
        "answer": a,
        "category": clean_text(category) or None,
        "source_type": source_type,
        "source_id": sid,
        "source_url": source_url.strip() if isinstance(source_url, str) and source_url.strip() else None,
        "source_title": clean_text(source_title) or None,
        "last_verified_or_modified": iso_or_none(parsed_ts),
        "confidence": confidence_to_number(confidence),
        "tags": [clean_text(t) for t in (tags or []) if clean_text(t)],
        "locale": clean_text(locale) or None,
    }


def from_faq(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        out.append(
            canonical_record(
                source_type="faq",
                source_id=str(row.get("id") or "").strip() or None,
                question=row.get("question"),
                answer=row.get("answer"),
                category=row.get("category"),
                source_url=row.get("source_url"),
                source_title=row.get("source_title"),
                timestamp=row.get("last_verified"),
                confidence=row.get("confidence"),
                tags=[],
                locale="en",
            )
        )
    return out


def from_weight_loss_faq(
    rows: list[dict[str, Any]], *, collected_at: str | None = None
) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        out.append(
            canonical_record(
                source_type="weight_loss_faq",
                source_id=str(row.get("id") or "").strip() or None,
                question=row.get("question"),
                answer=row.get("answer"),
                category=row.get("category"),
                source_url=row.get("source_url"),
                source_title="Weight Loss FAQs",
                timestamp=collected_at,
                confidence=None,
                tags=[],
                locale="en",
            )
        )
    return out


def from_article_rows(rows: list[dict[str, Any]], source_type: str) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        answer_text = row.get("answer_text") or row.get("answer_html")
        tags = row.get("tags") if isinstance(row.get("tags"), list) else []
        out.append(
            canonical_record(
                source_type=source_type,
                source_id=str(row.get("id") or "").strip() or None,
                question=row.get("question"),
                answer=answer_text,
                category=row.get("category_name") or row.get("root_category_name"),
                source_url=row.get("web_url"),
                source_title=row.get("permalink"),
                timestamp=row.get("modified_time"),
                confidence=None,
                tags=tags,
                locale=row.get("locale"),
            )
        )
    return out


def record_sort_key(record: dict[str, Any]) -> tuple[datetime, int]:
    ts = parse_timestamp(record.get("last_verified_or_modified"))
    if ts is None:
        ts = datetime.min.replace(tzinfo=timezone.utc)
    return ts, len(record.get("answer") or "")


def deduplicate(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped[dedup_key(rec)].append(rec)

    final_records: list[dict[str, Any]] = []
    for key in sorted(grouped.keys()):
        candidates = grouped[key]
        candidates.sort(key=record_sort_key, reverse=True)
        final_records.append(candidates[0])
    return final_records


def compute_missing_field_rates(records: list[dict[str, Any]], required_fields: list[str]) -> dict[str, float]:
    if not records:
        return {f: 0.0 for f in required_fields}
    counts = {f: 0 for f in required_fields}
    for rec in records:
        for field in required_fields:
            value = rec.get(field)
            if value is None or (isinstance(value, str) and not value.strip()):
                counts[field] += 1
    total = len(records)
    return {field: counts[field] / total for field in required_fields}


def compute_freshness_buckets(records: list[dict[str, Any]], run_date: datetime) -> dict[str, int]:
    buckets = Counter({"fresh_0_90d": 0, "review_91_180d": 0, "stale_181d_plus": 0, "unknown": 0})
    for rec in records:
        ts = parse_timestamp(rec.get("last_verified_or_modified"))
        if not ts:
            buckets["unknown"] += 1
            continue
        age_days = (run_date - ts).days
        if age_days <= 90:
            buckets["fresh_0_90d"] += 1
        elif age_days <= 180:
            buckets["review_91_180d"] += 1
        else:
            buckets["stale_181d_plus"] += 1
    return dict(buckets)


def build_report(
    *,
    stats: BuildStats,
    output_path: Path,
    report_path: Path,
    run_date: str,
) -> None:
    lines = [
        "# KB Quality Report",
        "",
        f"- Run date: `{run_date}`",
        f"- Output JSONL: `{output_path.as_posix()}`",
        "",
        "## Row Counts",
        "",
        f"- Input rows: **{stats.total_input_rows}**",
        f"- Output rows: **{stats.total_output_rows}**",
        "",
        "## Source Distribution",
        "",
    ]
    for source, count in sorted(stats.source_counts.items()):
        lines.append(f"- `{source}`: {count}")

    lines.extend(
        [
            "",
            "## Duplicate Rates",
            "",
            f"- Before dedup: **{stats.duplicate_rate_before:.2%}**",
            f"- After dedup: **{stats.duplicate_rate_after:.2%}**",
            "",
            "## Missing Field Rates",
            "",
        ]
    )
    for field, rate in sorted(stats.missing_field_rates.items()):
        lines.append(f"- `{field}`: {rate:.2%}")

    lines.extend(["", "## Freshness Distribution", ""])
    for bucket, count in sorted(stats.freshness_buckets.items()):
        lines.append(f"- `{bucket}`: {count}")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input_dir)
    output_path = Path(args.output)
    report_path = Path(args.report)

    faq_path = input_dir / "pilltime_FAQs.json"
    wfaq_path = input_dir / "pilltime_weight Loss FAQs.json"
    cache_path = input_dir / "pilltime_help_center_article_cache.json"
    export_path = input_dir / "pilltime_help_center_export.json"

    faq_rows = load_json(faq_path)
    wfaq_rows = load_json(wfaq_path)
    cache_rows = load_json(cache_path)
    export_obj = load_json(export_path)
    export_rows = export_obj.get("articles", []) if isinstance(export_obj, dict) else []
    wfaq_collected_at = iso_or_none(
        datetime.fromtimestamp(wfaq_path.stat().st_mtime, tz=timezone.utc)
    )

    if not all(isinstance(x, list) for x in [faq_rows, wfaq_rows, cache_rows, export_rows]):
        raise ValueError("One or more input files are not in expected list/object structure.")

    records = []
    records.extend(from_faq(faq_rows))
    records.extend(from_weight_loss_faq(wfaq_rows, collected_at=wfaq_collected_at))
    records.extend(from_article_rows(cache_rows, "help_center_article"))
    records.extend(from_article_rows(export_rows, "help_center_export_article"))

    filtered = [r for r in records if r["question"] and r["answer"]]
    deduped = deduplicate(filtered)
    deduped.sort(key=lambda x: x["id"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in deduped:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    before_dup_rate = 1.0 - (len(deduped) / len(filtered)) if filtered else 0.0
    after_dup_counts = Counter(dedup_key(r) for r in deduped)
    after_dup_rate = (
        sum(1 for _, c in after_dup_counts.items() if c > 1) / len(deduped) if deduped else 0.0
    )
    source_counts = dict(Counter(r["source_type"] for r in deduped))
    missing_rates = compute_missing_field_rates(
        deduped,
        required_fields=["id", "question", "answer", "source_type", "source_url", "last_verified_or_modified"],
    )
    run_dt = datetime.fromisoformat(args.run_date).replace(tzinfo=timezone.utc)
    freshness = compute_freshness_buckets(deduped, run_dt)

    stats = BuildStats(
        total_input_rows=len(records),
        total_output_rows=len(deduped),
        duplicate_rate_before=before_dup_rate,
        duplicate_rate_after=after_dup_rate,
        source_counts=source_counts,
        missing_field_rates=missing_rates,
        freshness_buckets=freshness,
    )
    build_report(stats=stats, output_path=output_path, report_path=report_path, run_date=args.run_date)

    print(f"Wrote JSONL: {output_path}")
    print(f"Wrote report: {report_path}")
    print(f"Input rows: {stats.total_input_rows} | Output rows: {stats.total_output_rows}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
