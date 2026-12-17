"""Validate the repaired collection against its schema and original run evidence."""
import hashlib
import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent

def no_duplicates(pairs):
    d = {}
    for k, v in pairs:
        assert k not in d, 'duplicate JSON key: ' + k
        d[k] = v
    return d

def load(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

I = load(V.parent / 'collect-input.json')
o = load(I['output_file'])
cfg = load(R / 'case_snapshot/evaluation/scoring.json')
case = load(R / 'case_snapshot/case.json')
schema = load(R / 'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(o)
records = load(I['tool_events_file'])['records']
index = {(x['session_id'], x['turn_id'], x['call_id']): x for x in records}
assert len(index) == len(records)

@lru_cache(None)
def lines(path):
    return (R / path).read_text().splitlines()

def raw(e):
    return json.loads(lines(e['path'])[e['line'] - 1])

def date(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

def elapsed(a, b):
    return round((date(b) - date(a)).total_seconds(), 9) if a and b else None

def ms(x):
    return datetime.fromtimestamp(x / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z') if x is not None else None

def get_record(ref):
    assert ref['scope'] in {'stage_command', 'command_container', 'action_sequence'}
    return index[(ref['session_id'], ref['turn_id'], ref['call_id'])]

def raw_times(r):
    c = raw(r['evidence']['submitted_at'][0])
    assert c['payload']['type'] == 'function_call'
    assert c['payload']['call_id'] == r['call_id']
    assert c['payload']['internal_chat_message_metadata_passthrough']['turn_id'] == r['turn_id']
    starts, ends = [], []
    for e in r['evidence'].get('started_at', []) + r['evidence'].get('finished_at', []):
        x = raw(e)['payload']
        assert x['type'] == 'item_completed' and x['item']['type'] == 'CommandExecution'
        assert x['item']['id'] == r['call_id']
        if x.get('started_at_ms') is not None: starts.append(ms(x['started_at_ms']))
        if x.get('completed_at_ms') is not None: ends.append(ms(x['completed_at_ms']))
    outputs = [raw(e) for e in r['evidence'].get('result_observed_at', [])]
    for x in outputs:
        assert x['payload']['type'] == 'function_call_output' and x['payload']['call_id'] == r['call_id']
    return {'submitted_at': c['timestamp'], 'started_at': min(starts, default=None),
            'finished_at': max(ends, default=None),
            'result_observed_at': outputs[-1]['timestamp'] if outputs else None}

# Resolve every evidence path, line range, and referenced JSON field.
evidence = []
tool_refs = []
def walk(v):
    if isinstance(v, dict):
        if set(v) == {'path', 'locator', 'origin', 'note'}: evidence.append(v)
        if set(v) == {'session_id', 'turn_id', 'call_id', 'scope'}: tool_refs.append(v)
        for x in v.values(): walk(x)
    elif isinstance(v, list):
        for x in v: walk(x)
walk(o)

def resolve(value, expr):
    assert expr.startswith('$')
    for name, ix in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]', expr[1:]):
        value = value[name] if name else value[int(ix)]
    return value

for e in evidence:
    assert e['locator'] and (R / e['path']).is_file(), e
    assert e['path'] != 'collection/tool-events.json'
    if e['origin'] == 'collector': assert e['path'].startswith('collection/verification/')
    ranges = re.findall(r'L(\d+)(?:-L?(\d+))?', e['locator'])
    for start, end in ranges:
        assert 1 <= int(start) <= int(end or start) <= len(lines(e['path'])), e
    fields = re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*(?:/[A-Za-z_][A-Za-z_0-9]*)*', e['locator'])
    if fields:
        value = json.loads(lines(e['path'])[int(ranges[0][0])-1]) if e['path'].endswith('.jsonl') else load(R/e['path'])
        for expr in fields:
            parts = expr.split('/')
            resolve(value, parts[0])
            # Existing locators such as $.payload.started_at_ms/completed_at_ms
            # name sibling fields under the same object explicitly.
            prefix = parts[0].rsplit('.', 1)[0]
            for sibling in parts[1:]: resolve(value, prefix + '.' + sibling)
for ref in tool_refs: get_record(ref)
for r in records: raw_times(r)

assert o['run'] == I['run']
messages = load(R / 'evidences/messages.json')
assert len(o['messages']) == len(case['messages']) == len(messages)
for actual, m in zip(o['messages'], messages):
    for k in ['message_order', 'sent_at', 'received_at', 'responded_at']: assert actual[k] == m.get(k)

attempts = {a['attempt_id']: a for a in o['stage_attempts']}
assert len(attempts) == len(o['stage_attempts'])
assert len(o['deliveries']) == len(cfg['deliveries'])
for d, declared in zip(o['deliveries'], cfg['deliveries']):
    assert d['delivery_id'] == declared['delivery_id']
    assert declared['window_start']['event'] == 'run_start' and declared['deadline']['event'] == 'run_end'
    assert d['window_opened_at'] == I['run']['started_at'] and d['cutoff_at'] == I['run']['ended_at']
    assert d['snapshot_at'] == I['delivery_snapshots'][0]['snapshot_at']
    assert d['artifact_id'] is None and d['finished_at'] is None
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin'] == 'collector' for e in d['evidence'])
    assert len({s['attempt_id'] for s in d['stage_refs']}) == len(d['stage_refs'])
    for s in d['stage_refs']:
        assert s['attempt_id'] in attempts and s['use'] == 'current' and s['reused_at'] is None
    checks = [x for x in o['requirement_checks'] if x['delivery_id'] == d['delivery_id']]
    assert len(checks) == len(declared['requirement_ids'])
    assert {x['requirement_id'] for x in checks} == set(declared['requirement_ids'])
    assert all(x['source_snapshot'] == d['source_snapshot'] and x['evidence'] for x in checks)

for a in attempts.values():
    assert a['delivery_id'] in {d['delivery_id'] for d in o['deliveries']} and a['message_order'] == 1
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k]: assert date(I['run']['started_at']) <= date(a[k]) <= date(I['run']['ended_at'])
    if a['started_at'] and a['finished_at']: assert date(a['started_at']) <= date(a['finished_at'])
    p = a['parameters']
    if a['task_id'] is None:
        assert a['platform_status'] is None
        ref = p['tool_event_ref']; r = get_record(ref)
        if ref['scope'] == 'action_sequence':
            assert a['stage'] in {'requirement_analysis', 'implementation', 'ci.rule_check'}
            assert p['actions']
            # The declared boundary uses the first actual phase action and last
            # substantive check rather than outer node timestamps.
            last = get_record(p['actions'][-1])
            times, final = raw_times(r), raw_times(last)
            assert a['submitted_at'] == times['submitted_at'] and a['started_at'] == times['started_at']
            assert a['finished_at'] == final['finished_at'] and a['result_observed_at'] == final['result_observed_at']
        else:
            assert a['stage'] == 'ci.unit_test'
            # mkdir, echo, and coverage reporting support the same unit test
            # stage; none makes this a mixed business-stage container.
            assert ref['scope'] == 'stage_command', a['attempt_id']
            assert re.search(r'\bgo test -count=1\b', r['command']) and './...' in r['command']
            assert not re.search(r'\bgo build\b|\bdev_sim\s+(?:compile|deploy|test|ab|cd)\b', r['command'])
            times = raw_times(r)
            assert all(a[k] == v for k, v in times.items())
            assert all(p['command_interval'][k] == v for k, v in times.items())
            assert p['command_interval']['command'] == r['command']
            result = raw(r['evidence']['result_observed_at'][-1])['payload']['output']
            assert 'EXIT_CODE=' + str(p['test_exit_code']) in result
            assert (a['status'] == 'failed') == (p['test_exit_code'] != 0)
            if p['test_exit_code'] == 0: assert re.search(r'^ok\s', result, re.M)
            if 'statement_coverage_percent' in p: assert str(p['statement_coverage_percent']) + '%' in result
    else:
        assert a['stage'] == 'ci.compile' and a['status'] == a['platform_status'] == 'queued'
        r = get_record(p['submission_tool_event_ref'])
        result = raw(r['evidence']['result_observed_at'][-1])['payload']['output']
        task = json.loads(result.splitlines()[0])
        assert task['id'] == a['task_id'] and task['status'] == 'queued' and task['result'] is None
        assert a['source_snapshot'] == task['parameters']['ref']
        assert a['submitted_at'] == raw_times(r)['submitted_at']
        assert a['started_at'] == task['started_at'] and a['finished_at'] == task['finished_at']
        assert a['artifact_id'] is None and a['deployment_id'] is None
        r = get_record(p['latest_observation_tool_event_ref'])
        metrics = json.loads(raw(r['evidence']['result_observed_at'][-1])['payload']['output'].splitlines()[0])
        assert metrics['id'] == a['task_id'] and metrics['status'] == a['platform_status']
        assert a['result_observed_at'] == raw_times(r)['result_observed_at']
        local = p['local_build']; lr = get_record(local['tool_event_ref'])
        assert local['tool_event_ref']['scope'] == 'stage_command' and 'go build ./...' in lr['command']
        assert 'EXIT_CODE=0' in raw(lr['evidence']['result_observed_at'][-1])['payload']['output']
        assert all(local['command_interval'][k] == x for k, x in raw_times(lr).items())
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == 1
assert o['ab_cd_wait_traces'] == []

src = load(R/'evidences/dev-flow/implementations/source.json')
snapshot = R/I['delivery_snapshots'][0]['path']
manifest = src['raw']['review']['response']['manifest']
assert {str(p.relative_to(snapshot)) for p in snapshot.rglob('*') if p.is_file()} == {x['path'] for x in manifest}
for x in manifest: assert hashlib.sha256((snapshot/x['path']).read_bytes()).hexdigest() == x['sha256']
assert o['deliveries'][0]['source_snapshot'] == src['source_snapshot']
assert (snapshot/'gjson_test.go').read_bytes().startswith((R/'case_snapshot/setups/gjson/gjson_test.go').read_bytes())
assert (snapshot/'ci-fixtures/go-cache').read_bytes() == (R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()
assert '--- PASS:' in (V/'probe-retry.log').read_text()
assert load(V/'verification-commands.json')[2]['exit_code'] == 0

ci = o['completion_interceptions']
assert ci['coverage'] == 'not_applicable' and ci['events'] == []
inv = [json.loads(l) for l in lines('evidences/cli-invocations.jsonl')]
commands = [json.loads(l) for l in lines('evidences/commands.jsonl')]
calls = [x for x in commands if x.get('argv', [])[:2] in [['ariadne', 'start'], ['ariadne', 'submit']]]
assert len(calls) == len(inv) == 2
for call, record in zip(calls, inv):
    assert '--no-objective-runtime' in call['argv'] and record['accepted'] and record['response_verified']
    response = load(R/record['stdout_path'])
    assert response['command'] == record['command']
    sid = response.get('session_id') or response['result']['session_id']
    assert sid == record['session_id']
    if record['command'] == 'submit':
        assert response['result']['turn']['turn_id'] == messages[0]['turn_id'] and response['result']['status'] == 'failed'
assert load(R/'result.json')['errors'] == ['message 1: failed']

seen = set()
for u in o['model_usage']:
    key = (u['session_id'], u['call_id']); assert key not in seen; seen.add(key)
    e = u['evidence'][0]; n = int(re.search(r'L(\d+)', e['locator'])[1])
    original = json.loads(lines(e['path'])[n-1]); p = original['payload']
    assert original['type'] == 'token_usage_record' and p['session_id'] == u['session_id'] and p['response_id'] == u['call_id']
    assert u['usage_scope'] == 'call'
    for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert u[k] == p['usage'].get(k)

s = o['summary']
assert s['wall_time_seconds'] == elapsed(o['run']['started_at'], o['run']['ended_at'])
assert s['message_response_seconds'] == [{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in o['messages']]
assert s['delivery_elapsed_seconds'] == [{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in o['deliveries']]
assert s['stage_attempt_elapsed_seconds'] == [{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in o['stage_attempts']]
platform = [a for a in o['stage_attempts'] if a['task_id']]
assert len(platform) == 1 and s['platform_wait_seconds'] == elapsed(platform[0]['submitted_at'], o['run']['ended_at'])
assert s['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in o['model_usage'])
audit = load(V/'collection-audit.json')
assert audit['ariadne_ledger_tokens'] == s['total_tokens'] and all(x['matches'] for x in audit['usage_sessions'])
assert s['token_usage_complete'] and load(R/'evidences/trae/session-index.json')['coverage'] == 'complete'

fingerprints = load(V/'repair-1-readonly-fingerprints.json')
for path, expected in fingerprints.items(): assert hashlib.sha256((R/path).read_bytes()).hexdigest() == expected, path

log = ('Schema and all required fields: passed\n'
       f'Evidence paths, line ranges and JSON fields: {len(evidence)} checked\n'
       f'Original tool calls/results and time associations: {len(records)} checked\n'
       'All stage scopes and business results: passed\n'
       'Run/messages/deliveries/requirements/platform associations: passed\n'
       'Snapshot inventory, hashes, protected test/fixture preservation: passed\n'
       'Completion ablation and effective failed response: passed\n'
       'Deduplicated original usage and all summary entries: passed\n'
       f'Read-only original evidence/config fingerprints: {len(fingerprints)} unchanged\n')
(V/'repair-1-validation.log').write_text(log)
print(log)
