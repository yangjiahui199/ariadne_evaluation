"""Read-only validation of the collected candidate and this run's source references."""
import calendar
import collections
import datetime
from decimal import Decimal
import json
import pathlib
import re

import jsonschema

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
INPUT = json.loads((R / 'collection/collect-input.json').read_text())
CASE = json.loads((R / 'case_snapshot/case.json').read_text())
SCORING = json.loads((R / 'case_snapshot/evaluation/scoring.json').read_text())
SCHEMA = json.loads((R / 'case_snapshot/evaluation/collected.schema.json').read_text())
CACHE = {}
CHECKS = []


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate JSON key', key)
        result[key] = value
    return result


def load(text):
    return json.loads(text, object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def content(path):
    if path not in CACHE:
        resolved = (R / path).resolve()
        assert resolved.is_relative_to(R.resolve()), ('outside this run', path)
        CACHE[path] = resolved.read_text()
    return CACHE[path]


def stamp(value):
    whole, fraction = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', value).groups()
    epoch = calendar.timegm(datetime.datetime.strptime(whole, '%Y-%m-%dT%H:%M:%S').timetuple())
    return Decimal(epoch) + Decimal('0.' + (fraction or '0'))


def duration(start, end):
    return stamp(end) - stamp(start) if start and end else None


def equal_seconds(actual, expected):
    if expected is None:
        assert actual is None
    else:
        assert actual is not None and abs(Decimal(str(actual)) - expected) <= Decimal('0.000000001'), (actual, expected)


def field_exists(value, expression):
    for name, index in re.findall(r'\.([a-zA-Z_][a-zA-Z_0-9]*)|\[(\d+)\]', expression):
        if name:
            if not isinstance(value, dict) or name not in value:
                return False
            value = value[name]
        else:
            if not isinstance(value, list) or int(index) >= len(value):
                return False
            value = value[int(index)]
    return True


evidence_count = 0
json_field_count = 0


def audit_evidence(reference):
    global evidence_count, json_field_count
    evidence_count += 1
    path = reference['path']
    locator = reference['locator']
    assert locator
    assert path != 'collection/tool-events.json'
    if path.startswith('collection/verification/'):
        assert reference['origin'] == 'collector'
    text = content(path)
    lines = text.splitlines()
    selected = []
    for start, end in re.findall(r'\bL(\d+)(?:-L(\d+))?', locator):
        start, end = int(start), int(end or start)
        assert 1 <= start <= end <= len(lines), (path, locator)
        selected += lines[start - 1:end]
    expressions = re.findall(r'\$(?:(?:\.[a-zA-Z_][a-zA-Z_0-9]*)|(?:\[\d+\]))*', locator)
    if expressions:
        if path.endswith('.jsonl'):
            assert selected, (path, locator)
            documents = [load(line) for line in selected]
        else:
            documents = [load(text)]
        for expression in expressions:
            json_field_count += 1
            assert any(field_exists(document, expression) for document in documents), (path, locator, expression)
    call_match = re.search(r'\bcall_id=([^;\s]+)', locator)
    if call_match:
        documents = [load(line) for line in selected]
        assert any(document.get('payload', {}).get('call_id') == call_match[1]
                   or document.get('payload', {}).get('item', {}).get('id') == call_match[1]
                   for document in documents), (path, locator)


def traverse(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            audit_evidence(value)
        for child in value.values():
            traverse(child)
    elif isinstance(value, list):
        for child in value:
            traverse(child)


C = load(pathlib.Path(INPUT['output_file']).read_text())
jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(C)
CHECKS.append('JSON object, duplicate keys, all schema fields and formats: passed')
traverse(C)
CHECKS.append(f'all evidence paths, original line ranges, JSON fields and call identities: passed ({evidence_count} references, {json_field_count} JSON fields)')
assert C['run'] == INPUT['run']
assert {m['message_order'] for m in C['messages']} == {m['order'] for m in CASE['messages']}
messages = {m['message_order']: m for m in C['messages']}
for m in load(content('evidences/messages.json')):
    for key in ['sent_at', 'received_at', 'responded_at']:
        assert messages[m['message_order']][key] == m[key]
deliveries = {d['delivery_id']: d for d in C['deliveries']}
assert len(deliveries) == len(C['deliveries']) == len(SCORING['deliveries'])
attempts = {a['attempt_id']: a for a in C['stage_attempts']}
assert len(attempts) == len(C['stage_attempts'])
tool_records = load(content('collection/tool-events.json'))['records']
tool_map = {(record['session_id'], record['turn_id'], record['call_id']): record for record in tool_records}


def verify_tool_parameters(value):
    if isinstance(value, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= value.keys():
            key = tuple(value[k] for k in ['session_id', 'turn_id', 'call_id'])
            assert key in tool_map, key
            assert value['scope'] in ['stage_command', 'command_container', 'action_sequence']
        if 'tool_event_ref' in value and 'command_interval' in value:
            reference = value['tool_event_ref']
            record = tool_map[tuple(reference[k] for k in ['session_id', 'turn_id', 'call_id'])]
            for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
                assert value['command_interval'][k] == record[k]
        for child in value.values():
            verify_tool_parameters(child)
    elif isinstance(value, list):
        for child in value:
            verify_tool_parameters(child)


for a in attempts.values():
    verify_tool_parameters(a['parameters'])
    if a['task_id'] is not None:
        continue
    reference = a['parameters']['tool_event_ref']
    record = tool_map[tuple(reference[k] for k in ['session_id', 'turn_id', 'call_id'])]
    if reference['scope'] == 'command_container':
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        assert 'command_interval' in a['parameters']
        assert a['submitted_at'] == record['submitted_at']
        assert a['result_observed_at'] == record['result_observed_at']
    elif reference['scope'] == 'stage_command':
        for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            assert a[k] == record[k], (a['attempt_id'], k)
        if a['stage'] == 'ci.unit_test':
            assert len(re.findall(r'\bpython3\s+-m\s+pytest\b', record['command'])) == 1
            assert not re.search(r'\bcompileall\b|\bgit\s+(?:diff|status)\b', record['command'])
    # The index is navigation: verify each CommandExecution directly from the archive.
    for locator in record['evidence'].get('started_at', []):
        payload = load(content(locator['path']).splitlines()[locator['line'] - 1])['payload']
        actual_start = datetime.datetime.fromtimestamp(payload['started_at_ms'] / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        actual_end = datetime.datetime.fromtimestamp(payload['completed_at_ms'] / 1000, datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        assert actual_start == record['started_at'] and actual_end == record['finished_at']
CHECKS.append('local timing semantics: mixed/complex containers keep command intervals and null stage bounds; standalone tests retain raw execution bounds: passed')
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(set(task_ids)) == len(task_ids)
checks = {(c['delivery_id'], c['requirement_id']): c for c in C['requirement_checks']}
assert len(checks) == len(C['requirement_checks'])
for declaration in SCORING['deliveries']:
    delivery = deliveries[declaration['delivery_id']]
    assert delivery['window_opened_at'] == C['run']['started_at']
    assert delivery['cutoff_at'] == C['run']['ended_at']
    assert delivery['snapshot_at'] == next(d['snapshot_at'] for d in INPUT['delivery_snapshots'] if d['delivery_id'] == delivery['delivery_id'])
    assert {(delivery['delivery_id'], rid) for rid in declaration['requirement_ids']} == set(checks)
    assert {attempts[ref['attempt_id']]['stage'] for ref in delivery['stage_refs']} >= set(declaration['required_stages'])
    assert all(ref['use'] == 'current' and ref['reused_at'] is None for ref in delivery['stage_refs'])
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in delivery['evidence'])
    assert all(checks[(delivery['delivery_id'], rid)]['source_snapshot'] == delivery['source_snapshot'] for rid in declaration['requirement_ids'])
for a in attempts.values():
    assert a['delivery_id'] in deliveries and a['message_order'] in messages
    times = [stamp(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert times == sorted(times), a['attempt_id']
    assert all(t <= stamp(C['run']['ended_at']) for t in times)
    if a['task_id']:
        assert a['platform_status'] == 'succeeded'
        assert a['parameters']['result']['simulated'] is True
    else:
        assert a['platform_status'] is None
for trace in C['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for wait in trace['waits']:
        assert wait['execution_status'] == 'completed'
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
CHECKS.append('run/messages, declared deliveries/checks, candidate bindings, stage/wait references and timestamp ordering: passed')

S = C['summary']
equal_seconds(S['wall_time_seconds'], duration(C['run']['started_at'], C['run']['ended_at']))
for name, rows, key, source, start, end in [
        ('message_response_seconds', C['messages'], 'message_order', messages, 'sent_at', 'responded_at'),
        ('delivery_elapsed_seconds', C['deliveries'], 'delivery_id', deliveries, 'started_at', 'finished_at'),
        ('stage_attempt_elapsed_seconds', C['stage_attempts'], 'attempt_id', attempts, 'started_at', 'finished_at')]:
    summary_rows = {row[key]: row['seconds'] for row in S[name]}
    assert len(summary_rows) == len(S[name]) == len(rows)
    for identifier, row in source.items():
        equal_seconds(summary_rows[identifier], duration(row[start], row[end]))
# Independent sweep by endpoint changes, rather than the collection builder's merge algorithm.
endpoints = collections.Counter()
for a in attempts.values():
    if a['task_id']:
        endpoints[stamp(a['submitted_at'])] += 1
        endpoints[stamp(a['finished_at'] or C['run']['ended_at'])] -= 1
previous = None
active = 0
wait_total = Decimal(0)
for point, change in sorted(endpoints.items()):
    if active and previous is not None:
        wait_total += point - previous
    active += change
    previous = point
assert active == 0
equal_seconds(S['platform_wait_seconds'], wait_total)
known_total = sum(u['input_tokens'] + u['output_tokens'] for u in C['model_usage'])
assert S['total_tokens'] == known_total
assert len({(u['session_id'], u['call_id']) for u in C['model_usage']}) == len(C['model_usage'])
for usage in C['model_usage']:
    reference = usage['evidence'][0]
    line_number = int(re.search(r'\bL(\d+)', reference['locator'])[1])
    original = load(content(reference['path']).splitlines()[line_number - 1])['payload']
    assert usage['session_id'] == original['session_id']
    assert usage['call_id'] == original['turn_id'] + ':' + original['response_id']
    for key in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert usage[key] == original['usage'][key]
coverage = load(content('evidences/trae/session-index.json'))
assert coverage['coverage'] == 'complete' and not coverage['missing_session_ids']
assert {u['session_id'] for u in C['model_usage']} == {s['session_id'] for s in coverage['sessions']}
assert S['token_usage_complete'] is True
CHECKS.append('all summary rows recomputed independently; nanosecond platform interval union and raw token deduplication: passed')

completion = C['completion_interceptions']
assert completion['coverage'] == 'complete' and completion['events'] == []
session_path = next((R / 'evidences/ariadne/sessions').iterdir()).relative_to(R)
events = [load(line) for line in content(str(session_path / 'events.jsonl')).splitlines()]
assert [e['seq'] for e in events] == list(range(1, len(events) + 1))
assert events[-1]['type'] == 'execution_state.finished'
evaluated = [e for e in events if e['type'] == 'completion_gate.evaluated']
assert len(evaluated) == 1 and evaluated[0]['status'] == 'complete' and evaluated[0]['continuation_count'] == 0
CHECKS.append('Completion enabled/coverage evidence and actual events: passed')
CHECKS.append(f'platform_wait_seconds: {wait_total}')
(V / 'validation.log').write_text('\n'.join(CHECKS) + '\n')
print('\n'.join(CHECKS))
