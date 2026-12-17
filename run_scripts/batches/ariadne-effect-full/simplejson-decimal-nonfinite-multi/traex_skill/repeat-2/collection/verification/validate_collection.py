import collections
import datetime
import json
import pathlib
import jsonschema

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
def strict_pairs(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate key: ' + k
        d[k] = v
    return d
def parse(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
entry = json.loads((RUN / 'collection/collect-input.json').read_text())
with pathlib.Path(entry['output_file']).open() as f:
    data = json.load(f, object_pairs_hook=strict_pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']
assert [m['message_order'] for m in data['messages']] == list(range(1, 10))
raw = json.loads((RUN / 'evidences/messages.json').read_text())
for m, r in zip(data['messages'], raw):
    for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert m[k] == r[k]
for a, b in zip(data['messages'], data['messages'][1:]):
    assert a['turn_ended_at'] and parse(a['turn_ended_at']) <= parse(b['sent_at'])
ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(ids) == len(set(ids))
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
delivery_ids = {d['delivery_id'] for d in data['deliveries']}
assert len(delivery_ids) == 7
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks)) == 6
for a in attempts.values():
    assert a['delivery_id'] in delivery_ids
    values = [parse(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert values == sorted(values), (a['attempt_id'], values)
    assert all(t <= parse(data['run']['ended_at']) for t in values)
for d in data['deliveries']:
    assert parse(d['window_opened_at']) <= parse(d['cutoff_at']) <= parse(data['run']['ended_at'])
    assert parse(d['snapshot_at']) <= parse(d['cutoff_at'])
    if d['finished_at']:
        assert parse(d['window_opened_at']) <= parse(d['finished_at']) <= parse(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id'] and ref['reused_at'] is None
dd = {d['delivery_id']: d for d in data['deliveries']}
assert dd['candidate-audit']['source_snapshot'] == dd['final-release']['source_snapshot']
seen_checks = set()
rules = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
expected_checks = {(d['delivery_id'], r) for d in rules['deliveries'] for r in d['requirement_ids']}
for c in data['requirement_checks']:
    key = (c['delivery_id'], c['requirement_id'])
    assert key not in seen_checks
    seen_checks.add(key)
    assert c['source_snapshot'] == dd[c['delivery_id']]['source_snapshot']
assert seen_checks == expected_checks
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
usage_ids = {(u['session_id'], u['call_id']) for u in data['model_usage']}
assert len(usage_ids) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert data['summary']['wall_time_seconds'] == (parse(data['run']['ended_at']) - parse(data['run']['started_at'])).total_seconds()
evidence_count = 0
def walk(x):
    global evidence_count
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            p = pathlib.Path(x['path'])
            if not p.is_absolute():
                p = RUN / p
            assert p.exists(), p
            if x['origin'] == 'collector':
                assert p.resolve().is_relative_to(HERE)
            else:
                runtime_roots = [(RUN / source['path']).resolve() for source in entry['sources']]
                assert any(p.resolve() == root or p.resolve().is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(p)
            evidence_count += 1
        for v in x.values():
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
walk(data)
print('JSON strict parsing: passed')
print('Schema v4 with date-time format checks: passed')
print('Run identity, recorded message times, sequential dispatch, deadlines: passed')
print('Unique attempts/tasks/usage/waits and delivery references: passed')
print('Attempt chronology including finished_at <= result_observed_at: passed')
print('Requirement coverage and T8/T9 source identity: passed')
print('Evidence path existence and collector evidence containment: passed (' + str(evidence_count) + ' references)')
print('Runtime evidence references lie within declared original evidence sources: passed')
print('Summary arithmetic and wait duration bounds: passed')
print('No scoring fields or completion marker were created.')
print('Attempts:', len(attempts), 'platform tasks:', len(tasks), 'explicit AB/CD waits:', len(wait_ids), 'usage calls:', len(usage_ids))
