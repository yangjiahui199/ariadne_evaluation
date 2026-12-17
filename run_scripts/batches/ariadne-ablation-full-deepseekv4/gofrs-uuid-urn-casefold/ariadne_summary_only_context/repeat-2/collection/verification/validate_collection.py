import json
import pathlib
import re
from datetime import datetime

import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate JSON key', key)
        result[key] = value
    return result


X = json.loads((V / 'candidate.json').read_text(), object_pairs_hook=unique_object,
               parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
S = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(S, format_checker=jsonschema.FormatChecker()).validate(X)


def lookup(obj, expression):
    assert expression.startswith('$'), expression
    current = obj
    for token in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]', expression[1:]):
        key, index = token
        current = current[key] if key else current[int(index)]
    return current


all_evidence = []


def walk(obj):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            all_evidence.append(obj)
        else:
            for value in obj.values():
                walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)


walk(X)
walk(json.loads((V / 'collection-audit.json').read_text()))
unique = {(e['path'], e['locator']) for e in all_evidence}
for path, locator in sorted(unique):
    p = B / path
    assert p.is_file(), path
    assert locator, path
    assert path != 'collection/tool-events.json'
    text = p.read_text()
    lines = text.splitlines()
    if locator.startswith('L'):
        m = re.match(r'L(\d+)(?:-L(\d+))?', locator)
        assert m, locator
        start = int(m[1])
        end = int(m[2] or m[1])
        assert 1 <= start <= end <= len(lines), (path, locator, len(lines))
        if ': $' in locator:
            obj = json.loads(lines[start - 1])
            for expression in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*', locator):
                lookup(obj, expression)
    elif locator.startswith('$'):
        obj = json.loads(text)
        for expression in locator.split(';'):
            lookup(obj, expression.strip())
    else:
        raise AssertionError((path, locator))

