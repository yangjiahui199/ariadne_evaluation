import collections
import datetime as dt
import hashlib
import json
import pathlib
import re
from jsonschema import Draft202012Validator, FormatChecker

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
P = pathlib.Path(I['output_file'])
def pairs(items):
    d = {}
    for k, v in items:
        if k in d:
            raise ValueError('Duplicate key: ' + k)
        d[k] = v
    return d
d = json.loads(P.read_text(), object_pairs_hook=pairs, parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
s = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(s, format_checker=FormatChecker()).validate(d)
assert d['run'] == I['run']
input_audit = json.loads((V / 'runner-input-audit.json').read_text())
assert input_audit['source_input']['sha256'] == hashlib.sha256((B / input_audit['source_input']['path']).read_bytes()).hexdigest()
assert input_audit['run'] == I['run']
assert input_audit['delivery_snapshots'] == I['delivery_snapshots']
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
assert {x['delivery_id'] for x in d['deliveries']} == {x['delivery_id'] for x in scoring['deliveries']}
expected_checks = {(x['delivery_id'], req) for x in scoring['deliveries'] for req in x['requirement_ids']}
assert {(x['delivery_id'], x['requirement_id']) for x in d['requirement_checks']} == expected_checks
expected_messages = json.loads((B / 'evidences/messages.json').read_text())
assert len(d['messages']) == len(expected_messages)
for a, b in zip(d['messages'], expected_messages):
    assert all(a[k] == b[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at'])
ids = [a['attempt_id'] for a in d['stage_attempts']]
assert len(ids) == len(set(ids))
byid = {a['attempt_id']: a for a in d['stage_attempts']}
tasks = [a['task_id'] for a in d['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks))
for delivery in d['deliveries']:
    assert any(x['path'] == 'collection/verification/ariadne-execution.json' and x['origin'] == 'collector' for x in delivery['evidence'])
    assert {x['attempt_id'] for x in delivery['stage_refs']} <= set(ids)
    for x in delivery['stage_refs']:
        assert x['use'] == 'current' and x['reused_at'] is None
    assert delivery['cutoff_at'] == I['run']['ended_at']
    assert delivery['snapshot_at'] <= delivery['cutoff_at']
    assert delivery['finished_at'] <= delivery['cutoff_at']
for a in d['stage_attempts']:
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k]:
            assert a[k] <= I['run']['ended_at'], (a['attempt_id'], k)
    if a['submitted_at'] and a['started_at']:
        assert a['submitted_at'] <= a['started_at']
    if a['started_at'] and a['finished_at']:
        assert a['started_at'] <= a['finished_at']
    if a['finished_at'] and a['result_observed_at']:
        assert a['finished_at'] <= a['result_observed_at']
for t in d['ab_cd_wait_traces']:
    a = byid[t['attempt_id']]
    assert a['task_id'] == t['task_id'] and a['stage'] == t['stage']
    assert len({w['wait_id'] for w in t['waits']}) == len(t['waits'])
    for w in t['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
usageids = [(u['session_id'], u['call_id']) for u in d['model_usage']]
assert len(usageids) == len(set(usageids))
audit = json.loads((V / 'raw-audit.json').read_text())
assert len(d['model_usage']) == len(audit['usage_records'])
known_sessions = {x['session_id'] for x in I['sessions'] if '/trae/' in x['path']}
assert {u['session_id'] for u in d['model_usage']} == known_sessions
per_session = collections.defaultdict(lambda: collections.Counter())
for u in d['model_usage']:
    for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        per_session[u['session_id']][k] += u[k]
for r in audit['usage_records']:
    p = r['payload']
    final = p['thread_token_usage']
    r['session_id'] = p['session_id']
for sid in known_sessions:
    rr = [r for r in audit['usage_records'] if r['payload']['session_id'] == sid]
    cumulative = rr[-1]['payload']['thread_token_usage']
    assert all(per_session[sid][k] == cumulative[k] for k in per_session[sid])
assert d['summary']['token_usage_complete'] is True
assert d['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in d['model_usage'])
assert {x['attempt_id'] for x in d['summary']['stage_attempt_elapsed_seconds']} == set(ids)
assert {x['message_order'] for x in d['summary']['message_response_seconds']} == {m['message_order'] for m in d['messages']}
assert {x['delivery_id'] for x in d['summary']['delivery_elapsed_seconds']} == {x['delivery_id'] for x in d['deliveries']}
def seconds(start, end):
    if start is None or end is None:
        return None
    return round((dt.datetime.fromisoformat(end.replace('Z', '+00:00')) - dt.datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds(), 6)
assert d['summary']['wall_time_seconds'] == seconds(d['run']['started_at'], d['run']['ended_at'])
message_map = {m['message_order']: m for m in d['messages']}
for row in d['summary']['message_response_seconds']:
    message = message_map[row['message_order']]
    assert row['seconds'] == seconds(message['sent_at'], message['responded_at'])
delivery_map = {x['delivery_id']: x for x in d['deliveries']}
for row in d['summary']['delivery_elapsed_seconds']:
    delivery = delivery_map[row['delivery_id']]
    assert row['seconds'] == seconds(delivery['started_at'], delivery['finished_at'])
for t in d['summary']['stage_attempt_elapsed_seconds']:
    a = byid[t['attempt_id']]
    assert t['seconds'] == seconds(a['started_at'], a['finished_at'])
regions = sorted((a['submitted_at'], a['finished_at'] or d['run']['ended_at']) for a in d['stage_attempts'] if a['task_id'])
merged = []
for lo, hi in regions:
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
assert d['summary']['platform_wait_seconds'] == round(sum(seconds(lo, hi) for lo, hi in merged), 6)

cache = {}
evidence_count = 0
json_locator_count = 0
def check_json_locator(document, expression):
    value = document
    tokens = re.findall(r'\.([^\.\[\];\s]+)|\[(\d+)\]', expression[1:])
    for name, index in tokens:
        if name:
            assert isinstance(value, dict) and name in value, expression
            value = value[name]
        else:
            assert isinstance(value, list) and int(index) < len(value), expression
            value = value[int(index)]
    return value
def check_evidence(x):
    global evidence_count, json_locator_count
    if isinstance(x, dict):
        if set(['path', 'locator', 'origin', 'note']) <= set(x):
            evidence_count += 1
            p = pathlib.Path(x['path'])
            if not p.is_absolute():
                p = B / p
            assert p.is_file(), x
            assert x['locator'], x
            assert 'collection/tool-events.json' not in x['path']
            if x['origin'] == 'run':
                assert x['path'].startswith('evidences/') or x['path'] == 'result.json', x
            else:
                assert p.resolve().is_relative_to(V.resolve()), ('independent evidence outside verification', x)
            if str(p) not in cache:
                cache[str(p)] = p.read_text().splitlines()
            lines = cache[str(p)]
            line_ranges = []
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?', x['locator']):
                first = int(m[1])
                last = int(m[2] or m[1])
                assert 1 <= first <= last <= len(lines), (x, len(lines))
                line_ranges.append((first, last))
            expressions = re.findall(r'\$(?:\.[^\.\[\];\s]+|\[\d+\])*', x['locator'])
            if expressions:
                if p.suffix == '.jsonl':
                    assert len(line_ranges) == 1 and line_ranges[0][0] == line_ranges[0][1], x
                    document = json.loads(lines[line_ranges[0][0] - 1])
                else:
                    document = json.loads('\n'.join(lines))
                for expression in expressions:
                    check_json_locator(document, expression)
                    json_locator_count += 1
        for v in x.values():
            check_evidence(v)
    elif isinstance(x, list):
        for v in x:
            check_evidence(v)
check_evidence(d)
raw_calls = {(x['event']['session_id'], x['event']['turn_id'], x['event']['call_id']): x for x in audit['tool_calls']}
for a in d['stage_attempts']:
    p = a['parameters']
    if 'tool_event_ref' not in p:
        continue
    ref = p['tool_event_ref']
    key = tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])
    assert key in raw_calls
    actual = raw_calls[key]['event']
    if 'command_interval' in p:
        assert p['command_interval'] == {k: actual[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
    if ref['scope'] == 'stage_command':
        assert all(a[k] == actual[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'])
    for action in p.get('action_sequence', []):
        ref = action['tool_event_ref']
        event = raw_calls[tuple(ref[k] for k in ['session_id', 'turn_id', 'call_id'])]['event']
        assert action['interval'] == {k: event[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
for a in d['stage_attempts']:
    if not a['task_id']:
        continue
    responses = [r for r in audit['platform_responses'] if r['response']['id'] == a['task_id']]
    terminal = next(r for r in responses if r['response'].get('result') and r['response'].get('finished_at'))
    assert a['started_at'] == terminal['response']['started_at']
    assert a['finished_at'] == terminal['response']['finished_at']
    assert a['result_observed_at'] == terminal['observed_at']
    assert a['platform_status'] == terminal['response']['status']
    assert a['parameters']['platform_result'] == terminal['response']['result']
    assert all(a['parameters'][k] == v for k, v in terminal['response']['parameters'].items())
assert all(x['matches'] for x in json.loads((V / 'independent-verification.json').read_text())['files'].values())
source = next(a for a in d['stage_attempts'] if a['stage'] == 'ci.compile' and a['task_id'])
deploy = next(a for a in d['stage_attempts'] if a['stage'] == 'ci.deploy')
functional = next(a for a in d['stage_attempts'] if a['stage'] == 'ci.functional_test')
ab = next(a for a in d['stage_attempts'] if a['stage'] == 'ab')
cd = next(a for a in d['stage_attempts'] if a['stage'] == 'cd')
assert source['artifact_id'] == deploy['artifact_id'] == functional['artifact_id'] == ab['artifact_id'] == cd['artifact_id']
assert deploy['deployment_id'] == functional['deployment_id']
for a in [source, deploy, functional, ab, cd]:
    assert a['source_snapshot'] == d['deliveries'][0]['source_snapshot']
report = {'schema_valid': True, 'run_identity_matches_input': True, 'message_delivery_requirement_sets_complete': True, 'attempt_ids_and_task_ids_unique': True, 'evidence_references_checked': evidence_count, 'evidence_files_checked': len(cache), 'json_field_locators_checked': json_locator_count, 'independent_evidence_within_verification': True, 'runner_input_provenance_matches': True, 'raw_command_intervals_and_platform_results_match': True, 'time_links_valid': True, 'summary_recomputed': True, 'model_usage_calls': len(d['model_usage']), 'usage_sessions': len(known_sessions), 'per_session_usage_matches_cumulative': True, 'source_artifact_deployment_links_valid': True, 'candidate_sha256': hashlib.sha256(P.read_bytes()).hexdigest(), 'output_file': str(P)}
(V / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
