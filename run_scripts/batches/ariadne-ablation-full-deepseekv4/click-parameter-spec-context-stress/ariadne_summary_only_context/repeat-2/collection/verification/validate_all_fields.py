import json,pathlib,re,datetime,hashlib
import validate_collection as base
r=base.r;v=base.v;c=base.c
from inspect_evidence import IDX,raw
from audit_extract import args,output
refs=[]
def walk(x):
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:refs.append(x)
  for z in x.values():walk(z)
 elif isinstance(x,list):
  for z in x:walk(z)
walk(c)

def reject_duplicate(pairs):
 d={}
 for k,val in pairs:
  if k in d:raise ValueError('duplicate JSON key: '+k)
  d[k]=val
 return d
strict=lambda s:json.loads(s,object_pairs_hook=reject_duplicate,parse_constant=lambda z:(_ for _ in ()).throw(ValueError('invalid JSON number '+z)))
assert strict((v/'candidate.json').read_text())==c
paths={};checked_jsonpaths=0
for e in refs:
 p=(r/e['path']).resolve();assert p.is_relative_to(r)
 if e['origin']=='run':assert p.is_relative_to(r/'evidences'),e
 else:assert p.is_relative_to(v),e
 for f in e['locator'].split(';'):
  f=f.strip()
  if not f.startswith('$'):continue
  if p not in paths:paths[p]=p.read_text().splitlines()
  text=p.read_text()
  try:data=strict(text)
  except (ValueError,json.JSONDecodeError):
   lineno=re.match(r'^L(\d+)\s*;',e['locator']);assert lineno,(e,'JSONL field needs an exact line')
   data=strict(paths[p][int(lineno.group(1))-1])
  assert f=='$' or re.fullmatch(r'\$(?:\.[a-zA-Z_][a-zA-Z_0-9]*|\[\d+\])+',f),f
  for token in re.finditer(r'\.([a-zA-Z_][a-zA-Z_0-9]*)|\[(\d+)\]',f):
   key=token.group(1)
   if key is not None:assert isinstance(data,dict) and key in data,(e,key);data=data[key]
   else:
    pos=int(token.group(2));assert isinstance(data,list) and pos<len(data),(e,pos);data=data[pos]
  checked_jsonpaths+=1
input_=strict((r/'collection/collect-input.json').read_text());assert c['run']==input_['run']
for entry in strict((v/'repair-1-audit.json').read_text())['copies']:
 assert (r/entry['original']).read_bytes()==(r/entry['copy']).read_bytes()
 assert hashlib.sha256((r/entry['original']).read_bytes()).hexdigest()==entry['sha256']
original_messages=strict((r/'evidences/messages.json').read_text())
assert len(c['messages'])==len(original_messages)
for actual,original in zip(c['messages'],original_messages):
 for field in ['message_order','sent_at','received_at','responded_at']:assert actual[field]==original[field]
scoring=strict((r/'case_snapshot/evaluation/scoring.json').read_text())
assert {x['delivery_id'] for x in c['deliveries']}=={x['delivery_id'] for x in scoring['deliveries']}
expected={(d['delivery_id'],k) for d in scoring['deliveries'] for k in d['requirement_ids']};found={(x['delivery_id'],x['requirement_id']) for x in c['requirement_checks']};assert expected==found;assert len(found)==len(c['requirement_checks'])
deliveries={x['delivery_id']:x for x in c['deliveries']}
for requirement in c['requirement_checks']:assert requirement['source_snapshot']==deliveries[requirement['delivery_id']]['source_snapshot']
for a in c['stage_attempts']:assert a['delivery_id'] in deliveries and a['message_order'] in {x['message_order'] for x in c['messages']}
lookup={(x['session_id'],x['turn_id'],x['call_id']):x for x in IDX}
checked_trefs=0

def tools(x):
 global checked_trefs
 if isinstance(x,dict):
  if set(x)=={'session_id','turn_id','call_id','scope'}:
   key=(x['session_id'],x['turn_id'],x['call_id']);assert key in lookup,x;assert x['scope'] in ['stage_command','command_container','action_sequence'];t=lookup[key];checked_trefs+=1
   ref=t['evidence']['submitted_at'][0];call=raw(ref['path'],ref['line']);assert call['payload']['call_id']==x['call_id'];assert call['timestamp']==t['submitted_at']
   for o in t['evidence']['result_observed_at']:
    answer=raw(o['path'],o['line']);assert answer['payload']['call_id']==x['call_id']
  for y in x.values():tools(y)
 elif isinstance(x,list):
  for y in x:tools(y)
