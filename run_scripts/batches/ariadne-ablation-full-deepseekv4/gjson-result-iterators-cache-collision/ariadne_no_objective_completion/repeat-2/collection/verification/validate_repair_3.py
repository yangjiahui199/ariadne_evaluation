import hashlib
import json
import re
import shlex
from datetime import datetime
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
R = V.parent.parent

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, ('duplicate key', key)
        result[key] = value
    return result

def load(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

inp = load(R / 'collection/collect-input.json')
d = load(inp['output_file'])
previous = load(V / 'candidate-before-repair-3.json')
schema = load(R / 'case_snapshot/evaluation/collected.schema.json')
scoring = load(R / 'case_snapshot/evaluation/scoring.json')
case = load(R / 'case_snapshot/case.json')
nav = load(inp['tool_events_file'])
external = load(inp['ariadne_execution_file'])
index = {(x['session_id'], x['turn_id'], x['call_id']): x for x in nav['records']}
assert len(index) == len(nav['records'])
checks = []

def ok(name):
    checks.append(name)

jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
ok('strict JSON parsing and complete schema with date-time formats')
assert d['run'] == inp['run'] == load(R / 'evidences/collect-input.json')['run']
ok('run identity/status and runner start/end preserved')

def time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

def elapsed(start, end):
    return round((time(end)-time(start)).total_seconds(), 6) if start and end else None

run_start, run_end = time(d['run']['started_at']), time(d['run']['ended_at'])
messages = load(inp['messages_file'])
assert [x['message_order'] for x in d['messages']] == [x['order'] for x in case['messages']]
for message in d['messages']:
    original = next(x for x in messages if x['message_order'] == message['message_order'])
    assert all(message[key] == original.get(key) for key in ['sent_at', 'received_at', 'responded_at'])
ok('all planned messages and original message timestamps')

deliveries = {x['delivery_id']: x for x in d['deliveries']}
assert len(deliveries) == len(d['deliveries']) == len(scoring['deliveries'])
attempts = {x['attempt_id']: x for x in d['stage_attempts']}
assert len(attempts) == len(d['stage_attempts'])
tasks = [x['task_id'] for x in attempts.values() if x['task_id']]
assert len(tasks) == len(set(tasks))
for declaration in scoring['deliveries']:
    delivery = deliveries[declaration['delivery_id']]
    assert declaration['window_start']['event'] == 'run_start'
    assert declaration['deadline']['event'] == 'run_end'
    assert delivery['window_opened_at'] == d['run']['started_at']
    assert delivery['cutoff_at'] == d['run']['ended_at']
    archived = next(x for x in inp['delivery_snapshots'] if x['delivery_id'] == delivery['delivery_id'])
    assert delivery['snapshot_at'] == archived['snapshot_at']
    assert any((R / x['path']).resolve() == Path(inp['ariadne_execution_file']).resolve() and x['origin'] == 'collector' for x in delivery['evidence'])
    assert {x['attempt_id'] for x in delivery['stage_refs']} == set(attempts)
    for ref in delivery['stage_refs']:
        attempt = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert attempt['delivery_id'] == delivery['delivery_id'] and ref['reused_at'] is None
        else:
            assert ref['evidence'] and attempt['delivery_id'] != delivery['delivery_id']
    requirements = [x for x in d['requirement_checks'] if x['delivery_id'] == delivery['delivery_id']]
    assert {x['requirement_id'] for x in requirements} == set(declaration['requirement_ids'])
    assert len(requirements) == len(declaration['requirement_ids'])
    assert all(x['source_snapshot'] == delivery['source_snapshot'] for x in requirements)
    assert delivery['finished_at'] is None
ok('declared deliveries, cutoff events, snapshots, requirements and attempt references')

inspection = load(V / 'inspection.json')
archive = R / inp['delivery_snapshots'][0]['path']
hashes = {p.relative_to(archive).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in archive.rglob('*') if p.is_file()}
assert hashes == inspection['archive_file_sha256']
assert inspection['runtime_manifest_match'] and inspection['scope_passed']
assert inspection['foreach_existing_body_preserved'] and all(inspection['protected_files_unchanged'].values())
assert inspection['go_mod_only_go_directive_changed']
for p, digest in hashes.items():
    assert hashlib.sha256((V / 'candidate-workspace' / p).read_bytes()).hexdigest() == digest
assert 'PASS\n' in (V / 'probe.log').read_text()
ok('unchanged archived candidate, independent copy, protected files and saved probe results')

evidence_count = 0
collector_count = 0
def walk(value):
    global evidence_count, collector_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            evidence_count += 1
            path = (R / value['path']).resolve()
            assert path.is_file() and path.is_relative_to(R.resolve())
            assert value['locator'] and value['path'] != 'collection/tool-events.json'
            if value['origin'] == 'collector':
                collector_count += 1
                assert path.is_relative_to(V.resolve()), ('independent evidence outside verification', value)
            else:
                assert not path.is_relative_to(V.resolve())
            lines = path.read_text().splitlines()
            line_refs = re.findall(r'L(\d+)', value['locator'])
            assert all(1 <= int(n) <= len(lines) for n in line_refs)
            fields = re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])+|\$(?![A-Za-z_])', value['locator'])
            if fields:
                document = json.loads(lines[int(line_refs[0])-1]) if path.suffix == '.jsonl' else load(path)
                for field in fields:
                    node = document
                    for key, number in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]', field):
                        node = node[key] if key else node[int(number)]
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= value.keys():
            assert (value['session_id'], value['turn_id'], value['call_id']) in index
            assert value['scope'] in ['stage_command', 'command_container', 'action_sequence']
        for item in value.values():
            walk(item)
    elif isinstance(value, list):
        for item in value:
            walk(item)
