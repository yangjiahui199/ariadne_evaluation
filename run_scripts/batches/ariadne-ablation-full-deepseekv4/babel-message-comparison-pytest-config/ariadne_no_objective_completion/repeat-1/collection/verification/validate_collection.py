from evidence_helpers import *
import jsonschema, collections
output_path=pathlib.Path(INPUT['output_file'])
x=json.loads(output_path.read_text())
schema=json.loads((P/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
assert x['run']==INPUT['run']
assert len(x['messages'])==len(json.loads((P/'case_snapshot/case.json').read_text())['messages'])
ids=[a['attempt_id'] for a in x['stage_attempts']]
assert len(ids)==len(set(ids))
taskids=[a['task_id'] for a in x['stage_attempts'] if a['task_id']]
assert len(taskids)==len(set(taskids))
native_taskfiles=list((P/'evidences/dev-sim-data/tasks').rglob('*.json'))
native_ids=set()
for q in native_taskfiles:
    obj=json.loads(q.read_text())
    if isinstance(obj,dict) and obj.get('id'):native_ids.add(obj['id'])
assert set(taskids)==native_ids, (set(taskids),native_ids)
expected=json.loads((P/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert [d['delivery_id'] for d in x['deliveries']]==[d['delivery_id'] for d in expected]
for d in x['deliveries']:
    assert all(r['attempt_id'] in ids for r in d['stage_refs'])
    assert d['cutoff_at']==INPUT['run']['ended_at']
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for d in expected:
    assert {c['requirement_id'] for c in x['requirement_checks'] if c['delivery_id']==d['delivery_id']}==set(d['requirement_ids'])
for a in x['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert dt(a[key])<=dt(INPUT['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
    if a['task_id']:
        if a['status']=='passed':assert a['platform_status']=='succeeded',(a['attempt_id'],'passed business result conflicts with platform status')
        api=[]
        for i in range(len(RECORDS)):
            if not RECORDS[i]['result_observed_at']:continue
            for obj in platform_api_objects(i):
                if obj['id']==a['task_id'] and dt(RECORDS[i]['result_observed_at'])<=dt(x['run']['ended_at']):api.append((i,obj))
        assert api,(a['attempt_id'],'no actual API observations')
        api.sort(key=lambda item:dt(RECORDS[item[0]]['result_observed_at']))
        index,latest=api[-1]
        assert a['platform_status']==latest['status'],(a['attempt_id'],'latest actual platform status mismatch')
        assert a['parameters']['latest_platform_status_observed_at']==RECORDS[index]['result_observed_at']
        full=[(i,o) for i,o in api if o.get('status') in ['succeeded','failed','canceled'] and 'result' in o]
        assert full,(a['attempt_id'],'no terminal business result')
        index,terminal=full[0]
        assert a['result_observed_at']==RECORDS[index]['result_observed_at']
        assert a['started_at']==terminal['started_at'] and a['finished_at']==terminal['finished_at']
        assert a['parameters']['platform_result']==terminal['result']
        start_index=next(i for i,r in enumerate(RECORDS) if r['session_id']==a['parameters']['tool_event_ref']['session_id'] and r['turn_id']==a['parameters']['tool_event_ref']['turn_id'] and r['call_id']==a['parameters']['tool_event_ref']['call_id'])
        assert a['submitted_at']==RECORDS[start_index]['submitted_at']
for trace in x['ab_cd_wait_traces']:
    assert trace['attempt_id'] in ids and trace['task_id'] in taskids
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usageids=[(u['session_id'],u['call_id']) for u in x['model_usage']]
assert len(usageids)==len(set(usageids))
assert x['summary']['total_tokens']==sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in x['model_usage'])
assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(ids)
assert x['summary']['wall_time_seconds']==delta(x['run']['started_at'],x['run']['ended_at'])
assert x['summary']['message_response_seconds']==[dict(message_order=m['message_order'],seconds=delta(m['sent_at'],m['responded_at'])) for m in x['messages']]
assert x['summary']['delivery_elapsed_seconds']==[dict(delivery_id=d['delivery_id'],seconds=delta(d['started_at'],d['finished_at'])) for d in x['deliveries']]
assert x['summary']['stage_attempt_elapsed_seconds']==[dict(attempt_id=a['attempt_id'],seconds=delta(a['started_at'],a['finished_at'])) for a in x['stage_attempts']]
intervals=sorted((instant_ns(a['submitted_at']),instant_ns(a['finished_at'] or x['run']['ended_at'])) for a in x['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
assert x['summary']['platform_wait_seconds']==sum(b-a for a,b in merged)/1_000_000_000
evidence_count=0
line_counts={}
parsed_json={}
json_locator_count=0
def json_path_exists(obj,path):
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[([0-9]+|\*)\]',path[1:])
    current=[obj]
    for name,index in tokens:
        next_values=[]
        for value in current:
            if name:
                if isinstance(value,dict) and name in value:next_values.append(value[name])
            elif isinstance(value,list):
                if index=='*':next_values.extend(value)
                elif int(index)<len(value):next_values.append(value[int(index)])
        if not next_values:return False
        current=next_values
    return bool(current)
def walk(value):
    global evidence_count,json_locator_count
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=set(value):
            evidence_count+=1
            path=P/value['path'];assert path.is_file(),str(path)
            assert value['locator']
            assert value['path']!='collection/tool-events.json'
            if str(path) not in line_counts:line_counts[str(path)]=len(path.read_text().splitlines())
            nlines=line_counts[str(path)]
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',value['locator']):
                start=int(m[1]);end=int(m[2] or m[1]);assert 1<=start<=end<=nlines,(value,nlines)
            json_paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[(?:[0-9]+|\*)\])*',value['locator'])
            for json_path in json_paths:
                key=(str(path),value['locator'].split(';')[0] if path.suffix=='.jsonl' else None)
                if key not in parsed_json:
                    if path.suffix=='.jsonl':
                        line_match=re.search(r'\bL(\d+)\b',value['locator']);assert line_match,(value,'JSONL JSON path needs an actual line')
                        parsed_json[key]=json.loads(lines(str(path.relative_to(P)))[int(line_match[1])-1])
                    else:parsed_json[key]=json.loads(path.read_text())
                assert json_path_exists(parsed_json[key],json_path),(value,'JSON field locator does not exist',json_path)
                json_locator_count+=1
            if value['origin']=='collector':assert str(path.resolve()).startswith(str(V)+'/' )
        for v in value.values():walk(v)
    elif isinstance(value,list):
        for v in value:walk(v)
walk(x)
report=dict(schema_valid=True,run_identity_matches=True,planned_messages=len(x['messages']),deliveries=len(x['deliveries']),requirement_checks=len(x['requirement_checks']),stage_attempts=len(ids),platform_task_count=len(taskids),all_archived_platform_tasks_accounted_for=True,platform_business_and_status_consistent=True,platform_status_uses_actual_api_responses=True,summary_recomputed=True,unique_model_calls=len(usageids),evidence_references_checked=evidence_count,json_field_locators_checked=json_locator_count,all_evidence_files_and_line_ranges_exist=True,completion_coverage=x['completion_interceptions']['coverage'],no_scores_emitted=not any(k in x for k in ['score','points','metrics']),output_file=str(output_path))
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
