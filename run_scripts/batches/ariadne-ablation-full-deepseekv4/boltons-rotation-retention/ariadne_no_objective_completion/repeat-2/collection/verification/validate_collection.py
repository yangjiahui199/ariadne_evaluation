import json,re,datetime,collections
from pathlib import Path
from jsonschema import Draft202012Validator,FormatChecker
ROOT=Path(__file__).resolve().parents[2];V=ROOT/'collection/verification'
def read(p):return json.loads((ROOT/p).read_text())
def unique(pairs):
 d={}
 for k,v in pairs:
  assert k not in d,('duplicate key',k);d[k]=v
 return d
x=json.loads((V/'candidate.json').read_text(),object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=read('case_snapshot/evaluation/collected.schema.json')
Draft202012Validator(schema,format_checker=FormatChecker()).validate(x)
nav=read('collection/tool-events.json')['records'];aud=read('collection/verification/extraction-audit.json')
raw={};sessions=set()
for p in (ROOT/'evidences/trae/sessions').rglob('*.jsonl'):
 rows=[json.loads(l) for l in p.read_text().splitlines()];sid=next(a['payload']['id'] for a in rows if a['type']=='session_meta');sessions.add(sid)
 for n,a in enumerate(rows,1):
  if a.get('payload',{}).get('type')=='function_call':
   pl=a['payload'];turn=pl.get('internal_chat_message_metadata_passthrough',{}).get('turn_id');raw[(sid,turn,pl['call_id'])]=(str(p.relative_to(ROOT)),n)
indexed={(r['session_id'],r['turn_id'],r['call_id']) for r in nav}
assert set(raw)==indexed and len(raw)==len(nav)==598
assert sessions==set(aud['known_sessions'])==set(aud['linked_sessions'])
actual=read('collection/collect-input.json');assert x['run']==actual['run']
assert {a['message_order'] for a in x['messages']}=={a['order'] for a in read('case_snapshot/case.json')['messages']}
sc=read('case_snapshot/evaluation/scoring.json');assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in sc['deliveries']}
assert {(q['delivery_id'],q['requirement_id']) for q in x['requirement_checks']}=={(d['delivery_id'],rid) for d in sc['deliveries'] for rid in d['requirement_ids']}
aids={a['attempt_id'] for a in x['stage_attempts']};assert len(aids)==len(x['stage_attempts'])
assert all(r['attempt_id'] in aids for d in x['deliveries'] for r in d['stage_refs'])
assert len([a['task_id'] for a in x['stage_attempts'] if a['task_id']])==len({a['task_id'] for a in x['stage_attempts'] if a['task_id']})==6
assert {a['attempt_id'] for a in x['summary']['stage_attempt_elapsed_seconds']}==aids
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert all(a['deduplicated_last_usage_matches_total'] for a in aud['token_sessions'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert all(q['source_snapshot']==x['deliveries'][0]['source_snapshot'] for q in x['requirement_checks'])
refs=[]
def walk(v):
 if isinstance(v,dict):
  if set(v)=={'path','locator','origin','note'}:refs.append(v)
  for value in v.values():walk(value)
 elif isinstance(v,list):
  for value in v:walk(value)
walk(x)
for e in refs:
 p=ROOT/e['path'];assert p.is_file(),e
 assert e['locator'] is not None and e['path']!='collection/tool-events.json'
 for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
  n=len(p.read_text().splitlines());lo=int(m[1]);hi=int(m[2] or m[1]);assert 1<=lo<=hi<=n,(e,n)
 if e['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()),e
 if e['origin']=='run':assert not p.resolve().is_relative_to((ROOT/'collection').resolve()),e
for a in x['stage_attempts']:
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert a[key]<=x['run']['ended_at'],(a['attempt_id'],key)
 if a['started_at'] and a['finished_at']:assert a['started_at']<=a['finished_at']
for t in x['ab_cd_wait_traces']:
 a=next(z for z in x['stage_attempts'] if z['attempt_id']==t['attempt_id']);assert a['task_id']==t['task_id'] and a['stage']==t['stage']
 assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert x['completion_interceptions']['coverage']=='not_applicable' and x['completion_interceptions']['events']==[]
log={'schema':'valid','run_matches_input':True,'planned_messages':len(x['messages']),'declared_deliveries':len(x['deliveries']),'requirement_checks':len(x['requirement_checks']),'stage_attempts':len(aids),'unique_platform_tasks':6,'raw_tool_calls_with_matching_navigation':len(raw),'evidence_references_checked':len(refs),'token_sessions_covered':len(sessions),'unique_model_usage_calls':len(x['model_usage']),'completion_coverage':x['completion_interceptions']['coverage'],'original_evidence_not_modified':'all collector writes limited to verification_dir'}
(V/'validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(log,ensure_ascii=False))
