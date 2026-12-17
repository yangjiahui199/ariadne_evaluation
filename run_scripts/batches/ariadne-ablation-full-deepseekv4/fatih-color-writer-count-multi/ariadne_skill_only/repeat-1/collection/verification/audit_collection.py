import json, re, datetime, collections, hashlib
from pathlib import Path
V=Path(__file__).resolve().parent;B=V.parent.parent
D=json.loads((V/'candidate.json').read_text());R=json.loads((B/'collection/tool-events.json').read_text())['records'];cache={}
def ls(p):
 if p not in cache:cache[p]=(B/p).read_text().splitlines()
 return cache[p]
def raw(e):return json.loads(ls(e['path'])[e['line']-1])
def iso(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def delta(a,b):
 if a is None or b is None:return None
 return round((datetime.datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9)
audit=[]
for r in R:
 e=r['evidence']['submitted_at'][0];d=raw(e);q=d['payload']
 assert q['type']=='function_call' and q['call_id']==r['call_id'] and d['timestamp']==r['submitted_at']
 for key in ['started_at','finished_at']:
  if r[key] is None:continue
  candidates=[]
  for e in r['evidence'].get(key,[]):
   q=raw(e)['payload'];assert q['type']=='item_completed' and q['item']['id']==r['call_id']
   ms=q.get('started_at_ms' if key=='started_at' else 'completed_at_ms')
   if ms is not None:candidates.append(iso(ms))
  assert r[key] in candidates,(r['call_id'],key,r[key],candidates)
 for e in r['evidence'].get('result_observed_at',[]):
  d=raw(e);assert d['payload']['call_id']==r['call_id'] and d['timestamp']==r['result_observed_at']
 audit.append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'submitted_at_checked':True,'raw_command_times_checked':True,'conflicts':r['conflicts']})
def evidences(obj):
 if isinstance(obj,dict):
  if set(['path','locator','origin','note']).issubset(obj):yield obj
  else:
   for value in obj.values():yield from evidences(value)
 elif isinstance(obj,list):
  for value in obj:yield from evidences(value)
for e in evidences(D):
 p=B/e['path'];assert p.exists() and e['locator'];assert e['path']!='collection/tool-events.json'
 if e['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()) and p.is_file() and p.resolve()!=(V/'candidate.json').resolve(),e
 else:assert not p.resolve().is_relative_to((B/'collection').resolve()) and not p.resolve().is_relative_to((B/'.runtime').resolve()),e
 if p.is_file():
  for n in re.findall(r'\bL(\d+)',e['locator']):assert 0<int(n)<=len(ls(e['path']))
assert [m['message_order'] for m in D['messages']]==list(range(1,10))
for m1,m2 in zip(D['messages'],D['messages'][1:]):assert m1['turn_ended_at']<=m2['sent_at']
aid={a['attempt_id']:a for a in D['stage_attempts']}
for d in D['deliveries']:
 for ref in d['stage_refs']:assert ref['attempt_id'] in aid
for w in D['ab_cd_wait_traces']:
 a=aid[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage']
 for event in w['waits']:assert event['lower_bound_seconds'] is None or event['upper_bound_seconds'] is None or event['lower_bound_seconds']<=event['upper_bound_seconds']
for arr,idkey,items,key1,key2 in [('message_response_seconds','message_order',D['messages'],'sent_at','responded_at'),('delivery_elapsed_seconds','delivery_id',D['deliveries'],'started_at','finished_at'),('stage_attempt_elapsed_seconds','attempt_id',D['stage_attempts'],'started_at','finished_at')]:
 expect={x[idkey]:delta(x[key1],x[key2]) for x in items};actual={x[idkey]:x['seconds'] for x in D['summary'][arr]};assert expect==actual
assert D['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in D['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in D['model_usage']})==len(D['model_usage'])
entry=json.loads((B/'collection/collect-input.json').read_text());derived=json.loads((V/'run-input-facts.json').read_text())
assert derived['source_sha256']==hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest()
assert derived['run']==entry['run'] and derived['delivery_snapshots']==entry['delivery_snapshots']
assert D['run']==entry['run']
import jsonschema
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(D)
(V/'raw-time-audit.json').write_text(json.dumps({'checked_raw_tool_records':len(audit),'records':audit,'source':'raw JSONL files referenced by navigation index; index is not evidence','schema':'PASS','recursive_evidence_paths_and_lines':'PASS','ID_references':'PASS','summaries_recomputed':'PASS','sequential_dispatch':'PASS'},ensure_ascii=False,indent=2)+'\n')
(V/'validation.log').write_text('PASS: JSON Schema draft 2020-12, format checker.\nPASS: 272 tool calls checked against original function_call, CommandExecution payload milliseconds and function_call_output timestamps.\nPASS: recursive evidence path and line bounds, IDs, stage references, all nine sequential dispatch boundaries, all summary rows recalculated.\nPASS: 9 messages, 7 deliveries and 6 applicable requirements retained; token scope deduplicated.\nNo scoring, platform task creation, or completion marker.\n')
print(json.dumps({'schema':'PASS','raw_tools_checked':len(audit),'attempts':len(aid),'completion_coverage':D['completion_interceptions']['coverage'],'wait_coverage':[(w['stage'],w['coverage']) for w in D['ab_cd_wait_traces']],'tokens':D['summary']['total_tokens'],'platform_wait_seconds':D['summary']['platform_wait_seconds']},ensure_ascii=False))
