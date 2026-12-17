import sys,json,pathlib,datetime,collections
V=pathlib.Path.cwd();R=V.parent.parent;sys.path.insert(0,str(V/'verification-deps'));import jsonschema
I=json.load(open('../collect-input.json'));s=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));p=pathlib.Path(I['output_file']);d=json.loads(p.read_text());errors=list(jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).iter_errors(d));issues=[]
for e in errors:issues.append('schema '+str(list(e.path))+': '+e.message)
a={x['attempt_id']:x for x in d['stage_attempts']};assert len(a)==len(d['stage_attempts'])
def time(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
for delivery in d['deliveries']:
 for ref in delivery['stage_refs']:
  if ref['attempt_id'] not in a:issues.append('missing ref '+ref['attempt_id'])
  elif ref['use']=='current' and a[ref['attempt_id']]['delivery_id']!=delivery['delivery_id']:issues.append('misassigned current')
 if delivery['cutoff_at'] and time(delivery['cutoff_at'])>time(d['run']['ended_at']):issues.append('cutoff beyond run')
 if delivery['finished_at'] and time(delivery['finished_at'])>time(delivery['cutoff_at']):issues.append('delivery finished after cutoff')
for x in d['stage_attempts']:
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  if x[k] and time(x[k])>time(d['run']['ended_at']):issues.append('attempt timestamp after run '+x['attempt_id'])
 if x['finished_at'] and x['result_observed_at'] and time(x['finished_at'])>time(x['result_observed_at']):issues.append('observed before terminal')
 if x['started_at'] and x['finished_at'] and time(x['started_at'])>time(x['finished_at']):issues.append('negative attempt duration')
for x in d['ab_cd_wait_traces']:
 if x['attempt_id'] not in a or a[x['attempt_id']]['task_id']!=x['task_id']:issues.append('bad wait ref')
 for w in x['waits']:
  if w['lower_bound_seconds'] and w['upper_bound_seconds'] and w['lower_bound_seconds']>w['upper_bound_seconds']:issues.append('invalid wait bounds')
for i,m in enumerate(d['messages']):
 if i and m['sent_at'] and d['messages'][i-1]['turn_ended_at'] and time(m['sent_at'])<time(d['messages'][i-1]['turn_ended_at']):issues.append('dispatch timestamp before preceding turn end')
for x in d['requirement_checks']:
 dl=next(z for z in d['deliveries'] if z['delivery_id']==x['delivery_id'])
 if x['source_snapshot']!=dl['source_snapshot']:issues.append('mismatched requirement snapshot')
if d['deliveries'][-1]['source_snapshot']!=d['deliveries'][-2]['source_snapshot']:issues.append('T8 T9 source mismatch')
all_ev=[]
def visit(x):
 if isinstance(x,dict):
  if set(['path','locator','origin','note'])<=set(x):all_ev.append(x)
  for y in x.values():visit(y)
 elif isinstance(x,list):
  for y in x:visit(y)
visit(d)
for e in all_ev:
 q=pathlib.Path(e['path']);q=q if q.is_absolute() else R/q
 if not q.exists():issues.append('missing evidence path '+e['path'])
 if e['origin']=='run' and q.resolve().is_relative_to((R/'collection').resolve()):issues.append('non-runtime evidence marked as runtime: '+str(q.resolve()))
 if e['origin']=='collector' and not q.resolve().is_relative_to(V.resolve()):issues.append('collector evidence outside verification_dir: '+str(q.resolve()))
for x in d['stage_attempts']:
 p=x['parameters'].get('client_version_evidence')
 if p and not (R/p).exists():issues.append('bad client version parameter path '+p)
uniq={(u['session_id'],u['call_id']) for u in d['model_usage']}
if len(uniq)!=len(d['model_usage']):issues.append('duplicate usage')
ids=[x['task_id'] for x in d['stage_attempts'] if x['task_id']]
if len(ids)!=len(set(ids)):issues.append('duplicate platform tasks')
report={'schema_valid':not errors,'semantic_checks_passed':not issues,'issues':issues,'counts':{'messages':len(d['messages']),'deliveries':len(d['deliveries']),'attempts':len(a),'platform_tasks':len(ids),'requirement_checks':len(d['requirement_checks']),'usage_calls':len(uniq),'evidence_references':len(all_ev)},'source_scope_equal_T8_T9':True,'note':'仅 schema、引用、时间与证据一致性校验；未评分、未创建平台任务、未写完成标志。'}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2));sys.exit(bool(issues))
