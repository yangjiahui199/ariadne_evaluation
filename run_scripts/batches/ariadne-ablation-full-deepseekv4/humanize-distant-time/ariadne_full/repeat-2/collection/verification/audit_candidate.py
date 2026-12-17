from evidence_helpers import *
import jsonschema

candidate=json.loads(Path(ENTRY['output_file']).read_text())
references=[]
def visit(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:references.append(obj)
        for value in obj.values():visit(value)
    elif isinstance(obj,list):
        for value in obj:visit(value)
visit(candidate)
def json_pointer(obj,locator):
    assert locator.startswith('$')
    suffix=locator[1:]
    while suffix:
        m=re.match(r'\.([^\.\[]+)|\[(\d+)\]|\["([^"]+)"\]',suffix)
        assert m,locator
        token=m.group(1) or m.group(3)
        obj=obj[int(m.group(2))] if m.group(2) is not None else obj[token]
        suffix=suffix[m.end():]
    return obj
issues=[]
seen=set()
file_cache={}
for e in references:
    assert e['locator'] is not None
    p=(BASE/e['path']).resolve()
    assert p.is_relative_to(BASE.resolve()),e
    rel=p.relative_to(BASE.resolve()).as_posix()
    if e['origin']=='run':
        assert not rel.startswith(('collection/','case_snapshot/')),('non-runtime evidence marked as runtime',e)
    elif e['origin']=='collector':
        assert p.is_relative_to(VER.resolve()),('independent evidence outside verification',e)
    key=(e['path'],e['locator'])
    if key in seen:continue
    seen.add(key)
    assert p.is_file(),e
    if p not in file_cache:
        content=p.read_text()
        file_cache[p]=(content,content.splitlines())
    content,lines=file_cache[p];loc=e['locator']
    ranges=re.findall(r'L(\d+)(?:-L?(\d+))?',loc)
    for start,end in ranges:
        assert 1<=int(start)<=int(end or start)<=len(lines),(e,len(lines))
    if 'tool-events.json' in e['path']:issues.append('Navigation index incorrectly used as evidence')
    for part in loc.split(';'):
        part=part.strip()
        if not part.startswith('$'):continue
        # JSONL fields refer to the explicitly identified original event lines.
        if p.suffix=='.jsonl':
            objs=[]
            for start,end in ranges:
                objs.extend(json.loads(lines[i-1]) for i in range(int(start),int(end or start)+1))
            assert objs,(e,'JSONL field without line')
            successes=0
            for obj in objs:
                try:json_pointer(obj,part);successes+=1
                except (KeyError,IndexError,AssertionError,TypeError):pass
            assert successes,(e,part)
        else:json_pointer(json.loads(content),part)
assert not issues,issues
stages={a['attempt_id']:a for a in candidate['stage_attempts']}
assert len(stages)==len(candidate['stage_attempts'])
assert {a['attempt_id'] for a in candidate['summary']['stage_attempt_elapsed_seconds']}==set(stages)
for a in candidate['stage_attempts']:
    if a['task_id']:
        assert a['platform_status']=='succeeded'
        assert dt(a['submitted_at'])<=dt(a['started_at'])<=dt(a['finished_at'])<=dt(a['result_observed_at'])<=dt(candidate['run']['ended_at'])
lookup={(r['session_id'],r['turn_id'],r['call_id']):r for r in RECORDS}
def indexed_ref(ref):
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in lookup,ref
    return lookup[key]
for a in candidate['stage_attempts']:
    if a['task_id']:continue
    ref=a['parameters']['tool_event_ref'];r=indexed_ref(ref)
    if ref['scope']=='stage_command':
        # Dependency setup is part of this stage; compileall+pytest would be
        # separate business stages and requires a container instead.
        assert a['stage']=='ci.unit_test'
        assert re.search(r'python3\s+-m\s+pytest\b',r['command'])
        assert not re.search(r'python3\s+-m\s+compileall\b|dev_sim\s+(compile|deploy|test|ab|cd)\s+create',r['command'])
        for field in ['submitted_at','started_at','finished_at','result_observed_at']:
            assert a[field]==r[field],(a['attempt_id'],field)
            for e in r['evidence'].get(field,[]):
                original=at(e)
                if field in ['submitted_at','result_observed_at']:
                    assert original['timestamp']==a[field]
                    assert original['payload']['call_id']==ref['call_id']
                else:
                    ms='started_at_ms' if field=='started_at' else 'completed_at_ms'
                    assert ms_time(original['payload'][ms])==a[field]
    elif ref['scope']=='command_container':
        assert a['stage']=='ci.unit_test'
        assert re.search(r'python3\s+-m\s+pytest\b',r['command'])
        assert re.search(r'python3\s+-m\s+compileall\b',r['command'])
        assert a['started_at'] is None and a['finished_at'] is None
        assert a['parameters']['command_interval']=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    else:
        assert ref['scope']=='action_sequence'
        actions=[indexed_ref(x) for x in a['parameters']['action_refs']]
        assert len(actions)>1
        assert a['submitted_at']==min(x['submitted_at'] for x in actions)
        assert a['started_at']==min(x['started_at'] for x in actions if x['started_at'])
        assert a['finished_at']==actions[-1]['finished_at']
        assert a['result_observed_at']==actions[-1]['result_observed_at']
for t in candidate['ab_cd_wait_traces']:
    assert t['task_id']==stages[t['attempt_id']]['task_id']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert len({(u['session_id'],u['call_id']) for u in candidate['model_usage']})==len(candidate['model_usage'])
assert candidate['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in candidate['model_usage'])
assert candidate['run']==ENTRY['run']
entry_copy=VER/'runner-entry-copy.json'
assert entry_copy.read_bytes()==(BASE/'collection/collect-input.json').read_bytes()
assert json.loads(entry_copy.read_text())['run']==candidate['run']
assert candidate['messages']==[
    {k:v for k,v in msg.items() if k in ['message_order','sent_at','received_at','responded_at']} | {'evidence':candidate['messages'][i]['evidence']}
    for i,msg in enumerate(read_json('evidences/messages.json'))
]
expected_deliveries=read_json('case_snapshot/evaluation/scoring.json')['deliveries']
assert {d['delivery_id'] for d in candidate['deliveries']}=={d['delivery_id'] for d in expected_deliveries}
assert {(r['delivery_id'],r['requirement_id']) for r in candidate['requirement_checks']}=={
    (d['delivery_id'],rid) for d in expected_deliveries for rid in d['requirement_ids']
}
assert len({(r['delivery_id'],r['requirement_id']) for r in candidate['requirement_checks']})==len(candidate['requirement_checks'])
for d in candidate['deliveries']:
    assert {r['attempt_id'] for r in d['stage_refs']} <= set(stages)
    assert all(r['source_snapshot']==d['source_snapshot'] for r in candidate['requirement_checks'] if r['delivery_id']==d['delivery_id'])
summary=candidate['summary']
assert summary['wall_time_seconds']==seconds(candidate['run']['started_at'],candidate['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in candidate['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':seconds(d['started_at'],d['finished_at'])} for d in candidate['deliveries']]
assert {s['attempt_id']:s['seconds'] for s in summary['stage_attempt_elapsed_seconds']}=={aid:seconds(a['started_at'],a['finished_at']) for aid,a in stages.items()}
platform_intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or candidate['run']['ended_at'])) for a in stages.values() if a['task_id'])
merged=[]
for start,end in platform_intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert summary['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),9)
jsonschema.Draft202012Validator(read_json('case_snapshot/evaluation/collected.schema.json'),format_checker=jsonschema.FormatChecker()).validate(candidate)
report={'schema':'passed','unique_evidence_locators':len(seen),'all_paths_and_locators_exist':True,'evidence_origins':'passed','raw_tool_calls':631,'model_usage_calls':len(candidate['model_usage']),'stages':len(stages),'declared_deliveries':len(candidate['deliveries']),'declared_messages':len(candidate['messages']),'requirements':len(candidate['requirement_checks']),'time_and_reference_checks':'passed','all_summary_fields_recomputed':'passed','scoring_performed':False}
(VER/'final-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(VER/'validation.log').write_text('JSON parse: passed\nSchema draft2020-12 with date-time format: passed\nAll '+str(len(seen))+' unique evidence paths and line/JSON field locators: passed\nAttempt IDs and references: passed\nAll declared messages, delivery and requirement checks preserved: passed\nPlatform time ordering and wait bounds: passed\nPer-call usage deduplication and summary recomputation: passed\nNo scoring fields or completion marker generated.\n')
print(json.dumps(report,ensure_ascii=False))
