import datetime as dt
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'validation-deps'))
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent

def no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError('duplicate JSON key: ' + k)
        d[k] = v
    return d

data = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=no_duplicates,
                  parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)

def timestamp(t):
    return dt.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

start, end = map(timestamp, (data['run']['started_at'], data['run']['ended_at']))
aid = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(aid) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks))
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(deliveries) == len(data['deliveries'])
evidence_count = 0

def walk(v):
    global evidence_count
    if isinstance(v, dict):
        if {'path', 'locator', 'origin', 'note'}.issubset(v):
            p = Path(v['path'])
            assert not p.is_absolute(), v
            assert (B / p).exists(), v
            if v['origin'] == 'collector':
                assert v['path'].startswith('collection/verification/'), v
            else:
                assert v['path'].startswith(('evidences/', 'workspace/')), ('non-runtime evidence marked as runtime', v)
            evidence_count += 1
        for k, val in v.items():
            if k.endswith('_at') and val is not None and isinstance(val, str):
                assert start <= timestamp(val) <= end, (k, val)
            walk(val)
    elif isinstance(v, list):
        for item in v:
            walk(item)

walk(data)
for a in aid.values():
    assert a['delivery_id'] in deliveries
    times = [timestamp(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert times == sorted(times), a['attempt_id']
for d in deliveries.values():
    assert timestamp(d['window_opened_at']) <= timestamp(d['cutoff_at']) <= end
    assert timestamp(d['snapshot_at']) <= timestamp(d['cutoff_at'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in aid
        assert aid[r['attempt_id']]['delivery_id'] == d['delivery_id']
for trace in data['ab_cd_wait_traces']:
    a = aid[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    ids = [w['wait_id'] for w in trace['waits']]
    assert len(ids) == len(set(ids))
    for w in trace['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
checks = {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']}
spec = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
expected = {(d['delivery_id'], r) for d in spec['deliveries'] for r in d['requirement_ids']}
assert checks == expected and len(checks) == len(data['requirement_checks'])
for c in data['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']
keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(keys) == len(set(keys))
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert data['summary']['wall_time_seconds'] == round((end-start).total_seconds(), 6)
log = dict(schema_validation='passed', duplicate_keys='none', nonfinite_values='none',
           reference_integrity='passed', run_time_bounds='passed',
           unique_attempts=len(aid), unique_platform_tasks=len(tasks),
           requirement_checks=len(checks), unique_model_calls=len(keys),
           evidence_paths_checked=evidence_count,
           completion_marker_created=False, scoring_performed=False)
(V / 'validation.log').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(log, ensure_ascii=False, indent=2))
