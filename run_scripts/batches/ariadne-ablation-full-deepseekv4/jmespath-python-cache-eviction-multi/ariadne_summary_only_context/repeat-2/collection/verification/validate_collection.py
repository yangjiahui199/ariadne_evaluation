import json
import re
import shlex
from pathlib import Path
import jsonschema
from evidence_utils import *
from evidence_utils import output as raw_output

def reject_duplicates(pairs):
    value={}
    for key,item in pairs:
        assert key not in value, ('duplicate JSON key',key)
        value[key]=item
    return value

output=Path(INPUT['output_file'])
x=json.loads(output.read_text(),object_pairs_hook=reject_duplicates,parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==INPUT['run']
assert [m['message_order'] for m in x['messages']]==list(range(1,10))
assert [d['delivery_id'] for d in x['deliveries']]==[d['delivery_id'] for d in json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']]
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
assert len({a['task_id'] for a in x['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in x['stage_attempts'])
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert len({e['event_id'] for e in x['completion_interceptions']['events']})==len(x['completion_interceptions']['events'])
specs=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
expected_checks={(d['delivery_id'],requirement) for d in specs for requirement in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in x['requirement_checks']}==expected_checks
assert len(expected_checks)==len(x['requirement_checks'])
assert x['summary']['wall_time_seconds']==seconds(x['run']['started_at'],x['run']['ended_at'])
for m,original in zip(x['messages'],MESSAGES):
    for field in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert m[field]==original[field]
    response=json.loads((RUN/f'evidences/commands/turn-{m["message_order"]:02d}.stdout').read_text())['result']
    assert response['session_id']==original['session_id'] and response['turn']['turn_id']==original['turn_id']
for d,spec in zip(x['deliveries'],specs):
    order=spec['message_orders'][0];original=MESSAGES[order-1]
    assert d['window_opened_at']==original['received_at']
    assert d['cutoff_at']==(x['run']['ended_at'] if order==9 else original['turn_ended_at'])
    snapshot=next(s for s in INPUT['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    assert d['snapshot_at']==snapshot['snapshot_at']
for d in x['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for reference in d['stage_refs']:
        assert reference['attempt_id'] in attempts
        if reference['use']=='current':assert attempts[reference['attempt_id']]['delivery_id']==d['delivery_id']
    if d['finished_at']:assert dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in x['stage_attempts']:
    if a['message_order']:
        m=MESSAGES[a['message_order']-1]
        for field in ['submitted_at','result_observed_at']:
            if a[field]:assert dt(m['received_at'])<=dt(a[field])<=dt(m['turn_ended_at']),(a['attempt_id'],field)
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),(a['attempt_id'],'observation precedes finish')
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
for c in x['requirement_checks']:
    d=next(d for d in x['deliveries'] if d['delivery_id']==c['delivery_id'])
    assert c['source_snapshot']==d['source_snapshot']
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert x['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert x['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert x['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]

tool_lookup={(r['session_id'],r['turn_id'],r['call_id']):r for r in INDEX}
def original_tool(ref):
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in tool_lookup,('unknown original tool reference',ref)
    r=tool_lookup[key]
    for field in ['submitted_at','result_observed_at']:
        source=r['evidence'].get(field,[])
        if source:
            event=raw(source[0]['path'])[source[0]['line']-1]
            assert event['timestamp']==r[field]
            assert event['payload']['call_id']==r['call_id']
    return r

def unit_command_business_actions(command):
    # Parse executable tokens, so a quoted command written by printf is not
    # counted as another test execution. Shell output formatting is not a
    # separate business action.
    lexer=shlex.shlex(command,posix=True,punctuation_chars=';&|')
    lexer.whitespace_split=True
    tokens=list(lexer)
    actions=[]
    for i,token in enumerate(tokens):
        following=tokens[i+1:i+9]
        if token in ['python','python3'] and following[:2]==['-m','unittest']:actions.append('unit_test')
        elif token in ['python','python3'] and following[:2]==['-m','pytest']:actions.append('unit_test')
        elif token in ['python','python3'] and following[:2]==['-m','coverage']:
            operation=following[2] if len(following)>2 else None
            if operation in ['run','report','json']:actions.append('coverage_'+operation)
        elif token=='coverage' and following and following[0] in ['run','report','json']:
            actions.append('coverage_'+following[0])
        elif token=='git' and following and following[0]=='diff':actions.append('rule_review')
    return actions

mixed_command_attempts=[]
for a in x['stage_attempts']:
    params=a['parameters']
    for field in ['tool_event_ref','create_tool_event_ref','terminal_observation_tool_event_ref']:
        if field in params:original_tool(params[field])
    for ref in params.get('actual_action_refs',[]):original_tool(ref)
    for interval in params.get('actual_action_intervals',[]):
        r=original_tool(interval)
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:assert interval[field]==r[field]
    if a['task_id'] is None and params.get('tool_event_ref'):
        ref=params['tool_event_ref'];r=original_tool(ref)
        if ref['scope'] in ['stage_command','command_container']:
            assert a['submitted_at']==r['submitted_at'] and a['result_observed_at']==r['result_observed_at']
            assert params['command_interval']=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
        if a['stage']=='ci.unit_test':
            actions=unit_command_business_actions(r['command'])
            mixed=len(actions)>1
            if mixed:
                assert ref['scope']=='command_container',(a['attempt_id'],'mixed command marked as stage_command',actions)
                assert a['started_at'] is None and a['finished_at'] is None,(a['attempt_id'],'mixed/complex command cannot supply exact stage timing')
                mixed_command_attempts.append(a['attempt_id'])
            elif ref['scope']=='stage_command':
                assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at']
        if ref['scope']=='command_container':assert a['started_at'] is None and a['finished_at'] is None
    if a['task_id']:
        folder={'ci.compile':'compile','ci.deploy':'deploy','ci.functional_test':'functional-test'}[a['stage']]
        base=RUN/f'evidences/dev-flow/ci-tests/{folder}/attempts/0001'
        create=json.loads((base/'create.json').read_text());terminal=json.loads((base/'get.json').read_text())
        for filename,ref in [('create.json',params['create_tool_event_ref']),('get.json',params['terminal_observation_tool_event_ref'])]:
            saved=json.loads((base/filename).read_text());responses=[]
            for line in raw_output(original_tool(ref)).splitlines():
                try:responses.append(json.loads(line))
                except ValueError:pass
            assert saved in responses,(a['attempt_id'],'saved response not found in original output')
        assert a['task_id']==create['id']==terminal['id']
        assert a['started_at']==terminal['started_at'] and a['finished_at']==terminal['finished_at']
        assert a['platform_status']==terminal['status']
        assert a['artifact_id']=='sim://artifacts/compile_ff418f4cfe711eae8f241d3ac683d423'
        if a['stage']=='ci.compile':assert terminal['result']['ref']==a['source_snapshot'] and terminal['result']['artifact']==a['artifact_id']
        if a['stage']=='ci.deploy':assert terminal['result']['artifact']==a['artifact_id'] and terminal['result']['healthy'] is True
        if a['stage']=='ci.functional_test':assert terminal['result']['verdict']=='passed' and terminal['result']['suite']=='jmespath-python-cache-eviction-multi-regression'
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else dt(x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert x['summary']['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)

root_path=next((RUN/'evidences/ariadne/sessions').glob('*/events.jsonl'))
root_events=raw(str(root_path.relative_to(RUN)))
assert [event['seq'] for event in root_events]==list(range(1,len(root_events)+1))
observed_interceptions={e['completion_gate_id']:e for e in root_events if e['type']=='completion_gate.evaluated' and e['status']=='incomplete_continue'}
assert {e['event_id'] for e in x['completion_interceptions']['events']}==set(observed_interceptions)
for event in x['completion_interceptions']['events']:
    assert event['occurred_at']==observed_interceptions[event['event_id']]['created_at']
linkage=json.loads((HERE/'model-linkage-audit.json').read_text())
assert not linkage['missing_usage_sessions'] and not linkage['unreferenced_archived_sessions']
assert {u['session_id'] for u in x['model_usage']}=={r['agent_session_id'] for r in linkage['references']}

evidence_count=0
line_counts={}
def validate_evidence(obj):
    global evidence_count
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            evidence_count+=1
            p=RUN/obj['path']
            assert p.is_file(),('missing evidence',obj)
            assert obj['locator'],('missing locator',obj)
            if obj['path'].startswith('collection/'):
                assert obj['origin']=='collector',('collector evidence mislabeled',obj)
            assert obj['path']!='collection/tool-events.json'
            for start,end in re.findall(r'L(\d+)(?:-L(\d+))?',obj['locator']):
                if obj['path'] not in line_counts:line_counts[obj['path']]=len(p.read_text().splitlines())
                n=line_counts[obj['path']]
                assert 1<=int(start)<=n,(obj,n)
                if end:assert int(start)<=int(end)<=n,(obj,n)
            # Validate every actual JSON field locator, including fields on a
            # cited JSONL event, rather than just checking file existence.
            for locator in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',obj['locator']):
                if p.suffix=='.jsonl':
                    cited=re.search(r'L(\d+)',obj['locator'])
                    assert cited,('JSONL field without event line',obj)
                    value=raw(obj['path'])[int(cited.group(1))-1]
                else:value=json.loads(p.read_text())
                for key,index in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',locator):
                    value=value[key] if key else value[int(index)]
        else:
            for value in obj.values():validate_evidence(value)
    elif isinstance(obj,list):
        for value in obj:validate_evidence(value)
validate_evidence(x)
result={'schema_valid':True,'duplicate_keys':False,'evidence_paths_and_line_locators_valid':True,
        'ids_and_references_valid':True,'windows_and_observation_times_valid':True,'summaries_recomputed':True,
        'evidence_count':evidence_count,'messages':len(x['messages']),'deliveries':len(x['deliveries']),
        'stage_attempts':len(x['stage_attempts']),'requirement_checks':len(x['requirement_checks']),
        'model_usage_records':len(x['model_usage']),'known_total_tokens':x['summary']['total_tokens'],
        'mixed_command_timing_verified':mixed_command_attempts,'json_field_locators_valid':True,
        'raw_tool_associations_valid':True,'platform_responses_verified':True,'cost_and_gate_coverage_verified':True,
        'output_sha256':__import__('hashlib').sha256(output.read_bytes()).hexdigest()}
(HERE/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
