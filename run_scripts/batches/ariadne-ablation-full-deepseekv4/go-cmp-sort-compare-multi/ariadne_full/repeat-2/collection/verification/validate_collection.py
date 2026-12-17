import json,re,sys
from pathlib import Path
from collections import Counter
from inspect_run import BASE,V,INPUT,INDEX
from datetime import datetime
def unique_object(pairs):
 out={}
 for key,value in pairs:
  assert key not in out,('duplicate JSON key',key)
  out[key]=value
 return out
data=json.loads(Path(INPUT['output_file']).read_text(),object_pairs_hook=unique_object,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
data=json.load(open(INPUT['output_file']))
schema=json.load(open(BASE/'case_snapshot/evaluation/collected.schema.json'))
structural_only='--structural-only' in sys.argv
checks=[]
if not structural_only:
 import jsonschema
 jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
 checks.append('JSON Schema v4 valid')
assert data['run']==INPUT['run']
scoring=json.load(open(BASE/'case_snapshot/evaluation/scoring.json'))
original_messages=json.load(open(INPUT['messages_file']))
assert [m['message_order'] for m in data['messages']]==list(range(1,10))
assert len(data['deliveries'])==7 and len(data['requirement_checks'])==6
assert {d['delivery_id'] for d in data['deliveries']}=={d['delivery_id'] for d in scoring['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}=={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
for msg,original in zip(data['messages'],original_messages):
 for key in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:
  assert msg[key]==original[key],(msg['message_order'],key)
ids=[a['attempt_id'] for a in data['stage_attempts']];assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in data['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))==6
byid={a['attempt_id']:a for a in data['stage_attempts']};byd={d['delivery_id']:d for d in data['deliveries']}
indexed_calls={(r['session_id'],r['turn_id'],r['call_id']):r for r in INDEX}
def secs(s):return datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
for d in data['deliveries']:
 definition=next(s for s in scoring['deliveries'] if s['delivery_id']==d['delivery_id'])
 msg=next(m for m in data['messages'] if m['message_order']==definition['message_orders'][0])
 assert d['window_opened_at']==msg['received_at']
 assert d['cutoff_at']==(data['run']['ended_at'] if definition['deadline']['event']=='run_end' else msg['turn_ended_at'])
 snapshot=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
 assert d['snapshot_at']==snapshot['snapshot_at']
 for r in d['stage_refs']:
  assert r['attempt_id'] in byid
  if r['use']=='current':assert byid[r['attempt_id']]['delivery_id']==d['delivery_id']
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 if d['finished_at']:assert secs(d['window_opened_at'])<=secs(d['finished_at'])<=secs(d['cutoff_at'])
for r in data['requirement_checks']:assert r['source_snapshot']==byd[r['delivery_id']]['source_snapshot']
for a in data['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[k]:assert secs(a[k])<=secs(data['run']['ended_at'])
 if a['started_at'] and a['finished_at']:assert secs(a['started_at'])<=secs(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert secs(a['finished_at'])<=secs(a['result_observed_at'])
 if a['parameters'].get('tool_event_ref',{}).get('scope')=='command_container':assert a['started_at'] is None and a['finished_at'] is None
 toolref=a['parameters'].get('tool_event_ref')
 if toolref:
  raw=indexed_calls[(toolref['session_id'],toolref['turn_id'],toolref['call_id'])]
  assert a['submitted_at']==raw['submitted_at']
  if toolref['scope']=='stage_command':
   for key in ['started_at','finished_at','result_observed_at']:assert a[key]==raw[key],(a['attempt_id'],key)
  elif toolref['scope']=='command_container':
   for key in ['submitted_at','started_at','finished_at','result_observed_at']:assert a['parameters']['command_interval'][key]==raw[key],(a['attempt_id'],key)
  elif toolref['scope']=='action_sequence':
   assert a['stage'] in ['requirement_analysis','implementation','ci.rule_check','review'],('command stage cannot evade timing with action_sequence',a['attempt_id'])
   actionrefs=a['parameters']['action_tool_refs']
   assert len(actionrefs)>1,('single action cannot be an action_sequence',a['attempt_id'])
   first=indexed_calls[(actionrefs[0]['session_id'],actionrefs[0]['turn_id'],actionrefs[0]['call_id'])]
   last=indexed_calls[(actionrefs[-1]['session_id'],actionrefs[-1]['turn_id'],actionrefs[-1]['call_id'])]
   assert a['submitted_at']==first['submitted_at'] and a['started_at']==first['started_at'],a['attempt_id']
   assert a['finished_at']==last['finished_at'],a['attempt_id']
 for failure in a['parameters'].get('supporting_action_failures',[]):
  operation=failure['operation_event_ref']
  raw=indexed_calls[(operation['session_id'],operation['turn_id'],operation['call_id'])]
  assert failure['operation']==raw['name'] and failure['status']=='failed'
  for key in ['submitted_at','started_at','finished_at','result_observed_at']:assert failure[key]==raw[key],(a['attempt_id'],key)
  from inspect_run import out
  i=next(i for i,r in enumerate(INDEX) if r is raw)
  assert failure['reason']==out(i)
for w in data['ab_cd_wait_traces']:
 a=byid[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage']
 for s in w['waits']:
  if s['lower_bound_seconds'] is not None and s['upper_bound_seconds'] is not None:assert s['lower_bound_seconds']<=s['upper_bound_seconds']
assert byd['candidate-audit']['source_snapshot']==byd['final-release']['source_snapshot']
assert len(data['summary']['message_response_seconds'])==9 and len(data['summary']['delivery_elapsed_seconds'])==7 and len(data['summary']['stage_attempt_elapsed_seconds'])==len(ids)
usagekeys=[(u['session_id'],u['call_id']) for u in data['model_usage']];assert len(usagekeys)==len(set(usagekeys))
assert sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])==data['summary']['total_tokens']
def delta(a,b):
 return round(secs(b)-secs(a),6) if a and b else None
summary=data['summary']
assert summary['wall_time_seconds']==delta(data['run']['started_at'],data['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':delta(m['sent_at'],m['responded_at'])} for m in data['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':delta(d['started_at'],d['finished_at'])} for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':delta(a['started_at'],a['finished_at'])} for a in data['stage_attempts']]
intervals=sorted((secs(a['submitted_at']),secs(a['finished_at'] or data['run']['ended_at'])) for a in data['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
 if not merged or start>merged[-1][1]:merged.append([start,end])
 else:merged[-1][1]=max(merged[-1][1],end)
assert summary['platform_wait_seconds']==round(sum(end-start for start,end in merged),6)
checks+=['run identity retained; all planned messages/deliveries/requirements retained','unique attempt/task/model call IDs and valid references','candidate bindings, T8/T9 source equality, original time ordering and complete summary coverage valid']
checks.append('all local timing scopes validated: single stage actions retain indexed times; command containers retain separate whole-command intervals; only multi-action analysis/implementation/review use action_sequence')

# Check every locator against the actual file. JSON paths here name concrete
# fields or array indexes; line ranges must fit actual complete file contents.
cache={};evcount=0;jsoncount=0;linecount=0;origins=Counter()
def jsonpath(obj,path):
 if path=='$':return obj
 pos=1
 while pos<len(path):
  if path[pos]=='.':
   pos+=1
   if path[pos]=='"':
    end=path.index('"',pos+1);key=path[pos+1:end];pos=end+1
   else:
    m=re.match(r'[^.\[\];]+',path[pos:]);assert m,path
    key=m[0];pos+=len(key)
   obj=obj[key]
  elif path[pos]=='[':
   end=path.index(']',pos);obj=obj[int(path[pos+1:end])];pos=end+1
  else:raise ValueError(path)
 return obj
def scan(x):
 global evcount,jsoncount,linecount
 if isinstance(x,dict):
  if {'session_id','turn_id','call_id','scope'}<=set(x):
   assert (x['session_id'],x['turn_id'],x['call_id']) in indexed_calls,('unknown tool association',x)
   assert x['scope'] in ['stage_command','command_container','action_sequence'],x
  if set(x)=={'path','locator','origin','note'}:
   evcount+=1;assert x['locator'],x
   assert x['path']!='collection/tool-events.json'
   p=Path(x['path']);p=p if p.is_absolute() else BASE/p
   p=p.resolve();relative=p.relative_to(BASE.resolve())
   assert relative not in [Path('collection/tool-events.json'),Path('collection/collect-input.json')],x
   if x['origin']=='run':
    assert relative.parts[0]=='evidences' or relative==Path('result.json'),('non-runtime evidence marked as runtime',x)
   else:
    assert p.is_relative_to(V.resolve()),('independent evidence must be a file produced under verification',x)
   origins[x['origin']]+=1
   assert p.is_file(),x
   if p not in cache:cache[p]=p.read_text()
   loc=x['locator']
   for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
    start=int(m[1]);end=int(m[2] or m[1]);assert 1<=start<=end<=len(cache[p].splitlines()),x;linecount+=1
   for part in loc.split(';'):
    part=part.strip()
    if part.startswith('$'):
     if p.suffix=='.jsonl':
      line_ref=re.search(r'\bL(\d+)',loc);assert line_ref,x
      obj=json.loads(cache[p].splitlines()[int(line_ref[1])-1])
     else:obj=json.loads(cache[p])
     jsonpath(obj,part);jsoncount+=1
  for v in x.values():scan(v)
 elif isinstance(x,list):
  for v in x:scan(v)
scan(data)
checks.append('all evidence origins and boundaries validated: collector evidence files are under verification; runtime evidence points to original run archives; collection entry/index are never evidence references')
checks.append(f'{evcount} evidence references verified: existing files, nonempty locators, {linecount} valid line ranges, {jsoncount} existing JSON fields; no tool index used as run evidence')
summary={'checks':checks,'evidence_origins':origins,'requirements':Counter(r['status'] for r in data['requirement_checks']),'stages':Counter((a['stage'],a['status']) for a in data['stage_attempts']),'waits':[(w['stage'],len(w['waits']),w['coverage'],max(s['upper_bound_seconds'] for s in w['waits'])) for w in data['ab_cd_wait_traces']],'summary':data['summary']}
summary['stages']={k[0]+'/'+k[1]:v for k,v in summary['stages'].items()}
(V/('structural-validation.log' if structural_only else 'validation.log')).write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='summary'},ensure_ascii=False,indent=2))
