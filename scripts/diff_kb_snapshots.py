#!/usr/bin/env python3
"""Diff two KB snapshot JSONL files and emit summary artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

COMPARE_FIELDS = [
    'question',
    'answer',
    'category',
    'source_type',
    'source_id',
    'source_url',
    'source_title',
    'last_verified_or_modified',
    'confidence',
    'tags',
    'locale',
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Diff KB snapshot JSONL files')
    parser.add_argument('--old', required=True, help='Old KB JSONL path')
    parser.add_argument('--new', required=True, help='New KB JSONL path')
    parser.add_argument('--report', required=True, help='Output markdown report path')
    parser.add_argument('--summary', required=True, help='Output JSON summary path')
    return parser.parse_args()


def load_jsonl(path: Path) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    with path.open('r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                row = json.loads(line)
                rows[str(row['id'])] = row
    return rows


def record_hash(row: dict[str, Any]) -> str:
    payload = {field: row.get(field) for field in COMPARE_FIELDS}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def changed_fields(old_row: dict[str, Any], new_row: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for field in COMPARE_FIELDS:
        if old_row.get(field) != new_row.get(field):
            out.append(field)
    return out


def build_summary(old_rows: dict[str, dict[str, Any]], new_rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    old_ids = set(old_rows)
    new_ids = set(new_rows)

    added_ids = sorted(new_ids - old_ids)
    removed_ids = sorted(old_ids - new_ids)
    shared_ids = sorted(old_ids & new_ids)

    changed: list[dict[str, Any]] = []
    field_counter: Counter[str] = Counter()
    for rid in shared_ids:
        old_row = old_rows[rid]
        new_row = new_rows[rid]
        if record_hash(old_row) == record_hash(new_row):
            continue
        fields = changed_fields(old_row, new_row)
        field_counter.update(fields)
        changed.append(
            {
                'id': rid,
                'changed_fields': fields,
                'old_question': old_row.get('question'),
                'new_question': new_row.get('question'),
                'source_url': new_row.get('source_url') or old_row.get('source_url'),
            }
        )

    return {
        'old_count': len(old_rows),
        'new_count': len(new_rows),
        'added_count': len(added_ids),
        'removed_count': len(removed_ids),
        'changed_count': len(changed),
        'unchanged_count': len(shared_ids) - len(changed),
        'added_ids': added_ids,
        'removed_ids': removed_ids,
        'changed_rows': changed,
        'changed_field_counts': dict(field_counter),
    }


def write_report(path: Path, old_path: Path, new_path: Path, summary: dict[str, Any]) -> None:
    lines = [
        '# KB Snapshot Diff Report',
        '',
        f'- Old snapshot: `{old_path.as_posix()}`',
        f'- New snapshot: `{new_path.as_posix()}`',
        '',
        '## Summary',
        '',
        f"- Old rows: **{summary['old_count']}**",
        f"- New rows: **{summary['new_count']}**",
        f"- Added rows: **{summary['added_count']}**",
        f"- Removed rows: **{summary['removed_count']}**",
        f"- Changed rows: **{summary['changed_count']}**",
        f"- Unchanged shared rows: **{summary['unchanged_count']}**",
        '',
        '## Changed Fields',
        '',
    ]

    if summary['changed_field_counts']:
        for field, count in sorted(summary['changed_field_counts'].items(), key=lambda kv: (-kv[1], kv[0])):
            lines.append(f'- `{field}`: {count}')
    else:
        lines.append('- No changed fields across shared IDs.')

    lines.extend(['', '## Added Row Preview', ''])
    if summary['added_ids']:
        for rid in summary['added_ids'][:15]:
            lines.append(f'- `{rid}`')
    else:
        lines.append('- None')

    lines.extend(['', '## Removed Row Preview', ''])
    if summary['removed_ids']:
        for rid in summary['removed_ids'][:15]:
            lines.append(f'- `{rid}`')
    else:
        lines.append('- None')

    lines.extend(['', '## Changed Row Preview', ''])
    if summary['changed_rows']:
        for row in summary['changed_rows'][:20]:
            lines.append(
                f"- `{row['id']}` | fields=`{', '.join(row['changed_fields'])}` | url=`{row['source_url']}`"
            )
    else:
        lines.append('- None')

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main() -> int:
    args = parse_args()
    old_path = Path(args.old)
    new_path = Path(args.new)
    report_path = Path(args.report)
    summary_path = Path(args.summary)

    summary = build_summary(load_jsonl(old_path), load_jsonl(new_path))
    write_report(report_path, old_path, new_path, summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

    print(f'Wrote report: {report_path}')
    print(f'Wrote summary: {summary_path}')
    print(f"Added={summary['added_count']} Removed={summary['removed_count']} Changed={summary['changed_count']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
