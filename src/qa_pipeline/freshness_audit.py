"""Freshness auditing utilities for PillTime KB snapshots."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
import re
from typing import Any


@dataclass(frozen=True)
class FreshnessRow:
    id: str
    source_type: str | None
    source_id: str | None
    category: str | None
    source_url: str | None
    freshness_tier: str
    age_days: int | None
    recommended_action: str
    owner_suggestion: str


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    s = value.strip()
    if not s:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def tier_from_age(age_days: int | None) -> str:
    if age_days is None:
        return "unknown"
    if age_days <= 90:
        return "fresh"
    if age_days <= 180:
        return "review_soon"
    return "stale"


def owner_for_source(source_type: str | None) -> str:
    mapping = {
        "faq": "content_ops",
        "weight_loss_faq": "clinical_content",
        "help_center_article": "help_center_ops",
        "help_center_export_article": "help_center_ops",
    }
    return mapping.get(source_type or "", "content_ops")


def action_for_tier(tier: str) -> str:
    if tier == "unknown":
        return "Add verification date and review immediately."
    if tier == "stale":
        return "Re-verify source and refresh answer text."
    if tier == "review_soon":
        return "Queue for review in next cycle."
    return "No action required."


def classify_record(row: dict[str, Any], run_dt: datetime) -> FreshnessRow:
    ts_raw = (
        row.get("last_verified_or_modified")
        or row.get("last_verified")
        or row.get("modified_time")
    )
    ts = parse_timestamp(ts_raw)
    age_days = None if ts is None else max((run_dt - ts).days, 0)
    tier = tier_from_age(age_days)

    return FreshnessRow(
        id=str(row.get("id") or ""),
        source_type=row.get("source_type"),
        source_id=row.get("source_id"),
        category=row.get("category"),
        source_url=row.get("source_url"),
        freshness_tier=tier,
        age_days=age_days,
        recommended_action=action_for_tier(tier),
        owner_suggestion=owner_for_source(row.get("source_type")),
    )


def summarize_tiers(rows: list[FreshnessRow]) -> dict[str, int]:
    ctr = Counter(r.freshness_tier for r in rows)
    return {
        "fresh": ctr.get("fresh", 0),
        "review_soon": ctr.get("review_soon", 0),
        "stale": ctr.get("stale", 0),
        "unknown": ctr.get("unknown", 0),
    }