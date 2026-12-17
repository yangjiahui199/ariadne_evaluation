import pathlib, json, sys, re, datetime as dt, collections, hashlib, functools
V=pathlib.Path(__file__).resolve().parent
if sys.version_info[:2]==(3,13):sys.path.insert(0,str(V/'validator-deps'))
import jsonschema
B=V.parents[1]
I=json.loads((B/'collection/collect-input.json').read_text())
P=pathlib.Path(I['output_file'])
def reject_duplicates(pairs):
    d={}
    for k,v in pairs:
        assert k not in d,('duplicate key',k)
        d[k]=v
    return d
D=json.loads(P.read_text(),object_pairs_hook=reject_duplicates,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(D)
assert D['run']==I['run']
score=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in D['deliveries']}=={d['delivery_id'] for d in score['deliveries']}
assert {(c['delivery_id'],c['requirement_id']) for c in D['requirement_checks']}=={(d['delivery_id'],r) for d in score['deliveries'] for r in d['requirement_ids']}
assert {m['message_order'] for m in D['messages']}=={1}
planned=json.loads((B/'case_snapshot/case.json').read_text())['messages']
assert {m['message_order'] for m in D['messages']}=={m['order'] for m in planned}
runner_messages=json.loads(pathlib.Path(I['messages_file']).read_text())
for m in D['messages']:
    source=next(x for x in runner_messages if x['message_order']==m['message_order'])
    assert all(m[k]==source.get(k) for k in ['sent_at','received_at','responded_at'])
