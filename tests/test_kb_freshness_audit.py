import json
import shutil
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.freshness_audit import classify_record, tier_from_age


class FreshnessAuditTests(unittest.TestCase):
    def test_tier_boundaries(self):
        self.assertEqual(tier_from_age(0), "fresh")
        self.assertEqual(tier_from_age(90), "fresh")
        self.assertEqual(tier_from_age(91), "review_soon")
        self.assertEqual(tier_from_age(180), "review_soon")
        self.assertEqual(tier_from_age(181), "stale")
        self.assertEqual(tier_from_age(None), "unknown")

    def test_classify_unknown_when_no_timestamp(self):
        row = {"id": "x1", "source_type": "faq", "category": "About", "source_url": "https://example.com"}
        out = classify_record(row, datetime(2026, 3, 5, tzinfo=timezone.utc))
        self.assertEqual(out.freshness_tier, "unknown")
        self.assertIsNone(out.age_days)

    def test_cli_generates_outputs(self):
        td = ROOT / "tests" / "_tmp_freshness_audit"
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        kb_path = td / "kb.jsonl"
        report = td / "report.md"
        stale = td / "stale.jsonl"

        rows = [
            {
                "id": "faq:1",
                "source_type": "faq",
                "source_id": "faq1",
                "category": "About",
                "source_url": "https://pilltime.co.uk/a",
                "last_verified_or_modified": "2026-03-01T00:00:00Z",
            },
            {
                "id": "faq:2",
                "source_type": "faq",
                "source_id": "faq2",
                "category": "Delivery",
                "source_url": "https://pilltime.co.uk/b",
                "last_verified_or_modified": "2025-07-01T00:00:00Z",
            },
            {
                "id": "faq:3",
                "source_type": "faq",
                "source_id": "faq3",
                "category": "Delivery",
                "source_url": "https://pilltime.co.uk/c",
                "last_verified_or_modified": None,
            },
        ]
        kb_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "audit_kb_freshness.py"),
            "--kb",
            str(kb_path),
            "--report",
            str(report),
            "--stale-output",
            str(stale),
            "--run-date",
            "2026-03-05",
        ]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        self.assertIn("Wrote report", proc.stdout)
        self.assertTrue(report.exists())
        self.assertTrue(stale.exists())

        report_text = report.read_text(encoding="utf-8")
        self.assertIn("Tier Distribution", report_text)

        stale_lines = [x for x in stale.read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertGreaterEqual(len(stale_lines), 2)


if __name__ == "__main__":
    unittest.main()