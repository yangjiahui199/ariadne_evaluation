import json,re,sys,datetime
from pathlib import Path
V=Path.cwd();R=V.parents[1];sys.path.insert(0,str(V/'validator-deps'));import jsonschema
I=json.load(open(V.parent/'collect-input.json'));C=json.load(open(I['output_file']));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(C):errors.append({'path':list(e.path),'error':e.message})
ids=[a['attempt_id'] for a in C['stage_attempts']];assert len(ids)==len(set(ids))
byid={a['attempt_id']:a for a in C['stage_attempts']};tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
assert [m['message_order'] for m in C['messages']]==list(range(1,10));assert [d['delivery_id'] for d in C['deliveries']]==[d['delivery_id'] for d in S['deliveries']]
expected={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']};actual={(r['delivery_id'],r['requirement_id']) for r in C['requirement_checks']};assert expected==actual and len(actual)==len(C['requirement_checks'])
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
for d in C['deliveries']:
 for ref in d['stage_refs']:
  assert ref['attempt_id'] in byid
  if ref['use']=='current':assert byid[ref['attempt_id']]['delivery_id']==d['delivery_id']
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in C['stage_attempts']:
 for field in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[field]:assert dt(a[field])<=dt(C['run']['ended_at']),(a['attempt_id'],field)
 for k,v in a['parameters'].items():
  if k.endswith('_attempt_ref'):assert v in byid,(k,v)
 if a['task_id']:assert a['platform_status']=='succeeded'
for w in C['ab_cd_wait_traces']:
 assert w['attempt_id'] in byid and byid[w['attempt_id']]['task_id']==w['task_id']
 for e in w['waits']:
  if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:assert e['lower_bound_seconds']<=e['upper_bound_seconds']
usage=[(u['session_id'],u['call_id']) for u in C['model_usage']];assert len(usage)==len(set(usage))
assert len(C['summary']['message_response_seconds'])==len(C['messages']) and len(C['summary']['delivery_elapsed_seconds'])==len(C['deliveries']) and len(C['summary']['stage_attempt_elapsed_seconds'])==len(C['stage_attempts'])
assert C['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in C['model_usage'])
# Check every evidence path and actual line bound, never using the tool index as runtime evidence.
linecache={};count=0
def visit(x):
 global count
 if isinstance(x,list):
  for y in x:visit(y)
 elif isinstance(x,dict):
  if {'path','locator','origin','note'}<=x.keys():
   count+=1;p=Path(x['path']);p=p if p.is_absolute() else R/p
   if not p.exists():errors.append({'evidence':x,'error':'missing evidence file'});return
   if not x['locator']:errors.append({'evidence':x,'error':'missing locator'})
   assert not(x['path']=='collection/tool-events.json' and x['origin']=='run')
   for first,last in re.findall(r'\bL(\d+)(?:-L?(\d+))?',x['locator'] or ''):
    key=str(p)
    if key not in linecache:linecache[key]=sum(1 for _ in open(p,errors='replace'))
    if int(last or first)>linecache[key]:errors.append({'evidence':x,'error':f'line out of bounds: {linecache[key]}'})
  for y in x.values():visit(y)
visit(C)
result={'schema_valid':not any('path' in e and 'error' in e for e in errors),'errors':errors,'evidence_references_checked':count,'attempt_count':len(ids),'unique_platform_tasks':len(tasks),'message_count':len(C['messages']),'delivery_count':len(C['deliveries']),'requirement_check_count':len(C['requirement_checks']),'usage_call_count':len(usage),'time_and_reference_checks':'passed' if not errors else 'failed','output_file':I['output_file']}
(V/'validation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False));raise SystemExit(1 if errors else 0)
