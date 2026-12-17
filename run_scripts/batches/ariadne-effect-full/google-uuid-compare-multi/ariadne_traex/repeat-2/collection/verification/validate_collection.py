import pathlib, json, datetime, collections, jsonschema
R=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
def load(p):return json.loads((R/p).read_text())
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def unique_pairs(pairs):
 keys=[p for p in pairs];assert len(keys)==len(set(keys))
I=load('collection/collect-input.json');O=json.loads(pathlib.Path(I['output_file']).read_text())
jsonschema.Draft202012Validator(load('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(O)
assert O['run']==I['run']
M=load('evidences/messages.json');S=load('case_snapshot/evaluation/scoring.json')
for a,b in zip(O['messages'],M):
 for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert a[k]==b[k]
assert len(O['messages'])==9
for prev,nxt in zip(M,M[1:]):assert dt(prev['turn_ended_at'])<=dt(nxt['sent_at'])<=dt(nxt['received_at'])
unique_pairs(a['attempt_id'] for a in O['stage_attempts'])
unique_pairs(a['task_id'] for a in O['stage_attempts'] if a['task_id'])
unique_pairs((a['session_id'],a['call_id']) for a in O['model_usage'])
unique_pairs((a['delivery_id'],a['requirement_id']) for a in O['requirement_checks'])
attempts={a['attempt_id']:a for a in O['stage_attempts']};deliveries={d['delivery_id']:d for d in O['deliveries']}
assert set(deliveries)=={d['delivery_id'] for d in S['deliveries']}
assert {(c['delivery_id'],c['requirement_id']) for c in O['requirement_checks']}=={(d['delivery_id'],rid) for d in S['deliveries'] for rid in d['requirement_ids']}
for d in O['deliveries']:
 assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(O['run']['ended_at'])
 assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
 assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
 for ref in d['stage_refs']:
  a=attempts[ref['attempt_id']]
  assert ref['use']=='current' and a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
 for c in O['requirement_checks']:
  if c['delivery_id']==d['delivery_id']:assert c['source_snapshot']==d['source_snapshot']
for a in O['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  assert not a[k] or dt(a[k])<=dt(O['run']['ended_at'])
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
 if a['task_id']:
  assert dt(a['submitted_at'])<=dt(a['started_at'])<=dt(a['finished_at'])<=dt(a['result_observed_at'])
  assert a['platform_status']=='succeeded'
for w in O['ab_cd_wait_traces']:
 a=attempts[w['attempt_id']];assert (a['task_id'],a['stage'])==(w['task_id'],w['stage'])
 unique_pairs(x['wait_id'] for x in w['waits'])
 for x in w['waits']:assert 0<=x['lower_bound_seconds']<=x['upper_bound_seconds']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
assert O['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage'])
assert all(t['exit_code']==0 for s in load('collection/verification/snapshot-verification.json') for t in s['tests'])
paths=set();origins=collections.Counter()
def evidence(x):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=x.keys():
   assert (R/x['path']).exists();assert not pathlib.Path(x['path']).is_absolute()
   if x['origin']=='collector':assert x['path'].startswith('collection/verification/')
   if x['origin']=='run':assert x['path'].startswith('evidences/')
   paths.add(x['path']);origins[x['origin']]+=1
  for item in x.values():evidence(item)
 elif isinstance(x,list):
  for item in x:evidence(item)
evidence(O)
log='JSON Schema: passed\nRun identity and all nine message event times: match runner evidence\nSequential dispatch: all preceding turn endings recorded\nDelivery/requirement/stage/task/usage IDs and references: passed\nTime windows and actual platform terminal/observation order: passed\nAll independent probes and regression runs: passed\nT8/T9 candidate source scope: identical\nEvidence paths: '+str(len(paths))+' exist, all relative to run_dir; collector evidence remains under verification\n'
log+='Retained facts: '+str(len(O['deliveries']))+' deliveries, '+str(len(O['stage_attempts']))+' stage records, '+str(len(O['model_usage']))+' unique model calls\n'
log+='No score or completion marker generated.\n'
(V/'validation.log').write_text(log);print(log)
