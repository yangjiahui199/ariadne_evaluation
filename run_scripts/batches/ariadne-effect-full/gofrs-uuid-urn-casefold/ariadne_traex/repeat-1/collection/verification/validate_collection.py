import json
from pathlib import Path
from datetime import datetime
from collections import Counter
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
def unique_object(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, f'duplicate JSON key: {k}'
        d[k] = v
    return d

def reject_constant(value):
    raise ValueError('nonfinite JSON constant: ' + value)

data = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique_object, parse_constant=reject_constant)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, [(list(e.path), e.message) for e in errors]
input_data = json.loads((B / 'collection/collect-input.json').read_text())
assert data['run'] == input_data['run']
assert Path(input_data['output_file']) == V / 'candidate.json'
raw_messages = json.loads((B / 'evidences/messages.json').read_text())
for a, b in zip(data['messages'], raw_messages):
    for k in ('message_order', 'sent_at', 'received_at', 'responded_at'):
        assert a[k] == b[k]

attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(set(task_ids)) == len(task_ids)
deliveries = {d['delivery_id']: d for d in data['deliveries']}
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
assert set(deliveries) == {d['delivery_id'] for d in scoring['deliveries']}
def date(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
start, end = date(data['run']['started_at']), date(data['run']['ended_at'])
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    ts = [date(a[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')]
    assert all(start <= t <= end for t in ts if t)
    nonnull = [t for t in ts if t]
    assert nonnull == sorted(nonnull), a['attempt_id']
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'
        assert all(ts)
for d in deliveries.values():
    assert date(d['window_opened_at']) == start
    assert date(d['cutoff_at']) == end
    assert date(d['snapshot_at']) <= end
    assert date(d['finished_at']) <= end
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None

for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert (trace['task_id'], trace['stage']) == (a['task_id'], a['stage'])
    ids = [w['wait_id'] for w in trace['waits']]
    assert len(ids) == len(set(ids))
    for w in trace['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
expected_checks = {(d['delivery_id'], rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
actual_checks = [(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']]
assert len(actual_checks) == len(set(actual_checks))
assert set(actual_checks) == expected_checks
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

evidence_count = 0
evidence_paths = set()
def walk(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            p = Path(obj['path'])
            assert not p.is_absolute(), obj
            assert '..' not in p.parts, obj
            assert (B / p).is_file(), obj
            assert p.parts[0] in ('evidences', 'collection'), obj
            if obj['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification'), obj
            else:
                assert p.parts[0] == 'evidences', 'non-runtime evidence marked as runtime: ' + str(p)
            evidence_count += 1
            evidence_paths.add(str(p))
        for v in obj.values():
            walk(v)
    elif isinstance(obj, list):
        for v in obj:
            walk(v)
walk(data)
acceptance = json.loads((V / 'acceptance-results.json').read_text())
assert len(acceptance) == 5 and all(x['exit_code'] == 0 for x in acceptance)
scope = json.loads((V / 'scope-inspection.json').read_text())
assert scope['matches_run_review_manifest']
assert scope['added'] == ['codec_urn_casefold_test.go']
assert scope['removed'] == [] and scope['changed'] == ['codec.go']
audit = json.loads((V / 'coverage-audit.json').read_text())
assert audit['root_events']['continuous_sequences']
assert audit['paired_call_ids'] and audit['input_agent_sessions_all_present']
assert audit['runtime_usage_agent_sessions_all_present']
report = {
    'schema_valid': True, 'single_json_object': True,
    'run_identity_and_message_times_match_input': True,
    'id_references_valid': True, 'stage_times_within_run': True,
    'all_evidence_files_exist': True, 'evidence_references': evidence_count,
    'evidence_origin_matches_source_location': True,
    'distinct_evidence_files': len(evidence_paths),
    'independent_acceptance_commands': len(acceptance),
    'stage_attempts': len(attempts), 'unique_platform_tasks': len(task_ids),
    'wait_events_by_stage': {t['stage']: len(t['waits']) for t in data['ab_cd_wait_traces']},
    'usage_calls': len(data['model_usage']),
    'note': 'Only schema, evidence integrity and factual associations checked; no scoring and no completion marker.'
}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
