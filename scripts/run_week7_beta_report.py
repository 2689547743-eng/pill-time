#!/usr/bin/env python3
"""Generate a Week 7 beta pre-run summary from current repo artifacts."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_logger import default_answer_log_path
from src.web_backend.session_store import default_session_db_path


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime('%Y%m%d')


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Generate a Week 7 beta pre-run summary')
    parser.add_argument('--session-db', default='', help='Optional SQLite state DB path')
    parser.add_argument('--answer-log', default='', help='Optional answer log JSONL path')
    parser.add_argument('--json-out', default='', help='Optional JSON output path')
    parser.add_argument('--md-out', default='', help='Optional Markdown output path')
    return parser.parse_args()


def safe_count(conn: sqlite3.Connection, table: str) -> int:
    try:
        return int(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0])
    except sqlite3.Error:
        return 0


def load_answer_log_summary(path: Path) -> dict:
    if not path.exists():
        return {'path': path.as_posix(), 'exists': False, 'rows': 0, 'actions': {}, 'risks': {}}
    actions = Counter()
    risks = Counter()
    rows = 0
    with path.open('r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows += 1
            payload = json.loads(line)
            log = payload.get('log') or {}
            actions[str(log.get('action') or 'unknown')] += 1
            risks[str(log.get('risk_label') or 'unknown')] += 1
    return {
        'path': path.as_posix(),
        'exists': True,
        'rows': rows,
        'actions': dict(actions),
        'risks': dict(risks),
    }


def load_state_summary(path: Path) -> dict:
    if not path.exists():
        return {
            'path': path.as_posix(),
            'exists': False,
            'sessions': 0,
            'messages': 0,
            'responses': 0,
            'feedback': 0,
            'review_queue': 0,
            'review_by_source': {},
            'review_by_priority': {},
            'review_by_status': {},
            'recent_review_items': [],
        }
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        review_by_source = Counter()
        review_by_priority = Counter()
        review_by_status = Counter()
        recent = []
        for row in conn.execute(
            'SELECT review_id, source_type, priority, status, feedback_type, comment, created_at, session_id, response_id FROM review_queue ORDER BY created_at DESC, rowid DESC LIMIT 10'
        ):
            review_by_source[str(row['source_type'])] += 1
            review_by_priority[str(row['priority'])] += 1
            review_by_status[str(row['status'])] += 1
            recent.append(
                {
                    'review_id': str(row['review_id']),
                    'source_type': str(row['source_type']),
                    'priority': str(row['priority']),
                    'status': str(row['status']),
                    'feedback_type': str(row['feedback_type'] or ''),
                    'comment': str(row['comment'] or ''),
                    'created_at': str(row['created_at']),
                    'session_id': str(row['session_id'] or ''),
                    'response_id': str(row['response_id'] or ''),
                }
            )
        return {
            'path': path.as_posix(),
            'exists': True,
            'sessions': safe_count(conn, 'sessions'),
            'messages': safe_count(conn, 'messages'),
            'responses': safe_count(conn, 'response_records'),
            'feedback': safe_count(conn, 'feedback'),
            'review_queue': safe_count(conn, 'review_queue'),
            'review_by_source': dict(review_by_source),
            'review_by_priority': dict(review_by_priority),
            'review_by_status': dict(review_by_status),
            'recent_review_items': recent,
        }
    finally:
        conn.close()


def markdown_report(summary: dict) -> str:
    state = summary['state']
    answer_log = summary['answer_log']
    blockers = summary['launch_blockers']
    lines = [
        '# Week 7 Beta 预运行报告',
        '',
        f"- 日期：`{summary['generated_at']}`",
        f"- 状态：`{summary['status']}`",
        '',
        '## 1. 当前仓库状态',
        '',
        f"- session DB: `{state['path']}`",
        f"- session DB exists: `{state['exists']}`",
        f"- sessions: `{state['sessions']}`",
        f"- messages: `{state['messages']}`",
        f"- responses: `{state['responses']}`",
        f"- feedback: `{state['feedback']}`",
        f"- review queue: `{state['review_queue']}`",
        '',
        '## 2. Answer Log 概况',
        '',
        f"- answer log: `{answer_log['path']}`",
        f"- answer log exists: `{answer_log['exists']}`",
        f"- rows: `{answer_log['rows']}`",
        f"- actions: `{answer_log['actions']}`",
        f"- risks: `{answer_log['risks']}`",
        '',
        '## 3. Review Queue 分布',
        '',
        f"- by source: `{state['review_by_source']}`",
        f"- by priority: `{state['review_by_priority']}`",
        f"- by status: `{state['review_by_status']}`",
        '',
        '## 4. 当前阻塞项',
        '',
    ]
    for blocker in blockers:
        lines.append(f"- {blocker}")
    lines.extend(['', '## 5. 结论', '', summary['conclusion']])
    return '\n'.join(lines) + '\n'


def main() -> int:
    args = parse_args()
    session_db = Path(args.session_db) if args.session_db else default_session_db_path(ROOT)
    answer_log = Path(args.answer_log) if args.answer_log else default_answer_log_path(ROOT)
    json_out = Path(args.json_out) if args.json_out else (ROOT / 'ops' / f'week7_beta_prerun_summary_{utc_stamp()}.json')
    md_out = Path(args.md_out) if args.md_out else (ROOT / 'release' / f'WEEK7_BETA_PRERUN_REPORT_{utc_stamp()}.md')

    state = load_state_summary(session_db)
    answer_log_summary = load_answer_log_summary(answer_log)
    blockers = [
        '真实外网 beta 基础设施尚未部署',
        'beta 域名与 HTTPS 尚未配置',
        'review 页面尚无访问控制',
        '尚无真实外部 beta 用户流量',
    ]
    status = 'repo-ready / infra-blocked'
    conclusion = (
        '仓库已经具备 beta 支持能力、失败收集能力和 review queue 机制，但当前 Week 7 仍不能被视为“真实 beta 已完成”，'
        '因为真实外网基础设施和真实用户流量仍未落地。当前最准确结论是：可以进入受控 beta 部署，但尚未完成真实 beta 运行。'
    )
    summary = {
        'generated_at': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z'),
        'status': status,
        'state': state,
        'answer_log': answer_log_summary,
        'launch_blockers': blockers,
        'conclusion': conclusion,
    }

    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    md_out.write_text(markdown_report(summary), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
