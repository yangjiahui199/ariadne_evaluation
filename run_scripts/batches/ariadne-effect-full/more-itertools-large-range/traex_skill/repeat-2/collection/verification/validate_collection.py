import datetime as dt
import json
import pathlib
import re

import jsonschema

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
entry = json.loads((ROOT / 'collection/collect-input.json').read_text())

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, ('duplicate JSON key', key)
        obj[key] = value
    return obj

def reject_constant(value):
    raise ValueError('Non-finite JSON constant: ' + value)

data = json.loads(pathlib.Path(entry['output_file']).read_text(), object_pairs_hook=unique_object,
                  parse_constant=reject_constant)
schema = json.loads((ROOT / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']

def time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

start, end = time(data['run']['started_at']), time(data['run']['ended_at'])
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(bool(a['task_id']) for a in attempts.values())
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(deliveries) == len(data['deliveries'])
for a in attempts.values():
    ordered = [time(a[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[k]]
    assert ordered == sorted(ordered), a['attempt_id']
    assert all(start <= t <= end for t in ordered), a['attempt_id']
    assert a['delivery_id'] in deliveries
    if a['status'] in ('passed', 'failed'):
        assert a['evidence']
for d in deliveries.values():
    assert start <= time(d['window_opened_at']) <= time(d['cutoff_at']) <= end
    assert time(d['snapshot_at']) <= time(d['cutoff_at'])
    assert time(d['finished_at']) <= time(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
        assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
for check in data['requirement_checks']:
    assert check['delivery_id'] in deliveries
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
assert len({(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']}) == len(data['requirement_checks'])
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

paths = set()
evidence_count = 0
line_counts = {}
runtime_roots = [(ROOT / source['path']).resolve() for source in entry['sources']]
def walk(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = ROOT / value['path']
            assert p.is_file(), value['path']
            paths.add(value['path'])
            evidence_count += 1
            if value['origin'] == 'collector':
                assert p.resolve().is_relative_to(HERE), value['path']
            elif value['origin'] == 'run':
                assert any(p.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', value['path'])
            if value['locator'] and re.fullmatch(r'L\d+', value['locator']):
                if p not in line_counts:
                    with p.open() as source_file:
                        line_counts[p] = sum(1 for _ in source_file)
                assert 1 <= int(value['locator'][1:]) <= line_counts[p], value
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(data)
scope = json.loads((HERE / 'scope-inspection.json').read_text())
assert scope['allowed_paths_only'] and scope['original_test_methods_preserved']
assert all(scope['successful_runtime_edits_reproduce_delivery'].values())
for name in ('case-probes.log', 'added-regression.log', 'supplemental-probes.log'):
    assert (HERE / name).read_text().rstrip().endswith('exit_code: 0')
log = '\n'.join([
    'command: python3 collection/verification/validate_collection.py',
    'JSON parse: one object; duplicate keys and non-finite constants rejected',
    'Draft 2020-12 Schema and date-time formats: passed',
    'Run identity: matches collect-input.json',
    'IDs, stage references, task uniqueness, delivery snapshot association: passed',
    'Time order and run cutoff checks: passed',
    'Wait bounds and attempt associations: passed',
    'Usage deduplication and summary totals: passed',
    f'Evidence references: {evidence_count}; distinct files: {len(paths)}; all paths exist; collector evidence under verification_dir',
    'Evidence provenance: all run references inside declared runtime sources; collector references inside verification_dir',
    'Isolated verification logs: all exit 0; original test methods preserved; successful runtime edits reproduce delivery',
    'No scoring or completion marker produced',
    'exit_code: 0',
]) + '\n'
(HERE / 'validation.log').write_text(log)
print(log)
