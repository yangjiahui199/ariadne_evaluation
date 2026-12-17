from datetime import datetime
import json
from pathlib import Path
import sys

V = Path(__file__).resolve().parent
B = V.parents[1]
sys.path.insert(0, str(V / 'python-deps'))
import jsonschema

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate key: ' + key)
        obj[key] = value
    return obj

data = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(deliveries) == 8
assert len(data['messages']) == 9
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(bool(a['task_id']) for a in attempts.values())
for d in deliveries.values():
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert (a['task_id'], a['stage']) == (trace['task_id'], trace['stage'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
run_end = datetime.fromisoformat(data['run']['ended_at'].replace('Z', '+00:00'))
for a in attempts.values():
    times = [datetime.fromisoformat(a[k].replace('Z', '+00:00')) for k in
             ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[k]]
    assert all(t <= run_end for t in times), a['attempt_id']
    assert times == sorted(times), a['attempt_id']
for check in data['requirement_checks']:
    assert check['delivery_id'] in deliveries
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
expected = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
actual_checks = {(x['delivery_id'], x['requirement_id']) for x in data['requirement_checks']}
assert actual_checks == {(d['delivery_id'], r) for d in expected['deliveries'] for r in d['requirement_ids']}
checked_paths = set()
def walk(x):
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            assert (B / x['path']).exists(), x['path']
            assert not Path(x['path']).is_absolute(), x['path']
            if x['origin'] == 'collector':
                assert x['path'].startswith('collection/verification/'), x['path']
            if x['origin'] == 'run':
                assert x['path'].startswith('evidences/'), 'non-runtime evidence marked as runtime: ' + x['path']
            checked_paths.add(x['path'])
        for value in x.values():
            walk(value)
    elif isinstance(x, list):
        for value in x:
            walk(value)
walk(data)
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
print('JSON parsed: one object; duplicate keys and non-finite values rejected')
print('JSON Schema validation: passed')
print('ID, stage reference, task deduplication, requirement coverage and time checks: passed')
print('Evidence provenance: runtime references point to original evidences; collector references point to verification artifacts')
print(f'Evidence paths checked: {len(checked_paths)}; collector files confined to collection/verification')
print(f'Deliveries: {len(deliveries)}; attempts: {len(attempts)}; requirement checks: {len(actual_checks)}')
print('No score calculation and no completion marker written')
