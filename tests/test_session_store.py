import shutil
import sqlite3
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.web_backend.session_store import SQLiteSessionStore


class SessionStoreTests(unittest.TestCase):
    def test_sqlite_store_persists_messages_feedback_review_records_and_status_updates(self):
        td = ROOT / 'tests' / '_tmp_session_store'
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)
        db_path = td / 'state.sqlite3'

        store = SQLiteSessionStore(db_path)
        session = store.get_or_create(None)
        user_message = store.append_message(session.session_id, 'user', 'Who are PillTime?')
        assistant_message = store.append_message(
            session.session_id,
            'assistant',
            'Answer: PillTime is an online NHS pharmacy.',
            metadata={'action': 'answer', 'risk_label': 'low'},
        )
        store.record_response(
            {
                'response_id': 'resp_test_001',
                'session_id': session.session_id,
                'user_message_id': user_message['message_id'],
                'assistant_message_id': assistant_message['message_id'],
                'action': 'answer',
                'risk_label': 'low',
                'answer_text': 'PillTime is an online NHS pharmacy.',
                'citations': [{'source_id': 'faq:1', 'source_url': 'https://pilltime.example/faq'}],
                'retrieved_ids': ['faq:1'],
                'structured_output_complete': True,
                'provider_name': 'evidence_only',
                'model_name': 'local-grounded-template',
                'created_at': assistant_message['created_at'],
            }
        )
        ticket = store.create_support_ticket(
            session_id=session.session_id,
            response_id='resp_test_001',
            follow_up_route='pilltime_support',
            reason_code='human_resolution_required',
            summary='User needs account-specific follow-up.',
        )
        duplicate_ticket = store.create_support_ticket(
            session_id=session.session_id,
            response_id='resp_test_001',
            follow_up_route='pilltime_support',
            reason_code='human_resolution_required',
            summary='User needs account-specific follow-up.',
        )
        feedback = store.add_feedback(
            session_id=session.session_id,
            response_id='resp_test_001',
            feedback_type='unsafe',
            comment='This should be reviewed.',
        )

        summary = store.list_sessions(limit=10)[0]
        self.assertEqual('Who are PillTime?', summary['title'])
        self.assertEqual(2, summary['message_count'])

        detail = store.get_session_detail(session.session_id)
        self.assertIsNotNone(detail)
        self.assertEqual(2, detail['message_count'])
        self.assertEqual('answer', detail['messages'][1]['metadata']['action'])

        review_items = store.list_review_items(limit=10)
        self.assertEqual(1, len(review_items))
        self.assertEqual('feedback', review_items[0]['source_type'])
        self.assertEqual('unsafe', review_items[0]['feedback_type'])
        self.assertEqual(feedback['response_id'], review_items[0]['response_id'])
        self.assertEqual('Who are PillTime?', review_items[0]['user_question'])
        self.assertEqual(ticket['ticket_reference'], duplicate_ticket['ticket_reference'])
        updated = store.update_review_status(review_items[0]['review_id'], 'resolved')
        self.assertIsNotNone(updated)
        self.assertEqual('resolved', updated['status'])

        with sqlite3.connect(db_path) as conn:
            response_row = conn.execute(
                'SELECT response_id, provider_name FROM response_records WHERE response_id = ?',
                ('resp_test_001',),
            ).fetchone()
            feedback_row = conn.execute(
                'SELECT feedback_type, comment FROM feedback WHERE feedback_id = ?',
                (feedback['feedback_id'],),
            ).fetchone()
            review_row = conn.execute(
                'SELECT status FROM review_queue WHERE review_id = ?',
                (review_items[0]['review_id'],),
            ).fetchone()
            ticket_row = conn.execute(
                'SELECT ticket_reference, status FROM support_tickets WHERE response_id = ?',
                ('resp_test_001',),
            ).fetchone()
        self.assertEqual(('resp_test_001', 'evidence_only'), response_row)
        self.assertEqual(('unsafe', 'This should be reviewed.'), feedback_row)
        self.assertEqual(('resolved',), review_row)
        self.assertEqual((ticket['ticket_reference'], 'open'), ticket_row)


if __name__ == '__main__':
    unittest.main()
