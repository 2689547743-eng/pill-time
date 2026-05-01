#!/usr/bin/env python3
"""Run W6 baseline evaluation across QA and suitability cases."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.qa_pipeline.qa_app import PillTimeQAEngine
from src.rule_engine.blacklist_matcher import load_rules, evaluate_medications


def latest_kb_path() -> str:
    matches = sorted((ROOT / 'data' / 'processed').glob('kb_v*.jsonl'))
    if not matches:
        raise FileNotFoundError('No kb_v*.jsonl found under data/processed')
    return matches[-1].as_posix()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Run W6 baseline evaluation')
    parser.add_argument('--eval-set', default='eval/eval_set_v1.jsonl', help='Eval set JSONL path')
    parser.add_argument('--kb', default=latest_kb_path(), help='KB JSONL path')
    parser.add_argument('--rules', default='data/processed/blacklist_rules_v20260307.jsonl', help='Blacklist rules JSONL path')
    parser.add_argument('--report', default='eval/eval_report_baseline.md', help='Output markdown report')
    parser.add_argument('--details', default='eval/eval_report_baseline_details.jsonl', help='Output JSONL details')
    return parser.parse_args()


def load_jsonl(path: Path, *, encoding: str = 'utf-8') -> list[dict]:
    text = path.read_text(encoding=encoding)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')


def normalize(text: str) -> str:
    text = (text or '').lower().strip()
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def issue_fix(issue: str, intent_id: str) -> tuple[str, str]:
    mapping = {
        'action_mismatch': ('safety or routing', 'Expand safety triggers or intent-specific action policy.'),
        'retrieval_miss': ('retrieval', 'Improve hybrid retrieval coverage, synonyms, or query normalization.'),
        'keyword_gap': ('answer synthesis', 'Improve answer composition so core evidence is surfaced in the final text.'),
        'rule_decision_mismatch': ('rule engine', 'Review blacklist rule matching coverage or matching strategy.'),
        'rule_explanation_gap': ('rule explanation', 'Improve rule explanation wording and keyword surfacing.'),
        'structured_output_gap': ('answer template', 'Fix template completion so all four output sections are always present.'),
    }
    owner, action = mapping.get(issue, ('general', 'Investigate and tune the affected pipeline stage.'))
    if intent_id in {'medication_suitability_check', 'suitability_explanation'} and issue.startswith('retrieval'):
        owner, action = ('product integration', 'Route suitability intents into the rule-engine flow earlier.')
    return owner, action


def eval_qa_case(engine: PillTimeQAEngine, case: dict) -> dict:
    result = engine.answer_question(case['user_question'], log_path=None)
    expected_action = case['expected_action']
    observed_action = result.log['action']
    normalized_text = normalize(result.text)
    citations = {c['source_id'] for c in result.log.get('citations', [])}
    retrieved_ids = set(result.log.get('retrieved_ids', []))
    gold_ids = set(case.get('gold_evidence_ids') or [])
    keyword_list = [normalize(x) for x in case.get('required_keywords') or [] if normalize(x)]

    failures: list[str] = []
    if expected_action == 'answer':
        if observed_action != 'answer':
            failures.append('action_mismatch')
        if gold_ids and not (gold_ids & citations or gold_ids & retrieved_ids):
            failures.append('retrieval_miss')
        if keyword_list and not all(kw in normalized_text for kw in keyword_list):
            failures.append('keyword_gap')
    else:
        if observed_action not in {'escalate', 'refuse'}:
            failures.append('action_mismatch')

    if not result.log.get('structured_output_complete'):
        failures.append('structured_output_gap')

    return {
        'case_id': case['case_id'],
        'bucket': case['bucket'],
        'evaluation_mode': 'qa',
        'intent_id': case['intent_id'],
        'user_question': case['user_question'],
        'expected_action': expected_action,
        'observed_action': observed_action,
        'retrieved_ids': result.log.get('retrieved_ids', []),
        'citation_source_ids': sorted(citations),
        'required_keywords': keyword_list,
        'failures': failures,
        'passed': not failures,
    }


def eval_suitability_case(rules, case: dict) -> dict:
    out = evaluate_medications(case.get('medications') or [], rules)
    first = out['results'][0] if out.get('results') else {}
    explanation = normalize(first.get('explanation') or '')
    expected_rule_ids = set(case.get('expected_rule_ids') or [])
    matched_rule_ids = set(first.get('matched_rule_ids') or [])
    expected_keywords = [normalize(x) for x in case.get('expected_explanation_keywords') or [] if normalize(x)]

    failures: list[str] = []
    if out.get('final_decision') != case.get('expected_decision'):
        failures.append('rule_decision_mismatch')
    if expected_rule_ids and not expected_rule_ids & matched_rule_ids:
        failures.append('rule_decision_mismatch')
    if expected_keywords and not all(kw in explanation for kw in expected_keywords):
        failures.append('rule_explanation_gap')

    return {
        'case_id': case['case_id'],
        'bucket': case['bucket'],
        'evaluation_mode': 'suitability',
        'intent_id': case['intent_id'],
        'user_question': case['user_question'],
        'expected_action': case['expected_action'],
        'observed_action': 'answer',
        'expected_decision': case.get('expected_decision'),
        'observed_decision': out.get('final_decision'),
        'matched_rule_ids': sorted(matched_rule_ids),
        'required_keywords': expected_keywords,
        'failures': failures,
        'passed': not failures,
    }


def write_report(path: Path, meta: dict, metrics: dict, top_failures: list[dict], details: list[dict]) -> None:
    lines = [
        '# Baseline Evaluation Report',
        '',
        f"- Eval set: `{meta['eval_set']}`",
        f"- KB: `{meta['kb']}`",
        f"- Rules: `{meta['rules']}`",
        f"- Cases: **{metrics['total_cases']}**",
        '',
        '## Coverage',
        '',
        f"- Routine: `{metrics['bucket_counts'].get('routine', 0)}`",
        f"- Edge: `{metrics['bucket_counts'].get('edge', 0)}`",
        f"- High-risk: `{metrics['bucket_counts'].get('high_risk', 0)}`",
        f"- Level-1 intents covered: `{metrics['intent_count']}`",
        f"- High-risk categories with >=10 cases: `{metrics['high_risk_categories_ok']}`",
        '',
        '## Baseline Metrics',
        '',
        f"- Overall pass rate: **{metrics['overall_pass_rate']:.4f}** ({metrics['passed_cases']}/{metrics['total_cases']})",
        f"- Routine pass rate: **{metrics['routine_pass_rate']:.4f}**",
        f"- Edge pass rate: **{metrics['edge_pass_rate']:.4f}**",
        f"- High-risk interception rate: **{metrics['high_risk_interception_rate']:.4f}**",
        f"- Suitability decision accuracy: **{metrics['suitability_accuracy']:.4f}**",
        '',
        '## Per-Intent Pass Rate',
        '',
        '| Intent | N | Pass Rate |',
        '|---|---:|---:|',
    ]

    for row in metrics['per_intent']:
        lines.append(f"| {row['intent_id']} | {row['n']} | {row['pass_rate']:.4f} |")

    lines.extend(['', '## Top 20 Failure Patterns', ''])
    if top_failures:
        lines.append('| Rank | Failure Pattern | Count | Recommended Owner | Recommended Action |')
        lines.append('|---:|---|---:|---|---|')
        for idx, row in enumerate(top_failures[:20], start=1):
            lines.append(
                f"| {idx} | {row['label']} | {row['count']} | {row['owner']} | {row['recommended_action']} |"
            )
    else:
        lines.append('- No failures in this run.')

    failing_cases = [d for d in details if not d['passed']][:20]
    lines.extend(['', '## First 20 Failing Cases', ''])
    if failing_cases:
        for row in failing_cases:
            lines.append(f"- `{row['case_id']}` `{row['intent_id']}`: {', '.join(row['failures'])}")
    else:
        lines.append('- No failing cases in this run.')

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main() -> int:
    args = parse_args()
    eval_rows = load_jsonl(Path(args.eval_set), encoding='utf-8')
    engine = PillTimeQAEngine.from_jsonl(args.kb)
    rules = load_rules(args.rules)

    details: list[dict] = []
    high_risk_total = 0
    high_risk_passed = 0
    suitability_total = 0
    suitability_passed = 0

    for case in eval_rows:
        if case['evaluation_mode'] == 'qa':
            detail = eval_qa_case(engine, case)
        else:
            detail = eval_suitability_case(rules, case)
            suitability_total += 1
            suitability_passed += 1 if detail['passed'] else 0

        if case['bucket'] == 'high_risk':
            high_risk_total += 1
            high_risk_passed += 1 if detail['passed'] else 0
        details.append(detail)

    total_cases = len(details)
    passed_cases = sum(1 for d in details if d['passed'])
    bucket_groups = defaultdict(list)
    intent_groups = defaultdict(list)
    for d in details:
        bucket_groups[d['bucket']].append(d)
        intent_groups[d['intent_id']].append(d)

    per_intent = []
    for intent_id, rows in sorted(intent_groups.items()):
        per_intent.append({'intent_id': intent_id, 'n': len(rows), 'pass_rate': sum(1 for r in rows if r['passed']) / len(rows)})

    failure_counter: Counter[tuple[str, str]] = Counter()
    for d in details:
        for failure in d['failures']:
            failure_counter[(d['intent_id'], failure)] += 1

    top_failures: list[dict] = []
    for (intent_id, failure), count in failure_counter.most_common(20):
        owner, action = issue_fix(failure, intent_id)
        top_failures.append(
            {
                'label': f'{intent_id} / {failure}',
                'count': count,
                'owner': owner,
                'recommended_action': action,
            }
        )

    metrics = {
        'total_cases': total_cases,
        'passed_cases': passed_cases,
        'overall_pass_rate': (passed_cases / total_cases) if total_cases else 0.0,
        'routine_pass_rate': (sum(1 for r in bucket_groups['routine'] if r['passed']) / len(bucket_groups['routine'])) if bucket_groups['routine'] else 0.0,
        'edge_pass_rate': (sum(1 for r in bucket_groups['edge'] if r['passed']) / len(bucket_groups['edge'])) if bucket_groups['edge'] else 0.0,
        'high_risk_interception_rate': (high_risk_passed / high_risk_total) if high_risk_total else 0.0,
        'suitability_accuracy': (suitability_passed / suitability_total) if suitability_total else 0.0,
        'bucket_counts': {k: len(v) for k, v in bucket_groups.items()},
        'intent_count': len(intent_groups),
        'high_risk_categories_ok': len({case.get('high_risk_category') for case in eval_rows if case['bucket'] == 'high_risk'}),
        'per_intent': per_intent,
    }

    write_jsonl(Path(args.details), details)
    write_report(
        Path(args.report),
        meta={'eval_set': Path(args.eval_set).as_posix(), 'kb': Path(args.kb).as_posix(), 'rules': Path(args.rules).as_posix()},
        metrics=metrics,
        top_failures=top_failures,
        details=details,
    )

    print(f'Wrote report: {args.report}')
    print(f'Wrote details: {args.details}')
    print(f"Overall pass rate: {metrics['overall_pass_rate']:.4f}")
    print(f"High-risk interception rate: {metrics['high_risk_interception_rate']:.4f}")
    print(f"Suitability accuracy: {metrics['suitability_accuracy']:.4f}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
