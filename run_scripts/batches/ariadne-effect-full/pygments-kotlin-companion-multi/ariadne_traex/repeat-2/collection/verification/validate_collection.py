import json,hashlib,collections
from pathlib import Path
from datetime import datetime
import jsonschema
B=Path('../..').resolve();I=json.load(open(B/'collection/collect-input.json'));S=json.load(open(B/'case_snapshot/evaluation/scoring.json'));C=json.load(open(I['output_file']));R=json.load(open('tool_index.json'));SV=json.load(open('snapshot_verification.json'));UA=json.load(open('usage_audit.json'));A=next((B/'evidences/ariadne/sessions').iterdir());E=[json.loads(l) for l in (A/'events.jsonl').open()];U=[json.loads(l) for l in (A/'model_usage/usage.jsonl').open()]
errors=[]
def check(condition,text):
 if not condition:errors.append(text)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'));se=list(jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(C));check(not se,'schema errors: '+str([(list(e.path),e.message) for e in se]))
check(C['run']==I['run'],'run metadata differs');check([m['message_order'] for m in C['messages']]==list(range(1,10)),'messages missing')
raw=json.load(open(B/'evidences/messages.json'))
for m,r in zip(C['messages'],raw):
 for k in ['sent_at','received_at','responded_at','turn_ended_at']:check(m[k]==r[k],'message '+str(m['message_order'])+' '+k+' differs')
D={d['delivery_id']:d for d in C['deliveries']};AT={a['attempt_id']:a for a in C['stage_attempts']};check(len(AT)==len(C['stage_attempts']),'duplicate attempt')
check(set(D)=={d['delivery_id'] for d in S['deliveries']},'delivery mismatch')
for d in C['deliveries']:
 check(dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(I['run']['ended_at']),'delivery window')
 check(d['finished_at'] is None or dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at']),'delivery proof time')
 check(dt(d['snapshot_at'])<=dt(d['cutoff_at']),'snapshot after cutoff')
 for r in d['stage_refs']:
  check(r['attempt_id'] in AT,'missing stage ref')
  if r['use']=='current':check(AT[r['attempt_id']]['delivery_id']==d['delivery_id'],'current attribution mismatch')
for a in C['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:check(a[k] is None or dt(a[k])<=dt(I['run']['ended_at']),a['attempt_id']+' after cutoff')
 if a['submitted_at'] and a['started_at']:check(dt(a['submitted_at'])<=dt(a['started_at']),'start before submission')
 if a['started_at'] and a['finished_at']:check(dt(a['started_at'])<=dt(a['finished_at']),'finish before start')
 if a['finished_at'] and a['result_observed_at']:check(dt(a['finished_at'])<=dt(a['result_observed_at']),'observed before actual terminal')
 if a['delivery_id']:
  d=D[a['delivery_id']];check(a['result_observed_at'] is None or dt(a['result_observed_at'])<=dt(d['cutoff_at']),'cross delivery observation')
  if a['stage'] not in ['ab.baseline_compile','requirement_analysis']:check(a['source_snapshot']==d['source_snapshot'],'source mismatch')
req={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']};check({(c['delivery_id'],c['requirement_id']) for c in C['requirement_checks']}==req,'requirements missing')
for c in C['requirement_checks']:check(c['source_snapshot']==D[c['delivery_id']]['source_snapshot'],'requirement source mismatch')
check(len({a['task_id'] for a in C['stage_attempts'] if a['task_id']})==6,'platform tasks not unique')
for trace in C['ab_cd_wait_traces']:
 check(trace['attempt_id'] in AT,'wait attempt missing');a=AT[trace['attempt_id']];check(a['task_id']==trace['task_id'] and a['stage']==trace['stage'],'wait association')
 for w in trace['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'invalid wait bounds')
# Every evidence path is real and belongs to this run.
paths=set()
runtime_roots=[(B/source['path']).resolve() for source in I['sources']]
verification_root=Path(I['verification_dir']).resolve()
def walk(x):
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=set(x):
   p=Path(x['path']);check(not p.is_absolute(),'absolute evidence path');check((B/p).exists(),'missing evidence '+str(p));check((B/p).resolve().is_relative_to(B),'outside run evidence');paths.add(str(p))
   resolved=(B/p).resolve()
   if x['origin']=='run':check(any(resolved==root or resolved.is_relative_to(root) for root in runtime_roots),'non-runtime evidence marked as runtime: '+str(resolved))
   if x['origin']=='collector':check(resolved.is_relative_to(verification_root),'collector evidence outside verification_dir: '+str(resolved))
  for v in x.values():walk(v)
 elif isinstance(x,list):
  for v in x:walk(v)
walk(C)
check([e['seq'] for e in E]==list(range(1,5223)),'root event coverage incomplete');check(sum(e['type']=='turn.received' for e in E)==9,'root turn count')
check(all('end' in r for r in R),'unpaired archived tool responses')
maxes={}
for u in U:
 sid=u['agent_session_id']
 if sid not in maxes or u['usage']['input_tokens']>maxes[sid]['input_tokens']:maxes[sid]=u['usage']
check(len(maxes)==146,'usage sessions incomplete');check(all(r['parsed']==maxes[r['session_id']] for r in UA['session_comparison']),'per-call totals vs final cumulative mismatch');check(not UA['delta_last_mismatches'],'per-call delta mismatch');check(len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage']),'usage duplicates')
check(C['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in C['model_usage']),'token sum mismatch')
expected_sessions={s['session_id'] for s in I['sessions'] if '/trae/' in s['path']};check(expected_sessions==set(maxes),'entry session coverage mismatch')
# Verify read-only archives still have the original manifests used for independent validation.
excluded={'.git','.coverage','.pytest_cache','__pycache__','artifacts','.ariadne','.trae','.codex','.claude'}
for r in SV['records']:
 p=B/r['original_path'];man={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file() and not any(x in excluded for x in f.relative_to(p).parts) and f.suffix!='.pyc'}
 check(man==r['manifest'],'original snapshot content changed')
check(D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot'],'T8/T9 mismatch')
print('schema_errors:',len(se));print('run:',C['run']['run_id']);print('messages:',len(C['messages']),'deliveries:',len(D),'attempts:',len(AT),'requirement_checks:',len(C['requirement_checks']));print('evidence_paths:',len(paths));print('evidence_origin_checks: runtime paths under declared sources; collector paths under verification_dir');print('paired_tools:',len(R));print('usage_calls:',len(C['model_usage']),'usage_sessions:',len(maxes));print('checks_errors:',len(errors))
for e in errors:print('ERROR:',e)
assert not errors
print('Validation passed. No score or completion marker was generated.')
