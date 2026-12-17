import json,pathlib,re,datetime,collections,hashlib
import jsonschema
R=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((R/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);pairs=[]
def no_dups(xs):
 d={}
 for k,v in xs:
  if k in d:raise ValueError('Duplicate JSON key: '+k)
  d[k]=v
 return d
C=json.loads(P.read_text(),object_pairs_hook=no_dups);S=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text());jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).validate(C)
assert C['run']==I['run'];d=C['deliveries'][0];assert d['delivery_id']==I['run']['case_id'];assert d['cutoff_at']==I['run']['ended_at'];assert d['window_opened_at']==I['run']['started_at'];assert d['snapshot_at']==I['delivery_snapshots'][0]['snapshot_at']
scoring=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text());declared=scoring['deliveries'][0];assert {x['requirement_id'] for x in C['requirement_checks']}==set(declared['requirement_ids']);assert len(C['requirement_checks'])==len(declared['requirement_ids']);assert all(x['source_snapshot']==d['source_snapshot'] for x in C['requirement_checks'])
aset={a['attempt_id']:a for a in C['stage_attempts']};assert len(aset)==len(C['stage_attempts']);assert len({a['task_id'] for a in aset.values() if a['task_id']})==sum(bool(a['task_id']) for a in aset.values());assert all(x['attempt_id'] in aset for x in d['stage_refs']);assert all(x['use']=='current' and x['reused_at'] is None for x in d['stage_refs'])
assert set(declared['required_stages'])<=set(a['stage'] for a in aset.values());assert all(any(a['stage']==st and a['status']=='passed' for a in aset.values()) for st in declared['required_stages'])
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00'))
for a in aset.values():
 for key in ['submitted_at','started_at','finished_at','result_observed_at']:
  if a[key]:assert dt(C['run']['started_at'])<=dt(a[key])<=dt(C['run']['ended_at'])
 if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
 if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for t in C['ab_cd_wait_traces']:
 a=aset[t['attempt_id']];assert t['task_id']==a['task_id'] and t['stage']==a['stage'];assert len(t['waits'])==len({w['wait_id'] for w in t['waits']})
 for w in t['waits']:
  assert w['started_at'] is None and w['finished_at'] is None;assert w['lower_bound_seconds']<=w['upper_bound_seconds'];assert w['execution_status']=='completed'
usage=C['model_usage'];assert len(usage)==len({(u['session_id'],u['call_id']) for u in usage});assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage)
# Every evidence path must point to an existing file under this run. Check line locators as well.
refs=[]
file_cache={}
def walk(o):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'}:
   p=R/o['path'];assert p.is_file(),('missing evidence file',str(p));assert p.resolve().is_relative_to(R),('external evidence',str(p));refs.append(o)
   resolved=p.resolve()
   if o['origin']=='run':
    runtime_roots=[(R/src['path']).resolve() for src in I['sources']]+[pathlib.Path(I['workspace']).resolve()]
    assert any(resolved.is_relative_to(root) for root in runtime_roots),('non-runtime evidence marked as runtime',str(p))
   elif o['origin']=='collector':
    assert resolved.is_relative_to(V),('collector evidence outside verification_dir',str(p))
   if p not in file_cache:file_cache[p]=p.read_text()
   for n in re.findall(r'\bL(\d+)',o['locator'] or ''):assert 1<=int(n)<=len(file_cache[p].splitlines()),('bad line',o)
   if p.suffix=='.json' and o['locator'] and '$' in o['locator']:
    obj=json.loads(file_cache[p])
    for loc in o['locator'].split(';'):
     loc=loc.strip()
     if not loc.startswith('$'):continue
     at=obj
     for match in re.finditer(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"]+)"\]',loc[1:]):
      key=match.group(1) or match.group(3)
      at=at[key] if key is not None else at[int(match.group(2))]

  else:
   for v in o.values():walk(v)
 elif isinstance(o,list):
  for v in o:walk(v)
walk(C)
# Check per-call coverage against each raw session's final canonical totals, not the cumulative wrapper aggregates.
known=collections.defaultdict(lambda:[0,0]);last={};records=0
for p in sorted((R/'evidences/trae/sessions').rglob('*.jsonl')):
 for line in p.read_text().splitlines():
  o=json.loads(line);a=o.get('payload',{})
  if o['type']=='token_usage_record':
   u=a['usage'];s=a['session_id'];known[s][0]+=u['input_tokens'];known[s][1]+=u['output_tokens'];last[s]=[a['thread_token_usage']['input_tokens'],a['thread_token_usage']['output_tokens']];records+=1
assert all(known[s]==last[s] for s in known),(known,last)
# Verify collector tests did not alter the copied protected fixture.
assert (V/'candidate-copy/ci-fixtures/coverage.out').is_dir();assert hashlib.sha256((V/'candidate-copy/ci-fixtures/coverage.out/retained.txt').read_bytes()).hexdigest()=='bba6a7d9bd7ed22b32651f79dbf54494b19dfbe38a4280bb954fb04a3ae35594'
report={'schema_valid':True,'run_metadata_matches_input':True,'delivery_window_matches_declared_events':True,'requirement_records':len(C['requirement_checks']),'stage_attempts':len(aset),'unique_platform_tasks':sum(bool(a['task_id']) for a in aset.values()),'evidence_references_checked':len(refs),'all_evidence_paths_and_line_locators_exist':True,'all_evidence_origins_match_allowed_source_roots':True,'model_calls':records,'per_session_call_usage_matches_final_thread_totals':True,'verification_fixture_unchanged':True,'output_sha256':hashlib.sha256(P.read_bytes()).hexdigest()}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
