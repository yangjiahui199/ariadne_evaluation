from datetime import datetime
import json
from pathlib import Path
import re
import jsonschema

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
entry=json.loads((ROOT/'collection/collect-input.json').read_text())
output=Path(entry['output_file'])
def strict(p):
    def pairs(items):
        d={}
        for k,v in items:
            assert k not in d,('duplicate key',k)
            d[k]=v
        return d
    return json.loads(p.read_text(),object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
d=strict(output)
s=strict(ROOT/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).validate(d)
count=0
linecounts={}
filetexts={}
def resolve_json_path(value,path):
    assert path.startswith('$'),path
    values=[value]
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+|\*)\]',path[1:])
    assert ''.join('.'+k if k else '['+i+']' for k,i in tokens)==path[1:],path
    for key,index in tokens:
        next_values=[]
        for item in values:
            if key:
                assert isinstance(item,dict) and key in item,(path,key)
                next_values.append(item[key])
            elif index=='*':
                assert isinstance(item,list),path
                next_values.extend(item)
            else:
                assert isinstance(item,list) and int(index)<len(item),(path,index)
                next_values.append(item[int(index)])
        values=next_values
    return values
def walk(v):
    global count
    if isinstance(v,dict):
        if set(v)=={'path','locator','origin','note'}:
            p=(ROOT/v['path']).resolve();assert p.is_file(),p
            if v['origin']=='collector':
                assert p.is_relative_to(HERE.resolve()),('collector evidence outside verification',p)
            else:
                assert p.is_relative_to(ROOT.resolve()),('run evidence outside this run',p)
                assert p!=(ROOT/'collection/tool-events.json').resolve(),('navigation index used as run evidence',p)
            assert v['locator'],v
            if p not in filetexts:filetexts[p]=p.read_text()
            lines=filetexts[p].splitlines()
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',v['locator']):
                if p not in linecounts:linecounts[p]=len(p.read_text().splitlines())
                assert 1<=int(m[1])<=int(m[2] or m[1])<=linecounts[p],v
            paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:\d+|\*)\])*',v['locator'])
            if paths:
                selected=re.search(r'\bL(\d+)\b',v['locator'])
                document=json.loads(lines[int(selected[1])-1]) if selected else json.loads(filetexts[p])
                for path in paths:resolve_json_path(document,path)
            for symbol in re.findall(r'\btest_[A-Za-z_0-9]+',v['locator']):
                assert symbol in filetexts[p],(p,symbol)
            count+=1
        for x in v.values():walk(x)
    elif isinstance(v,list):
        for x in v:walk(x)
walk(d)
assert (HERE/'runner-input-evidence.json').read_bytes()==(ROOT/'collection/collect-input.json').read_bytes()
index=json.loads((ROOT/'collection/tool-events.json').read_text())['records']
tool_refs={(x['session_id'],x['turn_id'],x['call_id']):x for x in index}
def check_tool_refs(v):
    if isinstance(v,dict):
        if set(v)=={'session_id','turn_id','call_id','scope'}:
            key=(v['session_id'],v['turn_id'],v['call_id'])
            assert key in tool_refs,('unmatched tool_event_ref',v)
            assert v['scope'] in {'stage_command','command_container','action_sequence'}
            rec=tool_refs[key]
            for r in rec['evidence']['submitted_at']:
                event=json.loads((ROOT/r['path']).read_text().splitlines()[r['line']-1])
                assert event['payload']['type']=='function_call' and event['payload']['call_id']==v['call_id']
                assert event['timestamp']==rec['submitted_at']
        for x in v.values():check_tool_refs(x)
    elif isinstance(v,list):
        for x in v:check_tool_refs(x)
