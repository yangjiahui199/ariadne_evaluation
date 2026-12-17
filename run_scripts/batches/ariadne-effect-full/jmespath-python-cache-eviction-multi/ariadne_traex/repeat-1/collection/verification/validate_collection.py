import sys,pathlib,json,datetime,collections
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
sys.path.insert(0,str(V/'schema_deps'))
import jsonschema
def pairs(p):
    d={}
    for k,v in p:
        assert k not in d,'duplicate JSON key '+k
        d[k]=v
    return d
I=json.load(open(B/'collection/collect-input.json'))
X=json.load(open(I['output_file']),object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
S=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
SC=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
errors=list(jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(X))
for e in errors:print('SCHEMA ERROR',list(e.absolute_path),e.message)
assert not errors
def dt(t):return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
assert X['run']==I['run']
original=json.load(open(I['messages_file']))
assert len(X['messages'])==9
for m,o in zip(X['messages'],original):
    for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==o[k],(k,m,o)
    assert dt(m['turn_ended_at'])<=dt(X['run']['ended_at'])
for i in range(1,9):assert dt(original[i]['sent_at'])>=dt(original[i-1]['turn_ended_at'])
deliveries={d['delivery_id']:d for d in X['deliveries']}
attempts={a['attempt_id']:a for a in X['stage_attempts']}
assert len(deliveries)==len(X['deliveries'])==7
assert len(attempts)==len(X['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']})==sum(a['task_id'] is not None for a in attempts.values())==6
assert len({(u['session_id'],u['call_id']) for u in X['model_usage']})==len(X['model_usage'])
for d,decl in zip(X['deliveries'],SC['deliveries']):
    assert d['delivery_id']==decl['delivery_id']
    m=original[decl['message_orders'][0]-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(X['run']['ended_at'] if decl['delivery_id']=='final-release' else m['turn_ended_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and a['delivery_id']==d['delivery_id']
        if a['result_observed_at']:assert dt(d['window_opened_at'])<=dt(a['result_observed_at'])<=dt(d['cutoff_at'])
for a in attempts.values():
    if a['task_id']:
        assert dt(a['submitted_at'])<=dt(a['started_at'])<=dt(a['finished_at'])<=dt(a['result_observed_at'])<=dt(X['run']['ended_at'])
    if a['delivery_id']:assert a['delivery_id'] in deliveries
expected={(d['delivery_id'],r) for d in SC['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in X['requirement_checks']}==expected
for r in X['requirement_checks']:assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
waitids=set()
for trace in X['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']];assert a['task_id']==trace['task_id'] and a['stage']==trace['stage']
    for w in trace['waits']:
        assert w['wait_id'] not in waitids;waitids.add(w['wait_id'])
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
evidences=[]
def walk(x):
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:evidences.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(X)
for e in evidences:
    p=pathlib.Path(e['path']);assert not p.is_absolute(),e
    real=(B/p).resolve();assert real.is_relative_to(B) and real.exists(),e
    if e['origin']=='collector':assert real.is_relative_to(V),e
    if e['origin']=='run':assert not real.is_relative_to(B/'collection'),('non-runtime evidence marked as runtime',e)
assert X['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in X['model_usage'])
report={'schema_valid':True,'run_identity_and_messages_match':True,'ids_and_references_valid':True,'timestamps_and_cutoffs_valid':True,'evidence_paths_exist':True,'t8_t9_same_source_identity':True,'delivery_count':len(deliveries),'attempt_count':len(attempts),'requirement_check_count':len(X['requirement_checks']),'model_call_count':len(X['model_usage']),'wait_event_count':len(waitids),'evidence_reference_count':len(evidences),'scope':'collection verification only; no scoring or completion marker generated'}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
