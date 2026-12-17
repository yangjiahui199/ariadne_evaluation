import datetime as dt
import json
import re
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / 'collection/verification'
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())


def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('Duplicate key: ' + k)
        result[k] = v
    return result


obj = json.loads(Path(INPUT['output_file']).read_text(), object_pairs_hook=unique_pairs)
schema = json.loads((ROOT / 'case_snapshot/evaluation/collected.schema.json').read_text())
errors = sorted(jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).iter_errors(obj), key=lambda e: str(e.path))
assert not errors, '\n'.join(str(e) for e in errors)
assert obj['run'] == INPUT['run']
messages = json.loads((ROOT / 'evidences/messages.json').read_text())
for m in obj['messages']:
    raw = next(x for x in messages if x['message_order'] == m['message_order'])
    for k in ['sent_at', 'received_at', 'responded_at']:
        assert m[k] == raw[k]
criteria = json.loads((ROOT / 'case_snapshot/evaluation/scoring.json').read_text())
expected_ids = {d['delivery_id'] for d in criteria['deliveries']}
assert {d['delivery_id'] for d in obj['deliveries']} == expected_ids
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
task_ids = [a['task_id'] for a in obj['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids))
cutoff = dt.datetime.fromisoformat(obj['run']['ended_at'].replace('Z', '+00:00'))


def when(value):
    return None if value is None else dt.datetime.fromisoformat(value.replace('Z', '+00:00'))


for a in obj['stage_attempts']:
    assert a['delivery_id'] in expected_ids
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        value = when(a[key])
        assert value is None or value <= cutoff, (a['attempt_id'], key)
    if a['started_at'] and a['finished_at']:
        assert when(a['started_at']) <= when(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert when(a['finished_at']) <= when(a['result_observed_at'])
    if a['task_id']:
        assert a['status'] == a['platform_status'] == 'queued'
        assert all(a[x] is None for x in ['artifact_id', 'deployment_id', 'started_at', 'finished_at', 'result_observed_at'])
for d in obj['deliveries']:
    assert d['cutoff_at'] == obj['run']['ended_at']
    assert d['window_opened_at'] == obj['run']['started_at']
    assert when(d['snapshot_at']) <= cutoff
    assert d['finished_at'] is None
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for declared in criteria['deliveries']:
    checks = [c for c in obj['requirement_checks'] if c['delivery_id'] == declared['delivery_id']]
    assert sorted(c['requirement_id'] for c in checks) == sorted(declared['requirement_ids'])
    assert all(c['source_snapshot'] == obj['deliveries'][0]['source_snapshot'] for c in checks)
assert len({(u['session_id'], u['call_id']) for u in obj['model_usage']}) == len(obj['model_usage'])
assert sum(u['input_tokens'] + u['output_tokens'] for u in obj['model_usage']) == obj['summary']['total_tokens']
assert obj['summary']['total_tokens'] == 3930065
assert obj['summary']['platform_wait_seconds'] == 100.062
assert obj['ab_cd_wait_traces'] == []
assert obj['completion_interceptions']['coverage'] == 'unknown'

evidence_count = 0


def inspect(node):
    global evidence_count
    if isinstance(node, dict):
        if all(k in node for k in ['path', 'locator', 'origin', 'note']):
            evidence_count += 1
            path = Path(node['path'])
            assert not path.is_absolute(), node
            target = ROOT / path
            assert target.is_file(), node
            if node['origin'] == 'collector':
                assert str(path).startswith('collection/verification/'), node
            if node['origin'] == 'run':
                source_roots = [(ROOT / source['path']).resolve() for source in INPUT['sources']]
                assert any(target.resolve() == source or source in target.resolve().parents for source in source_roots), ('Non-runtime evidence marked as runtime', node)
            if str(path) == INPUT['sessions'][0]['path']:
                m = re.match(r'line (\d+); ordinal (\d+)', node['locator'])
                assert m
                line, ordinal = map(int, m.groups())
                rows = (ROOT / path).read_text().splitlines()
                assert 1 <= line <= len(rows)
                assert json.loads(rows[line - 1])['ordinal'] == ordinal
        for value in node.values():
            inspect(value)
    elif isinstance(node, list):
        for value in node:
            inspect(value)


inspect(obj)
report = {
    'origin': 'collector', 'output_file': str(Path(INPUT['output_file']).relative_to(ROOT)),
    'schema': 'case_snapshot/evaluation/collected.schema.json',
    'schema_validation': 'passed', 'duplicate_keys': 'absent',
    'run_and_message_identity': 'passed', 'id_and_stage_refs': 'passed',
    'time_associations': 'passed', 'evidence_paths_and_session_locators': 'passed',
    'runtime_evidence_within_declared_sources': 'passed',
    'checked_evidence_references': evidence_count, 'summary_recomputation': 'passed',
}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
