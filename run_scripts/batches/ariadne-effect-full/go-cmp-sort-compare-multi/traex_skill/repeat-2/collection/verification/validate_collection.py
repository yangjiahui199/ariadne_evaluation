import sys, json, pathlib, datetime, hashlib, re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent/'validator_lib'))
import jsonschema

OUT=pathlib.Path(__file__).resolve().parent
BASE=OUT.parents[1]
inp=json.load(open(BASE/'collection/collect-input.json'))
def unique_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate key: '+k)
        d[k]=v
    return d
def reject_constant(s):raise ValueError(s)
raw=pathlib.Path(inp['output_file']).read_text(encoding='utf-8')
data=json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=reject_constant)
schema=json.load(open(BASE/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
assert data['run']==inp['run']
assert [m['message_order'] for m in data['messages']]==list(range(1,10))
original_messages=json.load(open(inp['messages_file']))
for m,original in zip(data['messages'],original_messages):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==original[k]
for a,b in zip(data['messages'],data['messages'][1:]):assert dt(a['turn_ended_at'])<=dt(b['received_at'])
declared=json.load(open(BASE/'case_snapshot/evaluation/scoring.json'))['deliveries']
deliveries={d['delivery_id']:d for d in data['deliveries']}
assert set(deliveries)=={d['delivery_id'] for d in declared}
attempts={a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids)==len(set(task_ids))==6
for a in attempts.values():
    d=deliveries[a['delivery_id']]
    times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert times==sorted(times),a['attempt_id']
    assert all(dt(d['window_opened_at'])<=t<=dt(d['cutoff_at']) for t in times),a['attempt_id']
for decl in declared:
    d=deliveries[decl['delivery_id']];m=data['messages'][decl['message_orders'][0]-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(data['run']['ended_at'] if decl['delivery_id']=='final-release' else m['turn_ended_at'])
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    assert dt(d['started_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and ref['reused_at'] is None and a['delivery_id']==d['delivery_id']
    stage_set={attempts[r['attempt_id']]['stage'] for r in d['stage_refs']}
    assert set(decl['required_stages'])<=stage_set
    req_set={c['requirement_id'] for c in data['requirement_checks'] if c['delivery_id']==d['delivery_id']}
    assert req_set==set(decl['requirement_ids'])
for c in data['requirement_checks']:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
def by_stage(stage):return next(a for a in attempts.values() if a['stage']==stage and a['delivery_id']=='final-release')
artifact=by_stage('ci.compile')['artifact_id']
for stage in ['ci.deploy','ci.functional_test','ab','cd']:assert by_stage(stage)['artifact_id']==artifact
assert by_stage('ci.functional_test')['deployment_id']==by_stage('ci.deploy')['deployment_id']
assert by_stage('ab')['parameters']['baseline']==by_stage('ab.baseline_compile')['artifact_id']
assert artifact!=by_stage('ab.baseline_compile')['artifact_id']
wait_ids=set()
for w in data['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']];assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    for e in w['waits']:
        assert e['wait_id'] not in wait_ids;wait_ids.add(e['wait_id'])
        assert e['started_at'] is None and e['finished_at'] is None
        assert e['execution_status']=='completed'
        assert 0<=e['lower_bound_seconds']<=e['upper_bound_seconds']
assert len(wait_ids)==188
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])==345
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert data['summary']['wall_time_seconds']==elapsed(data['run']['started_at'],data['run']['ended_at'])
for x in data['summary']['stage_attempt_elapsed_seconds']:
    a=attempts[x['attempt_id']];assert x['seconds']==elapsed(a['started_at'],a['finished_at'])
all_evidence=[]
def traverse(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=set(x):all_evidence.append(x)
        for v in x.values():traverse(v)
    elif isinstance(x,list):
        for v in x:traverse(v)
traverse(data)
for e in all_evidence:
    p=pathlib.Path(e['path']);assert not p.is_absolute(),e['path']
    assert (BASE/p).is_file() or (BASE/p).is_dir(),e['path']
    if e['origin']=='collector':assert e['path'].startswith('collection/verification/'),e['path']
    if e['origin']=='run':
        resolved=(BASE/p).resolve()
        source_roots=[(BASE/source['path']).resolve() for source in inp['sources']]
        assert any(resolved==root or resolved.is_relative_to(root) for root in source_roots),f'non-runtime evidence marked as runtime: {resolved}'
runtime_input=json.load(open(BASE/'evidences/collect-input.json'))
for key in ['run','delivery_snapshots','sessions']:assert inp[key]==runtime_input[key]
for d in data['deliveries']:
    original=next(s for s in runtime_input['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    assert d['snapshot_at']==original['snapshot_at']
    assert any(e['path']=='evidences/collect-input.json' and e['origin']=='run' for e in d['evidence'])
audits=json.load(open(OUT/'snapshot-audit.json'))
for audit in audits:
    root=BASE/audit['archive_path'];actual={}
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if p.is_file() and (rel.as_posix()=='go.mod' or rel.parts[0]=='cmp'):
            actual[rel.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    assert actual==audit['scope_manifest'],audit['delivery_id']
result=dict(schema_valid=True,duplicate_keys=False,nonfinite_values=False,run_identity_matches_input=True,messages_match_runner=True,delivery_windows_match_declared_events=True,ids_and_references_valid=True,task_ids_deduplicated=True,source_artifact_deployment_associations_checked=True,time_associations_checked=True,evidence_paths_exist=True,raw_source_archives_unchanged=True,requirement_checks=len(data['requirement_checks']),stage_attempts=len(data['stage_attempts']),ab_cd_waits=len(wait_ids),model_calls=len(data['model_usage']),evidence_references_checked=len(all_evidence))
result.update(runtime_evidence_within_declared_sources=True,collector_evidence_within_verification_dir=True,delivery_snapshot_metadata_matches_archived_run_input=True)
(OUT/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
