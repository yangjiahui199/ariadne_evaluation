import json, re, datetime, hashlib
from pathlib import Path
import jsonschema

HERE=Path(__file__).resolve().parent
RUN=HERE.parent.parent
def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        assert k not in d, 'duplicate JSON key: '+k
        d[k]=v
    return d
inp=json.loads((RUN/'collection/collect-input.json').read_text())
out=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=strict_pairs)
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==inp['run']
scoring=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
case=json.loads((RUN/'case_snapshot/case.json').read_text())
assert [m['message_order'] for m in out['messages']]==[m['order'] for m in case['messages']]
assert [d['delivery_id'] for d in out['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
attempts={a['attempt_id']:a for a in out['stage_attempts']}
assert len(attempts)==len(out['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
for d in out['deliveries']:
    spec=next(s for s in scoring['deliveries'] if s['delivery_id']==d['delivery_id'])
    assert {a['requirement_id'] for a in out['requirement_checks'] if a['delivery_id']==d['delivery_id']}==set(spec['requirement_ids'])
    assert all(a['source_snapshot']==d['source_snapshot'] for a in out['requirement_checks'] if a['delivery_id']==d['delivery_id'])
    assert d['window_opened_at']==inp['run']['started_at'] and d['cutoff_at']==inp['run']['ended_at']
    assert all(r['attempt_id'] in attempts for r in d['stage_refs'])
    assert set(spec['required_stages']) <= {attempts[r['attempt_id']]['stage'] for r in d['stage_refs']}
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for w in out['ab_cd_wait_traces']:
    a=attempts[w['attempt_id']]
    assert a['task_id']==w['task_id'] and a['stage']==w['stage']
    for wait in w['waits']:
        assert wait['started_at'] is None and wait['finished_at'] is None
        assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']
usage_keys=[(u['session_id'],u['call_id']) for u in out['model_usage']]
assert len(usage_keys)==len(set(usage_keys))
assert out['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
assert {x['attempt_id'] for x in out['summary']['stage_attempt_elapsed_seconds']}==set(attempts)
assert {x['delivery_id'] for x in out['summary']['delivery_elapsed_seconds']}=={d['delivery_id'] for d in out['deliveries']}
assert {x['message_order'] for x in out['summary']['message_response_seconds']}=={m['message_order'] for m in out['messages']}
dt=lambda s:datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]: assert dt(a[k])<=dt(inp['run']['ended_at']), (a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
    if a['task_id'] and a['status']=='passed': assert a['platform_status']=='succeeded' and a['result_observed_at']
cache={};nrefs=0
verification_root=Path(inp['verification_dir']).resolve()
evidence_root=(RUN/'evidences').resolve()
json_field_refs=0
def field_exists(obj,expr):
    parts=re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]',expr)
    try:
        for key,index in parts:
            obj=obj[key] if key else obj[int(index)]
        return True
    except (KeyError,IndexError,TypeError):return False
def walk(x):
    global nrefs,json_field_refs
    if isinstance(x,dict):
        if set(x)=={'path','locator','origin','note'}:
            nrefs+=1;path=RUN/x['path'];assert path.is_file(),str(path);assert x['locator']
            if x['origin']=='run': assert path.resolve().is_relative_to(evidence_root),x['path']
            if x['origin']=='collector': assert path.resolve().is_relative_to(verification_root),x['path']
            if x['path'] not in cache:cache[x['path']]=path.read_text().splitlines()
            ls=cache[x['path']]
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                start=int(m.group(1));end=int(m.group(2) or start);assert 1<=start<=end<=len(ls),(x['path'],x['locator'],len(ls))
            expressions=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\])*',x['locator'])
            if expressions:
                if path.suffix=='.jsonl':
                    selected=[]
                    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',x['locator']):
                        start=int(m.group(1));end=int(m.group(2) or start);selected.extend(ls[start-1:end])
                    docs=[json.loads(l) for l in (selected or ls)]
                else:docs=[json.loads(path.read_text())]
                for expr in expressions:
                    assert any(field_exists(d,expr) for d in docs),(x['path'],x['locator'],expr)
                    json_field_refs+=1
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(out)
extract=json.loads((HERE/'runner-input-extract.json').read_text())
assert extract['run']==inp['run'] and extract['delivery_snapshots']==inp['delivery_snapshots']
assert extract['source']['path']=='collection/collect-input.json'
assert extract['source']['sha256']==hashlib.sha256((RUN/'collection/collect-input.json').read_bytes()).hexdigest()
actual_messages=json.loads(Path(inp['messages_file']).read_text())
for message in out['messages']:
    actual=next(m for m in actual_messages if m['message_order']==message['message_order'])
    assert all(message[k]==actual.get(k) for k in ['sent_at','received_at','responded_at'])
seconds=lambda a,b:round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
assert out['summary']['wall_time_seconds']==seconds(out['run']['started_at'],out['run']['ended_at'])
for m,s in zip(out['messages'],out['summary']['message_response_seconds']):assert s['seconds']==seconds(m['sent_at'],m['responded_at'])
for d,s in zip(out['deliveries'],out['summary']['delivery_elapsed_seconds']):assert s['seconds']==seconds(d['started_at'],d['finished_at'])
for a,s in zip(out['stage_attempts'],out['summary']['stage_attempt_elapsed_seconds']):assert s['seconds']==seconds(a['started_at'],a['finished_at'])
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or out['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
assert out['summary']['platform_wait_seconds']==round(sum((end-start).total_seconds() for start,end in merged),6)
raw_sessions={}
raw_path_rows={}
calls={}
items={}
responses={}
usage_records={}
for session in inp['sessions']:
    path=RUN/session['path']
    if path.suffix!='.jsonl':continue
    xs=[json.loads(l) for l in path.read_text().splitlines()]
    sid=session['session_id'];raw_sessions[sid]=xs;raw_path_rows[path.resolve()]=(sid,xs)
    for row in xs:
        payload=row.get('payload',{})
        if payload.get('type') in ['function_call','function_call_output']:
            meta=payload.get('internal_chat_message_metadata_passthrough',{})
            key=(sid,meta.get('turn_id'),payload['call_id'])
            if payload['type']=='function_call':calls[key]=row
            else:responses.setdefault(key,[]).append(row)
        if payload.get('type')=='item_completed':
            item=payload.get('item',{})
            if item.get('id'):items.setdefault((sid,payload.get('turn_id'),item['id']),[]).append(payload)
        if row['type']=='token_usage_record':
            usage_records[(sid,payload['turn_id']+':'+payload['response_id'])]=payload['usage']
for u in out['model_usage']:
    original=usage_records[(u['session_id'],u['call_id'])]
    assert all(u[k]==original.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'])
assert set(usage_keys)==set(usage_records)
iso=lambda ms:datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
for a in out['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref')
    if not ref:continue
    key=(ref['session_id'],ref['turn_id'],ref['call_id'])
    assert key in calls and key in responses
    def original_ref_covered(action):
        actionkey=(action['session_id'],action['turn_id'],action['call_id'])
        assert actionkey in calls and actionkey in responses
        selected=[]
        for e in a['evidence']:
            if e['origin']!='run' or (RUN/e['path']).suffix!='.jsonl':continue
            path=(RUN/e['path']).resolve()
            if path not in raw_path_rows:continue
            source_sid,source_rows=raw_path_rows[path]
            if source_sid!=action['session_id']:continue
            for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
                first=int(match.group(1));last=int(match.group(2) or first)
                selected.extend(source_rows[first-1:last])
        def matching(row,kind):
            payload=row.get('payload',{})
            return payload.get('type')==kind and payload.get('call_id')==action['call_id'] and payload.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==action['turn_id']
        assert any(matching(row,'function_call') for row in selected),(a['attempt_id'],action,'missing original function_call evidence')
        assert any(matching(row,'function_call_output') for row in selected),(a['attempt_id'],action,'missing original function_call_output evidence')
    original_ref_covered(ref)
    original=calls[key];observed=responses[key][-1]
    assert ref['scope'] in ['stage_command','command_container','action_sequence']
    if ref['scope']=='action_sequence':
        for action in a['parameters']['action_calls']:
            assert (action['session_id'],action['turn_id'],action['call_id']) in calls
            original_ref_covered(action)
        continue
    args=json.loads(original['payload']['arguments'])
    if a['task_id']:
        assert a['parameters']['cli_submitted_at']==original['timestamp']
        created=json.loads(observed['payload']['output'])
        assert created['id']==a['task_id'] and created['created_at']==a['submitted_at']
        terminal_found=False
        for e in a['evidence']:
            p=RUN/e['path']
            if p.suffix!='.jsonl' or not e['path'].startswith('evidences/trae/'):continue
            lines=p.read_text().splitlines()
            for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
                first=int(match.group(1));last=int(match.group(2) or first)
                for l in lines[first-1:last]:
                    row=json.loads(l);payload=row.get('payload',{})
                    if row.get('timestamp')!=a['result_observed_at'] or payload.get('type')!='function_call_output':continue
                    decoder=json.JSONDecoder();text=payload.get('output','');pos=0
                    while pos<len(text):
                        offset=text.find('{',pos)
                        if offset<0:break
                        try:obj,n=decoder.raw_decode(text[offset:]);pos=offset+n
                        except ValueError:pos=offset+1;continue
                        if obj.get('id')==a['task_id'] and obj.get('status')=='succeeded':
                            assert obj['started_at']==a['started_at'] and obj['finished_at']==a['finished_at']
                            terminal_found=True
        assert terminal_found,a['attempt_id']
    else:
        assert args['command']==a['parameters']['command']
        assert a['submitted_at']==original['timestamp'] and a['result_observed_at']==observed['timestamp']
        real=[p for p in items[key] if p.get('started_at_ms') is not None and p.get('completed_at_ms') is not None and p['item']['type']=='CommandExecution']
        assert real,a['attempt_id']
        start=min(iso(p['started_at_ms']) for p in real);end=max(iso(p['completed_at_ms']) for p in real)
        if ref['scope']=='command_container':
            assert a['started_at'] is None and a['finished_at'] is None
            assert a['parameters']['command_interval']=={'submitted_at':original['timestamp'],'started_at':start,'finished_at':end,'result_observed_at':observed['timestamp']}
        else:assert a['started_at']==start and a['finished_at']==end
for p in (RUN/'evidences/ariadne/sessions').glob('*/events.jsonl'):
    xs=[json.loads(l) for l in p.read_text().splitlines()];assert [x['seq'] for x in xs]==list(range(1,len(xs)+1))
report={'schema_valid':True,'duplicate_keys_absent':True,'run_identity_preserved':True,'planned_messages_and_deliveries_and_requirements_complete':True,'ids_and_references_valid':True,'platform_task_ids_unique':True,'time_associations_valid':True,'evidence_paths_and_line_locators_valid':True,'collector_evidence_under_verification':True,'original_evidence_under_run_evidences':True,'json_field_locators_valid':True,'json_field_reference_count':json_field_refs,'runner_input_extract_matches_original':True,'raw_tool_event_associations_valid':True,'all_tool_refs_and_action_refs_have_original_call_and_return_evidence':True,'platform_terminal_times_match_raw_responses':True,'model_usage_matches_all_raw_records':True,'evidence_reference_count':nrefs,'distinct_evidence_files':len(cache),'summary_complete_and_consistent':True,'output_sha256':hashlib.sha256(Path(inp['output_file']).read_bytes()).hexdigest()}
(HERE/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
