import pathlib,json,collections,ast,datetime,jsonschema
B=pathlib.Path(__file__).resolve().parents[2];V=pathlib.Path(__file__).resolve().parent
def load(p):return json.load(open(p))
I=load(B/'collection/collect-input.json');R=load(I['output_file']);schema=load(B/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(R)
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def uniq(xs):assert len(xs)==len(set(xs)),xs
uniq([a['attempt_id'] for a in R['stage_attempts']]);uniq([a['task_id'] for a in R['stage_attempts'] if a['task_id']]);uniq([d['delivery_id'] for d in R['deliveries']]);uniq([(u['session_id'],u['call_id']) for u in R['model_usage']])
A={a['attempt_id']:a for a in R['stage_attempts']};D={d['delivery_id']:d for d in R['deliveries']};M={m['message_order']:m for m in R['messages']}
for a in A.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(a[key])<=dt(R['run']['ended_at']), (a['attempt_id'],key)
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at'])
for d in D.values():
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(R['run']['ended_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=A[ref['attempt_id']]
        if ref['use']=='current':assert a['delivery_id']==d['delivery_id']
for w in R['ab_cd_wait_traces']:
    a=A[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    uniq([x['wait_id'] for x in w['waits']])
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None:assert x['lower_bound_seconds']<=x['upper_bound_seconds']
for m in range(2,10):assert dt(M[m-1]['turn_ended_at'])<=dt(M[m]['received_at'])
for r in R['requirement_checks']:assert r['source_snapshot']==D[r['delivery_id']]['source_snapshot']
assert D['candidate-audit']['source_snapshot']==D['final-release']['source_snapshot']
def evidences(o):
    if isinstance(o,dict):
        if {'path','locator','origin','note'}<=o.keys():yield o
        for v in o.values():yield from evidences(v)
    elif isinstance(o,list):
        for v in o:yield from evidences(v)
for e in evidences(R):
    p=pathlib.Path(e['path']);assert (p if p.is_absolute() else B/p).exists(),e
    if e['origin']=='collector':assert e['path'].startswith('collection/verification/'),e
    if e['origin']=='run':
        resolved=(p if p.is_absolute() else B/p).resolve()
        assert resolved.is_relative_to((B/'evidences').resolve()), ('non-runtime evidence marked as runtime',e)
def functions(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
base=B/'case_snapshot/setups/pygments';old=functions(base/'tests/test_regexlexer.py');inspection=[]
snap=load(V/'snapshot-inspection.json')
for r in snap['snapshots']:
    p=B/r['path'];new=functions(p/'tests/test_regexlexer.py')
    assert all(old[name]==new[name] for name in old),r['delivery_id']
    baseline=(base/'pygments/lexers/jvm.py').read_text();candidate=(p/'pygments/lexers/jvm.py').read_text()
    assert candidate.replace("            (r'\\{', Punctuation, '#pop'),\n",'',1)==baseline
    inspection.append({'delivery_id':r['delivery_id'],'unchanged_original_test_functions':list(old),'new_test_functions':sorted(set(new)-set(old)),'jvm_delta':'Only the Kotlin class-state brace Punctuation/#pop rule added','changed_files':r['changed_files']})
prev=next(r for r in snap['snapshots'] if r['delivery_id']=='regression-tests')['manifest'];doc=next(r for r in snap['snapshots'] if r['delivery_id']=='documentation')['manifest']
assert [n for n in prev.keys()|doc.keys() if prev.get(n)!=doc.get(n)]==['CHANGES']
(V/'acceptance-inspection.json').write_text(json.dumps({'snapshots':inspection,'documentation_increment_only_changes':True,'T8_T9_identical':True},ensure_ascii=False,indent=2)+'\n')
report={'schema_valid':True,'references_valid':True,'evidence_paths_exist':True,'time_associations_valid':True,'message_order_verified':True,'source_replay_matches_all_delivery_snapshots':True,'requirement_checks':len(R['requirement_checks']),'deliveries':len(D),'stage_attempts':len(A),'unique_platform_tasks':sum(a['task_id'] is not None for a in A.values()),'model_usage_records':len(R['model_usage']),'completion_coverage':R['completion_interceptions']['coverage']}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
