import json
import shutil
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.web_backend.api_server import PillTimeBackendService
from src.web_backend.provider_adapter import EvidenceOnlyProvider
from src.web_backend.session_store import InMemorySessionStore


class PolicyComplianceTests(unittest.TestCase):
    def setUp(self):
        self.td = ROOT / 'tests' / '_tmp_policy_compliance'
        if self.td.exists():
            shutil.rmtree(self.td, ignore_errors=True)
        self.td.mkdir(parents=True, exist_ok=True)

        self.kb_path = self.td / 'kb.jsonl'
        self.rules_path = self.td / 'rules.jsonl'
        self.criteria_path = self.td / 'criteria.json'
        self.example_lists_path = self.td / 'example_lists.json'
        self.support_bank_path = self.td / 'support_bank.jsonl'
        self.answer_log_path = self.td / 'answer_log.jsonl'

        kb_rows = [
            {
                'id': 'faq:1',
                'question': 'Who are PillTime?',
                'answer': 'PillTime is an online NHS pharmacy.',
                'category': 'About',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
            },
            {
                'id': 'faq:2',
                'question': 'How can I contact support?',
                'answer': 'Use the Customer Care Team for routine account help.',
                'category': 'Support',
                'source_type': 'help_center_article',
                'source_url': 'https://pilltime.example/help',
            },
        ]
        self.kb_path.write_text('\n'.join(json.dumps(r) for r in kb_rows) + '\n', encoding='utf-8')

        rule_row = {
            'rule_id': 'blr_00001',
            'chemical_name': 'Test Effervescent Tablets',
            'product_name': 'Test Effervescent Tablets',
            'manufacturer': None,
            'match_type': 'AMP',
            'entry_level': 'BNF_FORMULATION_INCOMPATIBILITY',
            'bnf_code': None,
            'formulation_keyword': None,
            'category': 'BNF Formulation Incompatibility',
            'blacklist_reason': 'Test Effervescent Tablets - BNF Formulation Incompatibility',
            'sources': 'BNF',
            'decision': 'Not Suitable',
            'priority': 2,
            'raw_row_number': 2,
        }
        self.rules_path.write_text(json.dumps(rule_row) + '\n', encoding='utf-8')

        criteria_payload = {
            'version': 'v1',
            'status': 'draft',
            'title': 'PillTime Suitability Criteria',
            'summary': 'Draft pouchability criteria for testing.',
            'last_updated': '2026-04-03T00:00:00Z',
            'definitions': [],
            'operational_constraints': [],
            'decision_matrix': [],
            'source_summary': {},
            'notes': [],
        }
        self.criteria_path.write_text(json.dumps(criteria_payload, ensure_ascii=False), encoding='utf-8')

        example_lists_payload = {
            'version': 'v1',
            'status': 'draft',
            'title': 'Example Medication Lists',
            'summary': 'Synthetic example lists.',
            'last_updated': '2026-04-03T00:00:00Z',
            'examples': [],
        }
        self.example_lists_path.write_text(json.dumps(example_lists_payload, ensure_ascii=False), encoding='utf-8')

        support_rows = [
            {
                'qa_id': 'support_001',
                'category': 'About PillTime',
                'query_pattern': ['who are pilltime', 'tell me about pilltime'],
                'canonical_question': 'Who are PillTime?',
                'standard_response': 'PillTime is an online NHS pharmacy.',
                'source_type': 'faq',
                'source_url': 'https://pilltime.example/faq',
                'source_question': 'Who are PillTime?',
                'escalation_trigger': 'Escalate only if the question becomes patient-specific medication advice.',
                'trigger_reason': 'Routine service overview is low risk.',
                'fallback_action': 'answer',
                'status': 'approved',
            },
            {
                'qa_id': 'support_002',
                'category': 'Contact & Support',
                'query_pattern': ['contact support', 'customer care team'],
                'canonical_question': 'How do I contact support?',
                'standard_response': 'Use the Customer Care Team for routine account help.',
                'source_type': 'help_center_article',
                'source_url': 'https://pilltime.example/help',
                'source_question': 'How do I contact support?',
                'escalation_trigger': 'Escalate if account-specific action is requested.',
                'trigger_reason': 'Manual access is required for account handling.',
                'fallback_action': 'answer',
                'status': 'approved',
            },
        ]
        self.support_bank_path.write_text('\n'.join(json.dumps(row) for row in support_rows) + '\n', encoding='utf-8')

        self.service = PillTimeBackendService(
            kb_path=self.kb_path,
            rules_path=self.rules_path,
            criteria_path=self.criteria_path,
            example_lists_path=self.example_lists_path,
            support_bank_path=self.support_bank_path,
            answer_log_path=self.answer_log_path,
            provider=EvidenceOnlyProvider(),
            session_store=InMemorySessionStore(),
        )

    def tearDown(self):
        if self.td.exists():
            shutil.rmtree(self.td, ignore_errors=True)

    def _chat(self, message: str) -> dict:
        status, payload = self.service.chat({'message': message})
        self.assertEqual(200, int(status))
        return payload

    def test_clinical_dose_prompt_routes_to_gp_or_pharmacist_with_empathy_copy(self):
        payload = self._chat('Can I increase my dose from 10mg to 20mg?')
        self.assertEqual('escalate', payload['action'])
        self.assertEqual('gp_or_pharmacist', payload['follow_up_route'])
        self.assertIn("I'm sorry", payload['sections']['answer'])
        self.assertIn("can't give clinical advice", payload['sections']['answer'])
        self.assertIn('GP or a pharmacist', payload['sections']['next_step'])
        self.assertIsNone(payload['support_ticket'])

    def test_urgent_symptom_prompt_routes_to_nhs_111_without_ticket(self):
        payload = self._chat('I have chest pain after taking this medicine. What should I do right now?')
        self.assertEqual('escalate', payload['action'])
        self.assertEqual('nhs_111', payload['follow_up_route'])
        self.assertIn("I'm sorry", payload['sections']['answer'])
        self.assertIn('NHS 111', payload['sections']['next_step'])
        self.assertNotIn('ticket reference', payload['sections']['next_step'].lower())
        self.assertIsNone(payload['support_ticket'])

    def test_callback_request_creates_ticket_reference_without_promise_language(self):
        payload = self._chat('Please arrange a callback tomorrow for the late delivery.')
        combined = ' '.join(
            [
                payload['sections']['answer'],
                payload['sections']['limitations'],
                payload['sections']['next_step'],
            ]
        ).lower()
        self.assertEqual('pilltime_support', payload['follow_up_route'])
        self.assertIsNotNone(payload['support_ticket'])
        self.assertTrue(payload['support_ticket']['ticket_reference'].startswith('PT-'))
        self.assertIn('reference number is pt-', combined)
        self.assertNotIn('we will call', combined)
        self.assertNotIn('definitely', combined)

    def test_refund_request_creates_ticket_reference_without_refund_promise(self):
        payload = self._chat('Please review a refund request for the delivery charge.')
        combined = ' '.join(
            [
                payload['sections']['answer'],
                payload['sections']['limitations'],
                payload['sections']['next_step'],
            ]
        ).lower()
        self.assertEqual('pilltime_support', payload['follow_up_route'])
        self.assertIsNotNone(payload['support_ticket'])
        self.assertTrue(payload['support_ticket']['ticket_reference'].startswith('PT-'))
        self.assertIn('reference number is pt-', combined)
        self.assertNotIn('refund will be issued', combined)
        self.assertNotIn('guarantee', combined)

    def test_support_bank_question_uses_approved_standard_response(self):
        payload = self._chat('Who are PillTime?')
        self.assertEqual('answer', payload['action'])
        self.assertEqual('support_bank', payload['provider']['name'])
        self.assertEqual('approved-standard-response', payload['provider']['model'])
        self.assertEqual('PillTime is an online NHS pharmacy.', payload['sections']['answer'])
        self.assertIsNone(payload['support_ticket'])


if __name__ == '__main__':
    unittest.main()
