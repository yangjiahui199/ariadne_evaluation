import hashlib
import json
from datetime import datetime
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
config = json.loads((BASE / 'collection/collect-input.json').read_text())
schema = json.loads((BASE / 'case_snapshot/evaluation/collected.schema.json').read_text())
scoring = json.loads((BASE / 'case_snapshot/evaluation/scoring.json').read_text())

def unique_pairs(pairs):
    data = {}
    for key, value in pairs:
        assert key not in data, 'Duplicate JSON key: ' + key
        data[key] = value
    return data

def no_constant(value):
    raise ValueError('Invalid JSON constant: ' + value)

data = json.loads(Path(config['output_file']).read_text(), object_pairs_hook=unique_pairs, parse_constant=no_constant)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
log = ['JSON parsed as one object; no duplicate keys or invalid numeric constants.', 'Draft 2020-12 schema and date-time formats validated.']
assert data['run'] == config['run']
original_messages = json.loads((BASE / 'evidences/messages.json').read_text())
for output, raw in zip(data['messages'], original_messages):
    for key in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert output[key] == raw[key]
assert len(data['messages']) == len(original_messages)
attempts = {x['attempt_id']: x for x in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(task_ids) == len(set(task_ids))
requirements = {(x['delivery_id'], x['requirement_id']) for x in data['requirement_checks']}
assert requirements == {(x['delivery_id'], y) for x in scoring['deliveries'] for y in x['requirement_ids']}
assert len(requirements) == len(data['requirement_checks'])
for d in data['deliveries']:
    spec = next(x for x in scoring['deliveries'] if x['delivery_id'] == d['delivery_id'])
    assert spec['deadline']['event'] == 'run_end'
    assert d['cutoff_at'] == data['run']['ended_at']
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current': assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    for x in data['requirement_checks']:
        if x['delivery_id'] == d['delivery_id']: assert x['source_snapshot'] == d['source_snapshot']
    assert d['source_snapshot'] == json.loads((HERE / 'snapshot-source.json').read_text())['snapshot_id']
    assert d['source_snapshot'] == json.loads((BASE / 'evidences/dev-flow/ci-tests/ci.json').read_text())['source_snapshot']
    assert datetime.fromisoformat(d['snapshot_at'].replace('Z', '+00:00')) <= datetime.fromisoformat(d['cutoff_at'].replace('Z', '+00:00'))
for t in data['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert (t['task_id'], t['stage']) == (a['task_id'], a['stage'])
    assert len(t['waits']) == len(set(x['wait_id'] for x in t['waits']))
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
for x in attempts.values():
    times = [x[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if x[k] is not None]
    parsed = [datetime.fromisoformat(v.replace('Z', '+00:00')) for v in times]
    assert parsed == sorted(parsed), x['attempt_id']
    assert all(v <= datetime.fromisoformat(data['run']['ended_at'].replace('Z', '+00:00')) for v in parsed)

evidence_count = 0
def check_evidence(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = Path(value['path'])
            assert not p.is_absolute(), value
            assert '..' not in p.parts, value
            assert (BASE / p).exists(), value
            if value['origin'] == 'run': assert p.parts[0] == 'evidences', value
            if value['origin'] == 'collector': assert p.parts[:2] == ('collection', 'verification')
            evidence_count += 1
        for item in value.values(): check_evidence(item)
    elif isinstance(value, list):
        for item in value: check_evidence(item)
check_evidence(data)
assert len(data['model_usage']) == len({(x['session_id'], x['call_id']) for x in data['model_usage']})
assert data['summary']['total_tokens'] == sum(x['input_tokens'] + x['output_tokens'] for x in data['model_usage'])
for d in data['deliveries']:
    assert d['finished_at'] is None or datetime.fromisoformat(d['finished_at'].replace('Z', '+00:00')) <= datetime.fromisoformat(d['cutoff_at'].replace('Z', '+00:00'))

original = BASE / config['delivery_snapshots'][0]['path']
isolated = HERE / 'snapshot-copy'
for p in original.rglob('*'):
    if p.is_file():
        copied = isolated / p.relative_to(original)
        assert hashlib.sha256(p.read_bytes()).digest() == hashlib.sha256(copied.read_bytes()).digest()
log += ['Run identity and message timestamps match runner evidence exactly.', 'Delivery, requirement, attempt, task and wait references validated; platform task IDs are unique.', 'Submission, terminal and observation timestamps ordered and within run cutoff.', f'All {evidence_count} evidence paths exist and use run-relative paths; collector evidence stays under collection/verification.', 'Source snapshot binding matches runtime candidate; copied delivery files match read-only archive.', 'Per-call token IDs unique and summary arithmetic validated.', 'Collector validation only; no scoring or completion marker generated.']
(HERE / 'collection-validation.log').write_text('\n'.join(log) + '\n')
print('\n'.join(log))
