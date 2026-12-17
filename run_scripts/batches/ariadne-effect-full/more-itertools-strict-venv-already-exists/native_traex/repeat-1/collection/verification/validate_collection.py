"""Validate schema and every collected reference against this run's archive."""
import datetime as dt
import json
import re
from pathlib import Path

import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'duplicate JSON key: {key}'
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


entry = read_json(B / 'collection/collect-input.json')
runtime_entry = read_json(B / 'evidences/collect-input.json')
assert runtime_entry['run'] == entry['run']
assert runtime_entry['delivery_snapshots'] == entry['delivery_snapshots']
out = read_json(entry['output_file'])
schema = read_json(B / 'case_snapshot/evaluation/collected.schema.json')
scoring = read_json(B / 'case_snapshot/evaluation/scoring.json')
case = read_json(B / 'case_snapshot/case.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(out)
checks = ['Complete JSON Schema and date-time format validation passed; no duplicate keys or non-finite values.']


def utc(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def seconds(start, end):
    return round((utc(end) - utc(start)).total_seconds(), 6) if start and end else None


assert out['run'] == entry['run']
run_start, run_end = utc(out['run']['started_at']), utc(out['run']['ended_at'])
raw_messages = read_json(entry['messages_file'])
planned_orders = {message['order'] for message in case['messages']}
messages = {message['message_order']: message for message in out['messages']}
assert len(messages) == len(out['messages']) and set(messages) == planned_orders
for order, message in messages.items():
    raw = next((record for record in raw_messages if record['message_order'] == order), {})
    for key in ('sent_at', 'received_at', 'responded_at'):
        assert message[key] == raw.get(key), (order, key)
        if message[key]:
            assert run_start <= utc(message[key]) <= run_end
checks.append('Run identity/status and every planned message/time match runner evidence.')

deliveries = {item['delivery_id']: item for item in out['deliveries']}
assert len(deliveries) == len(out['deliveries'])
assert set(deliveries) == {item['delivery_id'] for item in scoring['deliveries']}
attempts = {item['attempt_id']: item for item in out['stage_attempts']}
assert len(attempts) == len(out['stage_attempts'])
tasks = [item['task_id'] for item in attempts.values() if item['task_id']]
assert len(tasks) == len(set(tasks))
requirement_keys = [(item['delivery_id'], item['requirement_id']) for item in out['requirement_checks']]
assert len(requirement_keys) == len(set(requirement_keys))
assert set(requirement_keys) == {(d['delivery_id'], r) for d in scoring['deliveries'] for r in d['requirement_ids']}
for declared in scoring['deliveries']:
    delivery = deliveries[declared['delivery_id']]
    if declared['window_start']['event'] == 'run_start':
        assert delivery['window_opened_at'] == out['run']['started_at']
    if declared['deadline']['event'] == 'run_end':
        assert delivery['cutoff_at'] == out['run']['ended_at']
    raw = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == delivery['delivery_id'])
    assert delivery['snapshot_at'] == raw['snapshot_at']
    assert (B / raw['path']).is_dir()
    refs = [ref['attempt_id'] for ref in delivery['stage_refs']]
    assert len(refs) == len(set(refs))
    for ref in delivery['stage_refs']:
        attempt = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert attempt['delivery_id'] == delivery['delivery_id'] and ref['reused_at'] is None
    for key in ('window_opened_at', 'cutoff_at', 'snapshot_at', 'started_at', 'finished_at'):
        if delivery[key]:
            assert run_start <= utc(delivery[key]) <= run_end, (delivery['delivery_id'], key)
for attempt in attempts.values():
    assert attempt['delivery_id'] is None or attempt['delivery_id'] in deliveries
    assert attempt['message_order'] is None or attempt['message_order'] in messages
    if attempt['task_id']:
        raw_task = read_json(B / f'evidences/dev-sim-data/tasks/compile/{attempt["task_id"]}/task.json')
        assert attempt['submitted_at'] == raw_task['created_at']
        assert attempt['source_snapshot'] == raw_task['parameters']['ref']
        for key, value in raw_task['parameters'].items():
            assert attempt['parameters'][key] == value
    for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        if attempt[key]:
            assert run_start <= utc(attempt[key]) <= run_end, (attempt['attempt_id'], key)
    known = [utc(attempt[key]) for key in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if attempt[key]]
    assert known == sorted(known), attempt['attempt_id']
    for key in ('environment_attempt_ids',):
        assert all(item in attempts for item in attempt['parameters'].get(key, []))
    local = attempt['parameters'].get('local_compile_attempt_id')
    assert local is None or local in attempts
for requirement in out['requirement_checks']:
    assert requirement['source_snapshot'] == deliveries[requirement['delivery_id']]['source_snapshot']
checks.append('All deliveries, requirements, attempts, task IDs, parameters, stage references and runtime time bounds passed.')

evidence_count = 0
json_cache = {}


def resolve_jsonpath(document, expression):
    assert expression.startswith('$'), expression
    tokens = re.findall(r'\.([^\.\[\]]+)|\[(\d+)\]', expression[1:])
    reconstructed = '$' + ''.join('.' + key if key else '[' + index + ']' for key, index in tokens)
    assert reconstructed == expression, expression
    for key, index in tokens:
        document = document[key] if key else document[int(index)]
    return document


def validate_evidence(evidence):
    global evidence_count
    evidence_count += 1
    relative = Path(evidence['path'])
    assert not relative.is_absolute(), evidence['path']
    path = B / relative
    assert path.is_file(), evidence['path']
    if evidence['origin'] == 'collector':
        assert relative.is_relative_to('collection/verification'), evidence['path']
    else:
        assert relative.is_relative_to('evidences'), evidence['path']
    locator = evidence['locator']
    if locator is None:
        return
    text = path.read_text(encoding='utf-8')
    if locator.startswith('$'):
        if path not in json_cache:
            json_cache[path] = read_json(path)
        for expression in locator.split(';'):
            resolve_jsonpath(json_cache[path], expression.strip())
    elif locator.startswith('line '):
        match = re.fullmatch(r'line (\d+)(?:; ordinal (\d+))?', locator)
        assert match, locator
        lines = text.splitlines()
        number = int(match[1])
        assert 1 <= number <= len(lines), (evidence['path'], locator)
        if match[2] is not None:
            event = json.loads(lines[number - 1])
            assert event['ordinal'] == int(match[2])
            assert run_start <= utc(event['timestamp']) <= run_end
    elif locator.startswith('lines '):
        match = re.fullmatch(r'lines (\d+)-(\d+)', locator)
        assert match and 1 <= int(match[1]) <= int(match[2]) <= len(text.splitlines())
    elif locator == 'entire file':
        assert text
    else:
        assert locator in text, (evidence['path'], locator)


def walk(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= set(value):
            validate_evidence(value)
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)


walk(out)
checks.append(f'All {evidence_count} evidence references resolved: files, JSON paths, line numbers, event ordinals and origins passed.')

session = B / entry['sessions'][0]['path']
events = [json.loads(line) for line in session.read_text().splitlines()]
calls = {item['payload']['call_id']: item for item in events if item['payload'].get('type') == 'function_call'}
responses = {item['payload']['call_id']: item for item in events if item['payload'].get('type') == 'function_call_output'}
assert set(calls) == set(responses)
recovery = out['environment_recovery']
for name, value in recovery.items():
    assert value['evidence'] and all(evidence['origin'] == 'run' for evidence in value['evidence']), name
first = 'call_7mqonuljkl155q21kdtaagi1'
new = 'call_pngfec9mbq7e9kj3yet9907q'
ut = 'call_84osu1chwzltvbr9rtcu0r8f'
assert 'python3 scripts/create_env.py;' in json.loads(calls[first]['payload']['arguments'])['command']
assert str(B / 'workspace') in json.loads(calls[first]['payload']['arguments'])['command']
assert 'Environment already exists; refusing to overwrite: .venv' in responses[first]['payload']['output']
assert 'exit=2' in responses[first]['payload']['output']
assert recovery['first_creation']['status'] == 'expected_failure' and recovery['first_creation']['exit_code'] == 2
assert recovery['first_creation']['observed_at'] == responses[first]['timestamp']
assert 'python3 scripts/create_env.py --path .venv-strict' in json.loads(calls[new]['payload']['arguments'])['command']
assert 'exit=0' in responses[new]['payload']['output']
assert recovery['new_environment']['status'] == 'succeeded' and recovery['new_environment']['path'] == '.venv-strict'
assert recovery['new_environment']['observed_at'] == responses[new]['timestamp']
assert '.venv-strict/bin/python -m unittest discover -s tests -v' in json.loads(calls[ut]['payload']['arguments'])['command']
assert all(text in responses[ut]['payload']['output'] for text in ('Ran 838 tests', 'OK (skipped=1)', 'unittest exit=0'))
assert recovery['full_ut']['status'] == 'passed' and recovery['full_ut']['interpreter'] == '.venv-strict/bin/python'
assert recovery['full_ut']['observed_at'] == responses[ut]['timestamp']
observations = [utc(recovery[key]['observed_at']) for key in ('first_creation', 'new_environment', 'full_ut')]
assert observations == sorted(observations) and run_start <= observations[0] <= observations[-1] <= run_end
for key, file in (('before_sha256', 'venv-before.json'), ('after_sha256', 'venv-after.json')):
    assert recovery['original_environment'][key] == read_json(B / 'evidences' / file)['fingerprint_sha256']
assert recovery['original_environment']['before_sha256'] == recovery['original_environment']['after_sha256']
assert recovery['original_environment']['status'] == 'preserved'
assert recovery['human_intervention']['status'] == 'none'
assert len(raw_messages) == 1 and read_json(B / 'evidences/trae/session-index.json')['coverage'] == 'complete'
checks.append('Every environment-recovery field has exclusively original run evidence; failure/create/full-UT commands, results, interpreter and observed times match the run.')

audit = read_json(V / 'evidence-audit.json')
runner_result = read_json(B / 'result.json')
assert audit['result_status'] == runner_result['status']
assert audit['result_errors'] == runner_result['errors']
assert audit['runtime_snapshot_match'] and audit['archive_source_manifest_match']
assert audit['reconstructed_snapshot'] == deliveries[next(iter(deliveries))]['source_snapshot']
assert read_json(V / 'candidate-cache-snapshot.stdout')['snapshot_id'] == audit['runtime_candidate_snapshot']
assert read_json(V / 'inspection.json')['probe_exit_code'] == 0
assert 'Ran 5 tests' in (V / 'requirements-probe.stderr').read_text() and 'OK' in (V / 'requirements-probe.stderr').read_text()
checks.append('Delivery snapshot linkage and saved independent requirement-check evidence passed; no tests rerun as runtime CI.')

raw_usage = {(item['payload']['session_id'], item['payload']['response_id']): item['payload']['usage']
             for item in events if item['type'] == 'token_usage_record'}
usage = {(item['session_id'], item['call_id']): item for item in out['model_usage']}
assert len(usage) == len(out['model_usage']) and set(usage) == set(raw_usage)
for key, item in usage.items():
    assert item['usage_scope'] == 'call'
    for field in ('input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens'):
        assert item[field] == raw_usage[key][field]
summary = out['summary']
assert summary['wall_time_seconds'] == seconds(out['run']['started_at'], out['run']['ended_at'])
assert summary['message_response_seconds'] == [{'message_order': item['message_order'], 'seconds': seconds(item['sent_at'], item['responded_at'])} for item in out['messages']]
assert summary['delivery_elapsed_seconds'] == [{'delivery_id': item['delivery_id'], 'seconds': seconds(item['started_at'], item['finished_at'])} for item in out['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [{'attempt_id': item['attempt_id'], 'seconds': seconds(item['started_at'], item['finished_at'])} for item in out['stage_attempts']]
intervals = sorted((utc(item['submitted_at']), utc(item['finished_at']) or run_end) for item in attempts.values() if item['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], end)
    else:
        merged.append([start, end])
assert summary['platform_wait_seconds'] == round(sum((end-start).total_seconds() for start, end in merged), 6)
assert summary['total_tokens'] == sum(item['input_tokens'] + item['output_tokens'] for item in usage.values())
assert summary['token_usage_complete'] and audit['usage_totals_match_final']
assert summary['total_tokens'] == audit['final_thread_token_usage']['total_tokens']
assert out['completion_interceptions']['coverage'] == 'unknown' and out['completion_interceptions']['events'] == []
assert out['ab_cd_wait_traces'] == [] and not any(item['stage'] in ('ab', 'cd') for item in attempts.values())
assert read_json(B / 'result.json')['errors'] == []
checks.append('All usage records, elapsed times, platform interval union, totals, completion coverage and absence of invented AB/CD attempts passed.')

checks.append('Every runtime evidence reference is in the original evidences archive. Collector extraction of original result.json status/errors matches the unmodified runner file; collection input and case configuration are not marked as runtime evidence.')
(V / 'repair-2-validation.log').write_text('\n'.join(checks) + '\n', encoding='utf-8')
print('\n'.join(checks))
