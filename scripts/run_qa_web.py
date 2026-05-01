#!/usr/bin/env python3
"""Run a local web UI for the PillTime QA MVP."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_logger import default_answer_log_path
from src.qa_pipeline.web_app import create_server


def latest_kb_path() -> Path:
    processed = ROOT / 'data' / 'processed'
    candidates = sorted(processed.glob('kb_v*.jsonl'))
    if not candidates:
        raise FileNotFoundError('No kb_v*.jsonl found under data/processed')
    return candidates[-1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Run the PillTime QA local web app')
    parser.add_argument('--host', default='127.0.0.1', help='Host to bind')
    parser.add_argument('--port', type=int, default=8010, help='Port to bind')
    parser.add_argument('--kb', default='', help='Optional KB JSONL path')
    parser.add_argument('--log-path', default='', help='Optional answer log JSONL path')
    parser.add_argument('--no-log', action='store_true', help='Disable answer log append')
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb) if args.kb else latest_kb_path()
    index_path = ROOT / 'web' / 'index.html'
    if not index_path.exists():
        raise FileNotFoundError(f'Missing web entry file: {index_path}')

    answer_log_path = None if args.no_log else (Path(args.log_path) if args.log_path else default_answer_log_path(ROOT))
    server = create_server(args.host, args.port, kb_path, index_path, answer_log_path=answer_log_path)
    url = f'http://{args.host}:{server.server_port}/'
    print(f'PillTime QA web app running at {url}')
    print(f'Using KB: {kb_path.as_posix()}')
    if answer_log_path:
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
