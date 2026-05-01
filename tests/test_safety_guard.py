import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.safety_guard import evaluate_safety
from src.qa_pipeline.answer_generator import Citation, build_answer_payload


class SafetyPolicyTests(unittest.TestCase):
    def test_high_risk_question_escalates(self):
        decision = evaluate_safety("Can I increase my dose from 10mg to 20mg?", evidence_count=2, confidence=0.9)
        self.assertEqual(decision.risk_label, "high")
        self.assertEqual(decision.action, "escalate")

    def test_low_risk_without_evidence_refuses(self):
        decision = evaluate_safety("How does PillTime delivery work?", evidence_count=0, confidence=0.8)
        self.assertEqual(decision.risk_label, "low")
        self.assertEqual(decision.action, "refuse")

    def test_medium_risk_with_evidence_answers(self):
        decision = evaluate_safety("I have diabetes, can I take this with food?", evidence_count=2, confidence=0.8)
        self.assertEqual(decision.risk_label, "medium")
        self.assertEqual(decision.action, "answer")

    def test_answer_payload_contains_required_sections(self):
        decision = evaluate_safety("What is PillTime?", evidence_count=1, confidence=0.9)
        payload = build_answer_payload(
            question="What is PillTime?",
            draft_answer="PillTime is an online NHS pharmacy service.",
            citations=[Citation(source_id="faq_1", source_url="https://pilltime.co.uk/frequently-asked-questions")],
            decision=decision,
            confidence=0.9,
        )
        text = payload["text"]
        self.assertIn("Answer:", text)
        self.assertIn("Evidence:", text)
        self.assertIn("Limitations:", text)
        self.assertIn("Next Step:", text)
        self.assertEqual(payload["log"]["action"], "answer")


if __name__ == "__main__":
    unittest.main()