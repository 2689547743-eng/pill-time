import json
import shutil
import subprocess
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class KBDiffTests(unittest.TestCase):
    def test_cli_generates_diff_outputs(self):
        td = ROOT / 'tests' / '_tmp_kb_diff'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        old_path = td / 'old.jsonl'
        new_path = td / 'new.jsonl'
        report_path = td / 'report.md'
        summary_path = td / 'summary.json'

        old_rows = [
            {
                'id': 'faq:1',
                'question': 'What is PillTime?',
                'answer': 'Old answer',
                'category': 'About',
                'source_type': 'faq',
                'source_id': '1',
                'source_url': 'https://pilltime.example/a',
                'source_title': 'A',
                'last_verified_or_modified': '2026-03-01T00:00:00Z',
                'confidence': 0.9,
                'tags': [],
                'locale': 'en',
            }
        ]
        new_rows = [
            {
                'id': 'faq:1',
                'question': 'What is PillTime?',
                'answer': 'New answer',
                'category': 'About',
                'source_type': 'faq',
                'source_id': '1',
                'source_url': 'https://pilltime.example/a',
                'source_title': 'A',
                'last_verified_or_modified': '2026-03-02T00:00:00Z',
                'confidence': 0.9,
                'tags': [],
                'locale': 'en',
            },
            {
                'id': 'faq:2',
                'question': 'Is it free?',
                'answer': 'Yes',
                'category': 'Pricing',
                'source_type': 'faq',
                'source_id': '2',
                'source_url': 'https://pilltime.example/b',
                'source_title': 'B',
                'last_verified_or_modified': '2026-03-02T00:00:00Z',
                'confidence': 0.9,
                'tags': [],
                'locale': 'en',
            }
        ]

        old_path.write_text('\n'.join(json.dumps(r) for r in old_rows) + '\n', encoding='utf-8')
        new_path.write_text('\n'.join(json.dumps(r) for r in new_rows) + '\n', encoding='utf-8')

        cmd = [
            sys.executable,
            str(ROOT / 'scripts' / 'diff_kb_snapshots.py'),
            '--old', str(old_path),
            '--new', str(new_path),
            '--report', str(report_path),
            '--summary', str(summary_path),
        ]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn('Wrote report', proc.stdout)
        self.assertTrue(report_path.exists())
        self.assertTrue(summary_path.exists())

        summary = json.loads(summary_path.read_text(encoding='utf-8'))
        self.assertEqual(summary['added_count'], 1)
        self.assertEqual(summary['changed_count'], 1)
        self.assertIn('answer', summary['changed_field_counts'])


if __name__ == '__main__':
    unittest.main()
