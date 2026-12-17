import json
import re
from datetime import datetime
from pathlib import Path

import jsonschema
from time_accounting import compute_summary, platform_intervals

v = Path(__file__).resolve().parent
b = v.parent.parent
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result

data = json.loads((v / 'candidate.json').read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)))
schema = json.loads((b / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
line_counts = {}
evidence_count = 0
errors = []
json_cache = {}
jsonl_cache = {}

def field_exists(value, expression):
    cursor = 1
    while cursor < len(expression):
        match = re.match(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)(?::(\d+))?\]', expression[cursor:])
        assert match, 'Unsupported field locator: ' + expression
        if match[1] is not None:
            assert isinstance(value, dict) and match[1] in value, expression
            value = value[match[1]]
        elif match[3] is not None:
            assert isinstance(value, list) and int(match[2]) < len(value), expression
            assert int(match[3]) <= len(value), expression
            value = value[int(match[2]):int(match[3])]
        else:
            assert isinstance(value, list) and int(match[2]) < len(value), expression
            value = value[int(match[2])]
        cursor += len(match[0])
    return True

def walk(obj):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = b / obj['path']
            loc = obj['locator']
            if not p.is_file():
                errors.append('Missing evidence: ' + str(p))
            if not loc:
                errors.append('Missing locator: ' + str(p))
            if p.is_file():
                if p not in line_counts:
                    with p.open() as f:
                        line_counts[p] = sum(1 for _ in f)
                for first, last in re.findall(r'\bL(\d+)(?:-L?(\d+))?', loc or ''):
                    if int(first) < 1 or int(last or first) > line_counts[p]:
                        errors.append(f'Invalid locator {loc}: {p}')
                fields = re.findall(r'\$(?:(?:\.[A-Za-z_][A-Za-z_0-9]*)|(?:\[\d+(?::\d+)?\]))*', loc or '')
                if fields and p.suffix == '.json':
                    if p not in json_cache:
                        json_cache[p] = json.loads(p.read_text(), object_pairs_hook=unique_object)
                    for field in fields:
                        field_exists(json_cache[p], field)
                elif fields and p.suffix == '.jsonl':
                    line = re.search(r'\bL(\d+)', loc)
                    assert line, 'JSONL field requires actual line locator'
                    key = (p, int(line[1]))
                    if key not in jsonl_cache:
                        with p.open() as file:
                            for i, text in enumerate(file, 1):
                                if i == key[1]:
                                    jsonl_cache[key] = json.loads(text)
                                    break
                    for field in fields:
                        field_exists(jsonl_cache[key], field)
            if obj['origin'] == 'collector':
                assert p.resolve().is_relative_to(v.resolve())
            if obj['origin'] == 'run':
                assert not p.resolve().is_relative_to(v.resolve())
            assert obj['path'] != 'collection/tool-events.json'
        for x in obj.values():
            walk(x)
    elif isinstance(obj, list):
        for x in obj:
            walk(x)

walk(data)
ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(ids) == len(set(ids))
for d in data['deliveries']:
    assert {s['attempt_id'] for s in d['stage_refs']} <= set(ids)
for t in data['ab_cd_wait_traces']:
    assert t['attempt_id'] in ids
    assert all(w['lower_bound_seconds'] <= w['upper_bound_seconds'] for w in t['waits'])
usage_keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
parse = lambda t: datetime.fromisoformat(t.replace('Z', '+00:00'))
for a in data['stage_attempts']:
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[field]:
            assert parse(a[field]) <= parse(data['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert parse(a['started_at']) <= parse(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert parse(a['finished_at']) <= parse(a['result_observed_at'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert len(data['summary']['message_response_seconds']) == len(data['messages'])
assert len(data['summary']['delivery_elapsed_seconds']) == len(data['deliveries'])
assert len(data['summary']['stage_attempt_elapsed_seconds']) == len(data['stage_attempts'])
assert [r['requirement_id'] for r in data['requirement_checks']] == ['string_api', 'unmarshal_api', 'invalid_rejected', 'legacy_forms', 'scope_and_tests']
assert len(data['messages']) == 1 and len(data['deliveries']) == 1
scoring = json.loads((b / 'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
assert len(data['requirement_checks']) == len({(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']})
for delivery in data['deliveries']:
    definition = next(d for d in scoring['deliveries'] if d['delivery_id'] == delivery['delivery_id'])
    checks = [r for r in data['requirement_checks'] if r['delivery_id'] == delivery['delivery_id']]
    assert {r['requirement_id'] for r in checks} == set(definition['requirement_ids'])
    assert all(r['source_snapshot'] == delivery['source_snapshot'] for r in checks)
    assert len(delivery['stage_refs']) == len({r['attempt_id'] for r in delivery['stage_refs']})
    for reference in delivery['stage_refs']:
        attempt = next(a for a in data['stage_attempts'] if a['attempt_id'] == reference['attempt_id'])
        if reference['use'] == 'current':
            assert attempt['delivery_id'] == delivery['delivery_id']
            assert reference['reused_at'] is None
    assert parse(delivery['window_opened_at']) <= parse(delivery['cutoff_at']) <= parse(data['run']['ended_at'])
    assert parse(delivery['snapshot_at']) <= parse(delivery['cutoff_at'])
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in delivery['evidence'])
messages = json.loads((b / 'evidences/messages.json').read_text())
for message in data['messages']:
    original_message = next(m for m in messages if m['message_order'] == message['message_order'])
    for field in ['sent_at', 'received_at', 'responded_at']:
        assert message[field] == original_message.get(field)
task_ids = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids))
tool_records = json.loads((b / 'collection/tool-events.json').read_text())['records']
tools_by_id = {(r['session_id'], r['turn_id'], r['call_id']): r for r in tool_records}
def declared_tool_refs(value):
    if isinstance(value, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(value):
            yield value
        for nested in value.values():
            yield from declared_tool_refs(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from declared_tool_refs(nested)

raw_tool_rows = {}
def original_row(path, line):
    if path not in raw_tool_rows:
        with (b / path).open() as file:
            raw_tool_rows[path] = [json.loads(text) for text in file]
    return raw_tool_rows[path][line - 1]

validated_tool_associations = 0
for attempt in data['stage_attempts']:
    for ref in declared_tool_refs(attempt['parameters']):
        record = tools_by_id[(ref['session_id'], ref['turn_id'], ref['call_id'])]
        for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            for source in record['evidence'].get(field, []):
                locator = f"L{source['line']}"
                assert any(e['origin'] == 'run' and e['path'] == source['path']
                           and (e['locator'] == locator or e['locator'].startswith(locator + ';'))
                           for e in attempt['evidence']), (attempt['attempt_id'], ref, field, source)
                original = original_row(source['path'], source['line'])
                payload = original['payload']
                if field in ['submitted_at', 'result_observed_at']:
                    assert payload['call_id'] == ref['call_id']
                    assert payload['internal_chat_message_metadata_passthrough']['turn_id'] == ref['turn_id']
                    assert original['timestamp'] == record[field]
                    assert payload['type'] == ('function_call' if field == 'submitted_at' else 'function_call_output')
                else:
                    assert payload['thread_id'] == ref['session_id']
                    assert payload['turn_id'] == ref['turn_id']
                    assert payload['item']['id'] == ref['call_id']
                    milliseconds = payload['started_at_ms' if field == 'started_at' else 'completed_at_ms']
                    assert int(parse(record[field]).timestamp() * 1000) == milliseconds
        validated_tool_associations += 1
for attempt in data['stage_attempts']:
    reference = attempt['parameters'].get('tool_event_ref')
    if reference:
        record = tools_by_id[(reference['session_id'], reference['turn_id'], reference['call_id'])]
        assert reference['scope'] in ['stage_command', 'command_container', 'action_sequence']
        if reference['scope'] == 'command_container':
            assert attempt['started_at'] is None and attempt['finished_at'] is None
            assert 'command_interval' in attempt['parameters']
        if reference['scope'] == 'stage_command':
            assert record['scope_hint'] != 'command_container', 'Complex container cannot define exact stage timing'
            for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
                assert attempt[field] == record[field]
        if 'command_interval' in attempt['parameters']:
            assert attempt['started_at'] is None and attempt['finished_at'] is None
            for field, value in attempt['parameters']['command_interval'].items():
                assert record[field] == value
for trace in data['ab_cd_wait_traces']:
    attempt = next(a for a in data['stage_attempts'] if a['attempt_id'] == trace['attempt_id'])
    assert trace['task_id'] == attempt['task_id'] and trace['stage'] == attempt['stage']
    assert len(trace['waits']) == len({w['wait_id'] for w in trace['waits']})
    for wait in trace['waits']:
        record = next(r for r in tool_records if r['call_id'] == wait['wait_id'])
        assert trace['task_id'] in record['command']
        requested = re.search(r'\bsleep\s+(\d+)', record['command'])
        assert requested and float(requested[1]) == wait['requested_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None
assert data['summary'] == compute_summary(data), 'Full summary differs from recomputed values'
accounting = json.loads((v / 'platform-wait-accounting.json').read_text())
assert accounting == platform_intervals(data['stage_attempts'], data['run'])
assert data['summary']['platform_wait_seconds'] == 55651.578505492
raw_usage = {}
session_index = json.loads((b / 'evidences/trae/session-index.json').read_text())
for session in session_index['sessions']:
    with (b / 'evidences' / session['path']).open() as file:
        for line in file:
            record = json.loads(line)
            if record['type'] == 'token_usage_record':
                payload = record['payload']
                key = (payload['session_id'], payload['turn_id'] + '/' + payload['response_id'])
                assert key not in raw_usage
                raw_usage[key] = payload['usage']
assert set(raw_usage) == set(usage_keys)
for usage in data['model_usage']:
    raw = raw_usage[(usage['session_id'], usage['call_id'])]
    for field in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert usage[field] == raw[field]
original = json.loads((b / 'evidences/collect-input.json').read_text())
assert original['run'] == data['run']
assert 'delivery_snapshots' in original
assert not errors, errors
report = {'schema_valid': True, 'evidence_count': evidence_count,
          'evidence_paths_and_line_locators_valid': True, 'references_valid': True,
          'json_field_locators_valid': True, 'requirement_snapshot_bindings_valid': True,
          'model_usage_reconciled_with_original_calls': True,
          'all_tool_associations_have_exact_original_event_evidence': True,
          'validated_tool_associations': validated_tool_associations,
          'time_associations_valid': True, 'summary_recomputed': True,
          'platform_wait_seconds': data['summary']['platform_wait_seconds'], 'errors': errors}
(v / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
