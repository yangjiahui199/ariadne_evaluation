from datetime import datetime
import json
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent
def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result
def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))
def parse(path):
    return json.loads(path.read_text(), object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
inp = parse(R / 'collection/collect-input.json')
j = parse(Path(inp['output_file']))
s = parse(R / 'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator.check_schema(s)
jsonschema.Draft202012Validator(s, format_checker=jsonschema.FormatChecker()).validate(j)
assert j['run'] == inp['run']
cutoff = dt(j['run']['ended_at'])
attempts = {x['attempt_id']: x for x in j['stage_attempts']}
assert len(attempts) == len(j['stage_attempts'])
task_ids = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(task_ids) == len(set(task_ids))
deliveries = {x['delivery_id']: x for x in j['deliveries']}
assert len(deliveries) == len(j['deliveries'])
messages = {x['message_order'] for x in j['messages']}
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    assert a['message_order'] in messages
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert dt(a[field]) <= cutoff, (a['attempt_id'], field)
    known = [dt(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert known == sorted(known), a['attempt_id']
for d in deliveries.values():
    assert dt(d['cutoff_at']) <= cutoff
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
    assert len(d['stage_refs']) == len({x['attempt_id'] for x in d['stage_refs']})
for t in j['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert t['task_id'] == a['task_id'] and t['stage'] == a['stage']
    ids = [w['wait_id'] for w in t['waits']]
    assert len(ids) == len(set(ids))
    for w in t['waits']:
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
checks = {(x['delivery_id'], x['requirement_id']) for x in j['requirement_checks']}
scoring = parse(R / 'case_snapshot/evaluation/scoring.json')
expected = {(d['delivery_id'], rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
assert checks == expected and len(checks) == len(j['requirement_checks'])
usage_ids = [(u['session_id'], u['call_id']) for u in j['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
assert j['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in j['model_usage'])
evidence_count = 0
def check_evidence(node):
    global evidence_count
    if isinstance(node, dict):
        if {'path', 'locator', 'origin', 'note'} <= node.keys():
            p = Path(node['path'])
            assert not p.is_absolute(), 'Evidence path must be relative to this run: ' + str(p)
            assert (R / p).is_file(), 'Missing evidence: ' + str(p)
            assert (R / p).resolve().is_relative_to(R.resolve())
            if node['origin'] == 'run':
                assert str(p).startswith('evidences/'), 'Non-runtime evidence marked as runtime: ' + str(p)
            if node['origin'] == 'collector':
                assert str(p).startswith('collection/verification/'), 'Collector evidence outside verification: ' + str(p)
            evidence_count += 1
        for v in node.values():
            check_evidence(v)
    elif isinstance(node, list):
        for v in node:
            check_evidence(v)
check_evidence(j)
inspection = parse(V / 'inspection.json')
assert all(x['matches_runtime_review_manifest'] for x in inspection['files'].values())
assert inspection['computed_snapshot_ids']['candidate_source'] == deliveries[next(iter(deliveries))]['source_snapshot']
assert inspection['computed_snapshot_ids']['baseline_source'] == next(a['source_snapshot'] for a in attempts.values() if a['stage'] == 'ab.baseline_compile')
assert inspection['runtime_review_manifest_diff'] == {'added': [], 'removed': [], 'changed': ['homedir.go', 'homedir_test.go']}
assert inspection['fixture']['workspace_sha256'] == inspection['fixture']['runtime_review_sha256']
commands = parse(V / 'verification-commands.json')
assert all(x['exit_code'] == 0 for x in commands)
report = {'schema_validation': 'passed', 'json_unique_keys_and_finite_values': 'passed',
          'run_identity_and_recorded_times': 'passed', 'ids_references_and_time_relationships': 'passed',
          'evidence_paths': 'passed', 'evidence_reference_count': evidence_count,
          'snapshot_and_scope_associations': 'passed', 'usage_deduplication_and_totals': 'passed',
          'independent_verification_commands': len(commands), 'all_independent_commands_exit_zero': True}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
