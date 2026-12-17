"""Validate collected facts against this run's archived evidence without executing tasks."""
import json,re,hashlib
from datetime import datetime
from pathlib import Path
from collections import defaultdict
import jsonschema
from inspect_evidence import ROOT,records,raw,output

def unique_pairs(pairs):
 result={}
 for k,v in pairs:
  assert k not in result,('duplicate JSON key',k)
  result[k]=v
 return result

def parse(text):
 return json.loads(text,object_pairs_hook=unique_pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def stamp(v):return datetime.fromisoformat(v.replace('Z','+00:00')) if v else None

def seconds(a,b):
 if a is None or b is None:return None
 n=(stamp(b)-stamp(a)).total_seconds();assert n>=0,(a,b)
 return n

entry=parse(Path('../collect-input.json').read_text());p=parse(Path(entry['output_file']).read_text());schema=parse((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text());scoring=parse((ROOT/'case_snapshot/evaluation/scoring.json').read_text());messages=parse((ROOT/'evidences/messages.json').read_text());ax=parse(Path(entry['ariadne_execution_file']).read_text());sv=parse(Path('snapshot-verification.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(p)
assert p['run']==entry['run']
lines={};jsonfiles={};evidence_count=0

def file_lines(path):
 if path not in lines:lines[path]=path.read_text().splitlines()
 return lines[path]

def json_path(data,path):
 pattern=r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+|"(?:[^"\\]|\\.)*")\]'
 pos=1
 for m in re.finditer(pattern,path):
  assert m.start()==pos,(path,pos)
  key=m.group(1) if m.group(1) else parse(m.group(2))
  data=data[key];pos=m.end()
 assert pos==len(path),path
 return data

def validate_evidence(v):
 global evidence_count
 path=ROOT/v['path'];loc=v['locator'];assert path.exists() and path.is_file(),v
 assert loc and v['origin'] in ['run','collector']
 assert v['path']!='collection/tool-events.json',v
 evidence_count+=1
 if loc=='entire file':assert path.stat().st_size>0;return
 data=None
 line_match=re.match(r'^L(\d+)(?:-L?(\d+))?',loc)
 if line_match:
  ll=file_lines(path);first=int(line_match[1]);last=int(line_match[2] or first)
  assert 1<=first<=last<=len(ll),(v,len(ll))
  if '$' in loc:
   assert first==last
   data=parse(ll[first-1])
 else:
  assert loc.startswith('$'),v
  if path not in jsonfiles:jsonfiles[path]=parse(path.read_text())
  data=jsonfiles[path]
 if data is not None:
  paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:\d+|"(?:[^"\\]|\\.)*")\])*',loc)
  assert paths,v
  for key in paths:json_path(data,key)

def walk(v):
 if isinstance(v,dict):
  if set(['path','locator','origin','note'])<=v.keys():validate_evidence(v)
  else:
   for x in v.values():walk(x)
 elif isinstance(v,list):
  for x in v:walk(x)
walk(p)

assert len(p['messages'])==len(messages)==9
for candidate,original in zip(p['messages'],messages):
 for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert candidate[k]==original[k]
 for k in ['received_at','responded_at','turn_ended_at']:
  assert candidate[k] is None or stamp(entry['run']['started_at'])<=stamp(candidate[k])<=stamp(entry['run']['ended_at'])
 raw_response=parse((ROOT/f'evidences/commands/turn-{original["message_order"]:02d}.stdout').read_text())['result']
 assert raw_response['session_id']==original['session_id'] and raw_response['turn']['turn_id']==original['turn_id']
 assert raw_response['status']==original['status'] or (raw_response['status']=='success' and original['status']=='success')

