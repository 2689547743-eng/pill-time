"""Local web server helpers for the PillTime QA MVP."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any

from src.qa_pipeline.qa_app import PillTimeQAEngine


def build_payload(question: str, kb_path: Path, result) -> dict[str, Any]:
    return {
        'question': question,
        'kb_path': kb_path.as_posix(),
        'text': result.text,
        'sections': result.sections,
        'log': result.log,
        'retrieved': result.retrieved,
    }


def make_handler(engine: PillTimeQAEngine, kb_path: Path, index_path: Path):
    class PillTimeQAHandler(BaseHTTPRequestHandler):
        server_version = 'PillTimeQA/0.1'

        def _write_json(self, payload: dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _write_html(self, html: str, status: int = 200) -> None:
            body = html.encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            if self.path in {'/', '/index.html'}:
                self._write_html(index_path.read_text(encoding='utf-8'))
                return
            if self.path == '/health':
                self._write_json({'status': 'ok', 'kb_path': kb_path.as_posix()})
                return
            self._write_json({'error': 'Not found'}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if self.path != '/api/ask':
                self._write_json({'error': 'Not found'}, status=HTTPStatus.NOT_FOUND)
                return

            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                length = 0
            raw = self.rfile.read(length) if length > 0 else b'{}'
            try:
                data = json.loads(raw.decode('utf-8'))
            except json.JSONDecodeError:
                self._write_json({'error': 'Invalid JSON body'}, status=HTTPStatus.BAD_REQUEST)
                return

            question = str(data.get('question') or '').strip()
            if not question:
                self._write_json({'error': 'Question is required'}, status=HTTPStatus.BAD_REQUEST)
                return

            top_k = int(data.get('top_k') or 5)
            citation_k = int(data.get('citation_k') or 3)
            result = engine.answer_question(question, top_k=top_k, citation_k=citation_k)
            self._write_json(build_payload(question, kb_path, result))

    return PillTimeQAHandler


def create_server(host: str, port: int, kb_path: Path, index_path: Path, answer_log_path: Path | None = None) -> ThreadingHTTPServer:
    engine = PillTimeQAEngine.from_jsonl(kb_path, answer_log_path=answer_log_path)
    handler = make_handler(engine, kb_path, index_path)
    return ThreadingHTTPServer((host, port), handler)
