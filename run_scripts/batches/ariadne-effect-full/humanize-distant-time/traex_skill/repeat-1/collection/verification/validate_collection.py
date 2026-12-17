from datetime import datetime
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
entry = json.loads((RUN / 'collection/collect-input.json').read_text())
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
criteria = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())

def no_duplicates(items):
    result = {}
    for key, value in items:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError('Non-finite JSON value: ' + value)

result = json.loads(Path(entry['output_file']).read_text(), object_pairs_hook=no_duplicates, parse_constant=reject_constant)
validator = Draft202012Validator(schema, format_checker=FormatChecker())
errors = sorted(validator.iter_errors(result), key=lambda error: str(list(error.path)))
for error in errors:
    print(list(error.path), error.message)
assert not errors, 'Schema validation failed'
print('Schema validation passed (Draft 2020-12, date-time format checks, no duplicate keys/non-finite numbers).')
assert result['run'] == entry['run']
assert len(result['deliveries']) == len(criteria['deliveries']) == 1
assert {row['message_order'] for row in result['messages']} == {1}
attempts = {row['attempt_id']: row for row in result['stage_attempts']}
assert len(attempts) == len(result['stage_attempts'])
assert len({row['task_id'] for row in attempts.values() if row['task_id']}) == sum(row['task_id'] is not None for row in attempts.values())
def time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))
cutoff = time(entry['run']['ended_at'])
for delivery in result['deliveries']:
    assert delivery['window_opened_at'] == entry['run']['started_at']
    assert delivery['cutoff_at'] == entry['run']['ended_at']
    assert time(delivery['snapshot_at']) <= cutoff
    assert time(delivery['finished_at']) <= cutoff
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
        assert attempts[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
for attempt in attempts.values():
    known_times = [attempt[key] for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if attempt[key] is not None]
    assert all(time(value) <= cutoff for value in known_times)
    assert all(time(a) <= time(b) for a,b in zip(known_times, known_times[1:])), attempt['attempt_id']
    if attempt['task_id']:
        assert attempt['task_id'] == attempt['attempt_id']
        assert attempt['platform_status'] == 'succeeded'
for trace in result['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert (trace['stage'],trace['task_id']) == (attempt['stage'],attempt['task_id'])
    assert len({row['wait_id'] for row in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None
assert {(row['delivery_id'],row['requirement_id']) for row in result['requirement_checks']} == {
    (delivery['delivery_id'],rid) for delivery in criteria['deliveries'] for rid in delivery['requirement_ids']}
assert len(result['requirement_checks']) == 5
assert len({(row['session_id'],row['call_id']) for row in result['model_usage']}) == len(result['model_usage'])
assert result['summary']['total_tokens'] == sum(row['input_tokens']+row['output_tokens'] for row in result['model_usage'])
evidence_count = 0
def check_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        for key,value in obj.items():
            if key == 'evidence':
                for ev in value:
                    path = Path(ev['path'])
                    assert not path.is_absolute(), path
                    assert (RUN / path).exists(), path
                    if ev['origin'] == 'collector':
                        assert str(path).startswith('collection/verification/'), path
                    elif ev['origin'] == 'run':
                        assert any((RUN / path).resolve().is_relative_to((RUN / source['path']).resolve()) for source in entry['sources']), 'Non-runtime evidence marked as runtime: ' + str(path)
                    evidence_count += 1
            else:
                check_evidence(value)
    elif isinstance(obj,list):
        for item in obj:
            check_evidence(item)
check_evidence(result)
print('Run identity, message/delivery windows, attempt/task IDs, stage/wait references, chronological associations, evidence paths and token sums passed.')
print(json.dumps({'deliveries':len(result['deliveries']), 'stage_attempts':len(attempts),
    'requirements':len(result['requirement_checks']), 'wait_events':sum(len(row['waits']) for row in result['ab_cd_wait_traces']),
    'usage_records':len(result['model_usage']), 'evidence_references':evidence_count}, ensure_ascii=False))
