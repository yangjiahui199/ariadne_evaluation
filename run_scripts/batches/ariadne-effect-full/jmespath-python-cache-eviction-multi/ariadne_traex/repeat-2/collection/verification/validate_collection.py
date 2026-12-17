import json, sys
from pathlib import Path
from datetime import datetime
import jsonschema

V=Path(__file__).resolve().parent;B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('duplicate JSON key: '+k)
        d[k]=v
    return d
data=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
attempts={a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
assert data['run']==I['run']
assert [m['message_order'] for m in data['messages']]==list(range(1,10))
raw=json.loads((B/'evidences/messages.json').read_text())
for m,original in zip(data['messages'],raw):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==original[k]
for m,n in zip(data['messages'],data['messages'][1:]):assert dt(m['turn_ended_at'])<=dt(n['received_at'])
for d in data['deliveries']:
    assert dt(d['window_opened_at'])<=dt(d['cutoff_at'])<=dt(data['run']['ended_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id']
for a in attempts.values():
    timeline=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(dt(x)<=dt(y) for x,y in zip(timeline,timeline[1:])),a['attempt_id']
    assert all(dt(t)<=dt(data['run']['ended_at']) for t in timeline)
for trace in data['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
paths=set()
def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            p=Path(x['path']);assert not p.is_absolute();assert (B/p).exists(),str(p)
            if x['origin']=='collector':assert str(p).startswith('collection/verification/')
            if x['origin']=='run':assert str(p).startswith('evidences/'),'non-runtime evidence marked as runtime: '+str(p)
            paths.add(str(p))
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(data)
expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert {(d['delivery_id'],r) for d in expected['deliveries'] for r in d['requirement_ids']}=={(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
report={'schema_valid':True,'single_json_object':True,'duplicate_keys':False,'run_identity_and_message_times_match_input':True,'reference_and_time_checks':'passed','evidence_origin_checks':'passed','evidence_paths_checked':len(paths),'delivery_records':len(data['deliveries']),'stage_attempt_records':len(attempts),'requirement_check_records':len(data['requirement_checks']),'model_usage_records':len(data['model_usage']),'validation_scope':'format and evidence references only; no scoring; no completion marker created'}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
