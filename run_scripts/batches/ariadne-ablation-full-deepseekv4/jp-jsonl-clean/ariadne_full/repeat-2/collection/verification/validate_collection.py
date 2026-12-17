from evidence_lib import *
import jsonschema
from collections import Counter
from functools import reduce

def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key '+k)
        d[k]=v
    return d
c=json.load(open(INPUT['output_file']),object_pairs_hook=no_duplicates)
schema=json.load(open(RUN/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(c)
ids=[a['attempt_id'] for a in c['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[a['task_id'] for a in c['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))==6
score=json.load(open(RUN/'case_snapshot/evaluation/scoring.json'))
assert [d['delivery_id'] for d in c['deliveries']]==[d['delivery_id'] for d in score['deliveries']]
expected={(d['delivery_id'],rid) for d in score['deliveries'] for rid in d['requirement_ids']}
assert {(r['delivery_id'],r['requirement_id']) for r in c['requirement_checks']}==expected
assert [m['message_order'] for m in c['messages']]==[m['message_order'] for m in json.load(open(INPUT['messages_file']))]
assert c['run']==INPUT['run']
assert len(c['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert set(ids)=={r['attempt_id'] for r in c['summary']['stage_attempt_elapsed_seconds']}
assert c['summary']['wall_time_seconds']==elapsed(c['run']['started_at'],c['run']['ended_at'])
assert c['summary']['message_response_seconds']==[
    {'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])}
    for m in c['messages']]
assert c['summary']['delivery_elapsed_seconds']==[
    {'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])}
    for d in c['deliveries']]
platform_intervals=sorted((exact_seconds(a['submitted_at']),exact_seconds(a['finished_at'] or c['run']['ended_at']))
                          for a in c['stage_attempts'] if a['task_id'])
platform_union=[]
for start,end in platform_intervals:
    assert start<=end
    if platform_union and start<=platform_union[-1][1]:
        platform_union[-1]=(platform_union[-1][0],max(end,platform_union[-1][1]))
    else:platform_union.append((start,end))
expected_platform_wait=float(sum(end-start for start,end in platform_union))
assert c['summary']['platform_wait_seconds']==expected_platform_wait
for a,summary in zip(c['stage_attempts'],c['summary']['stage_attempt_elapsed_seconds']):
    assert summary['seconds']==elapsed(a['started_at'],a['finished_at'])
    if a['submitted_at'] and a['result_observed_at']:assert dt(a['submitted_at'])<=dt(a['result_observed_at'])<=dt(c['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])<=dt(c['run']['ended_at'])
for d in c['deliveries']:
    assert set(ids)=={r['attempt_id'] for r in d['stage_refs']}
    assert d['cutoff_at']==c['run']['ended_at'] # this case explicitly declares run_end
    assert dt(d['window_opened_at'])<=dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    assert any(e['path']==str(pathlib.Path(INPUT['ariadne_execution_file']).relative_to(RUN))
               and e['origin']=='collector' for e in d['evidence'])
deliveries={d['delivery_id']:d for d in c['deliveries']}
for check in c['requirement_checks']:
    assert check['source_snapshot']==deliveries[check['delivery_id']]['source_snapshot']
original_messages=json.load(open(INPUT['messages_file']))
for m,original in zip(c['messages'],original_messages):
    assert all(m[field]==original.get(field) for field in ['sent_at','received_at','responded_at'])
for w in c['ab_cd_wait_traces']:
    assert w['attempt_id'] in ids
    attempt=next(a for a in c['stage_attempts'] if a['attempt_id']==w['attempt_id'])
    assert (w['task_id'],w['stage'])==(attempt['task_id'],attempt['stage'])
    assert len(w['waits'])==len({x['wait_id'] for x in w['waits']})
    for x in w['waits']:
        assert x['started_at'] is None and x['finished_at'] is None
        assert x['lower_bound_seconds']<=x['upper_bound_seconds']
assert len(c['model_usage'])==len({(x['session_id'],x['call_id']) for x in c['model_usage']})
assert c['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in c['model_usage'])

checked_evidence=0
checked_line_refs=0
checked_json_refs=0
line_counts={}
contents={}
def resolve_json(root,locator):
    if locator=='$':return root
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',locator[1:])
    for key,index in tokens:root=root[key] if key else root[int(index)]
    return root
def walk(v):
    global checked_evidence,checked_line_refs,checked_json_refs
    if isinstance(v,dict):
        if {'path','locator','origin','note'}<=v.keys():
            checked_evidence+=1
            p=RUN/v['path'];assert p.is_file(),v
            if v['origin']=='collector':
                assert p.resolve().is_relative_to(pathlib.Path(INPUT['verification_dir']).resolve()),('Independent evidence outside verification',v)
            if v['origin']=='run':
                assert not p.resolve().is_relative_to(pathlib.Path(INPUT['verification_dir']).resolve()),('Collector evidence marked as run',v)
            assert v['locator']
            assert not v['path'].endswith('collection/tool-events.json')
            # Every line locator must exist in the referenced original file.
            if p not in line_counts:
                contents[p]=p.read_text().splitlines()
                line_counts[p]=len(contents[p])
            nlines=line_counts[p]
            for start,end in re.findall(r'\bL(\d+)(?:-L?(\d+))?',v['locator']):
                assert 1<=int(start)<=nlines,(v,nlines)
                if end:assert int(start)<=int(end)<=nlines,(v,nlines)
                checked_line_refs+=1
            json_refs=re.findall(r'\$(?:(?:\.[A-Za-z_][A-Za-z_0-9]*)|(?:\[\d+\]))*',v['locator'])
            if json_refs:
                if p.suffix=='.jsonl':
                    line_numbers=[]
                    for start,end in re.findall(r'\bL(\d+)(?:-L?(\d+))?',v['locator']):
                        line_numbers.extend(range(int(start),int(end or start)+1))
                    assert line_numbers,('JSONL field locator lacks line',v)
                    roots=[json.loads(contents[p][n-1]) for n in line_numbers]
                else:
                    roots=[json.loads('\n'.join(contents[p]))]
                for field in json_refs:
                    found=False
                    for root in roots:
                        try:resolve_json(root,field);found=True;break
                        except (KeyError,IndexError,TypeError):pass
                    assert found,('Missing JSON field',v,field)
                    checked_json_refs+=1
        for item in v.values():walk(item)
    elif isinstance(v,list):
        for item in v:walk(item)
walk(c)

# Match every local CommandExecution interval with the original event, without trusting hints.
for a in c['stage_attempts']:
    component_ref=a['parameters'].get('command_container_ref')
    tool_ref=a['parameters'].get('tool_event_ref') or component_ref
    if not tool_ref:continue
    x=next(x for x in RECORDS if all(x[k]==tool_ref[k] for k in ['session_id','turn_id','call_id']))
    if component_ref:
        assert 'tool_event_ref' not in a['parameters']
        assert component_ref['scope']=='command_container'
        assert a['started_at'] is None and a['finished_at'] is None
        assert a['parameters']['command_interval_scope']=='whole_command_only'
        assert len(a['parameters']['command_components'])>=2
        assert all(command in x['command'] for command in a['parameters']['command_components'])
        assert a['parameters']['command_interval']=={k:x[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    elif tool_ref['scope']=='command_container':
        assert x['scope_hint']=='command_container',('Direct stage command marked command_container',a['attempt_id'])
        assert a['started_at'] is None and a['finished_at'] is None
    elif tool_ref['scope']=='stage_command':
        assert x['scope_hint']=='stage_command',('Mixed command marked direct stage_command',a['attempt_id'])
        assert a['started_at']==x['started_at'] and a['finished_at']==x['finished_at']
    for e in x['evidence'].get('started_at',[]):
        event=raw(e['path'],e['line']);p=event.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('type')=='CommandExecution':
            for key,field in [('started_at_ms','started_at'),('completed_at_ms','finished_at')]:
                if key in p and a[field] and tool_ref['scope']=='stage_command':
                    observed=datetime.fromtimestamp(p[key]/1000,timezone.utc)
                    assert dt(a[field])==observed,(a['attempt_id'],key)
    submitted=x['evidence']['submitted_at'][0]
    assert a['submitted_at']==raw(submitted['path'],submitted['line'])['timestamp']
    if tool_ref['scope']=='stage_command' and a['result_observed_at']:
        assert any(raw(o['path'],o['line'])['timestamp']==a['result_observed_at'] for o in x['observations'])

# All platform time/parameter facts must be present in original create/get tool responses.
for a in c['stage_attempts']:
    if not a['task_id']:continue
    for field in ['submit_tool_event_ref','terminal_tool_event_ref']:
        ref=a['parameters'][field]
        x=next(x for x in RECORDS if all(x[k]==ref[k] for k in ['session_id','turn_id','call_id']))
        if field=='submit_tool_event_ref':
            assert a['submitted_at']==raw(x['evidence']['submitted_at'][0]['path'],x['evidence']['submitted_at'][0]['line'])['timestamp']
        else:
            matches=[]
            for out,e,original in outputs(x):
                for value in json_fragments(out):
                    if isinstance(value,dict) and value.get('id')==a['task_id'] and value.get('finished_at'):
                        matches.append((value,original['timestamp']))
            assert any(value['started_at']==a['started_at'] and value['finished_at']==a['finished_at']
                       and observed==a['result_observed_at'] for value,observed in matches)

# Archived call and session coverage audit.
raw_calls=set();sessions=set();tokens=0
for p in (RUN/'evidences/trae/sessions').rglob('*.jsonl'):
    sid=None
    for n,line in enumerate(p.read_text().splitlines(),1):
        v=json.loads(line);pl=v.get('payload',{})
        if v['type']=='session_meta':sid=pl['id'];sessions.add(sid)
        if pl.get('type')=='function_call':
            turn=pl.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')
            raw_calls.add((sid,turn,pl['call_id']))
        if pl.get('type')=='token_count':tokens+=1
index_calls={(x['session_id'],x['turn_id'],x['call_id']) for x in RECORDS}
assert raw_calls==index_calls,(len(raw_calls),len(index_calls))
assert len(sessions)==40
assert len(c['model_usage'])==tokens==497
ariadne=json.load(open(INPUT['ariadne_execution_file']))
events=[json.loads(l) for l in (RUN/('evidences/ariadne/sessions/'+ariadne['session_id']+'/events.jsonl')).read_text().splitlines()]
assert [v['seq'] for v in events]==list(range(1,len(events)+1))

result=dict(schema_validation='passed',reference_and_time_validation='passed',evidence_objects=checked_evidence,
            checked_line_locators=checked_line_refs,checked_json_field_locators=checked_json_refs,
            platform_wait_recomputed=expected_platform_wait,
            raw_tool_call_coverage={'archive_calls':len(raw_calls),'index_calls':len(index_calls),'match':True},
            sessions=len(sessions),model_calls=tokens,stage_attempts=len(ids),platform_tasks=len(tasks),
            requirement_statuses=dict(Counter(x['status'] for x in c['requirement_checks'])),summary=c['summary'])
json.dump(result,open(HERE/'validation-report.json','w'),ensure_ascii=False,indent=2,allow_nan=False)
print(json.dumps({k:v for k,v in result.items() if k!='summary'},ensure_ascii=False))
