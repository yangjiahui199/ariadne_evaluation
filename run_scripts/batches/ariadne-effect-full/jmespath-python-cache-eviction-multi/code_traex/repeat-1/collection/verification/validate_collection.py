import json,pathlib,datetime,collections
from jsonschema import Draft202012Validator,FormatChecker
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
def pairs(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('duplicate JSON key '+k)
  d[k]=v
 return d
I=json.load(open(B/'collection/collect-input.json'));O=json.load(open(I['output_file']),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
S=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'));errors=list(Draft202012Validator(S,format_checker=FormatChecker()).iter_errors(O))
for e in errors:print(list(e.absolute_path),e.message)
assert not errors
raw_m=json.load(open(B/'evidences/messages.json'));assert O['run']==I['run']
for m,r in zip(O['messages'],raw_m):
 for k in ('message_order','sent_at','received_at','responded_at','turn_ended_at'):assert m[k]==r[k],(m,k)
assert len(O['messages'])==9 and len(O['deliveries'])==7
D={d['delivery_id']:d for d in O['deliveries']};A={a['attempt_id']:a for a in O['stage_attempts']};assert len(A)==len(O['stage_attempts'])
date=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
cut=date(O['run']['ended_at'])
for a in A.values():
 assert a['delivery_id'] is None or a['delivery_id'] in D
 for k in ('submitted_at','started_at','finished_at','result_observed_at'):
  assert a[k] is None or date(a[k])<=cut,(a['attempt_id'],k)
 for start,end in [('started_at','finished_at'),('submitted_at','finished_at'),('finished_at','result_observed_at')]:
  if a[start] and a[end]:assert date(a[start])<=date(a[end]),(a['attempt_id'],start,end)
 if a['status'] in ('passed','failed'):assert a['evidence']
for d in D.values():
 assert date(d['window_opened_at'])<=date(d['cutoff_at'])<=cut
 assert date(d['snapshot_at'])<=date(d['cutoff_at'])
 if d['finished_at']:assert date(d['window_opened_at'])<=date(d['finished_at'])<=date(d['cutoff_at'])
 for r in d['stage_refs']:
  assert r['attempt_id'] in A
  a=A[r['attempt_id']]
  if r['use']=='current':assert a['delivery_id']==d['delivery_id'] and r['reused_at'] is None
  else:
   assert a['delivery_id']!=d['delivery_id']
   if r['reused_at']:assert date(d['window_opened_at'])<=date(r['reused_at'])<=date(d['cutoff_at'])
score=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
expected={(d['delivery_id'],r) for d in score['deliveries'] for r in d['requirement_ids']};got={(r['delivery_id'],r['requirement_id']) for r in O['requirement_checks']};assert expected==got and len(got)==len(O['requirement_checks'])
assert len({(u['session_id'],u['call_id']) for u in O['model_usage']})==len(O['model_usage'])
assert sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage'])==O['summary']['total_tokens']
seen=[]
def evidence_paths(o):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'}:yield o
  for v in o.values():yield from evidence_paths(v)
 elif isinstance(o,list):
  for v in o:yield from evidence_paths(v)
for e in evidence_paths(O):
 p=pathlib.Path(e['path']);assert not p.is_absolute(),e
 assert (B/p).exists(),e
 resolved=(B/p).resolve()
 if e['origin']=='run':
  runtime_roots=[(B/item['path']).resolve() for item in I['sources']]
  assert any(resolved==root or root in resolved.parents for root in runtime_roots),('non-runtime evidence marked as runtime',e)
 if e['origin']=='collector':
  assert V.resolve() in resolved.parents,('collector evidence outside verification_dir',e)
 seen.append(e['path'])
assert D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot']
assert json.load(open(V/'snapshot-verification.json'))['t8_t9_same_range']
assert all(a['stage'] not in ('ab','cd','ci.deploy','ci.functional_test','ab.baseline_compile') for a in A.values())
report={'output_file':str(pathlib.Path(I['output_file']).relative_to(B)),'schema_validation':'passed','duplicate_key_check':'passed','id_and_reference_checks':'passed','time_and_runner_identity_checks':'passed','requirement_coverage_check':'passed','evidence_path_checks':'passed','evidence_origin_boundary_checks':'passed','unique_evidence_paths':len(set(seen)),'messages':len(O['messages']),'deliveries':len(D),'stage_attempts':len(A),'requirement_checks':len(got),'model_usage_records':len(O['model_usage']),'stage_counts':dict(collections.Counter(a['stage'] for a in A.values()))}
json.dump(report,open(V/'validation-report.json','w'),ensure_ascii=False,indent=2)
print(json.dumps(report,ensure_ascii=False,indent=2))
