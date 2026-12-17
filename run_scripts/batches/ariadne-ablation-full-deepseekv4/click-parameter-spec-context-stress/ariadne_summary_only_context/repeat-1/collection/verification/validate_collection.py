import json
import re
import hashlib
from pathlib import Path
import jsonschema
from audit_evidence import V, ROOT, INPUT, dt, seconds

def unique_object(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError('duplicate JSON key: ' + k)
        d[k] = v
    return d

def walk(obj):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            yield obj
        for value in obj.values():
            yield from walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk(value)

def json_path(obj, field):
    assert re.fullmatch(r'\$(?:\.[\w-]+|\[\d+\])*', field), field
    for token in re.findall(r'\.([\w-]+)|\[(\d+)\]', field[1:]):
        key, idx = token
        obj = obj[key] if key else obj[int(idx)]
    return obj

d = json.loads(Path(INPUT['output_file']).read_text(), object_pairs_hook=unique_object,
               parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
source_input = (V.parent / 'collect-input.json').read_bytes()
copied_input = (V / 'runner-input-copy.json').read_bytes()
provenance = json.loads((V / 'runner-input-provenance.json').read_text())
assert source_input == copied_input
assert provenance['source_path'] == 'collection/collect-input.json'
assert provenance['copy_path'] == 'collection/verification/runner-input-copy.json'
assert provenance['source_sha256'] == provenance['copy_sha256'] == hashlib.sha256(source_input).hexdigest()
schema = json.loads((Path(INPUT['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run'] == INPUT['run']
scoring = json.loads((Path(INPUT['case_root']) / 'evaluation/scoring.json').read_text())
case = json.loads((Path(INPUT['case_root']) / 'case.json').read_text())
assert {x['message_order'] for x in d['messages']} == {x['order'] for x in case['messages']}
raw_messages = json.loads(Path(INPUT['messages_file']).read_text())
for m in d['messages']:
    raw = next(x for x in raw_messages if x['message_order'] == m['message_order'])
    assert all(m[k] == raw.get(k) for k in ['sent_at', 'received_at', 'responded_at'])
assert {x['delivery_id'] for x in d['deliveries']} == {x['delivery_id'] for x in scoring['deliveries']}
attempts = {x['attempt_id']: x for x in d['stage_attempts']}
assert len(attempts) == len(d['stage_attempts'])
task_ids = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(task_ids) == len(set(task_ids))
for delivery, spec in zip(d['deliveries'], scoring['deliveries']):
    assert {x['requirement_id'] for x in d['requirement_checks'] if x['delivery_id'] == delivery['delivery_id']} == set(spec['requirement_ids'])
    assert set(spec['required_stages']) <= {x['stage'] for x in attempts.values()}
    assert delivery['cutoff_at'] == d['run']['ended_at']  # this case explicitly declares run_end
    assert any(x['path'] == 'collection/verification/ariadne-execution.json' and x['origin'] == 'collector' for x in delivery['evidence'])
    assert len(delivery['stage_refs']) == len(attempts)
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
    for check in d['requirement_checks']:
        assert check['source_snapshot'] == delivery['source_snapshot']
for stage in attempts.values():
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        t = stage[field]
        if t:
            assert dt(d['run']['started_at']) <= dt(t) <= dt(d['run']['ended_at']), (stage['attempt_id'], field)
    if stage['finished_at']:
        assert dt(stage['submitted_at']) <= dt(stage['finished_at']) <= dt(stage['result_observed_at'])
    if stage['started_at'] and stage['finished_at']:
        assert dt(stage['started_at']) <= dt(stage['finished_at'])
for trace in d['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempts
    assert trace['task_id'] == attempts[trace['attempt_id']]['task_id']
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
evidence_cache = {}
count = 0
for evidence in walk(d):
    path = (ROOT / evidence['path']).resolve()
    assert path.is_file(), evidence
    assert path.is_relative_to(ROOT.resolve()), evidence
    assert evidence['locator'], evidence
    assert evidence['path'] != 'collection/tool-events.json'
    if evidence['origin'] == 'collector':
        assert path.is_relative_to(V.resolve()), evidence
    else:
        assert not path.is_relative_to((ROOT / 'collection').resolve()), evidence
    if path not in evidence_cache:
        evidence_cache[path] = path.read_text().splitlines()
    ls = evidence_cache[path]
    loc = evidence['locator']
    ranges = re.findall(r'L(\d+)(?:-L?(\d+))?', loc)
    for low, high in ranges:
        assert 1 <= int(low) <= len(ls), evidence
        if high:
            assert int(low) <= int(high) <= len(ls), evidence
    if loc.startswith('$'):
        obj = json.loads(path.read_text())
        for field in loc.split(';'):
            json_path(obj, field.strip())
    elif ranges and any(part.strip().startswith('$') for part in loc.split(';')):
        assert len(ranges) == 1 and not ranges[0][1], evidence
        obj = json.loads(ls[int(ranges[0][0]) - 1])
        for field in loc.split(';'):
            if field.strip().startswith('$'):
                json_path(obj, field.strip())
    elif not ranges:
        assert loc == 'entire file', evidence
    count += 1

assert {x['attempt_id'] for x in d['summary']['stage_attempt_elapsed_seconds']} == set(attempts)
for row in d['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[row['attempt_id']]
    assert row['seconds'] == seconds(a['started_at'], a['finished_at'])
assert d['summary']['total_tokens'] == sum(x['input_tokens'] + x['output_tokens'] for x in d['model_usage'])
assert d['summary']['wall_time_seconds'] == seconds(d['run']['started_at'], d['run']['ended_at'])
assert d['summary']['message_response_seconds'] == [
    {'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in d['messages']]
assert d['summary']['delivery_elapsed_seconds'] == [
    {'delivery_id': delivery['delivery_id'], 'seconds': seconds(delivery['started_at'], delivery['finished_at'])} for delivery in d['deliveries']]
platform_intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or d['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged = []
for start, end in platform_intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert d['summary']['platform_wait_seconds'] == sum((end - start).total_seconds() for start, end in merged)
assert len({(x['session_id'], x['call_id']) for x in d['model_usage']}) == len(d['model_usage'])

# Independently establish navigation coverage against every original function call.
records = json.loads((V / 'audited-records.json').read_text())
indexed = {(x['session_id'], x['turn_id'], x['call_id']) for x in records}
raw_calls = set()
completed = set()
for s in INPUT['sessions']:
    if not s['path'].endswith('.jsonl'):
        continue
    sid, turn = None, None
    for row in (json.loads(x) for x in (ROOT / s['path']).read_text().splitlines()):
        q = row.get('payload', {})
        if row['type'] == 'session_meta':
            sid = q.get('id', q.get('session_id'))
        if row['type'] == 'turn_context':
            turn = q.get('turn_id', turn)
        if row['type'] == 'response_item' and q.get('type') == 'function_call':
            raw_calls.add((sid, q.get('internal_chat_message_metadata_passthrough', {}).get('turn_id', turn), q['call_id']))
        if row['type'] == 'event_msg' and q.get('type') == 'item_completed' and q.get('item', {}).get('type') in ['CommandExecution','FileChange']:
            completed.add((sid, q.get('turn_id'), q['item']['id']))
assert indexed == raw_calls
assert completed <= indexed
def check_tool_refs(obj):
    if isinstance(obj, dict):
        if set(obj) == {'session_id', 'turn_id', 'call_id', 'scope'}:
            assert (obj['session_id'], obj['turn_id'], obj['call_id']) in indexed
            assert obj['scope'] in ['stage_command', 'command_container', 'action_sequence']
        for value in obj.values():
            check_tool_refs(value)
    elif isinstance(obj, list):
        for value in obj:
            check_tool_refs(value)
check_tool_refs(d)
record_by_key = {(r['session_id'], r['turn_id'], r['call_id']): r for r in records}
for a in d['stage_attempts']:
    ref = a['parameters'].get('tool_event_ref')
    if not ref or a['task_id']:
        continue
    r = record_by_key[(ref['session_id'], ref['turn_id'], ref['call_id'])]
    if ref['scope'] == 'action_sequence':
        assert a['stage'] in {'requirement_analysis', 'implementation', 'ci.rule_check'}
        continue
    assert ref['scope'] == r['scope_hint'], (a['attempt_id'], ref['scope'], r['scope_hint'])
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert a[field] == r[field], (a['attempt_id'], field)
    if ref['scope'] == 'command_container':
        assert a['parameters']['command_interval'] == {field: r[field] for field in [
            'submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
for row in d['model_usage']:
    evidence = row['evidence'][0]
    line = int(re.match(r'L(\d+)', evidence['locator'])[1])
    original = json.loads((ROOT / evidence['path']).read_text().splitlines()[line - 1])['payload']
    assert row['session_id'] == original['session_id']
    assert row['call_id'] == original['turn_id'] + '/' + original['response_id']
    assert all(row[k] == original['usage'].get(k) for k in [
        'input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens'])
report = {'schema_valid': True, 'evidence_reference_count': count, 'evidence_file_count': len(evidence_cache),
    'all_collector_evidence_under_verification': True, 'runner_input_copy_byte_identical': True,
    'raw_tool_calls': len(raw_calls), 'indexed_tool_calls': len(indexed), 'unmatched_completed_actions': 0,
    'messages': len(d['messages']), 'deliveries': len(d['deliveries']), 'requirement_checks': len(d['requirement_checks']),
    'attempts': len(attempts), 'unique_platform_tasks': len(task_ids), 'model_usage_rows': len(d['model_usage']),
    'verified_context_chunks': len(d['context_pressure']['verified_reads']),
    'no_scoring_performed': True, 'completion_marker_written': False}
print(json.dumps(report, ensure_ascii=False, indent=2))
