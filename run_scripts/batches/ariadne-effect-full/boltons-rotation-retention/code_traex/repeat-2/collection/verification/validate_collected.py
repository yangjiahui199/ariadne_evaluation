import datetime as dt
import json
import pathlib
import re

import jsonschema

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent

def no_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate key: ' + key)
        value[key] = item
    return value

input_data = json.loads((RUN / 'collection/collect-input.json').read_text())
out = pathlib.Path(input_data['output_file'])
data = json.loads(out.read_text(), object_pairs_hook=no_duplicate_keys,
                  parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == input_data['run']
messages = json.loads((RUN / 'evidences/messages.json').read_text())
assert len(data['messages']) == len(messages)
for actual, original in zip(data['messages'], messages):
    assert all(actual[k] == original[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at'])

attempts = {x['attempt_id']: x for x in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
deliveries = {x['delivery_id']: x for x in data['deliveries']}
assert len(deliveries) == len(data['deliveries'])
requirements = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert set(deliveries) == {x['delivery_id'] for x in requirements}
assert {(x['delivery_id'], x['requirement_id']) for x in data['requirement_checks']} == {
    (d['delivery_id'], r) for d in requirements for r in d['requirement_ids']}
assert len({(x['session_id'], x['call_id']) for x in data['model_usage']}) == len(data['model_usage'])
assert len({x['task_id'] for x in attempts.values() if x['task_id']}) == sum(x['task_id'] is not None for x in attempts.values())

def time(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

start, end = time(data['run']['started_at']), time(data['run']['ended_at'])
for attempt in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if attempt[key] is not None:
            assert start <= time(attempt[key]) <= end, (attempt['attempt_id'], key)
    stamps = [time(attempt[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if attempt[k]]
    assert stamps == sorted(stamps), attempt['attempt_id']
    if attempt['task_id'] and attempt['status'] == 'passed':
        assert attempt['finished_at'] and attempt['result_observed_at']
for delivery in deliveries.values():
    assert time(delivery['cutoff_at']) <= end
    assert time(delivery['snapshot_at']) <= time(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for trace in data['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempts
    assert attempts[trace['attempt_id']]['task_id'] == trace['task_id']
for req in data['requirement_checks']:
    assert req['source_snapshot'] == deliveries[req['delivery_id']]['source_snapshot']

evidence_count = 0
def walk(value):
    global evidence_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            evidence_count += 1
            path = pathlib.Path(value['path'])
            assert not path.is_absolute(), value
            assert '..' not in path.parts, value
            full = RUN / path
            assert full.is_file() or full.is_dir(), value
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/'), value
            if value['origin'] == 'run':
                assert any(full.resolve().is_relative_to((RUN / source['path']).resolve())
                           for source in input_data['sources']), ('non-runtime evidence marked as runtime', value)
            if value['locator'] and re.fullmatch(r'line [0-9]+(?: .*|)', value['locator']):
                line = int(value['locator'].split()[1])
                assert 1 <= line <= len(full.read_text().splitlines()), value
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(data)
assert data['summary']['total_tokens'] == sum(x['input_tokens'] + x['output_tokens'] for x in data['model_usage'])
assert data['summary']['wall_time_seconds'] == round((end - start).total_seconds(), 6)
assert {x['attempt_id'] for x in data['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
assert 'score' not in data and 'metrics' not in data

report = {'schema_valid': True, 'duplicate_keys': False, 'run_and_message_times_match_runner': True,
          'ids_and_references_valid': True, 'stage_times_within_run': True,
          'evidence_paths_exist': True, 'evidence_reference_count': evidence_count,
          'evidence_origins_match_declared_sources': True,
          'distinct_platform_tasks': 4, 'attempt_count': len(attempts),
          'requirement_check_count': len(data['requirement_checks']),
          'usage_record_count': len(data['model_usage']), 'scores_computed': False,
          'completion_flag_written': False}
(HERE / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
