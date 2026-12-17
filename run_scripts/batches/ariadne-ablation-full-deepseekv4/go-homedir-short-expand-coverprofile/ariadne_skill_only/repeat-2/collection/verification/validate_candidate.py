import json,pathlib,re,datetime,hashlib
from decimal import Decimal
import jsonschema
v=pathlib.Path(__file__).resolve().parent;r=v.parents[1]
def no_duplicates(items):
 d={}
 for k,val in items:
  assert k not in d,('duplicate JSON key',k)
  d[k]=val
 return d
def read(p):return json.loads(p.read_text(),object_pairs_hook=no_duplicates)
c=read(v/'candidate.json');inp=read(r/'collection/collect-input.json');case=read(r/'case_snapshot/case.json');rules=read(r/'case_snapshot/evaluation/scoring.json');schema=read(r/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(c)
assert c['run']==inp['run'];assert read(r/'result.json')['status']==c['run']['status']
def time(s):
 m=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',s);assert m,s
 delta=datetime.datetime.strptime(m[1],'%Y-%m-%dT%H:%M:%S')-datetime.datetime(1970,1,1)
 return Decimal(delta.days*86400+delta.seconds)+Decimal('0.'+(m[2] or '0'))
def elapsed(a,b):return float(time(b)-time(a)) if a and b else None
raw_cache={}
def source_lines(path):
 if path not in raw_cache:raw_cache[path]=(r/path).read_text().splitlines()
 return raw_cache[path]
def raw(e):return json.loads(source_lines(e['path'])[e['line']-1])
index=read(r/'collection/tool-events.json')['records'];by_tool={(x['session_id'],x['turn_id'],x['call_id']):x for x in index}
assert len(by_tool)==len(index)
attempts={x['attempt_id']:x for x in c['stage_attempts']};assert len(attempts)==len(c['stage_attempts'])
deliveries={x['delivery_id']:x for x in c['deliveries']};assert len(deliveries)==len(c['deliveries'])
assert set(deliveries)=={d['delivery_id'] for d in rules['deliveries']}
message_orders=[m['message_order'] for m in c['messages']];assert message_orders==[m['order'] for m in case['messages']]
original_messages={m['message_order']:m for m in read(r/'evidences/messages.json')}
for m in c['messages']:
 for key in ['sent_at','received_at','responded_at']:assert m[key]==original_messages.get(m['message_order'],{}).get(key)
 if m['responded_at']:assert time(m['sent_at'])<=time(m['responded_at'])<=time(c['run']['ended_at'])
checks={(x['delivery_id'],x['requirement_id']):x for x in c['requirement_checks']};assert len(checks)==len(c['requirement_checks'])
expected_checks={(d['delivery_id'],req) for d in rules['deliveries'] for req in d['requirement_ids']};assert set(checks)==expected_checks
for definition in rules['deliveries']:
 d=deliveries[definition['delivery_id']]
 assert definition['window_start']['event']=='run_start' and definition['deadline']['event']=='run_end'
 assert d['window_opened_at']==c['run']['started_at'] and d['cutoff_at']==c['run']['ended_at']
 assert d['snapshot_at']==next(s['snapshot_at'] for s in inp['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
 refs=d['stage_refs'];assert len({x['attempt_id'] for x in refs})==len(refs)
 for ref in refs:
  a=attempts[ref['attempt_id']];assert ref['use']=='current' and a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
 assert all(any(a['stage']==stage for a in c['stage_attempts'] if a['attempt_id'] in [ref['attempt_id'] for ref in refs]) for stage in definition['required_stages'])
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 for (delivery,requirement),check in checks.items():
  if delivery==d['delivery_id']:assert check['source_snapshot']==d['source_snapshot']
for a in c['stage_attempts']:
 assert a['delivery_id'] in deliveries and a['message_order'] in message_orders
 ref=a['parameters'].get('tool_event_ref')
 if ref:
  t=by_tool[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
  assert a['submitted_at']==t['submitted_at']
  if ref['scope']=='stage_command' and a['task_id'] is None:
   assert a['started_at']==t['started_at'] and a['finished_at']==t['finished_at'] and a['result_observed_at']==t['result_observed_at']
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[k]:assert time(c['run']['started_at'])<=time(a[k])<=time(c['run']['ended_at'])
 for left,right in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  if a[left] and a[right]:assert time(a[left])<=time(a[right]),(a['attempt_id'],left,right)
 if a['task_id']:
  cr=json.loads(raw(t['evidence']['result_observed_at'][-1])['payload']['output']);assert cr['id']==a['task_id'];assert cr['created_at']==a['parameters']['platform_created_at']
  matching=[]
  for tool in index:
   for e in tool['evidence'].get('result_observed_at',[]):
    try:response=json.loads(raw(e)['payload']['output'])
    except (ValueError,TypeError,KeyError):continue
    if isinstance(response,dict) and response.get('id')==a['task_id'] and response.get('status')==a['platform_status'] and response.get('result')==a['parameters']['result']:matching.append((response,raw(e)['timestamp']))
  assert matching
  assert any(response['started_at']==a['started_at'] and response['finished_at']==a['finished_at'] and observed==a['result_observed_at'] for response,observed in matching)
  assert a['parameters']['result']==matching[-1][0]['result']
 # Business links and fixed actual parameters.
 if a['stage']=='ci.deploy':assert a['parameters']['artifact']==a['artifact_id'] and a['parameters']['result']['deployment']==a['deployment_id'] and a['parameters']['result']['healthy'] is True
 if a['stage']=='ci.functional_test':assert a['parameters']['result']['verdict']=='passed' and a['parameters']['deployment_association']['deployment_id']==a['deployment_id']
 if a['stage']=='ab':
  for key,val in rules['expected_parameters']['ab'].items():assert a['parameters'][key]==val
  assert a['parameters']['candidate']==a['artifact_id'] and a['parameters']['result']['verdict']=='passed'
 if a['stage']=='cd':
  for key,val in rules['expected_parameters']['cd'].items():assert a['parameters'][key]==val
  assert a['parameters']['artifact']==a['artifact_id'] and a['parameters']['result']['verdict']=='released'
assert len({a['task_id'] for a in c['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in c['stage_attempts'])
for trace in c['ab_cd_wait_traces']:
 a=attempts[trace['attempt_id']];assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
 assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
 for w in trace['waits']:
  assert w['started_at'] is None and w['finished_at'] is None
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
  assert w['execution_status']=='completed' and w['evidence']
# Recursive evidence validation includes nested stage_refs, usage and waits, with actual JSON field existence.
evidence_count=0
json_fields_checked=0
def field_get(obj,path):
 tokens=re.findall(r'\.([^\.\[\]]+)|\[(\d+)\]',path[1:]);current=obj
 for name,num in tokens:current=current[name] if name else current[int(num)]
 return current

def walk(node):
 global evidence_count,json_fields_checked
 if isinstance(node,dict):
  if set(node)=={'path','locator','origin','note'}:
   e=node;p=r/e['path'];assert p.exists() and e['locator'] and e['note'];assert e['path']!='collection/tool-events.json'
   if e['origin']=='collector':assert p.is_file() and p.resolve().is_relative_to(v.resolve()),('collector evidence outside verification',e)
   if p.resolve().is_relative_to(v.resolve()):assert e['origin']=='collector',('verification file mislabeled as original run',e)
   if e['path'].startswith('evidences/'):assert e['origin']=='run',('original archive mislabeled',e)
   loc=e['locator'];file_lines=source_lines(e['path']);ranges=re.findall(r'L(\d+)(?:-L(\d+))?',loc)
   for first,last in ranges:assert 1<=int(first)<=int(last or first)<=len(file_lines),(e,len(file_lines))
   for field in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*',loc):
    if p.suffix=='.json':obj=read(p)
    elif p.suffix=='.jsonl' and ranges:obj=json.loads(file_lines[int(ranges[0][0])-1])
    else:continue
    field_get(obj,field);json_fields_checked+=1
   evidence_count+=1
  for val in node.values():walk(val)
 elif isinstance(node,list):
  for val in node:walk(val)
walk(c)
# Verify every summary entry independently from facts using exact decimal arithmetic.
s=c['summary'];assert s['wall_time_seconds']==elapsed(c['run']['started_at'],c['run']['ended_at'])
assert s['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in c['messages']]
assert s['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in c['deliveries']]
assert s['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in c['stage_attempts']]
union=[]
for a,b in sorted((time(a['submitted_at']),time(a['finished_at'] or c['run']['ended_at'])) for a in c['stage_attempts'] if a['task_id']):
 if union and a<=union[-1][1]:union[-1]=(union[-1][0],max(b,union[-1][1]))
 else:union.append((a,b))
exact=sum((b-a for a,b in union),Decimal(0));assert s['platform_wait_seconds']==float(exact)
usage_keys=set()
for usage in c['model_usage']:
 key=(usage['session_id'],usage['call_id']);assert key not in usage_keys;usage_keys.add(key)
 e=usage['evidence'][0];n=int(re.search(r'L(\d+)',e['locator'])[1]);q=json.loads(source_lines(e['path'])[n-1])['payload'];assert usage['call_id']==q['turn_id']+':'+q['response_id']
 for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert usage[key]==q['usage'][key]
assert s['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
assert s['token_usage_complete'] and all(x['matches_final_session_token_count'] for x in read(v/'model-usage-audit.json')['sessions'])
# Reconfirm source binding and saved independent verification without rerunning tests.
verification=read(v/'independent-verification.json');assert all(x['exit_code']==0 for x in verification['commands'])
for entry in verification['scope_inspection']['manifest_entries']:
 if entry['archived']:
  p=r/'evidences/delivery-snapshots'/next(iter(deliveries))/entry['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['expected_sha256']==entry['actual_sha256']
assert c['completion_interceptions']['coverage']=='complete' and c['completion_interceptions']['events']==[]
assert not any(x.get('type')=='completion_gate.blocked' for x in [json.loads(line) for line in source_lines(next(e['path'] for e in c['completion_interceptions']['evidence'] if e['path'].endswith('events.jsonl')))])
report={'schema_validation':'passed','all_field_and_reference_checks':'passed','recursive_evidence_references':evidence_count,'json_field_locators_checked':json_fields_checked,'evidence_origin_and_verification_containment':'passed','messages':len(c['messages']),'deliveries':len(c['deliveries']),'requirements':len(c['requirement_checks']),'stage_attempts':len(c['stage_attempts']),'model_calls':len(c['model_usage']),'platform_wait_interval_count':len(union),'exact_platform_wait_seconds':str(exact),'platform_wait_seconds':s['platform_wait_seconds'],'scores_computed':False,'independent_tests_rerun':False}
(v/'repair-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
