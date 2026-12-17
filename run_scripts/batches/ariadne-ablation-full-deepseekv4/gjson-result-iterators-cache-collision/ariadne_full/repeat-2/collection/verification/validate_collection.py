import pathlib,json,re,hashlib,datetime
import jsonschema
from functools import lru_cache
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());P=pathlib.Path(I['output_file']);schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
def pairs(ps):
 d={}
 for k,v in ps:
  assert k not in d,('duplicate key',k);d[k]=v
 return d
x=json.loads(P.read_text(),object_pairs_hook=pairs,parse_constant=lambda c:(_ for _ in ()).throw(ValueError(c)))
jsonschema.Draft202012Validator.check_schema(schema)
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker());errors=list(validator.iter_errors(x));assert not errors,[(list(e.path),e.message) for e in errors]
locators=[]
@lru_cache(maxsize=None)
def source_text(path):
 return path.read_text()
@lru_cache(maxsize=None)
def source_lines(path):
 return source_text(path).splitlines()
def walk(o):
 if isinstance(o,dict):
  if set(o)=={'path','locator','origin','note'}:
   path=pathlib.Path(o['path']);path=(path if path.is_absolute() else B/path).resolve()
   assert path.exists(),o;assert o['locator'],o;assert not (o['origin']=='run' and o['path']=='collection/tool-events.json')
   assert path.is_relative_to(B),o
   if o['origin']=='collector':assert path.is_relative_to(V) and path.is_file() and path!=P.resolve(),o
   else:assert not path.is_relative_to(B/'collection') and not path.is_relative_to(B/'.runtime'),o
   loc=o['locator'];lines=source_lines(path)
   for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
    a=int(m.group(1));b=int(m.group(2) or a);assert 1<=a<=b<=len(lines),(o,len(lines))
   if '$' in loc and not any(z in loc for z in ['session_id=','response_id=','call_id=']):
    if path.suffix!='.jsonl':
     data=json.loads(source_text(path))
     for m in re.finditer(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',loc):
      node=data
      for key,idx in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',m.group()):node=node[key] if key else node[int(idx)]
   locators.append({'path':o['path'],'locator':loc,'origin':o['origin']})
  for v in o.values():walk(v)
 elif isinstance(o,list):
  for v in o:walk(v)
walk(x)
case=json.loads((B/'case_snapshot/case.json').read_text());sc=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert x['run']==I['run'];assert {m['message_order'] for m in x['messages']}=={m['order'] for m in case['messages']}
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in sc['deliveries']}
attempts={a['attempt_id']:a for a in x['stage_attempts']};assert len(attempts)==len(x['stage_attempts']);assert len({a['task_id'] for a in attempts.values() if a['task_id']})==sum(bool(a['task_id']) for a in attempts.values())
for d in x['deliveries']:
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 for s in d['stage_refs']:assert s['attempt_id'] in attempts;assert s['use']=='current';assert attempts[s['attempt_id']]['delivery_id']==d['delivery_id']
 required=next(z for z in sc['deliveries'] if z['delivery_id']==d['delivery_id'])['requirement_ids'];actual=[c['requirement_id'] for c in x['requirement_checks'] if c['delivery_id']==d['delivery_id']];assert sorted(required)==sorted(actual)
 for c in x['requirement_checks']:
  if c['delivery_id']==d['delivery_id']:assert c['source_snapshot']==d['source_snapshot']
for t in x['ab_cd_wait_traces']:
 a=attempts[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
 for w in t['waits']:
  assert w['started_at'] is None and w['finished_at'] is None
  if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert len(x['summary']['message_response_seconds'])==len(x['messages']);assert len(x['summary']['delivery_elapsed_seconds'])==len(x['deliveries']);assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(attempts)
runner_facts=json.loads((V/'runner-facts.json').read_text())
assert runner_facts['source']['sha256']==hashlib.sha256((B/'collection/collect-input.json').read_bytes()).hexdigest()
assert runner_facts['run']==I['run'] and runner_facts['delivery_snapshots']==I['delivery_snapshots']
binding=json.loads((V/'snapshot-binding.json').read_text())
for row in binding['files']:
 assert hashlib.sha256((B/binding['source_archive']/row['path']).read_bytes()).hexdigest()==row['actual_sha256']==row['expected_sha256']
records=json.loads((B/'collection/tool-events.json').read_text())['records'];records_by_id={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}
def verify_tool_refs(value):
 if isinstance(value,dict):
  if {'session_id','turn_id','call_id','scope'}<=value.keys():
   rec=records_by_id[value['session_id'],value['turn_id'],value['call_id']]
   for field,refs in rec['evidence'].items():
    for ref in refs:
     raw=json.loads(source_lines((B/ref['path']).resolve())[ref['line']-1]);pl=raw['payload']
     if field=='submitted_at':assert raw['timestamp']==rec[field] and pl['call_id']==rec['call_id']
     elif field=='result_observed_at':assert pl['call_id']==rec['call_id']
     elif field in {'started_at','finished_at'}:
      ms=pl['started_at_ms' if field=='started_at' else 'completed_at_ms']
      time=datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
      assert pl['item']['id']==rec['call_id'] and time==rec[field]
  for child in value.values():verify_tool_refs(child)
 elif isinstance(value,list):
  for child in value:verify_tool_refs(child)
verify_tool_refs(x['stage_attempts'])
for a in attempts.values():
 p=a['parameters'];ref=p.get('tool_event_ref',p.get('component_tool_event_ref'))
 if ref and 'command_interval' in p:
  rec=records_by_id[ref['session_id'],ref['turn_id'],ref['call_id']]
  assert p['command_interval']=={k:rec[k] for k in ('submitted_at','started_at','finished_at','result_observed_at')}
  assert a['submitted_at']==rec['submitted_at'] and a['result_observed_at']==rec['result_observed_at']
  if p.get('internal_subcommand_timestamps_available') is False:assert a['started_at'] is None and a['finished_at'] is None
  else:assert a['started_at']==rec['started_at'] and a['finished_at']==rec['finished_at']
report={'schema_validation':'passed','referential_validation':'passed','evidence_locator_validation':'passed','evidence_references_checked':len(locators),'run_id':x['run']['run_id'],'output_file':str(P.relative_to(B)),'output_sha256':hashlib.sha256(P.read_bytes()).hexdigest(),'messages':len(x['messages']),'deliveries':len(x['deliveries']),'requirements':len(x['requirement_checks']),'stage_attempts':len(attempts),'platform_tasks':sum(bool(a['task_id']) for a in attempts.values()),'model_usage_calls':len(x['model_usage']),'no_scoring_fields':True}
(V/'validation-report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
