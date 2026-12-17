import json
import re
import calendar
from decimal import Decimal
from pathlib import Path
from datetime import datetime
import jsonschema

v = Path(__file__).resolve().parent
inp = json.loads((v.parent / 'collect-input.json').read_text())
r = Path(inp['run_dir'])
def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate key', key)
        result[key] = value
    return result


d = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=no_duplicate_keys,
               parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((Path(inp['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
lines_cache = {}
evidence_count = 0
json_paths_checked = 0


def timestamp(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None


def epoch_seconds(x):
    base, fraction = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', x).groups()
    integer = calendar.timegm(datetime.strptime(base, '%Y-%m-%dT%H:%M:%S').timetuple())
    return Decimal(integer) + Decimal('0.' + (fraction or '0'))


def seconds(start, end):
    return None if start is None or end is None else float(epoch_seconds(end) - epoch_seconds(start))


def json_path_exists(document, selector):
    assert selector.startswith('$'), selector
    values = [document]
    for token in re.finditer(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+|\*)\]', selector[1:]):
        name, index = token.groups()
        next_values = []
        for value in values:
            if name is not None:
                assert isinstance(value, dict) and name in value, selector
                next_values.append(value[name])
            elif index == '*':
                assert isinstance(value, list) and value, selector
                next_values.extend(value)
            else:
                assert isinstance(value, list) and int(index) < len(value), selector
                next_values.append(value[int(index)])
        values = next_values
    assert values, selector


def walk(x):
    global evidence_count, json_paths_checked
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = r / x['path']
            assert p.is_file(), x
            if x['origin'] == 'collector':
                assert p.resolve().is_relative_to(v.resolve()), ('collector evidence outside verification', x)
            assert x['locator'], x
            if p not in lines_cache:
                lines_cache[p] = p.read_text().splitlines()
            for start, end in re.findall(r'\bL(\d+)(?:-L?(\d+))?', x['locator']):
                assert 1 <= int(start) <= int(end or start) <= len(lines_cache[p]), x
            selectors = re.findall(r'\$(?:(?:\.[A-Za-z_][A-Za-z_0-9]*)|(?:\[(?:\d+|\*)\]))*', x['locator'])
            if selectors:
                if p.suffix == '.jsonl':
                    selected_line = re.search(r'\bL(\d+)\b', x['locator'])
                    assert selected_line, x
                    document = json.loads(lines_cache[p][int(selected_line.group(1))-1])
                else:
                    document = json.loads(p.read_text())
                for selector in selectors:
                    json_path_exists(document, selector)
                    json_paths_checked += 1
            if x['origin'] == 'run':
                assert x['path'] != 'collection/tool-events.json'
                assert not x['path'].startswith('collection/')
        for child in x.values():
            walk(child)
    elif isinstance(x, list):
        for child in x:
            walk(child)


walk(d)
assert d['run'] == inp['run']
archived_input = json.loads((r / 'evidences/collect-input.json').read_text())
assert archived_input['run'] == inp['run']
assert archived_input['delivery_snapshots'] == inp['delivery_snapshots']
assert len(d['messages']) == 1
assert len(d['deliveries']) == 1
assert len(d['requirement_checks']) == 5
attempts = {a['attempt_id']: a for a in d['stage_attempts']}
assert len(attempts) == len(d['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == 6
for a in attempts.values():
    times = [a[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert all(timestamp(d['run']['started_at']) <= timestamp(t) <= timestamp(d['run']['ended_at']) for t in times), a['attempt_id']
    assert list(map(timestamp, times)) == sorted(map(timestamp, times)), a['attempt_id']
for delivery in d['deliveries']:
    assert delivery['window_opened_at'] == d['run']['started_at']
    assert delivery['cutoff_at'] == d['run']['ended_at']
    assert timestamp(delivery['snapshot_at']) <= timestamp(delivery['cutoff_at'])
    assert {s['attempt_id'] for s in delivery['stage_refs']} == set(attempts)
for trace in d['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for w in trace['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
assert {x['requirement_id'] for x in d['requirement_checks']} == {'option_spec', 'argument_spec', 'help_contract', 'legacy_deprecation', 'error_and_callback'}
assert all(x['source_snapshot'] == d['deliveries'][0]['source_snapshot'] for x in d['requirement_checks'])
assert len({(x['session_id'], x['call_id']) for x in d['model_usage']}) == len(d['model_usage'])
assert {x['attempt_id'] for x in d['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
assert len(d['summary']['message_response_seconds']) == len(d['messages'])
assert len(d['summary']['delivery_elapsed_seconds']) == len(d['deliveries'])
assert d['summary']['total_tokens'] == sum(x['input_tokens'] + x['output_tokens'] for x in d['model_usage'])
assert d['summary']['wall_time_seconds'] == seconds(d['run']['started_at'], d['run']['ended_at'])
assert d['summary']['message_response_seconds'] == [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in d['messages']]
assert d['summary']['delivery_elapsed_seconds'] == [{'delivery_id': delivery['delivery_id'], 'seconds': seconds(delivery['started_at'], delivery['finished_at'])} for delivery in d['deliveries']]
assert d['summary']['stage_attempt_elapsed_seconds'] == [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in d['stage_attempts']]
intervals = sorted((epoch_seconds(a['submitted_at']), epoch_seconds(a['finished_at'] or d['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
expected_wait = float(sum((end - start for start, end in merged), Decimal(0)))
assert d['summary']['platform_wait_seconds'] == expected_wait

# Reconcile all tool references with the original index and then confirm their
# dispatch/observation locators against raw archived JSONL, not the index alone.
index = json.loads(Path(inp['tool_events_file']).read_text())
indexed = {(e['session_id'], e['turn_id'], e['call_id']): e for e in index['records']}
tools_checked = set()


def tool_walk(x):
    if isinstance(x, dict):
        if set(x) == {'session_id', 'turn_id', 'call_id', 'scope'}:
            key = tuple(x[k] for k in ['session_id', 'turn_id', 'call_id'])
            assert key in indexed, x
            e = indexed[key]
            if key not in tools_checked:
                for ref in e['evidence'].get('submitted_at', []):
                    p = r / ref['path']
                    if p not in lines_cache:
                        lines_cache[p] = p.read_text().splitlines()
                    row = json.loads(lines_cache[p][ref['line']-1])
                    assert row['payload']['type'] == 'function_call'
                    assert row['payload']['call_id'] == x['call_id']
                    assert row['timestamp'] == e['submitted_at']
                for ref in e['evidence'].get('result_observed_at', []):
                    p = r / ref['path']
                    if p not in lines_cache:
                        lines_cache[p] = p.read_text().splitlines()
                    row = json.loads(lines_cache[p][ref['line']-1])
                    assert row['payload']['type'] == 'function_call_output'
                    assert row['payload']['call_id'] == x['call_id']
                tools_checked.add(key)
        for child in x.values():
            tool_walk(child)
    elif isinstance(x, list):
        for child in x:
            tool_walk(child)


tool_walk(d)
for a in d['stage_attempts']:
    ref = a['parameters'].get('tool_event_ref')
    if ref:
        e = indexed[tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])]
        assert a['submitted_at'] == e['submitted_at']
        if ref['scope'] == 'stage_command' and a['task_id'] is None:
            assert e['scope_hint'] == 'stage_command', ('mixed command declared as a stage command', a['attempt_id'])
            assert a['started_at'] == e['started_at']
            assert a['finished_at'] == e['finished_at']
            assert a['result_observed_at'] == e['result_observed_at']
        elif ref['scope'] == 'command_container' and a['task_id'] is None:
            assert a['started_at'] is None and a['finished_at'] is None, ('mixed command cannot supply exact stage timing', a['attempt_id'])
            interval = a['parameters']['command_interval']
            for time_key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
                assert interval[time_key] == e[time_key]
            assert a['parameters']['timing_note']
    observation = a['parameters'].get('observation_tool_event_ref')
    if observation:
        e = indexed[tuple(observation[k] for k in ['session_id', 'turn_id', 'call_id'])]
        assert a['result_observed_at'] == e['result_observed_at']

text = f'Schema and strict single JSON object validation: passed\nEvidence locators checked: {evidence_count}\nAll independent evidence files reside under verification: passed\nArchived runner input matches current input run and delivery snapshots: passed\nJSON field selectors checked: {json_paths_checked}\nRaw dispatch/observation tool associations checked: {len(tools_checked)}\nMixed command intervals separated from exact stage timings: passed\nAll summary fields recalculated with original timestamp precision: passed\nPlatform wait interval union from submitted_at: {expected_wait}\nRun, messages, deliveries, candidate associations, unique attempts/tasks, time bounds, waits, requirements and token deduplication: passed\n'
(v / 'validation.log').write_text(text)
print(text, end='')