attempts={a['attempt_id']:a for a in p['stage_attempts']};assert len(attempts)==len(p['stage_attempts'])
deliveries={d['delivery_id']:d for d in p['deliveries']};assert len(deliveries)==len(scoring['deliveries'])==7
snapshots={s['delivery_id']:s for s in entry['delivery_snapshots']}
for spec in scoring['deliveries']:
 d=deliveries[spec['delivery_id']];m=p['messages'][spec['message_orders'][0]-1];snap=snapshots[d['delivery_id']]
 assert d['window_opened_at']==m['received_at'] and d['snapshot_at']==snap['snapshot_at']
 assert d['cutoff_at']==(entry['run']['ended_at'] if spec['deadline']['event']=='run_end' else m['turn_ended_at'])
 assert d['source_snapshot']==sv[d['delivery_id']]['source_snapshot_output']['snapshot_id']
 assert any(x['origin']=='collector' and x['path']=='collection/verification/ariadne-execution.json' for x in d['evidence'])
 for k in ['started_at','finished_at']:
  assert d[k] is None or stamp(d['window_opened_at'])<=stamp(d[k])<=stamp(d['cutoff_at'])
 linked=set()
 for r in d['stage_refs']:
  a=attempts[r['attempt_id']];assert r['attempt_id'] not in linked;linked.add(r['attempt_id'])
  if r['use']=='current':assert r['reused_at'] is None and a['delivery_id']==d['delivery_id']
  else:assert r['evidence']
 assert linked=={a['attempt_id'] for a in attempts.values() if a['delivery_id']==d['delivery_id']}

lookup={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}

def validate_tool_reference(r):
 assert r['scope'] in ['stage_command','command_container','action_sequence'],r
 rec=lookup[(r['session_id'],r['turn_id'],r['call_id'])]
 for ref in rec['evidence'].get('submitted_at',[]):
  x=raw(ref);assert x['payload']['type']=='function_call' and x['payload']['call_id']==r['call_id']
  assert stamp(x['timestamp'])==stamp(rec['submitted_at'])
 for ref in rec['evidence'].get('result_observed_at',[]):
  x=raw(ref);assert x['payload']['type']=='function_call_output' and x['payload']['call_id']==r['call_id']
 for timekey,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
  for ref in rec['evidence'].get(timekey,[]):
   event=raw(ref);payload=event['payload']
   if field in payload:
    assert payload['item']['id']==r['call_id'] and payload['turn_id']==r['turn_id'] and payload['thread_id']==r['session_id']
    assert abs(stamp(rec[timekey]).timestamp()-payload[field]/1000)<0.000001
 return rec

for a in attempts.values():
 assert a['message_order'] is None or a['delivery_id'] in deliveries
 if a['delivery_id']:
  d=deliveries[a['delivery_id']]
  for k in ['submitted_at','started_at','finished_at','result_observed_at']:
   assert a[k] is None or stamp(d['window_opened_at'])<=stamp(a[k])<=stamp(d['cutoff_at']),(a['attempt_id'],k)
 for k in ['started_at','finished_at','result_observed_at']:
  assert a[k] is None or a['submitted_at'] is None or stamp(a[k])>=stamp(a['submitted_at']),(a['attempt_id'],k)
 if a['finished_at'] and a['result_observed_at']:assert stamp(a['finished_at'])<=stamp(a['result_observed_at'])
 param=a['parameters'];r=param.get('tool_event_ref')
 if not r:continue
 rec=validate_tool_reference(r)
 if r['scope']=='action_sequence':
  assert a['stage'] in ['requirement_analysis','implementation','ci.rule_check']
  rr=[validate_tool_reference(x) for x in param['action_refs']]
  assert len(rr)==len({(x['session_id'],x['turn_id'],x['call_id']) for x in param['action_refs']})
  for actual,record in zip(param['action_times'],rr):
   for k in ['submitted_at','started_at','finished_at','result_observed_at']:assert actual[k]==record[k]
  assert a['submitted_at']==min(x['submitted_at'] for x in rr)
  last=max(rr,key=lambda x:x['result_observed_at'] or '')
  assert a['finished_at']==last['finished_at'] and a['result_observed_at']==last['result_observed_at']
  assert a['started_at']==min(x['started_at'] for x in rr if x['started_at'])
 else:
  for k in ['submitted_at','started_at','finished_at','result_observed_at']:assert a[k]==rec[k],(a['attempt_id'],k)
  assert param['command']==rec['command']
  # Direct single build action with logging is not a mixed business container.
  if a['stage']=='ci.local_build':
   assert r['scope']=='stage_command'
   assert rec['command'].count('&& go build ./...')==1 and not re.search(r'&& (?:env .* )?go test',rec['command'])
   assert re.search(r'go build exit code ===\n0\n',output(rec))

