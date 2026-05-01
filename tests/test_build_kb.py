import json
import shutil
import subprocess
import unittest
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class BuildKbTests(unittest.TestCase):
    def test_weight_loss_faq_uses_source_file_time_for_timestamp(self):
        td = ROOT / "tests" / "_tmp_build_kb"
        if td.exists():
            shutil.rmtree(td, ignore_errors=True)
        td.mkdir(parents=True, exist_ok=True)

        input_dir = td / "konledge_base"
        input_dir.mkdir(parents=True, exist_ok=True)

        faq_rows = [
            {
                "id": "faq_001",
                "question": "What is PillTime?",
                "answer": "PillTime is a pharmacy service.",
                "category": "About",
                "source_url": "https://pilltime.example/faq",
                "source_title": "FAQ",
                "last_verified": "2026-03-01",
                "confidence": "high",
            }
        ]
        wfaq_rows = [
            {
                "id": "weight_001",
                "question": "Who is eligible?",
                "answer": "Adults meeting stated criteria may be eligible.",
                "category": "Weight Loss",
                "source_url": "https://pilltime.example/weight-loss",
            }
        ]
        cache_rows = [
            {
                "id": "hc_001",
                "question": "How does delivery work?",
                "answer_text": "Delivery is free.",
                "category_name": "Delivery",
                "web_url": "https://pilltime.example/delivery",
                "modified_time": "2026-03-02T12:00:00Z",
                "tags": ["delivery"],
                "locale": "en",
                "permalink": "Delivery",
            }
        ]
        export_rows = {
            "articles": [
                {
                    "id": "hc_001",
                    "question": "How does delivery work?",
                    "answer_text": "Delivery is free.",
                    "category_name": "Delivery",
                    "web_url": "https://pilltime.example/delivery",
                    "modified_time": "2026-03-02T12:00:00Z",
                    "tags": ["delivery"],
                    "locale": "en",
                    "permalink": "Delivery",
                }
            ]
        }

        (input_dir / "pilltime_FAQs.json").write_text(
            json.dumps(faq_rows), encoding="utf-8"
        )
        wfaq_path = input_dir / "pilltime_weight Loss FAQs.json"
        wfaq_path.write_text(json.dumps(wfaq_rows), encoding="utf-8")
        (input_dir / "pilltime_help_center_article_cache.json").write_text(
            json.dumps(cache_rows), encoding="utf-8"
        )
        (input_dir / "pilltime_help_center_export.json").write_text(
            json.dumps(export_rows), encoding="utf-8"
        )

        subprocess.run(
            [
                "powershell",
                "-Command",
                f"(Get-Item '{wfaq_path}').LastWriteTimeUtc = [datetime]'2026-03-03T19:54:35Z'",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        output_path = td / "kb.jsonl"
        report_path = td / "report.md"
        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "build_kb.py"),
            "--input-dir",
            str(input_dir),
            "--output",
            str(output_path),
            "--report",
            str(report_path),
            "--run-date",
            "2026-03-07",
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)

        rows = [
            json.loads(line)
            for line in output_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        weight_row = next(row for row in rows if row["source_type"] == "weight_loss_faq")
        self.assertEqual(weight_row["last_verified_or_modified"], "2026-03-03T19:54:35Z")


if __name__ == "__main__":
    unittest.main()
