import json
import pathlib
import sys
import datetime
import collections

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V / 'schema-deps'))
import jsonschema

def parse_time(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def load_unique(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            assert key not in result, f'duplicate JSON key: {key}'
            result[key] = value
        return result
    return json.loads(path.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

o = load_unique(V / 'candidate.json')
schema = load_unique(R / 'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(o)
assert o['run'] == load_unique(R / 'collection/collect-input.json')['run']
assert [m['message_order'] for m in o['messages']] == list(range(1, 10))
cutoff = parse_time(o['run']['ended_at'])
attempts = {a['attempt_id']: a for a in o['stage_attempts']}
assert len(attempts) == len(o['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
deliveries = {d['delivery_id']: d for d in o['deliveries']}
assert len(deliveries) == 7
for m in o['messages']:
    times = [parse_time(m[k]) for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']]
    assert all(t is None or t <= cutoff for t in times)
    assert times == sorted(times)
for d in deliveries.values():
    assert parse_time(d['window_opened_at']) <= parse_time(d['cutoff_at']) <= cutoff
    assert parse_time(d['snapshot_at']) <= parse_time(d['cutoff_at'])
    if d['finished_at']:
        assert parse_time(d['window_opened_at']) <= parse_time(d['finished_at']) <= parse_time(d['cutoff_at'])
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert a['delivery_id'] == d['delivery_id'] and ref['reused_at'] is None
        if a['source_snapshot'] and a['stage'] != 'ab.baseline_compile':
            assert a['source_snapshot'] == d['source_snapshot']
for a in attempts.values():
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert a[k] is None or parse_time(a[k]) <= cutoff
    if a['started_at'] and a['finished_at']:
        assert parse_time(a['started_at']) <= parse_time(a['finished_at'])
    if a['submitted_at'] and a['started_at']:
        assert parse_time(a['submitted_at']) <= parse_time(a['started_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert parse_time(a['finished_at']) <= parse_time(a['result_observed_at'])
    if a['delivery_id']:
        d = deliveries[a['delivery_id']]
        for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            assert a[k] is None or parse_time(d['window_opened_at']) <= parse_time(a[k]) <= parse_time(d['cutoff_at'])
wait_ids = []
for trace in o['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
assert len(wait_ids) == len(set(wait_ids))
for check in o['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
usage_keys = [(u['session_id'], u['call_id']) for u in o['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert o['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in o['model_usage'])

references = []
def check_references(value):
    if isinstance(value, dict):
        if 'path' in value and 'origin' in value:
            path = pathlib.Path(value['path'])
            target = path if path.is_absolute() else R / path
            assert target.exists(), f'missing evidence: {target}'
            if value['origin'] == 'run':
                assert target.resolve().is_relative_to(R / 'evidences'), f'non-runtime evidence marked as runtime: {target}'
            if value['origin'] == 'collector':
                assert target.resolve().is_relative_to(V)
            references.append(value)
        for item in value.values():
            check_references(item)
    elif isinstance(value, list):
        for item in value:
            check_references(item)
check_references(o)
print('Schema draft 2020-12: passed')
print('JSON single object, unique keys and finite values: passed')
print('Run identity and all message timings: passed')
print('Delivery, attempt, task, wait and usage references: passed')
print('All evidence paths exist; collector paths stay under verification: passed')
print('Runtime origin references point to archived run evidence only: passed')
print('All original timestamps precede run cutoff: passed')
print('T8/T9 complete source identity: passed')
print('Records:', len(o['messages']), 'messages;', len(deliveries), 'deliveries;',
      len(attempts), 'attempts;', len(wait_ids), 'waits;', len(usage_keys), 'model calls')
print('Evidence references:', len(references))
