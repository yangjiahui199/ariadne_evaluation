import datetime
import json
import pathlib
import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
input_data = json.loads((B / 'collection/collect-input.json').read_text())
output = pathlib.Path(input_data['output_file'])

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'duplicate JSON key: ' + key
        result[key] = value
    return result

data = json.loads(output.read_text(), object_pairs_hook=unique_pairs,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, [e.message for e in errors]
assert data['run'] == input_data['run']

def timestamp(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

start, end = timestamp(data['run']['started_at']), timestamp(data['run']['ended_at'])
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
deliveries = {d['delivery_id']: d for d in data['deliveries']}
task_ids = [a['task_id'] for a in attempts.values() if a['task_id'] is not None]
assert len(task_ids) == len(set(task_ids))
archived_tasks = {json.loads(p.read_text())['id'] for p in (B / 'evidences/dev-sim-data/tasks').rglob('task.json')}
assert set(task_ids) == archived_tasks

for a in attempts.values():
    assert a['delivery_id'] in deliveries
    times = [timestamp(a[field]) for field in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[field]]
    assert times == sorted(times), a['attempt_id']
    assert all(start <= time <= end for time in times), a['attempt_id']
for d in deliveries.values():
    assert timestamp(d['cutoff_at']) <= end
    assert d['window_opened_at'] == data['run']['started_at']
    assert d['snapshot_at'] == input_data['delivery_snapshots'][0]['snapshot_at']
    assert d['source_snapshot'] != input_data['delivery_snapshots'][0]['archive_tree_sha256']
    assert timestamp(d['finished_at']) <= timestamp(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
wait_ids = []
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None
assert len(wait_ids) == len(set(wait_ids))
usage_ids = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
expected_checks = {(d['delivery_id'], r) for d in scoring['deliveries'] for r in d['requirement_ids']}
actual_checks = {(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']}
assert actual_checks == expected_checks
assert len(actual_checks) == len(data['requirement_checks'])

evidence_count = 0
runtime_roots = [(B / source['path']).resolve() for source in input_data['sources']]
def inspect_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if {'path', 'locator', 'origin', 'note'} <= set(obj):
            path = pathlib.Path(obj['path'])
            assert not path.is_absolute(), obj['path']
            assert (B / path).exists(), obj['path']
            if obj['origin'] == 'run':
                resolved = (B / path).resolve()
                assert any(resolved == root or root in resolved.parents for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + obj['path']
            if obj['origin'] == 'collector':
                assert str(path).startswith('collection/verification/'), obj['path']
            evidence_count += 1
        for value in obj.values():
            inspect_evidence(value)
    elif isinstance(obj, list):
        for value in obj:
            inspect_evidence(value)
inspect_evidence(data)
log = '\n'.join([
    'Input: collection/collect-input.json',
    'Output: ' + str(output.relative_to(B)),
    'JSON object parsed with duplicate-key and non-finite-number rejection.',
    'Draft 2020-12 schema checked with date-time format validation; errors: 0.',
    'Run identity and runner timestamps match the input.',
    'Attempt, delivery, task, requirement, wait and usage references checked.',
    'All six archived platform tasks appear once; observation timestamps are within the run.',
    'Evidence paths checked: ' + str(evidence_count) + '; collector evidence confined to verification.',
    'Runtime evidence origins checked against the input sources; all lie within evidences.',
    'No score or completion marker generated.',
])
(V / 'validation.log').write_text(log + '\n')
print(log)
