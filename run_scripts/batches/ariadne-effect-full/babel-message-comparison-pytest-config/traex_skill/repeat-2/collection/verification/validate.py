import json
from pathlib import Path
from datetime import datetime
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key: ' + key)
        result[key] = value
    return result

def dt(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

inp = json.loads((R / 'collection/collect-input.json').read_text())
data = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=unique_object, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == inp['run']
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
end = dt(data['run']['ended_at'])
for a in attempts.values():
    times = [dt(a[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if a[k]]
    assert times == sorted(times), a['attempt_id']
    assert all(t <= end for t in times), a['attempt_id']
for delivery in data['deliveries']:
    assert dt(delivery['cutoff_at']) <= end
    assert dt(delivery['window_opened_at']) <= dt(delivery['snapshot_at']) <= dt(delivery['cutoff_at'])
    refs = [r['attempt_id'] for r in delivery['stage_refs']]
    assert len(refs) == len(set(refs))
    assert all(r in attempts for r in refs)
    expected = next(d['requirement_ids'] for d in scoring['deliveries'] if d['delivery_id'] == delivery['delivery_id'])
    checks = [c['requirement_id'] for c in data['requirement_checks'] if c['delivery_id'] == delivery['delivery_id']]
    assert sorted(checks) == sorted(expected)
    assert all(c['source_snapshot'] == delivery['source_snapshot'] for c in data['requirement_checks'] if c['delivery_id'] == delivery['delivery_id'])
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    waits = trace['waits']
    assert len(waits) == len({w['wait_id'] for w in waits})
    for w in waits:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
usage = data['model_usage']
assert len(usage) == len({(u['session_id'], u['call_id']) for u in usage})
assert sum(u['input_tokens'] + u['output_tokens'] for u in usage) == data['summary']['total_tokens']
evidence_count = 0
runtime_roots = [(R / source['path']).resolve() for source in inp['sources']]
def check_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            p = Path(obj['path'])
            assert not p.is_absolute(), obj
            assert (R / p).is_file() or (R / p).is_dir(), obj
            if obj['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification'), obj
            elif obj['origin'] == 'run':
                resolved = (R / p).resolve()
                assert any(resolved == root or resolved.is_relative_to(root) for root in runtime_roots), obj
            evidence_count += 1
        for value in obj.values():
            check_evidence(value)
    elif isinstance(obj, list):
        for value in obj:
            check_evidence(value)
check_evidence(data)
origin_log = {'runtime_sources': [source['path'] for source in inp['sources']], 'runtime_references_within_declared_sources': True, 'collector_references_within_verification_dir': True}
(V / 'evidence-origin-validation.log').write_text(json.dumps(origin_log, ensure_ascii=False, indent=2) + '\n')
log = {'schema': 'case_snapshot/evaluation/collected.schema.json', 'output': str(Path(inp['output_file']).relative_to(R)), 'schema_validation': 'passed', 'duplicate_keys_nonfinite_json': 'passed', 'run_identity': 'passed', 'delivery_requirement_coverage': 'passed', 'attempt_task_reference_integrity': 'passed', 'original_event_time_order_and_cutoff': 'passed', 'usage_deduplication_and_total': 'passed', 'evidence_paths_exist': 'passed', 'evidence_references_checked': evidence_count, 'scoring_performed': False}
(V / 'validation.log').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(log, ensure_ascii=False, indent=2))
