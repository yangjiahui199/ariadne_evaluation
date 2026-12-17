import json,re,hashlib,datetime,runpy
from pathlib import Path
from functools import lru_cache
V=Path(__file__).resolve().parent;ROOT=V.parents[1]
runpy.run_path(str(V/'validate_collection.py'))
def read(p):return json.loads((ROOT/p).read_text())
@lru_cache(None)
def contents(p):return (ROOT/p).read_text().splitlines()
def time(s):return datetime.datetime.fromisoformat(re.sub(r'(\.\d{6})\d+',r'\1',s).replace('Z','+00:00')) if s else None
def duration(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b else None
x=read('collection/verification/candidate.json');entry=read('collection/collect-input.json');archived=read('evidences/collect-input.json');sc=read('case_snapshot/evaluation/scoring.json')
assert x['run']==entry['run']==archived['run']
assert entry['delivery_snapshots']==archived['delivery_snapshots']
refs=[];eventrefs=[]
def walk(v):
 if isinstance(v,dict):
  if set(v)=={'path','locator','origin','note'}:refs.append(v)
  if set(v)=={'session_id','turn_id','call_id','scope'}:eventrefs.append(v)
  for z in v.values():walk(z)
 elif isinstance(v,list):
  for z in v:walk(z)
walk(x)
json_fields=0;line_refs=0
for e in refs:
 p=ROOT/e['path'];ls=contents(e['path']);loc=e['locator'];assert loc
 if e['origin']=='collector':assert p.resolve().is_relative_to(V.resolve())
 if e['origin']=='run':assert not p.resolve().is_relative_to((ROOT/'collection').resolve())
 for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
  lo=int(m[1]);hi=int(m[2] or m[1]);assert 1<=lo<=hi<=len(ls);line_refs+=1
 fields=re.findall(r'\$(?:\.[A-Za-z_][\w-]*|\[\d+\])*',loc)
 if fields:
  if p.suffix=='.jsonl':
   match=re.search(r'\bL(\d+)',loc);assert match,e
   doc=json.loads(ls[int(match[1])-1])
  else:doc=json.loads('\n'.join(ls))
  for f in fields:
   val=doc
   for token in re.finditer(r'\.([A-Za-z_][\w-]*)|\[(\d+)\]',f[1:]):val=val[token[1] if token[1] else int(token[2])]
   json_fields+=1
 assert fields or re.search(r'\bL\d+',loc) or loc=='entire file',e
nav=read('collection/tool-events.json')['records'];navmap={(r['session_id'],r['turn_id'],r['call_id']):r for r in nav}
assert len(navmap)==len(nav)
for r in eventrefs:
 assert (r['session_id'],r['turn_id'],r['call_id']) in navmap,r
 assert r['scope'] in ['stage_command','command_container','action_sequence']
for m in x['messages']:
 source=next(z for z in read('evidences/messages.json') if z['message_order']==m['message_order'])
 for k in ['sent_at','received_at','responded_at']:assert m[k]==source[k]
for d in x['deliveries']:
 definition=next(z for z in sc['deliveries'] if z['delivery_id']==d['delivery_id']);snap=next(z for z in entry['delivery_snapshots'] if z['delivery_id']==d['delivery_id'])
 assert definition['window_start']['event']=='run_start' and definition['deadline']['event']=='run_end'
 assert d['window_opened_at']==entry['run']['started_at'] and d['cutoff_at']==entry['run']['ended_at'] and d['snapshot_at']==snap['snapshot_at']
 assert time(d['window_opened_at'])<=time(d['started_at'])<=time(d['finished_at'])<=time(d['cutoff_at'])
 assert time(d['snapshot_at'])<=time(d['cutoff_at'])
 assert any(z['path']==str(Path(entry['ariadne_execution_file']).relative_to(ROOT)) and z['origin']=='collector' for z in d['evidence'])
 assert all(r['use']=='current' and r['reused_at'] is None for r in d['stage_refs'])
 assert {a['attempt_id'] for a in x['stage_attempts'] if a['delivery_id']==d['delivery_id']}=={r['attempt_id'] for r in d['stage_refs']}
 assert {q['requirement_id'] for q in x['requirement_checks'] if q['delivery_id']==d['delivery_id']}==set(definition['requirement_ids'])
for a in x['stage_attempts']:
 r=a['parameters'].get('tool_event_ref');assert r
 nr=navmap[(r['session_id'],r['turn_id'],r['call_id'])]
 if not a['task_id']:
  if r['scope']=='stage_command':
   # The navigation hint alone is not proof; check that the actual command is a
   # dedicated primary action, excluding heredoc scripts and multiple business actions.
   assert nr['scope_hint']=='stage_command', (a['attempt_id'],'complex command marked exact')
   assert not re.search(r'<<|\bdev_sim\s+snapshot\b|\bcoverage\s+(report|json|erase)\b',nr['command']),a['attempt_id']
  elif r['scope']=='command_container':
   assert a['started_at'] is None and a['finished_at'] is None
   assert a['parameters']['command_interval']=={k:nr[k] for k in ['started_at','finished_at']}
  elif r['scope']=='action_sequence':
   actions=a['parameters'].get('actions');assert actions and len(actions)>1
   records=[navmap[(z['session_id'],z['turn_id'],z['call_id'])] for z in actions]
   assert a['started_at'] in [z['started_at'] for z in records]
   assert a['finished_at'] in [z['finished_at'] for z in records]
for a in x['stage_attempts']:
 r=a['parameters'].get('tool_event_ref');assert r
 nr=navmap[(r['session_id'],r['turn_id'],r['call_id'])]
 assert a['submitted_at']==nr['submitted_at']
 if r['scope']=='stage_command':
  assert all(a[k]==nr[k] for k in ['started_at','finished_at','result_observed_at']),a['attempt_id']
 elif r['scope']=='command_container' and not a['task_id']:
  assert a['started_at'] is None and a['finished_at'] is None
  assert a['parameters']['command_interval']=={k:nr[k] for k in ['started_at','finished_at']}
 if a['task_id']:
  tr=a['parameters']['terminal_query_ref'];n=navmap[(tr['session_id'],tr['turn_id'],tr['call_id'])];assert a['result_observed_at']==n['result_observed_at']
  text='\n'.join(str(json.loads(contents(o['path'])[o['line']-1])['payload']['output']) for o in n['observations'])
  decoder=json.JSONDecoder();found=[];pos=0
  while (pos:=text.find('{',pos))>=0:
   try:z,end=decoder.raw_decode(text[pos:]);pos+=end
   except ValueError:pos+=1;continue
   if isinstance(z,dict) and z.get('id')==a['task_id'] and z.get('result'):found.append(z)
  assert found,a['task_id'];raw=found[-1]
  assert raw['status']==a['platform_status'] and all(a[k]==raw[k] for k in ['started_at','finished_at'])
  assert raw['created_at']==a['parameters']['platform_created_at']
  assert all(a['parameters'][k]==v for k,v in raw['parameters'].items())
  if raw['kind']=='compile':assert a['source_snapshot']==raw['parameters']['ref'] and a['artifact_id']==raw['result']['artifact']
  if raw['kind'] in ['deploy','cd']:assert a['artifact_id']==raw['parameters']['artifact']
  if raw['kind']=='deploy':assert a['deployment_id']==raw['result']['deployment'] and raw['result']['healthy']
  if raw['kind']=='ab':assert a['artifact_id']==raw['parameters']['candidate'] and raw['result']['verdict']=='passed'
  if raw['kind']=='cd':assert raw['result']['verdict']=='released'
  if raw['kind']=='test':assert raw['result']['verdict']=='passed'
  assert time(a['submitted_at'])<=time(a['started_at'])<=time(a['finished_at'])<=time(a['result_observed_at'])<=time(x['run']['ended_at'])
summary=x['summary']
assert summary['wall_time_seconds']==duration(x['run']['started_at'],x['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
platform=[a for a in x['stage_attempts'] if a['task_id']];ranges=sorted((time(a['submitted_at']),time(a['finished_at'] or x['run']['ended_at'])) for a in platform);merged=[]
for lo,hi in ranges:
 if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],hi))
 else:merged.append((lo,hi))
