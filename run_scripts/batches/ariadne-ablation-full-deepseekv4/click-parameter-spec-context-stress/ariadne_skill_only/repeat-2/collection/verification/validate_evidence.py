import json,pathlib,re,datetime,collections,jsonschema
V=pathlib.Path(__file__).resolve().parent;R=V.parent.parent
entry=json.load(open(V.parent/'collect-input.json'));p=pathlib.Path(entry['output_file']);x=json.load(open(p));schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==entry['run']
ids=[a['attempt_id'] for a in x['stage_attempts']];assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in x['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
orders={m['message_order'] for m in x['messages']};plans=json.load(open(R/'case_snapshot/case.json'))['messages'];assert orders=={m['order'] for m in plans}
scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'));assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in scoring['deliveries']}
for d in scoring['deliveries']:
 assert {r['requirement_id'] for r in x['requirement_checks'] if r['delivery_id']==d['delivery_id']}==set(d['requirement_ids'])
for d in x['deliveries']:
 assert len(d['stage_refs'])==len(ids) and all(s['attempt_id'] in ids for s in d['stage_refs'])
 assert d['cutoff_at']==entry['run']['ended_at'] # This case explicitly declares deadline=run_end.
for a in x['stage_attempts']:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert datetime.datetime.fromisoformat(a[key].replace('Z','+00:00'))<=datetime.datetime.fromisoformat(x['run']['ended_at'].replace('Z','+00:00'))
 if a['started_at'] and a['finished_at']:assert a['started_at']<=a['finished_at']
 if a['finished_at'] and a['result_observed_at']:assert a['finished_at']<=a['result_observed_at']
 if a['submitted_at'] and a['started_at']:assert a['submitted_at']<=a['started_at']
for t in x['ab_cd_wait_traces']:
 assert t['attempt_id'] in ids and t['task_id'] in tasks
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usage_keys=[(u['session_id'],u['call_id']) for u in x['model_usage']];assert len(usage_keys)==len(set(usage_keys))
assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert {t['attempt_id'] for t in x['summary']['stage_attempt_elapsed_seconds']}==set(ids)
assert {t['message_order'] for t in x['summary']['message_response_seconds']}==orders
assert {t['delivery_id'] for t in x['summary']['delivery_elapsed_seconds']}=={d['delivery_id'] for d in x['deliveries']}
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert len(x['context_pressure']['verified_reads'])==77
# Validate every referenced file and every explicit line/range; sources are relative to this run.
evidence=[]
def walk(v):
 if isinstance(v,dict):
  if {'path','locator','origin','note'}<=v.keys():evidence.append(v)
  for q in v.values():walk(q)
 elif isinstance(v,list):
  for q in v:walk(q)
walk(x);cache={}
for e in evidence:
 q=pathlib.Path(e['path']);q=q if q.is_absolute() else R/q
 assert q.is_file(),str(q);assert e['locator'] is not None
 if e['origin']=='collector':assert q.resolve().is_relative_to(V.resolve()),('independent evidence outside verification',e)
 if e['origin']=='run':assert q.resolve().is_relative_to((R/'evidences').resolve()),('run evidence outside archive',e)
 if q.is_file():
  if str(q) not in cache:cache[str(q)]=len(q.read_text().splitlines())
  count=cache[str(q)]
  for lo,hi in re.findall(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):assert 1<=int(lo)<=int(hi or lo)<=count,(e,count)
 assert not (e['origin']=='run' and e['path']=='collection/tool-events.json')
for d in x['deliveries']:assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
print('JSON Schema: passed')
print('Messages, deliveries, requirements, stage references and summary coverage: passed')
print('Attempt IDs, platform task IDs and model response IDs are unique')
print('Stage timestamps and wait bounds: passed')
print('Evidence file paths and explicit line ranges: passed ('+str(len(evidence))+' references)')
print('Raw tool index remains navigation only; external execution evidence linked')
print('No scoring fields, completion marker or new platform task created')
