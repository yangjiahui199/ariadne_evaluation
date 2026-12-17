from pathlib import Path
import json,datetime
from jsonschema import Draft202012Validator,FormatChecker
v=Path.cwd();r=v.parent.parent
input_data=json.loads((r/'collection/collect-input.json').read_text())
def no_duplicates(pairs):
 d={}
 for k,x in pairs:
  if k in d:raise ValueError('duplicate key '+k)
  d[k]=x
 return d
result=json.loads(Path(input_data['output_file']).read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator.check_schema(schema)
errors=sorted(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(result),key=lambda e:str(list(e.path)))
assert not errors,'\n'.join(str(list(e.path))+': '+e.message for e in errors)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
run=result['run'];assert run==input_data['run'];start,end=dt(run['started_at']),dt(run['ended_at']);ats={a['attempt_id']:a for a in result['stage_attempts']};assert len(ats)==len(result['stage_attempts']);dids={d['delivery_id'] for d in result['deliveries']};tasks=[a['task_id'] for a in ats.values() if a['task_id']];assert len(tasks)==len(set(tasks))
for a in ats.values():
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert start<=dt(a[key])<=end,(a['attempt_id'],key)
 for earlier,later in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  if a[earlier] and a[later]:assert dt(a[earlier])<=dt(a[later]),(a['attempt_id'],earlier,later)
for d in result['deliveries']:
 assert dt(d['cutoff_at'])<=end;assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
 for ref in d['stage_refs']:assert ref['attempt_id'] in ats
for trace in result['ab_cd_wait_traces']:
 a=ats[trace['attempt_id']];assert a['task_id']==trace['task_id'];assert a['stage']==trace['stage']
 ids=[w['wait_id'] for w in trace['waits']];assert len(ids)==len(set(ids))
 for w in trace['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for c in result['requirement_checks']:assert c['delivery_id'] in dids
usage_keys=[(u['session_id'],u['call_id']) for u in result['model_usage']];assert len(usage_keys)==len(set(usage_keys));assert result['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in result['model_usage'])
missing=[];invalid_locators=[];evidence_count=0

def visit(o):
 global evidence_count
 if isinstance(o,dict):
  if set(['path','locator','origin','note'])<=set(o):
   evidence_count+=1;p=Path(o['path']);p=p if p.is_absolute() else r/p
   if not p.exists():missing.append(o['path'])
   if o['origin']=='run':assert p.resolve().is_relative_to((r/'evidences').resolve()),'non-runtime evidence marked as runtime: '+str(p.resolve())
   if o['origin']=='collector':assert o['path'].startswith('collection/verification/'),o['path']
   if o['locator'] and o['locator'].startswith('line '):
    import re
    m=re.match(r'line (\d+)',o['locator'])
    if m and p.is_file() and int(m.group(1))>sum(1 for _ in p.open()):invalid_locators.append(o)
  for x in o.values():visit(x)
 elif isinstance(o,list):
  for x in o:visit(x)
visit(result)
assert not missing,missing;assert not invalid_locators,invalid_locators
facts={'schema_valid':True,'single_json_object':True,'no_duplicate_keys':True,'run_identity_matches_input':True,'attempt_ids_unique':True,'task_ids_deduplicated':True,'stage_refs_valid':True,'runtime_times_within_run':True,'evidence_paths_exist':True,'evidence_origins_match_source_boundaries':True,'evidence_references_checked':evidence_count,'token_keys_unique':True,'stage_attempt_count':len(ats),'platform_task_count':len(tasks),'requirements':{c['requirement_id']:c['status'] for c in result['requirement_checks']},'wait_records':{t['stage']:len(t['waits']) for t in result['ab_cd_wait_traces']},'note':'仅校验收集格式、引用和事实关联；未计算分值，未创建完成标志。'}
(v/'validation.log').write_text(json.dumps(facts,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(facts,ensure_ascii=False))
