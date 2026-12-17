import json
import pathlib
import sys
from datetime import datetime

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'python-validator'))
import jsonschema

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result

def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value is not None else None

input_data = json.loads((B / 'collection/collect-input.json').read_text())
output = pathlib.Path(input_data['output_file'])
data = json.loads(output.read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == input_data['run']
archived_input = json.loads((B / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == input_data['run']
assert archived_input['delivery_snapshots'] == input_data['delivery_snapshots']
recorded_messages = json.loads((B / 'evidences/messages.json').read_text())
assert len(data['messages']) == len(recorded_messages)
for message, recorded in zip(data['messages'], recorded_messages):
    for key in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert message[key] == recorded[key], key
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(deliveries) == len(data['deliveries']) == len(rules['deliveries'])
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
start, end = timestamp(data['run']['started_at']), timestamp(data['run']['ended_at'])
for a in attempts.values():
    times = [timestamp(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert times == sorted(times), a['attempt_id']
    assert all(start <= t <= end for t in times), a['attempt_id']
    assert a['delivery_id'] in deliveries
    if a['status'] in ['queued', 'running']:
        assert a['finished_at'] is None
for d in deliveries.values():
    assert timestamp(d['window_opened_at']) == start
    assert timestamp(d['cutoff_at']) == end
    assert start <= timestamp(d['snapshot_at']) <= end
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
expected_checks = {(d['delivery_id'], r) for d in rules['deliveries'] for r in d['requirement_ids']}
actual_checks = {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']}
assert actual_checks == expected_checks
assert len(actual_checks) == len(data['requirement_checks'])
for c in data['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']
for t in data['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert t['task_id'] == a['task_id'] and t['stage'] == a['stage']
    for w in t['waits']:
        low, high = w['lower_bound_seconds'], w['upper_bound_seconds']
        assert low is None or high is None or 0 <= low <= high
usage = data['model_usage']
assert len(usage) == len({(u['session_id'], u['call_id']) for u in usage})
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in usage)

evidence_count = 0
def check_evidence(value):
    global evidence_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} == set(value):
            p = pathlib.Path(value['path'])
            assert not p.is_absolute(), value
            assert '..' not in p.parts, value
            assert (B / p).exists(), value
            if value['origin'] == 'collector':
                assert p.parts[:2] == ('collection', 'verification'), value
            elif value['origin'] == 'run':
                assert p.parts[0] == 'evidences', 'Non-runtime evidence marked as runtime: ' + str(p)
            if value['locator'] and value['locator'].startswith('line '):
                n = int(value['locator'].split()[1].rstrip(';'))
                assert 1 <= n <= len((B / p).read_text().splitlines()), value
            evidence_count += 1
        else:
            for x in value.values():
                check_evidence(x)
    elif isinstance(value, list):
        for x in value:
            check_evidence(x)

check_evidence(data)
archive = B / input_data['delivery_snapshots'][0]['path']
copy = V / 'candidate-workspace'
for p in archive.rglob('*'):
    if p.is_file():
        assert p.read_bytes() == (copy / p.relative_to(archive)).read_bytes(), p
assert (copy / 'zz_benchmark_probe_test.go').read_bytes() == (B / 'case_snapshot/evaluation/verify_test.go.txt').read_bytes()
report = {'schema': 'Draft 2020-12; case collected.schema.json', 'schema_valid': True,
          'unique_keys_and_ids': True, 'requirements_and_attempt_refs_valid': True,
          'run_and_message_times_from_runner': True, 'stage_times_within_run_and_ordered': True,
          'evidence_paths_exist': True, 'collector_evidence_confined_to_verification': True,
          'runtime_evidence_confined_to_original_archive': True,
          'archived_runner_metadata_matches_input': True,
          'evidence_reference_count': evidence_count, 'candidate_copy_matches_archive': True,
          'output_file': str(output.relative_to(B)), 'completion_marker_written': False}
log = V / 'collection-validation.log'
log.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
