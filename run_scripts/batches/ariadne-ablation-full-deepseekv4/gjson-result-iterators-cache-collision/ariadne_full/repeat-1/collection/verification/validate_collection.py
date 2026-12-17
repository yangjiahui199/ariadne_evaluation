import json, pathlib, re, sys, datetime, collections

V=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(V/'validation-libs'))
import jsonschema
I=json.loads((V.parent/'collect-input.json').read_text())
R=pathlib.Path(I['run_dir'])
O=json.loads(pathlib.Path(I['output_file']).read_text())
S=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(O)
def t(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
assert O['run']==I['run']
raw_messages=json.loads(pathlib.Path(I['messages_file']).read_text())
assert [x['message_order'] for x in O['messages']]==[x['message_order'] for x in raw_messages]
case=json.loads((R/'case_snapshot/case.json').read_text())
assert [x['message_order'] for x in O['messages']]==[x['order'] for x in case['messages']]
for m,original in zip(O['messages'],raw_messages):
    for key in ['sent_at','received_at','responded_at']:
        assert m[key]==original.get(key)
assert [x['delivery_id'] for x in O['deliveries']]==[x['delivery_id'] for x in S['deliveries']]
assert len({a['attempt_id'] for a in O['stage_attempts']})==len(O['stage_attempts'])
attempts={a['attempt_id']:a for a in O['stage_attempts']}
indexed=json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
tool_calls={(x['session_id'],x['turn_id'],x['call_id']):x for x in indexed}
# This list comes from inspecting the archived command contents, not from adopting scope hints.
mixed_command_calls={tuple(indexed[n][k] for k in ['session_id','turn_id','call_id']) for n in [147,150,151,153,163,214,216]}
direct_command_calls={tuple(indexed[n][k] for k in ['session_id','turn_id','call_id']) for n in [152,154,217,218,223,259]}
command_timing_checked=0
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids)==len(set(task_ids))==6
for d,declared in zip(O['deliveries'],S['deliveries']):
    checks=[x for x in O['requirement_checks'] if x['delivery_id']==d['delivery_id']]
    assert {x['requirement_id'] for x in checks}==set(declared['requirement_ids'])
    assert len(checks)==len(declared['requirement_ids'])
    assert all(x['source_snapshot']==d['source_snapshot'] for x in checks)
    assert {x['attempt_id'] for x in d['stage_refs']}==set(attempts)
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and ref['reused_at'] is None
        assert a['delivery_id']==d['delivery_id']
    assert t(d['window_opened_at'])<=t(d['snapshot_at'])<=t(d['cutoff_at'])
    assert t(d['finished_at'])<=t(d['cutoff_at'])
    runner_snapshot=next(x for x in I['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])
    assert d['snapshot_at']==runner_snapshot['snapshot_at']
    assert d['window_opened_at']==I['run']['started_at']
    assert d['cutoff_at']==I['run']['ended_at']
for a in attempts.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]: assert t(O['run']['started_at'])<=t(a[key])<=t(O['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert t(a['started_at'])<=t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert t(a['finished_at'])<=t(a['result_observed_at'])
    if a['task_id']:
        assert a['platform_status']=='succeeded'
        assert a['parameters']['created_at']==a['submitted_at']
        assert a['parameters']['submission_command_interval']['submitted_at']
    ref=a['parameters'].get('tool_event_ref')
    if ref:
        key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
        assert key in tool_calls,(a['attempt_id'],'unmatched original tool call')
        original=tool_calls[key]
        if not a['task_id']:
            assert a['submitted_at']==original['submitted_at']
            if ref['scope']!='action_sequence':
                command_timing_checked+=1
                assert a['result_observed_at']==original['result_observed_at']
                if key in mixed_command_calls:
                    assert ref['scope']=='command_container',(a['attempt_id'],'mixed command declared exact stage')
                elif key in direct_command_calls:
                    assert ref['scope']=='stage_command',(a['attempt_id'],'direct stage command misclassified as mixed container')
                else:
                    raise AssertionError((a['attempt_id'],'local command has no inspected scope classification'))
                if ref['scope']=='command_container':
                    assert a['started_at'] is None and a['finished_at'] is None,(a['attempt_id'],'mixed command supplied exact stage timing')
                    interval=a['parameters']['command_interval']
                    assert interval=={k:original[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
                elif ref['scope']=='stage_command':
                    assert a['started_at']==original['started_at'] and a['finished_at']==original['finished_at']
            else:
                sequence=a['parameters']['action_sequence']
                assert sequence
                for action in sequence:
                    rr=action['tool_event_ref']; kk=tuple(rr[k] for k in ['session_id','turn_id','call_id'])
                    assert kk in tool_calls
                    assert action['interval']=={k:tool_calls[kk][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
                assert a['started_at']==sequence[0]['interval']['started_at']
                assert a['finished_at']==sequence[-1]['interval']['finished_at']
                assert a['result_observed_at']==sequence[-1]['interval']['result_observed_at']
for w in O['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert w['task_id']==a['task_id'] and w['stage']==a['stage']
    assert len({x['wait_id'] for x in w['waits']})==len(w['waits'])
    for x in w['waits']:
        assert x['started_at'] is None and x['finished_at'] is None
        assert x['lower_bound_seconds']<=x['upper_bound_seconds']
assert len({(u['session_id'],u['call_id']) for u in O['model_usage']})==len(O['model_usage'])
assert O['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in O['model_usage'])
assert {x['attempt_id'] for x in O['summary']['stage_attempt_elapsed_seconds']}==set(attempts)
def elapsed(left,right):return round((t(right)-t(left)).total_seconds(),9) if left and right else None
assert O['summary']['wall_time_seconds']==elapsed(O['run']['started_at'],O['run']['ended_at'])
assert O['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in O['messages']]
assert O['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in O['deliveries']]
assert O['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in O['stage_attempts']]
merged=[]
for left,right in sorted((t(a['submitted_at']),t(a['finished_at'])) for a in attempts.values() if a['task_id']):
    if merged and left<=merged[-1][1]:merged[-1][1]=max(right,merged[-1][1])
    else:merged.append([left,right])
assert O['summary']['platform_wait_seconds']==round(sum((right-left).total_seconds() for left,right in merged),9)
evidence_count=0
independent_count=0
file_cache={}
def walk(obj):
    global evidence_count, independent_count
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=set(obj):
            evidence_count+=1
            p=pathlib.Path(obj['path']);p=p if p.is_absolute() else R/p
            assert p.is_file(),str(p)
            p=p.resolve()
            if obj['origin']=='collector':
                independent_count+=1
                assert p.is_relative_to(V),('independent evidence outside verification',str(p))
            else:
                assert p.is_relative_to(R) and not p.is_relative_to(V),('run evidence outside original archive',str(p))
            loc=obj['locator'];assert loc
            assert obj['path']!='collection/tool-events.json'
            if p not in file_cache:file_cache[p]=p.read_text().splitlines()
            contents=file_cache[p]
            count=len(contents)
            for lo,hi in re.findall(r'L(\d+)(?:-L(\d+))?',loc):
                lo=int(lo);hi=int(hi) if hi else lo
                assert 1<=lo<=hi<=count,(obj['path'],loc,count)
            if loc.startswith('$'):
                j=json.loads('\n'.join(contents))
                for expr in loc.split(';'):
                    expr=expr.strip();value=j
                    for name,index in re.findall(r'\.([\w-]+)|\[(\d+)\]',expr):
                        value=value[name] if name else value[int(index)]
        for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for x in obj:walk(x)
walk(O)
report={'schema_errors':0,'association_errors':0,'evidence_locator_errors':0,'evidence_origin_boundary_errors':0,'command_timing_errors':0,'local_command_attempts_checked':command_timing_checked,'evidence_references_checked':evidence_count,'independent_evidence_references_checked':independent_count,'messages':len(O['messages']),'deliveries':len(O['deliveries']),'requirements':len(O['requirement_checks']),'stage_attempts':len(attempts),'platform_tasks':len(task_ids),'usage_calls':len(O['model_usage']),'completion_coverage':O['completion_interceptions']['coverage']}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
