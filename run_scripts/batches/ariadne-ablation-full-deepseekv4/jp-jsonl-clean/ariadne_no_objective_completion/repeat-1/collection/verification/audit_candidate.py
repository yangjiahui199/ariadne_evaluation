import pathlib,json,re,datetime,collections,hashlib
import jsonschema
V=pathlib.Path.cwd();B=V.parent.parent

def no_duplicates(pairs):
 result={}
 for k,v in pairs:
  assert k not in result,('duplicate JSON key',k)
  result[k]=v
 return result

def read(p):return json.loads(p.read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
I=read(B/'collection/collect-input.json');C=read(pathlib.Path(I['output_file']));S=read(B/'case_snapshot/evaluation/scoring.json');CASE=read(B/'case_snapshot/case.json');SCHEMA=read(B/'case_snapshot/evaluation/collected.schema.json');INDEX=read(pathlib.Path(I['tool_events_file']));X=read(pathlib.Path(I['ariadne_execution_file']));REPORT={}
jsonschema.Draft202012Validator(SCHEMA,format_checker=jsonschema.FormatChecker()).validate(C)
REPORT['schema_and_json']='passed'
assert C['run']==I['run'];assert X['run_id']==I['run']['run_id'];assert len(C['messages'])==len(CASE['messages'])
M={m['message_order']:m for m in C['messages']};rawmsg={m['message_order']:m for m in read(pathlib.Path(I['messages_file']))}
assert set(M)=={m['order'] for m in CASE['messages']}
for order,m in M.items():
 for field in ['sent_at','received_at','responded_at']:assert m[field]==rawmsg.get(order,{}).get(field),(order,field)
REPORT['run_and_messages']='passed'
metadata=read(V/'input-metadata.json');assert metadata['run']==I['run'];assert metadata['delivery_snapshots']==I['delivery_snapshots'];assert metadata['source_input_sha256']==hashlib.sha256((B/metadata['source_input']).read_bytes()).hexdigest()
REPORT['collector_metadata_matches_original_input']='passed'

def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None

START,END=dt(C['run']['started_at']),dt(C['run']['ended_at'])
A={a['attempt_id']:a for a in C['stage_attempts']};assert len(A)==len(C['stage_attempts'])
D={d['delivery_id']:d for d in C['deliveries']};assert len(D)==len(C['deliveries']);assert set(D)=={d['delivery_id'] for d in S['deliveries']}
for ds in S['deliveries']:
 d=D[ds['delivery_id']];assert {r['attempt_id'] for r in d['stage_refs']}<=set(A);assert len({r['attempt_id'] for r in d['stage_refs']})==len(d['stage_refs'])
 if ds['window_start']['event']=='run_start':assert d['window_opened_at']==C['run']['started_at']
 if ds['deadline']['event']=='run_end':assert d['cutoff_at']==C['run']['ended_at']
 actual=next(s for s in I['delivery_snapshots'] if s['delivery_id']==d['delivery_id']);assert d['snapshot_at']==actual['snapshot_at']
 assert any((B/e['path']).resolve()==pathlib.Path(I['ariadne_execution_file']).resolve() and e['origin']=='collector' for e in d['evidence'])
 for ref in d['stage_refs']:
  a=A[ref['attempt_id']]
  if ref['use']=='current':assert a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
 if d['finished_at']:
  assert START<=dt(d['finished_at'])<=dt(d['cutoff_at'])
  for stage in ds['required_stages']:assert any(a['stage']==stage and a['status']=='passed' and a['result_observed_at'] and dt(a['result_observed_at'])<=dt(d['finished_at']) for a in A.values())
R={(r['delivery_id'],r['requirement_id']):r for r in C['requirement_checks']};assert len(R)==len(C['requirement_checks'])
assert set(R)=={(d['delivery_id'],rid) for d in S['deliveries'] for rid in d['requirement_ids']}
for (did,rid),r in R.items():assert r['source_snapshot']==D[did]['source_snapshot']
for a in A.values():
 assert a['delivery_id'] is None or a['delivery_id'] in D
 assert a['message_order'] is None or a['message_order'] in M
 for f in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[f]:assert START<=dt(a[f])<=END,(a['attempt_id'],f,a[f])
 if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
 if a['source_snapshot'] and a['stage']!='ab.baseline_compile':assert a['source_snapshot']==D[a['delivery_id']]['source_snapshot']
tasks={a['task_id']:a for a in A.values() if a['task_id']};assert len(tasks)==sum(a['task_id'] is not None for a in A.values())
REPORT['deliveries_requirements_ids_and_windows']='passed'

# Resolve every evidence path and every referenced line / JSON field. Cache original files.
lines={};docs={};origins=collections.Counter();refcount=0

def getlines(p):
 if p not in lines:lines[p]=p.read_text().splitlines()
 return lines[p]

def getdoc(p):
 if p not in docs:docs[p]=read(p)
 return docs[p]

def walk(o):
 if isinstance(o,dict):
  yield o
  for v in o.values():yield from walk(v)
 elif isinstance(o,list):
  for v in o:yield from walk(v)

def getpath(doc,path):
 assert path.startswith('$'),path
 current=doc;pos=1
 while pos<len(path):
  if path[pos]=='.':
   m=re.match(r'\.([A-Za-z_][A-Za-z_0-9]*)',path[pos:]);assert m,path
   current=current[m.group(1)];pos+=len(m.group())
  elif path[pos]=='[':
   m=re.match(r'\[(\d+)\]',path[pos:]);assert m,path
   current=current[int(m.group(1))];pos+=len(m.group())
  else:raise AssertionError(path)
 return current

for e in walk(C):
 if set(e)!={'path','locator','origin','note'}:continue
 refcount+=1;origins[e['origin']]+=1;rawp=pathlib.Path(e['path']);p=(rawp if rawp.is_absolute() else B/rawp).resolve();assert p.is_file(),e
 assert p.is_relative_to(B),('outside this run',e)
 assert e['locator'] and e['note'];assert p!=pathlib.Path(I['tool_events_file']).resolve(),e
 if e['origin']=='run':assert p.is_relative_to(B/'evidences'),('non-runtime evidence',e)
 else:assert p.is_relative_to(V.resolve()) and p.is_file(),('independent evidence must be a file under verification',e)
 loc=e['locator'];lineids=[int(n) for n in re.findall(r'\bL(\d+)',loc)]
 if lineids:
  ls=getlines(p)
  for n in lineids:assert 1<=n<=len(ls),(e,n,len(ls))
  for x,y in re.findall(r'\bL(\d+)-L(\d+)',loc):assert int(x)<=int(y)
 if '$' in loc:
  doc=json.loads(getlines(p)[lineids[0]-1]) if lineids else getdoc(p)
  for token in re.findall(r'\$[^;\s]*',loc):
   path,sep,value=token.partition('=');pieces=path.split('/');expanded=[pieces[0]]
   if len(pieces)>1:
    prefix=pieces[0].rsplit('.',1)[0]+'.';expanded.extend(prefix+key for key in pieces[1:])
   for field in expanded:
    got=getpath(doc,field)
    if sep:assert str(got)==value,(e,got,value)
 if '; seq=' in loc and lineids:
  match=re.search(r'; seq=(\d+)(?:\.\.(\d+))?',loc)
  if match and not match.group(2):assert json.loads(getlines(p)[lineids[0]-1])['seq']==int(match.group(1)),e
REPORT['all_evidence_paths_origins_lines_and_json_fields']='passed';REPORT['evidence_references']=refcount;REPORT['evidence_origin_counts']=dict(origins)

# Verify every embedded tool reference and local stage time against raw session events.
T={(t['session_id'],t['turn_id'],t['call_id']):t for t in INDEX['records']};assert len(T)==len(INDEX['records'])
CALL={};OUT={};ITEM={}
for sidpath in I['sessions']:
 p=B/sidpath['path']
 if not p.name.endswith('.jsonl'):continue
 sid=sidpath['session_id']
 for o in (json.loads(line) for line in getlines(p.resolve())):
  payload=o.get('payload',{});turn=payload.get('turn_id') or payload.get('internal_chat_message_metadata_passthrough',{}).get('turn_id');typ=payload.get('type');key=(sid,turn,payload.get('call_id'))
  if typ=='function_call':CALL[key]=o
  if typ=='function_call_output':OUT[key]=o
  if typ=='item_completed':ITEM[(sid,turn,payload.get('item',{}).get('id'))]=o
nrefs=0
for obj in walk(C):
 if {'session_id','turn_id','call_id','scope'}<=set(obj):
  key=(obj['session_id'],obj['turn_id'],obj['call_id']);assert key in T and key in CALL,key
  assert obj['scope'] in ['stage_command','command_container','action_sequence'];nrefs+=1

def msiso(value):return datetime.datetime.fromtimestamp(value/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if value is not None else None
for a in A.values():
 params=a['parameters'];ref=params.get('tool_event_ref') or params.get('submission_tool_event_ref');key=(ref['session_id'],ref['turn_id'],ref['call_id']);assert a['submitted_at']==CALL[key]['timestamp']
 if a['task_id']:
  finalref=params['terminal_tool_event_ref'];finalkey=(finalref['session_id'],finalref['turn_id'],finalref['call_id']);assert a['result_observed_at']==OUT[finalkey]['timestamp']
  objs=[]
  for l in OUT[finalkey]['payload']['output'].splitlines():
   try:q=json.loads(l)
   except ValueError:continue
   if isinstance(q,dict) and q.get('id')==a['task_id'] and q.get('result') is not None:objs.append(q)
  assert len(objs)==1;terminal=objs[0]
  assert a['platform_status']==terminal['status'];assert a['started_at']==terminal['started_at'];assert a['finished_at']==terminal['finished_at'];assert params['platform_result']==terminal['result']
 else:
  if ref['scope']=='command_container':assert a['started_at'] is None and a['finished_at'] is None
  else:
   actions=params['actions'];first,last=actions[0],actions[-1];fk=(first['session_id'],first['turn_id'],first['call_id']);lk=(last['session_id'],last['turn_id'],last['call_id']);assert a['started_at']==msiso(ITEM.get(fk,{}).get('payload',{}).get('started_at_ms'));assert a['finished_at']==msiso(ITEM.get(lk,{}).get('payload',{}).get('completed_at_ms'));assert a['result_observed_at']==OUT[lk]['timestamp']
combined=A['build-166'];assert combined['stage']=='local.build_and_bats' and combined['status']=='unknown';assert combined['parameters']['interval_scope']=='whole_combined_command';assert combined['parameters']['component_results']['build']['status']=='passed';assert combined['parameters']['component_results']['bats']['status']=='unknown'
for component in combined['parameters']['component_results'].values():assert component['started_at'] is None and component['finished_at'] is None
REPORT['tool_references_and_original_stage_timestamps']='passed';REPORT['embedded_tool_references']=nrefs

# Wait/task links and finite measured bounds, without substituting query times for sleep times.
waitids=set();wait_count=0
for w in C['ab_cd_wait_traces']:
 a=A[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage'] and w['task_id'] in tasks
 for wait in w['waits']:
  assert wait['wait_id'] not in waitids;waitids.add(wait['wait_id']);wait_count+=1
  if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']
  assert wait['evidence']
assert C['completion_interceptions']['coverage']=='not_applicable' and C['completion_interceptions']['events']==[]
cli=[json.loads(l) for l in getlines((B/'evidences/cli-invocations.jsonl').resolve())];cmd=[json.loads(l) for l in getlines((B/'evidences/commands.jsonl').resolve())];starts=[o for o in cmd if o.get('argv',[])[:2] in [['ariadne','start'],['ariadne','submit']]]
assert len(cli)==len(starts)==2
for entry in starts:assert '--no-objective-runtime' in entry['argv']
for entry in cli:assert '--no-objective-runtime' in entry['argv'] and entry['accepted'] and entry['response_verified']
start=read(B/cli[0]['stdout_path']);end=read(B/cli[1]['stdout_path']);assert start['session_id']==end['result']['session_id']==cli[0]['session_id']==cli[1]['session_id'];assert end['result']['status']=='success'
REPORT['waits_and_completion_ablation']='passed';REPORT['wait_events']=wait_count

# Token rows point to per-call usage; independently recompute every summary element.
keys=set()
for u in C['model_usage']:
 key=(u['session_id'],u['call_id']);assert key not in keys;keys.add(key);assert u['usage_scope']=='call'
 e=u['evidence'][0];ln=int(re.match(r'L(\d+)',e['locator']).group(1));o=json.loads(getlines((B/e['path']).resolve())[ln-1]);p=o['payload'];assert o['type']=='token_usage_record';assert u['call_id']==p['turn_id']+'/'+p['response_id']
 for f in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[f]==p['usage'].get(f)
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or C['run']['ended_at'])) for a in A.values() if a['task_id']);merged=[]
for left,right in intervals:
 if merged and left<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],right))
 else:merged.append((left,right))
expected=dict(wall_time_seconds=elapsed(C['run']['started_at'],C['run']['ended_at']),message_response_seconds=[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in C['messages']],delivery_elapsed_seconds=[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in C['deliveries']],stage_attempt_elapsed_seconds=[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in C['stage_attempts']],platform_wait_seconds=round(sum((right-left).total_seconds() for left,right in merged),6),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage']),token_usage_complete=True)
assert C['summary']==expected
REPORT['usage_deduplication_and_full_summary']='passed';REPORT['model_usage_rows']=len(keys);REPORT['requirements']=dict(collections.Counter(r['status'] for r in R.values()));REPORT['stage_attempts']=len(A);REPORT['platform_tasks']=len(tasks);REPORT['run_id']=C['run']['run_id'];REPORT['candidate_sha256']=hashlib.sha256(pathlib.Path(I['output_file']).read_bytes()).hexdigest()
(V/'repair-3-audit.json').write_text(json.dumps(REPORT,ensure_ascii=False,indent=2)+'\n');print(json.dumps(REPORT,ensure_ascii=False,indent=2))
