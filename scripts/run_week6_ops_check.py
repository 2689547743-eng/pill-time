#!/usr/bin/env python3
"""Run a local operations check for the PillTime web product stack."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import time
import urllib.request
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_logger import default_answer_log_path
from src.web_backend.api_server import create_server
from src.web_backend.provider_adapter import EvidenceOnlyProvider
from src.web_backend.session_store import SQLiteSessionStore, default_session_db_path


def latest_snapshot(pattern: str) -> Path:
    candidates = sorted(ROOT.glob(pattern))
    if not candidates:
        raise FileNotFoundError(f'No files found for pattern: {pattern}')
    return candidates[-1]


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime('%Y%m%d')


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Run local operations checks for the PillTime web product')
    parser.add_argument('--host', default='127.0.0.1', help='Host to bind for the temporary check server')
    parser.add_argument('--port', type=int, default=0, help='Port to bind for the temporary check server')
    parser.add_argument('--kb', default='', help='Optional KB JSONL path')
    parser.add_argument('--rules', default='', help='Optional blacklist rules JSONL path')
    parser.add_argument('--log-path', default='', help='Optional answer log JSONL path')
    parser.add_argument('--session-db', default='', help='Optional SQLite state path')
    parser.add_argument('--question', default='Who are PillTime?', help='Smoke-test question')
    parser.add_argument('--report-path', default='', help='Optional JSON report output path')
    parser.add_argument('--force-evidence-only', action='store_true', help='Bypass external provider calls during the check')
    return parser.parse_args()


def http_get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode('utf-8'))


def http_post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb) if args.kb else latest_snapshot('data/processed/kb_v*.jsonl')
    rules_path = Path(args.rules) if args.rules else latest_snapshot('data/processed/blacklist_rules_v*.jsonl')
    answer_log_path = Path(args.log_path) if args.log_path else default_answer_log_path(ROOT)
    session_db_path = Path(args.session_db) if args.session_db else (ROOT / 'ops' / f'week6_ops_check_state_{utc_stamp()}.sqlite3')
    report_path = Path(args.report_path) if args.report_path else (ROOT / 'ops' / f'week6_ops_check_{utc_stamp()}.json')

    provider = EvidenceOnlyProvider() if args.force_evidence_only else None
    session_store = SQLiteSessionStore(session_db_path)
    server = create_server(
        args.host,
        args.port,
        kb_path=kb_path,
        rules_path=rules_path,
        answer_log_path=answer_log_path,
        provider=provider,
        session_store=session_store,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        port = server.server_port
        base_url = f'http://{args.host}:{port}'
        time.sleep(0.2)

        index_ok = 'PillTime Web Assistant' in urllib.request.urlopen(f'{base_url}/', timeout=10).read().decode('utf-8')
        review_ok = 'Review Queue' in urllib.request.urlopen(f'{base_url}/review', timeout=10).read().decode('utf-8')
        health = http_get_json(f'{base_url}/api/health')
        version = http_get_json(f'{base_url}/api/version')
        chat = http_post_json(f'{base_url}/api/chat', {'message': args.question, 'top_k': 5, 'citation_k': 3})
        sessions = http_get_json(f"{base_url}/api/sessions")
        detail = http_get_json(f"{base_url}/api/sessions/{chat['session_id']}")
        review_items = http_get_json(f'{base_url}/api/review-items')

        report = {
            'checked_at': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z'),
            'base_url': base_url,
            'index_page_ok': index_ok,
            'review_page_ok': review_ok,
            'health': health,
            'version': version,
            'chat': {
                'session_id': chat['session_id'],
                'response_id': chat['response_id'],
                'action': chat['action'],
                'risk_label': chat['risk_label'],
                'provider': chat['provider'],
                'answer_excerpt': str(chat['answer'])[:240],
            },
            'sessions_count': len(sessions.get('sessions') or []),
            'message_count_for_checked_session': int(detail.get('message_count') or 0),
            'review_item_count': len(review_items.get('review_items') or []),
            'artifacts': {
                'kb_path': kb_path.as_posix(),
                'rules_path': rules_path.as_posix(),
                'answer_log_path': answer_log_path.as_posix(),
                'session_db_path': session_db_path.as_posix(),
            },
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
