from pathlib import Path
from datetime import datetime
import json
import math
import jsonschema

here = Path(__file__).resolve().parent
entry = json.loads((here.parent / 'collect-input.json').read_text())
base = Path(entry['run_dir'])


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, f'duplicate key: {k}'
        result[k] = v
    return result


def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


obj = json.loads(Path(entry['output_file']).read_text(), object_pairs_hook=unique_object,
                 parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((Path(entry['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
assert obj['run'] == entry['run']
raw_messages = json.loads(Path(entry['messages_file']).read_text())
assert len(raw_messages) == len(obj['messages'])
for m, raw in zip(obj['messages'], raw_messages):
    for field in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert m[field] == raw[field]

scoring = json.loads((Path(entry['case_root']) / 'evaluation/scoring.json').read_text())
deliveries = {d['delivery_id']: d for d in obj['deliveries']}
assert len(deliveries) == len(obj['deliveries']) == len(scoring['deliveries'])
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks)) == 6

for declared in scoring['deliveries']:
    d = deliveries[declared['delivery_id']]
    assert d['window_opened_at'] == entry['run']['started_at']
    assert d['cutoff_at'] == entry['run']['ended_at']
    assert dt(d['started_at']) <= dt(d['finished_at']) <= dt(d['cutoff_at'])
    assert dt(d['window_opened_at']) <= dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    ids = [r['attempt_id'] for r in d['stage_refs']]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(attempts)
    for r in d['stage_refs']:
        a = attempts[r['attempt_id']]
        assert r['use'] == 'current' and r['reused_at'] is None
        assert a['delivery_id'] == d['delivery_id']
    checks = [c for c in obj['requirement_checks'] if c['delivery_id'] == d['delivery_id']]
    assert {c['requirement_id'] for c in checks} == set(declared['requirement_ids'])
    assert len(checks) == len(declared['requirement_ids'])
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in checks)

for a in attempts.values():
    bounds = [dt(a[field]) for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[field]]
    assert bounds == sorted(bounds), a['attempt_id']
    assert all(dt(entry['run']['started_at']) <= t <= dt(entry['run']['ended_at']) for t in bounds)
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'

candidate_compile = next(a for a in attempts.values() if a['stage'] == 'ci.compile' and a['task_id'])
deployment = next(a for a in attempts.values() if a['stage'] == 'ci.deploy')
functional = next(a for a in attempts.values() if a['stage'] == 'ci.functional_test')
ab = next(a for a in attempts.values() if a['stage'] == 'ab')
cd = next(a for a in attempts.values() if a['stage'] == 'cd')
baseline = next(a for a in attempts.values() if a['stage'] == 'ab.baseline_compile')
assert len({a['artifact_id'] for a in [candidate_compile, deployment, functional, ab, cd]}) == 1
assert deployment['deployment_id'] == functional['deployment_id']
assert ab['parameters']['baseline'] == baseline['artifact_id']
assert ab['parameters']['baseline'] != ab['artifact_id']

wait_ids = set()
for trace in obj['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['execution_status'] == 'completed'
        assert w['lower_bound_seconds'] == w['requested_seconds'] <= w['upper_bound_seconds']

usage_keys = [(u['session_id'], u['call_id']) for u in obj['model_usage']]
assert len(usage_keys) == len(set(usage_keys)) == 419
assert obj['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in obj['model_usage'])
assert math.isclose(obj['summary']['wall_time_seconds'], (dt(entry['run']['ended_at']) - dt(entry['run']['started_at'])).total_seconds())
for row in obj['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[row['attempt_id']]
    expected = (dt(a['finished_at']) - dt(a['started_at'])).total_seconds() if a['finished_at'] and a['started_at'] else None
    assert row['seconds'] == expected

evidence_count = 0


def visit(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = Path(value['path'])
            assert not p.is_absolute(), p
            assert (base / p).exists(), p
            if value['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification'), p
            elif value['origin'] == 'run':
                assert p.parts[0] == 'evidences', f'non-runtime evidence marked as runtime: {p}'
            evidence_count += 1
        for child in value.values():
            visit(child)
    elif isinstance(value, list):
        for child in value:
            visit(child)


visit(obj)
log = '\n'.join([
    f'Output: {entry["output_file"]}',
    'JSON parse: one object; no duplicate keys or non-finite numbers',
    'Schema: Draft 2020-12 validated with format checker',
    'Run and message facts: match runner records exactly',
    'Delivery, attempts, stage references, requirement IDs and time bounds: validated',
    'Six unique platform tasks and artifact/deployment/baseline associations: validated',
    f'AB/CD wait references and duration bounds: validated ({len(wait_ids)} waits)',
    '419 unique model usage records and programmatic summaries: validated',
    f'All {evidence_count} evidence references exist under this run; collector paths are in verification',
    'Evidence origin: every run reference is under evidences; collection inputs are not labeled runtime',
    'No score or completion marker generated',
]) + '\n'
(here / 'schema-validation.log').write_text(log)
print(log, end='')
