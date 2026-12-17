import json,pathlib,re,datetime
import jsonschema
B=pathlib.Path('../..').resolve();I=json.loads((B/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);O=json.loads(P.read_text());schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(O)
errors=[];refs=0;cache={}
def resolve(o,expr):
 if expr=='$':return o
 assert expr.startswith('$'),expr
 parts=re.findall(r'\.([\w-]+)|\[(\d+)\]',expr[1:])
 for key,idx in parts:o=o[key] if key else o[int(idx)]
 return o
def check_evidence(e):
 global refs
 refs+=1;p=pathlib.Path(e['path']);p=p if p.is_absolute() else B/p
 if not p.is_file():errors.append(('missing file',str(p)));return
 if e['origin']=='collector' and not p.resolve().is_relative_to(pathlib.Path(I['verification_dir']).resolve()):errors.append(('independent evidence outside verification',e))
 if e['origin']=='run' and p.resolve().is_relative_to(pathlib.Path(I['verification_dir']).resolve()):errors.append(('independent evidence marked run',e))
 loc=e['locator']
 if not loc:errors.append(('missing locator',e));return
 if e['path']=='collection/tool-events.json':errors.append(('index used as evidence',e))
 if e['origin']=='run' and 'collection/verification/' in e['path']:errors.append(('collector marked run',e))
 text=cache.setdefault(str(p),p.read_text());lines=text.splitlines();nums=[]
 for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
  st=int(m[1]);en=int(m[2] or m[1]);nums.extend(range(st,en+1));
  if not 1<=st<=en<=len(lines):errors.append(('invalid line locator',e['path'],loc,len(lines)))
 exprs=re.findall(r'\$(?:\.[\w-]+|\[\d+\])*',loc)
 if exprs:
  try:
   obj=json.loads(text) if p.suffix!='.jsonl' else json.loads(lines[nums[0]-1])
   for expr in exprs:resolve(obj,expr)
  except Exception as ex:errors.append(('invalid JSON locator',e['path'],loc,str(ex)))
def walk(x):
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:check_evidence(x)
  else:
   for y in x.values():walk(y)
 elif isinstance(x,list):
  for y in x:walk(y)
walk(O)
assert O['run']==I['run']
stages={a['attempt_id']:a for a in O['stage_attempts']};assert len(stages)==len(O['stage_attempts']);tasks=[a['task_id'] for a in stages.values() if a['task_id']];assert len(tasks)==len(set(tasks))
for d in O['deliveries']:
 assert d['cutoff_at']<=O['run']['ended_at'];assert d['window_opened_at']<=d['cutoff_at']
 for r in d['stage_refs']:assert r['attempt_id'] in stages
 for c in O['requirement_checks']:assert c['delivery_id']==d['delivery_id'] and c['source_snapshot']==d['source_snapshot']
for a in stages.values():
 if a['started_at'] and a['finished_at']:assert a['started_at']<=a['finished_at']
 if a['result_observed_at']:assert a['result_observed_at']<=O['run']['ended_at']
 if a['finished_at'] and a['result_observed_at']:assert a['finished_at']<=a['result_observed_at']
for t in O['ab_cd_wait_traces']:
 assert t['task_id']==stages[t['attempt_id']]['task_id']
 for w in t['waits']:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len(O['summary']['message_response_seconds'])==len(O['messages'])
assert len(O['summary']['delivery_elapsed_seconds'])==len(O['deliveries'])
assert {x['attempt_id'] for x in O['summary']['stage_attempt_elapsed_seconds']}==set(stages)
assert len({(u['session_id'],u['call_id']) for u in O['model_usage']})==len(O['model_usage'])
assert O['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage'])
expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert {c['requirement_id'] for c in O['requirement_checks']}==set(expected['deliveries'][0]['requirement_ids'])
assert {d['delivery_id'] for d in O['deliveries']}=={d['delivery_id'] for d in expected['deliveries']}
assert all(any(a['stage']==st for a in stages.values()) for st in expected['deliveries'][0]['required_stages'])
# Validate every summary value, not only row coverage and token totals.
from summary_math import calculate
recomputed=calculate(O['run'],O['messages'],O['deliveries'],O['stage_attempts'],O['model_usage'],O['summary']['token_usage_complete'])
assert O['summary']==recomputed, ('summary mismatch', O['summary'], recomputed)
assert O['summary']['platform_wait_seconds']==57853.82338504
print('Schema valid; evidence references checked:',refs,'; original platform tasks:',len(tasks),'; errors:',len(errors))
for e in errors:print(e)
assert not errors
print('Messages, deliveries, requirements, stage IDs, task deduplication, timestamps, every summary field, token deduplication and all evidence origins/locations validated.')
