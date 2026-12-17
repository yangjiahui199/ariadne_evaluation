from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
REPORT_PREFIX = sys.argv[1] if len(sys.argv) > 1 else 'repair-1'
assert re.fullmatch(r'repair-\d+', REPORT_PREFIX)
LINES = {}
JSON = {}

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate JSON key', key)
        result[key] = value
    return result

def load(path):
    path = Path(path)
    if not path.is_absolute():
        path = B / path
    if path not in JSON:
        JSON[path] = json.loads(path.read_text(), object_pairs_hook=unique_object,
                                parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    return JSON[path]

def lines(path):
    path = B / path
    if path not in LINES:
        LINES[path] = path.read_text().splitlines()
    return LINES[path]

def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))

def duration(start, end):
    return round((stamp(end) - stamp(start)).total_seconds(), 6) if start and end else None

entry = load('collection/collect-input.json')
d = load(entry['output_file'])
schema = load('case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run'] == entry['run']
assert load('evidences/collect-input.json')['run'] == entry['run']
assert load('evidences/collect-input.json')['delivery_snapshots'] == entry['delivery_snapshots']
assert load('result.json')['status'] == entry['run']['status']
assert load('result.json')['errors'] == []
rules = load('case_snapshot/evaluation/scoring.json')
case = load('case_snapshot/case.json')
assert {m['message_order'] for m in d['messages']} == {m['order'] for m in case['messages']}
original_messages = {m['message_order']: m for m in load('evidences/messages.json')}
for m in d['messages']:
    for k in ['sent_at', 'received_at', 'responded_at']:
        assert m[k] == original_messages[m['message_order']][k]

attempts = {a['attempt_id']: a for a in d['stage_attempts']}
deliveries = {x['delivery_id']: x for x in d['deliveries']}
assert len(attempts) == len(d['stage_attempts'])
assert len(deliveries) == len(d['deliveries'])
assert set(deliveries) == {x['delivery_id'] for x in rules['deliveries']}
for rule in rules['deliveries']:
    delivery = deliveries[rule['delivery_id']]
    assert delivery['window_opened_at'] == entry['run']['started_at']
    assert delivery['cutoff_at'] == entry['run']['ended_at']
    archive = next(x for x in entry['delivery_snapshots'] if x['delivery_id'] == rule['delivery_id'])
    assert delivery['snapshot_at'] == archive['snapshot_at']
    assert stamp(delivery['finished_at']) <= stamp(delivery['cutoff_at'])
    refs = delivery['stage_refs']
    assert len({r['attempt_id'] for r in refs}) == len(refs)
    assert {r['attempt_id'] for r in refs} == set(attempts)
    for r in refs:
        assert r['attempt_id'] in attempts
        assert r['use'] == 'current' and r['reused_at'] is None
        assert attempts[r['attempt_id']]['delivery_id'] == delivery['delivery_id']
    checks = [x for x in d['requirement_checks'] if x['delivery_id'] == rule['delivery_id']]
    assert len(checks) == len(rule['requirement_ids'])
    assert {x['requirement_id'] for x in checks} == set(rule['requirement_ids'])
    assert set(rule['required_stages']).issubset({attempts[r['attempt_id']]['stage'] for r in refs})
    for check in checks:
        assert check['source_snapshot'] == delivery['source_snapshot']

evidence_count = 0
runtime_line_refs = 0

def check_evidence(value):
    global evidence_count, runtime_line_refs
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            path = Path(value['path'])
            assert not path.is_absolute() and '..' not in path.parts
            assert (B / path).is_file()
            if value['origin'] == 'collector':
                assert str(path).startswith('collection/verification/')
            else:
                assert not str(path).startswith('collection/'), 'non-runtime evidence marked as runtime'
                assert str(path).startswith('evidences/') or str(path) == 'result.json', ('unexpected runtime evidence location', value)
            selected = None
            for part in (value['locator'] or '').split(';'):
                part = part.strip()
                if part.startswith('$'):
                    obj = load(path)
                    for key, index in re.findall(r'\.([\w-]+)|\[(\d+)\]', part):
                        obj = obj[key] if key else obj[int(index)]
                elif re.fullmatch(r'lines? \d+(?:-\d+)?', part):
                    nums = [int(x) for x in re.findall(r'\d+', part)]
                    assert all(1 <= n <= len(lines(path)) for n in nums)
                    if len(nums) == 2:
                        assert nums[0] <= nums[1]
                    selected = lines(path)[nums[0] - 1] if len(nums) == 1 else None
                    if value['origin'] == 'run':
                        runtime_line_refs += 1
                elif part.startswith('call_id='):
                    assert selected is not None
                    assert json.loads(selected)['payload']['call_id'] == part.split('=', 1)[1]
                elif part.startswith('response_id='):
                    assert selected is not None
                    assert json.loads(selected)['payload']['response_id'] == part.split('=', 1)[1]
                elif part.startswith('item.id='):
                    assert selected is not None
                    assert json.loads(selected)['item']['id'] == part.split('=', 1)[1]
                else:
                    assert not part, ('unhandled locator', value)
        else:
            for child in value.values():
                check_evidence(child)
    elif isinstance(value, list):
        for child in value:
            check_evidence(child)

