import json,sys,collections,datetime,re
from pathlib import Path
root=Path.cwd();b=root.parent.parent;sys.path.insert(0,str(root/'validation-deps'));import jsonschema
inp=json.load(open(b/'collection/collect-input.json'));schema=json.load(open(b/'case_snapshot/evaluation/collected.schema.json'));sc=json.load(open(b/'case_snapshot/evaluation/scoring.json'))
def load_unique(p):
 def pairs(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate JSON key: '+k)
   d[k]=v
  return d
 return json.load(open(p),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError('nonfinite: '+s)))
o=load_unique(inp['output_file']);errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(o):errors.append('schema '+str(list(e.path))+': '+e.message)
def check(ok,msg):
 if not ok:errors.append(msg)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
check(o['run']==inp['run'],'run identity/timestamps must match runner input');check(len(o['messages'])==9,'nine message records required');rawm=json.load(open(b/'evidences/messages.json'))
for m,r in zip(o['messages'],rawm):
 for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:check(m[k]==r[k],'message field differs: '+k)
 if m['message_order']>1:check(dt(m['sent_at'])>=dt(o['messages'][m['message_order']-2]['turn_ended_at']),'messages out of runner order')
byid={a['attempt_id']:a for a in o['stage_attempts']};check(len(byid)==len(o['stage_attempts']),'attempt IDs not unique');check(len({a['task_id'] for a in o['stage_attempts'] if a['task_id']})==len([a for a in o['stage_attempts'] if a['task_id']]),'task duplicated as attempts')
defs={d['delivery_id']:d for d in sc['deliveries']};check(set(defs)=={d['delivery_id'] for d in o['deliveries']},'delivery IDs mismatch')
for d in o['deliveries']:
 n=defs[d['delivery_id']]['message_orders'][0];check(d['window_opened_at']==o['messages'][n-1]['received_at'],'delivery window differs');check(d['cutoff_at']==(o['run']['ended_at'] if n==9 else o['messages'][n-1]['turn_ended_at']),'delivery deadline differs')
 for ref in d['stage_refs']:
  check(ref['attempt_id'] in byid,'unknown stage_ref');a=byid[ref['attempt_id']]
  if ref['use']=='current':check(a['delivery_id']==d['delivery_id'],'current reference origin mismatch')
 if d['finished_at']:check(dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at']),'delivery completion outside window')
for a in o['stage_attempts']:
 times=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k] is not None];check(all(dt(s)<=dt(e) for s,e in zip(times,times[1:])),'stage times out of order: '+a['attempt_id']);check(all(dt(t)<=dt(o['run']['ended_at']) for t in times),'stage time past run cutoff')
 if a['delivery_id']:
  d=next(d for d in o['deliveries'] if d['delivery_id']==a['delivery_id']);check(not a['submitted_at'] or dt(a['submitted_at'])>=dt(d['window_opened_at']),'stage started before associated round')
for t in o['ab_cd_wait_traces']:
 check(t['attempt_id'] in byid and byid[t['attempt_id']]['task_id']==t['task_id'],'wait ref mismatch')
 check(len({w['wait_id'] for w in t['waits']})==len(t['waits']),'duplicate waits')
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'invalid wait bounds')
expected={(d['delivery_id'],rid) for d in sc['deliveries'] for rid in d['requirement_ids']};actual={(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']};check(actual==expected and len(actual)==len(o['requirement_checks']),'requirements differ/duplicate')
for c in o['requirement_checks']:check(c['source_snapshot']==next(d for d in o['deliveries'] if d['delivery_id']==c['delivery_id'])['source_snapshot'],'requirement snapshot mismatch')
usage=o['model_usage'];check(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'usage duplicate');check(o['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage),'token total mismatch')
# Recursively verify every evidence reference exists and references this run.
evs=[]
def walk(v):
 if isinstance(v,dict):
  if set(['path','locator','origin','note'])<=v.keys():evs.append(v)
  for z in v.values():walk(z)
 elif isinstance(v,list):
  for z in v:walk(z)
walk(o)
line_counts={}
for e in evs:
 p=b/e['path'];check(not Path(e['path']).is_absolute(),'evidence path must be run-relative');check(p.exists(),'missing evidence: '+e['path']);check(p.resolve().is_relative_to((b/'evidences').resolve()) if e['origin']=='run' else p.resolve().is_relative_to(root.resolve()),'evidence origin mismatch: '+e['path'])
 if p.is_file() and e['locator'] and re.fullmatch(r'line \d+',e['locator']):
  if str(p) not in line_counts:line_counts[str(p)]=sum(1 for l in open(p,errors='replace'))
  check(int(e['locator'].split()[1])<=line_counts[str(p)],'evidence line past EOF')
for n in range(2,9):
 r=json.load(open(root/f'round-{n}-snapshot-check.json'));check(r.get('source_matches_runtime') and r.get('test_matches_runtime'),'snapshot IDs mismatch')
check(all(c['passed'] for c in json.load(open('source-inspection.json'))),'static inspection conflict')
# Record coverage proofs and cross checks without scoring anything.
idx=json.load(open('tool-index.json'));cs=[x for x in idx if x['payload']['type']=='function_call'];os=[x for x in idx if x['payload']['type']=='function_call_output'];sessions=inp['sessions'];node=[];tokens={}
for p in sorted((b/'evidences/dev-flow/code-flow').rglob('events.jsonl')):
 z=[json.loads(l) for l in open(p)];sid=z[0]['thread_id'];u=z[-1].get('usage',{});tokens[sid]=u.get('input_tokens',0)+u.get('output_tokens',0);node.append({'path':str(p.relative_to(b)),'session_id':sid,'node':p.parent.name,'event_count':len(z),'turn_completed':z[-1]['type']=='turn.completed'})
known=collections.defaultdict(int)
for u in usage:known[u['session_id']]+=u['input_tokens']+u['output_tokens']
coverage={'sessions_declared':len(sessions),'sessions_archived':len(list((b/'evidences/trae/sessions').rglob('*.jsonl'))),'node_traces':node,'tool_calls':len(cs),'tool_outputs':len(os),'all_calls_have_one_output':collections.Counter(x['payload']['call_id'] for x in cs)==collections.Counter(x['payload']['call_id'] for x in os),'actual_tools':dict(collections.Counter(x['payload']['name'] for x in cs)),'per_call_usage_count':len(usage),'usage_equals_all_38_node_totals':dict(known)==tokens,'completion_gate_enablement_and_coverage':'unknown','ab_cd_wait_measurement':'Exact sleep timestamps unavailable; paired synchronous shell calls and terminal observations bound each wait.'}
Path('execution-coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2));check(coverage['all_calls_have_one_output'],'tool pair coverage failed');check(coverage['usage_equals_all_38_node_totals'],'usage coverage mismatch')
report={'schema_valid':not any(e.startswith('schema ') for e in errors),'checks_valid':not errors,'errors':errors,'object_file':'collection/verification/candidate.json','counts':{'messages':len(o['messages']),'deliveries':len(o['deliveries']),'stage_attempts':len(o['stage_attempts']),'requirement_checks':len(o['requirement_checks']),'model_usage':len(usage),'explicit_ab_cd_waits':sum(len(t['waits']) for t in o['ab_cd_wait_traces'])},'evidence_references':len(evs),'scoring_performed':False}
Path('validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2));sys.exit(bool(errors))
