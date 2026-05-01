#!/usr/bin/env python3
"""Build structured blacklist rules from the consolidated XLSX."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

XML_NS = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

HEADERS = [
    "Chemical Name",
    "Product Name",
    "Manufacturer",
    "Match Type",
    "Entry Level",
    "BNF Code",
    "Formulation Keyword",
    "Category",
    "Blacklist Reason",
    "Sources",
]


@dataclass
class BuildSummary:
    input_rows: int
    output_rows: int
    decision_counts: dict[str, int]
    entry_level_counts: dict[str, int]
    category_counts: dict[str, int]


def parse_args() -> argparse.Namespace:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    parser = argparse.ArgumentParser(description="Build structured blacklist rules JSONL")
    parser.add_argument(
        "--input",
        default="inputs/source_materials/blacklist-consolidated-2026-02-23.xlsx",
        help="Input XLSX path",
    )
    parser.add_argument(
        "--output",
        default=f"data/processed/blacklist_rules_v{today}.jsonl",
        help="Output JSONL path",
    )
    parser.add_argument(
        "--report",
        default=f"data/processed/blacklist_rules_report_v{today}.md",
        help="Output report path",
    )
    return parser.parse_args()


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text == "-":
        return None
    text = re.sub(r"\s+", " ", text)
    return text


def normalize(value: str | None) -> str | None:
    if not value:
        return None
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip() or None


def load_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    out: list[str] = []
    for si in root.findall("a:si", XML_NS):
        text = "".join(t.text or "" for t in si.findall(".//a:t", XML_NS))
        out.append(text)
    return out


def col_ref(cell_ref: str) -> str:
    return "".join(ch for ch in cell_ref if ch.isalpha())


def parse_sheet_rows(xlsx_path: Path) -> list[dict[str, str]]:
    with zipfile.ZipFile(xlsx_path) as zf:
        shared = load_shared_strings(zf)
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))

    rows: list[dict[str, str]] = []
    for row in sheet.findall(".//a:sheetData/a:row", XML_NS):
        out: dict[str, str] = {}
        for cell in row.findall("a:c", XML_NS):
            ref = cell.attrib.get("r", "")
            c = col_ref(ref)
            cell_type = cell.attrib.get("t")
            v = cell.find("a:v", XML_NS)
            raw = "" if v is None else (v.text or "")
            if cell_type == "s" and raw.isdigit():
                idx = int(raw)
                out[c] = shared[idx] if idx < len(shared) else ""
            else:
                out[c] = raw
        rows.append(out)
    return rows


def to_header_map(header_row: dict[str, str]) -> dict[str, str]:
    cols = sorted(header_row.keys(), key=lambda c: (len(c), c))
    mapping = {c: header_row[c].strip() for c in cols}
    missing = [h for h in HEADERS if h not in mapping.values()]
    if missing:
        raise ValueError(f"Missing expected header(s): {', '.join(missing)}")
    return mapping


def row_to_named_record(row: dict[str, str], mapping: dict[str, str]) -> dict[str, str]:
    rec: dict[str, str] = {}
    for col, name in mapping.items():
        rec[name] = row.get(col, "")
    return rec


def infer_decision(entry_level: str | None, category: str | None, reason: str | None) -> tuple[str, int]:
    entry = (entry_level or "").lower()
    cat = (category or "").lower()
    why = (reason or "").lower()

    if "compatible with special measures" in cat:
        return "Needs Review", 1
    if entry == "mca":
        return "Needs Review", 1
    if "moderate" in cat or "moderate" in why:
        return "Needs Review", 1

    return "Not Suitable", 2


def build_rule(record: dict[str, str], rule_number: int, row_number: int) -> dict[str, Any]:
    raw_chemical_name = record.get("Chemical Name")
    raw_product_name = record.get("Product Name")
    raw_manufacturer = record.get("Manufacturer")
    raw_formulation_keyword = record.get("Formulation Keyword")

    chemical_name = clean(raw_chemical_name)
    product_name = clean(raw_product_name)
    manufacturer = clean(raw_manufacturer)
    match_type = clean(record.get("Match Type")) or "UNKNOWN"
    entry_level = clean(record.get("Entry Level"))
    bnf_code = clean(record.get("BNF Code"))
    formulation_keyword = clean(raw_formulation_keyword)
    category = clean(record.get("Category"))
    reason = clean(record.get("Blacklist Reason"))
    sources = clean(record.get("Sources"))

    decision, priority = infer_decision(entry_level, category, reason)

    return {
        "rule_id": f"blr_{rule_number:05d}",
        "chemical_name": chemical_name,
        "product_name": product_name,
        "manufacturer": manufacturer,
        "match_type": match_type,
        "entry_level": entry_level,
        "bnf_code": bnf_code,
        "formulation_keyword": formulation_keyword,
        "category": category,
        "blacklist_reason": reason,
        "sources": sources,
        "decision": decision,
        "priority": priority,
        "raw_row_number": row_number,
        "raw_chemical_name": raw_chemical_name,
        "raw_product_name": raw_product_name,
        "raw_manufacturer": raw_manufacturer,
        "raw_formulation_keyword": raw_formulation_keyword,
        "normalized_chemical_name": normalize(chemical_name),
        "normalized_product_name": normalize(product_name),
        "normalized_manufacturer": normalize(manufacturer),
        "normalized_formulation_keyword": normalize(formulation_keyword),
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_report(path: Path, summary: BuildSummary, input_name: str, output_name: str) -> None:
    lines = [
        "# Blacklist Rules Build Report",
        "",
        f"- Input file: `{input_name}`",
        f"- Output file: `{output_name}`",
        f"- Input rows: **{summary.input_rows}**",
        f"- Output rows: **{summary.output_rows}**",
        "",
        "## Decisions",
        "",
    ]
    for key, value in sorted(summary.decision_counts.items()):
        lines.append(f"- `{key}`: {value}")

    lines.extend(["", "## Entry Levels", ""])
    for key, value in sorted(summary.entry_level_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"- `{key}`: {value}")

    lines.extend(["", "## Categories", ""])
    for key, value in sorted(summary.category_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:15]:
        lines.append(f"- `{key}`: {value}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)
    report_path = Path(args.report)

    sheet_rows = parse_sheet_rows(input_path)
    if not sheet_rows:
        raise ValueError("No rows found in sheet1")

    mapping = to_header_map(sheet_rows[0])

    rules: list[dict[str, Any]] = []
    for idx, raw_row in enumerate(sheet_rows[1:], start=2):
        named = row_to_named_record(raw_row, mapping)
        if not any(clean(named.get(h)) for h in HEADERS):
            continue
        rule = build_rule(named, rule_number=len(rules) + 1, row_number=idx)
        rules.append(rule)

    write_jsonl(output_path, rules)

    decision_counts = Counter(r["decision"] for r in rules)
    entry_level_counts = Counter((r["entry_level"] or "UNKNOWN") for r in rules)
    category_counts = Counter((r["category"] or "UNKNOWN") for r in rules)

    summary = BuildSummary(
        input_rows=max(0, len(sheet_rows) - 1),
        output_rows=len(rules),
        decision_counts=dict(decision_counts),
        entry_level_counts=dict(entry_level_counts),
        category_counts=dict(category_counts),
    )
    write_report(report_path, summary, input_path.as_posix(), output_path.as_posix())

    print(f"Wrote rules JSONL: {output_path}")
    print(f"Wrote report: {report_path}")
    print(f"Rows in: {summary.input_rows} | Rows out: {summary.output_rows}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
