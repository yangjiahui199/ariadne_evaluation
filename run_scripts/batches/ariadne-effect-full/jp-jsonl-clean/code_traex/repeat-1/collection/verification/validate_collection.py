import sys,json,pathlib,datetime,hashlib
ROOT=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'.collector-deps'))
from jsonschema import Draft202012Validator,FormatChecker
R=ROOT.parent.parent
issues=[]
def pairs(p):
 d={}
 for k,v in p:
  if k in d:issues.append('duplicate key '+k)
  d[k]=v
 return d
obj=json.loads((ROOT/'candidate.json').read_text(),object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
for e in Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(obj):issues.append('schema '+str(list(e.path))+': '+e.message)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
start=dt(obj['run']['started_at']);end=dt(obj['run']['ended_at'])
aids=[x['attempt_id'] for x in obj['stage_attempts']];assert len(aids)==len(set(aids));amap={a['attempt_id']:a for a in obj['stage_attempts']}
tids=[a['task_id'] for a in obj['stage_attempts'] if a['task_id']];assert len(tids)==len(set(tids))
for a in obj['stage_attempts']:
 times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
 if any(t<start or t>end for t in times):issues.append('stage outside run '+a['attempt_id'])
 if times!=sorted(times):issues.append('stage timestamp ordering '+a['attempt_id'])
for d in obj['deliveries']:
 for ref in d['stage_refs']:
  if ref['attempt_id'] not in amap:issues.append('unknown stage ref')
 if dt(d['cutoff_at'])>end:issues.append('delivery cutoff exceeds run')
 if any(dt(d[k])>dt(d['cutoff_at']) for k in ['snapshot_at','finished_at'] if d[k]):issues.append('delivery evidence after cutoff')
ids=[c['requirement_id'] for c in obj['requirement_checks']]
expected=json.load(open(R/'case_snapshot/evaluation/scoring.json'))['deliveries'][0]['requirement_ids']
assert sorted(ids)==sorted(expected)
for w in obj['ab_cd_wait_traces']:
 assert w['attempt_id'] in amap and amap[w['attempt_id']]['task_id']==w['task_id'] and amap[w['attempt_id']]['stage']==w['stage']
 wait_ids=[x['wait_id'] for x in w['waits']];assert len(wait_ids)==len(set(wait_ids))
 for x in w['waits']:
  if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
keys=[(u['session_id'],u['call_id']) for u in obj['model_usage']];assert len(keys)==len(set(keys))
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
paths=set();line_refs=0
# Walk every evidence object; ensure the literal paths exist and line locators fit original files.
def walk(x):
 global line_refs
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=x.keys():
   p=pathlib.Path(x['path']);p=p if p.is_absolute() else R/p;paths.add(str(p))
   if not p.exists():issues.append('missing evidence '+x['path'])
   loc=x['locator'] or ''
   if loc.startswith('line '):
    n=int(loc.split()[1]);num=sum(1 for _ in p.open())
    if n>num:issues.append('line out of range '+x['path']+' '+loc)
    line_refs+=1
   if x['origin']=='collector' and not p.is_relative_to(ROOT):issues.append('collector evidence outside verification')
  for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(obj)
# Original snapshot and runtime manifest remain unchanged after independent verification.
src=json.load(open(R/'evidences/dev-flow/implementations/source.json'))
for e in src['raw']['review']['manifest']:
 p=R/'evidences/delivery-snapshots/jp-jsonl'/e['path']
 assert hashlib.sha256(p.read_bytes()).hexdigest()==e['sha256']
report={'schema':'draft 2020-12','schema_valid':not any(i.startswith('schema') for i in issues),'issues':issues,'stage_attempt_count':len(aids),'platform_task_count':len(tids),'requirement_count':len(ids),'model_usage_records':len(keys),'wait_event_count':sum(len(w['waits']) for w in obj['ab_cd_wait_traces']),'evidence_path_count':len(paths),'line_reference_count':line_refs,'original_snapshot_manifest_unchanged':True,'output_file':'collection/verification/candidate.json'}
(ROOT/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
if issues:sys.exit(1)