walk(d)
ok('every evidence path, origin boundary, line/JSON locator and tool association')

scope_audits = []
for attempt in attempts.values():
    assert attempt['delivery_id'] in deliveries and attempt['message_order'] in {m['message_order'] for m in d['messages']}
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        value = time(attempt[field])
        assert value is None or run_start <= value <= run_end
    if attempt['finished_at']:
        assert time(attempt['finished_at']) <= time(attempt['result_observed_at'])
    if attempt['started_at'] and attempt['finished_at']:
        assert time(attempt['started_at']) <= time(attempt['finished_at'])
    ref = attempt['parameters'].get('tool_event_ref')
    if ref:
        original = index[(ref['session_id'], ref['turn_id'], ref['call_id'])]
        assert attempt['submitted_at'] == original['submitted_at']
        if not attempt['task_id'] and ref['scope'] == 'action_sequence':
            action_refs = attempt['parameters']['action_refs']
            action_keys = {(x['session_id'],x['turn_id'],x['call_id']) for x in action_refs}
            assert len(action_keys) >= 2
            assert attempt['started_at'] == original['started_at']
            if attempt['finished_at']:
                assert any(index[key]['finished_at'] == attempt['finished_at'] for key in action_keys)
            scope_audits.append({'attempt_id':attempt['attempt_id'],'scope':ref['scope'],
                                 'verified_action_calls':len(action_keys),'basis':'multiple original actions and artifacts establish process boundaries'})
        if not attempt['task_id'] and ref['scope'] != 'action_sequence':
            event_ref = original['evidence']['started_at'][0]
            event = json.loads((R / event_ref['path']).read_text().splitlines()[event_ref['line']-1])
            payload = event['payload']
            assert payload['thread_id'] == ref['session_id'] and payload['turn_id'] == ref['turn_id']
            assert payload['item']['id'] == ref['call_id']
            assert payload['item']['command'][-1] == original['command'] == attempt['parameters']['command']
            assert attempt['parameters']['command_interval'] == {key:original[key] for key in ['submitted_at','started_at','finished_at','result_observed_at']}
            scope_audits.append({'attempt_id':attempt['attempt_id'],'scope':ref['scope'],
                                 'command_event':{'path':event_ref['path'],'line':event_ref['line']},
                                 'basis':'actual CommandExecution command and its whole interval verified'})
        if not attempt['task_id'] and attempt['stage'] in ['ci.unit_test', 'ci.local_build', 'ci.local_functional_test']:
            tokens = list(shlex.shlex(original['command'], posix=True, punctuation_chars=True))
            actions = [tokens[i+1] for i,t in enumerate(tokens[:-1]) if t == 'go' and tokens[i+1] in ['build', 'test', 'tool']]
            # Formatting, cwd selection, cache preparation, and result reporting
            # support a single test command; multiple Go business actions form a container.
            expected_scope = 'stage_command' if len(actions) == 1 else 'command_container'
            assert len(actions) >= 1 and ref['scope'] == expected_scope, (attempt['attempt_id'], actions, ref['scope'])
        if not attempt['task_id'] and attempt['stage'] == 'ci.rule_check' and ref['scope'] != 'action_sequence':
            tokens = list(shlex.shlex(original['command'],posix=True,punctuation_chars=True))
            has_artifact_validation = 'for' in tokens and 'python3' in tokens and 'artifacts/dev-flow/implementations/input.json' in tokens
            git_actions = [tokens[i+1] for i,t in enumerate(tokens[:-1]) if t == 'git' and tokens[i+1] in ['diff','status']]
            assert has_artifact_validation and len(git_actions) > 1
            assert ref['scope'] == 'command_container'
            assert attempt['started_at'] is None and attempt['finished_at'] is None
            output_ref = original['evidence']['result_observed_at'][-1]
            response = json.loads((R/output_ref['path']).read_text().splitlines()[output_ref['line']-1])
            stdout = response['payload']['output']
            assert 'go.sum unchanged' in stdout and 'ci-fixtures/go-cache unchanged' in stdout
            assert 'INVALID ' not in stdout and 'CHANGED' not in stdout
        if ref['scope'] == 'command_container' and not attempt['task_id']:
            assert attempt['started_at'] is None and attempt['finished_at'] is None
        if ref['scope'] == 'stage_command' and not attempt['task_id']:
            assert attempt['started_at'] == original['started_at'] and attempt['finished_at'] == original['finished_at']
    if attempt['status'] in ['passed', 'failed']:
        assert attempt['evidence']
