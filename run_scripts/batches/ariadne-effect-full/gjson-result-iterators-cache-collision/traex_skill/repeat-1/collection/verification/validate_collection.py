from datetime import datetime
import json
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
P = Path(I['output_file'])
def reject_pairs(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate JSON key ' + k
        d[k] = v
    return d
obj = json.loads(P.read_text(), object_pairs_hook=reject_pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
assert obj['run'] == I['run']
cutoff = datetime.fromisoformat(I['run']['ended_at'].replace('Z', '+00:00'))
def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
def elapsed(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
tasks = [a['task_id'] for a in obj['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks))
for a in attempts.values():
    ts = [dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(t <= cutoff for t in ts), a['attempt_id']
    assert ts == sorted(ts), (a['attempt_id'], ts)
for d in obj['deliveries']:
    assert dt(d['cutoff_at']) <= cutoff
    assert dt(d['window_opened_at']) <= dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert all(ref['attempt_id'] in attempts for ref in d['stage_refs'])
for trace in obj['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    wait_ids = [w['wait_id'] for w in trace['waits']]
    assert len(wait_ids) == len(set(wait_ids))
    for w in trace['waits']:
        lo, hi = w['lower_bound_seconds'], w['upper_bound_seconds']
        assert lo is None or hi is None or lo <= hi
checks = {(c['delivery_id'],c['requirement_id']) for c in obj['requirement_checks']}
expected = {(d['delivery_id'],rid) for d in json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'] for rid in d['requirement_ids']}
assert checks == expected
usage_keys = [(u['session_id'],u['call_id']) for u in obj['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert obj['summary']['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
assert obj['summary']['wall_time_seconds'] == elapsed(obj['run']['started_at'],obj['run']['ended_at'])
for e in obj['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[e['attempt_id']]
    assert e['seconds'] == elapsed(a['started_at'],a['finished_at'])
evidence_count = 0
def inspect(x):
    global evidence_count
    if isinstance(x, dict):
        if set(['path','locator','origin','note']).issubset(x):
            evidence_count += 1
            assert (B / x['path']).exists(), x['path']
            if x['origin'] == 'run':
                assert (B / x['path']).resolve().is_relative_to((B / 'evidences').resolve()), 'non-runtime evidence marked as runtime: ' + x['path']
            if x['origin'] == 'collector':
                assert str(x['path']).startswith('collection/verification/'), x['path']
            if x['locator'] and x['locator'].startswith('line ') and x['path'].endswith('.jsonl'):
                n = int(x['locator'].split()[1])
                assert 1 <= n <= sum(1 for _ in (B / x['path']).open())
        for value in x.values(): inspect(value)
    elif isinstance(x, list):
        for value in x: inspect(value)
inspect(obj)
report = {'output_file': str(P.relative_to(B)), 'schema_validation': 'passed', 'reference_validation': 'passed', 'time_validation': 'passed', 'evidence_paths_validation': 'passed', 'deduplication_validation': 'passed', 'evidence_references': evidence_count, 'stage_attempts': len(attempts), 'platform_tasks': len(tasks), 'requirement_checks': len(checks), 'model_calls': len(usage_keys)}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
