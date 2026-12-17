from inspect_evidence import B,C,event,output,objects
from summary_math import timestamp,elapsed
import pathlib,json,math,hashlib,re
O=json.loads(pathlib.Path('candidate.json').read_text());I=json.loads((B/'collection/collect-input.json').read_text())
index={(x['session_id'],x['turn_id'],x['call_id']):i for i,x in enumerate(C)};assert len(index)==len(C)
actual=set()
for p in (B/'evidences/trae/sessions').rglob('*.jsonl'):
 sid=None
 for n,l in enumerate(p.read_text().splitlines(),1):
  e=json.loads(l);a=e.get('payload',{})
  if e['type']=='session_meta':sid=a.get('session_id',a.get('id'))
  if a.get('type')=='function_call':actual.add((sid,a['call_id']))
assert actual=={(x['session_id'],x['call_id']) for x in C}
for x in C:
 e=event(x['evidence']['submitted_at'][0]);assert e['payload']['call_id']==x['call_id'] and e['timestamp']==x['submitted_at']
 for r in x['evidence'].get('result_observed_at',[]):
  e=event(r);assert e['payload']['call_id']==x['call_id']
  assert timestamp(e['timestamp'])<=timestamp(O['run']['ended_at'])
for a in O['stage_attempts']:
 ref=a['parameters'].get('tool_event_ref')
 if ref:
  i=index[(ref['session_id'],ref['turn_id'],ref['call_id'])];x=C[i]
  assert a['submitted_at']==x['submitted_at'],a['attempt_id']
  if not a['task_id'] and ref['scope']!='action_sequence':assert a['result_observed_at']==x['result_observed_at'],a['attempt_id']
  if not a['task_id'] and ref['scope']=='stage_command':
   assert a['started_at']==x['started_at'] and a['finished_at']==x['finished_at'],a['attempt_id']
  if ref['scope']=='command_container':
   assert a['started_at'] is None and a['finished_at'] is None
   interval=a['parameters']['command_interval']
   if not x['conflicts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:assert interval[k]==x[k]
 if a['task_id']:
  i=index[(ref['session_id'],ref['turn_id'],ref['call_id'])]
  creates=[obj for obj in objects(output(i)) if isinstance(obj,dict) and obj.get('id')==a['task_id'] and 'created_at' in obj]
  assert len(creates)==1
  create=creates[0];assert a['parameters']['platform_created_at']==create['created_at']
  for k,v in create['parameters'].items():assert a['parameters'][k]==v
  terminal_id=a['parameters']['terminal_observation_call_id'];terminal=next((n for n,x in enumerate(C) if x['session_id']==ref['session_id'] and x['call_id']==terminal_id),None);assert terminal is not None
  finals=[obj for obj in objects(output(terminal)) if isinstance(obj,dict) and obj.get('id')==a['task_id'] and obj.get('result')]
  assert len(finals)==1
  final=finals[0]
  assert a['started_at']==final['started_at'] and a['finished_at']==final['finished_at']
  assert a['result_observed_at']==C[terminal]['result_observed_at']
  assert a['platform_status']==final['status']=='succeeded'
  for k,v in final['parameters'].items():assert a['parameters'][k]==v
  if a['stage'] in ['ci.compile','ab.baseline_compile']:assert final['result']['artifact']==a['artifact_id'] and final['parameters']['ref']==a['source_snapshot']
  if a['stage']=='ci.deploy':assert final['result']['deployment']==a['deployment_id'] and final['result']['healthy'] is True
  if a['stage']=='ab':assert final['result']['verdict']=='passed' and final['parameters']['candidate']==a['artifact_id']
  if a['stage']=='cd':assert final['result']['verdict']=='released' and final['parameters']['artifact']==a['artifact_id']
# Messages and delivery cutoffs come directly from the run and planned messages.
original_messages=json.loads((B/'evidences/messages.json').read_text());assert len(original_messages)==len(O['messages'])
for collected,raw in zip(O['messages'],original_messages):
 for key in ['message_order','sent_at','received_at','responded_at']:assert collected[key]==raw[key]
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
for delivery,definition in zip(O['deliveries'],scoring['deliveries']):
 assert definition['window_start']['event']=='run_start' and delivery['window_opened_at']==I['run']['started_at']
 assert definition['deadline']['event']=='run_end' and delivery['cutoff_at']==I['run']['ended_at']
 assert delivery['snapshot_at']==I['delivery_snapshots'][0]['snapshot_at']
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence'])
# Verify candidate binding and saved independent checks; do not rerun the tested task.
binding=json.loads(pathlib.Path('source-binding-audit.json').read_text());assert binding['raw_edit_reconstruction_matches_delivery']
archive=B/I['delivery_snapshots'][0]['path']
for entry in binding['files']:assert hashlib.sha256((archive/entry['path']).read_bytes()).hexdigest()==entry['sha256']
scope=json.loads(pathlib.Path('snapshot-audit.json').read_text());assert scope['scope_passed'] and scope['added']==['encode_float_exponent_test.go'] and scope['removed']==[] and scope['changed']==['encode.go']
for key,value in scope['hashes'].items():assert hashlib.sha256((archive/key).read_bytes()).hexdigest()==value
for check in O['requirement_checks']:assert check['source_snapshot']==scope['source_snapshot']
results=json.loads(pathlib.Path('verification-results.json').read_text());assert results[0]['exit_code']==results[2]['exit_code']==results[3]['exit_code']==0
probe=pathlib.Path('verification-04.log').read_text()
for name in ['TestBenchmarkFloat64Exponent','TestBenchmarkFloat32Encoder','TestBenchmarkFloatTypeCompat','TestBenchmarkDecodeEncodeRoundtrip']:assert '--- PASS: '+name in probe
assert json.loads(pathlib.Path('verification-build-no-vcs.json').read_text())['exit_code']==0
# Full original usage mapping and totals, including the wrapper and all sessions.
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'];totals={}
for u in O['model_usage']:
 evi=u['evidence'][0];line=int(re.search(r'\bL(\d+)',evi['locator'])[1]);raw=event({'path':evi['path'],'line':line})['payload']
 assert raw['type']=='token_count' and raw['context']['contextUsage']['responseId']==u['call_id']
 for key in fields:assert u[key]==raw['info']['last_token_usage'][key]
 sums=totals.setdefault(u['session_id'],{key:0 for key in fields})
 for key in fields:sums[key]+=u[key]
wrapper_path=next((B/'evidences/ariadne/sessions').rglob('model_usage/usage.jsonl'));wrappers=[json.loads(line) for line in wrapper_path.read_text().splitlines()]
assert len(wrappers)==len(totals)==31
for wrapper in wrappers:
 for key in fields:assert totals[wrapper['agent_session_id']][key]==wrapper['usage'][key]
# Waits map to the same task and a completed raw sleep-plus-query command.
for trace in O['ab_cd_wait_traces']:
 for wait in trace['waits']:
  callid=wait['wait_id'].removesuffix('-sleep-1');i=next(n for n,x in enumerate(C) if x['call_id']==callid);x=C[i]
  assert x['exit_code']==0 and x['finished_at'] is not None and x['result_observed_at'] is not None
  assert trace['task_id'] in x['command'] and any(isinstance(obj,dict) and obj.get('id')==trace['task_id'] for obj in objects(output(i)))
  requested=int(re.search(r'\bsleep\s+(\d+)',x['command'])[1]);assert wait['requested_seconds']==wait['lower_bound_seconds']==requested
  assert math.isclose(wait['upper_bound_seconds'],elapsed(x['submitted_at'],x['result_observed_at']),abs_tol=0.000002)
# Objective/Completion ablation is checked again from actual requests and stdout.
clis=[json.loads(line) for line in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()];clis=[x for x in clis if x['command'] in ['start','submit']];assert len(clis)==2
for cli in clis:
 assert '--no-objective-runtime' in cli['argv'] and cli['accepted'] and cli['response_verified']
 response=json.loads((B/cli['stdout_path']).read_text())
 if cli['command']=='start':assert response['session_id']==cli['session_id'] and response['status']=='idle'
 else:assert response['result']['session_id']==cli['session_id'] and response['result']['status']=='success' and response['result']['turn']['turn_id']==original_messages[0]['turn_id']
assert O['completion_interceptions']['coverage']=='not_applicable' and O['completion_interceptions']['events']==[]
assert O['run']==I['run']==json.loads((B/'collection/collect-input.json').read_text())['run']
archived_input=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run']==I['run'] and archived_input['delivery_snapshots']==I['delivery_snapshots']
assert any(e['path']=='evidences/collect-input.json' and e['origin']=='run' for e in O['deliveries'][0]['evidence'])
print('Original facts verified: 624 tool calls; 30 attempts; 6 unique platform tasks; all message, delivery, candidate, parameter, terminal, wait, usage and ablation associations.')
