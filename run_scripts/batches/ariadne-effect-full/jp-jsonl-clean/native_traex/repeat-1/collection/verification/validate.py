import json, pathlib, sys, datetime, collections
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,str(V/'.schema-validator'))
import jsonschema
def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('duplicate key: '+k)
        d[k]=v
    return d
def dt(v):return datetime.datetime.fromisoformat(v.replace('Z','+00:00')) if v else None
x=json.loads((V/'candidate.json').read_text(),object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(s)
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(x)
print('JSON parses as one object with no duplicate keys or nonfinite numbers.')
print('Draft 2020-12 schema validation passed, including date-time formats.')
aa={a['attempt_id']:a for a in x['stage_attempts']}
assert len(aa)==len(x['stage_attempts'])
dd={d['delivery_id']:d for d in x['deliveries']}
assert len(dd)==len(x['deliveries'])
for d in x['deliveries']:
    assert dt(d['window_opened_at'])==dt(x['run']['started_at'])
    assert dt(d['cutoff_at'])==dt(x['run']['ended_at'])
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in aa
        assert r['use']=='current' and aa[r['attempt_id']]['delivery_id']==d['delivery_id']
    assert dt(d['finished_at'])<=dt(d['cutoff_at'])
end=dt(x['run']['ended_at'])
for a in aa.values():
    assert a['delivery_id'] in dd
    seq=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(v<=end for v in seq)
    assert seq==sorted(seq),(a['attempt_id'],seq)
tasks=[a['task_id'] for a in aa.values() if a['task_id']]
assert len(set(tasks))==len(tasks)==6
for tr in x['ab_cd_wait_traces']:
    assert tr['attempt_id'] in aa
    a=aa[tr['attempt_id']]
    assert a['task_id']==tr['task_id'] and a['stage']==tr['stage']
    for w in tr['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['execution_status']=='completed'
wait_ids=[w['wait_id'] for tr in x['ab_cd_wait_traces'] for w in tr['waits']]
assert len(wait_ids)==len(set(wait_ids))
required=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
checks=[r['requirement_id'] for r in x['requirement_checks']]
assert len(checks)==len(set(checks)) and set(checks)==set(required)
for r in x['requirement_checks']:
    assert r['delivery_id'] in dd and r['source_snapshot']==dd[r['delivery_id']]['source_snapshot']
ukeys=[(u['session_id'],u['call_id']) for u in x['model_usage']]
assert len(ukeys)==len(set(ukeys))==328
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
paths=set()
def walk(v):
    if isinstance(v,dict):
        if {'path','locator','origin','note'}<=set(v):
            assert not pathlib.Path(v['path']).is_absolute(),v['path']
            assert (B/v['path']).exists(),v['path']
            if v['origin']=='run':assert v['path'].startswith('evidences/'),v['path']
            if v['origin']=='collector':assert v['path'].startswith('collection/verification/')
            paths.add(v['path'])
        for value in v.values():walk(value)
    elif isinstance(v,list):
        for value in v:walk(value)
walk(x)
print('ID, delivery, task, requirement, usage and wait references passed.')
print('Run cutoff and all known stage timestamp relationships passed.')
print('All evidence paths exist and use run-relative paths; collector evidence remains in verification.')
print('Counts:',len(aa),'attempts;',len(wait_ids),'actual wait records;',len(ukeys),'deduplicated usage calls;',len(checks),'requirement checks;',len(paths),'evidence paths.')
print('No scoring or completion marker was produced.')