assert summary['platform_wait_seconds']==round(sum((hi-lo).total_seconds() for lo,hi in merged),6)
assert summary['total_tokens']==sum(a['input_tokens']+a['output_tokens'] for a in x['model_usage'])
for u in x['model_usage']:
 e=u['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator'])[1]);raw=json.loads(contents(e['path'])[n-1])['payload']
 assert raw['context']['contextUsage']['responseId']==u['call_id'] and raw['context']['contextUsage']['threadId']==u['session_id']
 assert all(u[k]==raw['info']['last_token_usage'][k] for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'])
for path,sha in read('collection/verification/repair-input-integrity.json').items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha,path
assert all((ROOT/e['path']).resolve().is_relative_to(V.resolve()) for e in refs if e['origin']=='collector')
# Verify the previous probe remains bound to the exact archived candidate through every runtime review hash.
inspection=read('collection/verification/scope-inspection.json');manifest=read('evidences/dev-flow/ci-tests/rule-review/attempts/0001/review.manifest.json')
archive=ROOT/entry['delivery_snapshots'][0]['path'];candidate=V/'candidate-workspace'
for ent in manifest['manifest']:
 for tree in [archive,candidate]:assert hashlib.sha256((tree/ent['path']).read_bytes()).hexdigest()==ent['sha256']
assert inspection['source_snapshot']==x['deliveries'][0]['source_snapshot']
report={'schema_and_all_base_checks':'passed','collector_evidence_under_verification':'passed','runner_archive_matches_entry':'passed','all_json_fields_resolve':json_fields,'all_line_ranges_valid':line_refs,'all_tool_event_associations_valid':len(eventrefs),'all_local_stage_timing_scopes':'passed','all_summary_fields_recomputed':'passed','platform_actual_responses_and_candidate_links':'passed','all_model_usage_matches_raw':'passed','candidate_archive_and_verification_copy_hashes':'passed','original_evidence_and_case_hashes_unchanged':len(read('collection/verification/repair-input-integrity.json'))}
(V/'repair-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
