import datetime
import json
from pathlib import Path
import re
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
entry = json.loads((RUN/'collection/collect-input.json').read_text())
archived_entry = json.loads((RUN/'evidences/collect-input.json').read_text())
for key in ['run','sources','sessions','delivery_snapshots']:
    assert archived_entry[key] == entry[key], key
runtime_roots = [(RUN/source['path']).resolve() for source in archived_entry['sources']]
candidate_path = Path(entry['output_file'])

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

data = json.loads(candidate_path.read_text(), object_pairs_hook=no_duplicate_keys)
schema = json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
rules = json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
case = json.loads((RUN/'case_snapshot/case.json').read_text())
errors = [str(e) for e in jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).iter_errors(data)]
assert not errors, errors
assert data['run'] == entry['run']
assert {m['message_order'] for m in data['messages']} == {m['order'] for m in case['messages']}
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
expected_checks = {(d['delivery_id'], r) for d in rules['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']} == expected_checks
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
for delivery in data['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
for trace in data['ab_cd_wait_traces']:
    original = attempts[trace['attempt_id']]
    assert trace['task_id'] == original['task_id'] and trace['stage'] == original['stage']
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
assert len(data['model_usage']) == len({(u['session_id'],u['call_id']) for u in data['model_usage']})
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
recorded_messages=json.loads((RUN/'evidences/messages.json').read_text())
for message in data['messages']:
    recorded=next((m for m in recorded_messages if m['message_order']==message['message_order']),{})
    for field in ['sent_at','received_at','responded_at']:
        assert message[field]==recorded.get(field), (message['message_order'],field)

raw_cache={}
def raw_record(evidence):
    path=RUN/evidence['path']
    if path not in raw_cache:
        raw_cache[path]=path.read_text().splitlines()
    match=re.match(r'line (\d+)', evidence['locator'] or '')
    assert match, evidence
    return json.loads(raw_cache[path][int(match[1])-1])

for usage in data['model_usage']:
    raw=raw_record(usage['evidence'][0])
    assert raw['type']=='token_usage_record'
    payload=raw['payload']
    assert usage['session_id']==payload['session_id']
    assert usage['call_id']==payload['turn_id']+'/'+payload['response_id']
    for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert usage[field]==payload['usage'].get(field)
    assert usage['usage_scope']=='call'

environment=data['environment_recovery']
for name,item in environment.items():
    assert item['evidence'], name
    assert all(e['origin']=='run' and e['path'].startswith('evidences/') for e in item['evidence']), name+' needs runtime evidence'
creation=raw_record(environment['new_environment']['evidence'][0])
created=raw_record(environment['new_environment']['evidence'][1])
create_command=json.loads(creation['payload']['arguments'])['command']
assert 'python3 scripts/create_env.py --path .venv-strict' in create_command
assert created['payload']['call_id']==creation['payload']['call_id']
assert created['payload']['output'].strip()=='EXIT_CODE=0'
assert environment['new_environment']['path']=='.venv-strict'
assert environment['new_environment']['observed_at']==created['timestamp']
assert environment['first_creation']['status']=='not_run'
assert environment['first_creation']['exit_code'] is None and environment['first_creation']['observed_at'] is None
assert environment['full_ut']['interpreter']=='.venv-strict/bin/python'
ut_invoked=raw_record(environment['full_ut']['evidence'][0])
ut_returned=raw_record(environment['full_ut']['evidence'][1])
assert ut_invoked['payload']['call_id']==ut_returned['payload']['call_id']
assert '.venv-strict/bin/python -m unittest discover -s tests -v' in json.loads(ut_invoked['payload']['arguments'])['command']
assert all(text in ut_returned['payload']['output'] for text in ['EXIT_CODE=0','Ran 835 tests','OK (skipped=1)'])
assert environment['full_ut']['observed_at']==ut_returned['timestamp']
for when in ['before','after']:
    fingerprint=json.loads((RUN/('evidences/venv-'+when+'.json')).read_text())
    assert environment['original_environment'][when+'_sha256']==fingerprint['fingerprint_sha256']
assert environment['original_environment']['before_sha256']==environment['original_environment']['after_sha256']
def date(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
start, end = date(data['run']['started_at']), date(data['run']['ended_at'])
for attempt in attempts.values():
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if attempt[field]:
            assert start <= date(attempt[field]) <= end, (attempt['attempt_id'], field)
    for earlier, later in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if attempt[earlier] and attempt[later]:
            assert date(attempt[earlier]) <= date(attempt[later]), attempt['attempt_id']
    assert attempt['delivery_id'] in {d['delivery_id'] for d in data['deliveries']}
    assert attempt['message_order'] in {m['message_order'] for m in data['messages']}
    if attempt['task_id']:
        task_file=next((RUN/'evidences/dev-sim-data/tasks').glob('*/'+attempt['task_id']+'/task.json'))
        task=json.loads(task_file.read_text())
        assert attempt['submitted_at']==task['created_at']
        for key,value in task['parameters'].items():
            assert attempt['parameters'][key]==value
        if attempt['status']=='passed':
            terminal_evidence=next(e for e in attempt['evidence'] if '截止前执行方查询到平台实际终态' in e['note'] and '原始回执' in e['note'])
            terminal_record=raw_record(terminal_evidence)
            terminal_objects=[]
            for line in terminal_record['payload']['output'].splitlines():
                if line.startswith('{'):
                    try:terminal_objects.append(json.loads(line))
                    except json.JSONDecodeError:pass
            terminal=next(t for t in terminal_objects if t.get('id')==attempt['task_id'] and t.get('status')=='succeeded')
            assert attempt['started_at']==terminal['started_at'] and attempt['finished_at']==terminal['finished_at']
            assert attempt['result_observed_at']==terminal_record['timestamp']
            result=terminal.get('result') or {}
            if result.get('artifact'):assert attempt['artifact_id']==result['artifact']
            if result.get('deployment'):assert attempt['deployment_id']==result['deployment']
            if result.get('candidate'):assert attempt['artifact_id']==result['candidate']

for delivery in data['deliveries']:
    assert delivery['window_opened_at']==data['run']['started_at']
    assert delivery['cutoff_at']==data['run']['ended_at']
    snapshot=next(s for s in entry['delivery_snapshots'] if s['delivery_id']==delivery['delivery_id'])
    assert delivery['snapshot_at']==snapshot['snapshot_at']
    assert start<=date(delivery['snapshot_at'])<=date(delivery['cutoff_at'])
    assert delivery['finished_at'] is None
    assert all(ref['use']=='current' and ref['reused_at'] is None for ref in delivery['stage_refs'])
    assert {ref['attempt_id'] for ref in delivery['stage_refs']}==set(attempts)
    for check in data['requirement_checks']:
        if check['delivery_id']==delivery['delivery_id']:
            assert check['source_snapshot']==delivery['source_snapshot']

wait_ids=[]
for trace in data['ab_cd_wait_traces']:
    original=attempts[trace['attempt_id']]
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        invoked=raw_record(wait['evidence'][0]);returned=raw_record(wait['evidence'][1])
        assert invoked['payload']['call_id']==returned['payload']['call_id']
        command=json.loads(invoked['payload']['arguments'])['command']
        requests=re.findall(r'(?<![\w.])sleep\s+(\d+(?:\.\d+)?)',command)
        assert len(requests)==1 and float(requests[0])==wait['requested_seconds']
        assert '&& dev_sim' in command and trace['task_id'] in command
        assert original['submitted_at']<=invoked['timestamp']<=original['result_observed_at']
        assert wait['execution_status']=='completed' and wait['lower_bound_seconds']==wait['requested_seconds']
        bound=round((date(returned['timestamp'])-date(invoked['timestamp'])).total_seconds(),6)
        assert abs(wait['upper_bound_seconds']-bound)<0.00001
        assert wait['started_at'] is None and wait['finished_at'] is None
assert len(wait_ids)==len(set(wait_ids))

def duration(a,b):
    return round((date(b)-date(a)).total_seconds(),6) if a and b else None
assert data['summary']['wall_time_seconds']==duration(data['run']['started_at'],data['run']['ended_at'])
for row in data['summary']['stage_attempt_elapsed_seconds']:
    attempt=attempts[row['attempt_id']]
    assert row['seconds']==duration(attempt['started_at'],attempt['finished_at'])
for row in data['summary']['message_response_seconds']:
    message=next(m for m in data['messages'] if m['message_order']==row['message_order'])
    assert row['seconds']==duration(message['sent_at'],message['responded_at'])
for row in data['summary']['delivery_elapsed_seconds']:
    delivery=next(d for d in data['deliveries'] if d['delivery_id']==row['delivery_id'])
    assert row['seconds']==duration(delivery['started_at'],delivery['finished_at'])
intervals=sorted((date(a['submitted_at']),date(a['finished_at'] or data['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged=[]
for begin,finish in intervals:
    if merged and begin<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],finish))
    else:merged.append((begin,finish))
assert data['summary']['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
evidence_count = 0
def check_evidence(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path','locator','origin','note'}:
            path = Path(value['path'])
            resolved = path if path.is_absolute() else RUN/path
            assert resolved.exists(), value
            if value['origin'] == 'run':
                assert any(resolved.resolve().is_relative_to(root) for root in runtime_roots), 'non-runtime evidence marked as runtime: '+str(resolved)
            if resolved.suffix=='.jsonl' and value['locator']:
                lines=resolved.read_text().splitlines()
                for line in re.findall(r'line (\d+)',value['locator']):
                    assert 1<=int(line)<=len(lines), value
                call_id=re.search(r'call_id=([^;\s]+)',value['locator'])
                line=re.match(r'line (\d+)',value['locator'])
                if call_id and line:
                    raw=json.loads(lines[int(line[1])-1])
                    assert raw.get('payload',{}).get('call_id')==call_id[1], value
            if value['origin'] == 'collector':
                assert resolved.resolve().is_relative_to(HERE.resolve()), value
            evidence_count += 1
        for child in value.values():
            check_evidence(child)
    elif isinstance(value, list):
        for child in value:
            check_evidence(child)
check_evidence(data)
report = {'candidate': str(candidate_path.relative_to(RUN)), 'schema_valid': True, 'duplicate_keys': False,
          'identity_matches_input': True, 'all_planned_messages_deliveries_checks_retained': True,
          'attempt_task_usage_ids_unique': True, 'references_valid': True,
          'timestamps_within_run_and_ordered': True, 'all_evidence_paths_exist': True,
          'collector_evidence_confined_to_verification_dir': True,
          'all_runtime_evidence_within_archived_run_sources': True,
          'referenced_archived_input_fields_match_current_runner_input': True,
          'environment_recovery_runtime_evidence_only': True,
          'environment_commands_results_observation_times_match_raw_records': True,
          'usage_records_match_original_calls': True,
          'platform_parameters_terminal_times_match_runtime_responses': True,
          'wait_bounds_match_original_tool_call_pairs': True,
          'summary_recomputed_from_collected_facts': True,
          'evidence_reference_count': evidence_count, 'requirement_checks': len(data['requirement_checks']),
          'attempts': len(attempts), 'platform_tasks': len(tasks), 'model_usage_records': len(data['model_usage'])}
(HERE/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
