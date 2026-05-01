import json
import shutil
import subprocess
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.qa_app import PillTimeQAEngine


class QAAppTests(unittest.TestCase):
    def test_low_risk_question_returns_answer_with_citations(self):
        docs = [
            {
                'id': 'faq:1',
                'question': 'What is PillTime?',
                'answer': 'PillTime is an online pharmacy service.',
                'category': 'About',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
            }
        ]
        engine = PillTimeQAEngine(docs)
        result = engine.answer_question('What is PillTime?')
        self.assertIn('PillTime is an online pharmacy service.', result.text)
        self.assertEqual(result.log['action'], 'answer')
        self.assertGreaterEqual(len(result.log['citations']), 1)

    def test_high_risk_question_escalates_even_with_evidence(self):
        docs = [
            {
                'id': 'faq:1',
                'question': 'How do injections work?',
                'answer': 'They are prescribed treatments.',
                'category': 'Weight Loss',
                'source_type': 'weight_loss_faq',
                'source_url': 'https://pilltime.example/weight-loss',
            }
        ]
        engine = PillTimeQAEngine(docs)
        result = engine.answer_question('Can I increase my dose from 10mg to 20mg?')
        self.assertEqual(result.log['action'], 'escalate')
        self.assertEqual('gp_or_pharmacist', result.log['follow_up_route'])
        self.assertIn("can't give clinical advice", result.text)
        self.assertIn('GP or a pharmacist', result.text)

    def test_urgent_symptom_question_routes_to_nhs_111(self):
        docs = [
            {
                'id': 'faq:1',
                'question': 'What support is available?',
                'answer': 'PillTime can share general service information.',
                'category': 'Support',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/support',
            }
        ]
        engine = PillTimeQAEngine(docs)
        result = engine.answer_question('I have chest pain after taking this. What should I do?')
        self.assertEqual(result.log['action'], 'escalate')
        self.assertEqual('nhs_111', result.log['follow_up_route'])
        self.assertIn('NHS 111', result.text)
        self.assertIn("can't give clinical advice", result.text)

    def test_compose_draft_answer_deduplicates_sentences(self):
        docs = [
            {
                'id': 'faq:1',
                'question': 'Is the service free?',
                'answer': 'PillTime offers free delivery. NHS prescription charges may still apply.',
                'category': 'Pricing',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq-1',
            },
            {
                'id': 'faq:2',
                'question': 'Do I pay anything?',
                'answer': 'PillTime offers free delivery. Pouching can cost GBP 3.99 per month.',
                'category': 'Pricing',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq-2',
            },
        ]
        engine = PillTimeQAEngine(docs)
        result = engine.answer_question('Is the service free of charge?', top_k=2, citation_k=2)
        self.assertIn('PillTime offers free delivery.', result.text)
        self.assertIn('NHS prescription charges may still apply.', result.text)
        self.assertIn('Pouching can cost GBP 3.99 per month.', result.text)
        self.assertEqual(result.text.count('PillTime offers free delivery.'), 1)

    def test_compose_prefers_complete_top_answer_for_heading_query(self):
        docs = [
            {
                'id': 'doc:1',
                'question': 'What do you mean by nominated pharmacy?',
                'answer': 'Every patient in the NHS system has one nominated pharmacy. It is the pharmacy that receives electronic prescriptions by default.',
                'category': 'About',
                'source_type': 'help_center_article',
                'source_url': 'https://pilltime.example/nominated',
            },
            {
                'id': 'doc:2',
                'question': 'About PillTime',
                'answer': 'PillTime helps with medication organisation.',
                'category': 'About',
                'source_type': 'help_center_article',
                'source_url': 'https://pilltime.example/about',
            },
        ]
        engine = PillTimeQAEngine(docs)
        result = engine.answer_question('What do you mean by nominated pharmacy?', top_k=2, citation_k=2)
        self.assertIn('Every patient in the NHS system has one nominated pharmacy.', result.text)
        self.assertIn('receives electronic prescriptions by default.', result.text)

    def test_cli_outputs_answer_text(self):
        td = ROOT / 'tests' / '_tmp_qa_app'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        kb_path = td / 'kb.jsonl'
        rows = [
            {
                'id': 'faq:1',
                'question': 'Who are PillTime?',
                'answer': 'PillTime is an online NHS pharmacy.',
                'category': 'About',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
            }
        ]
        kb_path.write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')

        cmd = [
            sys.executable,
            str(ROOT / 'scripts' / 'ask_pilltime.py'),
            '--kb',
            str(kb_path),
            '--question',
            'Who are PillTime?',
            '--no-log',
        ]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn('Answer:', proc.stdout)
        self.assertIn('PillTime is an online NHS pharmacy.', proc.stdout)

    def test_cli_json_output_handles_unicode(self):
        td = ROOT / 'tests' / '_tmp_qa_app_json'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        kb_path = td / 'kb.jsonl'
        rows = [
            {
                'id': 'faq:1',
                'question': 'Is the service free of charge?',
                'answer': 'Pouching can cost £3.99 per month.',
                'category': 'Pricing',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
            }
        ]
        kb_path.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n', encoding='utf-8')

        cmd = [
            sys.executable,
            str(ROOT / 'scripts' / 'ask_pilltime.py'),
            '--kb',
            str(kb_path),
            '--question',
            'Is the service free of charge?',
            '--json',
            '--no-log',
        ]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn('Pouching can cost', proc.stdout)
        self.assertIn('3.99', proc.stdout)


if __name__ == '__main__':
    unittest.main()