check_tool_refs(d)
rules=strict(ROOT/'case_snapshot/evaluation/scoring.json')
case=strict(ROOT/'case_snapshot/case.json')
assert d['run']==entry['run']
assert {x['message_order'] for x in d['messages']}=={x['order'] for x in case['messages']}
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in rules['deliveries']}
attempts={x['attempt_id']:x for x in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
tasks=[x['task_id'] for x in attempts.values() if x['task_id']]
assert len(tasks)==len(set(tasks))
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return (dt(b)-dt(a)).total_seconds() if a and b else None
for a in attempts.values():
    ts=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert ts==sorted(ts),(a['attempt_id'],ts)
    assert all(dt(d['run']['started_at'])<=t<=dt(d['run']['ended_at']) for t in ts)
    if not a['task_id']:
        params=a['parameters']
        reference=params.get('tool_event_ref')
        if reference and reference['scope']=='command_container':
            assert a['started_at'] is None and a['finished_at'] is None,('command interval used as exact stage timing',a['attempt_id'])
        if 'command_interval' in params:
            rec=tool_refs[(reference['session_id'],reference['turn_id'],reference['call_id'])]
            assert params['command_interval']=={k:rec[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            assert a['submitted_at']==rec['submitted_at'] and a['result_observed_at']==rec['result_observed_at']
            command=rec['command']
            complex_command=('<<' in command or 'python3 -m pip install' in command or 'python3 -m compileall' in command or command.count('python3 -m pytest')>1)
            if complex_command:
                assert reference['scope']=='command_container',('mixed/complex local command',a['attempt_id'])
                assert a['started_at'] is None and a['finished_at'] is None
for delivery in d['deliveries']:
    assert all(x['attempt_id'] in attempts for x in delivery['stage_refs'])
    assert len(delivery['stage_refs'])==len({x['attempt_id'] for x in delivery['stage_refs']})
    rule=next(x for x in rules['deliveries'] if x['delivery_id']==delivery['delivery_id'])
    assert rule['deadline']['event']=='run_end'
    assert delivery['cutoff_at']==d['run']['ended_at']
    assert dt(delivery['snapshot_at'])<=dt(delivery['cutoff_at'])
    checks=[x for x in d['requirement_checks'] if x['delivery_id']==delivery['delivery_id']]
    assert {x['requirement_id'] for x in checks}==set(rule['requirement_ids'])
    assert len(checks)==len(rule['requirement_ids'])
    assert all(x['source_snapshot']==delivery['source_snapshot'] for x in checks)
    assert any(x['path']=='collection/verification/ariadne-execution.json' and x['origin']=='collector' for x in delivery['evidence'])
for trace in d['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    for w in trace['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert d['completion_interceptions']['coverage']=='not_applicable'
assert not d['completion_interceptions']['events']
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
summary=d['summary']
assert summary['wall_time_seconds']==seconds(d['run']['started_at'],d['run']['ended_at'])
assert summary['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert {x['attempt_id'] for x in summary['stage_attempt_elapsed_seconds']}==set(attempts)
for v in summary['stage_attempt_elapsed_seconds']:
    a=attempts[v['attempt_id']]
    assert v['seconds']==seconds(a['started_at'],a['finished_at'])
for v in summary['message_response_seconds']:
    m=next(x for x in d['messages'] if x['message_order']==v['message_order'])
    assert v['seconds']==seconds(m['sent_at'],m['responded_at'])
for v in summary['delivery_elapsed_seconds']:
    delivery=next(x for x in d['deliveries'] if x['delivery_id']==v['delivery_id'])
    assert v['seconds']==seconds(delivery['started_at'],delivery['finished_at'])
assert len(summary['message_response_seconds'])==len(d['messages'])
assert len(summary['delivery_elapsed_seconds'])==len(d['deliveries'])
assert len(summary['stage_attempt_elapsed_seconds'])==len(attempts)
intervals=sorted((dt(x['submitted_at']),dt(x['finished_at'] or d['run']['ended_at'])) for x in attempts.values() if x['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert summary['platform_wait_seconds']==sum((end-start).total_seconds() for start,end in merged)
print('JSON parsed with duplicate-key and non-finite checks; schema v4 and date-time formats valid.')
print(f'{count} evidence references: all files and referenced line ranges exist; locators are non-null.')
print('Collector evidence is confined to verification; structured JSON paths and tool-event references resolve to original records.')
print('The archived runner input is byte-identical to collection/collect-input.json; no runner values were inferred or changed.')
print('All planned messages, declared deliveries and requirement IDs retained; task IDs and usage records deduplicated.')
print('Stage/delivery/wait associations, run cutoff, chronology and program-computed summary validated.')
print('Every local command container retains its original four command timestamps separately and supplies no exact internal-stage start/end.')
print('No score, completion count or completion marker emitted.')
