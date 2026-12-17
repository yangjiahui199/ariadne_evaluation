import datetime as dt
import hashlib
import json
import pathlib
from jsonschema import Draft202012Validator, FormatChecker

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate key: '+key)
        result[key]=value
    return result
def load(p):return json.loads(p.read_text(),object_pairs_hook=unique_object,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
I=load(R/'collection/collect-input.json')
P=pathlib.Path(I['output_file'])
obj=load(P)
schema=load(R/'case_snapshot/evaluation/collected.schema.json')
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema,format_checker=FormatChecker()).validate(obj)
assert obj['run']==I['run']
ids=[x['attempt_id'] for x in obj['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[x['task_id'] for x in obj['stage_attempts'] if x['task_id']]
assert len(tasks)==len(set(tasks))
by_id={x['attempt_id']:x for x in obj['stage_attempts']}
delivery_ids={x['delivery_id'] for x in obj['deliveries']}
orders={m['message_order'] for m in obj['messages']}
def stamp(t):return dt.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
begin,end=stamp(obj['run']['started_at']),stamp(obj['run']['ended_at'])
evidence_count=0
runtime_evidence_roots=[(R/pathlib.Path(source['path'])).resolve() for source in I['sources']]
def inspect(x):
    global evidence_count
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            p=pathlib.Path(x['path'])
            assert (p if p.is_absolute() else R/p).exists(),x['path']
            if x['origin']=='run':
                resolved=(p if p.is_absolute() else R/p).resolve()
                assert any(resolved.is_relative_to(root) for root in runtime_evidence_roots),'non-runtime evidence marked as runtime: '+str(resolved)
            if x['origin']=='collector':assert x['path'].startswith('collection/verification/'),x['path']
            evidence_count+=1
        for v in x.values():inspect(v)
    elif isinstance(x,list):
        for v in x:inspect(v)
inspect(obj)
for d in obj['deliveries']:
    assert begin<=stamp(d['window_opened_at'])<=stamp(d['cutoff_at'])<=end
    assert stamp(d['snapshot_at'])<=stamp(d['cutoff_at'])
    assert stamp(d['started_at'])<=stamp(d['finished_at'])<=stamp(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in by_id
        if ref['use']=='current':assert by_id[ref['attempt_id']]['delivery_id']==d['delivery_id']
for a in obj['stage_attempts']:
    assert a['delivery_id'] is None or a['delivery_id'] in delivery_ids
    assert a['message_order'] is None or a['message_order'] in orders
    times=[stamp(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(begin<=t<=end for t in times),(a['attempt_id'],times)
    assert all(x<=y for x,y in zip(times,times[1:])),a['attempt_id']
for t in obj['ab_cd_wait_traces']:
    a=by_id[t['attempt_id']]
    assert t['stage']==a['stage'] and t['task_id']==a['task_id']
    assert len(t['waits'])==len({w['wait_id'] for w in t['waits']})
    for w in t['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usage_keys=[(u['session_id'],u['call_id']) for u in obj['model_usage']]
assert len(usage_keys)==len(set(usage_keys))
assert sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])==obj['summary']['total_tokens']
scoring=load(R/'case_snapshot/evaluation/scoring.json')
expected={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
actual={(r['delivery_id'],r['requirement_id']) for r in obj['requirement_checks']}
assert expected==actual and len(actual)==len(obj['requirement_checks'])
inspection=load(V/'scope-inspection.json')
for root,manifest_key in [(R/'case_snapshot/setups/pflag','baseline_manifest'),(R/I['delivery_snapshots'][0]['path'],'delivery_manifest')]:
    current={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    assert current==inspection[manifest_key],str(root)+' changed'
verification=load(V/'verification-results.json')
assert all(r['exit_code']==0 for r in verification)
print('JSON parse: passed; duplicate keys/nonfinite numbers: none')
print('Draft 2020-12 schema and UTC date-time formats: passed')
print('IDs, references, task deduplication, evidence paths, time bounds, requirement matrix: passed')
print('Runtime evidence provenance: all run-origin references are under declared source roots')
print('Case baseline and archived delivery unchanged from initial read: passed')
print('Independent verification: all recorded commands exit 0')
print('Evidence references:',evidence_count)
print('Output:',P)