# Platform facts must occur in actual returned task JSON, not future estimates.
decoder=json.JSONDecoder()
def objects(s):
 at=0
 while True:
  at=s.find('{',at)
  if at<0:return
  try:v,n=decoder.raw_decode(s[at:]);at+=n;yield v
  except json.JSONDecodeError:at+=1
platform=[a for a in attempts.values() if a['task_id']]
assert len(platform)==len({a['task_id'] for a in platform})==6
for a in platform:
 param=a['parameters'];cr=validate_tool_reference(param['submit_tool_event_ref']);tr=validate_tool_reference(param['terminal_tool_event_ref'])
 cv=next(v for v in objects(output(cr)) if isinstance(v,dict) and v.get('id')==a['task_id'] and 'created_at' in v)
 tv=next(v for v in objects(output(tr)) if isinstance(v,dict) and v.get('id')==a['task_id'] and v.get('status')==a['platform_status'] and 'parameters' in v)
 assert a['submitted_at']==cv['created_at']
 for k in ['started_at','finished_at']:assert a[k]==tv[k]
 assert a['result_observed_at']==tr['result_observed_at']
 assert all(param[k]==v for k,v in tv['parameters'].items())
 assert a['finished_at'] and stamp(a['finished_at'])<=stamp(entry['run']['ended_at'])
 if a['status']=='passed':assert tv['status']=='succeeded' and tv['result']
 if a['stage'] in ['ci.compile','ab.baseline_compile']:assert tv['result']['artifact']==a['artifact_id'] and a['source_snapshot']==tv['parameters']['ref']
 if a['stage']=='ci.deploy':assert tv['result']['healthy'] is True and tv['result']['deployment']==a['deployment_id'] and param['env']=='fatih-color-writer-count-multi-test'
 if a['stage']=='ci.functional_test':assert tv['result']['verdict']=='passed' and param['suite']=='fatih-color-writer-count-multi-regression' and param['service']=='fatih-color-writer-count-multi'
 if a['stage']=='ab':assert tv['result']['verdict']=='passed' and all(param[k]==v for k,v in scoring['expected_parameters']['ab'].items())
 if a['stage']=='cd':assert tv['result']['verdict']=='released' and all(param[k]==v for k,v in scoring['expected_parameters']['cd'].items())

candidate=next(a for a in platform if a['stage']=='ci.compile');dep=next(a for a in platform if a['stage']=='ci.deploy');ft=next(a for a in platform if a['stage']=='ci.functional_test');ab=next(a for a in platform if a['stage']=='ab');cd=next(a for a in platform if a['stage']=='cd')
assert all(a['artifact_id']==candidate['artifact_id'] for a in [dep,ft,ab,cd])
assert ft['deployment_id']==dep['deployment_id']
assert all(stamp(before['result_observed_at'])<stamp(after['submitted_at']) for before,after in [(candidate,dep),(dep,ft),(ft,ab),(ab,cd)])
assert ab['parameters']['baseline']==next(a for a in platform if a['stage']=='ab.baseline_compile')['artifact_id']

# Original snapshots remain unchanged; probes and hashes bind exact deliveries.
for name,row in sv.items():
 for item in row['manifest']:assert hashlib.sha256((ROOT/row['archive_path']/item['path']).read_bytes()).hexdigest()==item['sha256']
