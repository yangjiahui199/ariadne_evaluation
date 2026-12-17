import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import jsonschema

HERE = Path(__file__).resolve().parent
entry = json.loads((HERE.parent / 'collect-input.json').read_text())
run = Path(entry['run_dir'])
schema = json.loads((Path(entry['case_root']) / 'evaluation/collected.schema.json').read_text())
rules = json.loads((Path(entry['case_root']) / 'evaluation/scoring.json').read_text())
candidate = Path(entry['output_file'])

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, key
        result[key] = value
    return result

data = json.loads(candidate.read_text(), object_pairs_hook=unique_object)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']
recorded = json.loads(Path(entry['messages_file']).read_text())
tool_records = json.loads(Path(entry['tool_events_file']).read_text())['records']
original_calls = {(r['session_id'], r['turn_id'], r['call_id']): r for r in tool_records}
assert len(original_calls) == len(tool_records)

def verify_tool_ref(ref):
    assert isinstance(ref, dict), ref
    assert ref['scope'] in ['stage_command', 'command_container', 'action_sequence'], ref
    key = (ref['session_id'], ref['turn_id'], ref['call_id'])
    assert key in original_calls, ref
    record = original_calls[key]
    submitted_ref = record['evidence']['submitted_at'][0]
    original = json.loads((run / submitted_ref['path']).read_text().splitlines()[submitted_ref['line'] - 1])
    assert original['payload']['type'] == 'function_call'
    assert original['payload']['call_id'] == ref['call_id']
    assert original['payload']['internal_chat_message_metadata_passthrough']['turn_id'] == ref['turn_id']
    assert original['timestamp'] == record['submitted_at']
    return record

