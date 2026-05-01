#!/usr/bin/env python3
"""Export stale KB review items to a simple question-answer PDF."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

PAGE_WIDTH = 595
PAGE_HEIGHT = 842
LEFT = 48
TOP = 60
BOTTOM = 48
FONT_SIZE = 11
LEADING = 14
WRAP_CHARS = 92


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export stale KB items to a Q&A PDF")
    parser.add_argument("--kb", required=True, help="KB JSONL path")
    parser.add_argument("--queue", required=True, help="Priority queue JSONL path")
    parser.add_argument("--output", required=True, help="Output PDF path")
    parser.add_argument("--limit", type=int, default=0, help="Optional item limit; 0 means all")
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def sanitize(text: str) -> str:
    if not text:
        return ""
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2022": "-",
        "\u00a0": " ",
        "庐": "",
        "鈥": "-",
        "檚": "'s",
        "檒": "'l",
        "攖": "t",
        "揷": "",
        "鈫": "->",
        "拢": "GBP ",
        "ou can": "You can",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def wrap_text(text: str, width: int = WRAP_CHARS) -> list[str]:
    words = sanitize(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        if len(trial) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def escape_pdf_text(text: str) -> str:
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def build_lines(kb_rows: dict[str, dict], queue_rows: list[dict], limit: int) -> list[str]:
    selected = queue_rows[:limit] if limit and limit > 0 else queue_rows
    lines: list[str] = ["Stale KB Review Export", ""]
    for idx, item in enumerate(selected, start=1):
        kb = kb_rows.get(item["id"], {})
        question = sanitize(kb.get("question", item["id"]))
        answer = sanitize(kb.get("answer", ""))
        lines.extend(wrap_text(f"Q{idx}. {question}"))
        answer_lines = wrap_text(f"A. {answer}")
        lines.extend(answer_lines)
        lines.append("")
    return lines


def paginate(lines: list[str]) -> list[list[str]]:
    usable_height = PAGE_HEIGHT - TOP - BOTTOM
    max_lines = usable_height // LEADING
    pages: list[list[str]] = []
    for i in range(0, len(lines), max_lines):
        pages.append(lines[i : i + max_lines])
    return pages or [[""]]


def page_stream(lines: list[str], page_no: int, total_pages: int) -> bytes:
    y = PAGE_HEIGHT - TOP
    commands = ["BT", f"/F1 {FONT_SIZE} Tf", f"1 0 0 1 {LEFT} {y} Tm"]
    first = True
    for line in lines:
        safe = escape_pdf_text(line)
        if first:
            commands.append(f"({safe}) Tj")
            first = False
        else:
            commands.append(f"0 -{LEADING} Td")
            commands.append(f"({safe}) Tj")
    commands.append(f"0 -{LEADING * 2} Td")
    commands.append(f"(Page {page_no} of {total_pages}) Tj")
    commands.append("ET")
    return "\n".join(commands).encode("latin-1", errors="ignore")


def build_pdf(pages: list[list[str]], output_path: Path) -> None:
    objects: list[bytes] = []

    def add_object(data: bytes) -> int:
        objects.append(data)
        return len(objects)

    font_id = add_object(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    content_ids: list[int] = []

    temp_page_defs: list[bytes] = []
    total_pages = len(pages)
    for idx, page_lines in enumerate(pages, start=1):
        stream = page_stream(page_lines, idx, total_pages)
        content = b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream"
        content_id = add_object(content)
        content_ids.append(content_id)
        temp_page_defs.append(content)
        page_ids.append(0)

    pages_id = add_object(b"PAGES_PLACEHOLDER")

    actual_page_ids: list[int] = []
    for content_id in content_ids:
        page_obj = (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        actual_page_ids.append(add_object(page_obj))

    kids = " ".join(f"{pid} 0 R" for pid in actual_page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(actual_page_ids)} >>".encode("ascii")
    catalog_id = add_object(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii"))

    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{i} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    output_path.write_bytes(pdf)



def main() -> int:
    args = parse_args()
    kb_rows = {row["id"]: row for row in load_jsonl(Path(args.kb))}
    queue_rows = load_jsonl(Path(args.queue))
    lines = build_lines(kb_rows, queue_rows, args.limit)
    pages = paginate(lines)
    output_path = Path(args.output)
    build_pdf(pages, output_path)
    print(f"Wrote PDF: {output_path}")
    print(f"Items: {len(queue_rows[:args.limit]) if args.limit else len(queue_rows)}")
    print(f"Pages: {len(pages)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
