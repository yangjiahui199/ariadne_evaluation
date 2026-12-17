import collections, datetime, hashlib, json, pathlib, re
import jsonschema

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
def pairs(items):
    result={}
    for key,value in items:
        assert key not in result, 'duplicate JSON key: '+key
        result[key]=value
    return result
def reject_constant(value): raise ValueError('non-JSON constant: '+value)
def read(path):
    return json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=reject_constant)
inp=read(V.parent/'collect-input.json')
output=pathlib.Path(inp['output_file'])
x=read(output)
schema=read(B/'case_snapshot/evaluation/collected.schema.json')
rules=read(B/'case_snapshot/evaluation/scoring.json')
case=read(B/'case_snapshot/case.json')
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
checks=['strict single JSON object and complete Schema v4: PASS']
assert x['run']==inp['run']
def instant(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def elapsed(a,z): return round((instant(z)-instant(a)).total_seconds(),6) if a and z else None
files={}
def content(path):
    if path not in files:files[path]=path.read_text()
    return files[path]
def jsonpath(root,path):
    assert path.startswith('$'),path
    pos=1;value=root
    while pos<len(path):
        m=re.match(r'\.([A-Za-z_][A-Za-z0-9_-]*)|\[(\d+)\]',path[pos:])
        assert m, 'unsupported JSON locator: '+path
        if m.group(1):value=value[m.group(1)]
        else:value=value[int(m.group(2))]
        pos+=len(m.group(0))
    return value
evidence=[]
refs=[]
def visit(obj,where='$'):
    if isinstance(obj,dict):
        if {'path','locator','origin','note'}<=set(obj):evidence.append((where,obj))
        if {'session_id','turn_id','call_id','scope'}<=set(obj):refs.append((where,obj))
        for key,value in obj.items():visit(value,where+'.'+key)
    elif isinstance(obj,list):
        for i,value in enumerate(obj):visit(value,where+'['+str(i)+']')
visit(x)
unique_evidence={}
for where,e in evidence:
    path=(B/e['path']).resolve()
    assert path.is_file(),(where,'evidence is not a file',path)
    assert path.is_relative_to(B.resolve()),(where,'evidence outside this run',path)
    if e['origin']=='collector':
        assert path.is_relative_to(V.resolve()),(where,'independent evidence outside verification',path)
    else:
        assert path.is_relative_to((B/'evidences').resolve()) or path==B.resolve()/'result.json',(where,'non-runtime evidence classified as run',path)
    assert path!=(V.parent/'tool-events.json').resolve(),(where,'index cited as evidence')
    assert e['locator'] and e['note'],where
    unique_evidence[(path,e['locator'])]=(where,e)
for (path,locator),(where,e) in unique_evidence.items():
    lines=content(path).splitlines();chosen=[]
    for a,z in re.findall(r'\bL(\d+)(?:-L(\d+))?',locator):
        a=int(a);z=int(z) if z else a
        assert 1<=a<=z<=len(lines),(where,path,locator,len(lines))
        chosen.extend(range(a,z+1))
    paths=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_-]*|\[\d+\])*',locator)
    if paths:
        if path.suffix=='.jsonl':
            assert chosen,(where,'JSONL locator needs actual lines')
            roots=[json.loads(lines[i-1]) for i in chosen]
        else:roots=[json.loads(content(path))]
        for field in paths:
            found=False
            for root in roots:
                try:jsonpath(root,field);found=True;break
                except (KeyError,IndexError,TypeError):pass
            assert found,(where,'JSON field absent',path,field,locator)
    else:
        assert chosen or locator.startswith('entire file'),(where,'locator neither field nor full file range')
checks.append(f'all {len(evidence)} evidence references: existing files, origin boundaries, actual line ranges and JSON fields: PASS')

facts=read(V/'runner-input-facts.json')
assert facts['run']==inp['run'] and facts['delivery_snapshots']==inp['delivery_snapshots']
assert facts['source']['sha256']==hashlib.sha256((V.parent/'collect-input.json').read_bytes()).hexdigest()
checks.append('runner entry facts copied exactly with source fingerprint, under verification: PASS')