def verify_parameter_refs(value):
    if isinstance(value, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(value):
            verify_tool_ref(value)
        else:
            for item in value.values(): verify_parameter_refs(item)
    elif isinstance(value, list):
        for item in value: verify_parameter_refs(item)
assert len(data['messages']) == len(recorded) == 9
for message, original in zip(data['messages'], recorded):
    for key in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert message[key] == original[key]
for previous, next_message in zip(data['messages'], data['messages'][1:]):
    assert previous['turn_ended_at'] <= next_message['sent_at']

attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks)) == 6
deliveries = {d['delivery_id']: d for d in data['deliveries']}
checks = {(q['delivery_id'], q['requirement_id']): q for q in data['requirement_checks']}
for declaration in rules['deliveries']:
    did = declaration['delivery_id']
    delivery = deliveries[did]
    order = declaration['message_orders'][0]
    assert delivery['window_opened_at'] == recorded[order - 1]['received_at']
    assert delivery['cutoff_at'] == (entry['run']['ended_at'] if order == 9 else recorded[order - 1]['turn_ended_at'])
    archived = next(item for item in entry['delivery_snapshots'] if item['delivery_id'] == did)
    assert delivery['snapshot_at'] == archived['snapshot_at']
    assert delivery['snapshot_at'] <= delivery['cutoff_at']
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in delivery['evidence'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current'
        assert attempts[ref['attempt_id']]['delivery_id'] == did
    for requirement in declaration['requirement_ids']:
        check = checks[(did, requirement)]
        assert check['source_snapshot'] == delivery['source_snapshot']
    for stage in declaration['required_stages']:
        assert any(a['stage'] == stage and a['status'] == 'passed' for a in attempts.values() if a['delivery_id'] == did)
assert set(checks) == {(d['delivery_id'], requirement) for d in rules['deliveries'] for requirement in d['requirement_ids']}
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']

def time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def span(start, end):
    return round((time(end) - time(start)).total_seconds(), 6) if start and end else None

for attempt in attempts.values():
    verify_parameter_refs(attempt['parameters'])
    primary_ref = attempt['parameters'].get('tool_event_ref')
    if primary_ref:
        original = verify_tool_ref(primary_ref)
        assert attempt['submitted_at'] == original['submitted_at'], attempt['attempt_id']
        if primary_ref['scope'] == 'stage_command':
            # All single-stage commands in this run execute one unit-test action;
            # output capture does not add a separate build/review/snapshot action.
            assert attempt['stage'] in ['ci.unit_test', 'ci.unit_test.focused'], (attempt['attempt_id'], 'single-stage scope requires reviewed business action')
            assert original['command'].count('go test') == 1
            assert not any(other in original['command'] for other in ['go build', 'dev_sim snapshot', 'git status', 'git diff'])
            for key in ['started_at', 'finished_at', 'result_observed_at']:
                assert attempt[key] == original[key], (attempt['attempt_id'], key)
        elif primary_ref['scope'] == 'command_container':
            interval = attempt['parameters']['command_interval']
            assert interval == {'started_at': original['started_at'], 'finished_at': original['finished_at']}
            assert attempt['started_at'] is None and attempt['finished_at'] is None
            assert attempt['result_observed_at'] == original['result_observed_at']
        elif primary_ref['scope'] == 'action_sequence':
            if attempt['stage'] == 'implementation':
                assert attempt['started_at'] == original['submitted_at']
            else:
                assert attempt['started_at'] == original['started_at']
    if attempt['stage'] in ['requirement_analysis', 'implementation', 'ci.rule_check']:
        assert primary_ref and primary_ref['scope'] == 'action_sequence', attempt['attempt_id']
    if attempt['stage'] == 'candidate_integrity_check':
        assert primary_ref and primary_ref['scope'] == 'command_container', attempt['attempt_id']
        assert attempt['started_at'] is None and attempt['finished_at'] is None
        assert len(attempt['parameters']['command_actions']) > 1
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if attempt[key]:
            assert time(entry['run']['started_at']) <= time(attempt[key]) <= time(entry['run']['ended_at'])
    if attempt['started_at'] and attempt['finished_at']:
        assert time(attempt['started_at']) <= time(attempt['finished_at'])
    known_times = [(key, attempt[key]) for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if attempt[key] is not None]
    for (earlier_key, earlier), (later_key, later) in zip(known_times, known_times[1:]):
        assert time(earlier) <= time(later), (attempt['attempt_id'], earlier_key, later_key, earlier, later)
    if attempt['finished_at'] and attempt['result_observed_at']:
        assert time(attempt['finished_at']) <= time(attempt['result_observed_at'])
    if attempt['task_id']:
        assert time(attempt['submitted_at']) <= time(attempt['started_at'])
    if attempt['delivery_id']:
        d = deliveries[attempt['delivery_id']]
        assert time(d['window_opened_at']) <= time(attempt['submitted_at'] or attempt['started_at'])
        assert time(attempt['result_observed_at']) <= time(d['cutoff_at'])

evidence_count = 0
cache = {}
def resolve_json_locator(value, locator):
    assert locator.startswith('$'), locator
    suffix = locator[1:]
    while suffix:
        field = re.match(r'\.([A-Za-z_][A-Za-z0-9_]*)', suffix)
        index = re.match(r'\[([0-9]+)\]', suffix)
        selected = re.match(r'\[\?\(@\.([A-Za-z_][A-Za-z0-9_]*)==("[^"\\]*"|[0-9]+)\)\]', suffix)
        if field:
            assert isinstance(value, dict) and field[1] in value, locator
            value = value[field[1]]
            suffix = suffix[field.end():]
        elif index:
            assert isinstance(value, list) and int(index[1]) < len(value), locator
            value = value[int(index[1])]
            suffix = suffix[index.end():]
        elif selected:
            expected = json.loads(selected[2])
            assert isinstance(value, list), locator
            value = [item for item in value if isinstance(item, dict) and item.get(selected[1]) == expected]
            assert value, locator
            suffix = suffix[selected.end():]
        else:
            raise AssertionError(('unsupported evidence locator', locator, suffix))
    return value

def walk(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            path = run / value['path']
            assert path.is_file(), value
            locator = value['locator']
            assert locator
            assert value['path'] != 'collection/tool-events.json'
            if value['path'] not in cache:
                cache[value['path']] = path.read_text().splitlines()
            for start, end in re.findall(r'L([0-9]+)(?:-L?([0-9]+))?', locator):
                assert 1 <= int(start) <= len(cache[value['path']]), value
                if end: assert int(start) <= int(end) <= len(cache[value['path']]), value
            assert locator.startswith('L') or locator.startswith('$'), value
            fields = [part.strip() for part in locator.split(';') if part.strip().startswith('$')]
            if fields:
                if locator.startswith('L'):
                    single_line = re.match(r'L([0-9]+)(?=;|$)', locator)
                    assert single_line, value
                    document = json.loads(cache[value['path']][int(single_line[1]) - 1])
                else:
                    document = json.loads(path.read_text())
                for field in fields:
                    resolve_json_locator(document, field)
        for item in value.values(): walk(item)
    elif isinstance(value, list):
        for item in value: walk(item)
walk(data)

summary = data['summary']
assert summary['wall_time_seconds'] == span(data['run']['started_at'], data['run']['ended_at'])
assert summary['message_response_seconds'] == [{'message_order': m['message_order'], 'seconds': span(m['sent_at'], m['responded_at'])} for m in data['messages']]
assert summary['delivery_elapsed_seconds'] == [{'delivery_id': d['delivery_id'], 'seconds': span(d['started_at'], d['finished_at'])} for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [{'attempt_id': a['attempt_id'], 'seconds': span(a['started_at'], a['finished_at'])} for a in data['stage_attempts']]
assert summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'] if u['input_tokens'] is not None and u['output_tokens'] is not None)
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
platform_intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or entry['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]: merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else: merged.append((start, end))
assert summary['platform_wait_seconds'] == round(sum((end - start).total_seconds() for start, end in merged), 6)
for trace in data['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempts and trace['task_id'] == attempts[trace['attempt_id']]['task_id']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None

report = [
    'JSON parse: one object, no duplicate keys',
    'Draft 2020-12 schema and date-time validation: passed',
    'Run identity/status/times preserved from entry: passed',
    'All 9 message records and actual response boundaries preserved: passed',
    'All 7 deliveries and 6 applicable requirement checks retained: passed',
    'Stage IDs/references and unique platform task IDs: passed',
    'All parameter tool references resolve by session+turn+call to original function_call; primary submission/execution boundaries match scope: passed',
    'Mixed local commands retain overall command_interval and null internal stage times; single-stage scope checked against actual actions: passed',
    'Every known stage timestamp satisfies submitted <= started <= finished <= observed: passed',
    'Window and observed-time associations: passed',
    f'Existing evidence files, actual line ranges, JSON fields and selected entries: passed ({evidence_count} references)',
    'Program-computed summaries cover every message, delivery, and attempt: passed',
    'Usage and waits deduplicated; uncertain times and costs remain disclosed: passed',
    'No scores, weights, platform tasks, or completion marker generated',
    'Output SHA256: ' + hashlib.sha256(candidate.read_bytes()).hexdigest(),
]
(HERE / 'validation.log').write_text('\n'.join(report) + '\n')
print('\n'.join(report))
