import json
from pathlib import Path
from datetime import datetime
import jsonschema
V=Path.cwd();R=V.parent.parent
inp=json.load(open(V.parent/'collect-input.json'))
def no_duplicates(pairs):
 result={}
 for k,v in pairs:
  assert k not in result,('duplicate JSON key',k)
  result[k]=v
 return result
x=json.load(open(inp['output_file']),object_pairs_hook=no_duplicates,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==inp['run']
scoring=json.load(open(R/'case_snapshot/evaluation/scoring.json'))
assert [m['message_order'] for m in x['messages']]==list(range(1,10))
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in scoring['deliveries']}
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']}==expected
A={a['attempt_id']:a for a in x['stage_attempts']};D={d['delivery_id']:d for d in x['deliveries']}
assert len(A)==len(x['stage_attempts']);assert len(D)==len(x['deliveries'])
assert len({a['task_id'] for a in A.values() if a['task_id']})==len([a for a in A.values() if a['task_id']])
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
parse=lambda t:datetime.fromisoformat(t.replace('Z','+00:00'))
for m in x['messages']:
 for k in ['sent_at','received_at','responded_at','turn_ended_at']:
  if m[k]:assert parse(x['run']['started_at'])<=parse(m[k])<=parse(x['run']['ended_at'])
for old,new in zip(x['messages'],x['messages'][1:]):assert parse(old['turn_ended_at'])<=parse(new['received_at'])
for d in x['deliveries']:
 assert parse(d['window_opened_at'])<=parse(d['snapshot_at'])<=parse(d['cutoff_at'])<=parse(x['run']['ended_at'])
 if d['finished_at']:assert parse(d['window_opened_at'])<=parse(d['finished_at'])<=parse(d['cutoff_at'])
 for ref in d['stage_refs']:
  a=A[ref['attempt_id']]
  assert ref['use']=='current' and ref['reused_at'] is None and a['delivery_id']==d['delivery_id']
for a in A.values():
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[k]:assert parse(x['run']['started_at'])<=parse(a[k])<=parse(x['run']['ended_at']),(a['attempt_id'],k)
 if a['started_at'] and a['finished_at']:assert parse(a['started_at'])<=parse(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert parse(a['finished_at'])<=parse(a['result_observed_at'])
 if a['delivery_id']:
  d=D[a['delivery_id']]
  for k in ['submitted_at','started_at','finished_at','result_observed_at']:
   if a[k]:assert parse(d['window_opened_at'])<=parse(a[k])<=parse(d['cutoff_at']),(a['attempt_id'],k,'delivery window')
for c in x['requirement_checks']:assert c['source_snapshot']==D[c['delivery_id']]['source_snapshot']
assert D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot']
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
paths=set();evidence_count=0
def walk(o):
 global evidence_count
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'}:
   path=Path(o['path']);full=path if path.is_absolute() else R/path
   assert full.exists(),('missing evidence path',o['path'])
   if o['origin']=='collector':assert full.resolve().is_relative_to(V.resolve()),('collector evidence outside verification',o['path'])
   if o['origin']=='run':
    runtime_roots=[R/s['path'] for s in inp['sources']]+[Path(inp['workspace'])]
    assert any(full.resolve().is_relative_to(root.resolve()) for root in runtime_roots),('non-runtime evidence marked as runtime',o['path'])
   paths.add(o['path']);evidence_count+=1
   if o['path'].endswith('.jsonl') and o['locator'] and o['locator'].startswith('line '):
    n=int(o['locator'].split(';')[0].split()[1]);assert 1<=n<=sum(1 for _ in full.open())
  for v in o.values():walk(v)
 elif isinstance(o,list):
  for v in o:walk(v)
walk(x)
print('PASS: JSON syntax, unique keys, schema v4 and date-time formats.')
print('PASS: run identity, all messages/deliveries/checks, unique attempt/task/usage IDs.')
print('PASS: actual cutoff windows, sequential dispatch, stage references and source bindings.')
print('PASS:',evidence_count,'evidence references;',len(paths),'existing paths; collector evidence confined to verification.')
print('PASS: token total and T8/T9 source consistency; no scores or completion marker written.')
