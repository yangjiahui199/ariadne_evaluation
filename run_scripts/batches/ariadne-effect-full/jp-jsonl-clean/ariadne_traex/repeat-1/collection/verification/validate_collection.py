import collections
import datetime
import json
import pathlib

import jsonschema

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())

def no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise ValueError('duplicate JSON key: ' + k)
        d[k] = v
    return d

x = json.loads(pathlib.Path(I['output_file']).read_text(), object_pairs_hook=no_duplicates)
schema = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run'] == I['run']
attempts = {a['attempt_id']: a for a in x['stage_attempts']}
assert len(attempts) == len(x['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(a['task_id'] is not None for a in attempts.values())
assert len({(u['session_id'], u['call_id']) for u in x['model_usage']}) == len(x['model_usage'])

def t(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

for a in attempts.values():
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]: assert t(x['run']['started_at']) <= t(a[field]) <= t(x['run']['ended_at'])
    if a['task_id']:
        assert t(a['submitted_at']) <= t(a['started_at']) <= t(a['finished_at']) <= t(a['result_observed_at'])
for d in x['deliveries']:
    assert t(d['window_opened_at']) <= t(d['cutoff_at']) <= t(x['run']['ended_at'])
    assert t(d['snapshot_at']) <= t(d['cutoff_at'])
    for ref in d['stage_refs']: assert ref['attempt_id'] in attempts
for trace in x['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']

def evidence_paths(o):
    if isinstance(o, dict):
        if 'path' in o and 'origin' in o:
            evidence_path = (R / o['path']).resolve()
            assert evidence_path.exists(), o['path']
            if o['origin'] == 'run':
                runtime_roots = [(R / source['path']).resolve() for source in I['sources']]
                assert any(evidence_path == root or root in evidence_path.parents for root in runtime_roots), 'non-runtime evidence marked as runtime: ' + str(evidence_path)
            elif o['origin'] == 'collector':
                verification_root = pathlib.Path(I['verification_dir']).resolve()
                assert evidence_path == verification_root or verification_root in evidence_path.parents, 'collector evidence outside verification_dir: ' + str(evidence_path)
        for value in o.values(): evidence_paths(value)
    elif isinstance(o, list):
        for value in o: evidence_paths(value)
evidence_paths(x)
scoring = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
assert {(q['delivery_id'], q['requirement_id']) for q in x['requirement_checks']} == {(d['delivery_id'], r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert x['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in x['model_usage'])
assert len(x['summary']['stage_attempt_elapsed_seconds']) == len(attempts)

report = dict(schema_valid=True, run_identity_matches_input=True, no_duplicate_keys=True, references_valid=True, evidence_paths_exist=True, evidence_origin_boundaries_valid=True, time_associations_valid=True, requirement_records_complete=True, attempts=len(attempts), platform_tasks=sum(a['task_id'] is not None for a in attempts.values()), usage_calls=len(x['model_usage']), wait_events={a['stage']: len(a['waits']) for a in x['ab_cd_wait_traces']}, requirement_status={q['requirement_id']: q['status'] for q in x['requirement_checks']}, summary=x['summary'])
(V / 'validation.log').write_text('command: python3 validate_collection.py\n' + json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print('Schema, run identity, IDs, references, times, evidence paths, origin boundaries and requirement coverage validated.')
