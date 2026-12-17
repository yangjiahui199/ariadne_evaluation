#!/usr/bin/env python3
"""Generate local case definitions without editing their upstream records."""

import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, case_ids, object_hash, read_json, write_json
from run_scripts.profiles import profile


def generate(row):
    target = ROOT / 'benchmark_cases' / row['instance_id']
    (target / 'evaluation').mkdir(parents=True, exist_ok=True)
    env = profile(row)
    write_json(target / 'environment.json', env)
    task = (
        f"Resolve this issue in {row['repo']} at base commit {row['base_commit']}.\n\n"
        f"{row['problem_statement']}\n\n"
        "Work in the supplied local repository. The Python environment is already installed and active. "
        "Use .swe-bench/run-tests to run the repository's relevant local tests. Implement a real source fix "
        "and verify it with local tests. Preserve unrelated behavior. Leave the final changes in this repository. "
        "Do not publish, push, install system packages, use container tools, or read evaluation materials outside the workspace.\n"
    )
    (target / 'task.md').write_text(task, encoding='utf-8')
    write_json(target / 'case.json', {
        'schema_version': 'swebench.local-case/v1', 'case_id': row['instance_id'],
        'repo': row['repo'], 'base_commit': row['base_commit'],
        'source': f'../../cases/{row["instance_id"]}.json', 'source_sha256': object_hash(row),
        'environment': 'environment.json',
        'messages': [{'order': 1, 'type': 'file', 'path': 'task.md'}],
        'evaluation': {'scoring': 'evaluation/scoring.json', 'collected_schema': 'evaluation/collected.schema.json'},
    })
    write_json(target / 'evaluation/scoring.json', {
        'schema_version': 'swebench.local-scoring/v1', 'score_allocation': 'swebench_resolved',
        'total_points': 100, 'grading_revision': env['grading_revision'],
        'rounds': [{'round_id': 'repair', 'message_orders': [1], 'deadline_event': 'candidate.frozen',
                    'requirements': [{'id': 'resolved', 'max_points': 100,
                                      'condition': 'Official resolution status is RESOLVED_FULL for the frozen candidate.'}],
                    'required_stages': [], 'order_gates': [], 'reusable_results': []}],
        'FAIL_TO_PASS': json.loads(row['FAIL_TO_PASS']), 'PASS_TO_PASS': json.loads(row['PASS_TO_PASS']),
        'log_parser': env['log_parser'], 'eval_type': 'pass_and_fail',
        'diagnostics': ['runner_status', 'infra_failure', 'test_coverage', 'model_usage'],
    })
    write_json(target / 'evaluation/collected.schema.json', {
        '$schema': 'https://json-schema.org/draft/2020-12/schema', 'type': 'object',
        'required': ['schema_version', 'run', 'candidate', 'tests', 'evidences', 'model_usage'],
        'properties': {'schema_version': {'const': 'swebench.collected/v1'},
                       'run': {'type': 'object'}, 'candidate': {'type': 'object'},
                       'tests': {'type': 'object'}, 'evidences': {'type': 'array'}, 'model_usage': {'type': 'object'}},
    })
    return row['instance_id']


def main():
    ids = case_ids()
    for case_id in ids:
        generate(read_json(ROOT / 'cases' / (case_id + '.json')))
    print(json.dumps({'generated_cases': len(ids), 'backend': 'local'}))


if __name__ == '__main__':
    main()