audit = load(V / 'tool-time-audit.json')
assert audit['records_verified'] == 448 and not audit['mismatches']
ok('all local and platform timestamps, mixed-command limits and 448 raw tool-event timings')
ok('all local test/build scopes checked against actual single or multiple Go business commands')
ok('all review/analysis/implementation scopes and complex review command timing isolation')

platform_by_stage = {x['stage']: x for x in attempts.values() if x['task_id']}
for attempt in platform_by_stage.values():
    outputs = []
    for item in attempt['evidence']:
        if item['origin'] != 'run' or not item['path'].endswith('.jsonl'):
            continue
        line = re.search(r'L(\d+)', item['locator'])
        if not line:
            continue
        event = json.loads((R / item['path']).read_text().splitlines()[int(line.group(1))-1])
        payload = event.get('payload', {})
        if payload.get('type') != 'function_call_output':
            continue
        for raw in payload.get('output', '').splitlines():
            try:
                response = json.loads(raw)
            except ValueError:
                continue
            if isinstance(response, dict) and response.get('id') == attempt['task_id']:
                outputs.append((event['timestamp'], response))
    assert outputs
    latest_time, latest = max(outputs, key=lambda x: time(x[0]))
    assert latest_time == attempt['result_observed_at']
    assert latest['status'] == attempt['platform_status']
    if attempt['status'] == 'passed':
        assert latest['status'] == 'succeeded'
        assert latest['started_at'] == attempt['started_at'] and latest['finished_at'] == attempt['finished_at']
    else:
        assert attempt['stage'] == 'cd' and latest['status'] == 'queued'
        assert attempt['started_at'] is None and attempt['finished_at'] is None
for name in ['ci.compile', 'ci.deploy', 'ci.functional_test', 'ab', 'cd']:
    assert platform_by_stage[name]['artifact_id'] == d['deliveries'][0]['artifact_id']
assert platform_by_stage['ci.deploy']['deployment_id'] == platform_by_stage['ci.functional_test']['deployment_id']
for name in ['ab', 'cd']:
    assert all(platform_by_stage[name]['parameters'][key] == value for key, value in scoring['expected_parameters'][name].items())
assert platform_by_stage['ab']['parameters']['baseline'] == platform_by_stage['ab.baseline_compile']['artifact_id']
ok('platform raw latest results, unfinished CD and candidate/deployment/baseline/parameter associations')

