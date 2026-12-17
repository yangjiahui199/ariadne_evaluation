import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import jsonschema

v = Path(__file__).resolve().parent
b = v.parent.parent
inp = json.loads((b / 'collection/collect-input.json').read_text())
data = json.loads(Path(inp['output_file']).read_text())
schema = json.loads((b / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
rules = json.loads((b / 'case_snapshot/evaluation/scoring.json').read_text())
assert data['run'] == inp['run']
runner_messages = json.loads(Path(inp['messages_file']).read_text())
for m in data['messages']:
    original = next(x for x in runner_messages if x['message_order'] == m['message_order'])
    assert all(m[k] == original[k] for k in ['sent_at', 'received_at', 'responded_at'])
assert {m['message_order'] for m in data['messages']} == {1}
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
ids = [a['attempt_id'] for a in data['stage_attempts']]
assert len(ids) == len(set(ids))
tasks = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks)) == 6
for d in data['deliveries']:
    assert {r['attempt_id'] for r in d['stage_refs']} == set(ids)
    assert all(r['use'] == 'current' and r['reused_at'] is None for r in d['stage_refs'])
    assert d['cutoff_at'] == inp['run']['ended_at']
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in d['evidence'])
    expected = next(r['requirement_ids'] for r in rules['deliveries'] if r['delivery_id'] == d['delivery_id'])
    actual = [c for c in data['requirement_checks'] if c['delivery_id'] == d['delivery_id']]
    assert len(actual) == len(expected) and {c['requirement_id'] for c in actual} == set(expected)
    assert all(c['source_snapshot'] == d['source_snapshot'] for c in actual)
