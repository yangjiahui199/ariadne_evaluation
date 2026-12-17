import json
from pathlib import Path
from datetime import datetime
import jsonschema
b=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/traex_skill/repeat-2');v=b/'collection/verification'
def reject_duplicates(pairs):
 d={}
 for k,val in pairs:
  if k in d:raise ValueError('duplicate key '+k)
  d[k]=val
 return d
x=json.loads((v/'candidate.json').read_text(),object_pairs_hook=reject_duplicates)
s=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text());validator=jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker());errors=sorted(validator.iter_errors(x),key=lambda e:list(map(str,e.absolute_path)))
assert not errors,'\n'.join(str(e) for e in errors)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
cut=dt(x['run']['ended_at']);attempts={a['attempt_id']:a for a in x['stage_attempts']};assert len(attempts)==len(x['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']})==sum(bool(a['task_id']) for a in attempts.values())
for a in attempts.values():
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  assert not a[k] or dt(a[k])<=cut,(a['attempt_id'],k)
 for k,j in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  assert not a[k] or not a[j] or dt(a[k])<=dt(a[j]),(a['attempt_id'],k,j)
for d in x['deliveries']:
 assert d['cutoff_at']==x['run']['ended_at']
 for r in d['stage_refs']:assert r['attempt_id'] in attempts
for w in x['ab_cd_wait_traces']:
 assert attempts[w['attempt_id']]['task_id']==w['task_id']
 for a in w['waits']:
  if a['lower_bound_seconds'] is not None and a['upper_bound_seconds'] is not None:assert a['lower_bound_seconds']<=a['upper_bound_seconds']
checked=[]
def walk(y):
 if isinstance(y,dict):
  if set(['path','locator','origin','note'])<=set(y):
   p=Path(y['path']);p=p if p.is_absolute() else b/p;assert p.exists(),y
   if y['origin']=='collector':assert p.is_relative_to(v),y
   checked.append(y['path'])
  for z in y.values():walk(z)
 elif isinstance(y,list):
  for z in y:walk(z)
walk(x)
criteria=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text());assert {a['requirement_id'] for a in x['requirement_checks']}==set(criteria['deliveries'][0]['requirement_ids'])
assert sum(a['input_tokens']+a['output_tokens'] for a in x['model_usage'])==x['summary']['total_tokens']
report={'schema_valid':True,'unique_attempts':len(attempts),'unique_platform_tasks':sum(bool(a['task_id']) for a in attempts.values()),'all_references_resolve':True,'time_associations_valid':True,'all_evidence_files_exist':True,'evidence_references_checked':len(checked),'requirements_complete':True,'single_json_object_no_duplicate_keys':True,'token_sum_valid':True}
(v/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
