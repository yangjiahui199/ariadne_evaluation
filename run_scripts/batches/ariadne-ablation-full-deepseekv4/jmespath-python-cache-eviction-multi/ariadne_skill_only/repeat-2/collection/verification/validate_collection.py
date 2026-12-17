from inspect_evidence import *
import sys
sys.path.insert(0,str(V/'validator-deps'))
import jsonschema

def pairs(xs):
    out={}
    for k,v in xs:
        if k in out:raise ValueError('duplicate key '+k)
        out[k]=v
    return out

out=pathlib.Path(I['output_file'])
obj=json.loads(out.read_text(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[str(e) for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(obj)]
paths={};missing=[];loc_errors=[];evidence_count=0

def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            evidence_count+=1;p=pathlib.Path(x['path']);p=p if p.is_absolute() else B/p
            if not p.exists():missing.append(x)
            elif p.is_file():
                if p not in paths:paths[p]=p.read_text().splitlines()
                loc=x['locator']
                if not loc:loc_errors.append(x)
                else:
                    for a,z in re.findall(r'L(\d+)(?:-L?(\d+))?',loc):
                        if int(a)<1 or int(z or a)>len(paths[p]):loc_errors.append(x)
            assert x['path']!='collection/tool-events.json' or x['origin']!='run'
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(obj)
ids={a['attempt_id']:a for a in obj['stage_attempts']}
assert len(ids)==len(obj['stage_attempts'])
# Validate every pair of known stage timestamps, including submission versus
# start. An action sequence with no distinct submission keeps it null.
for a in obj['stage_attempts']:
    known=[(k,stamp(a[k])) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k] is not None]
    for (k,t),(next_k,next_t) in zip(known,known[1:]):
        assert t<=next_t,(a['attempt_id'],'inconsistent stage times',k,next_k)
    explicit=a['parameters'].get('tool_event_ref')
    if explicit is not None:
        assert isinstance(explicit,dict),(a['attempt_id'],'tool_event_ref must be a single object')
    refs_to_check=([explicit] if explicit is not None else [])+a['parameters'].get('action_tool_event_refs',[])
    for ref in refs_to_check:
        assert isinstance(ref,dict) and all(isinstance(ref.get(k),str) and ref[k] for k in ['session_id','turn_id','call_id'])
        assert ref['scope'] in ['stage_command','command_container','action_sequence']
        match=[r for r in R if all(r[k]==ref[k] for k in ['session_id','turn_id','call_id'])]
        assert len(match)==1,(a['attempt_id'],'reference must resolve uniquely')
        sources=[s for ss in match[0]['evidence'].values() for s in ss]
        assert any(e['origin']=='run' and e['path']==s['path'] and re.search(r'\bL'+str(s['line'])+r'\b',e['locator'])
                   for e in a['evidence'] for s in sources),(a['attempt_id'],'reference must include original line evidence')
    for call in a['parameters'].get('call_submissions',[]):
        match=[r for r in R if (r['session_id'],r['turn_id'],r['call_id'])==(call['session_id'],call['turn_id'],call['call_id'])]
        assert len(match)==1
        assert call['submitted_at']==match[0]['submitted_at']
        ev=match[0]['evidence']['submitted_at'][0];payload=raw(ev)
        assert payload['payload']['type']=='function_call' and payload['timestamp']==call['submitted_at']
assert obj['run']==I['run']
assert [m['message_order'] for m in obj['messages']]==list(range(1,10))
assert [d['delivery_id'] for d in obj['deliveries']]==[d['delivery_id'] for d in S['deliveries']]
expected_req={(d['delivery_id'],r) for d in S['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in obj['requirement_checks']}==expected_req
for m in obj['messages']:
    orig=M[m['message_order']-1]
    assert all(m[k]==orig[k] for k in ['sent_at','received_at','responded_at','turn_ended_at'])
for prev,nxt in zip(obj['messages'],obj['messages'][1:]):
    assert stamp(prev['turn_ended_at'])<=stamp(nxt['sent_at'])
for d in obj['deliveries']:
    spec=next(s for s in S['deliveries'] if s['delivery_id']==d['delivery_id']);m=obj['messages'][spec['message_orders'][0]-1]
    assert d['window_opened_at']==m['received_at']
    assert d['cutoff_at']==(I['run']['ended_at'] if spec['deadline']['event']=='run_end' else m['turn_ended_at'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for r in d['stage_refs']:assert r['attempt_id'] in ids
    for a in (ids[r['attempt_id']] for r in d['stage_refs']):
        assert a['delivery_id']==d['delivery_id']
        for k in ['submitted_at','started_at','finished_at','result_observed_at']:
            if a[k]:assert stamp(d['window_opened_at'])<=stamp(a[k])<=stamp(d['cutoff_at']), (a['attempt_id'],k)
        if a['started_at'] and a['finished_at']:assert stamp(a['started_at'])<=stamp(a['finished_at'])
        if a['finished_at'] and a['result_observed_at']:assert stamp(a['finished_at'])<=stamp(a['result_observed_at'])
        if a['source_snapshot']!=d['source_snapshot']:assert a['attempt_id'] in ['t4-edit-rejected','compile_f17fd1373243989db47414a427398dea']
    for r in (r for r in obj['requirement_checks'] if r['delivery_id']==d['delivery_id']):assert r['source_snapshot']==d['source_snapshot']
taskids=[a['task_id'] for a in ids.values() if a['task_id']]
assert len(taskids)==len(set(taskids))==6
for t in obj['ab_cd_wait_traces']:
    assert t['attempt_id'] in ids and ids[t['attempt_id']]['task_id']==t['task_id'] and ids[t['attempt_id']]['stage']==t['stage']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert obj['completion_interceptions']['coverage']=='complete' and obj['completion_interceptions']['events']==[]
assert len(obj['summary']['message_response_seconds'])==len(obj['messages'])
assert len(obj['summary']['delivery_elapsed_seconds'])==len(obj['deliveries'])
assert len(obj['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert len({(u['session_id'],u['call_id']) for u in obj['model_usage']})==len(obj['model_usage'])
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
assert obj['summary']['wall_time_seconds']==elapsed(I['run']['started_at'],I['run']['ended_at'])
archive_unchanged=all(tree(B/d['path'])==json.loads((V/'snapshot-inspection.json').read_text())[d['delivery_id']]['files'] for d in I['delivery_snapshots'])
assert archive_unchanged
# Invoke only the existing read-only validator, not the collection runner or
# its reset/repair/marker workflow. It checks the exact same candidate against
# the original, unchanged case and event index.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as validate_archived_candidate
official_validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
validate_archived_candidate(obj,official_validator,I['run'],{m['message_order']:m for m in M},S,B,
    event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text()))
report=dict(output=str(out),schema_version=obj['schema_version'],schema_errors=errors,missing_evidence_files=missing,
    invalid_evidence_locators=loc_errors,evidence_references_checked=evidence_count,unique_evidence_files=len(paths),
    messages=len(obj['messages']),deliveries=len(obj['deliveries']),stage_attempts=len(ids),unique_platform_tasks=len(taskids),
    requirement_checks=len(obj['requirement_checks']),model_usage_calls=len(obj['model_usage']),
    references_and_windows_valid=True,all_known_stage_times_ordered=True,individual_call_submissions_verified=True,
    single_tool_event_refs_valid=True,all_action_refs_resolve=True,caller_read_only_validator_passed=True,
    summaries_cover_all_records=True,original_archives_unchanged=archive_unchanged)
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
assert not errors and not missing and not loc_errors
print(json.dumps(report,ensure_ascii=False,indent=2))