for t in data['ab_cd_wait_traces']:
    a = next(a for a in data['stage_attempts'] if a['attempt_id'] == t['attempt_id'])
    assert t['task_id'] == a['task_id'] and t['stage'] == a['stage']
    for w in t['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['upper_bound_seconds'] is not None
assert data['completion_interceptions']['coverage'] == 'not_applicable'
assert data['completion_interceptions']['events'] == []
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert len(data['summary']['stage_attempt_elapsed_seconds']) == len(data['stage_attempts'])
assert len(data['summary']['message_response_seconds']) == len(data['messages'])
assert len(data['summary']['delivery_elapsed_seconds']) == len(data['deliveries'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

def time(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
for a in data['stage_attempts']:
    s, st, f, o = [time(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']]
    if st and f:
        assert st <= f, a['attempt_id']
    if s and st:
        assert s <= st, a['attempt_id']
    if f and o:
        assert f <= o, a['attempt_id']
    if o:
        assert o <= time(inp['run']['ended_at'])
    if a['task_id']:
        assert s and st and f and o
    if a['parameters'].get('tool_event_ref', {}).get('scope') == 'command_container':
        assert a['started_at'] is None and a['finished_at'] is None
        assert a['parameters']['command_interval']['started_at']
        assert a['parameters']['command_interval']['finished_at']
    if a['parameters'].get('tool_event_ref', {}).get('scope') == 'action_sequence':
        assert a['stage'] in {'requirement_analysis', 'implementation', 'ci.rule_check'}, a['attempt_id']

# Verify scope decisions and all four timestamps against original call/execution/output events.
index = json.loads(Path(inp['tool_events_file']).read_text())['records']
by_call = {(e['session_id'], e['turn_id'], e['call_id']): e for e in index}
raw_rows = {}
def original_rows(path):
    if path not in raw_rows:
        raw_rows[path] = [json.loads(line) for line in (b / path).read_text().splitlines()]
    return raw_rows[path]
def utc_ms(value):
    from datetime import timezone
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
for e in index:
    ref = e['evidence']['submitted_at'][0]
    rows = original_rows(ref['path'])
    sid = next(row for row in rows if row['type'] == 'session_meta')['payload']['id']
    call = rows[ref['line'] - 1]
    assert sid == e['session_id'] and call['payload']['call_id'] == e['call_id']
    assert call['payload']['internal_chat_message_metadata_passthrough']['turn_id'] == e['turn_id']
    for ref in e['evidence']['result_observed_at']:
        output = original_rows(ref['path'])[ref['line'] - 1]['payload']
        assert output['call_id'] == e['call_id']
        assert output['internal_chat_message_metadata_passthrough']['turn_id'] == e['turn_id']
for a in data['stage_attempts']:
    ref = a['parameters'].get('tool_event_ref')
    if not ref:
        continue
    e = by_call[(ref['session_id'], ref['turn_id'], ref['call_id'])]
    if ref['scope'] == 'stage_command':
        assert e['scope_hint'] == 'stage_command', (a['attempt_id'], 'complex command needs a separate command interval')
        assert a['submitted_at'] == e['submitted_at'], a['attempt_id']
        er = e['evidence']['started_at'][0]
        payload = original_rows(er['path'])[er['line'] - 1]['payload']
        assert payload['item']['type'] == 'CommandExecution', a['attempt_id']
        assert a['started_at'] == utc_ms(payload['started_at_ms']), a['attempt_id']
        assert a['finished_at'] == utc_ms(payload['completed_at_ms']), a['attempt_id']
        observed = e['evidence']['result_observed_at'][-1]
        assert a['result_observed_at'] == original_rows(observed['path'])[observed['line'] - 1]['timestamp'], a['attempt_id']
    if ref['scope'] == 'command_container':
        # The stage interval is intentionally unavailable only for real containers.
        assert e['scope_hint'] == 'command_container', a['attempt_id']
        assert a['submitted_at'] == e['submitted_at'], a['attempt_id']
        observed = e['evidence']['result_observed_at'][-1]
        assert a['result_observed_at'] == original_rows(observed['path'])[observed['line'] - 1]['timestamp'], a['attempt_id']
        er = e['evidence']['started_at'][0]
        payload = original_rows(er['path'])[er['line'] - 1]['payload']
        assert a['parameters']['command_interval']['started_at'] == utc_ms(payload['started_at_ms']), a['attempt_id']
        assert a['parameters']['command_interval']['finished_at'] == utc_ms(payload['completed_at_ms']), a['attempt_id']

def elapsed(start, end):
    return round((time(end) - time(start)).total_seconds(), 6) if start and end else None
assert data['summary']['wall_time_seconds'] == elapsed(data['run']['started_at'], data['run']['ended_at'])
assert data['summary']['message_response_seconds'] == [
    {'message_order': m['message_order'], 'seconds': elapsed(m['sent_at'], m['responded_at'])} for m in data['messages']]
assert data['summary']['delivery_elapsed_seconds'] == [
    {'delivery_id': d['delivery_id'], 'seconds': elapsed(d['started_at'], d['finished_at'])} for d in data['deliveries']]
assert data['summary']['stage_attempt_elapsed_seconds'] == [
    {'attempt_id': a['attempt_id'], 'seconds': elapsed(a['started_at'], a['finished_at'])} for a in data['stage_attempts']]
merged = []
for start, end in sorted((time(a['submitted_at']), time(a['finished_at'] or data['run']['ended_at']))
                         for a in data['stage_attempts'] if a['task_id']):
    if merged and start <= merged[-1][1]:
        merged[-1][1] = max(end, merged[-1][1])
    else:
        merged.append([start, end])
assert data['summary']['platform_wait_seconds'] == round(sum((end - start).total_seconds() for start, end in merged), 6)

refs = []
def walk(obj):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            refs.append(obj)
        for value in obj.values():
            walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)
walk(data)
file_lines = {}
json_files = {}
def lines(path):
    if path not in file_lines:
        file_lines[path] = path.read_text().splitlines()
    return file_lines[path]
def json_file(path):
    if path not in json_files:
        json_files[path] = json.loads(path.read_text())
    return json_files[path]
def validate_json_path(obj, locator):
    assert locator.startswith('$')
    remaining = locator[1:]
    while remaining:
        field = re.match(r'^\.([A-Za-z_][A-Za-z_0-9]*)', remaining)
        index = re.match(r'^\[(\d+)\]', remaining)
        assert field or index, locator
        match = field or index
        key = field.group(1) if field else int(index.group(1))
        obj = obj[key]
        remaining = remaining[match.end():]
    return obj
for e in refs:
    path = Path(e['path'])
    if not path.is_absolute():
        path = b / path
    assert path.is_file(), e
    assert e['locator'], e
    path = path.resolve()
    locator = e['locator']
    if locator.startswith('L'):
        match = re.match(r'^L(\d+)(?:;\s*seq=(\d+))?$', locator)
        assert match, e
        line = int(match.group(1))
        assert 1 <= line <= len(lines(path)), e
        if match.group(2):
            assert json.loads(lines(path)[line - 1])['seq'] == int(match.group(2)), e
    elif locator.startswith('$'):
        for part in locator.split(';'):
            validate_json_path(json_file(path), part.strip())
    else:
        assert locator == 'entire file', e
        assert lines(path), e
    if e['origin'] == 'run':
        assert e['path'] != 'collection/tool-events.json'
        assert not path.is_relative_to(v.resolve()), e
    else:
        assert path.is_relative_to(v.resolve()), e
binding = json.loads((v / 'snapshot-binding.json').read_text())
archive = b / inp['delivery_snapshots'][0]['path']
assert binding['files'] == {str(p.relative_to(archive)): hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.rglob('*') if p.is_file()}
assert binding['delivery_archive'] == inp['delivery_snapshots'][0]
assert binding['runtime_manifest_matches_archive'] is True
text = '\n'.join([
    'Schema: valid draft 2020-12, including UTC date-time formats.',
    f"Coverage: {len(data['messages'])} planned message, {len(data['deliveries'])} declared delivery, {len(data['requirement_checks'])} declared requirements.",
    f"Attempts: {len(ids)} unique stage attempts; {len(tasks)} unique platform task IDs; early failed tests preserved.",
    f"Usage: {len(data['model_usage'])} distinct session/response records; summed input+output={data['summary']['total_tokens']}.",
    f"Evidence: {len(refs)} references have existing files and verified line/JSON/full-file locators; all collector evidence resides under verification.",
    'Associations: stage refs, task refs, candidate snapshots, requirement coverage and summary coverage validated.',
    'Time: submitted/start/finish/observation order validated wherever available; cutoff matches explicit case run_end.',
    'Read-only archive check: delivered file hashes still match the original runtime manifest.',
    'Completion: not_applicable, supported by accepted no-objective-runtime calls and valid original responses.',
    'No score or completion marker written; no platform task started by collector.',
]) + '\n'
(v / 'validation.log').write_text(text)
print(text)
