import hashlib
import json
import re
from functools import cache
from datetime import datetime
from pathlib import Path
import jsonschema
V=Path.cwd();B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text()); C=json.loads(Path(I['output_file']).read_text()); S=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text()); SC=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
def unique_object(pairs):
 result={}
 for key,value in pairs:
  assert key not in result, ('duplicate JSON key',key)
  result[key]=value
 return result
def reject_constant(value):raise AssertionError(('nonfinite JSON constant',value))
C=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=unique_object,parse_constant=reject_constant)
validator=jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker());errors=list(validator.iter_errors(C))
for error in errors:print('SCHEMA ERROR',list(error.path),error.message)
assert not errors
assert C['run']==I['run']
case=json.loads((B/'case_snapshot/case.json').read_text())
assert {m['message_order'] for m in C['messages']}=={m['order'] for m in case['messages']}
assert {d['delivery_id'] for d in C['deliveries']}=={d['delivery_id'] for d in SC['deliveries']}
assert len(C['messages'])==len({m['message_order'] for m in C['messages']})
assert len(C['deliveries'])==len({d['delivery_id'] for d in C['deliveries']})
assert len(C['requirement_checks'])==len({(q['delivery_id'],q['requirement_id']) for q in C['requirement_checks']})
a={a['attempt_id']:a for a in C['stage_attempts']};assert len(a)==len(C['stage_attempts'])
tasks=[x['task_id'] for x in a.values() if x['task_id']];assert len(tasks)==len(set(tasks))
assert len(C['model_usage'])==len({(u['session_id'],u['call_id']) for u in C['model_usage']})
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
end=dt(C['run']['ended_at']);start=dt(C['run']['started_at'])
for x in a.values():
 times=[dt(x[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if x[k]]
 assert all(start<=t<=end for t in times),x['attempt_id']
 assert times==sorted(times),x['attempt_id']
for d in C['deliveries']:
 assert dt(d['cutoff_at'])<=end
 assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
 for r in d['stage_refs']:
  assert r['attempt_id'] in a
  if r['use']=='current':assert a[r['attempt_id']]['delivery_id']==d['delivery_id']
 expected=next(x['requirement_ids'] for x in SC['deliveries'] if x['delivery_id']==d['delivery_id'])
 assert {q['requirement_id'] for q in C['requirement_checks'] if q['delivery_id']==d['delivery_id']}==set(expected)
 assert all(q['source_snapshot']==d['source_snapshot'] for q in C['requirement_checks'] if q['delivery_id']==d['delivery_id'])
for w in C['ab_cd_wait_traces']:
 assert w['attempt_id'] in a
 assert w['task_id']==a[w['attempt_id']]['task_id'] and w['stage']==a[w['attempt_id']]['stage']
 assert len(w['waits'])==len({x['wait_id'] for x in w['waits']})
 for x in w['waits']:
  if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
evidence_count=0

@cache
def evidence_lines(path):
 return Path(path).read_text().splitlines()

@cache
def evidence_json(path):
 return json.loads(Path(path).read_text())

def json_location(value, location):
 assert location.startswith('$'), location
 suffix=location[1:]
 while suffix:
  match=re.match(r'^\.([A-Za-z_][A-Za-z_0-9]*)|^\[(\d+)\]',suffix)
  assert match, location
  value=value[match.group(1)] if match.group(1) is not None else value[int(match.group(2))]
  suffix=suffix[len(match.group(0)):]
 return value

def audit(obj):
 global evidence_count
 if isinstance(obj,dict):
  if set(obj)=={'path','locator','origin','note'}:
   evidence_count+=1
   p=Path(obj['path']);p=p if p.is_absolute() else B/p
   assert p.is_file(),obj
   resolved=p.resolve()
   if obj['origin']=='collector':
    assert resolved.is_relative_to(V.resolve()),obj
   else:
    assert resolved.is_relative_to((B/'evidences').resolve()),('non-runtime evidence marked as runtime',obj)
   if obj['locator'] and obj['locator'].startswith('line '):
    line=int(obj['locator'][5:]);assert 1<=line<=len(evidence_lines(str(p))),obj
   elif obj['locator'] and obj['locator'].startswith('$'):
    for location in obj['locator'].split(';'):
     json_location(evidence_json(str(p)),location.strip())
   elif obj['locator'] is not None:
    assert obj['locator'] in ['完整对象','完整文件'],obj
  for v in obj.values():audit(v)
 elif isinstance(obj,list):
  for v in obj:audit(v)
audit(C)
assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])
for key,value in C['environment_recovery'].items():
 assert value['evidence'],key
 assert all(e['origin']=='run' for e in value['evidence']), ('environment recovery needs runtime evidence',key)

