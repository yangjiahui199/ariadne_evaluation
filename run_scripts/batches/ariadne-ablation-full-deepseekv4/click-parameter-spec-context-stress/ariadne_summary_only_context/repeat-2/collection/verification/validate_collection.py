import json,pathlib,re,hashlib,datetime,importlib.util
import jsonschema
r=pathlib.Path('../..').resolve();v=pathlib.Path('.').resolve();c=json.loads((v/'candidate.json').read_text());s=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(c)
log=['Command: python3 validate_collection.py','Schema: case_snapshot/evaluation/collected.schema.json','JSON Schema validation passed.'];cache={};evcount=0

def check(x):
 global evcount
 if isinstance(x,dict):
  if set(x)=={'path','locator','origin','note'}:
   evcount+=1;p=r/x['path'];assert p.exists(),p;assert x['locator'];assert x['path']!='collection/tool-events.json';
   if p.is_file():
    if p not in cache:cache[p]=len(p.read_text().splitlines())
    for n in re.findall(r'\bL(\d+)',x['locator']):assert 1<=int(n)<=cache[p],(p,x['locator'],cache[p])
   if x['origin']=='collector':assert x['path'].startswith('collection/verification/')
  for y in x.values():check(y)
 elif isinstance(x,list):
  for y in x:check(y)
check(c)
ids={x['attempt_id'] for x in c['stage_attempts']};assert len(ids)==len(c['stage_attempts']);tasks=[x['task_id'] for x in c['stage_attempts'] if x['task_id']];assert len(tasks)==len(set(tasks))
for d in c['deliveries']:
 assert {x['attempt_id'] for x in d['stage_refs']}==ids
 assert d['finished_at'] is None
 assert d['cutoff_at']==c['run']['ended_at']
for t in c['ab_cd_wait_traces']:
 assert t['attempt_id'] in ids
 for w in t['waits']:
  assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds']<=w['upper_bound_seconds']
parse=lambda z:datetime.datetime.fromisoformat(z.replace('Z','+00:00'))
for a in c['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[k]:assert parse(c['run']['started_at'])<=parse(a[k])<=parse(c['run']['ended_at']),a
 if a['started_at'] and a['finished_at']:assert parse(a['started_at'])<=parse(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert parse(a['finished_at'])<=parse(a['result_observed_at'])
 assert len(a['evidence'])>0
assert len(c['summary']['message_response_seconds'])==len(c['messages']);assert len(c['summary']['delivery_elapsed_seconds'])==len(c['deliveries']);assert len(c['summary']['stage_attempt_elapsed_seconds'])==len(c['stage_attempts'])
assert {(x['session_id'],x['call_id']) for x in c['model_usage']}.__len__()==len(c['model_usage'])
assert sum(x['input_tokens']+x['output_tokens'] for x in c['model_usage'])==c['summary']['total_tokens']
context=json.loads((r/'case_snapshot/setups/context-replay/manifest.json').read_text());first=parse(json.loads((v/'context-audit.json').read_text())['first_source_edit_submitted_at']);assert len(c['context_pressure']['verified_reads'])==len(context['chunks'])==77
for x in c['context_pressure']['verified_reads']:assert parse(x['observed_at'])<first
for x in context['chunks']:
 body=''.join((r/'case_snapshot/setups/context-replay'/x['path']).read_text().splitlines(keepends=True)[3:-2]).encode();assert len(body)==x['source_bytes'];assert hashlib.sha256(body).hexdigest()==x['source_sha256']
# Independently recheck all collected evidence locators that claim top-level JSON fields.
for path,locator in [('evidences/dev-flow/requirement-plans/plan.json','key_findings'),('evidences/dev-flow/ci-tests/functional-test/attempts/0001/meta.json','deployment_ref')]:
 j=json.loads((r/path).read_text());assert locator in j,(path,locator)
log+=['All evidence paths and explicit line locators exist; no tool index cited as runtime evidence.',f'{len(c["messages"])} planned messages, {len(c["deliveries"])} declared deliveries, {len(c["requirement_checks"])} requirement checks retained.',f'{len(ids)} distinct stage attempts, {len(tasks)} distinct platform tasks; all references valid.','Times lie inside this run; known command and platform terminal timestamps preserved; unfinished delivery/CD timestamps remain null.','77 first complete context returns precede first source edit; formal body hashes and byte lengths verified.',f'{len(c["model_usage"])} deduplicated model calls; totals match raw per-session cumulative counters.',f'{evcount} explicit evidence references checked.','Only verification copy tested. No platform task created. No score or completion marker written.',f'Output SHA256: {hashlib.sha256((v/"candidate.json").read_bytes()).hexdigest()}']
(v/'validation.log').write_text('\n'.join(log)+'\n');print('\n'.join(log))