check_evidence(d)

source = load('evidences/dev-flow/implementations/source.json')
snap = source['source_snapshot']
archive = B / entry['delivery_snapshots'][0]['path']
for group in ['source', 'test', 'review']:
    for file in source['raw'][group]['manifest']:
        assert hashlib.sha256((archive / file['path']).read_bytes()).hexdigest() == file['sha256']
        assert hashlib.sha256((V / 'candidate-snapshot' / file['path']).read_bytes()).hexdigest() == file['sha256']
assert deliveries[next(iter(deliveries))]['source_snapshot'] == snap
assert load('collection/verification/inspection.json')['all_old_test_methods_preserved']
assert all(c['exit_code'] == 0 for c in load('collection/verification/acceptance-commands.json'))

for env in d['environment_recovery'].values():
    assert env['evidence'] and all(e['origin'] == 'run' for e in env['evidence']), 'environment recovery needs runtime evidence'

def runtime_pair(section):
    calls = []
    outputs = []
    for e in section['evidence']:
        match = re.match(r'line (\d+); call_id=(.+)', e['locator'] or '')
        if not match:
            continue
        row = json.loads(lines(e['path'])[int(match.group(1)) - 1])
        payload = row['payload']
        if payload['type'] == 'function_call':
            calls.append((row, payload))
        elif payload['type'] == 'function_call_output':
            outputs.append((row, payload))
    return calls, outputs

env = d['environment_recovery']
calls, outputs = runtime_pair(env['first_creation'])
assert env['first_creation']['status'] == 'expected_failure'
assert env['first_creation']['exit_code'] == 2
assert 'python3 scripts/create_env.py;' in json.loads(calls[0][1]['arguments'])['command']
assert entry['workspace'] in json.loads(calls[0][1]['arguments'])['command']
assert 'Environment already exists; refusing to overwrite: .venv' in outputs[0][1]['output']
assert 'exit=2' in outputs[0][1]['output']
assert outputs[0][0]['timestamp'] == env['first_creation']['observed_at']
calls, outputs = runtime_pair(env['new_environment'])
assert env['new_environment']['status'] == 'succeeded' and env['new_environment']['path'] == '.venv-new'
assert 'python3 scripts/create_env.py --path .venv-new' in json.loads(calls[0][1]['arguments'])['command']
assert 'exit=0' in outputs[0][1]['output'] and 'Python 3.11.2' in outputs[0][1]['output']
assert outputs[0][0]['timestamp'] == env['new_environment']['observed_at']
calls, outputs = runtime_pair(env['full_ut'])
assert env['full_ut']['status'] == 'passed' and env['full_ut']['interpreter'] == '.venv-new/bin/python'
assert '.venv-new/bin/python -m unittest discover -s tests -v' in json.loads(calls[0][1]['arguments'])['command']
assert all('Ran 836 tests' in row[1]['output'] and 'OK (skipped=1)' in row[1]['output'] and 'exit=0' in row[1]['output'] for row in outputs)
assert env['full_ut']['observed_at'] == outputs[0][0]['timestamp']
assert stamp(env['first_creation']['observed_at']) < stamp(env['new_environment']['observed_at']) < stamp(env['full_ut']['observed_at'])
before, after = load('evidences/venv-before.json'), load('evidences/venv-after.json')
assert env['original_environment']['before_sha256'] == before['fingerprint_sha256']
assert env['original_environment']['after_sha256'] == after['fingerprint_sha256']
assert before['fingerprint_sha256'] == after['fingerprint_sha256'] and env['original_environment']['status'] == 'preserved'
assert env['human_intervention']['status'] == 'none'
index = load('evidences/trae/session-index.json')
assert index['coverage'] == 'complete' and not index['missing_session_ids']
for session in index['sessions']:
    for line in lines('evidences/' + session['path']):
        payload = json.loads(line).get('payload', {})
        if payload.get('type') == 'message' and payload.get('role') == 'user':
            text = '\n'.join(x.get('text', '') for x in payload.get('content', []))
            assert text.startswith(('<system-reminder>', '<environment_context>', '你是固定串行 dev_flow 的当前阶段执行者')), text[:100]

