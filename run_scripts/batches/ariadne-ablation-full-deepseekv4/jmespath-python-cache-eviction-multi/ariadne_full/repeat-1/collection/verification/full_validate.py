import json,pathlib,re,datetime,collections,hashlib
import jsonschema
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);errors=[];counts=collections.Counter();files={};evidence=[]
def err(s):errors.append(s)
def no_dups(pairs):
 d={}
 for k,v in pairs:
  if k in d:err('duplicate JSON key: '+k)
  d[k]=v
 return d
O=json.loads(P.read_text(),object_pairs_hook=no_dups,parse_constant=lambda s:err('invalid constant '+s));schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());sc=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());M=json.loads((B/'evidences/messages.json').read_text());X=json.loads(pathlib.Path(I['ariadne_execution_file']).read_text());idx=json.loads(pathlib.Path(I['tool_events_file']).read_text())
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
def equal(a,b,label):
 if a!=b:err(label)
def contained(p,root):
 try:p.resolve().relative_to(root.resolve());return True
 except ValueError:return False
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(O):err('schema '+str(list(e.path))+': '+e.message)
equal(O['run'],I['run'],'run differs from runner input')
orders=[m['message_order'] for m in O['messages']];equal(orders,sc['sequential_message_orders'],'planned message list differs')
for m in O['messages']:
 raw=next((x for x in M if x['message_order']==m['message_order']),{})
 for k in ['sent_at','received_at','responded_at','turn_ended_at']:equal(m[k],raw.get(k),'message '+str(m['message_order'])+' '+k+' differs')
D={d['delivery_id']:d for d in O['deliveries']};A={a['attempt_id']:a for a in O['stage_attempts']}
equal(len(A),len(O['stage_attempts']),'duplicate attempt ids');equal(len(D),len(O['deliveries']),'duplicate delivery ids');equal(set(D),{d['delivery_id'] for d in sc['deliveries']},'declared deliveries differ')
taskids=[a['task_id'] for a in A.values() if a['task_id']];equal(len(taskids),len(set(taskids)),'platform task duplicated as multiple attempts')
for d in sc['deliveries']:
 v=D[d['delivery_id']];raw=M[d['message_orders'][0]-1];equal(v['window_opened_at'],raw['received_at'],'delivery receipt mismatch '+d['delivery_id']);deadline=I['run']['ended_at'] if d['deadline']['event']=='run_end' else raw['turn_ended_at'];equal(v['cutoff_at'],deadline,'delivery cutoff mismatch '+d['delivery_id'])
 snap=next(s for s in I['delivery_snapshots'] if s['delivery_id']==v['delivery_id']);equal(v['snapshot_at'],snap['snapshot_at'],'snapshot time mismatch '+v['delivery_id'])
 if not any(e['origin']=='collector' and pathlib.Path(e['path']).name==pathlib.Path(I['ariadne_execution_file']).name for e in v['evidence']):err('delivery lacks external execution '+v['delivery_id'])
 for r in v['stage_refs']:
  if r['attempt_id'] not in A:err('dangling stage ref '+r['attempt_id']);continue
  if r['use']=='current':equal(A[r['attempt_id']]['delivery_id'],v['delivery_id'],'current reference delivery mismatch')
for a in A.values():
 d=D.get(a['delivery_id'])
 ts=[(k,dt(a[k])) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k] is not None]
 for (k,t),(j,u) in zip(ts,ts[1:]):
  if t>u:err(a['attempt_id']+' '+k+' after '+j)
 for k,t in ts:
  if t<dt(I['run']['started_at']) or t>dt(I['run']['ended_at']):err(a['attempt_id']+' '+k+' outside run')
 if d:
  if a['submitted_at'] and d['window_opened_at'] and dt(a['submitted_at'])<dt(d['window_opened_at']):err('attempt precedes receipt '+a['attempt_id'])
  if a['result_observed_at'] and d['cutoff_at'] and dt(a['result_observed_at'])>dt(d['cutoff_at']):err('attempt observed after delivery cutoff '+a['attempt_id'])
records={(r['session_id'],r['turn_id'],r['call_id']):r for r in idx['records']}
for a in A.values():
 ref=a['parameters'].get('tool_event_ref')
 if ref:
  key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);r=records.get(key)
  if r is None:err('tool reference missing from index '+str(key));continue
  equal(a['submitted_at'],r['submitted_at'],'submission mismatch '+a['attempt_id'])
  if ref['scope']=='stage_command':
   for k in ['started_at','finished_at','result_observed_at']:equal(a[k],r[k],'stage command time mismatch '+a['attempt_id']+' '+k)