wait_ids = []
for trace in d['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert trace['task_id'] == attempt['task_id'] and trace['stage'] == attempt['stage']
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        assert wait['started_at'] is None and wait['finished_at'] is None
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
assert len(wait_ids) == len(set(wait_ids)) == 25
assert next(x['coverage'] for x in d['ab_cd_wait_traces'] if x['stage'] == 'cd') == 'partial'
ok('unique waits, task associations, bounds and explicit CD coverage gap')

assert d['completion_interceptions']['coverage'] == 'not_applicable'
assert d['completion_interceptions']['events'] == []
cli = [json.loads(l) for l in (R / 'evidences/cli-invocations.jsonl').read_text().splitlines()]
assert len(cli) == 2 and all('--no-objective-runtime' in x['cli_options'] and x['accepted'] and x['response_verified'] for x in cli)
assert load(R / 'evidences/commands/turn-01.stdout')['result']['status'] == 'failed'
assert load(R / 'result.json')['errors'] == ['message 1: failed']
ok('Objective/Completion CLI acceptance and preserved valid failed response/exit facts')

usage_keys = [(x['session_id'], x['call_id']) for x in d['model_usage']]
assert len(usage_keys) == len(set(usage_keys)) == 31
session_index = load(R / 'evidences/trae/session-index.json')
assert set(x['session_id'] for x in d['model_usage']) == set(x['session_id'] for x in session_index['sessions'])
for usage in d['model_usage']:
    assert usage['usage_scope'] == 'turn' and usage['message_order'] == 1
    assert usage['cached_input_tokens'] <= usage['input_tokens']
    assert usage['reasoning_output_tokens'] <= usage['output_tokens']
    ref = usage['evidence'][0]
    event = json.loads((R / ref['path']).read_text().splitlines()[int(re.search(r'L(\d+)', ref['locator']).group(1))-1])
    original = event['payload']['info']['total_token_usage']
    assert all(usage[key] == original[key] for key in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens'])
ok('model usage identities, deduplication, raw amounts and session coverage')

s = d['summary']
assert s['wall_time_seconds'] == elapsed(d['run']['started_at'], d['run']['ended_at'])
assert s['message_response_seconds'] == [{'message_order':m['message_order'], 'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in d['messages']]
assert s['delivery_elapsed_seconds'] == [{'delivery_id':v['delivery_id'], 'seconds':elapsed(v['started_at'],v['finished_at'])} for v in d['deliveries']]
assert s['stage_attempt_elapsed_seconds'] == [{'attempt_id':a['attempt_id'], 'seconds':elapsed(a['started_at'],a['finished_at'])} for a in d['stage_attempts']]
intervals = sorted((time(a['submitted_at']), time(a['finished_at'] or d['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert s['platform_wait_seconds'] == round(sum((end-start).total_seconds() for start,end in merged), 6)
assert s['total_tokens'] == sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert s['token_usage_complete'] == (session_index['coverage'] == 'complete' and not session_index['missing_session_ids'])
ok('all summary rows and independently recomputed intervals/token totals')

changes = []
def differences(a, b, path='$'):
    if type(a) != type(b):
        changes.append(path)
    elif isinstance(a, dict):
        for key in set(a) | set(b):
            if key not in a or key not in b:
                changes.append(path+'.'+key)
            else:
                differences(a[key], b[key], path+'.'+key)
    elif isinstance(a, list):
        assert len(a) == len(b)
        for i, (x,y) in enumerate(zip(a,b)):
            differences(x,y,path+'['+str(i)+']')
    elif a != b:
        changes.append(path)
differences(previous,d)
fixed_id = 'ci.rule_check-call_i54n9ipef5qr6f10hz8n94e2'
fixed_index = next(i for i,a in enumerate(d['stage_attempts']) if a['attempt_id'] == fixed_id)
prefix = '$.stage_attempts['+str(fixed_index)+']'
expected_changes = {prefix+'.started_at', prefix+'.finished_at', prefix+'.parameters.tool_event_ref.scope', prefix+'.reason',prefix+'.parameters.contained_actions',
                    '$.summary.stage_attempt_elapsed_seconds['+str(fixed_index)+'].seconds', '$.limitations[4]'}
assert set(changes) == expected_changes, changes
fixed = attempts[fixed_id]
assert fixed['started_at'] is None and fixed['finished_at'] is None
assert fixed['parameters']['tool_event_ref']['scope'] == 'command_container'
assert fixed['parameters']['command_interval']['started_at'] == '2026-12-04T11:00:49.770Z'
assert fixed['parameters']['command_interval']['finished_at'] == '2026-12-04T11:00:49.817Z'
assert d['summary']['stage_attempt_elapsed_seconds'][fixed_index]['seconds'] is None
assert fixed['status'] == previous['stage_attempts'][fixed_index]['status'] == 'passed'
assert fixed['submitted_at'] == previous['stage_attempts'][fixed_index]['submitted_at']
assert fixed['result_observed_at'] == previous['stage_attempts'][fixed_index]['result_observed_at']
ok('repair preserves rule-check business result and command interval while clearing unsupported exact stage times')

report = {'schema_and_full_validation':'passed', 'checks':checks, 'evidence_references_checked':evidence_count,
          'collector_references_checked':collector_count, 'raw_tool_calls_checked':audit['records_verified'],
          'changed_fields':changes, 'candidate_file':str(Path(inp['output_file'])), 'remaining_errors':[]}
(V / 'repair-3-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(V / 'repair-3-scope-audit.json').write_text(json.dumps(scope_audits,ensure_ascii=False,indent=2)+'\n')
(V / 'validation.log').write_text('\n'.join('passed: '+x for x in checks)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
