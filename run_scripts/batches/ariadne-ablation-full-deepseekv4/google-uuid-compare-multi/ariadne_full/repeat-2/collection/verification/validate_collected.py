import json,pathlib,re,datetime,collections,hashlib,functools
import jsonschema
from summary_utils import compute_summary, duration_seconds
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1];I=json.load(open(B/'collection/collect-input.json'));C=json.load(open(I['output_file']));schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'));scoring=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
errors=[]
for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(C):errors.append(str(list(e.path))+': '+e.message)
assert not errors,errors
refs=[]
def walk(x):
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=set(x):refs.append(x)
  for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(C)
checked=set()
@functools.lru_cache(None)
def line_count(p):return len(p.read_text().splitlines())
@functools.lru_cache(None)
def json_file(p):return json.load(open(p))
for e in refs:
 k=(e['path'],e['locator'])
 if k in checked:continue
 checked.add(k);p=B/e['path'];loc=e['locator'];assert p.exists(),e;assert loc,e
 assert not (e['origin']=='run' and e['path']=='collection/tool-events.json'),e
 if p.is_dir():assert loc.startswith('entire directory'),e;continue
 if loc.startswith('L'):
  m=re.match(r'L(\d+)(?:-L?(\d+))?',loc);assert m,e
  n=line_count(p);assert 1<=int(m[1])<=int(m[2] or m[1])<=n,e
 elif loc.startswith('$'):
  x=json_file(p);parts=re.findall(r'\.([A-Za-z0-9_]+)|\[(\d+)\]|\["([^"]+)"\]',loc)
  for a,b,c in parts:x=x[int(b)] if b else x[a or c]
 else:assert loc=='entire file',e
ids=[a['attempt_id'] for a in C['stage_attempts']];assert len(set(ids))==len(ids)
assert len(C['messages'])==9 and [m['message_order'] for m in C['messages']]==list(range(1,10))
assert [d['delivery_id'] for d in C['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']};assert expected=={(q['delivery_id'],q['requirement_id']) for q in C['requirement_checks']}
lookup={a['attempt_id']:a for a in C['stage_attempts']};deliveries={d['delivery_id']:d for d in C['deliveries']};tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def diff(s,e):return duration_seconds(s,e)
for d in C['deliveries']:
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 assert d['cutoff_at']==(C['run']['ended_at'] if d['delivery_id']=='final-release' else C['messages'][next(x['message_orders'][0] for x in scoring['deliveries'] if x['delivery_id']==d['delivery_id'])-1]['turn_ended_at'])
 if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
 for ref in d['stage_refs']:
  assert ref['attempt_id'] in lookup
  if ref['use']=='current':assert lookup[ref['attempt_id']]['delivery_id']==d['delivery_id']
for a in C['stage_attempts']:
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
 if a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(C['run']['ended_at'])
 if a['delivery_id']:
  d=deliveries[a['delivery_id']];assert dt(d['window_opened_at'])<=dt(a['submitted_at'])<=dt(d['cutoff_at'])
for w in C['ab_cd_wait_traces']:
 assert lookup[w['attempt_id']]['task_id']==w['task_id']
 for e in w['waits']:
  if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:assert e['lower_bound_seconds']<=e['upper_bound_seconds']
for q in C['requirement_checks']:assert q['source_snapshot']==deliveries[q['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
assert len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage'])
s=C['summary'];assert s['wall_time_seconds']==diff(C['run']['started_at'],C['run']['ended_at'])
assert s['message_response_seconds']==[{'message_order':m['message_order'],'seconds':diff(m['sent_at'],m['responded_at'])} for m in C['messages']]
assert s['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':diff(d['started_at'],d['finished_at'])} for d in C['deliveries']]
assert s['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':diff(a['started_at'],a['finished_at'])} for a in C['stage_attempts']]
assert s['total_tokens']==sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in C['model_usage'])
assert s==compute_summary(C), 'One or more summary fields differ from the full-precision recomputation'
usage_audit=json.load(open(V/'usage-audit.json'))
assert s['token_usage_complete']==(all(x['matches_session_total'] for x in usage_audit) and len(usage_audit)==len(I['sessions'])-1)
report={'schema_valid':True,'evidence_references':len(refs),'unique_locators_checked':len(checked),'messages':len(C['messages']),'deliveries':len(C['deliveries']),'requirement_checks':len(C['requirement_checks']),'stage_attempts':len(C['stage_attempts']),'unique_platform_tasks':len(tasks),'time_and_id_associations_valid':True,'summary_recomputed':True,'artifact_sha256':hashlib.sha256(pathlib.Path(I['output_file']).read_bytes()).hexdigest(),'limitations_count':len(C['limitations'])}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
