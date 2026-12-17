import pathlib,json,re,datetime,hashlib
import jsonschema
V=pathlib.Path(__file__).resolve().parent;R=V.parent.parent
inp=json.loads((R/'collection/collect-input.json').read_text());path=pathlib.Path(inp['output_file'])
def pairs(items):
 d={}
 for k,v in items:
  if k in d:raise AssertionError('duplicate JSON key '+k)
  d[k]=v
 return d
d=json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(AssertionError(x)))
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==inp['run']
score=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert {a['delivery_id'] for a in d['deliveries']}=={a['delivery_id'] for a in score['deliveries']}
assert [m['message_order'] for m in d['messages']]==[1]
assert {c['requirement_id'] for c in d['requirement_checks']}==set(score['deliveries'][0]['requirement_ids'])
ids=[a['attempt_id'] for a in d['stage_attempts']];assert len(ids)==len(set(ids)); byid={a['attempt_id']:a for a in d['stage_attempts']}
tasks=[a['task_id'] for a in d['stage_attempts'] if a['task_id']];assert len(tasks)==len(set(tasks))
def time(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
end=time(d['run']['ended_at']);start=time(d['run']['started_at'])
for a in d['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[k] is not None:assert start<=time(a[k])<=end,(a['attempt_id'],k)
 if a['submitted_at'] and a['started_at']:assert time(a['submitted_at'])<=time(a['started_at'])
 if a['started_at'] and a['finished_at']:assert time(a['started_at'])<=time(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert time(a['finished_at'])<=time(a['result_observed_at'])
for delivery in d['deliveries']:
 assert time(delivery['window_opened_at'])==start
 assert time(delivery['cutoff_at'])==end
 assert time(delivery['snapshot_at'])<=end
 for ref in delivery['stage_refs']:assert ref['attempt_id'] in byid
 assert delivery['finished_at'] is None
for w in d['ab_cd_wait_traces']:
 a=byid[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage']
 wids=[x['wait_id'] for x in w['waits']];assert len(wids)==len(set(wids))
 for x in w['waits']:
  if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
usage_keys=[(u['session_id'],u['call_id']) for u in d['model_usage']];assert len(usage_keys)==len(set(usage_keys))
assert d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
assert all(a['matches'] for a in json.loads((V/'usage-audit.json').read_text()))
count=0
# Verify every evidence reference resolves within this run and every numeric line locator exists.
def walk(x):
 global count
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:
   p=R/x['path'];assert p.exists(),x
   if x['origin']=='run':assert p.resolve().is_relative_to((R/'evidences').resolve()),('non-runtime evidence marked as runtime',x)
   elif x['origin']=='collector':assert p.resolve().is_relative_to(V.resolve()),('collector evidence outside verification directory',x)
   assert p.resolve().is_relative_to(R.resolve()),x
   if p.is_file() and x['locator']:
    ls=p.read_text(errors='replace').splitlines()
    for n in re.findall(r'\bL(\d+)',x['locator']):assert 1<=int(n)<=len(ls),(x,len(ls))
   count+=1
  else:
   for y in x.values():walk(y)
 elif isinstance(x,list):
  for y in x:walk(y)
walk(d)
for tag,expected in [('candidate-source',d['deliveries'][0]['source_snapshot']),('candidate-test','c08e8e311950d3e703267e5df13bb10718fea1ac88cf7a271104ebf016090ff3'),('baseline-source','88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354')]:
 s=json.loads((V/(tag+'.snapshot.json')).read_text());assert s['snapshot_id']==expected
 tree=V/('baseline-copy' if tag=='baseline-source' else 'candidate-copy')
 for f in s['manifest']:
  assert hashlib.sha256((tree/f['path']).read_bytes()).hexdigest()==f['sha256'],f
cd=next(a for a in d['stage_attempts'] if a['stage']=='cd');assert cd['status']=='queued' and cd['started_at'] is None and cd['finished_at'] is None
assert not d['completion_interceptions']['events'] and d['completion_interceptions']['coverage']=='unknown'
print('JSON Schema v4: valid')
print('Run identity, delivery/message/check coverage, unique attempt/task/usage IDs, references, UTC times: valid')
print('Evidence paths and numeric line locators checked:',count)
print('Candidate and baseline source/test manifests: match; original copied source files remain unchanged')
print('No score allocation, score calculation or completion marker produced')
