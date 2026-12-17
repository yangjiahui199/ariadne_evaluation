import json
import pathlib
import datetime
import sys

v=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(v/'validator-deps'))
import jsonschema
b=v.parent.parent
inp=json.loads((b/'collection/collect-input.json').read_text())
output=pathlib.Path(inp['output_file'])
def unique_object(pairs):
    d={}
    for k,value in pairs:
        assert k not in d, 'Duplicate JSON key: '+k
        d[k]=value
    return d
d=json.loads(output.read_text(),object_pairs_hook=unique_object,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==inp['run']
def t(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
start,end=t(d['run']['started_at']),t(d['run']['ended_at'])
attempts={a['attempt_id']:a for a in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
taskids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(taskids)==len(set(taskids))
deliveries={a['delivery_id']:a for a in d['deliveries']}
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in deliveries
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]: assert start<=t(a[field])<=end,(a['attempt_id'],field)
    if a['started_at'] and a['finished_at']: assert t(a['started_at'])<=t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']: assert t(a['finished_at'])<=t(a['result_observed_at'])
    if a['task_id']:
        assert a['submitted_at'] and t(a['submitted_at'])<=t(a['started_at'])
for delivery in deliveries.values():
    assert t(delivery['window_opened_at'])==start and t(delivery['cutoff_at'])==end
    assert t(delivery['snapshot_at'])<=end
    if delivery['finished_at']: assert t(delivery['finished_at'])<=end
    for ref in delivery['stage_refs']: assert ref['attempt_id'] in attempts
for w in d['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    ids=[x['wait_id'] for x in w['waits']]
    assert len(ids)==len(set(ids))
    for x in w['waits']:
        if x['lower_bound_seconds'] is not None and x['upper_bound_seconds'] is not None: assert x['lower_bound_seconds']<=x['upper_bound_seconds']
expected=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
for e in expected:
    checks=[c for c in d['requirement_checks'] if c['delivery_id']==e['delivery_id']]
    assert sorted(c['requirement_id'] for c in checks)==sorted(e['requirement_ids'])
    for c in checks:assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
usage_keys=[(u['session_id'],u['call_id']) for u in d['model_usage']]
assert len(set(usage_keys))==len(usage_keys)
assert d['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in d['model_usage'])
ev_count=0
def check_evidence(obj):
    global ev_count
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=set(obj):
            p=pathlib.Path(obj['path']);p=p if p.is_absolute() else b/p
            assert p.exists(),str(p)
            if obj['origin']=='collector':assert p.resolve().is_relative_to(v.resolve())
            if obj['origin']=='run':assert p.resolve().is_relative_to((b/'evidences').resolve()),'Non-runtime evidence marked as runtime: '+str(p)
            ev_count+=1
        for x in obj.values():check_evidence(x)
    elif isinstance(obj,list):
        for x in obj:check_evidence(x)
check_evidence(d)
report={'output_file':str(output),'schema_validation':'passed','duplicate_keys':'none','run_identity':'matched_input','id_reference_and_time_checks':'passed','all_evidence_paths_exist':True,'evidence_origin_paths':'passed: run evidence under evidences; collector evidence under verification','evidence_reference_count':ev_count,'platform_task_count':len(taskids),'new_platform_tasks_created':False,'completion_marker_written':False}
(v/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