index=read(V.parent/'tool-events.json')
indexed={(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
assert len(indexed)==len(index['records'])
def line_json(ref):return json.loads(content(B/ref['path']).splitlines()[ref['line']-1])
for where,ref in refs:
    key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in indexed,(where,'unmatched tool association',key)
    r=indexed[key]
    start=line_json(r['evidence']['submitted_at'][0])
    assert start['payload']['type']=='function_call' and start['payload']['call_id']==ref['call_id']
    for observed in r['evidence'].get('result_observed_at',[]):
        pl=line_json(observed)['payload']
        assert pl['type']=='function_call_output' and pl['call_id']==ref['call_id']
checks.append(f'all {len(refs)} tool references associated by session + turn + call to original calls/outputs: PASS')

original_messages=read(pathlib.Path(inp['messages_file']))
assert {m['message_order'] for m in x['messages']}=={m['order'] for m in case['messages']}
assert len(x['messages'])==len(case['messages'])
for m in x['messages']:
    original=next(v for v in original_messages if v['message_order']==m['message_order'])
    assert all(m[k]==original.get(k) for k in ['sent_at','received_at','responded_at'])
declared={d['delivery_id']:d for d in rules['deliveries']}
assert len(x['deliveries'])==len(declared)
assert {d['delivery_id'] for d in x['deliveries']}==set(declared)
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
requirement_pairs=[(r['delivery_id'],r['requirement_id']) for r in x['requirement_checks']]
expected_pairs={(d['delivery_id'],r) for d in rules['deliveries'] for r in d['requirement_ids']}
assert len(requirement_pairs)==len(expected_pairs) and set(requirement_pairs)==expected_pairs
snapshot_check=read(V/'snapshot-verification.json')
assert not any(snapshot_check[k] for k in ['missing_from_candidate','different_from_review','extra_candidate_files'])
for delivery in x['deliveries']:
    rule=declared[delivery['delivery_id']]
    assert rule['window_start']['event']=='run_start' and rule['deadline']['event']=='run_end'
    assert delivery['window_opened_at']==x['run']['started_at'] and delivery['cutoff_at']==x['run']['ended_at']
    archived=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==delivery['delivery_id'])
    assert delivery['snapshot_at']==archived['snapshot_at']
    assert delivery['source_snapshot']==snapshot_check['source_snapshot']
    assert any(e['origin']=='collector' and (B/e['path']).resolve()==pathlib.Path(inp['ariadne_execution_file']).resolve() for e in delivery['evidence'])
    assert {r['attempt_id'] for r in delivery['stage_refs']}==set(attempts)
    for ref in delivery['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and ref['reused_at'] is None and a['delivery_id']==delivery['delivery_id']
    for r in x['requirement_checks']:
        if r['delivery_id']==delivery['delivery_id']:assert r['source_snapshot']==delivery['source_snapshot']
    absent={s for s in rule['required_stages'] if not any(a['stage']==s and a['status']=='passed' for a in attempts.values())}
    assert absent=={'ab','cd'} and delivery['finished_at'] is None
checks.append('all planned messages, declared deliveries/requirements, snapshots, IDs and stage refs: PASS')

run_start=instant(x['run']['started_at']);run_end=instant(x['run']['ended_at'])
for a in attempts.values():
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert run_start<=instant(a[key])<=run_end,(a['attempt_id'],key)
    if a['finished_at'] and a['started_at']:assert instant(a['started_at'])<=instant(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert instant(a['finished_at'])<=instant(a['result_observed_at'])
    ref=a['parameters'].get('tool_event_ref')
    if ref:
        r=indexed[tuple(ref[k] for k in ['session_id','turn_id','call_id'])]
        assert a['submitted_at']==line_json(r['evidence']['submitted_at'][0])['timestamp']
        if ref['scope']=='command_container' and not a['task_id']:
            ci=a['parameters']['command_interval']
            assert all(ci[k]==r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'])
            if a['parameters'].get('interval_scope')=='whole_command':
                assert all(a[k]==r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'])
            else:assert a['started_at'] is None and a['finished_at'] is None
        if ref['scope']=='stage_command' and not a['task_id']:
            assert all(a[k]==r[k] for k in ['started_at','finished_at','result_observed_at'])
    if a['task_id']:
        endref=a['parameters']['terminal_observation_ref']
        r=indexed[tuple(endref[k] for k in ['session_id','turn_id','call_id'])]
        response=line_json(r['evidence']['result_observed_at'][0]);parts=[]
        for line in response['payload']['output'].splitlines():
            try:value=json.loads(line)
            except ValueError:continue
            if isinstance(value,dict) and value.get('id')==a['task_id']:parts.append(value)
        assert len(parts)==1
        result=parts[0]
        assert result['status']==a['platform_status']=='succeeded'
        assert all(a[k]==result[k] for k in ['started_at','finished_at'])
        assert a['result_observed_at']==response['timestamp']
        assert a['artifact_id']==x['deliveries'][0]['artifact_id']
        for k,v in result['parameters'].items():assert a['parameters'][k]==v
checks.append('all attempt times, mixed intervals and original platform terminal responses: PASS')

sumdata=x['summary']
assert sumdata['wall_time_seconds']==elapsed(x['run']['started_at'],x['run']['ended_at'])
assert sumdata['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in x['messages']]
assert sumdata['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in x['deliveries']]
assert sumdata['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in x['stage_attempts']]
intervals=sorted((instant(a['submitted_at']),instant(a['finished_at'])) for a in attempts.values() if a['task_id'])
merged=[]
for a,z in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(z,merged[-1][1]))
    else:merged.append((a,z))
assert sumdata['platform_wait_seconds']==round(sum((z-a).total_seconds() for a,z in merged),6)
usages={(u['session_id'],u['call_id']):u for u in x['model_usage']}
assert len(usages)==len(x['model_usage'])
fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
session_index=read(B/'evidences/trae/session-index.json')
assert session_index['coverage']=='complete' and session_index['missing_session_ids']==[]
actual_keys=set()
for session in session_index['sessions']:
    previous={k:0 for k in fields};active=None;latest=None
    for line in content(B/'evidences'/session['path']).splitlines():
        r=json.loads(line);p=r.get('payload',{})
        if r['type']=='event_msg' and p.get('type')=='task_started':active=p['turn_id'];latest=None
        elif r['type']=='event_msg' and p.get('type')=='token_count':latest=p['info']['total_token_usage']
        elif r['type']=='event_msg' and p.get('type')=='task_complete':
            key=(session['session_id'],active);actual_keys.add(key);u=usages[key]
            assert u['usage_scope']=='turn' and u['message_order']==1
            assert all(u[k]==latest.get(k,0)-previous[k] for k in fields)
            previous={k:latest.get(k,0) for k in fields};active=None
    assert active is None
assert actual_keys==set(usages)
assert sumdata['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usages.values())
assert sumdata['token_usage_complete'] is True
checks.append('all summary rows/times, platform interval union and 26 deduplicated original turn usages: PASS')

sid=read(pathlib.Path(inp['ariadne_execution_file']))['session_id']
base=B/'evidences/ariadne/sessions'/sid
events=[json.loads(l) for l in content(base/'events.jsonl').splitlines()]
assert [e['seq'] for e in events]==list(range(1,825))
assert events[-1]['type']=='execution_state.finished' and events[-1]['status']=='failed'
state=read(base/'session.json')['execution_state']
assert state['objective_contract']['completion_policy']['requires_validation'] is True
assert state['completion_gate']=={'continuation_count':0,'evaluations':[]}
assert x['completion_interceptions']['coverage']=='complete' and x['completion_interceptions']['events']==[]
for f in ['trace_events.meta.json','recovery_events.meta.json']:assert read(base/f)['indexed_event_seq']==824
commands=[json.loads(l) for l in content(B/'evidences/cli-invocations.jsonl').splitlines()]
assert len(commands)==2 and all(c['accepted'] and c['response_verified'] for c in commands)
assert all('--no-objective-runtime' not in c['argv'] for c in commands)
assert x['ab_cd_wait_traces']==[] and not any(a['stage'] in ['ab','cd','ab.baseline_compile'] for a in attempts.values())
checks.append('Objective/Completion state and complete controls, no invented AB/CD attempts/waits: PASS')
assert read(B/'result.json')['errors']==['message 1: failed']
checks.append('runtime finished status retained alongside original failure fact: PASS')
# Apply the caller's actual read-only checks as well as the field-by-field
# audit above. Importing these checks does not execute any benchmark task.
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.tool_events import validate_attempt_timing
from run_scripts.collector.facts import validate_evidence, validate_facts
from run_scripts.collector.collect import validate as validate_collected_report
validate_evidence(x,B)
validate_attempt_timing(x,index)
validate_facts(x)
checks.append('caller read-only validate_evidence / validate_attempt_timing / validate_facts: PASS')
validate_collected_report(x,jsonschema.Draft202012Validator(schema),inp['run'],
    {m['message_order']:m for m in original_messages},rules,B,event_index=index)
checks.append('caller complete validate: schema, run/messages, delivery checkpoints, operational facts, ablation CLI, raw Ariadne execution and attempt timing: PASS')
report={'candidate':str(output.relative_to(B)),'repair_diagnostic':'independent evidence origin and command-stage action_sequence/timing',
        'checks':checks,'evidence_references':len(evidence),'unique_file_locators':len(unique_evidence),
        'tool_references':len(refs),'messages':len(x['messages']),'deliveries':len(x['deliveries']),
        'stage_attempts':len(attempts),'platform_tasks':len(tasks),'requirements':len(requirement_pairs),
        'model_usage':len(usages),'candidate_sha256':hashlib.sha256(output.read_bytes()).hexdigest()}
(V/'repair-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
with (V/'collection-validation.log').open('a') as f:f.write('\nRepair full validation:\n'+'\n'.join(checks)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
