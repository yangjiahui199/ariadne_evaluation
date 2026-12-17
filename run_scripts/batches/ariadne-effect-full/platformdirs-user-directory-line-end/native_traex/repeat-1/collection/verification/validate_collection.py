import json
from datetime import datetime
from pathlib import Path
import jsonschema

v=Path(__file__).resolve().parent
b=v.parent.parent
inp=json.loads((b/'collection/collect-input.json').read_text())
output=Path(inp['output_file'])
def pairs(items):
    obj={}
    for key,value in items:
        if key in obj: raise ValueError('duplicate key '+key)
        obj[key]=value
    return obj
c=json.loads(output.read_text(),object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(c)
assert c['run']==inp['run']
dt=lambda x:datetime.fromisoformat(x.replace('Z','+00:00'))
start,end=dt(c['run']['started_at']),dt(c['run']['ended_at'])
ids=[s['attempt_id'] for s in c['stage_attempts']]
assert len(ids)==len(set(ids))
attempts={s['attempt_id']:s for s in c['stage_attempts']}
delivery_ids={d['delivery_id'] for d in c['deliveries']}
criteria=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
assert delivery_ids=={d['delivery_id'] for d in criteria['deliveries']}
assert len(c['requirement_checks'])==sum(len(d['requirement_ids']) for d in criteria['deliveries'])
for d in c['deliveries']:
    assert d['window_opened_at']==c['run']['started_at'] and d['cutoff_at']==c['run']['ended_at']
    assert dt(d['snapshot_at'])<=end
    for r in d['stage_refs']: assert r['attempt_id'] in attempts
    assert set(r['attempt_id'] for r in d['stage_refs'])==set(ids)
for s in c['stage_attempts']:
    assert s['delivery_id'] in delivery_ids
    times=[s[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if s[k]]
    assert all(start<=dt(t)<=end for t in times)
    assert all(dt(a)<=dt(b) for a,b in zip(times,times[1:])),s['attempt_id']
    if s['task_id']: assert s['platform_status']=='succeeded'
for t in c['ab_cd_wait_traces']:
    s=attempts[t['attempt_id']]
    assert s['task_id']==t['task_id'] and s['stage']==t['stage']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['execution_status']=='completed'
us=c['model_usage'];assert len({(u['session_id'],u['call_id']) for u in us})==len(us)
assert sum(u['input_tokens']+u['output_tokens'] for u in us)==c['summary']['total_tokens']
evidence_count=0
runtime_roots=[(b/source['path']).resolve() for source in inp['sources']]
def walk(obj):
    global evidence_count
    if isinstance(obj,dict):
        for ref in obj.get('evidence',[]):
            p=Path(ref['path'])
            if not p.is_absolute():p=b/p
            assert p.exists(),ref
            if ref['origin']=='collector': assert str(p.resolve()).startswith(str(v)+'/' )
            if ref['origin']=='run': assert any(p.resolve().is_relative_to(root) for root in runtime_roots),ref
            evidence_count+=1
        for value in obj.values():walk(value)
    elif isinstance(obj,list):
        for value in obj:walk(value)
walk(c)
report={'output_file':str(output),'json_schema_valid':True,'duplicate_keys':False,'nonfinite_numbers':False,'run_identity_matches_runner':True,'stage_attempts':len(ids),'requirement_checks':len(c['requirement_checks']),'wait_events':sum(len(t['waits']) for t in c['ab_cd_wait_traces']),'usage_records':len(us),'evidence_references':evidence_count,'all_evidence_paths_exist':True,'runtime_evidence_within_declared_sources':True,'collector_evidence_within_verification_dir':True,'id_references_and_time_associations_valid':True,'scores_computed':False,'completion_marker_created':False}
(v/'validation-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
