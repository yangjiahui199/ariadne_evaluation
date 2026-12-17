import pathlib,json,re,datetime,functools,jsonschema
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
j=json.load(open(V/'candidate.json'))
schema=json.load(open(B/'case_snapshot/evaluation/collected.schema.json'))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(j)
refs=[]
def walk(x):
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=set(x):refs.append(x)
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(j)
@functools.lru_cache(None)
def contents(p): return p.read_text()
for e in refs:
    p=(B/e['path']).resolve();assert p.is_file(),e
    assert p.is_relative_to(B.resolve()),('evidence outside this run',e)
    if e['origin']=='collector':
        assert p.is_relative_to(V.resolve()),('collector evidence outside verification',e)
    else:
        assert not p.is_relative_to((B/'collection').resolve()),('collection artifact mislabeled as run evidence',e)
    assert e['locator'] is not None,e
    nums=[int(n) for n in re.findall(r'\bL(\d+)',e['locator'])]
    if nums: assert max(nums)<=len(contents(p).splitlines()),(e,len(contents(p).splitlines()))
    assert not (e['origin']=='run' and e['path']=='collection/tool-events.json')
    # All structured JSON field locators used by this collector resolve in the referenced original object.
    loc=e['locator']
    if '.json'==p.suffix and loc.startswith('$'):
        obj=json.loads(contents(p))
        for path in loc.split(';'):
            path=path.strip()
            if not path.startswith('$'):continue
            tokens=re.findall(r'\.([a-zA-Z_][a-zA-Z0-9_]*)|\[(\d+)\]',path)
            current=obj
            for key,index in tokens:current=current[key] if key else current[int(index)]
