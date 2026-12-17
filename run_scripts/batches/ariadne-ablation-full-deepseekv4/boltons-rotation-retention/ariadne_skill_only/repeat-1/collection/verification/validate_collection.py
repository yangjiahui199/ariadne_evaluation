import json
from datetime import datetime
from pathlib import Path
import re
import sys

V=Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,str(V/'test-deps'))
from jsonschema import Draft202012Validator, FormatChecker

def unique_object(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate JSON key '+k
        d[k]=v
    return d

I=json.loads((B/'collection/collect-input.json').read_text())
original_input=json.loads((B/'evidences/collect-input.json').read_text())
assert original_input['run']==I['run']
assert original_input['delivery_snapshots']==I['delivery_snapshots']
data=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=unique_object,
                parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=list(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(data))
assert not errors, '\n'.join(str(e) for e in errors)
assert data['run']==I['run']
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
case=json.loads((B/'case_snapshot/case.json').read_text())
assert [m['message_order'] for m in data['messages']]==[m['order'] for m in case['messages']]
assert [d['delivery_id'] for d in data['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
required={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
assert {(x['delivery_id'],x['requirement_id']) for x in data['requirement_checks']}==required
aids={x['attempt_id']:x for x in data['stage_attempts']}
assert len(aids)==len(data['stage_attempts'])
tasks=[x['task_id'] for x in data['stage_attempts'] if x['task_id']]
assert len(tasks)==len(set(tasks))
usage=[(x['session_id'],x['call_id']) for x in data['model_usage']]
assert len(usage)==len(set(usage))
for d in data['deliveries']:
    assert d['cutoff_at']==data['run']['ended_at'] # this case explicitly chooses run_end
    assert d['snapshot_at']<=d['cutoff_at']
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in aids
        if ref['use']=='current':
            assert ref['reused_at'] is None
    for check in data['requirement_checks']:
        if check['delivery_id']==d['delivery_id']:
            assert check['source_snapshot']==d['source_snapshot']
for t in data['ab_cd_wait_traces']:
    a=aids[t['attempt_id']]
    assert t['task_id']==a['task_id'] and t['stage']==a['stage']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
for a in data['stage_attempts']:
    assert a['submitted_at'] is None or a['submitted_at']<=data['run']['ended_at']
    assert a['finished_at'] is None or a['finished_at']<=data['run']['ended_at']
    assert a['result_observed_at'] is None or a['result_observed_at']<=data['run']['ended_at']
    assert a['started_at'] is None or a['finished_at'] is None or a['started_at']<=a['finished_at']
    assert a['finished_at'] is None or a['result_observed_at'] is None or a['finished_at']<=a['result_observed_at']
tool_index=json.loads((B/'collection/tool-events.json').read_text())['records']
tool_calls={(r['session_id'],r['turn_id'],r['call_id']):r for r in tool_index}
local_scope_checks=[]
for a in data['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref')
    if not ref:
        assert a['stage']=='review' and a['attempt_id']=='local-completion-review-1', a['attempt_id']
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']
        events=a['parameters']['command_events']
        assert len(events)==32
        assert a['submitted_at']==events[0]['submitted_at']
        for event in events:
            cr=event['tool_event_ref']
            key=tuple(cr[k] for k in ['session_id','turn_id','call_id'])
            assert key in tool_calls and cr['scope']=='command_container'
            r=tool_calls[key]
            assert event['command']==r['command']
            assert event['submitted_at']==r['submitted_at'] and event['result_observed_at']==r['result_observed_at']
            assert event['command_interval']=={'started_at':r['started_at'],'finished_at':r['finished_at']}
            assert event['command_status']==r['status'] and event['command_exit_code']==r['exit_code']
        result_event=a['parameters']['business_result_observed_event']
        root_event=json.loads((B/result_event['path']).read_text().splitlines()[476])
        assert root_event['type']=='completion_gate.evaluated' and root_event['status']=='complete'
        assert a['result_observed_at']==root_event['created_at']
        local_scope_checks.append({'attempt_id':a['attempt_id'],'scope':'separate command containers; overall exact boundaries unknown','valid':True})
        continue
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in tool_calls, a['attempt_id']
    r=tool_calls[key]
    if a['task_id']:
        continue # platform timing is independently checked from task responses
    scope=ref['scope']
    if scope=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None, a['attempt_id']+': container time cannot be exact stage time'
        assert a['parameters']['command_interval']=={'started_at':r['started_at'],'finished_at':r['finished_at']}, a['attempt_id']
        assert a['submitted_at']==r['submitted_at'] and a['result_observed_at']==r['result_observed_at'], a['attempt_id']
    elif scope=='stage_command':
        # The sole direct local phase is the prescribed fileutils unit test;
        # setup and tail wrap that one phase. A sed/Python evidence pipeline
        # or build+test container must not use this scope.
        assert a['stage']=='ci.unit_test', a['attempt_id']
        assert 'python3 -m pytest -q tests/test_fileutils.py' in r['command'], a['attempt_id']
        assert 'tests/test_pathutils.py' not in r['command'], a['attempt_id']
        assert all(a[k]==r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']), a['attempt_id']
    elif scope=='action_sequence':
        assert a['parameters']['action_call_ids'], a['attempt_id']
        assert all((ref['session_id'],ref['turn_id'],cid) in tool_calls for cid in a['parameters']['action_call_ids']), a['attempt_id']
    else:
        raise AssertionError('unknown local scope '+scope)
    local_scope_checks.append({'attempt_id':a['attempt_id'],'scope':scope,'valid':True})
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert {x['message_order'] for x in data['summary']['message_response_seconds']}=={m['message_order'] for m in data['messages']}
assert {x['delivery_id'] for x in data['summary']['delivery_elapsed_seconds']}=={d['delivery_id'] for d in data['deliveries']}
assert {x['attempt_id'] for x in data['summary']['stage_attempt_elapsed_seconds']}==set(aids)

def sec(a,b):
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),9) if a and b else None

assert data['summary']['wall_time_seconds']==sec(data['run']['started_at'],data['run']['ended_at'])
assert data['summary']['message_response_seconds']==[
    {'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in data['messages']]
assert data['summary']['delivery_elapsed_seconds']==[
    {'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in data['deliveries']]
assert data['summary']['stage_attempt_elapsed_seconds']==[
    {'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in data['stage_attempts']]
intervals=sorted((a['submitted_at'],a['finished_at'] or data['run']['ended_at']) for a in data['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:
        merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:
        merged.append((start,end))
assert data['summary']['platform_wait_seconds']==round(sum(sec(start,end) for start,end in merged),9)

evidence_count=0
locators_checked=0
json_cache={}
line_counts={}
def walk(x):
    global evidence_count,locators_checked
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            evidence_count+=1
            p=B/x['path'];assert p.exists(), x
            assert p.is_file(), x
            if x['origin']=='collector':
                assert p.resolve().is_relative_to(V.resolve()), 'collector evidence outside verification: '+str(p)
            else:
                assert not p.resolve().is_relative_to(V.resolve()), 'collector file mislabeled as run evidence: '+str(p)
            loc=x['locator'];assert loc, x
            assert not (x['path']=='collection/tool-events.json' and x['origin']=='run'), x
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
                if str(p) not in line_counts:
                    line_counts[str(p)]=len(p.read_text().splitlines())
                count=line_counts[str(p)]
                assert 1<=int(m[1])<=count, x
                if m[2]:assert int(m[1])<=int(m[2])<=count, x
                locators_checked+=1
            # Each explicit JSON path is checked; prose after a path is a note.
            if p.suffix in ['.json','.stdout'] and '$' in loc:
                if str(p) not in json_cache:
                    json_cache[str(p)]=json.loads(p.read_text())
                root=json_cache[str(p)]
                for m in re.finditer(r'\$(?:\[\d+\]|\.[a-zA-Z_][a-zA-Z_0-9]*)*',loc):
                    value=root
                    for part in re.findall(r'\[(\d+)\]|\.([a-zA-Z_][a-zA-Z_0-9]*)',m[0]):
                        value=value[int(part[0])] if part[0] else value[part[1]]
                    locators_checked+=1
        for value in x.values():walk(value)
    elif isinstance(x,list):
        for value in x:walk(value)
walk(data)
result={'schema_valid':True,'identity_and_planned_items_preserved':True,
        'unique_attempt_task_usage_ids':True,'references_and_time_relations_valid':True,
        'evidence_paths_and_locators_valid':True,'evidence_reference_count':evidence_count,
        'collector_evidence_confined_to_verification':True,'summary_values_recomputed':True,
        'local_command_scopes_and_time_attribution_valid':True,'local_scope_checks':local_scope_checks,
        'locator_checks':locators_checked,'summary_covers_every_item':True,
        'output_file':I['output_file']}
(V/'validation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
