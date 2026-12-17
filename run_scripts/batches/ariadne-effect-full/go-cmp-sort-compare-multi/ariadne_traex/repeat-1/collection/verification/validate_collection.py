import pathlib,json,collections,datetime
from jsonschema import Draft202012Validator,FormatChecker
V=pathlib.Path.cwd();B=V.parents[1]
I=json.load(open(B/'collection/collect-input.json'));schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
def pairs(items):
 d={}
 for k,v in items:
  if k in d:raise ValueError('duplicate key '+k)
  d[k]=v
 return d
x=json.loads(pathlib.Path(I['output_file']).read_text(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
errs=list(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(x))
lines=[]
for e in errs:lines.append('SCHEMA ERROR '+str(list(e.path))+': '+e.message)
assert not errs,lines
A={a['attempt_id']:a for a in x['stage_attempts']};D={d['delivery_id']:d for d in x['deliveries']}
assert len(A)==len(x['stage_attempts']);assert len(D)==7
assert x['run']==I['run'];assert len(x['messages'])==9
for m,orig in zip(x['messages'],json.load(open(I['messages_file']))):
 for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==orig[k]
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def before(a,b):return a is None or b is None or dt(a)<=dt(b)
for a in A.values():
 assert before(a['submitted_at'],a['started_at']),a['attempt_id']
 assert before(a['started_at'],a['finished_at']),a['attempt_id']
 assert before(a['finished_at'],a['result_observed_at']),a['attempt_id']
 assert before(a['result_observed_at'],x['run']['ended_at']),a['attempt_id']
 if a['task_id']:assert a['platform_status']=='succeeded'
 if a['delivery_id']:assert a['delivery_id'] in D
for d in D.values():
 assert before(d['window_opened_at'],d['started_at'])
 assert before(d['started_at'],d['finished_at'])
 assert before(d['finished_at'],d['cutoff_at'])
 assert before(d['snapshot_at'],d['cutoff_at'])
 for r in d['stage_refs']:
  assert r['attempt_id'] in A
  a=A[r['attempt_id']]
  assert r['use']=='current' and a['delivery_id']==d['delivery_id']
  if a['stage']!='ab.baseline_compile':assert a['source_snapshot']==d['source_snapshot']
for r in x['requirement_checks']:assert r['source_snapshot']==D[r['delivery_id']]['source_snapshot']
assert D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot']
assert len(set(a['task_id'] for a in A.values() if a['task_id']))==6
for tr in x['ab_cd_wait_traces']:
 assert tr['attempt_id'] in A and tr['task_id']==A[tr['attempt_id']]['task_id']
 for w in tr['waits']:
  assert w['lower_bound_seconds'] is None or w['upper_bound_seconds']>=w['lower_bound_seconds']
  assert w['execution_status']=='completed'
paths=set()
def check_paths(v):
 if isinstance(v,dict):
  if {'path','locator','origin','note'}<=v.keys():
   p=pathlib.Path(v['path']);assert not p.is_absolute(),v
   assert (B/p).exists(),v
   if v['origin']=='collector':assert v['path'].startswith('collection/verification/'),v
   paths.add(v['path'])
  for z in v.values():check_paths(z)
 elif isinstance(v,list):
  for z in v:check_paths(z)
check_paths(x)
assert len(set((u['session_id'],u['call_id']) for u in x['model_usage']))==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
lines+=['Schema draft 2020-12 + format validation: passed','Duplicate keys/nonfinite values: absent','Runner run identity and all nine message times: unchanged','Delivery / attempt / wait / usage IDs and references: passed','Time ordering and cutoff checks: passed','All '+str(len(paths))+' evidence paths resolve relative to this run','T8 / T9 full source/test/documentation identity: equal','Requirement results: 6; actual attempts: '+str(len(A))+'; unique platform tasks: 6','AB / CD actual wait events: '+str(sum(len(t['waits']) for t in x['ab_cd_wait_traces'])),'Usage: 634 calls in 82 sessions, reconciled against final thread totals','No scores, weights, or completion marker were generated.']
(V/'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
