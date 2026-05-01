#!/usr/bin/env python3
"""Ask a question against the current PillTime KB."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.answer_logger import default_answer_log_path
from src.qa_pipeline.qa_app import PillTimeQAEngine


def latest_kb_path() -> Path:
    processed = ROOT / 'data' / 'processed'
    candidates = sorted(processed.glob('kb_v*.jsonl'))
    if not candidates:
        raise FileNotFoundError('No kb_v*.jsonl found under data/processed')
    return candidates[-1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Ask a question using the PillTime QA MVP')
    parser.add_argument('--question', required=True, help='User question')
    parser.add_argument('--kb', default='', help='Optional KB JSONL path')
    parser.add_argument('--top-k', type=int, default=5, help='Retrieval top-k')
    parser.add_argument('--citation-k', type=int, default=3, help='Number of citations to include')
    parser.add_argument('--json', action='store_true', help='Print full JSON payload')
    parser.add_argument('--output', default='', help='Optional output path for JSON payload')
    parser.add_argument('--log-path', default='', help='Optional answer log JSONL path')
    parser.add_argument('--no-log', action='store_true', help='Disable answer log append')
    return parser.parse_args()


def write_stdout(text: str) -> None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    sys.stdout.write(text + ('\n' if not text.endswith('\n') else ''))


def main() -> int:
    args = parse_args()
    kb_path = Path(args.kb) if args.kb else latest_kb_path()
    log_path = None if args.no_log else (Path(args.log_path) if args.log_path else default_answer_log_path(ROOT))
    engine = PillTimeQAEngine.from_jsonl(kb_path, answer_log_path=log_path)
    result = engine.answer_question(args.question, top_k=args.top_k, citation_k=args.citation_k)
    payload = {
        'question': args.question,
        'kb_path': kb_path.as_posix(),
        'generated_at': datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z'),
        'text': result.text,
        'sections': result.sections,
        'log': result.log,
        'retrieved': result.retrieved,
    }

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Wrote: {out_path}')

    if args.json:
        write_stdout(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        write_stdout(result.text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
