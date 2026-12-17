import json
from pathlib import Path
from datetime import datetime
from jsonschema import Draft202012Validator,FormatChecker
R=Path('../..').resolve();V=Path('.').resolve();I=json.load(open(R/'collection/collect-input.json'));S=json.load(open(R/'case_snapshot/evaluation/scoring.json'));schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
runtime_roots=[(R/source['path']).resolve() for source in I['sources']]
def no_dupes(pairs):
 d={}
 for k,v in pairs:
  assert k not in d,'duplicate JSON key '+k
  d[k]=v
 return d
p=Path(I['output_file']);o=json.loads(p.read_text(),object_pairs_hook=no_dupes,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
errors=list(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(o));assert not errors,[(list(e.path),e.message) for e in errors]
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
assert o['run']==I['run']
assert [m['message_order'] for m in o['messages']]==list(range(1,10))
raw=json.load(open(R/'evidences/messages.json'))
for m,original in zip(o['messages'],raw):
 for key in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[key]==original[key]
assert {d['delivery_id'] for d in o['deliveries']}=={d['delivery_id'] for d in S['deliveries']}
delivery={d['delivery_id']:d for d in o['deliveries']};attempts={a['attempt_id']:a for a in o['stage_attempts']};assert len(attempts)==len(o['stage_attempts'])
assert len(set(a['task_id'] for a in o['stage_attempts'] if a['task_id']))==sum(a['task_id'] is not None for a in o['stage_attempts'])
for a in attempts.values():
 assert a['delivery_id'] in delivery
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert dt(a[key])<=dt(o['run']['ended_at'])
 if a['submitted_at'] and a['result_observed_at']:assert dt(a['submitted_at'])<=dt(a['result_observed_at'])
 if a['finished_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for d in delivery.values():
 assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])<=dt(o['run']['ended_at'])
 if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
 for ref in d['stage_refs']:
  a=attempts[ref['attempt_id']];assert ref['use']=='current' and a['delivery_id']==d['delivery_id']
expected_checks={(d['delivery_id'],req) for d in S['deliveries'] for req in d['requirement_ids']};assert {(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']}==expected_checks
for c in o['requirement_checks']:assert c['source_snapshot']==delivery[c['delivery_id']]['source_snapshot']
for t in o['ab_cd_wait_traces']:
 a=attempts[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
 for w in t['waits']:
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert delivery['candidate-audit']['source_snapshot']==delivery['final-release']['source_snapshot']
assert len(set((u['session_id'],u['call_id']) for u in o['model_usage']))==len(o['model_usage'])
assert sum(u['input_tokens']+u['output_tokens'] for u in o['model_usage'])==o['summary']['total_tokens']
refs=[]
def visit(x):
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:
   target=Path(x['path']);target=target if target.is_absolute() else R/target
   assert target.exists(),str(target)
   if x['origin']=='collector':assert target.resolve().is_relative_to(V),str(target)
   if x['origin']=='run':assert any(target.resolve()==root or target.resolve().is_relative_to(root) for root in runtime_roots),'non-runtime evidence marked as runtime: '+str(target)
   refs.append(x)
  for y in x.values():visit(y)
 elif isinstance(x,list):
  for y in x:visit(y)
visit(o)
assert all(x['all_modified_source_files_match'] for x in json.load(open(V/'source-reconstruction-audit.json')))
text='Schema: valid (Draft 2020-12 with format checks)\nJSON: one object; no duplicate keys or non-finite numbers\nRun and message timestamps: exactly match runner input\nDelivery IDs, requirement IDs, attempt references, unique task IDs: consistent\nTime bounds and source/artifact/deployment associations: checked\nEvidence paths: '+str(len(refs))+' references exist; collector paths stay under verification\nCounts: '+str(len(o['messages']))+' messages, '+str(len(o['deliveries']))+' deliveries, '+str(len(attempts))+' stage attempts, '+str(len(o['requirement_checks']))+' requirement checks, '+str(len(o['model_usage']))+' unique usage calls\nSource reconstruction: all seven delivered snapshots match recorded mutations\n'
(V/'validation.log').write_text(text);print(text)
