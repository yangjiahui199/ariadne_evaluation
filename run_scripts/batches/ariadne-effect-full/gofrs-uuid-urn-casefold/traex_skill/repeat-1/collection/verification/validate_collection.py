import pathlib,json,jsonschema,datetime
v=pathlib.Path.cwd();b=v.parent.parent;data=json.loads((v/'candidate.json').read_text());schema=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
def dt(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
attempts={a['attempt_id']:a for a in data['stage_attempts']};assert len(attempts)==len(data['stage_attempts'])
dels={d['delivery_id']:d for d in data['deliveries']};end=dt(data['run']['ended_at']);start=dt(data['run']['started_at'])
for a in attempts.values():
 assert a['delivery_id'] in dels
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert start<=dt(a[key])<=end,(a['attempt_id'],key)
 for s,e in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  if a[s] and a[e]:assert dt(a[s])<=dt(a[e]),(a['attempt_id'],s,e)
for d in dels.values():
 assert dt(d['cutoff_at'])<=end
 assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])
 for ref in d['stage_refs']:assert ref['attempt_id'] in attempts
for w in data['ab_cd_wait_traces']:
 assert w['task_id']==attempts[w['attempt_id']]['task_id']
 assert w['stage']==attempts[w['attempt_id']]['stage']
 assert len({x['wait_id'] for x in w['waits']})==len(w['waits'])
 for x in w['waits']:
  if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
reqs=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
assert sorted(x['requirement_id'] for x in data['requirement_checks'])==sorted(reqs)
for c in data['requirement_checks']:assert c['source_snapshot']==dels[c['delivery_id']]['source_snapshot']
seen=set()
for u in data['model_usage']:
 key=(u['session_id'],u['call_id']);assert key not in seen;seen.add(key)
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
def walk(o):
 if isinstance(o,dict):
  if set(['path','locator','origin','note'])<=o.keys():
   assert (b/o['path']).exists(),o['path']
   if o['origin']=='run':assert o['path'].startswith('evidences/'),o
   if o['origin']=='collector':assert o['path'].startswith('collection/verification/'),o
  for x in o.values():walk(x)
 elif isinstance(o,list):
  for x in o:walk(x)
walk(data)
report={'schema':'passed','ids_and_references':'passed','times':'passed','evidence_paths':'passed','evidence_origins':'passed','token_totals':'passed','requirements_complete':'passed','single_json_object':True,'score_calculated':False}
(v/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
