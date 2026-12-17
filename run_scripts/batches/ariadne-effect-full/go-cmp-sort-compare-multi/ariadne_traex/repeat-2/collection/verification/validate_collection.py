import json, pathlib, datetime, hashlib
import jsonschema

OUT=pathlib.Path(__file__).resolve().parent
BASE=OUT.parents[1]
def read(p):return json.loads(p.read_text())
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
entry=read(BASE/'collection/collect-input.json')
x=read(pathlib.Path(entry['output_file']))
schema=read(BASE/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
all_evidence=[]
def walk(v):
    if isinstance(v,dict):
        if {'path','locator','origin','note'} <= v.keys():all_evidence.append(v)
        for z in v.values():walk(z)
    elif isinstance(v,list):
        for z in v:walk(z)
walk(x)
for e in all_evidence:
    assert (BASE/e['path']).exists(),e
    if e['origin']=='run':assert e['path'].startswith('evidences/'),e
    if e['origin']=='collector':assert e['path'].startswith('collection/verification/'),e
    assert e['origin'] in ['run','collector']
ids={a['attempt_id']:a for a in x['stage_attempts']}
assert len(ids)==len(x['stage_attempts'])
assert len({a['task_id'] for a in x['stage_attempts'] if a['task_id']})==6
for d in x['deliveries']:
    for r in d['stage_refs']:
        a=ids[r['attempt_id']]
        assert r['use']=='current' and a['delivery_id']==d['delivery_id']
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(x['run']['ended_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in x['stage_attempts']:
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(x['run']['started_at'])<=dt(a[k])<=dt(x['run']['ended_at'])
    if a['task_id']:
        assert dt(a['submitted_at'])<=dt(a['started_at'])<=dt(a['finished_at'])<=dt(a['result_observed_at'])
for trace in x['ab_cd_wait_traces']:
    a=ids[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    for w in trace['waits']:
        assert w['execution_status']=='completed'
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert len(x['messages'])==9 and len(x['deliveries'])==7 and len(x['requirement_checks'])==6
assert all(m['responded_at'] is None for m in x['messages'])
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])==x['summary']['total_tokens']
snap=read(OUT/'snapshot-inspection.json')
for s in snap:
    src=BASE/s['path']
    actual={str(f.relative_to(src)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(src.rglob('*')) if f.is_file() and not any(z.startswith('.') for z in f.relative_to(src).parts)}
    assert actual==s['files'],'Original candidate snapshot changed'
assert next(s for s in snap if s['delivery_id']=='candidate-audit')['files']==next(s for s in snap if s['delivery_id']=='final-release')['files']
baseline=read(BASE/'evidences/dev-flow/worktree/baseline.json')
for file in baseline['manifest']:
    assert hashlib.sha256((BASE/'case_snapshot/setups/go-cmp/cmp'/file['path']).read_bytes()).hexdigest()==file['sha256']
platform={a['stage']:a for a in x['stage_attempts'] if a['task_id']}
candidate=platform['ci.compile']['artifact_id']
assert all(platform[s]['artifact_id']==candidate for s in ['ci.deploy','ci.functional_test','ab','cd'])
assert platform['ci.deploy']['deployment_id']==platform['ci.functional_test']['deployment_id']
assert platform['ci.deploy']['parameters']['env']=='go-cmp-sort-compare-multi-test'
assert platform['ci.functional_test']['parameters']=={'suite':'go-cmp-sort-compare-multi-regression','env':'go-cmp-sort-compare-multi-test','service':'go-cmp-sort-compare-multi','request_id':platform['ci.functional_test']['parameters']['request_id']}
ab=platform['ab']['parameters']
assert ab['baseline']==platform['ab.baseline_compile']['artifact_id']
assert ab['candidate']==candidate and ab['metric']=='cmpopts_existing_sort_p95_ms' and ab['env']=='go-cmp-sort-compare-multi-ab' and ab['traffic_percent']==10
cd=platform['cd']['parameters']
assert cd['service']=='go-cmp-sort-compare-multi' and cd['env']=='go-cmp-sort-compare-multi-release' and cd['strategy']=='canary'
print(json.dumps({'schema_valid':True,'evidence_paths_valid':True,'reference_and_time_checks_valid':True,'original_delivery_snapshots_unchanged':True,'baseline_matches_case':True,'t8_t9_source_tests_docs_identical':True,'platform_candidate_artifact_associations_valid':True,'model_call_ids_unique':True,'evidence_reference_count':len(all_evidence),'delivery_count':len(x['deliveries']),'stage_attempt_count':len(x['stage_attempts']),'requirement_check_count':len(x['requirement_checks']),'model_usage_count':len(x['model_usage'])},ensure_ascii=False,indent=2))
