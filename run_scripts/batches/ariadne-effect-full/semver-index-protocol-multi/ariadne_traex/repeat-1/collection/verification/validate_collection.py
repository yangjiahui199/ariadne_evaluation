import json,pathlib,datetime,hashlib,sys
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
sys.path.insert(0,str(V/'schema-deps'))
import jsonschema
def unique(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('duplicate JSON key '+k)
  d[k]=v
 return d
c=json.loads((V/'candidate.json').read_text(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());errs=[]
schema_errs=list(jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).iter_errors(c))
for e in schema_errs:errs.append(str(list(e.absolute_path))+': '+e.message)
ids=[a['attempt_id'] for a in c['stage_attempts']];tasks=[a['task_id'] for a in c['stage_attempts'] if a['task_id']]
assert len(ids)==len(set(ids));assert len(tasks)==len(set(tasks))
ats={a['attempt_id']:a for a in c['stage_attempts']};ds={d['delivery_id']:d for d in c['deliveries']}
for d in c['deliveries']:
 for r in d['stage_refs']:
  assert r['attempt_id'] in ats
  if r['use']=='current':assert ats[r['attempt_id']]['delivery_id']==d['delivery_id']
 for k in ['started_at','finished_at','snapshot_at']:
  if d[k] and d['cutoff_at']:assert datetime.datetime.fromisoformat(d[k])<=datetime.datetime.fromisoformat(d['cutoff_at'])
for a in c['stage_attempts']:
 ts=[datetime.datetime.fromisoformat(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
 assert ts==sorted(ts)
 assert all(t<=datetime.datetime.fromisoformat(c['run']['ended_at']) for t in ts)
for t in c['ab_cd_wait_traces']:
 a=ats[t['attempt_id']];assert (a['task_id'],a['stage'])==(t['task_id'],t['stage'])
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for x in c['requirement_checks']:assert x['source_snapshot']==ds[x['delivery_id']]['source_snapshot']
assert len({(u['session_id'],u['call_id']) for u in c['model_usage']})==len(c['model_usage'])
assert c['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
for i in range(1,len(c['messages'])):assert c['messages'][i]['sent_at']>=c['messages'][i-1]['turn_ended_at']
refs=[]
def walk(x):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):refs.append(x)
  for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(c)
inp=json.loads((B/'collection/collect-input.json').read_text())
runtime_roots=[(B/source['path']).resolve() for source in inp['sources']]
for e in refs:
 p=pathlib.Path(e['path']);p=p if p.is_absolute() else B/p;assert p.exists(),e
 if e['origin']=='collector':assert p.is_relative_to(V),e
 if e['origin']=='run':assert any(p.resolve().is_relative_to(root) for root in runtime_roots),('non-runtime evidence marked as runtime',e)
assert c['run']==inp['run']
assert pathlib.Path(inp['output_file'])==V/'candidate.json'
assert {d['delivery_id'] for d in c['deliveries']}=={d['delivery_id'] for d in json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']}
report={'schema_valid':not schema_errs,'reference_and_time_checks_valid':True,'run_identity_matches_input':True,'errors':errs,'candidate_sha256':hashlib.sha256((V/'candidate.json').read_bytes()).hexdigest(),'counts':{'messages':len(c['messages']),'deliveries':len(ds),'attempts':len(ids),'unique_platform_tasks':len(tasks),'usage_calls':len(c['model_usage']),'evidence_references':len(refs)}}
(V/'schema-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(V/'reference-validation.json').write_text(json.dumps({'valid':not errs,'errors':errs,'counts':report['counts']},ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(bool(errs))
