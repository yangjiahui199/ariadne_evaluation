import json
import pathlib
import datetime
import jsonschema

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b / 'collection/collect-input.json').read_text())
runtime_roots = [(b / source['path']).resolve() for source in inp['sources']]

def no_dupes(pairs):
    d = {}
    for key, value in pairs:
        if key in d:
            raise ValueError('duplicate key ' + key)
        d[key] = value
    return d

def reject_constant(value):
    raise ValueError(value)

c = json.loads((v / 'candidate.json').read_text(), object_pairs_hook=no_dupes, parse_constant=reject_constant)
schema = json.loads((b / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(c)
attempts = {x['attempt_id']: x for x in c['stage_attempts']}
assert len(attempts) == len(c['stage_attempts'])
task_ids = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(set(task_ids)) == len(task_ids) == 6
for delivery in c['deliveries']:
    assert delivery['cutoff_at'] == c['run']['ended_at']
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for trace in c['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert attempt['task_id'] == trace['task_id'] and attempt['stage'] == trace['stage']
    for wait in trace['waits']:
        assert wait['upper_bound_seconds'] >= 0
assert len({(x['session_id'], x['call_id']) for x in c['model_usage']}) == len(c['model_usage'])
run_end = datetime.datetime.fromisoformat(c['run']['ended_at'].replace('Z', '+00:00'))
run_start = datetime.datetime.fromisoformat(c['run']['started_at'].replace('Z', '+00:00'))
for attempt in c['stage_attempts']:
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if attempt[key]:
            moment = datetime.datetime.fromisoformat(attempt[key].replace('Z', '+00:00'))
            assert run_start <= moment <= run_end
    if attempt['finished_at'] and attempt['result_observed_at']:
        assert attempt['finished_at'] <= attempt['result_observed_at']
evidence_count = 0

def check_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            ep = pathlib.Path(obj['path'])
            ep = ep if ep.is_absolute() else b / ep
            assert ep.exists(), str(ep)
            if obj['origin'] == 'collector':
                assert ep.resolve().is_relative_to(v)
            elif obj['origin'] == 'run':
                assert any(ep.resolve().is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(ep)
        for value in obj.values():
            check_evidence(value)
    elif isinstance(obj, list):
        for value in obj:
            check_evidence(value)

check_evidence(c)
assert {x['requirement_id'] for x in c['requirement_checks']} == {'interface', 'append', 'replace_get', 'atomic_errors', 'scope_and_tests'}
assert c['run'] == json.loads((b / 'collection/collect-input.json').read_text())['run']
report = dict(schema_validation='passed', evidence_origin_check='passed', duplicate_key_check='passed', id_and_reference_check='passed',
              cutoff_time_check='passed', evidence_path_check='passed', evidence_references_checked=evidence_count,
              platform_tasks_deduplicated=len(task_ids), output_file='collection/verification/candidate.json')
(v / 'validation.log').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
