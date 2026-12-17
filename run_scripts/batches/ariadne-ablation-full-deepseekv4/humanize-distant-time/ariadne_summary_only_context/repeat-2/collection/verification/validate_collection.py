import datetime as dt
import json
import re
import sys
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
sys.path.insert(0, str(V / 'collector-deps'))
import jsonschema

inp = json.loads((R / 'collection/collect-input.json').read_text())
data = json.loads(Path(inp['output_file']).read_text())
schema = json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
refs = []
def visit(obj):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            refs.append(obj)
        for value in obj.values():
            visit(value)
    elif isinstance(obj, list):
        for value in obj:
            visit(value)
visit(data)

def resolve(obj, pointer):
    for name, index in re.findall(r'\.([A-Za-z0-9_]+)|\[(\d+)\]', pointer):
        obj = obj[name] if name else obj[int(index)]
    return obj

for e in refs:
    p = R/e['path']
    assert p.exists() and e['locator'], e
    assert p.is_file(), e
    if e['origin'] == 'collector':
        assert p.resolve().is_relative_to(V.resolve()), ('independent evidence outside verification', e)
    else:
        assert p.resolve().is_relative_to(R.resolve()), ('run evidence outside this run', e)
    text = p.read_text()
    lines = text.splitlines()
    for first, last in re.findall(r'L(\d+)(?:-L?(\d+))?', e['locator']):
        assert 1 <= int(first) <= int(last or first) <= len(lines), e
    pointers = re.findall(r'\$(?:\.[A-Za-z0-9_]+|\[\d+\])*', e['locator'])
    if pointers:
        if p.suffix == '.jsonl':
            selected = re.findall(r'L(\d+)(?:-L?(\d+))?', e['locator'])
            rows = []
            for start, end in selected:
                rows += [json.loads(line) for line in lines[int(start)-1:int(end or start)]]
            for pointer in pointers:
                valid = False
                for row in rows:
                    try:
                        resolve(row, pointer)
                        valid = True
                    except (KeyError, IndexError, TypeError):
                        pass
                assert valid, e
        else:
            obj = json.loads(text)
            for pointer in pointers:
                resolve(obj, pointer)
    assert not (e['path'] == 'collection/tool-events.json' and e['origin'] == 'run')

attempts = {a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tool_index=json.loads(Path(inp['tool_events_file']).read_text())
indexed={(t['session_id'],t['turn_id'],t['call_id']):t for t in tool_index['records']}
local_time_checks=0
for a in data['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref')
    if not ref:
        continue
    key=(ref['session_id'],ref['turn_id'],ref['call_id'])
    assert key in indexed, a['attempt_id']
    record=indexed[key]
    if a['task_id']:
        continue
    if ref['scope']=='command_container':
        assert a['started_at'] is None and a['finished_at'] is None, ('complex command has exact stage times',a['attempt_id'])
        interval=a['parameters']['command_interval']
        submitted_ref=record['evidence']['submitted_at'][0]
        submitted=json.loads((R/submitted_ref['path']).read_text().splitlines()[submitted_ref['line']-1])
        assert submitted['payload']['call_id']==ref['call_id']
        assert interval['submitted_at']==submitted['timestamp']==a['submitted_at']
        completed_ref=record['evidence']['started_at'][0]
        completed=json.loads((R/completed_ref['path']).read_text().splitlines()[completed_ref['line']-1])
        payload=completed['payload']
        assert payload['item']['id']==ref['call_id'] and payload['item']['type']=='CommandExecution'
        for field,ms_field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
            expected=dt.datetime.fromtimestamp(payload[ms_field]/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
            assert interval[field]==expected, (a['attempt_id'],field)
        observed_ref=record['evidence']['result_observed_at'][0]
        observed=json.loads((R/observed_ref['path']).read_text().splitlines()[observed_ref['line']-1])
        assert observed['payload']['call_id']==ref['call_id']
        assert interval['result_observed_at']==observed['timestamp']==a['result_observed_at']
        local_time_checks+=1
    elif ref['scope']=='action_sequence':
        action_refs=a['parameters']['action_refs']
        assert len(action_refs)>1
        for action_ref in action_refs:
            assert (action_ref['session_id'],action_ref['turn_id'],action_ref['call_id']) in indexed
    else:
        assert record['scope_hint']=='stage_command', ('complex stage_command',a['attempt_id'])
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:
            assert a[field]==record[field], (a['attempt_id'],field)
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
for delivery in data['deliveries']:
    assert {ref['attempt_id'] for ref in delivery['stage_refs']} <= attempts.keys()
    assert any(e['path'] == 'collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence'])
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['stage'] == trace['stage'] and a['task_id'] == trace['task_id']
    for w in trace['waits']:
        assert w['lower_bound_seconds'] is None or w['upper_bound_seconds'] is None or w['lower_bound_seconds'] <= w['upper_bound_seconds']
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert a[key] is None or dt.datetime.fromisoformat(a[key].replace('Z','+00:00')) <= dt.datetime.fromisoformat(data['run']['ended_at'].replace('Z','+00:00')), (a['attempt_id'],key)
    if a['started_at'] and a['finished_at']:
        assert a['started_at'] <= a['finished_at']
    if a['finished_at'] and a['result_observed_at']:
        assert dt.datetime.fromisoformat(a['finished_at'].replace('Z','+00:00')) <= dt.datetime.fromisoformat(a['result_observed_at'].replace('Z','+00:00'))
criteria=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert len(data['messages']) == len(json.loads((R/'case_snapshot/case.json').read_text())['messages'])
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in criteria['deliveries']}
for d in criteria['deliveries']:
    actual=[q for q in data['requirement_checks'] if q['delivery_id']==d['delivery_id']]
    assert {q['requirement_id'] for q in actual} == set(d['requirement_ids']) and len(actual)==len(d['requirement_ids'])