assert sv['candidate-audit']['manifest']==sv['final-release']['manifest']
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in p['requirement_checks']}==expected and len(p['requirement_checks'])==len(expected)
for r in p['requirement_checks']:
 assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
 if r['method']=='test' and r['status']=='passed':assert sv[r['delivery_id']]['probe_exit']==0 and 'exit_code: 0' in Path(sv[r['delivery_id']]['probe_log']).read_text()

# Wait bounds, completion coverage and all computed summaries.
audit=parse(Path('timing-audit.json').read_text());waitmap={w['wait_id']:w for w in audit['sleep_command_intervals']}
for trace in p['ab_cd_wait_traces']:
 a=attempts[trace['attempt_id']];assert a['stage']==trace['stage'] and a['task_id']==trace['task_id']
 assert trace['coverage'] in ['complete','partial','unknown']
 for w in trace['waits']:
  details=waitmap[w['wait_id']];rec=validate_tool_reference(details['tool_event_ref'])
  assert re.search(r'\bsleep\s+'+str(int(w['requested_seconds']))+r'\b',rec['command'])
  assert w['started_at'] is None and w['finished_at'] is None
  assert w['upper_bound_seconds']==seconds(rec['submitted_at'],rec['result_observed_at'])
  assert w['lower_bound_seconds']<=w['upper_bound_seconds']
  assert stamp(a['submitted_at'])<=stamp(rec['submitted_at'])<=stamp(a['result_observed_at'])
  if w['execution_status']=='completed':assert rec['status']=='completed' and rec['finished_at'] and w['lower_bound_seconds']==w['requested_seconds']

events=[parse(x) for x in (ROOT/f'evidences/ariadne/sessions/{ax["session_id"]}/events.jsonl').read_text().splitlines()]
assert [e['seq'] for e in events]==list(range(1,len(events)+1))
gates=[e for e in events if e['type']=='completion_gate.evaluated']
assert len(gates)==9 and all(e['status']=='complete' for e in gates)
assert p['completion_interceptions']['coverage']=='complete' and p['completion_interceptions']['events']==[]
assert any(x['path']=='evidences/cli-invocations.jsonl' for x in p['completion_interceptions']['evidence'])
assert len({(u['session_id'],u['call_id']) for u in p['model_usage']})==len(p['model_usage'])
assert p['summary']['wall_time_seconds']==seconds(p['run']['started_at'],p['run']['ended_at'])
assert p['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in p['messages']]
assert p['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in p['deliveries']]
assert p['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in p['stage_attempts']]
assert p['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in p['model_usage'])
intervals=sorted((stamp(a['submitted_at']),stamp(a['finished_at'] or p['run']['ended_at'])) for a in platform);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
 else:merged.append([start,end])
assert p['summary']['platform_wait_seconds']==sum((end-start).total_seconds() for start,end in merged)
ua=parse(Path('usage-audit.json').read_text());assert not ua['warnings'] and all(s['runner_latest_matches'] for s in ua['sessions']) and p['summary']['token_usage_complete']
forbidden={'score','score.json','completion_blocked_count'};assert not forbidden.intersection(p.keys())
with open('validation.log','a') as f:
 f.write('Repair validation: strict single JSON / all schema fields: PASS\nAll evidence files, line ranges and JSON field locators: PASS ('+str(evidence_count)+' references)\nAll local tool identities, raw execution times and action sequence boundaries: PASS\nlocal-build-1107 scope=stage_command / raw build exit=0: PASS\nAll delivery windows, snapshot hashes, requirements, task/attempt IDs and stage refs: PASS\nAll observed platform times, parameters, artifacts and deployment associations: PASS\nWait bounds, Completion coverage, usage deduplication and every summary entry: PASS\n')
print('PASS: complete candidate validation;',evidence_count,'evidence references;',len(attempts),'attempts;',len(p['model_usage']),'usage records')
