import datetime
import hashlib
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
P = Path(I['output_file'])

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result

data = json.loads(P.read_text(), object_pairs_hook=unique_object, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == I['run']

def dt(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))

messages = {m['message_order']: m for m in data['messages']}
deliveries = {d['delivery_id']: d for d in data['deliveries']}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(messages) == len(data['messages']) == 9
assert len(deliveries) == len(data['deliveries']) == 7
assert len(attempts) == len(data['stage_attempts']) == 33
assert [m['message_order'] for m in data['messages']] == list(range(1, 10))
for order in range(2, 10):
    assert dt(messages[order - 1]['turn_ended_at']) <= dt(messages[order]['sent_at'])
for delivery in deliveries.values():
    assert dt(delivery['window_opened_at']) <= dt(delivery['cutoff_at']) <= dt(I['run']['ended_at'])
    if delivery['finished_at']:
        assert dt(delivery['window_opened_at']) <= dt(delivery['finished_at']) <= dt(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        a = attempts[ref['attempt_id']]
        assert ref['use'] == 'current' and ref['reused_at'] is None
        assert a['delivery_id'] == delivery['delivery_id']
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    if a['stage'] != 'ab.baseline_compile':
        assert a['source_snapshot'] == deliveries[a['delivery_id']]['source_snapshot']
    for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        if a[key]:
            assert dt(I['run']['started_at']) <= dt(a[key]) <= dt(deliveries[a['delivery_id']]['cutoff_at'])
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        assert wait['started_at'] is None and wait['finished_at'] is None
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
for check in data['requirement_checks']:
    assert check['delivery_id'] in deliveries
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage']) == 432
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']

paths = set()
session_lines = {}
refs = 0

def evidence_walk(value):
    global refs
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            path = Path(value['path'])
            assert not path.is_absolute(), 'Evidence path must be relative to this run'
            assert '..' not in path.parts
            resolved = B / path
            assert resolved.is_file(), 'Missing evidence: ' + value['path']
            if value['origin'] == 'collector':
                assert str(path).startswith('collection/verification/')
            elif value['origin'] == 'run':
                assert str(path).startswith('evidences/'), 'Non-runtime evidence marked as runtime: ' + value['path']
            paths.add(value['path'])
            refs += 1
            if value['locator'] and path.suffix == '.jsonl' and re.match(r'line (\d+); ordinal (\d+)$', value['locator']):
                if path not in session_lines:
                    session_lines[path] = [json.loads(line) for line in resolved.read_text().splitlines()]
                line, ordinal = map(int, re.match(r'line (\d+); ordinal (\d+)$', value['locator']).groups())
                assert session_lines[path][line - 1]['ordinal'] == ordinal
        else:
            for val in value.values():
                evidence_walk(val)
    elif isinstance(value, list):
        for val in value:
            evidence_walk(val)

evidence_walk(data)
for snap in I['delivery_snapshots']:
    manifest = json.loads((V / (snap['delivery_id'] + '-manifest.json')).read_text())
    for entry in manifest['entries']:
        original = B / snap['path'] / entry['path']
        isolated = V / 'copies' / snap['delivery_id'] / entry['path']
        assert hashlib.sha256(original.read_bytes()).hexdigest() == entry['sha256']
        assert original.read_bytes() == isolated.read_bytes()

report = {'output_file': str(P.relative_to(B)), 'schema_valid': True, 'duplicate_keys': False,
    'id_references_and_times_valid': True, 'original_snapshots_match_isolated_copies': True,
    'evidence_references_checked': refs, 'distinct_evidence_files': len(paths),
    'messages': len(messages), 'deliveries': len(deliveries), 'stage_attempts': len(attempts),
    'requirement_checks': len(data['requirement_checks']), 'usage_records': len(data['model_usage']),
    'completion_coverage': data['completion_interceptions']['coverage'],
    'limitations_recorded': len(data['limitations'])}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
