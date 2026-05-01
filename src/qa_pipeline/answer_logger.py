"""Append-only answer logging helpers for PillTime QA."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


def default_answer_log_path(root: Path | None = None) -> Path:
    base = root or ROOT
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return Path(base) / "ops" / "answer_logs" / f"answer_log_v{stamp}.jsonl"


def append_answer_log(path: str | Path, record: dict[str, Any]) -> None:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload.setdefault(
        "logged_at",
        datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    )
    with out_path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")
