import collections, datetime, json, pathlib
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
def no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate JSON key '+key)
        result[key]=value
    return result
def forbidden_constant(value):raise ValueError(value)
X=json.loads((V/'candidate.json').read_text(),object_pairs_hook=no_duplicates,parse_constant=forbidden_constant)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(X)
attempts={a['attempt_id']:a for a in X['stage_attempts']}
assert len(attempts)==len(X['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
def time(value):return datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
for d in X['deliveries']:
    assert d['cutoff_at']==X['run']['ended_at']
    assert len({r['attempt_id'] for r in d['stage_refs']})==len(d['stage_refs'])
    for r in d['stage_refs']:assert r['attempt_id'] in attempts
for w in X['ab_cd_wait_traces']:
    assert w['attempt_id'] in attempts
    assert attempts[w['attempt_id']]['task_id']==w['task_id']
    assert attempts[w['attempt_id']]['stage']==w['stage']
    for z in w['waits']:
        assert z['lower_bound_seconds'] is None or z['upper_bound_seconds'] is None or z['lower_bound_seconds']<=z['upper_bound_seconds']
for a in attempts.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        assert not a[key] or time(a[key])<=time(X['run']['ended_at'])
    for aa,bb in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        assert not (a[aa] and a[bb]) or time(a[aa])<=time(a[bb])
assert len(X['requirement_checks'])==5
assert len({(u['session_id'],u['call_id']) for u in X['model_usage']})==len(X['model_usage'])
missing=[]
def walk(y):
    if isinstance(y,dict):
        if all(k in y for k in ['path','locator','origin','note']):
            q=pathlib.Path(y['path'])
            if not q.is_absolute():q=B/q
            if not q.exists():missing.append(y['path'])
            if y['origin']=='collector':assert str(q).startswith(str(V)+'/')
            if y['origin']=='run':assert q.resolve().is_relative_to((B/'evidences').resolve()), 'non-runtime evidence marked as runtime: '+str(q)
        for val in y.values():walk(val)
    elif isinstance(y,list):
        for val in y:walk(val)
walk(X)
assert not missing,missing
assert json.loads((V/'scope-inspection.json').read_text())['fixture_unchanged']
S=B/'evidences/delivery-snapshots/gjson-result-iterators-cache-collision'
for q in S.rglob('*'):
    if q.is_file():assert q.read_bytes()==(V/'candidate-worktree'/q.relative_to(S)).read_bytes()
result={'output':'collection/verification/candidate.json','schema_valid':True,'id_and_reference_checks':'passed','time_consistency_checks':'passed','evidence_paths_exist':True,'original_candidate_files_equal_to_verified_copy':True,'attempts':len(attempts),'requirements':len(X['requirement_checks']),'usage_records':len(X['model_usage'])}
(V/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
print('STAGE FACTS',[(a['stage'],a['status'],a['result_observed_at']) for a in attempts.values() if a['task_id']])
print('WAIT UPPER MAX',max(w['upper_bound_seconds'] for t in X['ab_cd_wait_traces'] for w in t['waits']))
