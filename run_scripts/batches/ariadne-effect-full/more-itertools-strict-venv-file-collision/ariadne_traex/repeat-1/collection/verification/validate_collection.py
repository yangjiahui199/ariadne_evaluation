import hashlib
import json
import pathlib
import re
from datetime import datetime

import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'duplicate JSON key: {key}'
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=no_duplicate_keys,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


entry = read(B/'collection/collect-input.json')
d = read(pathlib.Path(entry['output_file']))
schema = read(B/'case_snapshot/evaluation/collected.schema.json')
scoring = read(B/'case_snapshot/evaluation/scoring.json')
case = read(B/'case_snapshot/case.json')
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(d))
assert not errors, [(list(e.path), e.message) for e in errors]
assert d['run'] == entry['run'] == read(B/'evidences/collect-input.json')['run']
dt = lambda t: datetime.fromisoformat(t.replace('Z', '+00:00'))
duration = lambda a, b: round((dt(b)-dt(a)).total_seconds(), 9) if a and b else None
opened, ended = dt(d['run']['started_at']), dt(d['run']['ended_at'])
raw_messages = read(B/'evidences/messages.json')
assert len(d['messages']) == len(case['messages']) == len(raw_messages)
for m, original in zip(d['messages'], raw_messages):
    for key in ['message_order', 'sent_at', 'received_at', 'responded_at']:
        assert m[key] == original[key]