sp=B/I['sessions'][0]['path']
rows=[json.loads(line) for line in evidence_lines(str(sp))]
def raw(line):return rows[line-1]
def command(line):return json.loads(raw(line)['payload']['arguments'])['command']
def output(line):return raw(line)['payload']['output']
env=C['environment_recovery']
assert env['first_creation']['status']=='expected_failure'
assert 'python3 -m venv --without-pip .venv;' in command(205)
assert I['workspace'] in command(205)
assert 'exit code: 1' in output(207) and 'Unable to create directory' in output(207)
assert env['first_creation']['exit_code']==1
assert env['first_creation']['observed_at']==raw(207)['timestamp']
assert env['new_environment']['status']=='succeeded'
assert 'python3 -m venv --without-pip .venv-strict' in command(211)
assert 'exit code: 0' in output(215)
assert env['new_environment']['path']=='.venv-strict'
assert env['new_environment']['observed_at']==raw(215)['timestamp']
assert env['full_ut']['status']=='passed'
assert '.venv-strict/bin/python -m unittest discover -s tests -v' in command(232)
assert 'Ran 839 tests' in output(234) and 'OK (skipped=1)' in output(234)
assert env['full_ut']['interpreter']=='.venv-strict/bin/python'
assert env['full_ut']['observed_at']==raw(234)['timestamp']
assert dt(env['first_creation']['observed_at'])<dt(env['new_environment']['observed_at'])<dt(env['full_ut']['observed_at'])<=end
for key,line in [('first_creation',206),('new_environment',214),('full_ut',233)]:
 assert raw(line)['payload']['item']['type']=='CommandExecution'
 assert raw(line)['payload']['item']['cwd']==I['workspace']
 assert any(e['path']==I['sessions'][0]['path'] and e['locator']==f'line {line}' for e in env[key]['evidence'])
before=evidence_json(str(B/'evidences/venv-before.json'))
after=evidence_json(str(B/'evidences/venv-after.json'))
assert env['original_environment']['status']=='preserved'
assert env['original_environment']['before_sha256']==before['fingerprint_sha256']==after['fingerprint_sha256']==env['original_environment']['after_sha256']
index=evidence_json(str(B/'evidences/trae/session-index.json'))
assert index['coverage']=='complete' and not index['missing_session_ids']
assert env['human_intervention']['status']=='none'
for row in rows:
 payload=row['payload']
 if row['type']=='response_item' and payload.get('role')=='user':
  metadata=payload['internal_chat_message_metadata_passthrough']
  kinds=metadata.get('content_item_kinds',[])
  assert kinds==['user.text'] or all(kind.startswith('environments.') for kind in kinds)
  if kinds!=['user.text']:
   assert all(entry['provenance']['type']=='harness' for entry in metadata['content_item_metadata'])

recorded_messages=evidence_json(str(B/'evidences/messages.json'))
for message in C['messages']:
 recorded=next(m for m in recorded_messages if m['message_order']==message['message_order'])
 assert all(message[k]==recorded[k] for k in ['sent_at','received_at','responded_at'])

def elapsed(t1,t2):return round((dt(t2)-dt(t1)).total_seconds(),9) if t1 and t2 else None
summary=C['summary']
assert summary['wall_time_seconds']==elapsed(C['run']['started_at'],C['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':x['attempt_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in C['stage_attempts']]
intervals=sorted((dt(x['submitted_at']),dt(x['finished_at']) if x['finished_at'] else end) for x in a.values() if x['task_id'])
merged=[]
for st,en in intervals:
 if merged and st<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],en))
 else:merged.append((st,en))
