import json,pathlib,datetime,hashlib,jsonschema
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
def unique_pairs(pairs):
 out={}
 for k,v in pairs:
  assert k not in out,('duplicate JSON key',k)
  out[k]=v
 return out
obj=json.loads((V/'candidate.json').read_text(),object_pairs_hook=unique_pairs)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=list(jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(obj))
assert not errors,[(list(e.path),e.message) for e in errors]
def d(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
attempts={a['attempt_id']:a for a in obj['stage_attempts']};assert len(attempts)==len(obj['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']];assert len(tasks)==len(set(tasks))
deliveries={a['delivery_id']:a for a in obj['deliveries']}
for delivery in deliveries.values():
 for ref in delivery['stage_refs']:assert ref['attempt_id'] in attempts
 assert d(delivery['cutoff_at'])<=d(obj['run']['ended_at'])
 assert d(delivery['finished_at'])<=d(delivery['cutoff_at'])
for a in attempts.values():
 if a['delivery_id']:assert a['delivery_id'] in deliveries
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert d(obj['run']['started_at'])<=d(a[key])<=d(obj['run']['ended_at']),(a['attempt_id'],key)
 if a['started_at'] and a['finished_at']:assert d(a['started_at'])<=d(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert d(a['finished_at'])<=d(a['result_observed_at'])
for trace in obj['ab_cd_wait_traces']:
 a=attempts[trace['attempt_id']];assert a['stage']==trace['stage'] and a['task_id']==trace['task_id']
 assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
 for w in trace['waits']:
  if w['lower_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
  if w['execution_status']=='interrupted':assert w['lower_bound_seconds'] is None
usage=[(u['session_id'],u['call_id']) for u in obj['model_usage']];assert len(usage)==len(set(usage))
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert {(q['delivery_id'],q['requirement_id']) for q in obj['requirement_checks']}==expected
evidence_count=0
collection_input=json.loads((B/'collection/collect-input.json').read_text())
runtime_sources=[(B/source['path']).resolve() for source in collection_input['sources']]
def evidence_walk(o):
 global evidence_count
 if isinstance(o,dict):
  if {'path','locator','origin','note'}==set(o):
   p=B/o['path'];assert p.exists(),('missing evidence',o)
   if o['origin']=='collector':assert p.resolve().is_relative_to(V.resolve())
   if o['origin']=='run':assert any(p.resolve()==root or (root.is_dir() and p.resolve().is_relative_to(root)) for root in runtime_sources),('non-runtime evidence marked as runtime',o)
   evidence_count+=1
  else:
   for v in o.values():evidence_walk(v)
 elif isinstance(o,list):
  for x in o:evidence_walk(x)
evidence_walk(obj)
manifest=json.loads((V/'scope-inspection.json').read_text())['manifest']
archive=B/'evidences/delivery-snapshots'/obj['run']['case_id'];copy=V/'candidate-workspace'
for name,h in manifest.items():
 assert hashlib.sha256((archive/name).read_bytes()).hexdigest()==h
 assert hashlib.sha256((copy/name).read_bytes()).hexdigest()==h,('verification changed candidate',name)
report={'validator':'jsonschema Draft202012Validator + FormatChecker','schema_path':'case_snapshot/evaluation/collected.schema.json','schema_errors':[], 'duplicate_keys':False,'attempt_ids_unique':True,'platform_task_ids_unique':True,'stage_refs_resolve':True,'evidence_files_checked':evidence_count,'runtime_evidence_within_declared_sources':True,'collector_evidence_within_verification_dir':True,'run_time_associations_checked':True,'wait_associations_checked':True,'usage_keys_unique':True,'requirement_coverage_matches_case':True,'archived_candidate_and_validation_copy_hashes_unchanged':True,'candidate_bytes':(V/'candidate.json').stat().st_size}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