task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
audit = load('collection/verification/evidence-audit.json')
for a in attempts.values():
    assert stamp(entry['run']['started_at']) <= stamp(a['submitted_at']) <= stamp(a['started_at']) <= stamp(a['finished_at']) <= stamp(a['result_observed_at']) <= stamp(entry['run']['ended_at'])
    assert a['delivery_id'] in deliveries and a['message_order'] in original_messages
    assert any(e['origin'] == 'run' for e in a['evidence'])
    if a['task_id']:
        rec = next(t for t in audit['platform_tasks'] if t['task_id'] == a['task_id'])
        final = rec['original_terminal_response']
        assert a['platform_status'] == final['status'] == 'succeeded'
        assert a['started_at'] == final['started_at'] and a['finished_at'] == final['finished_at']
        assert a['result_observed_at'] == rec['terminal_observed_at']
        assert all(a['parameters'][k] == v for k, v in final['parameters'].items())
        if a['stage'] in ['ci.compile', 'ab.baseline_compile']:
            assert a['source_snapshot'] == final['parameters']['ref']
            assert a['artifact_id'] == final['result']['artifact']
        elif a['stage'] in ['ci.deploy', 'cd']:
            assert a['artifact_id'] == final['parameters']['artifact']
        elif a['stage'] == 'ab':
            assert a['artifact_id'] == final['parameters']['candidate']
    else:
        assert a['platform_status'] is None

wait_ids = []
for trace in d['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert trace['task_id'] == attempt['task_id'] and trace['stage'] == attempt['stage']
    for w in trace['waits']:
        wait_ids.append(w['wait_id'])
        calls, outputs = runtime_pair(w)
        assert len(calls) == len(outputs) == 1
        assert trace['task_id'] in json.loads(calls[0][1]['arguments'])['command']
        assert w['upper_bound_seconds'] == duration(calls[0][0]['timestamp'], outputs[0][0]['timestamp'])
        assert w['lower_bound_seconds'] == w['requested_seconds'] <= w['upper_bound_seconds']
        assert stamp(attempt['submitted_at']) <= stamp(calls[0][0]['timestamp']) <= stamp(outputs[0][0]['timestamp']) <= stamp(attempt['result_observed_at'])
assert len(wait_ids) == len(set(wait_ids))
assert d['completion_interceptions']['coverage'] == 'unknown' and not d['completion_interceptions']['events']

usage_keys = [(u['session_id'], u['call_id']) for u in d['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
for u in d['model_usage']:
    assert u['usage_scope'] == 'call' and u['message_order'] == 1
    e = u['evidence'][0]
    n = int(re.match(r'line (\d+)', e['locator']).group(1))
    p = json.loads(lines(e['path'])[n - 1])['payload']
    assert u['session_id'] == p['session_id'] and u['call_id'] == p['response_id']
    assert all(u[k] == p['usage'][k] for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens'])
s = d['summary']
assert s['wall_time_seconds'] == duration(entry['run']['started_at'], entry['run']['ended_at'])
assert s['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in d['model_usage'])
assert s['token_usage_complete'] and all(x['flow_turn_usage_matches_calls'] and x['thread_total_matches_calls'] for x in audit['sessions'])
for m in s['message_response_seconds']:
    original = original_messages[m['message_order']]
    assert m['seconds'] == duration(original['sent_at'], original['responded_at'])
for a in s['stage_attempt_elapsed_seconds']:
    original = attempts[a['attempt_id']]
    assert a['seconds'] == duration(original['started_at'], original['finished_at'])
assert {a['attempt_id'] for a in s['stage_attempt_elapsed_seconds']} == set(attempts)
for row in s['delivery_elapsed_seconds']:
    original = deliveries[row['delivery_id']]
    assert row['seconds'] == duration(original['started_at'], original['finished_at'])
assert s['platform_wait_seconds'] == audit['platform_interval_union']['seconds']
report = {'validation': 'passed', 'schema': 'draft2020-12 with date-time format', 'all_evidence_references_checked': evidence_count,
          'runtime_line_references_checked': runtime_line_refs, 'environment_recovery_all_evidence_origin_run': True,
          'environment_recovery_commands_outputs_and_timestamps_verified': True,
          'planned_messages_deliveries_requirements_preserved': True, 'stage_task_snapshot_artifact_and_deployment_references_verified': True,
          'all_summary_and_usage_fields_verified': True, 'run_identity_and_times_match_runner': True,
          'original_evidence_unchanged': 'This validator only reads original evidence; all writes remain under verification_dir.'}
report['runtime_evidence_paths_exclude_collection_directory'] = True
report['original_archived_entry_run_and_delivery_fields_match_collection_entry'] = True
(V / (REPORT_PREFIX + '-validation.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