assert len(data['summary']['stage_attempt_elapsed_seconds'])==len(attempts)
assert len(data['summary']['message_response_seconds'])==len(data['messages'])
assert len(data['summary']['delivery_elapsed_seconds'])==len(data['deliveries'])
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert data['run']==inp['run']
archived_input=json.loads((R/'evidences/collect-input.json').read_text())
assert archived_input['run']==inp['run']
assert archived_input['delivery_snapshots']==inp['delivery_snapshots']

def duration(left, right):
    if left is None or right is None:
        return None
    return round((dt.datetime.fromisoformat(right.replace('Z','+00:00'))-dt.datetime.fromisoformat(left.replace('Z','+00:00'))).total_seconds(),6)
summary=data['summary']
assert summary['wall_time_seconds']==duration(data['run']['started_at'],data['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':duration(m['sent_at'],m['responded_at'])} for m in data['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':duration(d['started_at'],d['finished_at'])} for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':duration(a['started_at'],a['finished_at'])} for a in data['stage_attempts']]
intervals=sorted((a['submitted_at'],a['finished_at'] or data['run']['ended_at']) for a in data['stage_attempts'] if a['task_id'])
merged=[]
for left,right in intervals:
    if not merged or left>merged[-1][1]:
        merged.append([left,right])
    else:
        merged[-1][1]=max(merged[-1][1],right)
assert summary['platform_wait_seconds']==round(sum(duration(left,right) for left,right in merged),6)
deliveries={d['delivery_id']:d for d in data['deliveries']}
for check in data['requirement_checks']:
    assert check['source_snapshot']==deliveries[check['delivery_id']]['source_snapshot']
for message in data['messages']:
    recorded=next(m for m in json.loads(Path(inp['messages_file']).read_text()) if m['message_order']==message['message_order'])
    for field in ['sent_at','received_at','responded_at']:
        assert message[field]==recorded.get(field)
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate, make_validator
recorded_messages={m['message_order']:m for m in json.loads(Path(inp['messages_file']).read_text())}
caller_validate(data,make_validator(schema),inp['run'],recorded_messages,criteria,R,event_index=tool_index)
report = {'schema_valid': True, 'caller_full_validation_passed':True, 'evidence_references_checked':len(refs), 'collector_evidence_boundary_checked':True, 'archived_runner_input_matches':True, 'mixed_local_command_intervals_verified_from_raw':local_time_checks, 'unique_platform_tasks':len(tasks), 'messages':len(data['messages']), 'deliveries':len(data['deliveries']), 'requirements':len(data['requirement_checks']), 'attempts':len(attempts), 'usage_turns':len(data['model_usage']), 'summary_computed':True, 'all_summary_values_recomputed':True, 'output_file':inp['output_file']}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