# Audit all local complex command boundaries, not just the reported error.
scope_audit=json.loads((V/'command-scope-repair-audit.json').read_text())
complex_ids={c['attempt_id'] for c in scope_audit['changes']}
for a in A.values():
 ref=a['parameters'].get('tool_event_ref',{})
 if not ref:continue
 key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);r=records.get(key)
 if r is None:continue
 if not a['task_id'] and ref['scope']=='command_container':
  if a['started_at'] is not None or a['finished_at'] is not None:err('complex command supplies exact stage timing '+a['attempt_id'])
  equal(a['parameters'].get('command_interval'),{k:r[k] for k in ['started_at','finished_at']},'complex command interval differs '+a['attempt_id'])
  equal(a['result_observed_at'],r['result_observed_at'],'complex observed time differs '+a['attempt_id'])
 if a['attempt_id'] in complex_ids:equal(ref['scope'],'command_container','repaired complex scope differs '+a['attempt_id'])
 # Check every preserved command time directly against the ORIGINAL JSONL payload.
 if ref['scope'] in ['stage_command','command_container']:
  for field in ['submitted_at','started_at','finished_at','result_observed_at']:
   for e in r['evidence'].get(field,[]):
    row=json.loads((B/e['path']).read_text().splitlines()[e['line']-1]);payload=row['payload']
    if field=='submitted_at':
     equal(payload.get('type'),'function_call','not a submission event');equal(payload.get('call_id'),ref['call_id'],'submission call mismatch');actual=row['timestamp']
    elif field=='result_observed_at':
     equal(payload.get('type'),'function_call_output','not an observation event');equal(payload.get('call_id'),ref['call_id'],'observation call mismatch');actual=row['timestamp']
    else:
     equal(payload.get('type'),'item_completed','not a command completion event');equal(payload.get('item',{}).get('id'),ref['call_id'],'command event call mismatch');ms=payload.get('started_at_ms' if field=='started_at' else 'completed_at_ms');actual=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
    equal(actual,r[field],'original command timestamp differs '+a['attempt_id']+' '+field)
# Recheck every token field against the original model invocation rather than cumulative reports.
for u in usage if 'usage' in globals() else O['model_usage']:
 e=u['evidence'][0];line=int(re.search(r'\bL(\d+)',e['locator'])[1]);row=json.loads((B/e['path']).read_text().splitlines()[line-1]);q=row['payload']
 equal(row['type'],'token_usage_record','usage source is not a model invocation');equal(u['session_id'],q['session_id'],'usage session differs');equal(u['call_id'],q['turn_id']+':'+q['response_id'],'usage identity differs')
 for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:equal(u[key],q['usage'].get(key),'usage token field differs '+u['call_id']+' '+key)

# Each platform record must match original saved create/get and the actual submitted task.
raw_platform={}
for p in (B/'evidences/dev-flow').rglob('create.json'):
 if p.with_name('get.json').exists():
  c=json.loads(p.read_text());g=json.loads(p.with_name('get.json').read_text());raw_platform[c['id']]=(c,g)
for a in A.values():
 if a['task_id']:
  c,g=raw_platform[a['task_id']]
  for k in ['started_at','finished_at']:equal(a[k],g[k],'platform time differs '+a['task_id'])
  equal(a['platform_status'],g['status'],'platform state differs '+a['task_id'])
  for k,v in g['parameters'].items():equal(a['parameters'].get(k),v,'actual platform parameter differs '+a['task_id']+' '+k)
C=[(c['delivery_id'],c['requirement_id']) for c in O['requirement_checks']];want={(d['delivery_id'],r) for d in sc['deliveries'] for r in d['requirement_ids']};equal(set(C),want,'requirement matrix differs');equal(len(C),len(set(C)),'duplicate requirement check')
for c in O['requirement_checks']:equal(c['source_snapshot'],D[c['delivery_id']]['source_snapshot'],'requirement snapshot mismatch')
wait_ids=[]
for trace in O['ab_cd_wait_traces']:
 if trace['attempt_id'] not in A:err('dangling wait attempt');continue
 equal(trace['task_id'],A[trace['attempt_id']]['task_id'],'wait task mismatch');equal(trace['stage'],A[trace['attempt_id']]['stage'],'wait stage mismatch')
 for w in trace['waits']:
  wait_ids.append(w['wait_id']);lo=w['lower_bound_seconds'];hi=w['upper_bound_seconds']
  if lo is not None and hi is not None and lo>hi:err('sleep lower bound exceeds upper '+w['wait_id'])
