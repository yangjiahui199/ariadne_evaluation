import datetime as dt, json, sys
from pathlib import Path
V=Path(__file__).resolve().parent;B=V.parents[1]
sys.path.insert(0,str(V/'schema-deps'))
import jsonschema
def pairs(xs):
    d={}
    for k,v in xs:
        if k in d:raise ValueError('Duplicate JSON key: '+k)
        d[k]=v
    return d
def time(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def fail_constant(s):raise ValueError('Invalid JSON constant '+s)
i=json.loads((B/'collection/collect-input.json').read_text())
p=Path(i['output_file'])
x=json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=fail_constant)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
errors=[str(e) for e in validator.iter_errors(x)]
assert not errors,'\n'.join(errors)
assert x['run']==i['run']
spec=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
messages=json.loads((B/'evidences/messages.json').read_text())
assert len(x['messages'])==9
for m in x['messages']:
    o=m['message_order'];original=messages[o-1]
    assert all(m[k]==original[k] for k in ['sent_at','received_at','responded_at','turn_ended_at'])
for j in range(1,len(messages)):
    assert time(messages[j-1]['turn_ended_at'])<=time(messages[j]['sent_at'])
assert {d['delivery_id'] for d in x['deliveries']}=={d['delivery_id'] for d in spec['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']}=={(d['delivery_id'],r) for d in spec['deliveries'] for r in d['requirement_ids']}
attempts={a['attempt_id']:a for a in x['stage_attempts']};deliveries={d['delivery_id']:d for d in x['deliveries']}
assert len(attempts)==len(x['stage_attempts'])
for d in x['deliveries']:
    sp=next(s for s in spec['deliveries'] if s['delivery_id']==d['delivery_id']);o=sp['message_orders'][0]
    assert d['window_opened_at']==messages[o-1]['received_at']
    assert d['cutoff_at']==(x['run']['ended_at'] if o==9 else messages[o-1]['turn_ended_at'])
    if d['finished_at']:assert time(d['window_opened_at'])<=time(d['finished_at'])<=time(d['cutoff_at'])
    assert time(d['snapshot_at'])<=time(d['cutoff_at'])
    for r in d['stage_refs']:
        a=attempts[r['attempt_id']]
        if r['use']=='current':assert a['delivery_id']==d['delivery_id'] and r['reused_at'] is None
        else:assert a['delivery_id']!=d['delivery_id'] and time(a['result_observed_at'])<=time(r['reused_at'])<=time(d['cutoff_at'])
task_ids=[]
for a in x['stage_attempts']:
    if a['task_id']:task_ids.append(a['task_id'])
    if a['source_snapshot'] and a['stage']!='ab.baseline_compile':assert a['source_snapshot']==deliveries[a['delivery_id']]['source_snapshot']
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert time(x['run']['started_at'])<=time(a[k])<=time(x['run']['ended_at'])
    if a['submitted_at'] and a['started_at']:assert time(a['submitted_at'])<=time(a['started_at'])
    if a['started_at'] and a['finished_at']:assert time(a['started_at'])<=time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert time(a['finished_at'])<=time(a['result_observed_at'])
    if a['delivery_id'] and a['submitted_at']:
        d=deliveries[a['delivery_id']];assert time(d['window_opened_at'])<=time(a['submitted_at'])<=time(d['cutoff_at'])
assert len(task_ids)==len(set(task_ids))
for w in x['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']];assert w['task_id']==a['task_id'] and w['stage']==a['stage']
    assert len(w['waits'])==len({v['wait_id'] for v in w['waits']})
    for v in w['waits']:
        if v['lower_bound_seconds'] is not None and v['upper_bound_seconds'] is not None:assert v['lower_bound_seconds']<=v['upper_bound_seconds']
usage=x['model_usage'];assert len(usage)==len({(u['session_id'],u['call_id']) for u in usage})
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage)
evidence_count=0
def scan(v):
    global evidence_count
    if isinstance(v,dict):
        if {'path','locator','origin','note'}==set(v):
            path=Path(v['path']);assert not path.is_absolute(),v
            assert '..' not in path.parts,v
            assert (B/path).exists(),v
            if v['origin']=='run':
                assert any((B/path).resolve().is_relative_to((B/source['path']).resolve()) for source in i['sources']),v
            if v['origin']=='collector':assert str(path).startswith('collection/verification/'),v
            assert v['locator'] is not None,v
            evidence_count+=1
        for c in v.values():scan(c)
    elif isinstance(v,list):
        for c in v:scan(c)
scan(x)
report={'output_file':str(p.relative_to(B)),'schema':'case_snapshot/evaluation/collected.schema.json','schema_valid':True,'duplicate_keys_checked':True,'run_identity_and_message_times_match_input':True,'delivery_windows_match_case_events':True,'attempt_and_usage_ids_unique':True,'stage_and_wait_refs_valid':True,'source_and_artifact_associations_checked':True,'timestamps_within_run_and_windows':True,'all_evidence_paths_exist':True,'runtime_evidence_within_declared_sources':True,'collector_evidence_within_verification':True,'evidence_references':evidence_count,'deliveries':len(deliveries),'stage_attempts':len(attempts),'requirement_checks':len(x['requirement_checks']),'model_usage':len(usage),'scores_computed':False,'completion_marker_created':False}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
