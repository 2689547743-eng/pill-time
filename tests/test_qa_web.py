import json
import shutil
import threading
import time
import unittest
from pathlib import Path
from urllib import request

ROOT = Path(__file__).resolve().parents[1]
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.web_app import create_server


class QAWebTests(unittest.TestCase):
    def test_web_api_returns_payload(self):
        td = ROOT / 'tests' / '_tmp_qa_web'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        kb_path = td / 'kb.jsonl'
        kb_rows = [
            {
                'id': 'faq:1',
                'question': 'Who are PillTime?',
                'answer': 'PillTime is an online NHS pharmacy.',
                'category': 'About',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
            }
        ]
        kb_path.write_text('\n'.join(json.dumps(r) for r in kb_rows) + '\n', encoding='utf-8')
        index_path = ROOT / 'web' / 'index.html'

        server = create_server('127.0.0.1', 0, kb_path, index_path)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.1)
        try:
            base_url = f'http://127.0.0.1:{server.server_port}'
            with request.urlopen(f'{base_url}/health') as resp:
                health = json.loads(resp.read().decode('utf-8'))
            self.assertEqual(health['status'], 'ok')

            req = request.Request(
                f'{base_url}/api/ask',
                data=json.dumps({'question': 'Who are PillTime?'}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(req) as resp:
                payload = json.loads(resp.read().decode('utf-8'))
            self.assertIn('Answer:', payload['text'])
            self.assertEqual(payload['log']['action'], 'answer')
            self.assertGreaterEqual(len(payload['retrieved']), 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=1)


if __name__ == '__main__':
    unittest.main()