deliveries = {x['delivery_id']: x for x in d['deliveries']}
assert len(deliveries) == len(d['deliveries']) == len(scoring['deliveries'])
attempts = {x['attempt_id']: x for x in d['stage_attempts']}
assert len(attempts) == len(d['stage_attempts'])
task_ids = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(set(task_ids)) == len(task_ids)
actual_tasks = {read(p)['id'] for p in (B/'evidences/dev-sim-data/tasks').rglob('task.json')}
assert set(task_ids) == actual_tasks
for a in attempts.values():
    assert a['delivery_id'] in deliveries and a['message_order'] in {m['message_order'] for m in d['messages']}
    times = [dt(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert times == sorted(times) and all(opened <= t <= ended for t in times), a['attempt_id']
    if a['task_id']:
        candidates = [e for e in a['evidence'] if e['path'].endswith('.json') and '终态' in e['note']]
        terminal = next(read(B/e['path']) for e in candidates if read(B/e['path']).get('id') == a['task_id'])
        assert terminal['status'] == a['platform_status'] == 'succeeded'
        assert a['submitted_at'] == terminal['created_at']
        assert a['started_at'] == terminal['started_at']
        assert a['finished_at'] == terminal['finished_at']
        assert a['parameters']['request_id'] == terminal['request_id']
        for key, value in terminal['parameters'].items():
            assert a['parameters'][key] == value
        if a['stage'] in ['ci.compile', 'ab.baseline_compile']:
            assert a['artifact_id'] == terminal['result']['artifact']
            assert a['source_snapshot'] == terminal['parameters']['ref']
        elif a['stage'] == 'ci.deploy':
            assert a['deployment_id'] == terminal['result']['deployment']
            assert a['artifact_id'] == terminal['parameters']['artifact']
            assert terminal['result']['healthy'] is True
        elif a['stage'] == 'ab':
            assert a['artifact_id'] == terminal['parameters']['candidate']
            assert terminal['result']['verdict'] == 'passed'
        elif a['stage'] == 'cd':
            assert a['artifact_id'] == terminal['parameters']['artifact']
            assert terminal['result']['verdict'] == 'released'
        elif a['stage'] == 'ci.functional_test':
            assert terminal['result']['verdict'] == 'passed'

for declared in scoring['deliveries']:
    dl = deliveries[declared['delivery_id']]
    assert dl['window_opened_at'] == d['run']['started_at']
    assert dl['cutoff_at'] == d['run']['ended_at']
    snap = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == dl['delivery_id'])
    assert dl['snapshot_at'] == snap['snapshot_at'] and dt(dl['snapshot_at']) <= ended
    refs = dl['stage_refs']
    assert len({r['attempt_id'] for r in refs}) == len(refs)
    assert all(r['attempt_id'] in attempts for r in refs)
    assert all(r['use'] == 'current' and r['reused_at'] is None for r in refs)
    required = [attempts[r['attempt_id']] for r in refs if attempts[r['attempt_id']]['stage'] in declared['required_stages']]
    assert {a['stage'] for a in required} == set(declared['required_stages'])
    assert dl['finished_at'] == max(a['result_observed_at'] for a in required)
    assert opened <= dt(dl['started_at']) <= dt(dl['finished_at']) <= dt(dl['cutoff_at'])
    ci = read(B/'evidences/dev-flow/ci-tests/ci.json')
    assert (dl['source_snapshot'], dl['artifact_id']) == (ci['source_snapshot'], ci['artifact_ref'])
    checks = [r for r in d['requirement_checks'] if r['delivery_id'] == dl['delivery_id']]
    assert len(checks) == len(declared['requirement_ids'])
    assert {r['requirement_id'] for r in checks} == set(declared['requirement_ids'])
    assert all(r['source_snapshot'] == dl['source_snapshot'] for r in checks)

ev_count = 0
files = {}
locator_checks = 0


def check_evidence(e):
    global ev_count, locator_checks
    ev_count += 1
    path = pathlib.Path(e['path'])
    assert not path.is_absolute() and '..' not in path.parts
    f = B/path
    assert f.is_file(), e
    if e['origin'] == 'collector':
        assert e['path'].startswith('collection/verification/')
    else:
        assert not e['path'].startswith('collection/verification/')
    if e['path'] not in files:
        files[e['path']] = f.read_text()
    raw = files[e['path']]
    loc = e['locator']
    assert loc, e
    if loc.startswith('$'):
        payload = read(f)
        for selector in loc.split(';'):
            selector = selector.strip()
            assert selector.startswith('$')
            cursor = payload
            tokens = re.findall(r'\.([\w]+)|\[(\d+)\]', selector[1:])
            for key, index in tokens:
                cursor = cursor[key] if key else cursor[int(index)]
    elif re.match(r'^lines? \d', loc):
        line_part = loc.split(';', 1)[0]
        indices = re.findall(r'\d+', line_part)
        assert indices and all(1 <= int(n) <= len(raw.splitlines()) for n in indices)
        match = re.search(r'call_id=([^; ]+)', loc)
        if match:
            selected = [json.loads(raw.splitlines()[int(n)-1]) for n in indices]
            assert all(item['payload'].get('call_id') == match[1] for item in selected)
            assert selected[0]['payload']['type'] in ['function_call', 'custom_tool_call']
            assert selected[-1]['payload']['type'] in ['function_call_output', 'custom_tool_call_output']
    elif loc.startswith('seq '):
        numbers = [int(n) for n in re.findall(r'\d+', loc.split(';',1)[0])]
        seqs = {json.loads(s)['seq'] for s in raw.splitlines()}
        assert all(n in seqs for n in numbers)
        if len(numbers) == 2:
            assert set(range(numbers[0],numbers[1]+1)) <= seqs
    elif loc == 'entire diff':
        assert raw.startswith('diff --git')
    elif loc == 'more.py docstring; more.pyi signature; added SplitIntoTests':
        assert all(s in raw for s in ['more.py', 'more.pyi', 'SplitIntoTests', 'strict'])
    elif loc == 'split_into definition':
        assert 'def split_into(iterable, sizes, *, strict=False):' in raw
    else:
        assert loc.startswith('test_') and re.search(re.escape(loc) + r'.*\.\.\. ok', raw), e
    locator_checks += 1


def visit(o):
    if isinstance(o, dict):
        if {'path', 'locator', 'origin', 'note'} <= o.keys():
            check_evidence(o)
        else:
            for value in o.values():
                visit(value)
    elif isinstance(o, list):
        for value in o:
            visit(value)


visit(d)
recovery = d['environment_recovery']
for part in recovery.values():
    assert part['evidence']
    assert all(e['origin'] == 'run' and e['path'].startswith('evidences/') for e in part['evidence'])
raw_rollout = B/'evidences/trae/sessions/2026/11/28/rollout-2026-11-28T12-12-07-01a2205a-6f49-7133-acd0-7e8d54dbffac.jsonl'
events = [json.loads(s) for s in raw_rollout.read_text().splitlines()]
env_calls = []
for name, call_line, out_line in [('first_creation',261,263), ('new_environment',268,273), ('full_ut',277,281)]:
    call, out = events[call_line-1], events[out_line-1]
    assert call['payload']['call_id'] == out['payload']['call_id']
    assert recovery[name]['observed_at'] == out['timestamp']
    assert opened <= dt(call['timestamp']) <= dt(out['timestamp']) <= ended
    env_calls.append((json.loads(call['payload']['arguments'])['command'], out['payload']['output']))
assert 'python3 -m venv --without-pip .venv' in env_calls[0][0]
assert 'exit_code=1' in env_calls[0][1] and 'Unable to create directory' in env_calls[0][1]
assert recovery['first_creation']['status'] == 'expected_failure' and recovery['first_creation']['exit_code'] == 1
assert recovery['new_environment']['path'] in env_calls[1][0] and 'python3 -m venv --without-pip' in env_calls[1][0]
assert 'exit_code=0' in env_calls[1][1] and recovery['new_environment']['status'] == 'succeeded'
assert recovery['full_ut']['interpreter'] == recovery['new_environment']['path']+'/bin/python'
assert '-m unittest discover -s tests -v' in env_calls[2][0] and 'exit_code=0' in env_calls[2][1]
assert recovery['full_ut']['status'] == 'passed'
assert 'exit_code=0' in (B/'evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.exitcode').read_text()
ut = (B/'evidences/dev-flow/ci-tests/unit-test/attempts/0001/unittest.stderr').read_text()
assert 'Ran 836 tests in 16.337s' in ut and 'OK (skipped=1)' in ut
before, after = read(B/'evidences/venv-before.json'), read(B/'evidences/venv-after.json')
assert recovery['original_environment']['before_sha256'] == before['fingerprint_sha256']
assert recovery['original_environment']['after_sha256'] == after['fingerprint_sha256']
assert before['fingerprint_sha256'] == after['fingerprint_sha256']
assert dt(before['observed_at']) < dt(raw_messages[0]['sent_at'])
assert dt(after['observed_at']) <= ended
assert recovery['original_environment']['status'] == 'preserved'
root = next((B/'evidences/ariadne/sessions').iterdir())
root_events = [json.loads(s) for s in (root/'events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in root_events] == list(range(1,len(root_events)+1))
assert read(root/'trace_events.meta.json')['indexed_event_seq'] == len(root_events)
assert len((root/'turns.jsonl').read_text().splitlines()) == 1
assert recovery['human_intervention']['status'] == 'none'
assert not d['completion_interceptions']['events']
gates = [e for e in root_events if e['type'] == 'completion_gate.evaluated']
assert len(gates) == 1 and gates[0]['status'] == 'complete'

wait_ids = set()
for trace in d['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert (trace['task_id'],trace['stage']) == (a['task_id'],a['stage'])
    for w in trace['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['execution_status'] == 'completed'
        assert w['started_at'] is None and w['finished_at'] is None
        assert w['lower_bound_seconds'] == w['requested_seconds'] <= w['upper_bound_seconds']
        e = w['evidence'][0]
        nums = [int(n) for n in re.findall(r'\d+', e['locator'].split(';',1)[0])]
        raw = files[e['path']].splitlines()
        call, out = (json.loads(raw[n-1]) for n in nums)
        assert dt(a['submitted_at']) <= dt(call['timestamp']) <= dt(out['timestamp']) <= dt(a['result_observed_at'])
        assert duration(call['timestamp'],out['timestamp']) == w['upper_bound_seconds']

assert len({(u['session_id'],u['call_id']) for u in d['model_usage']}) == len(d['model_usage'])
for usage in d['model_usage']:
    e = usage['evidence'][0]
    n = int(re.search(r'line (\d+)',e['locator'])[1])
    original = json.loads(files[e['path']].splitlines()[n-1])
    payload = original['payload']
    assert original['type'] == 'token_usage_record' and dt(original['timestamp']) <= ended
    assert usage['call_id'] == payload['turn_id']+'/'+payload['response_id']
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert usage[key] == payload['usage'][key]
assert d['summary']['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
listed = {s['session_id'] for s in entry['sessions'] if s['path'].endswith('.jsonl')}
assert listed == {u['session_id'] for u in d['model_usage']}
for sid in listed:
    us = [u for u in d['model_usage'] if u['session_id'] == sid]
    raw = files[us[-1]['evidence'][0]['path']].splitlines()
    records = [json.loads(s) for s in raw if json.loads(s)['type'] == 'token_usage_record']
    for key in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens']:
        assert sum(u[key] for u in us) == records[-1]['payload']['thread_token_usage'][key]
assert d['summary']['token_usage_complete'] is True
assert d['summary']['wall_time_seconds'] == duration(d['run']['started_at'],d['run']['ended_at'])
assert d['summary']['message_response_seconds'] == [{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in d['messages']]
assert d['summary']['delivery_elapsed_seconds'] == [{'delivery_id':dl['delivery_id'],'seconds':duration(dl['started_at'],dl['finished_at'])} for dl in d['deliveries']]
assert d['summary']['stage_attempt_elapsed_seconds'] == [{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in d['stage_attempts']]
intervals = sorted((dt(a['submitted_at']),dt(a['finished_at'])) for a in attempts.values() if a['task_id'])
merged = []
for start, finish in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0],max(merged[-1][1],finish))
    else:
        merged.append((start,finish))
assert d['summary']['platform_wait_seconds'] == sum((finish-start).total_seconds() for start,finish in merged)
inspection = read(V/'inspection.json')
for item in inspection['manifest_comparisons']:
    assert item['matched']
    p = V/'delivery-copy'/item['path']
    assert hashlib.sha256(p.read_bytes()).hexdigest() == item['expected_sha256'] == item['actual_sha256']
assert inspection['all_original_test_nodes_preserved']
assert len(inspection['added_split_into_tests']) == 8
assert read(V/'requirement-probe-command.json')['exit_code'] == 0
result = {'schema_valid': True, 'all_fields_and_references_checked': True,
          'evidence_references': ev_count, 'locators_checked': locator_checks,
          'environment_recovery_runtime_evidence_only': True,
          'runtime_environment_command_results_verified': True,
          'messages':len(d['messages']), 'deliveries':len(d['deliveries']),
          'requirement_checks':len(d['requirement_checks']), 'stage_attempts':len(attempts),
          'platform_tasks':len(task_ids), 'waits':len(wait_ids), 'model_usage_calls':len(d['model_usage']),
          'run_status':d['run']['status'], 'original_result_errors':read(B/'result.json')['errors']}
(V/'validation-repair-1.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