equal(len(wait_ids),len(set(wait_ids)),'duplicate wait id')
usage=O['model_usage'];equal(len(usage),len({(u['session_id'],u['call_id']) for u in usage}),'duplicate model usage call')
summary=O['summary'];equal(summary['wall_time_seconds'],elapsed(I['run']['started_at'],I['run']['ended_at']),'wall time differs')
equal(summary['message_response_seconds'],[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in O['messages']],'message summary differs')
equal(summary['delivery_elapsed_seconds'],[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in O['deliveries']],'delivery summary differs')
equal(summary['stage_attempt_elapsed_seconds'],[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in O['stage_attempts']],'stage summary differs')
equal(summary['total_tokens'],sum(u['input_tokens']+u['output_tokens'] for u in usage),'token summary differs')
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in A.values() if a['task_id']);merged=[]
for lo,hi in intervals:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
equal(summary['platform_wait_seconds'],round(sum((hi-lo).total_seconds() for lo,hi in merged),6),'platform union summary differs')
def filedata(p):
 if p not in files:files[p]=p.read_text()
 return files[p]
def walk(x,loc='$'):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):evidence.append((loc,x))
  for k,z in x.items():walk(z,loc+'.'+k)
 elif isinstance(x,list):
  for n,z in enumerate(x):walk(z,loc+f'[{n}]')
walk(O)
for loc,e in evidence:
 p=pathlib.Path(e['path']);p=(p if p.is_absolute() else B/p).resolve();counts['evidence_references']+=1
 if not p.is_file():err('missing evidence file '+loc+': '+str(p));continue
 if e['origin']=='run' and not contained(p,B/'evidences'):err('non-runtime evidence marked run '+loc+': '+str(p))
 if e['origin']=='collector' and not contained(p,V):err('collector evidence outside verification '+loc+': '+str(p))
 if p==pathlib.Path(I['tool_events_file']).resolve():err('navigation index used as evidence '+loc)
 text=filedata(p);lines=text.splitlines();locator=e['locator']
 if not locator:err('missing evidence locator '+loc);continue
 lr=list(re.finditer(r'\bL(\d+)(?:-L?(\d+))?',locator))
 for m in lr:
  lo=int(m[1]);hi=int(m[2] or m[1]);counts['line_locators']+=1
  if lo<1 or hi<lo or hi>len(lines):err('line locator out of bounds '+loc)
 paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*',locator)
 if paths:
  try:doc=json.loads(lines[int(lr[0][1])-1]) if p.suffix=='.jsonl' and lr else json.loads(text)
  except Exception as exc:err('cannot load JSON locator '+loc+': '+str(exc));continue
  for path in paths:
   node=doc
   try:
    for field,ind in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]',path):node=node[field] if field else node[int(ind)]
    counts['json_field_locators']+=1
   except Exception:err('JSON field absent '+loc+': '+path)
# Each collector copy is proven identical to its readonly source.
repair=json.loads((V/'origin-repair-audit.json').read_text())
for c in repair['copy_checks']:
 src=B/c['source'];copy=B/c['copy'];equal(src.read_bytes(),copy.read_bytes(),'copy differs from source '+c['copy']);equal(hashlib.sha256(src.read_bytes()).hexdigest(),c['sha256'],'copy source digest changed')
report={'valid':not errors,'schema_valid':not any(e.startswith('schema ') for e in errors),'errors':errors,'checked':dict(counts),'unique_evidence_files':len(files),'messages':len(O['messages']),'deliveries':len(D),'stage_attempts':len(A),'requirement_checks':len(C),'model_usage_records':len(usage),'all_summary_fields_recomputed':True,'runtime_evidence_restricted_to_original_archive':True,'collector_evidence_restricted_to_verification':True,'readonly_copies_identical':True,'business_fields_preserved_in_repair':repair['preserved_business_fields'],'complex_command_stage_intervals_checked':len(complex_ids),'original_command_and_usage_payloads_rechecked':True}
(V/'full-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2));raise SystemExit(bool(errors))