for a in c['stage_attempts']:
 tools(a['parameters']);tref=a['parameters'].get('tool_event_ref')
 if tref:
  t=lookup[(tref['session_id'],tref['turn_id'],tref['call_id'])]
  assert a['submitted_at']==t['submitted_at']
  interval=a['parameters'].get('command_interval')
  if interval:
   assert interval=={k:t[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
   assert a['started_at'] is None and a['finished_at'] is None
  if tref['scope']=='stage_command':
   assert all(a[k]==t[k] for k in ['started_at','finished_at','result_observed_at'])
for stage in c['stage_attempts']:
 if not stage['task_id']:continue
 status=stage['platform_status'];assert stage['parameters']['observations'][-1]['platform_status']==status
 assert stage['artifact_id'] is not None
 if status=='running':assert stage['finished_at'] is None and stage['status']=='running'
for trace in c['ab_cd_wait_traces']:
 stage=next(a for a in c['stage_attempts'] if a['attempt_id']==trace['attempt_id']);assert (trace['stage'],trace['task_id'])==(stage['stage'],stage['task_id'])
for a in c['stage_attempts']:
 if a['task_id']:
  refs=[e for e in a['evidence'] if e['origin']=='run' and e['path'].endswith('.jsonl')];assert refs
parse=lambda z:datetime.datetime.fromisoformat(z.replace('Z','+00:00'))
duration=lambda a,b:round((parse(b)-parse(a)).total_seconds(),9) if a and b else None
summary=c['summary'];assert summary['wall_time_seconds']==duration(c['run']['started_at'],c['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in c['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in c['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in c['stage_attempts']]
intervals=sorted((parse(a['submitted_at']),parse(a['finished_at'] or c['run']['ended_at'])) for a in c['stage_attempts'] if a['task_id']);union=[]
for start,end in intervals:
 if union and start<=union[-1][1]:union[-1][1]=max(union[-1][1],end)
 else:union.append([start,end])
assert summary['platform_wait_seconds']==round(sum((e-s).total_seconds() for s,e in union),9)
assert (r/'evidences/delivery-snapshots'/c['deliveries'][0]['delivery_id']/'src/click/core.py').read_bytes()==(v/'candidate-copy/src/click/core.py').read_bytes()

# Each direct command uses the actual CommandExecution clock, independently of index navigation hints.
known_command_clocks=0
for a in c['stage_attempts']:
 tref=a['parameters'].get('tool_event_ref')
 if not tref:continue
 if tref['scope']=='command_container' and not a['task_id']:
  t=lookup[(tref['session_id'],tref['turn_id'],tref['call_id'])]
  assert t['scope_hint']!='stage_command'
  assert a['parameters']['command_interval']=={k:t[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
  assert a['started_at'] is None and a['finished_at'] is None
 if tref['scope']=='action_sequence':
  assert a['stage'] in ['requirement_analysis','implementation','ci.rule_check'],(a['attempt_id'],'command stage cannot use action_sequence')
  assert len(a['parameters'].get('action_refs',[]))>1
  continue
 t=lookup[(tref['session_id'],tref['turn_id'],tref['call_id'])]
 if not a['task_id'] and tref['scope']=='stage_command':
  assert t['scope_hint']=='stage_command'
  if a['stage'] in ['ci.unit_test','ci.compile','ci.functional_test','ci.rule_check']:
   assert a['stage'] in t['stage_hints'] or (a['stage']=='ci.functional_test' and 'ci.unit_test' in t['stage_hints'])
  for field,ms in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
   records=t['evidence'][field]
   for ref in records:
    event=raw(ref['path'],ref['line']);payload=event['payload']
    assert payload['type']=='item_completed' and payload['item']['type']=='CommandExecution'
    value=payload[ms]; actual=datetime.datetime.fromtimestamp(value/1000,datetime.timezone.utc)
    assert abs((parse(a[field])-actual).total_seconds())<0.000001,(a['attempt_id'],field)
  known_command_clocks+=1

extra=['Repair 3 comprehensive validation:','Strict JSON parsing checked duplicate keys and numeric values.','All run origins are original files under evidences; all collector origins are files under verification.',f'{checked_jsonpaths} JSON field locators resolved in original JSON/JSONL or collector copies.',f'{checked_trefs} tool references matched original session/turn/call and function call/output events.',f'{known_command_clocks} direct command attempts match original CommandExecution started_at_ms/completed_at_ms; environment checks use no action_sequence.','Runner metadata copies are byte-identical to original input/result; run and message fields match runner values.','Declared deliveries and all requirement checks retained with matching snapshot references.','All summary fields independently recalculated; platform intervals deduplicated and merged.','Delivery source equals the isolated copy used for existing independent verification.']
with (v/'validation.log').open('a') as f:f.write('\n'.join(extra)+'\n')
print('\n'.join(extra))