attempt_ids=[a['attempt_id'] for a in j['stage_attempts']];assert len(attempt_ids)==len(set(attempt_ids))
task_ids=[a['task_id'] for a in j['stage_attempts'] if a['task_id']];assert len(task_ids)==len(set(task_ids))
for d in j['deliveries']:
    assert len(d['stage_refs'])==len(attempt_ids)
    assert all(r['attempt_id'] in attempt_ids for r in d['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
requirements=json.load(open(B/'case_snapshot/evaluation/scoring.json'))['deliveries']
assert {d['delivery_id'] for d in j['deliveries']}=={d['delivery_id'] for d in requirements}
assert {(c['delivery_id'],c['requirement_id']) for c in j['requirement_checks']}=={(d['delivery_id'],rid) for d in requirements for rid in d['requirement_ids']}
assert len(j['messages'])==1 and j['messages'][0]['message_order']==1
entry=json.load(open(B/'collection/collect-input.json'))
archived_entry=json.load(open(B/'evidences/collect-input.json'))
assert j['run']==entry['run']==archived_entry['run']
assert entry['delivery_snapshots']==archived_entry['delivery_snapshots']
for m in j['messages']:
    recorded=json.load(open(B/'evidences/messages.json'))[m['message_order']-1]
    for key in ['sent_at','received_at','responded_at']:assert m[key]==recorded.get(key)
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def sec(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
end=dt(j['run']['ended_at'])
records=json.load(open(entry['tool_events_file']))['records']
record_by_key={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}
def indexed_reference(ref):
    return record_by_key[(ref['session_id'],ref['turn_id'],ref['call_id'])]
for a in j['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]: assert dt(a[key])<=end,(a['attempt_id'],key)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    ref=a['parameters'].get('tool_event_ref')
    if ref:
        r=indexed_reference(ref)
        assert a['submitted_at']==r['submitted_at']
        scope=ref['scope']
        if scope=='action_sequence':
            assert a['stage'] in ['requirement_analysis','implementation','ci.rule_check','review'],('command stage cannot use action_sequence',a['attempt_id'])
            sequence=a['parameters']['action_sequence'];assert len(sequence)>=2
            first,last=indexed_reference(sequence[0]),indexed_reference(sequence[-1])
            assert first==r
            assert a['started_at']==first['started_at']
            assert a['finished_at']==last['finished_at']
            assert a['result_observed_at']==last['result_observed_at']
        elif scope=='stage_command':
            assert a['stage']!='prepare',('complex preparation command lacks internal timing',a['attempt_id'])
            assert r['scope_hint']=='stage_command',('indexed command needs business complexity review',a['attempt_id'])
            assert len(r['stage_hints'])==1,('mixed or unidentified command cannot provide exact stage timing',a['attempt_id'])
            for key in ['started_at','finished_at','result_observed_at']:assert a[key]==r[key],(a['attempt_id'],key)
            assert a['parameters']['command']==r['command']
        elif scope=='command_container':
            assert a['started_at'] is None and a['finished_at'] is None
            assert a['parameters'].get('interval_limitation')
            assert a['result_observed_at']==r['result_observed_at']
            assert a['parameters']['command']==r['command']
            interval=a['parameters']['command_interval']
            for key in ['submitted_at','started_at','finished_at','result_observed_at','exit_code']:assert interval[key]==r[key]
        else:raise AssertionError(('unknown scope',a['attempt_id'],scope))
for trace in j['ab_cd_wait_traces']:
    assert trace['attempt_id'] in attempt_ids
    matching=next(a for a in j['stage_attempts'] if a['attempt_id']==trace['attempt_id'])
    assert trace['task_id']==matching['task_id'] and trace['stage']==matching['stage']
    for w in trace['waits']:
        lo,hi=w['lower_bound_seconds'],w['upper_bound_seconds']
        if lo is not None and hi is not None:assert lo<=hi
assert j['summary']['wall_time_seconds']==sec(j['run']['started_at'],j['run']['ended_at'])
assert j['summary']['message_response_seconds']==[{'message_order':m['message_order'],'seconds':sec(m['sent_at'],m['responded_at'])} for m in j['messages']]
assert j['summary']['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':sec(d['started_at'],d['finished_at'])} for d in j['deliveries']]
assert j['summary']['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':sec(a['started_at'],a['finished_at'])} for a in j['stage_attempts']]
assert j['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in j['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in j['model_usage']})==len(j['model_usage'])
for u in j['model_usage']:
    e=u['evidence'][0]
    line=int(re.search(r'\bL(\d+)',e['locator']).group(1))
    original=json.loads(contents((B/e['path']).resolve()).splitlines()[line-1])['payload']
    assert u['session_id']==original['session_id']
    assert u['call_id']==original['turn_id']+'/'+original['response_id']
    for key in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert u[key]==original['usage'].get(key)
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at']) if a['finished_at'] else end) for a in j['stage_attempts'] if a['task_id'])
union=[]
for start,finish in intervals:
    if union and start<=union[-1][1]:union[-1]=(union[-1][0],max(finish,union[-1][1]))
    else:union.append((start,finish))
assert j['summary']['platform_wait_seconds']==round(sum((finish-start).total_seconds() for start,finish in union),6)
for c in j['requirement_checks']:
    delivery=next(d for d in j['deliveries'] if d['delivery_id']==c['delivery_id'])
    assert c['source_snapshot']==delivery['source_snapshot']
print('Schema validation: passed')
print('Evidence path, line and JSON field validation: passed; references:',len(refs))
print('Run evidence provenance and verification-only collector evidence: passed')
print('Delivery, requirement, attempt, task and usage references: passed')
print('Time boundaries, wait bounds and recomputed summaries: passed')
print('Every local stage scope and command/action-sequence timing association: passed')
print('Run:',j['run']['run_id'])
print('Messages:',len(j['messages']),'deliveries:',len(j['deliveries']),'attempts:',len(attempt_ids),'platform tasks:',len(task_ids))
print('Requirements:',[(x['requirement_id'],x['status']) for x in j['requirement_checks']])
print('AB/CD waits:',[(x['stage'],len(x['waits']),x['coverage']) for x in j['ab_cd_wait_traces']])
print('Model usage calls:',len(j['model_usage']),'total input plus output tokens:',j['summary']['total_tokens'])
print('No scores or completion marker generated.')
