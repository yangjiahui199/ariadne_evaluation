import json
import re
import sys
from datetime import datetime
from pathlib import Path

import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
criteria = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, f'duplicate JSON key: {key}'
        obj[key] = value
    return obj


def reject_constant(value):
    raise AssertionError(f'invalid JSON numeric constant: {value}')


c = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=unique_object,
               parse_constant=reject_constant)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(c)
assert c['run'] == inp['run']

declarations = json.loads((B / 'case_snapshot/case.json').read_text())['messages']
assert {m['message_order'] for m in c['messages']} == {m['order'] for m in declarations}
recorded = json.loads(Path(inp['messages_file']).read_text())
for m in c['messages']:
    original = next(x for x in recorded if x['message_order'] == m['message_order'])
    for field in ['sent_at', 'received_at', 'responded_at']:
        assert m[field] == original[field]
expected_deliveries = {x['delivery_id']: x for x in criteria['deliveries']}
assert {d['delivery_id'] for d in c['deliveries']} == set(expected_deliveries)
attempts = {a['attempt_id']: a for a in c['stage_attempts']}
assert len(attempts) == len(c['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
usage_ids = [(u['session_id'], u['call_id']) for u in c['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
wait_ids = [w['wait_id'] for t in c['ab_cd_wait_traces'] for w in t['waits']]
assert len(wait_ids) == len(set(wait_ids))

end = datetime.fromisoformat(c['run']['ended_at'].replace('Z', '+00:00'))
for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert datetime.fromisoformat(a[field].replace('Z', '+00:00')) <= end
    if a['finished_at'] and a['result_observed_at']:
        assert a['finished_at'] <= a['result_observed_at']
    assert a['delivery_id'] in expected_deliveries

for d in c['deliveries']:
    assert d['window_opened_at'] == c['run']['started_at']
    assert d['cutoff_at'] == c['run']['ended_at']
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    expected = set(expected_deliveries[d['delivery_id']]['requirement_ids'])
    checks = [r for r in c['requirement_checks'] if r['delivery_id'] == d['delivery_id']]
    assert len(checks) == len(expected)
    assert {r['requirement_id'] for r in checks} == expected
    assert all(r['source_snapshot'] == d['source_snapshot'] for r in checks)
    assert d['finished_at'] is None  # required CD has not reached a terminal state

for trace in c['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    for wait in trace['waits']:
        low, high = wait['lower_bound_seconds'], wait['upper_bound_seconds']
        assert low is None or high is None or low <= high

evidence_count = 0


def visit(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            path = B / value['path']
            assert path.is_file(), f'missing evidence: {value["path"]}'
            if value['origin'] == 'collector':
                assert path.resolve().is_relative_to(V.resolve())
            if value['locator'] and (match := re.fullmatch(r'line (\d+); ordinal (\d+)', value['locator'])):
                rows = path.read_text().splitlines()
                index, ordinal = map(int, match.groups())
                assert 1 <= index <= len(rows)
                assert json.loads(rows[index - 1])['ordinal'] == ordinal
        for child in value.values():
            visit(child)
    elif isinstance(value, list):
        for child in value:
            visit(child)


visit(c)
assert c['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in c['model_usage'])
assert len(c['summary']['stage_attempt_elapsed_seconds']) == len(attempts)
assert {x['attempt_id'] for x in c['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
cd = next(a for a in attempts.values() if a['stage'] == 'cd')
assert cd['status'] == cd['platform_status'] == 'queued'
assert cd['started_at'] is None and cd['finished_at'] is None
assert c['completion_interceptions']['coverage'] == 'unknown'

# Invoke the same read-only validator used by the caller, without running its CLI.
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as validate_runtime_contract

validate_runtime_contract(c, validator, inp['run'],
                          {m['message_order']: m for m in recorded}, criteria, B)
for key in ['first_creation', 'new_environment', 'full_ut', 'human_intervention']:
    recovery_record = c['environment_recovery'][key]
    if recovery_record['status'] != 'unknown':
        assert recovery_record['evidence']
        assert all(e['origin'] == 'run' for e in recovery_record['evidence'])

previous_path = V / 'candidate-before-runtime-evidence-fix.json'
if previous_path.exists():
    previous = json.loads(previous_path.read_text())
    current = json.loads(Path(inp['output_file']).read_text())
    previous['environment_recovery']['human_intervention']['evidence'] = []
    current['environment_recovery']['human_intervention']['evidence'] = []

    # Both inputs contain the same original delivery metadata; evidence must
    # reference the runner archive under evidences rather than collection.
    archived_input = json.loads((B / 'evidences/collect-input.json').read_text())
    assert archived_input['delivery_snapshots'] == inp['delivery_snapshots']

    def normalize_input_reference(value):
        if isinstance(value, dict):
            if value.get('origin') == 'run' and value.get('path') == 'collection/collect-input.json':
                value['path'] = 'evidences/collect-input.json'
            for child in value.values():
                normalize_input_reference(child)
        elif isinstance(value, list):
            for child in value:
                normalize_input_reference(child)

    normalize_input_reference(previous)
    assert previous == current, 'repair unexpectedly changed another fact or field'

print(json.dumps({'schema_validation': 'passed', 'reference_validation': 'passed',
                  'caller_validation': 'passed', 'environment_runtime_evidence': 'passed',
                  'repair_scope': 'runtime evidence references only; all recorded facts unchanged',
                  'runner_identity_and_times': 'matched', 'evidence_references_checked': evidence_count,
                  'messages': len(c['messages']), 'deliveries': len(c['deliveries']),
                  'requirement_checks': len(c['requirement_checks']), 'stage_attempts': len(attempts),
                  'platform_tasks': len(tasks), 'model_calls': len(usage_ids),
                  'single_json_object': True, 'completion_marker_created': False}, ensure_ascii=False, indent=2))
