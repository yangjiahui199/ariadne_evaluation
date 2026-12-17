import json
import hashlib
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent

def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, ('duplicate JSON key', k)
        result[k] = v
    return result

def reject_constant(s):
    raise ValueError(s)

obj = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique_pairs, parse_constant=reject_constant)
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
inp = json.loads((R / 'collection/collect-input.json').read_text())
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
assert obj['run'] == inp['run']
assert Path(inp['output_file']) == V / 'candidate.json'
attempts = {a['attempt_id']: a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks)) == len(list((R / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')))
def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
lo, hi = dt(obj['run']['started_at']), dt(obj['run']['ended_at'])
for a in attempts.values():
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k]:
            assert lo <= dt(a[k]) <= hi, (a['attempt_id'], k)
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])
for d, expected in zip(obj['deliveries'], scoring['deliveries']):
    assert d['delivery_id'] == expected['delivery_id']
    assert dt(d['cutoff_at']) <= hi
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert dt(d['finished_at']) <= dt(d['cutoff_at'])
    refs = [s['attempt_id'] for s in d['stage_refs']]
    assert len(refs) == len(set(refs))
    assert set(refs) <= set(attempts)
    checks = [c for c in obj['requirement_checks'] if c['delivery_id'] == d['delivery_id']]
    assert {c['requirement_id'] for c in checks} == set(expected['requirement_ids'])
    assert len(checks) == len(expected['requirement_ids'])
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in checks)
for w in obj['ab_cd_wait_traces']:
    a = attempts[w['attempt_id']]
    assert (a['task_id'], a['stage']) == (w['task_id'], w['stage'])
    assert len({x['wait_id'] for x in w['waits']}) == len(w['waits'])
    for x in w['waits']:
        assert x['lower_bound_seconds'] <= x['upper_bound_seconds']
usage_keys = [(u['session_id'], u['call_id']) for u in obj['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert obj['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in obj['model_usage'])
evidence_count = 0
def walk(x):
    global evidence_count
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            path = R / x['path']
            assert path.exists(), x['path']
            if x['origin'] == 'collector':
                assert path.resolve().is_relative_to(V)
            else:
                runtime_roots = [(R / source['path']).resolve() for source in inp['sources']]
                assert any(path.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', x['path'])
            evidence_count += 1
        for v in x.values():
            walk(v)
    elif isinstance(x, list):
        for v in x:
            walk(v)
walk(obj)
scope = json.loads((V / 'scope-inspection.json').read_text())
snapshot = R / scope['snapshot_path']
current = {str(p.relative_to(snapshot)): hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()}
manifest = json.loads((R / 'evidences/dev-flow/implementations/review_raw.json').read_text())['manifest']
assert current == {e['path']:e['sha256'] for e in manifest}, 'archived candidate changed'
assert all(x['exit_code'] == 0 for x in json.loads((V / 'independent-validation.json').read_text()))
print(json.dumps({'schema': 'valid', 'json_object': 'single; no duplicate keys or nonfinite values',
                  'run_identity': 'matches runner input', 'attempts': len(attempts), 'unique_platform_tasks': len(tasks),
                  'deliveries': len(obj['deliveries']), 'requirement_checks': len(obj['requirement_checks']),
                  'model_usage_records': len(usage_keys), 'evidence_paths_checked': evidence_count,
                  'references_and_times': 'valid', 'original_snapshot': 'unchanged; matches runtime manifest',
                  'independent_acceptance_logs': 'all exits 0', 'completion_interception_coverage': 'unknown',
                  'scoring_performed': False}, ensure_ascii=False, indent=2))
