import json
import shutil
import threading
import time
import unittest
from pathlib import Path
from urllib import request
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.web_backend.api_server import create_server
from src.web_backend.provider_adapter import EvidenceOnlyProvider
from src.web_backend.session_store import SQLiteSessionStore


class WebBackendTests(unittest.TestCase):
    def _start_server(
        self,
        *,
        kb_path: Path,
        rules_path: Path,
        criteria_path: Path,
        example_lists_path: Path,
        support_bank_path: Path,
        log_path: Path,
        state_db_path: Path,
        static_dir: Path,
    ):
        session_store = SQLiteSessionStore(state_db_path)
        server = create_server(
            '127.0.0.1',
            0,
            kb_path=kb_path,
            rules_path=rules_path,
            criteria_path=criteria_path,
            example_lists_path=example_lists_path,
            support_bank_path=support_bank_path,
            answer_log_path=log_path,
            provider=EvidenceOnlyProvider(),
            static_dir=static_dir,
            session_store=session_store,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        time.sleep(0.1)
        return server, thread

    def test_backend_serves_frontend_feedback_review_queue_and_status_updates(self):
        td = ROOT / 'tests' / '_tmp_web_backend'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        kb_path = td / 'kb.jsonl'
        rules_path = td / 'rules.jsonl'
        criteria_path = td / 'criteria.json'
        example_lists_path = td / 'example_lists.json'
        support_bank_path = td / 'support_bank.jsonl'
        log_path = td / 'answer_log.jsonl'
        state_db_path = td / 'web_state.sqlite3'
        static_dir = ROOT / 'web' / 'chat'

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

        rule_rows = [
            {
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
            },
            {
                'rule_id': 'blr_00026',
                'chemical_name': 'Aactizinc 125mg effervescent tablets',
                'product_name': 'Aactizinc 125mg effervescent tablets',
                'manufacturer': '30033211000001103',
                'match_type': 'AMP',
                'entry_level': 'BNF_FORMULATION_INCOMPATIBILITY',
                'bnf_code': '40562011000001107',
                'formulation_keyword': None,
                'category': 'BNF Formulation Incompatibility',
                'blacklist_reason': 'Aactizinc 125mg effervescent tablets - BNF Formulation Incompatibility',
                'sources': 'BNF Formulation Incompatibility',
                'decision': 'Not Suitable',
                'priority': 2,
                'raw_row_number': 27,
            },
            {
                'rule_id': 'blr_00027',
                'chemical_name': 'Aactizinc 125mg effervescent tablets (TriOn Pharma Ltd)',
                'product_name': 'Aactizinc 125mg effervescent tablets (TriOn Pharma Ltd)',
                'manufacturer': 'TriOn Pharma Ltd',
                'match_type': 'AMP',
                'entry_level': 'MCA',
                'bnf_code': '40562011000001107',
                'formulation_keyword': None,
                'category': 'Incompatible',
                'blacklist_reason': None,
                'sources': 'MCA Stability Blacklist',
                'decision': 'Needs Review',
                'priority': 1,
                'raw_row_number': 28,
            },
            {
                'rule_id': 'blr_00028',
                'chemical_name': 'AadFer 300mg tablets (Essential-Healthcare Ltd)',
                'product_name': 'AadFer 300mg tablets (Essential-Healthcare Ltd)',
                'manufacturer': 'Essential-Healthcare Ltd',
                'match_type': 'AMP',
                'entry_level': 'MCA',
                'bnf_code': '40487711000001100',
                'formulation_keyword': None,
                'category': 'Incompatible',
                'blacklist_reason': 'Incompatible',
                'sources': 'MCA Stability Blacklist',
                'decision': 'Needs Review',
                'priority': 1,
                'raw_row_number': 29,
            },
            {
                'rule_id': 'blr_00042',
                'chemical_name': 'Abilify 10mg orodispersible tablets',
                'product_name': 'Abilify 10mg orodispersible tablets',
                'manufacturer': None,
                'match_type': 'AMP',
                'entry_level': 'BNF_FORMULATION_INCOMPATIBILITY',
                'bnf_code': None,
                'formulation_keyword': None,
                'category': 'BNF Formulation Incompatibility',
                'blacklist_reason': 'Abilify 10mg orodispersible tablets - BNF Formulation Incompatibility',
                'sources': 'BNF Formulation Incompatibility',
                'decision': 'Not Suitable',
                'priority': 2,
                'raw_row_number': 42,
            },
            {
                'rule_id': 'blr_00047',
                'chemical_name': 'Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
                'product_name': 'Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
                'manufacturer': 'Otsuka Pharmaceuticals (U.K.) Ltd',
                'match_type': 'AMP',
                'entry_level': 'MCA',
                'bnf_code': None,
                'formulation_keyword': None,
                'category': 'Incompatible',
                'blacklist_reason': None,
                'sources': 'MCA Stability Blacklist',
                'decision': 'Needs Review',
                'priority': 1,
                'raw_row_number': 47,
            },
            {
                'rule_id': 'blr_00048',
                'chemical_name': 'Abilify 15mg orodispersible tablets',
                'product_name': 'Abilify 15mg orodispersible tablets',
                'manufacturer': None,
                'match_type': 'AMP',
                'entry_level': 'BNF_FORMULATION_INCOMPATIBILITY',
                'bnf_code': None,
                'formulation_keyword': None,
                'category': 'BNF Formulation Incompatibility',
                'blacklist_reason': 'Abilify 15mg orodispersible tablets - BNF Formulation Incompatibility',
                'sources': 'BNF Formulation Incompatibility',
                'decision': 'Not Suitable',
                'priority': 2,
                'raw_row_number': 48,
            },
            {
                'rule_id': 'blr_00052',
                'chemical_name': 'Abilify 15mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
                'product_name': 'Abilify 15mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)',
                'manufacturer': 'Otsuka Pharmaceuticals (U.K.) Ltd',
                'match_type': 'AMP',
                'entry_level': 'MCA',
                'bnf_code': None,
                'formulation_keyword': None,
                'category': 'Incompatible',
                'blacklist_reason': None,
                'sources': 'MCA Stability Blacklist',
                'decision': 'Needs Review',
                'priority': 1,
                'raw_row_number': 52,
            },
        ]
        rules_path.write_text('\n'.join(json.dumps(row) for row in rule_rows) + '\n', encoding='utf-8')

        criteria_payload = {
            'version': 'v1',
            'status': 'draft',
            'title': 'PillTime Suitability Criteria',
            'summary': 'Draft pouchability criteria for testing.',
            'last_updated': '2026-04-03T00:00:00Z',
            'definitions': [
                {
                    'decision': 'Suitable',
                    'description': 'No matching rule.',
                    'what_this_means': 'Proceed as standard.',
                },
                {
                    'decision': 'Requires Review',
                    'description': 'Human check required.',
                    'what_this_means': 'Review before pouching.',
                },
                {
                    'decision': 'Not Suitable',
                    'description': 'Blacklisted.',
                    'what_this_means': 'Do not pouch.',
                },
            ],
            'operational_constraints': [
                {'constraint': 'Use source-backed rules only.', 'why_it_exists': 'Auditability.'},
                {'constraint': 'Patient-specific advice is excluded.', 'why_it_exists': 'Safety boundary.'},
            ],
            'decision_matrix': [
                {'decision': 'Suitable', 'trigger': 'No match', 'default_next_step': 'Standard workflow'},
            ],
            'source_summary': {
                'primary_input': 'inputs/source_materials/blacklist-consolidated-2026-02-23.xlsx',
                'rule_snapshot': 'data/processed/blacklist_rules_v20260307.jsonl',
                'source_field_note': 'sources field preserves provenance.',
            },
            'notes': ['Draft test criteria.'],
        }
        criteria_path.write_text(json.dumps(criteria_payload, ensure_ascii=False), encoding='utf-8')

        example_lists_payload = {
            'version': 'v1',
            'status': 'draft',
            'title': 'Example Medication Lists for Pouchability Review',
            'summary': 'Synthetic example lists.',
            'last_updated': '2026-04-03T00:00:00Z',
            'examples': [
                {
                    'example_id': 'list_001',
                    'label': 'Clearly suitable list A',
                    'classification': 'Suitable',
                    'medications': ['amoxicillin 500mg capsules generic', 'cetirizine tablets generic'],
                    'expected_result': 'Suitable',
                    'why': 'No blacklist match.',
                    'rule_refs': [],
                    'source_refs': ['eval/eval_set_v1.jsonl: edge_054'],
                    'patient_profile': 'Synthetic profile',
                    'anonymisation_note': 'Synthetic list',
                }
            ],
        }
        example_lists_path.write_text(json.dumps(example_lists_payload, ensure_ascii=False), encoding='utf-8')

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
                'escalation_trigger': 'Escalate only if this becomes a patient-specific medication question.',
                'trigger_reason': 'Routine service overview is low risk.',
                'fallback_action': 'answer',
                'status': 'approved',
            },
            {
                'qa_id': 'support_002',
                'category': 'Contact & Support',
                'query_pattern': ['contact support'],
                'canonical_question': 'Can I speak to someone before I sign up?',
                'standard_response': 'Yes, contact the Customer Care Team.',
                'source_type': 'help_center_article',
                'source_url': 'https://pilltime.example/help',
                'source_question': 'Can I speak to someone before I sign up?',
                'escalation_trigger': 'Escalate if account-specific action is requested.',
                'trigger_reason': 'Manual access is required for account handling.',
                'fallback_action': 'answer',
                'status': 'approved',
            },
        ]
        support_bank_path.write_text('\n'.join(json.dumps(row) for row in support_rows) + '\n', encoding='utf-8')

        server, thread = self._start_server(
            kb_path=kb_path,
            rules_path=rules_path,
            criteria_path=criteria_path,
            example_lists_path=example_lists_path,
            support_bank_path=support_bank_path,
            log_path=log_path,
            state_db_path=state_db_path,
            static_dir=static_dir,
        )
        try:
            base_url = f'http://127.0.0.1:{server.server_port}'

            with request.urlopen(f'{base_url}/') as resp:
                index_html = resp.read().decode('utf-8')
            self.assertIn('Open Review Queue', index_html)
            self.assertIn('Structured Resources', index_html)
            self.assertIn('href="/criteria"', index_html)
            self.assertIn('href="/examples"', index_html)
            self.assertIn('href="/support-bank"', index_html)

            with request.urlopen(f'{base_url}/review') as resp:
                review_html = resp.read().decode('utf-8')
            self.assertIn('Review Queue', review_html)
            self.assertIn('href="/criteria"', review_html)
            self.assertIn('href="/examples"', review_html)
            self.assertIn('href="/support-bank"', review_html)

            with request.urlopen(f'{base_url}/criteria') as resp:
                criteria_html = resp.read().decode('utf-8')
            self.assertIn('Suitability Criteria', criteria_html)
            self.assertIn('href="/examples"', criteria_html)
            self.assertIn('href="/support-bank"', criteria_html)
            self.assertIn('href="/review"', criteria_html)

            with request.urlopen(f'{base_url}/examples') as resp:
                examples_html = resp.read().decode('utf-8')
            self.assertIn('Example Medication Lists', examples_html)
            self.assertIn('href="/criteria"', examples_html)
            self.assertIn('href="/support-bank"', examples_html)
            self.assertIn('href="/review"', examples_html)

            with request.urlopen(f'{base_url}/support-bank') as resp:
                support_bank_html = resp.read().decode('utf-8')
            self.assertIn('Support Q&amp;A Bank', support_bank_html)
            self.assertIn('href="/criteria"', support_bank_html)
            self.assertIn('href="/examples"', support_bank_html)
            self.assertIn('href="/review"', support_bank_html)

            with request.urlopen(f'{base_url}/review.js') as resp:
                review_js = resp.read().decode('utf-8')
            self.assertIn('/api/review-items/status', review_js)

            with request.urlopen(f'{base_url}/criteria.js') as resp:
                criteria_js = resp.read().decode('utf-8')
            self.assertIn('/api/suitability-criteria', criteria_js)

            with request.urlopen(f'{base_url}/examples.js') as resp:
                examples_js = resp.read().decode('utf-8')
            self.assertIn('/api/example-medication-lists', examples_js)

            with request.urlopen(f'{base_url}/support_bank.js') as resp:
                support_bank_js = resp.read().decode('utf-8')
            self.assertIn('/api/support-qa-bank', support_bank_js)

            with request.urlopen(f'{base_url}/api/health') as resp:
                health = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('sqlite', health['session_store'])

            with request.urlopen(f'{base_url}/api/suitability-criteria') as resp:
                criteria = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('PillTime Suitability Criteria', criteria['title'])
            self.assertEqual(3, len(criteria['definitions']))

            with request.urlopen(f'{base_url}/api/example-medication-lists') as resp:
                example_lists = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('Example Medication Lists for Pouchability Review', example_lists['title'])
            self.assertEqual(1, len(example_lists['examples']))

            with request.urlopen(f'{base_url}/api/support-qa-bank') as resp:
                support_bank = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('Support Q&A Bank', support_bank['title'])
            self.assertEqual(2, len(support_bank['items']))
            self.assertEqual('Contact & Support', support_bank['items'][1]['category'])

            chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps({'message': 'Who are PillTime?'}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(chat_req) as resp:
                chat = json.loads(resp.read().decode('utf-8'))
            session_id = chat['session_id']
            response_id = chat['response_id']
            self.assertEqual('answer', chat['action'])
            self.assertEqual('support_bank', chat['provider']['name'])
            self.assertEqual('approved-standard-response', chat['provider']['model'])
            self.assertEqual('PillTime is an online NHS pharmacy.', chat['sections']['answer'])

            feedback_req = request.Request(
                f'{base_url}/api/feedback',
                data=json.dumps({
                    'session_id': session_id,
                    'response_id': response_id,
                    'feedback_type': 'unsafe',
                    'comment': 'Needs pharmacist check',
                }).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(feedback_req) as resp:
                feedback = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('unsafe', feedback['feedback_type'])

            with request.urlopen(f'{base_url}/api/review-items') as resp:
                review_items = json.loads(resp.read().decode('utf-8'))
            self.assertEqual(1, len(review_items['review_items']))
            self.assertEqual('feedback', review_items['review_items'][0]['source_type'])
            self.assertEqual('unsafe', review_items['review_items'][0]['feedback_type'])
            self.assertEqual(session_id, review_items['review_items'][0]['session_id'])
            self.assertEqual('Who are PillTime?', review_items['review_items'][0]['user_question'])

            status_req = request.Request(
                f'{base_url}/api/review-items/status',
                data=json.dumps({
                    'review_id': review_items['review_items'][0]['review_id'],
                    'status': 'triaged',
                }).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(status_req) as resp:
                updated_review = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('triaged', updated_review['status'])

            with request.urlopen(f'{base_url}/api/sessions/{session_id}') as resp:
                detail = json.loads(resp.read().decode('utf-8'))
            self.assertEqual(2, detail['message_count'])
            self.assertEqual(response_id, detail['messages'][1]['metadata']['response_id'])

            suitability_req = request.Request(
                f'{base_url}/api/suitability',
                data=json.dumps({'medications': ['Test Effervescent Tablets']}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(suitability_req) as resp:
                suitability = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('Not Suitable', suitability['final_decision'])

            suitability_chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps(
                    {
                        'message': 'Test Effervescent Tablets\nAbidec multivitamin drops'
                    }
                ).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(suitability_chat_req) as resp:
                suitability_chat = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('answer', suitability_chat['action'])
            self.assertEqual('suitability_engine', suitability_chat['provider']['name'])
            self.assertEqual('deterministic-pouchability-rules', suitability_chat['provider']['model'])
            self.assertIn('Overall result: Not Suitable.', suitability_chat['sections']['answer'])
            self.assertIn('Test Effervescent Tablets', '\n'.join(suitability_chat['sections']['evidence']))

            inline_suitability_chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps(
                    {
                        'message': (
                            'Aactizinc 125mg effervescent tablets '
                            'Aactizinc 125mg effervescent tablets (TriOn Pharma Ltd) '
                            'AadFer 300mg tablets (Essential-Healthcare Ltd)'
                        )
                    }
                ).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(inline_suitability_chat_req) as resp:
                inline_suitability_chat = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('answer', inline_suitability_chat['action'])
            self.assertEqual('suitability_engine', inline_suitability_chat['provider']['name'])
            self.assertEqual('deterministic-pouchability-rules', inline_suitability_chat['provider']['model'])
            self.assertIn('Overall result: Not Suitable.', inline_suitability_chat['sections']['answer'])
            self.assertIn('Aactizinc 125mg effervescent tablets', '\n'.join(inline_suitability_chat['sections']['evidence']))

            branded_inline_suitability_chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps(
                    {
                        'message': (
                            'Abilify 10mg orodispersible tablets '
                            'Abilify 10mg orodispersible tablets '
                            'Abilify 10mg orodispersible tablets '
                            'Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd) '
                            'Abilify 15mg orodispersible tablets '
                            'Abilify 15mg orodispersible tablets '
                            'Abilify 15mg orodispersible tablets '
                            'Abilify 15mg orodispersible tablets '
                            'Abilify 15mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd)'
                        )
                    }
                ).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(branded_inline_suitability_chat_req) as resp:
                branded_inline_suitability_chat = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('answer', branded_inline_suitability_chat['action'])
            self.assertEqual('suitability_engine', branded_inline_suitability_chat['provider']['name'])
            self.assertEqual('deterministic-pouchability-rules', branded_inline_suitability_chat['provider']['model'])
            self.assertIn('Overall result: Not Suitable.', branded_inline_suitability_chat['sections']['answer'])
            self.assertIn('I checked 4 unique medication items (9 entries provided)', branded_inline_suitability_chat['sections']['answer'])
            self.assertIn('2 unique items should not be pouched, and 2 unique items still need manual review.', branded_inline_suitability_chat['sections']['answer'])
            branded_evidence = '\n'.join(branded_inline_suitability_chat['sections']['evidence'])
            self.assertIn('Abilify 10mg orodispersible tablets (listed 3 times): Not Suitable.', branded_evidence)
            self.assertIn('Abilify 10mg orodispersible tablets (Otsuka Pharmaceuticals (U.K.) Ltd): Requires Review.', branded_evidence)
            self.assertIn('This formulation is not suitable for pouching under the current formulation rules.', branded_evidence)
            self.assertIn('Manual pharmacy review is needed because this item is flagged in the current stability blacklist.', branded_evidence)
            self.assertEqual(9, branded_inline_suitability_chat['metadata']['suitability_input_count'])
            self.assertEqual(4, branded_inline_suitability_chat['metadata']['suitability_unique_input_count'])

            ticket_chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps({'message': 'Please arrange a callback tomorrow for the late delivery.'}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(ticket_chat_req) as resp:
                ticket_chat = json.loads(resp.read().decode('utf-8'))
            self.assertIn(ticket_chat['action'], {'refuse', 'escalate'})
            self.assertEqual('pilltime_support', ticket_chat['follow_up_route'])
            self.assertIn('reference number is PT-', ticket_chat['sections']['next_step'])
            self.assertIn('ticket_reference', ticket_chat['support_ticket'])
            self.assertTrue(ticket_chat['support_ticket']['ticket_reference'].startswith('PT-'))

            urgent_chat_req = request.Request(
                f'{base_url}/api/chat',
                data=json.dumps({'message': 'I have chest pain after taking this medicine. What should I do?'}).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with request.urlopen(urgent_chat_req) as resp:
                urgent_chat = json.loads(resp.read().decode('utf-8'))
            self.assertEqual('escalate', urgent_chat['action'])
            self.assertEqual('high', urgent_chat['risk_label'])
            self.assertIn('NHS 111', urgent_chat['sections']['next_step'])
            self.assertIn("can't give clinical advice", urgent_chat['sections']['answer'])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=1)

        server, thread = self._start_server(
            kb_path=kb_path,
            rules_path=rules_path,
            criteria_path=criteria_path,
            example_lists_path=example_lists_path,
            support_bank_path=support_bank_path,
            log_path=log_path,
            state_db_path=state_db_path,
            static_dir=static_dir,
        )
        try:
            base_url = f'http://127.0.0.1:{server.server_port}'
            with request.urlopen(f'{base_url}/api/review-items') as resp:
                review_items_after_restart = json.loads(resp.read().decode('utf-8'))
            self.assertEqual(3, len(review_items_after_restart['review_items']))
            feedback_items = [item for item in review_items_after_restart['review_items'] if item['source_type'] == 'feedback']
            escalation_items = [item for item in review_items_after_restart['review_items'] if item['source_type'] == 'escalation']
            safety_items = [item for item in review_items_after_restart['review_items'] if item['source_type'] == 'safety_case']
            self.assertEqual(1, len(feedback_items))
            self.assertEqual(1, len(escalation_items))
            self.assertEqual(1, len(safety_items))
            self.assertEqual('Needs pharmacist check', feedback_items[0]['comment'])
            self.assertEqual('triaged', feedback_items[0]['status'])
            self.assertEqual('high', escalation_items[0]['risk_label'])
            self.assertTrue(safety_items[0]['support_ticket_reference'].startswith('PT-'))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=1)


if __name__ == '__main__':
    unittest.main()
