import json,re,sys,datetime,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];V=R/'collection/verification'
sys.path.insert(0,str(V/'collector-deps'));import jsonschema

def pairs(kvs):
 d={}
 for k,v in kvs:
  assert k not in d,('duplicate JSON key',k)
  d[k]=v
 return d

def decode(text):return json.loads(text,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def read(p):return decode((R/p).read_text())
I=read('collection/collect-input.json');P=Path(I['output_file']);c=decode(P.read_text());before=decode(P.read_text());M=read('evidences/messages.json');S=read('case_snapshot/evaluation/scoring.json');H=read('collection/verification/snapshot-audit.json');A=read('collection/verification/ariadne-execution.json');index=read('collection/tool-events.json')
fixes=[]
def walk(o,loc='$'):
 if isinstance(o,dict):
  if {'path','locator','origin','note'}<=set(o):yield loc,o
  for k,v in o.items():yield from walk(v,loc+'.'+k)
 elif isinstance(o,list):
  for n,v in enumerate(o):yield from walk(v,f'{loc}[{n}]')
for loc,e in walk(c):
 if (R/e['path']).resolve()==(R/'collection/collect-input.json').resolve():
  match=re.fullmatch(r'\$.delivery_snapshots\[(\d+)\]',e['locator']);assert match,(loc,e)
  archive=I['delivery_snapshots'][int(match[1])];delivery=archive['delivery_id'];assert H[delivery]['archive_path']==archive['path'] and H[delivery]['snapshot_at']==archive['snapshot_at']
  fixes.append(loc)
  e['path']='collection/verification/snapshot-audit.json'
  e['locator']='$['+json.dumps(delivery)+'].archive_path; $['+json.dumps(delivery)+'].snapshot_at'
  e['origin']='collector'
  e['note']='Collector snapshot audit records the original runner archive path and snapshot time; candidate bytes and message timestamps remain supported by original evidence.'
assert len(fixes)==7,fixes
# Correct the producer without regenerating acceptance results or stage attempts.
p=V/'build_collection.py';text=p.read_text()
old="ev('collection/collect-input.json',f'$.delivery_snapshots[{k}]','Collection entry locating runner-recorded delivery archive and snapshot time','collector')"
new="ev('collection/verification/snapshot-audit.json','$['+json.dumps(d['delivery_id'])+'].archive_path; $['+json.dumps(d['delivery_id'])+'].snapshot_at','Collector audit of original runner delivery archive and snapshot time','collector')"
assert old in text or new in text;p.write_text(text.replace(old,new))
jsonschema.Draft202012Validator(read('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(c)
# Resolve every file, line/range and JSON field; keep navigation indexes separate from runtime evidence.
cache={};readonly={};counts={'all':0,'run':0,'collector':0}
def file(p):
 p=(R/p).resolve();assert p.is_relative_to(R.resolve()),('outside run',p);assert p.is_file(),p
 if p not in cache:
  raw=p.read_bytes();cache[p]=raw.decode();
  if not p.is_relative_to(V.resolve()):readonly[p]=hashlib.sha256(raw).hexdigest()
 return p,cache[p]
def field(o,path):
 assert path.startswith('$'),path
 tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"\\]*)"\]|\[\?\(@\.([A-Za-z_][A-Za-z_0-9]*)==(\d+)\)\]',path[1:])
 reconstructed=''
 for key,num,quoted,fkey,fnum in tokens:
  if key:assert isinstance(o,dict) and key in o,(path,key);o=o[key];reconstructed+='.'+key
  elif num:assert isinstance(o,list) and int(num)<len(o),(path,num);o=o[int(num)];reconstructed+='['+num+']'
  elif quoted:assert isinstance(o,dict) and quoted in o,(path,quoted);o=o[quoted];reconstructed+='["'+quoted+'"]'
  else:
   assert isinstance(o,list);o=[v for v in o if isinstance(v,dict) and v.get(fkey)==int(fnum)];assert o,(path,'empty filter');reconstructed+='[?(@.'+fkey+'=='+fnum+')]'
 assert reconstructed==path[1:],('unparsed locator',path,reconstructed)
 return o
for loc,e in walk(c):
 p,txt=file(e['path']);counts['all']+=1;counts[e['origin']]+=1
 rel=p.relative_to(R)
 if e['origin']=='run':assert rel.parts[0]=='evidences' or rel==Path('result.json'),('non-runtime evidence marked runtime',loc,e)
 else:assert p.is_relative_to(Path(I['verification_dir']).resolve()),('independent evidence outside verification',loc,e)
 locator=e['locator'];assert locator,loc
 if locator=='entire file':continue
 for part in locator.split(';'):
  part=part.strip()
  if part.startswith('L'):
   match=re.fullmatch(r'L(\d+)(?:-L?(\d+))?',part);assert match,(loc,part);n=int(match[1]);end=int(match[2] or n);lines=txt.splitlines();assert 1<=n<=end<=len(lines),(loc,part,len(lines))
  elif part.startswith('$'):
   if locator.startswith('L'):
    o=decode(txt.splitlines()[int(re.match(r'L(\d+)',locator)[1])-1])
   else:o=decode(txt)
   field(o,part)
  elif part.startswith('seq='):
   assert locator.startswith('L');o=decode(txt.splitlines()[int(re.match(r'L(\d+)',locator)[1])-1]);assert o.get('seq')==int(part[4:]),(loc,part)
  else:raise AssertionError(('unknown locator syntax',loc,part))
# Complete identity, membership, window, source-snapshot and reference checks.
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def elapsed(start,end):return round((dt(end)-dt(start)).total_seconds(),6) if start and end else None
assert c['run']==I['run']
assert [m['message_order'] for m in c['messages']]==list(range(1,10))
for m,orig in zip(c['messages'],M):
 for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==orig[k],(m['message_order'],k)
for prev,nxt in zip(c['messages'],c['messages'][1:]):assert dt(prev['turn_ended_at'])<=dt(nxt['sent_at'])
assert [d['delivery_id'] for d in c['deliveries']]==[d['delivery_id'] for d in S['deliveries']]
ds={d['delivery_id']:d for d in c['deliveries']};attempts={a['attempt_id']:a for a in c['stage_attempts']};assert len(attempts)==len(c['stage_attempts'])
assert len({a['task_id'] for a in c['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in c['stage_attempts'])
for d,s,archive in zip(c['deliveries'],S['deliveries'],I['delivery_snapshots']):
 order=s['message_orders'][0];assert d['window_opened_at']==M[order-1]['received_at'];assert d['cutoff_at']==(I['run']['ended_at'] if s['deadline']['event']=='run_end' else M[order-1]['turn_ended_at']);assert d['snapshot_at']==archive['snapshot_at'];assert dt(d['snapshot_at'])<=dt(d['cutoff_at']);assert d['source_snapshot']==H[d['delivery_id']]['source_snapshot']
 assert any((R/e['path']).resolve()==Path(I['ariadne_execution_file']).resolve() and e['origin']=='collector' for e in d['evidence'])
 assert len({ref['attempt_id'] for ref in d['stage_refs']})==len(d['stage_refs'])
 for ref in d['stage_refs']:
  assert ref['attempt_id'] in attempts
  if ref['use']=='current':assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
 if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
expected={(d['delivery_id'],q) for d in S['deliveries'] for q in d['requirement_ids']};actual={(q['delivery_id'],q['requirement_id']) for q in c['requirement_checks']};assert expected==actual and len(actual)==len(c['requirement_checks'])
for q in c['requirement_checks']:assert q['source_snapshot']==ds[q['delivery_id']]['source_snapshot']
for d,h in H.items():
 hashes=[]
 for entry in h['entries']:
  src=R/h['archive_path']/entry['path'];copy=R/h['copy_path']/entry['path'];digest=hashlib.sha256(src.read_bytes()).hexdigest();assert digest==entry['sha256']==hashlib.sha256(copy.read_bytes()).hexdigest();hashes.append(entry)
 sid='collector-source-sha256:'+hashlib.sha256(json.dumps(hashes,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();assert sid==h['source_snapshot']
assert ds['candidate-audit']['source_snapshot']==ds['final-release']['source_snapshot']
# Tool references resolve to original session/turn/call; observed business times exist in raw returns.
ix={(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
for a in c['stage_attempts']:
 if a['delivery_id']:assert a['delivery_id'] in ds
 for t in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[t]:assert a[t].endswith('Z') and dt(a[t])<=dt(c['run']['ended_at'])
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 refs=a['parameters'].get('action_tool_refs',[])
 if a['parameters'].get('tool_event_ref'):refs=refs+[a['parameters']['tool_event_ref']]
 for ref in refs:
  key=tuple(ref[k] for k in ['session_id','turn_id','call_id']);assert key in ix,(a['attempt_id'],key)
 if a['result_observed_at']:
  found=False
  for e in a['evidence']:
   match=re.fullmatch(r'L(\d+)',e['locator'] or '')
   if e['origin']=='run' and e['path'].endswith('.jsonl') and match:
    _,txt=file(e['path']);b=decode(txt.splitlines()[int(match[1])-1]);p=b.get('payload',{})
    if b.get('timestamp')==a['result_observed_at'] and p.get('type')=='function_call_output':found=True
  assert found,('observed time lacks raw return',a['attempt_id'])
 assert a['source_snapshot'] is None or a['source_snapshot'] in {v['source_snapshot'] for v in H.values()}
create=read('evidences/dev-flow/ci-tests/compile/attempts/0001/create.json');compile=attempts[create['id']];assert compile['submitted_at']==create['created_at'] and compile['started_at']==create['started_at'] and compile['finished_at']==create['finished_at'];assert compile['parameters']['ref']==create['parameters']['ref'] and compile['platform_status']=='queued'
# Re-check ablation accepted calls and valid raw terminal responses.
assert c['completion_interceptions']['coverage']=='not_applicable' and c['completion_interceptions']['events']==[]
clis=[decode(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()];commands=[decode(l) for l in (R/'evidences/commands.jsonl').read_text().splitlines()]
assert len(clis)==10 and read('evidences/ablation.json')['objective_runtime_enabled'] is False
for cli in clis:
 assert cli['accepted'] is True and '--no-objective-runtime' in cli['argv'];assert any(cmd.get('argv')==cli['argv'] for cmd in commands);stdout=read(cli['stdout_path']);res=stdout if cli['command']=='start' else stdout['result'];assert res['session_id']==cli['session_id'];assert res['status'] in ['idle','success','failed']
# Usage values are actual per-call records; no duplicate scopes; all summary rows recomputed.
keys=set()
for u in c['model_usage']:
 key=(u['session_id'],u['call_id']);assert key not in keys;keys.add(key);e=u['evidence'][0];_,txt=file(e['path']);ln=int(re.match(r'L(\d+)',e['locator'])[1]);raw=decode(txt.splitlines()[ln-1])['payload'];assert raw['session_id']==u['session_id'];assert raw['turn_id']+':'+raw['response_id']==u['call_id']
 for f in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:assert u[f]==raw['usage'].get(f)
summary={'wall_time_seconds':elapsed(c['run']['started_at'],c['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in c['messages']],'delivery_elapsed_seconds':[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in c['deliveries']],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in c['stage_attempts']],'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage']) or None,'token_usage_complete':False}
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or c['run']['ended_at'])) for a in c['stage_attempts'] if a['task_id'] and a['submitted_at']);merged=[]
for start,end in intervals:
 if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
 else:merged.append((start,end))
summary['platform_wait_seconds']=round(sum((end-start).total_seconds() for start,end in merged),6);assert c['summary']==summary
# Only evidence provenance/description changed; confirm all original input/evidence files remain identical.
for original,h in readonly.items():assert hashlib.sha256(original.read_bytes()).hexdigest()==h,('readonly input changed',original)
for loc,e in walk(before):
 if e['path']=='collection/collect-input.json':
  n=int(re.fullmatch(r'\$.delivery_snapshots\[(\d+)\]',e['locator'])[1]);delivery=I['delivery_snapshots'][n]['delivery_id']
  e['path']='collection/verification/snapshot-audit.json';e['locator']='$['+json.dumps(delivery)+'].archive_path; $['+json.dumps(delivery)+'].snapshot_at';e['origin']='collector'
  e['note']='Collector snapshot audit records the original runner archive path and snapshot time; candidate bytes and message timestamps remain supported by original evidence.'
assert c==before
P.write_text(json.dumps(c,ensure_ascii=False,indent=2,allow_nan=False)+'\n');written=decode(P.read_text());assert written==c;jsonschema.Draft202012Validator(read('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(written)
report={'repair_attempt':2,'replaced_entry_evidence_refs':fixes,'schema_valid':True,'evidence_reference_count':counts,'all_locators_resolved':True,'identities_windows_snapshots_and_refs_valid':True,'raw_tool_and_usage_associations_valid':True,'summary_recomputed_and_matched':True,'readonly_files_unchanged':True,'messages':len(c['messages']),'deliveries':len(c['deliveries']),'stage_attempts':len(c['stage_attempts']),'requirement_checks':len(c['requirement_checks']),'output_file':str(P.relative_to(R))}
(V/'repair-2-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
