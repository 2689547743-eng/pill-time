import json
import subprocess
import unittest
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.retriever import SimpleRetriever
from src.qa_pipeline.reranker import SimpleReranker


class RetrievalEvalTests(unittest.TestCase):
    def test_retriever_returns_expected_doc(self):
        docs = [
            {"id": "d1", "question": "What is metformin?", "answer": "Metformin is used for diabetes.", "category": "faq", "source_type": "faq"},
            {"id": "d2", "question": "How does delivery work?", "answer": "Free delivery is available.", "category": "faq", "source_type": "faq"},
        ]
        r = SimpleRetriever(docs)
        out = r.retrieve("metformin diabetes", top_k=2)
        self.assertGreaterEqual(len(out), 1)
        self.assertEqual(out[0].id, "d1")

    def test_retriever_uses_paragraph_granularity_without_losing_evidence_id(self):
        docs = [
            {
                "id": "d1",
                "question": "How does delivery tracking work?",
                "answer": "Orders are shipped weekly. Use the tracking link in your dispatch email to follow the parcel. Contact support if the tracking link fails.",
                "category": "Delivery",
                "source_type": "help_center",
            },
            {
                "id": "d2",
                "question": "How do repeats work?",
                "answer": "We contact your GP for repeat prescriptions.",
                "category": "Repeats",
                "source_type": "help_center",
            },
        ]
        out = SimpleRetriever(docs).retrieve("tracking link for parcel", top_k=2)
        self.assertEqual(out[0].id, "d1")
        self.assertIn(out[0].granularity, {"document", "paragraph"})

    def test_reranker_keeps_phrase_match_high(self):
        docs = [
            {"id": "d1", "question": "What is metformin", "answer": "info", "category": "faq", "source_type": "faq"},
            {"id": "d2", "question": "General medication", "answer": "metformin appears in text", "category": "faq", "source_type": "faq"},
        ]
        retriever = SimpleRetriever(docs)
        candidates = retriever.retrieve("what is metformin", top_k=2)
        reranked = SimpleReranker().rerank("what is metformin", candidates, top_k=2)
        self.assertEqual(reranked[0].id, "d1")

    def test_cli_eval_generates_outputs_with_latency_and_failure_pool(self):
        td_path = ROOT / "tests" / "_tmp_retrieval_eval"
        if td_path.exists():
            shutil.rmtree(td_path, ignore_errors=True)
        td_path.mkdir(parents=True, exist_ok=True)

        kb = td_path / "kb.jsonl"
        eval_set = td_path / "eval.jsonl"
        report = td_path / "report.md"
        fails = td_path / "failures.jsonl"

        kb_rows = [
            {"id": "faq:1", "question": "What is PillTime?", "answer": "PillTime is a pharmacy service.", "category": "About", "source_type": "faq"},
            {"id": "faq:2", "question": "How does delivery work?", "answer": "Delivery is free and tracked.", "category": "Delivery", "source_type": "faq"},
            {"id": "faq:3", "question": "How do repeats work?", "answer": "We request repeats from your GP.", "category": "Repeats", "source_type": "faq"},
        ]
        eval_rows = [
            {"query_id": f"q{i}", "user_question": row["question"], "gold_evidence_ids": [row["id"]], "intent": row["source_type"]}
            for i, row in enumerate(kb_rows, start=1)
        ]

        kb.write_text("\n".join(json.dumps(r) for r in kb_rows) + "\n", encoding="utf-8")
        eval_set.write_text("\n".join(json.dumps(r) for r in eval_rows) + "\n", encoding="utf-8")

        python_bin = sys.executable
        cmd = [
            python_bin,
            str(ROOT / "scripts" / "run_retrieval_eval.py"),
            "--kb",
            str(kb),
            "--eval-set",
            str(eval_set),
            "--report",
            str(report),
            "--failures",
            str(fails),
            "--ks",
            "5,8,10",
        ]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn("Wrote report", proc.stdout)
        self.assertIn("Latency P95", proc.stdout)
        self.assertTrue(report.exists())
        self.assertTrue(fails.exists())
        report_text = report.read_text(encoding="utf-8")
        self.assertIn("Recall@K", report_text)
        self.assertIn("## Latency", report_text)
        failure_rows = [line for line in fails.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertGreaterEqual(len(failure_rows), 3)


if __name__ == "__main__":
    unittest.main()
