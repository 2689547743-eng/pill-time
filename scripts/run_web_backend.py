#!/usr/bin/env python3
"""Run the PillTime web backend service and bundled chat frontend."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_logger import default_answer_log_path
from src.web_backend.api_server import create_server
from src.web_backend.session_store import SQLiteSessionStore, default_session_db_path


def latest_snapshot(pattern: str) -> Path:
    candidates = sorted(ROOT.glob(pattern))
    if not candidates:
        raise FileNotFoundError(f'No files found for pattern: {pattern}')
    return candidates[-1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Run the PillTime web product backend service')
    parser.add_argument('--host', default='127.0.0.1', help='Host to bind')
    parser.add_argument('--port', type=int, default=8020, help='Port to bind')
    parser.add_argument('--kb', default='', help='Optional KB JSONL path')
    parser.add_argument('--rules', default='', help='Optional blacklist rules JSONL path')
    parser.add_argument('--log-path', default='', help='Optional answer log path')
    parser.add_argument('--static-dir', default='', help='Optional static frontend directory')
    parser.add_argument('--session-db', default='', help='Optional SQLite path for session persistence')
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb) if args.kb else latest_snapshot('data/processed/kb_v*.jsonl')
    rules_path = Path(args.rules) if args.rules else latest_snapshot('data/processed/blacklist_rules_v*.jsonl')
    answer_log_path = Path(args.log_path) if args.log_path else default_answer_log_path(ROOT)
    static_dir = Path(args.static_dir) if args.static_dir else (ROOT / 'web' / 'chat')
    session_db_path = Path(args.session_db) if args.session_db else default_session_db_path(ROOT)
    session_store = SQLiteSessionStore(session_db_path)

    server = create_server(
        args.host,
        args.port,
        kb_path=kb_path,
        rules_path=rules_path,
        answer_log_path=answer_log_path,
        static_dir=static_dir,
        session_store=session_store,
    )
    print(f'PillTime web product running at http://{args.host}:{server.server_port}/')
    print(f'API health endpoint: http://{args.host}:{server.server_port}/api/health')
    print(f'Using KB: {kb_path.as_posix()}')
    print(f'Using rules: {rules_path.as_posix()}')
    print(f'Static frontend: {static_dir.as_posix()}')
    print(f'Session DB: {session_db_path.as_posix()}')
    print(f'Answer log: {answer_log_path.as_posix()}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