attempts = {a['attempt_id']: a for a in X['stage_attempts']}
assert len(attempts) == len(X['stage_attempts'])
assert len({a['task_id'] for a in X['stage_attempts'] if a['task_id']}) == sum(bool(a['task_id']) for a in X['stage_attempts'])
rules = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in X['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
for delivery in X['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
    declared = next(d for d in rules['deliveries'] if d['delivery_id'] == delivery['delivery_id'])
    assert {c['requirement_id'] for c in X['requirement_checks'] if c['delivery_id'] == delivery['delivery_id']} == set(declared['requirement_ids'])
for trace in X['ab_cd_wait_traces']:
    assert attempts[trace['attempt_id']]['task_id'] == trace['task_id']
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
assert len({(u['session_id'], u['call_id']) for u in X['model_usage']}) == len(X['model_usage'])
assert X['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in X['model_usage'])
assert len(X['summary']['message_response_seconds']) == len(X['messages'])
assert len(X['summary']['delivery_elapsed_seconds']) == len(X['deliveries'])
assert {a['attempt_id'] for a in X['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
for a in X['stage_attempts']:
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert X['run']['started_at'] <= a[field] <= X['run']['ended_at'], (a['attempt_id'], field)
    if a['started_at'] and a['finished_at']:
        assert a['started_at'] <= a['finished_at']
    if a['finished_at'] and a['result_observed_at']:
        assert a['finished_at'] <= a['result_observed_at']

# Independently reconcile every original function call, not just the navigation records.
raw_calls = []
for p in (B / 'evidences/trae/sessions').rglob('*.jsonl'):
    for line in p.read_text().splitlines():
        d = json.loads(line)
        if d['type'] == 'response_item' and d['payload']['type'] == 'function_call':
            raw_calls.append(d['payload']['call_id'])
index = json.loads((V.parent / 'tool-events.json').read_text())['records']
assert len(raw_calls) == len(index) == 402
assert set(raw_calls) == {r['call_id'] for r in index}
by_call = {(r['session_id'], r['turn_id'], r['call_id']): r for r in index}
timing_fields = ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']
process_stages = {'requirement_analysis', 'implementation', 'ci.rule_check'}
timing_checks = 0
for a in X['stage_attempts']:
    ref = a['parameters'].get('tool_event_ref')
    if not ref:
        continue
    key = (ref['session_id'], ref['turn_id'], ref['call_id'])
    assert key in by_call, (a['attempt_id'], key)
    original = by_call[key]
    if ref['scope'] == 'action_sequence':
        assert a['stage'] in process_stages, (a['attempt_id'], 'command stage cannot evade timing with action_sequence')
        for action in a['parameters']['action_sequence']:
            sub = action['tool_event_ref']
            row = by_call[sub['session_id'], sub['turn_id'], sub['call_id']]
            assert all(action[f] == row[f] for f in timing_fields)
    elif ref['scope'] == 'stage_command':
        assert original['scope_hint'] != 'command_container', (a['attempt_id'], 'mixed/complex command cannot supply exact stage timing')
        assert all(a[f] == original[f] for f in timing_fields), (a['attempt_id'], 'stage_command timing mismatch')
        assert a['parameters']['command'] == original['command']
    elif ref['scope'] == 'command_container':
        assert original['scope_hint'] != 'stage_command', (a['attempt_id'], 'direct stage command is not a mixed command_container')
        assert a['submitted_at'] == original['submitted_at']
        assert a['result_observed_at'] == original['result_observed_at']
        assert a['started_at'] is None and a['finished_at'] is None
        assert a['parameters']['command_interval'] == {f: original[f] for f in timing_fields}
        assert a['parameters']['command'] == original['command']
    else:
        raise AssertionError((a['attempt_id'], ref['scope']))
    timing_checks += 1


def elapsed(start, end):
    if start is None or end is None:
        return None
    return round((datetime.fromisoformat(end.replace('Z', '+00:00')) -
                  datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)


assert X['summary']['wall_time_seconds'] == elapsed(X['run']['started_at'], X['run']['ended_at'])
for item in X['summary']['message_response_seconds']:
    message = next(m for m in X['messages'] if m['message_order'] == item['message_order'])
    assert item['seconds'] == elapsed(message['sent_at'], message['responded_at'])
for item in X['summary']['delivery_elapsed_seconds']:
    delivery = next(d for d in X['deliveries'] if d['delivery_id'] == item['delivery_id'])
    assert item['seconds'] == elapsed(delivery['started_at'], delivery['finished_at'])
for item in X['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[item['attempt_id']]
    assert item['seconds'] == elapsed(a['started_at'], a['finished_at'])
input_data = json.loads((V.parent / 'collect-input.json').read_text())
assert X['run'] == input_data['run']
raw_messages = json.loads((B / 'evidences/messages.json').read_text())
assert len(X['messages']) == len(raw_messages)
for actual, recorded in zip(X['messages'], raw_messages):
    assert all(actual[f] == recorded[f] for f in ['message_order', 'sent_at', 'received_at', 'responded_at'])
spans = sorted((datetime.fromisoformat(a['submitted_at'].replace('Z', '+00:00')),
                datetime.fromisoformat((a['finished_at'] or X['run']['ended_at']).replace('Z', '+00:00')))
               for a in X['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged = []
for start, end in spans:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert X['summary']['platform_wait_seconds'] == round(sum((end-start).total_seconds() for start, end in merged), 6)
audit = json.loads((V / 'collection-audit.json').read_text())
assert X['summary']['token_usage_complete'] == all(u['matches'] for u in audit['usage_coverage'])
assert len(audit['usage_coverage']) == len({u['session_id'] for u in X['model_usage']}) == 25
for trace in X['ab_cd_wait_traces']:
    assert len(trace['waits']) == len({w['wait_id'] for w in trace['waits']})
    for wait in trace['waits']:
        assert wait['started_at'] is None and wait['finished_at'] is None
        assert wait['lower_bound_seconds'] == wait['requested_seconds']
        assert wait['execution_status'] == 'completed'
for check in X['requirement_checks']:
    delivery = next(d for d in X['deliveries'] if d['delivery_id'] == check['delivery_id'])
    assert check['source_snapshot'] == delivery['source_snapshot']
assert all(m['matches'] for m in audit['source_manifest_check']['runtime_manifest'])
prepare = attempts['local-prepare-01']
assert prepare['parameters']['tool_event_ref']['scope'] == 'command_container'
assert prepare['started_at'] is None and prepare['finished_at'] is None
assert prepare['parameters']['command_interval']['started_at'] is not None
assert prepare['parameters']['command_interval']['finished_at'] is not None
for aid in ['local-candidate-regression-01', 'local-candidate-unit-coverage-01']:
    direct = attempts[aid]
    ref = direct['parameters']['tool_event_ref']
    original = by_call[ref['session_id'], ref['turn_id'], ref['call_id']]
    assert ref['scope'] == 'stage_command'
    assert all(direct[f] == original[f] for f in timing_fields)
    assert direct['parameters']['command_interval'] == {f: original[f] for f in timing_fields}
    assert direct['parameters']['stage_action']
report = {'schema_valid': True, 'evidence_references_checked': len(all_evidence),
          'unique_evidence_locators_checked': len(unique), 'all_paths_and_locators_exist': True,
          'original_calls_reconciled': 402, 'attempt_references_valid': True,
          'unique_platform_tasks': sum(bool(a['task_id']) for a in X['stage_attempts']),
          'all_declared_messages_deliveries_requirements_preserved': True,
          'model_call_count': len(X['model_usage']), 'token_usage_complete': X['summary']['token_usage_complete'],
          'summary_computed_and_reconciled': True, 'time_links_checked': True,
          'local_stage_scope_and_original_timing_checks': timing_checks,
          'duplicate_json_keys_absent': True, 'run_and_messages_match_runner': True,
          'complex_command_stage_times_absent': True,
          'platform_wait_union_recomputed': True, 'requirement_snapshot_bindings_checked': True,
          'wait_events_and_token_coverage_checked': True,
          'direct_commands_not_misclassified_as_mixed': True}
(V / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
