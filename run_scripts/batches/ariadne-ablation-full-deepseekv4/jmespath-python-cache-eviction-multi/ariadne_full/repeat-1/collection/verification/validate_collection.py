import json,pathlib,re,datetime,collections
import jsonschema
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();inp=json.loads((B/'collection/collect-input.json').read_text());o=json.loads(pathlib.Path(inp['output_file']).read_text());schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());errors=[];warnings=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(o):errors.append(str(list(e.path))+': '+e.message)
ids=[a['attempt_id'] for a in o['stage_attempts']];errors+=['duplicate attempt_id'] if len(ids)!=len(set(ids)) else []
at={a['attempt_id']:a for a in o['stage_attempts']};ds={d['delivery_id']:d for d in o['deliveries']}
assert len(o['messages'])==9 and len(ds)==7
for d in o['deliveries']:
 for r in d['stage_refs']:
  if r['attempt_id'] not in at:errors.append('dangling '+r['attempt_id'])
 if not any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence']):errors.append('missing external execution evidence '+d['delivery_id'])
for a in o['stage_attempts']:
 for left,right in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
  if a[left] and a[right] and datetime.datetime.fromisoformat(a[left].replace('Z','+00:00'))>datetime.datetime.fromisoformat(a[right].replace('Z','+00:00')):errors.append('time order '+a['attempt_id']+' '+left+'>'+right)
 d=ds.get(a['delivery_id'])
 if d and a['submitted_at'] and not d['window_opened_at']<=a['submitted_at']<=d['cutoff_at']:errors.append('out of delivery '+a['attempt_id'])
for t in o['ab_cd_wait_traces']:
 if t['attempt_id'] not in at or at[t['attempt_id']]['task_id']!=t['task_id']:errors.append('wait ref '+t['task_id'])
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None and w['lower_bound_seconds']>w['upper_bound_seconds']:errors.append('invalid sleep bounds '+w['wait_id'])
checks={(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']};sc=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());wanted={(d['delivery_id'],r) for d in sc['deliveries'] for r in d['requirement_ids']};assert wanted==checks
paths={};eref=0

def walk(x):
 global eref
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):
   eref+=1;p=pathlib.Path(x['path']);p=p if p.is_absolute() else B/p
   if not p.exists():errors.append('missing evidence '+str(p));return
   if not x['locator']:errors.append('missing locator '+x['path']);return
   if 'tool-events.json' in str(p):errors.append('navigation used as evidence')
   if p.is_file():
    n=paths.get(str(p))
    if n is None:n=len(p.read_text().splitlines());paths[str(p)]=n
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
     a=int(m[1]);b=int(m[2] or m[1])
     if a<1 or b>n or a>b:errors.append('invalid lines '+x['path']+' '+x['locator']+f' length={n}')
  for z in x.values():walk(z)
 elif isinstance(x,list):
  for z in x:walk(z)
walk(o)
# summaries cover each collection row exactly once
assert len(o['summary']['message_response_seconds'])==len(o['messages'])
assert {x['delivery_id'] for x in o['summary']['delivery_elapsed_seconds']}==set(ds)
assert {x['attempt_id'] for x in o['summary']['stage_attempt_elapsed_seconds']}==set(at)
assert o['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in o['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in o['model_usage']})==len(o['model_usage'])
for c in o['requirement_checks']:assert c['source_snapshot']==ds[c['delivery_id']]['source_snapshot']
result={'schema_valid':not errors,'errors':errors,'warnings':warnings,'messages':len(o['messages']),'deliveries':len(ds),'stage_attempts':len(at),'requirement_checks':len(checks),'model_usage_records':len(o['model_usage']),'evidence_references_checked':eref,'unique_evidence_files':len(paths),'stage_statuses':dict(collections.Counter(a['status'] for a in o['stage_attempts'])),'delivery_finished_at':{d['delivery_id']:d['finished_at'] for d in o['deliveries']}}
(V/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(1 if errors else 0)
