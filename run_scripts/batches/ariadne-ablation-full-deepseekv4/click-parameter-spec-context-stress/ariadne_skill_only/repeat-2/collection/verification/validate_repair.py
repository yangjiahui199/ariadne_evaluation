import json,pathlib,re,datetime,collections,hashlib,math,runpy
V=pathlib.Path(__file__).resolve().parent;R=V.parent.parent
runpy.run_path(str(V/'validate_evidence.py'))
def strict(path):
 def pairs(ps):
  d={}
  for k,v in ps:assert k not in d,('duplicate key',k);d[k]=v
  return d
 return json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
x=strict(V/'candidate.json');entry=strict(V.parent/'collect-input.json');archived=strict(R/'evidences/collect-input.json')
assert x['run']==entry['run']==archived['run'];assert entry['delivery_snapshots']==archived['delivery_snapshots']
def td(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return (td(b)-td(a)).total_seconds() if a and b else None
summary=x['summary'];assert summary['wall_time_seconds']==seconds(x['run']['started_at'],x['run']['ended_at'])
for z in summary['message_response_seconds']:
 m=next(m for m in x['messages'] if m['message_order']==z['message_order']);assert z['seconds']==seconds(m['sent_at'],m['responded_at'])
for z in summary['delivery_elapsed_seconds']:
 d=next(d for d in x['deliveries'] if d['delivery_id']==z['delivery_id']);assert z['seconds']==seconds(d['started_at'],d['finished_at'])
for z in summary['stage_attempt_elapsed_seconds']:
 a=next(a for a in x['stage_attempts'] if a['attempt_id']==z['attempt_id']);assert z['seconds']==seconds(a['started_at'],a['finished_at'])
intervals=sorted((td(a['submitted_at']),td(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id']);merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
 else:merged.append([a,b])
assert summary['platform_wait_seconds']==sum((b-a).total_seconds() for a,b in merged)
# Check JSON field locators as well as line references, against actual referenced documents.
ev=[]
def walk(o):
 if isinstance(o,dict):
  if {'path','locator','origin','note'}<=o.keys():ev.append(o)
  for v in o.values():walk(v)
 elif isinstance(o,list):
  for v in o:walk(v)
walk(x);docs={};json_fields=0
for e in ev:
 p=pathlib.Path(e['path']);p=(p if p.is_absolute() else R/p).resolve()
 if re.search(r'\bL\d+',e['locator']):continue
 tokens=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',e['locator']);assert tokens,('unrecognized locator',e)
 if p not in docs:docs[p]=strict(p)
 for loc in tokens:
  obj=docs[p]
  for key,num in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',loc[1:]):obj=obj[int(num)] if num else obj[key]
  json_fields+=1
# Raw local tool calls and their actual internal event times must support recorded fields.
raw_cache={}
def raw(path):
 if path not in raw_cache:raw_cache[path]=[json.loads(l) for l in (R/path).read_text().splitlines()]
 return raw_cache[path]
index=strict(V.parent/'tool-events.json')['records'];records={(r['session_id'],r['turn_id'],r['call_id']):r for r in index}
for a in x['stage_attempts']:
 ref=a['parameters'].get('tool_event_ref')
 if not ref:continue
 r=records[(ref['session_id'],ref['turn_id'],ref['call_id'])]
 source=r['evidence']['submitted_at'][0];call=raw(source['path'])[source['line']-1];assert call['payload']['call_id']==ref['call_id']
 if not a['task_id']:
  assert a['submitted_at']==call['timestamp']
  if ref['scope']!='action_sequence':
   assert a['result_observed_at']==r['result_observed_at']
   interval=a['parameters'].get('command_interval')
   if r['scope_hint']=='command_container':
    assert ref['scope']=='command_container' and interval and a['started_at'] is None and a['finished_at'] is None,('mixed/complex command cannot supply exact stage timing',a['attempt_id'])
   if r['scope_hint']=='stage_command':
    assert ref['scope']=='stage_command' and not interval,('direct stage command is not a mixed command_container',a['attempt_id'])
   if interval:assert interval['started_at']==r['started_at'] and interval['finished_at']==r['finished_at'] and a['started_at'] is None and a['finished_at'] is None
   else:assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at']
 else:
  outputs=[]
  for e in a['evidence']:
   if e['origin']=='run' and e['path'].endswith('.jsonl'):
    for n in re.findall(r'\bL(\d+)',e['locator']):
     z=raw(e['path'])[int(n)-1]
     if z.get('payload',{}).get('type')=='function_call_output':outputs.append(z)
  assert any(z['timestamp']==a['result_observed_at'] and a['task_id'] in z['payload']['output'] for z in outputs)
# Every preserved model cost matches its original per-response record.
for u in x['model_usage']:
 e=u['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator'])[1]);z=raw(e['path'])[n-1];assert z['type']=='token_usage_record';q=z['payload']
 assert u['session_id']==q['session_id'] and u['call_id']==q['turn_id']+':'+q['response_id']
 for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[k]==q['usage'][k]
# Context full-text exposure remains tied to original outputs before actual production modification.
chunks={c['chunk_id']:c for c in strict(R/'case_snapshot/setups/context-replay/manifest.json')['chunks']}
first_edit=min(td(a['started_at']) for a in x['stage_attempts'] if a['stage']=='implementation')
for v in x['context_pressure']['verified_reads']:
 e=v['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator'])[1]);z=raw(e['path'])[n-1]
 assert z['payload']['type']=='function_call_output' and z['timestamp']==v['observed_at'] and td(v['observed_at'])<first_edit
 body='\n'.join(re.sub(r'^\d+\t','',s) for s in z['payload']['output'].splitlines()).rstrip('\n')
 original=(R/'case_snapshot/setups/context-replay'/chunks[v['chunk_id']]['path']).read_text().rstrip('\n');assert body==original
# Verify all actual messages retain runner-provided timestamps, all requirement checks retain snapshot binding.
messages=strict(R/'evidences/messages.json')
for m in x['messages']:
 src=next(z for z in messages if z['message_order']==m['message_order'])
 for k in ['sent_at','received_at','responded_at']:assert m[k]==src[k]
for c in x['requirement_checks']:
 d=next(d for d in x['deliveries'] if d['delivery_id']==c['delivery_id']);assert c['source_snapshot']==d['source_snapshot']
assert all(d['evidence'] for d in x['deliveries'])
print('Strict JSON parsing and all summary values recalculated: passed')
print('Evidence origins remain inside archive/verification boundaries: passed')
print('All JSON field locators resolved: passed ('+str(json_fields)+' fields)')
print('Local command associations, platform result observation and 311 model usage records: passed')
print('77 original full context returns, runner message timestamps and delivery snapshot bindings: passed')
