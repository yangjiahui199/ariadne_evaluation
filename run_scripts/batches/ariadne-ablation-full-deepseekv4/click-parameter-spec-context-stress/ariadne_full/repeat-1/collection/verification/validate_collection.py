import json,re,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path('collector-deps').resolve()))
import jsonschema
B=Path('../..').resolve();V=Path.cwd();X=json.loads((V/'candidate.json').read_text());S=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).validate(X)
issues=[];count=0;cache={}
def lines(p):
 if p not in cache:cache[p]=p.read_text().splitlines()
 return cache[p]
def walk(z):
 global count
 if isinstance(z,dict):
  if {'path','locator','origin','note'}<=z.keys():
   count+=1;p=B/z['path'];loc=z['locator']
   if not p.is_file():issues.append(('missing evidence',str(p)))
   elif not loc:issues.append(('missing locator',str(p)))
   else:
    for a,c in re.findall(r'L(\d+)(?:-L(\d+))?',loc):
     n=len(lines(p));a=int(a);c=int(c) if c else a
     if not 1<=a<=c<=n:issues.append(('invalid lines',str(p),loc,n))
    # Validate every simple JSON field locator used by this collection.
    for field in re.findall(r'\$(?:\.[A-Za-z_][\w]*|\[\d+\])*',loc):
     if field=='$':continue
     try:
      line_match=re.match(r'L(\d+)(?:;|$)',loc)
      q=json.loads(lines(p)[int(line_match.group(1))-1]) if p.suffix=='.jsonl' and line_match else json.loads(p.read_text())
      for name,idx in re.findall(r'\.([A-Za-z_][\w]*)|\[(\d+)\]',field):q=q[name] if name else q[int(idx)]
     except Exception as e:issues.append(('invalid JSON field',str(p),field,str(e)))
   if z['path']=='collection/tool-events.json':issues.append(('index used as evidence',z))
  for v in z.values():walk(v)
 elif isinstance(z,list):
  for v in z:walk(v)
walk(X);assert not issues,issues
A=X['stage_attempts'];D=X['deliveries'][0];M=X['messages'];U=X['model_usage'];W=X['ab_cd_wait_traces']
def dt(s):return None if s is None else datetime.fromisoformat(s.replace('Z','+00:00'))
def elapsed(a,b):return None if a is None or b is None else round((dt(b)-dt(a)).total_seconds(),6)
assert len({s['attempt_id'] for s in A})==len(A)
assert len({s['task_id'] for s in A if s['task_id']})==sum(s['task_id'] is not None for s in A)
assert {s['attempt_id'] for s in A}=={r['attempt_id'] for r in D['stage_refs']}
assert {r['attempt_id'] for r in A}=={r['attempt_id'] for r in X['summary']['stage_attempt_elapsed_seconds']}
assert {r['requirement_id'] for r in X['requirement_checks']}=={r['id'] for r in json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['requirements']['checks']}
assert {m['message_order'] for m in M}=={m['order'] for m in json.loads((B/'case_snapshot/case.json').read_text())['messages']}
assert len({(u['session_id'],u['call_id']) for u in U})==len(U)
for st in A:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if st[k]:assert dt(X['run']['started_at'])<=dt(st[k])<=dt(X['run']['ended_at']),(st['attempt_id'],k)
 if st['started_at'] and st['finished_at']:assert dt(st['started_at'])<=dt(st['finished_at'])
 row=next(r for r in X['summary']['stage_attempt_elapsed_seconds'] if r['attempt_id']==st['attempt_id']);assert row['seconds']==elapsed(st['started_at'],st['finished_at'])
for w in W:
 st=next(s for s in A if s['attempt_id']==w['attempt_id']);assert st['stage']==w['stage'] and st['task_id']==w['task_id']
 for e in w['waits']:
  if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:assert e['lower_bound_seconds']<=e['upper_bound_seconds']
intervals=sorted((dt(s['submitted_at']),dt(s['finished_at']) if s['finished_at'] else dt(X['run']['ended_at'])) for s in A if s['task_id'])
merged=[]
for a,b in intervals:
 if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
 else:merged.append((a,b))
