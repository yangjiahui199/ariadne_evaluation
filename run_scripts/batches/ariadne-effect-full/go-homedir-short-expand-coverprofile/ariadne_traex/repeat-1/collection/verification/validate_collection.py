import datetime
import hashlib
import json
import pathlib

import jsonschema

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
entry = json.loads((b / 'collection/collect-input.json').read_text())
output = pathlib.Path(entry['output_file'])
schema_file = pathlib.Path(entry['case_root']) / 'evaluation/collected.schema.json'

def unique_keys(pairs):
    result = {}
    for k, val in pairs:
        if k in result:
            raise ValueError('Duplicate JSON key: ' + k)
        result[k] = val
    return result

def reject_constant(s):
    raise ValueError('Invalid JSON constant: ' + s)

data = json.loads(output.read_text(), object_pairs_hook=unique_keys,
                  parse_constant=reject_constant)
schema = json.loads(schema_file.read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(data)
T = lambda t: datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
assert data['run'] == entry['run']
start, end = T(data['run']['started_at']), T(data['run']['ended_at'])
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(bool(a['task_id']) for a in attempts.values())
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
declarations = json.loads((pathlib.Path(entry['case_root']) / 'evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in declarations}
for d in data['deliveries']:
    assert T(d['window_opened_at']) <= T(d['cutoff_at']) <= end
    assert T(d['snapshot_at']) <= T(d['cutoff_at'])
    assert T(d['finished_at']) <= T(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
    expected = next(x for x in declarations if x['delivery_id'] == d['delivery_id'])['requirement_ids']
    actual = [r['requirement_id'] for r in data['requirement_checks'] if r['delivery_id'] == d['delivery_id']]
    assert sorted(actual) == sorted(expected)
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert start <= T(a[key]) <= end
    if a['task_id']:
        assert T(a['submitted_at']) <= T(a['started_at']) <= T(a['finished_at']) <= T(a['result_observed_at'])
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']

evidence = []
def visit(x):
    if isinstance(x, dict):
        if 'evidence' in x:
            evidence.extend(x['evidence'])
        for val in x.values():
            visit(val)
    elif isinstance(x, list):
        for val in x:
            visit(val)
visit(data)
runtime_roots = [(b / source['path']).resolve() for source in entry['sources']]
runtime_roots.append(pathlib.Path(entry['workspace']).resolve())
for e in evidence:
    path = pathlib.Path(e['path'])
    path = path if path.is_absolute() else b / path
    assert path.is_file(), e
    if e['origin'] == 'collector':
        assert path.is_relative_to(v), e
    elif e['origin'] == 'run':
        assert any(path.resolve().is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime', e)
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
log = {
    'validated_output': str(output.relative_to(b)),
    'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
    'schema': str(schema_file.relative_to(b)),
    'schema_validation': 'passed',
    'duplicate_keys_and_finite_numbers': 'passed',
    'run_identity_message_times_delivery_requirements': 'passed',
    'unique_attempt_task_usage_and_wait_ids': 'passed',
    'stage_and_wait_reference_integrity': 'passed',
    'time_associations': 'passed',
    'evidence_paths_and_collector_origin': 'passed',
    'runtime_evidence_origins_match_run_sources': 'passed',
    'evidence_reference_count': len(evidence),
}
original_messages = json.loads(pathlib.Path(entry['messages_file']).read_text())
assert [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}
        for m in data['messages']] == [{k: m[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at']}
                                      for m in original_messages]
(v / 'schema-validation.log').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(log, ensure_ascii=False, indent=2))