audit=json.loads((V/'runner-input-audit.json').read_text())
assert audit['run']==I['run'] and audit['delivery_snapshots']==I['delivery_snapshots']
assert audit['source']['sha256']==hashlib.sha256((B/audit['source']['path']).read_bytes()).hexdigest()
attempts={a['attempt_id']:a for a in D['stage_attempts']}
assert len(attempts)==len(D['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))==6
for d in D['deliveries']:
    assert all(r['attempt_id'] in attempts for r in d['stage_refs'])
    assert all(r['use']=='current' and r['reused_at'] is None for r in d['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    assert all(c['source_snapshot']==d['source_snapshot'] for c in D['requirement_checks'] if c['delivery_id']==d['delivery_id'])
for t in D['ab_cd_wait_traces']:
    assert t['task_id']==attempts[t['attempt_id']]['task_id']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
def when(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,b):return round((when(b)-when(a)).total_seconds(),9) if a and b else None
records=json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
tool_records={(r['session_id'],r['turn_id'],r['call_id']):r for r in records}
def resolve_tool(ref):
    assert ref['scope'] in ['stage_command','command_container','action_sequence']
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in tool_records,key
    return tool_records[key]
@functools.lru_cache(None)
def file_lines(path):return (B/path).read_text().splitlines()
@functools.lru_cache(None)
def session_intervals(path):
    found=collections.defaultdict(list)
    for line in file_lines(path):
        e=json.loads(line);p=e.get('payload',{})
        if p.get('type')=='item_completed' and p.get('item',{}).get('id') and p.get('started_at_ms') is not None:
            def iso(ms):return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None
            found[p['item']['id']].append((iso(p['started_at_ms']),iso(p.get('completed_at_ms'))))
    return found
def original_interval(r):
    path=r['evidence']['submitted_at'][0]['path']
    found=session_intervals(path).get(r['call_id'],[])
    assert len(set(found))<=1,(r['call_id'],found)
    return found[0] if found else (None,None)
def raw_outputs(r):
    return '\n'.join(json.loads(file_lines(e['path'])[e['line']-1])['payload'].get('output','') for e in r['evidence'].get('result_observed_at',[]))
def objects(text):
    result=[]
    for line in text.splitlines():
        try:o=json.loads(line)
        except ValueError:continue
        if isinstance(o,dict):result.append(o)
    return result
for a in attempts.values():
    assert when(a['submitted_at'])<=when(D['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert when(a['started_at'])<=when(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert when(a['finished_at'])<=when(a['result_observed_at'])
    assert when(a['result_observed_at'])<=when(D['run']['ended_at'])
    p=a['parameters'];r=resolve_tool(p['tool_event_ref'])
    if a['task_id']:
        assert a['submitted_at']==r['submitted_at']
        assert any(o.get('id')==a['task_id'] for o in objects(raw_outputs(r)))
        terminal=resolve_tool(p['terminal_tool_event_ref'])
        assert a['result_observed_at']==terminal['result_observed_at']
        terminal_objects=[o for o in objects(raw_outputs(terminal)) if o.get('id')==a['task_id'] and o.get('status')=='succeeded' and o.get('result')]
        assert terminal_objects
        assert any(o.get('started_at')==a['started_at'] and o.get('finished_at')==a['finished_at'] for o in terminal_objects)
        for ob in p['observation_history']:
            rr=resolve_tool(ob['tool_event_ref'])
            assert ob['submitted_at']==rr['submitted_at'] and ob['result_observed_at']==rr['result_observed_at']
            assert any(o.get('id')==a['task_id'] and o.get('status')==ob['platform_status'] for o in objects(raw_outputs(rr)))
    elif 'action_sequence' in p:
        seq=p['action_sequence']
        for ref in seq:
            rr=resolve_tool(ref);start,end=original_interval(rr)
            assert ref['submitted_at']==rr['submitted_at'] and ref['result_observed_at']==rr['result_observed_at']
            assert ref['started_at']==start and ref['finished_at']==end
        assert a['submitted_at']==min(ref['submitted_at'] for ref in seq)
        assert a['started_at']==min(ref['started_at'] for ref in seq if ref['started_at'])
        assert a['finished_at']==max(ref['finished_at'] for ref in seq) if all(ref['finished_at'] for ref in seq) else a['finished_at'] is None
        assert a['result_observed_at']==max(ref['result_observed_at'] for ref in seq)
    else:
        assert a['submitted_at']==r['submitted_at'] and a['result_observed_at']==r['result_observed_at']
        start,end=original_interval(r)
        if 'command_interval' in p:
            assert p['command_interval']=={'started_at':start,'finished_at':end}
            if p.get('timing_scope')=='whole_command':
                assert a['started_at']==start and a['finished_at']==end
                assert a['stage']=='ci.local_validation'
                assert all(c['started_at'] is None and c['finished_at'] is None for c in p['component_results'])
            else:assert a['started_at'] is None and a['finished_at'] is None
        else:assert a['started_at']==start and a['finished_at']==end
evidence=[]
def walk(o):
    if isinstance(o,dict):
        if {'path','locator','origin','note'}<=set(o):evidence.append(o)
        for v in o.values():walk(v)
    elif isinstance(o,list):
        for v in o:walk(v)
walk(D)
seen=set();line_lengths={}
for e in evidence:
    p=(B/e['path']).resolve();assert p.is_file(),e
    assert e['locator'],e
    if e['origin']=='collector':assert p.is_relative_to(pathlib.Path(I['verification_dir']).resolve()),e
    else:assert p.is_relative_to((B/'evidences').resolve()) or p==B/'result.json',e
    assert e['path']!='collection/tool-events.json',e
    key=(e['path'],e['locator'])
    if key in seen:continue
    seen.add(key)
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
        if p not in line_lengths:line_lengths[p]=len(p.read_text().splitlines())
        length=line_lengths[p];start=int(m.group(1));end=int(m.group(2) or start)
        assert 1<=start<=end<=length,(e,length)
    # Resolve every explicit JSON locator, including fields inside cited JSONL rows.
    selectors=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[(?:\d+|\*)\])*',e['locator'])
    if selectors:
        if p.suffix=='.jsonl':
            line_refs=re.findall(r'\bL(\d+)',e['locator'])
            assert len(line_refs)==1,e
            roots=[json.loads(file_lines(str(p))[int(line_refs[0])-1])]
        else:roots=[json.loads(p.read_text())]
        for selector in selectors:
            values=roots
            for field,index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+|\*)\]',selector):
                selected=[]
                for value in values:
                    if field:
                        assert isinstance(value,dict) and field in value,(e,selector,field)
                        selected.append(value[field])
                    elif index=='*':
                        assert isinstance(value,list),(e,selector)
                        selected.extend(value)
                    else:
                        assert isinstance(value,list) and int(index)<len(value),(e,selector,index)
                        selected.append(value[int(index)])
                values=selected
summary=D['summary']
assert len(summary['message_response_seconds'])==len(D['messages'])
assert len(summary['delivery_elapsed_seconds'])==len(D['deliveries'])
assert {a['attempt_id'] for a in summary['stage_attempt_elapsed_seconds']}==set(attempts)
assert len({(u['session_id'],u['call_id']) for u in D['model_usage']})==len(D['model_usage'])
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in D['model_usage'])
assert summary['wall_time_seconds']==elapsed(D['run']['started_at'],D['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in D['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in D['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']]
intervals=sorted((when(a['submitted_at']),when(a['finished_at'] or D['run']['ended_at'])) for a in attempts.values() if a['task_id'])
union=[]
for start,end in intervals:
    if union and start<=union[-1][1]:union[-1][1]=max(end,union[-1][1])
    else:union.append([start,end])
assert summary['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in union),9)
for u in D['model_usage']:
    e=u['evidence'][0];n=int(re.search(r'\bL(\d+)',e['locator']).group(1))
    raw_usage=json.loads(file_lines(e['path'])[n-1])['payload']
    assert u['session_id']==raw_usage['session_id'] and u['call_id']==raw_usage['turn_id']+':'+raw_usage['response_id']
    assert all(u[k]==raw_usage['usage'].get(k) for k in ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'])
for trace in D['ab_cd_wait_traces']:
    attempt=attempts[trace['attempt_id']]
    seen_waits=set()
    for w in trace['waits']:
        assert w['wait_id'] not in seen_waits;seen_waits.add(w['wait_id'])
        rs=[r for r in records if r['call_id']==w['wait_id']]
        assert len(rs)==1
        r=rs[0];start,end=original_interval(r)
        assert when(attempt['submitted_at'])<=when(r['submitted_at'])<=when(attempt['result_observed_at'])
        assert float(re.search(r'\bsleep\s+(\d+)',r['command']).group(1))==w['requested_seconds']
        assert w['upper_bound_seconds']==elapsed(start,end)
        assert w['started_at'] is None and w['finished_at'] is None
ci_artifact=next(a['artifact_id'] for a in attempts.values() if a['stage']=='ci.compile')
assert all(a['artifact_id']==ci_artifact for a in attempts.values() if a['stage'] in ['ci.deploy','ci.functional_test','ab','cd'])
# Use the runner's read-only validation API, including its own scope checks.
# Do not call its collection CLI, preparation, repair, scoring, or marker paths.
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as runner_validate, make_validator
runner_validate(D,make_validator(schema),I['run'],{m['message_order']:m for m in runner_messages},score,B,
                event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text()))
report={'output_file':str(P),'schema_valid':True,'identities_and_references_valid':True,'evidence_files_and_line_locators_valid':True,
        'evidence_origin_boundaries_valid':True,'json_field_locators_valid':True,'raw_tool_times_and_results_valid':True,'summary_recomputed':True,
        'runner_full_read_only_validation_valid':True,
        'messages':len(D['messages']),'deliveries':len(D['deliveries']),'requirement_checks':len(D['requirement_checks']),
        'stage_attempts':len(D['stage_attempts']),'platform_tasks':len(tasks),'model_calls':len(D['model_usage']),
        'unique_evidence_locators_checked':len(seen),'summary':summary}
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='summary'},ensure_ascii=False,indent=2))
