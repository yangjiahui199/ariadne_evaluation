import json
from datetime import datetime
from pathlib import Path

import jsonschema

v = Path(__file__).resolve().parent
r = v.parent.parent
entry = json.loads((r / 'collection/collect-input.json').read_text())
result = json.loads(Path(entry['output_file']).read_text())
schema = json.loads((r / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(result)
assert result['run'] == entry['run']


def time(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


start, cutoff = time(result['run']['started_at']), time(result['run']['ended_at'])
attempts = {a['attempt_id']: a for a in result['stage_attempts']}
assert len(attempts) == len(result['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
keys = [(u['session_id'], u['call_id']) for u in result['model_usage']]
assert len(keys) == len(set(keys))
wait_ids = []
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert start <= time(a[key]) <= cutoff, (a['attempt_id'], key)
    if a['started_at'] and a['finished_at']:
        assert time(a['started_at']) <= time(a['finished_at'])
    if a['submitted_at'] and a['started_at']:
        assert time(a['submitted_at']) <= time(a['started_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])

for delivery in result['deliveries']:
    assert time(delivery['window_opened_at']) <= time(delivery['cutoff_at']) <= cutoff
    assert time(delivery['snapshot_at']) <= time(delivery['cutoff_at'])
    assert time(delivery['finished_at']) <= time(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
for trace in result['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert (trace['task_id'], trace['stage']) == (a['task_id'], a['stage'])
    for w in trace['waits']:
        wait_ids.append(w['wait_id'])
        if w['lower_bound_seconds'] is not None:
            assert w['upper_bound_seconds'] >= w['lower_bound_seconds']
assert len(wait_ids) == len(set(wait_ids))
assert {c['requirement_id'] for c in result['requirement_checks']} == {
    'large_equality', 'large_inequality', 'large_hash', 'len_compat', 'scope_and_tests'
}


def walk(obj):
    if isinstance(obj, dict):
        if all(k in obj for k in ['path', 'locator', 'origin', 'note']):
            assert (r / obj['path']).exists(), obj['path']
            if obj['origin'] == 'run':
                assert (r / obj['path']).resolve().is_relative_to((r / 'evidences').resolve()), obj['path']
            if obj['origin'] == 'collector':
                assert obj['path'].startswith('collection/verification/')
        for value in obj.values():
            walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)


walk(result)
assert result['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in result['model_usage'])
assert not any(k in result for k in ['score', 'weights', 'success', 'completed'])
log = [
    'schema_version=4: valid',
    'single UTF-8 JSON object: valid',
    'run identity and timing: matches runner evidence',
    'attempt/task/usage/wait identifiers: unique',
    'delivery/stage/wait references: valid',
    'stage chronology and cutoff constraints: valid',
    'evidence paths: exist; run paths under evidences; collector paths under collection/verification',
    'requirement IDs: complete',
    'sleep lower/upper bounds: consistent',
    'usage total: recomputed from deduplicated input+output',
    'score, weights, completion flags: absent',
    f"stage_attempts={len(attempts)}, platform_tasks={len(tasks)}, wait_events={len(wait_ids)}, usage_calls={len(keys)}",
]
(v / 'validation.log').write_text('\n'.join(log) + '\n')
print('\n'.join(log))