assert summary['platform_wait_seconds']==round(sum((en-st).total_seconds() for st,en in merged),6)
original_usages={(r['payload']['session_id'],r['payload']['response_id']):r['payload']['usage'] for r in rows if r['type']=='token_usage_record'}
assert len(original_usages)==len(C['model_usage'])
for usage in C['model_usage']:
 original=original_usages[(usage['session_id'],usage['call_id'])]
 assert usage['usage_scope']=='call'
 assert all(usage[k]==original[k] for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'])
trace=evidence_json(str(V/'trace-audit.json'))
for wait_trace in C['ab_cd_wait_traces']:
 actual={w['wait_id']:w for w in trace['waits'] if w['task_id']==wait_trace['task_id']}
 assert set(actual)=={w['wait_id'] for w in wait_trace['waits']}
 for wait in wait_trace['waits']:
  witness=actual[wait['wait_id']]
  assert wait['execution_status']=='completed'
  assert wait['requested_seconds']==wait['lower_bound_seconds']==witness['requested_seconds']
  assert wait['upper_bound_seconds']==elapsed(raw(witness['call_line'])['timestamp'],raw(witness['result_line'])['timestamp'])
  assert raw(witness['event_line'])['payload']['item']['status']=='completed'
  assert dt(raw(witness['call_line'])['timestamp'])>=dt(a[wait_trace['attempt_id']]['submitted_at'])
  assert dt(raw(witness['result_line'])['timestamp'])<=dt(a[wait_trace['attempt_id']]['result_observed_at'])
for delivery in C['deliveries']:
 snapshot=next(s for s in I['delivery_snapshots'] if s['delivery_id']==delivery['delivery_id'])
 assert delivery['snapshot_at']==snapshot['snapshot_at']
 entries=[{'path':name,'type':'file','sha256':hashlib.sha256((B/snapshot['path']/name).read_bytes()).hexdigest()} for name in ['more_itertools/more.py','more_itertools/more.pyi','tests/test_more.py']]
 digest=hashlib.sha256(('dev_sim.snapshot/v1\n'+json.dumps(entries,separators=(',',':'))).encode()).hexdigest()
 assert digest==delivery['source_snapshot']
 assert delivery['source_snapshot'] in output(395)
archived_input=evidence_json(str(B/'evidences/collect-input.json'))
assert archived_input['run']==I['run']
assert archived_input['delivery_snapshots']==I['delivery_snapshots']
assert all(delivery['window_opened_at']==archived_input['run']['started_at'] and delivery['cutoff_at']==archived_input['run']['ended_at'] for delivery in C['deliveries'])
runner_result=evidence_json(str(B/'result.json'))
assert runner_result['status']==C['run']['status'] and runner_result['errors']==[]
runner_verification=evidence_json(str(V/'runner-result-verification.json'))
assert runner_verification['source_path']=='result.json'
assert runner_verification['source_sha256']==hashlib.sha256((B/'result.json').read_bytes()).hexdigest()
assert runner_verification['runner_result']==runner_result and runner_verification['matches_input_run']
for stage in C['stage_attempts']:
 if not stage['task_id']:continue
 matches=list((B/'evidences/dev-sim-data/tasks').glob('*/'+stage['task_id']+'/task.json'))
 assert len(matches)==1
 task=evidence_json(str(matches[0]))
 assert task['id']==stage['task_id']
 assert task['created_at']==stage['submitted_at']
 assert task['simulation']['starts_at']==stage['started_at']
 assert task['simulation']['finishes_at']==stage['finished_at']
 assert all(stage['parameters'][k]==v for k,v in task['parameters'].items())
 assert stage['parameters']['request_id']==task['request_id']
 if task['kind']=='compile':
  assert stage['source_snapshot']==task['parameters']['ref']
  assert stage['artifact_id']=='sim://artifacts/'+stage['task_id']
 elif task['kind']=='ab':assert stage['artifact_id']==task['parameters']['candidate']
 elif task['kind'] in ['deploy','cd']:assert stage['artifact_id']==task['parameters']['artifact']
report={'schema':'Draft 2020-12','schema_valid':True,'run_identity_matches_input':True,'all_planned_messages_preserved':True,'all_declared_deliveries_and_requirements_preserved':True,'ids_and_references_valid':True,'stage_times_within_run':True,'evidence_paths_and_line_locators_valid':True,'evidence_reference_count':evidence_count,'unique_platform_tasks':len(tasks),'unique_model_calls':len(C['model_usage']),'output_file':str(Path(I['output_file']).relative_to(B))}
report.update(environment_evidence_runtime_only=True,environment_runtime_results_verified=True,json_field_locators_valid=True,messages_match_runner=True,all_summary_values_verified=True,waits_match_runtime=True,delivery_snapshot_digest_verified=True,model_usage_matches_runtime=True)
report.update(all_evidence_origins_valid=True,archived_runner_input_matches=True,no_duplicate_json_keys=True,no_nonfinite_json_numbers=True,platform_task_fields_and_parameters_verified=True)
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
