import json,pathlib,datetime,jsonschema
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
C=json.load(open(V/'candidate.json'));S=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
errors=[str(list(e.path))+': '+e.message for e in jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(C)]
ids=[a['attempt_id'] for a in C['stage_attempts']]
if len(ids)!=len(set(ids)):errors.append('duplicate attempt IDs')
tasks=[a['task_id'] for a in C['stage_attempts'] if a['task_id']]
if len(tasks)!=len(set(tasks)):errors.append('duplicate platform tasks')
for a in C['stage_attempts']:
    for l,r in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if a[l] and a[r] and dt(a[l])>dt(a[r]):errors.append(a['attempt_id']+': '+l+' > '+r)
    for k in ('submitted_at','started_at','finished_at','result_observed_at'):
        if a[k] and dt(a[k])>dt(C['run']['ended_at']):errors.append(a['attempt_id']+': '+k+' after run cutoff')
for d in C['deliveries']:
    if d['finished_at'] and dt(d['finished_at'])>dt(d['cutoff_at']):errors.append('delivery after cutoff')
    for r in d['stage_refs']:
        if r['attempt_id'] not in ids:errors.append('missing stage reference')
        else:
            a=next(x for x in C['stage_attempts'] if x['attempt_id']==r['attempt_id'])
            if r['use']=='current' and a['delivery_id']!=d['delivery_id']:errors.append('current stage mismatch')
for m,n in zip(C['messages'],C['messages'][1:]):
    if dt(n['sent_at'])<dt(m['turn_ended_at']):errors.append('sequential message mismatch')
expected={(d['delivery_id'],r) for d in json.load(open(B/'case_snapshot/evaluation/scoring.json'))['deliveries'] for r in d['requirement_ids']}
actual=[(x['delivery_id'],x['requirement_id']) for x in C['requirement_checks']]
if set(actual)!=expected or len(actual)!=len(expected):errors.append('requirement coverage mismatch')
for trace in C['ab_cd_wait_traces']:
    a=next((x for x in C['stage_attempts'] if x['attempt_id']==trace['attempt_id']),None)
    if not a or a['task_id']!=trace['task_id'] or a['stage']!=trace['stage']:errors.append('wait trace mismatch')
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None and w['lower_bound_seconds']>w['upper_bound_seconds']:errors.append('wait bounds inconsistent')
def visit(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=set(x) and not (B/x['path']).exists():errors.append('missing evidence: '+x['path'])
        if {'path','locator','origin','note'}<=set(x):
            resolved=(B/x['path']).resolve()
            if x['origin']=='run' and not resolved.is_relative_to((B/'evidences').resolve()):errors.append('non-runtime evidence marked as runtime: '+x['path'])
            if x['origin']=='collector' and not resolved.is_relative_to(V):errors.append('collector evidence outside verification directory: '+x['path'])
        for y in x.values():visit(y)
    elif isinstance(x,list):
        for y in x:visit(y)
visit(C)
usagekeys=[(x['session_id'],x['call_id']) for x in C['model_usage']]
if len(usagekeys)!=len(set(usagekeys)):errors.append('duplicate model call')
report=dict(schema_errors_and_integrity_errors=errors,schema_version=C['schema_version'],messages=len(C['messages']),deliveries=len(C['deliveries']),attempts=len(ids),requirements=len(actual),unique_platform_tasks=len(tasks),unique_model_calls=len(usagekeys),file_bytes=(V/'candidate.json').stat().st_size)
(V/'schema-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False));raise SystemExit(bool(errors))