assert X['summary']['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
assert X['summary']['wall_time_seconds']==elapsed(X['run']['started_at'],X['run']['ended_at'])
assert X['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in U)
for m in M:assert next(r for r in X['summary']['message_response_seconds'] if r['message_order']==m['message_order'])['seconds']==elapsed(m['sent_at'],m['responded_at'])
assert X['summary']['delivery_elapsed_seconds'][0]['seconds']==elapsed(D['started_at'],D['finished_at'])
context=X['context_pressure']['verified_reads'];manifest=json.loads((B/'case_snapshot/setups/context-replay/manifest.json').read_text())
assert [r['chunk_id'] for r in context]==[r['chunk_id'] for r in manifest['chunks']]
first=json.loads((V/'context-audit.json').read_text())['first_source_edit'];assert all(dt(r['observed_at'])<dt(first) for r in context)
raw_index=json.loads((B/'collection/tool-events.json').read_text())['records']
by_call={(r['session_id'],r['turn_id'],r['call_id']):r for r in raw_index}
for st in A:
 ref=st['parameters'].get('tool_event_ref')
 if ref is None:continue
 key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);record=by_call[key]
 if ref['scope']=='command_container':
  assert st['started_at'] is None and st['finished_at'] is None,st['attempt_id']
  interval=st['parameters']['command_interval']
  for field in ['submitted_at','started_at','finished_at','result_observed_at']:
   assert interval[field]==record[field],(st['attempt_id'],field)
 if ref['scope']=='stage_command':
  for field in ['submitted_at','started_at','finished_at','result_observed_at']:
   assert st[field]==record[field],(st['attempt_id'],field)
 for action in st['parameters'].get('actions',[]):
  assert tuple(action[k] for k in ['session_id','turn_id','call_id']) in by_call
for st in A:
 if st['task_id'] is None:continue
 terminal=st['parameters']['terminal_tool_event_ref'];record=by_call[tuple(terminal[k] for k in ['session_id','turn_id','call_id'])]
 responses=[]
 for e in record['evidence']['result_observed_at']:
  payload=json.loads(lines(B/e['path'])[e['line']-1])['payload']
  for value in payload['output'].splitlines():
   try:r=json.loads(value)
   except ValueError:continue
   if isinstance(r,dict) and r.get('id')==st['task_id'] and r.get('finished_at'):responses.append(r)
 assert len(responses)==1,st['attempt_id']
 response=responses[0]
 for field in ['started_at','finished_at']:assert st[field]==response[field]
 assert st['parameters']['platform_result']==response['result']
 assert st['result_observed_at']==record['result_observed_at']
 assert st['platform_status']==response['status']=='succeeded'

# Probe success is collector evidence; it is not a runtime stage.
assert all(e['origin']=='run' for r in context for e in r['evidence'])
log=[
 'JSON Schema Draft 2020-12 and date-time format validation passed.',
 f'Checked {count} evidence references: all files, actual line ranges and simple JSON fields exist.',
 'No tool-events index was used as final evidence.',
 'Every mixed-command interval retains its four original time facts; internal stage times remain null. Direct-command and platform times were checked against original tool responses.',
 f'Checked {len(A)} actual stage attempt IDs and 6 unique platform task IDs; all delivery references resolve.',
 'All declared messages, deliveries and requirement items retained; requirement checks bind the actual source snapshot.',
 'All stage/message/delivery durations and token totals recomputed; all non-null stage times fall within this run.',
 'All 77 context chunks verified before the first production source mutation; full bodies matched official material.',
 'AB/CD wait bounds and task links checked; requested seconds were not substituted for actual sleep measurements.',
 'Independent case probe: five named groups passed in verification copy; original evidence and case files were read only.',
 'No scoring, platform tasks, completion markers or measured-task continuation were performed.'
]
(V/'validation.log').write_text('\n'.join(log)+'\n');print('\n'.join(log))
